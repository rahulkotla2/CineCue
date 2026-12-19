from __future__ import annotations

import json
import logging
from typing import Any

from cinecue.catalog.parse_venues import normalize_venue_record

logger = logging.getLogger(__name__)

PWA_VENUES_URL = (
    "https://in.bookmyshow.com/pwa/api/de/venues"
    "?regionCode={region_code}&eventType=MT"
)
EXPLORE_REGIONS_URL = "https://in.bookmyshow.com/api/explore/v1/discover/regions"


def parse_pwa_venues_payload(
    data: dict[str, Any],
    *,
    city_id: str,
    bms_city_slug: str,
    region_code: str,
) -> list[dict[str, Any]]:
    book = data.get("BookMyShow") or data.get("bookMyShow") or {}
    arr = book.get("arrVenue") or book.get("ArrVenue") or []
    if not isinstance(arr, list):
        return []
    out: list[dict[str, Any]] = []
    for item in arr:
        if not isinstance(item, dict):
            continue
        code = str(item.get("VenueCode") or item.get("venueCode") or "").upper()
        if not code:
            continue
        row = normalize_venue_record(
            item,
            city_id=city_id,
            bms_city_slug=bms_city_slug,
            region_code_hint=region_code,
        )
        out.append(row)
    return out


def fetch_venues_via_pwa_api(
    page,
    *,
    region_code: str,
    city_id: str,
    bms_city_slug: str,
) -> list[dict[str, Any]]:
    url = PWA_VENUES_URL.format(region_code=region_code.upper())
    response = page.request.get(url)
    if not response.ok:
        raise RuntimeError(f"PWA venues API HTTP {response.status} for {region_code}")
    try:
        data = response.json()
    except json.JSONDecodeError as exc:
        raise RuntimeError("PWA venues API returned non-JSON") from exc
    venues = parse_pwa_venues_payload(
        data if isinstance(data, dict) else {},
        city_id=city_id,
        bms_city_slug=bms_city_slug,
        region_code=region_code.upper(),
    )
    if not venues:
        raise RuntimeError(f"PWA venues API returned 0 venues for {region_code}")
    return venues


def discover_region_code_for_city(
    page,
    *,
    city_name: str,
    bms_city_slug: str,
    hint: str,
) -> str | None:
    if hint and hint.strip():
        return hint.strip().upper()
    response = page.request.get(EXPLORE_REGIONS_URL)
    if not response.ok:
        return None
    try:
        payload = response.json()
    except json.JSONDecodeError:
        return None
    needle = city_name.casefold()
    slug_needle = bms_city_slug.casefold().replace("_", "-")
    buckets = []
    data = payload.get("data") or payload
    if isinstance(data, dict):
        buckets.extend(data.get("topCities") or [])
        buckets.extend(data.get("otherCities") or [])
        buckets.extend(data.get("cities") or [])
    elif isinstance(data, list):
        buckets = data
    for item in buckets:
        if not isinstance(item, dict):
            continue
        name = str(item.get("RegionName") or item.get("regionName") or "")
        code = str(item.get("RegionCode") or item.get("regionCode") or "").upper()
        slug = str(item.get("RegionSlug") or item.get("regionSlug") or "").casefold()
        if not code:
            continue
        if slug and (slug == slug_needle or slug_needle in slug or slug in slug_needle):
            return code
        if needle in name.casefold() or name.casefold() in needle:
            return code
    return None
