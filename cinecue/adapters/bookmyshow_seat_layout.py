from __future__ import annotations

from pathlib import Path
from typing import Any

from cinecue.bms_browser_session import shared_session
from cinecue.bms_page import BMS_BLOCKED_MESSAGE, is_bookmyshow_blocked
from cinecue.bms_seat_layout import fetch_getseatlayout_playwright
from cinecue.bms_seat_primary import (
    load_seat_layout_page_and_primary,
    read_initial_state_json,
)
from cinecue.bms_seat_seed import (
    section_monitor_key,
    sections_from_redux,
    sections_from_showtimes_payload,
)
from cinecue.browser import resolve_browser_profile_path, with_bms_page
from cinecue.runtime_env import has_gui_display, resolve_bms_headless
from cinecue.seat_monitor_helpers import build_seat_alert_records


def _blocked_check(*, title: str, html: str) -> None:
    if is_bookmyshow_blocked(title=title, html=html):
        raise RuntimeError(BMS_BLOCKED_MESSAGE)


def _show_context_from_primary(
    payload: dict[str, Any], config: dict[str, Any]
) -> dict[str, Any]:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    event = data.get("eventData") or {}
    venue = data.get("venue") or {}
    session_id = str(config["session_id"])
    show_time = ""
    for show in data.get("showTimes") or []:
        if str(show.get("sessionId")) == session_id:
            show_time = str(show.get("showTime") or "")
            break
    return {
        "event_title": str(event.get("eventTitle") or event.get("eventName") or ""),
        "event_name": str(event.get("eventName") or ""),
        "venue_name": str(venue.get("venueName") or ""),
        "show_time": show_time,
        "language": str(
            event.get("EventLanguage")
            or event.get("eventLanguage")
            or event.get("language")
            or ""
        ),
    }


def _sections_from_getseatlayout_areas(
    areas: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for area in areas:
        if not isinstance(area, dict):
            continue
        name = str(
            area.get("areaDescription") or area.get("AreaDesc") or area.get("area") or ""
        ).strip()
        code = str(area.get("areaCode") or area.get("AreaCode") or "").strip()
        if not name or not code or code in seen:
            continue
        seen.add(code)
        rows.append(
            {
                "name": name,
                "monitor_key": section_monitor_key(name),
                "area_cat_code": code,
                "source": "getseatlayout_areas",
            }
        )
    return rows


def _discover_sections(page, config: dict[str, Any], primary: dict[str, Any]) -> list[dict[str, Any]]:
    session_id = str(config["session_id"])
    sections = sections_from_showtimes_payload(primary, session_id)
    if sections:
        return sections
    state = read_initial_state_json(page)
    from_redux = sections_from_redux(state)
    if from_redux:
        return from_redux
    try:
        seat_rows, meta = fetch_getseatlayout_playwright(
            page,
            venue_code=config["venue_code"],
            session_id=session_id,
            referer=page.url or config["source_url"],
        )
        areas = meta.get("areas") if isinstance(meta.get("areas"), list) else []
        from_layout = _sections_from_getseatlayout_areas(areas)
        if from_layout:
            return from_layout
        if seat_rows:
            by_area: dict[str, str] = {}
            for row in seat_rows:
                ac = str(row.get("area_code") or "")
                label = str(row.get("area") or "")
                if ac and label and ac not in by_area:
                    by_area[ac] = label
            return [
                {
                    "name": label,
                    "monitor_key": section_monitor_key(label),
                    "area_cat_code": ac,
                    "source": "getseatlayout_seats",
                }
                for ac, label in sorted(by_area.items())
            ]
    except Exception:
        pass
    return []


def _ensure_seat_layout_page(page, config: dict[str, Any]) -> None:
    url = config["source_url"]
    page.goto(url, wait_until="domcontentloaded", timeout=120_000)
    page.wait_for_timeout(3500)
    html = page.content()
    _blocked_check(title=page.title(), html=html[:80_000])


class BookMyShowSeatLayoutAdapter:
    def discover(self, config: dict[str, Any]) -> dict[str, Any]:
        def run(page, _ctx):
            primary = load_seat_layout_page_and_primary(
                page,
                config,
                ensure_not_blocked=_blocked_check,
            )
            sections = _discover_sections(page, config, primary)
            if not sections:
                raise RuntimeError(
                    "No price sections found for this show/session. "
                    "Open the seat-layout URL in the warmed Chrome window, "
                    "complete any security check, then try again."
                )
            show_context = _show_context_from_primary(primary, config)
            return {"sections": sections, "show_context": show_context, "primary": primary}

        return self._with_page(config, run)

    def fetch_available_seats(
        self, config: dict[str, Any]
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        def run(page, _ctx):
            _ensure_seat_layout_page(page, config)
            referer = page.url or config["source_url"]
            seats, meta = fetch_getseatlayout_playwright(
                page,
                venue_code=config["venue_code"],
                session_id=str(config["session_id"]),
                referer=referer,
            )
            if meta.get("error") and not seats:
                raise RuntimeError(str(meta.get("error") or "GETSEATLAYOUT failed"))
            return seats, meta

        return self._with_page(config, run)

    def check(self, config: dict[str, Any]) -> list[dict[str, Any]]:
        seat_rows, _meta = self.fetch_available_seats(config)
        return [s for s in seat_rows if s.get("available") is True]

    def _with_page(self, config: dict[str, Any], callback):
        headless = resolve_bms_headless(config)
        headed_fallback = config.get("headed_fallback", True) and has_gui_display()
        storage_path = config.get("storage_state_path")
        path = Path(storage_path) if storage_path else None
        profile_dir = resolve_browser_profile_path(config)

        session = shared_session()
        if session is not None and session.is_running:
            return session.run(lambda page, ctx: callback(page, ctx))

        def attempt(*, use_headless: bool) -> Any:
            return with_bms_page(
                profile_dir=profile_dir,
                storage_state_path=path,
                headless=use_headless,
                callback=callback,
                prefer_profile=True,
            )

        try:
            return attempt(use_headless=headless)
        except RuntimeError:
            if headless and headed_fallback:
                return attempt(use_headless=False)
            raise
