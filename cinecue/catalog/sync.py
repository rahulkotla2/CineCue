from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from cinecue.browser import wait_until_bookmyshow_ready, with_page
from cinecue.catalog.cities_config import CatalogCityDef
from cinecue.catalog.parse_venues import (
    extract_initial_state_from_html,
    normalize_venue_record,
    venues_from_initial_state,
)
from cinecue.catalog.pwa_venues import (
    discover_region_code_for_city,
    fetch_venues_via_pwa_api,
)
from cinecue.catalog.store import CatalogStore

logger = logging.getLogger(__name__)

BMS_CINEMAS_URL = "https://in.bookmyshow.com/{city_slug}/cinemas"
SESSION_BOOT_URL = (
    "https://in.bookmyshow.com/cinemas/HYD/allu-cinemas-kokapet/buytickets/ALUC/20261106"
)


class CityScrapeError(RuntimeError):
    pass


def _ensure_session(
    page,
    *,
    max_wait_seconds: float,
) -> None:
    try:
        wait_until_bookmyshow_ready(
            page,
            SESSION_BOOT_URL,
            max_wait_seconds=max_wait_seconds,
        )
    except RuntimeError as exc:
        raise CityScrapeError(str(exc)) from exc


def _venues_from_cinemas_page(
    page,
    city: CatalogCityDef,
    *,
    wait_ms: int,
) -> tuple[list[dict[str, Any]], str]:
    url = BMS_CINEMAS_URL.format(city_slug=city.bms_city_slug)
    page.goto(url, wait_until="domcontentloaded", timeout=120_000)
    page.wait_for_timeout(wait_ms)
    title = page.title()
    if "Cloudflare" in title or "Just a moment" in title:
        raise CityScrapeError(f"Cloudflare blocked cinemas page for {city.id}")
    state = page.evaluate(
        """() => {
            try { return window.__INITIAL_STATE__ || null; }
            catch (e) { return null; }
        }"""
    )
    if not state:
        state = extract_initial_state_from_html(page.content())
    if not state:
        raise CityScrapeError(f"No venue list on cinemas page for {city.id}")
    raw = venues_from_initial_state(state)
    if not raw:
        raise CityScrapeError(f"Empty venue list on cinemas page for {city.id}")
    region_code = city.region_code_hint
    normalized: list[dict[str, Any]] = []
    for v in raw:
        code = str(v.get("VenueCode") or v.get("venueCode") or "").upper()
        if not code:
            continue
        row = normalize_venue_record(
            v,
            city_id=city.id,
            bms_city_slug=city.bms_city_slug,
            region_code_hint=city.region_code_hint,
        )
        if row["region_code"]:
            region_code = row["region_code"]
        normalized.append(row)
    if not region_code and normalized:
        region_code = normalized[0]["region_code"]
    if not region_code:
        raise CityScrapeError(f"Could not determine RegionCode for {city.id}")
    return normalized, region_code.upper()


def fetch_one_city_in_session(
    page,
    city: CatalogCityDef,
) -> tuple[list[dict[str, Any]], str]:
    region_code = discover_region_code_for_city(
        page,
        city_name=city.name,
        bms_city_slug=city.bms_city_slug,
        hint=city.region_code_hint,
    )
    if region_code:
        try:
            venues = fetch_venues_via_pwa_api(
                page,
                region_code=region_code,
                city_id=city.id,
                bms_city_slug=city.bms_city_slug,
            )
            resolved = venues[0]["region_code"] if venues else region_code
            logger.info(
                "PWA API: %s venues for %s (%s)", len(venues), city.id, resolved
            )
            return venues, resolved.upper()
        except Exception as exc:
            logger.warning("PWA API failed for %s: %s", city.id, exc)

    return _venues_from_cinemas_page(page, city, wait_ms=4000)


def sync_cities_to_store(
    store: CatalogStore,
    cities: list[CatalogCityDef],
    *,
    data_dir: Path,
    headless: bool = True,
    boot_wait_seconds: float = 120.0,
) -> list[dict[str, Any]]:
    from playwright.sync_api import sync_playwright

    from cinecue.browser import launch_chromium, save_storage_state

    storage = data_dir / "browser_state.json"
    profile_dir = data_dir / "browser_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    storage_path = storage if storage.exists() else None
    if storage_path is None:
        logger.warning("No browser_state.json — run warmup before catalog-sync")

    for city in cities:
        store.upsert_city_definition(
            city_id=city.id,
            name=city.name,
            state=city.state,
            bms_city_slug=city.bms_city_slug,
            region_code_hint=city.region_code_hint,
            phase=city.phase,
        )

    results: list[dict[str, Any]] = []

    def run_all(page, _context):
        try:
            _ensure_session(page, max_wait_seconds=boot_wait_seconds)
        except CityScrapeError as exc:
            for city in cities:
                store.mark_city_sync_failed(city.id, str(exc))
                results.append(
                    {
                        "city_id": city.id,
                        "name": city.name,
                        "ok": False,
                        "error": str(exc),
                    }
                )
            return results
        for city in cities:
            try:
                logger.info("Syncing catalog city=%s", city.id)
                venues, region_code = fetch_one_city_in_session(page, city)
                count = store.replace_city_venues(
                    city.id, venues, region_code=region_code
                )
                results.append(
                    {
                        "city_id": city.id,
                        "name": city.name,
                        "ok": True,
                        "venue_count": count,
                        "region_code": region_code,
                    }
                )
            except Exception as exc:
                logger.exception("Catalog sync failed city=%s", city.id)
                store.mark_city_sync_failed(city.id, str(exc))
                results.append(
                    {
                        "city_id": city.id,
                        "name": city.name,
                        "ok": False,
                        "error": str(exc),
                    }
                )
        return results

    with sync_playwright() as pw:
        try:
            context = pw.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=headless,
                channel="chrome",
                locale="en-IN",
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1365, "height": 900},
            )
        except Exception:
            browser = launch_chromium(pw, headless=headless)
            kwargs: dict[str, Any] = {
                "locale": "en-IN",
                "viewport": {"width": 1365, "height": 900},
            }
            if storage_path:
                kwargs["storage_state"] = str(storage_path)
            context = browser.new_context(**kwargs)

        page = context.pages[0] if context.pages else context.new_page()
        try:
            run_all(page, context)
        finally:
            try:
                save_storage_state(context, storage)
            except Exception:
                logger.exception("Could not save browser_state.json")
            context.close()

    return results
