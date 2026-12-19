from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from cinecue.catalog.cities_config import city_by_id, load_city_definitions
from cinecue.catalog.pwa_venues import parse_pwa_venues_payload
from cinecue.catalog.store import CatalogStore

logger = logging.getLogger(__name__)


def _venues_from_payload(
    payload: dict[str, Any],
    *,
    city_id: str,
    bms_city_slug: str,
    region_code: str,
) -> list[dict[str, Any]]:
    if "BookMyShow" in payload or "bookMyShow" in payload:
        return parse_pwa_venues_payload(
            payload,
            city_id=city_id,
            bms_city_slug=bms_city_slug,
            region_code=region_code,
        )
    if "venues" in payload and isinstance(payload["venues"], list):
        out = []
        for v in payload["venues"]:
            if not isinstance(v, dict):
                continue
            out.append(
                {
                    "city_id": city_id,
                    "venue_code": str(v.get("venue_code", v.get("VenueCode", ""))).upper(),
                    "venue_name": str(v.get("venue_name", v.get("VenueName", ""))),
                    "venue_slug": str(
                        v.get("venue_slug", v.get("VenueUrlName", v.get("venue_slug", "")))
                    ).lower(),
                    "region_code": str(
                        v.get("region_code", v.get("RegionCode", region_code))
                    ).upper(),
                    "address": str(v.get("address", v.get("VenueAddress", ""))),
                    "sub_region_code": str(
                        v.get("sub_region_code", v.get("SubRegionCode", ""))
                    ).upper(),
                }
            )
        return [r for r in out if r["venue_code"]]
    raise ValueError(
        "JSON must be BookMyShow PWA venues response (BookMyShow.arrVenue) "
        "or { city_id, region_code, venues: [...] }"
    )


def import_city_venues_file(
    store: CatalogStore,
    path: Path,
    *,
    city_id: str | None = None,
    region_code: str | None = None,
    cities_yaml: Path | None = None,
) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    cities = load_city_definitions(cities_yaml)
    cid = city_id or str(payload.get("city_id") or "")
    if not cid:
        raise ValueError("Pass --city-id or include city_id in JSON")
    city_def = city_by_id(cities, cid)
    if city_def is None:
        raise ValueError(f"Unknown city_id {cid!r} in catalog checklist")
    reg = (
        region_code
        or str(payload.get("region_code") or "")
        or city_def.region_code_hint
    ).upper()
    venues = _venues_from_payload(
        payload,
        city_id=cid,
        bms_city_slug=city_def.bms_city_slug,
        region_code=reg,
    )
    if not venues:
        raise ValueError(f"No venues parsed from {path}")
    if not reg:
        reg = venues[0].get("region_code") or ""
    if not reg:
        raise ValueError("region_code required (flag, JSON, or venue RegionCode)")
    store.upsert_city_definition(
        city_id=city_def.id,
        name=city_def.name,
        state=city_def.state,
        bms_city_slug=city_def.bms_city_slug,
        region_code_hint=reg,
        phase=city_def.phase,
    )
    count = store.replace_city_venues(cid, venues, region_code=reg)
    logger.info("Imported %s venues for %s from %s", count, cid, path)
    return {"city_id": cid, "region_code": reg, "venue_count": count, "source": str(path)}
