from __future__ import annotations

from pathlib import Path

from cinecue.catalog.cities_config import load_city_definitions
from cinecue.catalog.store import CatalogStore


def seed_catalog_definitions(
    store: CatalogStore,
    *,
    cities_yaml: Path | None = None,
) -> int:
    cities = load_city_definitions(cities_yaml)
    for c in cities:
        store.upsert_city_definition(
            city_id=c.id,
            name=c.name,
            state=c.state,
            bms_city_slug=c.bms_city_slug,
            region_code_hint=c.region_code_hint,
            phase=c.phase,
        )
    return len(cities)
