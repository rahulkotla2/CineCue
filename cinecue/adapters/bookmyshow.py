from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cinecue.adapters.base import MonitorAdapter
from cinecue.bms_page import (
    BMS_BLOCKED_MESSAGE,
    extract_initial_state_json,
    is_bookmyshow_blocked,
    looks_like_venue_showtimes_page,
    venue_query_data_from_initial_state,
)
from cinecue.runtime_env import has_gui_display, resolve_bms_headless
from cinecue.browser import resolve_browser_profile_path, with_bms_page
from cinecue.bms_browser_session import shared_session
from cinecue.models import ShowRecord
from cinecue.bms_links import build_booking_urls
from cinecue.url_safety import bookmyshow_venue_url


def _pick_show_payload(data: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize byvenue API or embedded venue showtimes payload."""
    if not data:
        return None
    if "showDetailsTransformed" in data:
        return data
    show_details = data.get("ShowDetails")
    if isinstance(show_details, list) and show_details:
        first = show_details[0]
        if isinstance(first, dict) and "Event" in first:
            return {"showDetailsTransformed": first}
    return None


def _movie_matches(
    event: dict[str, Any],
    child: dict[str, Any],
    *,
    title_substring: str,
    event_group: str | None,
) -> bool:
    if event_group:
        eg = str(child.get("EventGroup") or event.get("EventGroup") or "")
        return eg == event_group
    if not title_substring.strip():
        return True
    title = str(event.get("EventTitle") or event.get("EventName") or "")
    child_name = str(child.get("EventName") or "")
    needle = title_substring.casefold()
    return needle in title.casefold() or needle in child_name.casefold()


def _show_key(
    venue_code: str,
    date_code: str,
    child: dict[str, Any],
    show: dict[str, Any],
) -> str:
    session = str(show.get("SessionId") or show.get("sessionId") or "")
    if session:
        return f"{venue_code}:{date_code}:session:{session}"
    stc = str(show.get("ShowTimeCode") or show.get("showTimeCode") or "")
    if stc:
        return f"{venue_code}:{date_code}:stc:{stc}"
    sdt = str(show.get("ShowDateTime") or show.get("showDateTime") or "")
    event_code = str(child.get("EventCode") or "")
    return f"{venue_code}:{date_code}:{event_code}:{sdt}"


def parse_showtimes_from_payload(
    payload: dict[str, Any],
    *,
    venue_code: str,
    date_code: str,
    region_code: str,
    movie_title_contains: str,
    event_group: str | None = None,
    venue_slug: str = "x",
) -> list[ShowRecord]:
    normalized = _pick_show_payload(payload)
    if not normalized:
        return []

    transformed = normalized.get("showDetailsTransformed") or {}
    events = transformed.get("Event") or []
    if isinstance(events, dict):
        events = [events]

    records: list[ShowRecord] = []
    for event in events:
        if not isinstance(event, dict):
            continue
        movie_title = str(event.get("EventTitle") or event.get("EventName") or "")
        child_events = event.get("ChildEvents") or []
        if isinstance(child_events, dict):
            child_events = [child_events]
        for child in child_events:
            if not isinstance(child, dict):
                continue
            if not _movie_matches(
                event,
                child,
                title_substring=movie_title_contains,
                event_group=event_group,
            ):
                continue
            show_times = child.get("ShowTimes") or child.get("Showtimes") or []
            if isinstance(show_times, dict):
                show_times = [show_times]
            event_code = str(child.get("EventCode") or event.get("EventCode") or "")
            eg = str(child.get("EventGroup") or event.get("EventGroup") or "")
            language = str(child.get("EventLanguage") or "")
            dimension = str(child.get("EventDimension") or "")
            event_url = str(child.get("EventUrl") or event.get("EventUrl") or "")
            for show in show_times:
                if not isinstance(show, dict):
                    continue
                key = _show_key(venue_code, date_code, child, show)
                avail = show.get("AvailStatus", show.get("availStatus", -1))
                try:
                    avail_int = int(avail)
                except (TypeError, ValueError):
                    avail_int = -1
                venue_day, movie_day = build_booking_urls(
                    region_code=region_code,
                    venue_slug=venue_slug,
                    venue_code=venue_code,
                    date_code=date_code,
                    event_url=event_url,
                    event_code=event_code,
                )
                records.append(
                    ShowRecord(
                        show_key=key,
                        venue_code=venue_code,
                        date_code=date_code,
                        movie_title=movie_title or str(child.get("EventName") or ""),
                        event_code=event_code,
                        event_group=eg,
                        language=language,
                        format=dimension,
                        show_time_label=str(
                            show.get("ShowTime") or show.get("showTime") or ""
                        ),
                        show_date_time=str(
                            show.get("ShowDateTime") or show.get("showDateTime") or ""
                        ),
                        session_id=str(
                            show.get("SessionId") or show.get("sessionId") or ""
                        ),
                        show_time_code=str(
                            show.get("ShowTimeCode") or show.get("showTimeCode") or ""
                        ),
                        avail_status=avail_int,
                        screen_name=str(
                            show.get("ScreenName") or show.get("screenName") or ""
                        ),
                        booking_url=venue_day,
                        movie_booking_url=movie_day,
                    )
                )
    return records


def parse_showtimes_from_html(
    html: str,
    *,
    venue_code: str,
    date_code: str,
    region_code: str,
    movie_title_contains: str,
    event_group: str | None = None,
    venue_slug: str = "x",
) -> list[ShowRecord]:
    state = extract_initial_state_json(html)
    if not state:
        return []
    data = venue_query_data_from_initial_state(state, venue_code, date_code)
    if not data:
        return []
    return parse_showtimes_from_payload(
        data,
        venue_code=venue_code,
        date_code=date_code,
        region_code=region_code,
        movie_title_contains=movie_title_contains,
        event_group=event_group,
        venue_slug=venue_slug,
    )


def _merge_show_records(*groups: list[ShowRecord]) -> list[ShowRecord]:
    by_key: dict[str, ShowRecord] = {}
    for group in groups:
        for show in group:
            by_key[show.show_key] = show
    return list(by_key.values())


def _parse_showtimes_from_loaded_page(
    page,
    html: str,
    *,
    region_code: str,
    venue_code: str,
    venue_slug: str,
    date_code: str,
    movie_title_contains: str,
    event_group: str | None,
) -> list[ShowRecord]:
    from_html = parse_showtimes_from_html(
        html,
        venue_code=venue_code,
        date_code=date_code,
        region_code=region_code,
        movie_title_contains=movie_title_contains,
        event_group=event_group,
        venue_slug=venue_slug,
    )

    api_url = (
        "https://in.bookmyshow.com/api/v3/mobile/showtimes/byvenue"
        f"?dateCode={date_code}&venueCode={venue_code}&regionCode={region_code}"
    )
    from_api: list[ShowRecord] = []
    response = page.request.get(api_url)
    if response.ok:
        body = response.json()
        if isinstance(body, dict):
            from_api = parse_showtimes_from_payload(
                body,
                venue_code=venue_code,
                date_code=date_code,
                region_code=region_code,
                movie_title_contains=movie_title_contains,
                event_group=event_group,
                venue_slug=venue_slug,
            )
    elif response.status in (401, 403):
        pass

    return _merge_show_records(from_html, from_api)


def _collect_showtimes_from_page(
    page,
    *,
    url: str,
    region_code: str,
    venue_code: str,
    venue_slug: str,
    date_code: str,
    movie_title_contains: str,
    event_group: str | None,
    interactive: bool = False,
) -> list[ShowRecord]:
    page.goto(url, wait_until="domcontentloaded", timeout=120_000)
    page.wait_for_timeout(4000)
    html = page.content()
    title = page.title()
    blocked = is_bookmyshow_blocked(title=title, html=html)
    ready = looks_like_venue_showtimes_page(
        html, venue_code=venue_code, date_code=date_code
    )
    if (blocked or not ready) and interactive:
        from cinecue.browser import wait_until_bookmyshow_ready

        wait_until_bookmyshow_ready(
            page,
            url,
            venue_code=venue_code,
            date_code=date_code,
            max_wait_seconds=120.0,
            poll_seconds=4.0,
        )
        html = page.content()
        title = page.title()
        if is_bookmyshow_blocked(title=title, html=html):
            raise RuntimeError(BMS_BLOCKED_MESSAGE)
    elif blocked:
        raise RuntimeError(BMS_BLOCKED_MESSAGE)

    shows = _parse_showtimes_from_loaded_page(
        page,
        html,
        region_code=region_code,
        venue_code=venue_code,
        venue_slug=venue_slug,
        date_code=date_code,
        movie_title_contains=movie_title_contains,
        event_group=event_group,
    )
    if shows:
        return shows

    if interactive:
        from cinecue.browser import wait_until_bookmyshow_ready

        wait_until_bookmyshow_ready(
            page,
            url,
            venue_code=venue_code,
            date_code=date_code,
            max_wait_seconds=120.0,
            poll_seconds=4.0,
        )
        html = page.content()
        title = page.title()
        if is_bookmyshow_blocked(title=title, html=html):
            raise RuntimeError(BMS_BLOCKED_MESSAGE)
        shows = _parse_showtimes_from_loaded_page(
            page,
            html,
            region_code=region_code,
            venue_code=venue_code,
            venue_slug=venue_slug,
            date_code=date_code,
            movie_title_contains=movie_title_contains,
            event_group=event_group,
        )
        if shows:
            return shows

    if extract_initial_state_json(html) is None:
        raise RuntimeError(
            "BookMyShow loaded but no showtime data was found (blocked or wrong page). "
            + BMS_BLOCKED_MESSAGE
        )
    return []


class BookMyShowVenueAdapter(MonitorAdapter):
    def fetch_shows(self, config: dict[str, Any], date_code: str) -> list[ShowRecord]:
        region_code = config["region_code"]
        venue_code = config["venue_code"]
        venue_slug = config.get("venue_slug", "x")
        movie_title_contains = config.get("movie_title_contains") or ""
        event_group = config.get("event_group")
        storage_path = config.get("storage_state_path")
        headless = resolve_bms_headless(config)
        headed_fallback = config.get("headed_fallback", True) and has_gui_display()
        path = Path(storage_path) if storage_path else None
        profile_dir = resolve_browser_profile_path(config)

        url = bookmyshow_venue_url(region_code, venue_slug, venue_code, date_code)

        session = shared_session()
        if session is not None and session.is_running:
            def run(page, _context):
                return _collect_showtimes_from_page(
                    page,
                    url=url,
                    region_code=region_code,
                    venue_code=venue_code,
                    venue_slug=venue_slug,
                    date_code=date_code,
                    movie_title_contains=movie_title_contains,
                    event_group=event_group,
                    interactive=not headless,
                )

            return session.run(run)

        def attempt(*, use_headless: bool, export: Path | None) -> list[ShowRecord]:
            def run(page, _context):
                return _collect_showtimes_from_page(
                    page,
                    url=url,
                    region_code=region_code,
                    venue_code=venue_code,
                    venue_slug=venue_slug,
                    date_code=date_code,
                    movie_title_contains=movie_title_contains,
                    event_group=event_group,
                    interactive=not use_headless,
                )

            return with_bms_page(
                profile_dir=profile_dir,
                storage_state_path=path,
                headless=use_headless,
                callback=run,
                export_storage_path=export,
                prefer_profile=True,
            )

        try:
            shows = attempt(use_headless=headless, export=None)
        except RuntimeError:
            if headless and headed_fallback:
                shows = attempt(use_headless=False, export=path)
            else:
                raise

        if not shows and headless and headed_fallback:
            shows = attempt(use_headless=False, export=path)

        return shows


def load_fixture_payload(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        state = extract_initial_state_json(text)
        if state:
            return state
        return json.loads(text)
    return json.loads(text)
