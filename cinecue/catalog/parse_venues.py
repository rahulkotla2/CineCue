from __future__ import annotations

import json
import re
from typing import Any


def extract_initial_state_from_html(html: str) -> dict[str, Any] | None:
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
    for i in range(start, len(html)):
        ch = html[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                blob = html[start : i + 1]
                try:
                    return json.loads(blob)
                except json.JSONDecodeError:
                    return None
    return None


def venues_from_initial_state(state: dict[str, Any]) -> list[dict[str, Any]]:
    api = state.get("fetchVenuesListingApi") or {}
    queries = api.get("queries") or {}
    if not isinstance(queries, dict):
        return []
    for val in queries.values():
        if not isinstance(val, dict):
            continue
        data = val.get("data") or {}
        venues = data.get("venues")
        if isinstance(venues, list) and venues:
            return [v for v in venues if isinstance(v, dict)]
    return []


_SLUG_CLEAN = re.compile(r"[^a-z0-9]+")


def _slugify_name(name: str) -> str:
    s = name.casefold().strip()
    s = _SLUG_CLEAN.sub("-", s).strip("-")
    return s or "venue"


def venue_slug_from_record(venue: dict[str, Any], *, bms_city_slug: str) -> str:
    for key in (
        "VenueUrlName",
        "venueUrlName",
        "VenueTag",
        "venueTag",
        "CinemaTag",
        "cinemaTag",
        "VenueSeoUrl",
        "venueSeoUrl",
    ):
        val = venue.get(key)
        if val:
            return str(val).strip().strip("/").lower()

    for key in ("VenuePageUrl", "venuePageUrl", "VenueUrl", "venueUrl"):
        url = str(venue.get(key) or "")
        if "/cinemas/" in url:
            parts = [p for p in url.split("/") if p]
            try:
                ci = parts.index("cinemas")
                if len(parts) > ci + 2:
                    return parts[ci + 2].lower()
            except ValueError:
                pass

    code = str(venue.get("VenueCode") or venue.get("venueCode") or "").lower()
    if code:
        return f"{code}-{_slugify_name(str(venue.get('VenueName') or 'cinema'))}"

    return _slugify_name(str(venue.get("VenueName") or bms_city_slug))


def normalize_venue_record(
    venue: dict[str, Any],
    *,
    city_id: str,
    bms_city_slug: str,
    region_code_hint: str,
) -> dict[str, Any]:
    venue_code = str(venue.get("VenueCode") or venue.get("venueCode") or "").upper()
    region_code = str(
        venue.get("RegionCode") or venue.get("regionCode") or region_code_hint or ""
    ).upper()
    name = str(venue.get("VenueName") or venue.get("venueName") or venue_code)
    address = str(venue.get("VenueAddress") or venue.get("venueAddress") or "")
    sub_region = str(
        venue.get("SubRegionCode") or venue.get("subRegionCode") or ""
    ).upper()
    slug = venue_slug_from_record(venue, bms_city_slug=bms_city_slug)
    return {
        "city_id": city_id,
        "venue_code": venue_code,
        "venue_name": name,
        "venue_slug": slug,
        "region_code": region_code,
        "address": address,
        "sub_region_code": sub_region,
        "latitude": venue.get("VenueLatitude") or venue.get("venueLatitude"),
        "longitude": venue.get("VenueLongitude") or venue.get("venueLongitude"),
    }
