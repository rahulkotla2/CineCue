from __future__ import annotations

from pathlib import Path

import typer

from cinecue.catalog.checklist import render_checklist_markdown, write_checklist_status
from cinecue.catalog.cities_config import load_city_definitions
from cinecue.catalog.import_venues import import_city_venues_file
from cinecue.catalog.seed import seed_catalog_definitions
from cinecue.catalog.store import CatalogStore
from cinecue.catalog.sync import sync_cities_to_store

catalog_app = typer.Typer(
    no_args_is_help=True,
    help="Optional BookMyShow city/venue catalog (AP & Telangana).",
)


def _store(data_dir: Path) -> CatalogStore:
    return CatalogStore(data_dir / "catalog.db")


def _write_status(store: CatalogStore, data_dir: Path) -> None:
    yaml_path = write_checklist_status(store, data_dir / "catalog_checklist.yaml")
    md_path = data_dir / "CATALOG_CHECKLIST.md"
    md_path.write_text(render_checklist_markdown(store), encoding="utf-8")
    typer.echo(f"Wrote {yaml_path} and {md_path}")


@catalog_app.command("seed")
def catalog_seed(
    data_dir: Path = typer.Option(Path("data"), "--data-dir"),
) -> None:
    """Load city definitions into catalog.db (no network)."""
    store = _store(data_dir)
    count = seed_catalog_definitions(store)
    _write_status(store, data_dir)
    typer.echo(f"Seeded {count} city definition(s)")


@catalog_app.command("sync")
def catalog_sync(
    data_dir: Path = typer.Option(Path("data"), "--data-dir"),
    phase: int | None = typer.Option(None, "--phase", help="Only cities with this phase number"),
    city: str | None = typer.Option(None, "--city", help="Single city id, e.g. hyderabad"),
    headless: bool = typer.Option(
        False,
        "--headless/--headed",
        help="Headed Chrome is required if Cloudflare challenges appear",
    ),
    boot_wait: float = typer.Option(60.0, "--boot-wait"),
) -> None:
    """Scrape venue lists into catalog.db. Stop if BookMyShow shows a block page."""
    cities = load_city_definitions()
    if city:
        cities = [c for c in cities if c.id == city.strip().lower()]
        if not cities:
            typer.echo(f"Unknown city id: {city}", err=True)
            raise typer.Exit(1)
    if phase is not None:
        cities = [c for c in cities if c.phase == phase]
    if not cities:
        typer.echo("No cities matched.", err=True)
        raise typer.Exit(1)

    store = _store(data_dir)
    results = sync_cities_to_store(
        store,
        cities,
        data_dir=data_dir,
        headless=headless,
        boot_wait_seconds=boot_wait,
    )
    _write_status(store, data_dir)
    for row in results:
        status = "ok" if row.get("ok") else "fail"
        extra = row.get("venue_count") if row.get("ok") else row.get("error")
        typer.echo(f"{status}\t{row.get('city_id')}\t{extra}")


@catalog_app.command("status")
def catalog_status(
    data_dir: Path = typer.Option(Path("data"), "--data-dir"),
) -> None:
    """Refresh checklist YAML/Markdown from catalog.db."""
    store = _store(data_dir)
    _write_status(store, data_dir)


@catalog_app.command("import")
def catalog_import(
    json_path: Path = typer.Argument(..., help="Saved PWA venues JSON from a browser"),
    city_id: str = typer.Option(..., "--city-id"),
    region_code: str | None = typer.Option(None, "--region-code"),
    data_dir: Path = typer.Option(Path("data"), "--data-dir"),
) -> None:
    """Import venues from a JSON file captured in a normal browser (no Playwright)."""
    store = _store(data_dir)
    result = import_city_venues_file(
        store,
        json_path,
        city_id=city_id,
        region_code=region_code,
    )
    _write_status(store, data_dir)
    typer.echo(
        f"Imported {result['venue_count']} venues for {result['city_id']} "
        f"({result['region_code']})"
    )
