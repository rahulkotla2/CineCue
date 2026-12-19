from __future__ import annotations

import json
from typing import Any

BMS_BLOCKED_MESSAGE = (
    "BookMyShow blocked the automated browser (Cloudflare). "
    "Run `cinecue warmup --config <yaml> --headed --wait 60`, "
    "complete any challenge until you see showtimes, then retry. "
    "For checks on Windows, set `headless: false` in config if headless keeps failing."
)


def is_bookmyshow_blocked(*, title: str, html: str) -> bool:
    """True when the page is a Cloudflare / bot interstitial, not venue showtimes."""
    t = title.casefold()
    if "just a moment" in t or "attention required" in t or "cloudflare" in t:
        return True
    h = html.casefold()
    if "cf-browser-verification" in h:
        return True
    if "challenge-platform" in h and "bookmyshow" not in h[:8000].casefold():
        return True
    return False


def extract_initial_state_json(html: str) -> dict[str, Any] | None:
    """Parse window.__INITIAL_STATE__ from venue showtimes HTML."""
    marker = "window.__INITIAL_STATE__"
    idx = html.find(marker)
    if idx < 0:
        return None
    start = html.find("{", idx)
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    quote = ""
    for pos in range(start, len(html)):
        ch = html[pos]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote:
                in_string = False
            continue
        if ch in ('"', "'"):
            in_string = True
            quote = ch
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                blob = html[start : pos + 1]
                return json.loads(blob)
    return None


def venue_showtimes_payload_ready(data: dict[str, Any] | None) -> bool:
    """True when venue API data includes a parseable showtimes structure."""
    if not data or not isinstance(data, dict):
        return False
    if "showDetailsTransformed" in data:
        return True
    show_details = data.get("ShowDetails")
    return isinstance(show_details, list) and bool(show_details)


def venue_query_data_from_initial_state(
    state: dict[str, Any],
    venue_code: str,
    date_code: str,
) -> dict[str, Any] | None:
    api = state.get("venueShowtimesFunctionalApi") or {}
    queries = api.get("queries") or {}
    key = f"getShowtimesByVenue-{venue_code}-{date_code}"
    entry = queries.get(key)
    if isinstance(entry, dict):
        data = entry.get("data")
        if isinstance(data, dict):
            return data
    for qk, entry in queries.items():
        if not isinstance(entry, dict):
            continue
        if venue_code in qk and date_code in qk:
            data = entry.get("data")
            if isinstance(data, dict):
                return data
    return None


def looks_like_venue_showtimes_page(
    html: str,
    *,
    venue_code: str,
    date_code: str,
) -> bool:
    """Positive signal that the venue/date showtimes page loaded (not merely non-CF)."""
    state = extract_initial_state_json(html)
    if not state:
        return False
    data = venue_query_data_from_initial_state(state, venue_code, date_code)
    return venue_showtimes_payload_ready(data)
