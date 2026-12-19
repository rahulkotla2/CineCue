from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_CITIES_PATH = Path("config/catalog/ap_telangana_cities.yaml")


@dataclass(frozen=True)
class CatalogCityDef:
    id: str
    name: str
    state: str
    bms_city_slug: str
    region_code_hint: str
    phase: int


def load_city_definitions(path: Path | None = None) -> list[CatalogCityDef]:
    cfg_path = path or DEFAULT_CITIES_PATH
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    out: list[CatalogCityDef] = []
    for row in raw.get("cities") or []:
        out.append(
            CatalogCityDef(
                id=str(row["id"]),
                name=str(row["name"]),
                state=str(row["state"]),
                bms_city_slug=str(row["bms_city_slug"]),
                region_code_hint=str(row.get("region_code_hint") or ""),
                phase=int(row.get("phase") or 2),
            )
        )
    return out


def city_by_id(cities: list[CatalogCityDef], city_id: str) -> CatalogCityDef | None:
    needle = city_id.strip().lower()
    for c in cities:
        if c.id == needle:
            return c
    return None
