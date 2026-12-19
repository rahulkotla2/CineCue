from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import yaml

from cinecue.catalog.store import CatalogStore

CHECKLIST_PATH = Path("data/catalog_checklist.yaml")


def write_checklist_status(store: CatalogStore, path: Path | None = None) -> Path:
    """Write scrape checklist status (synced / pending / failed) for all catalog cities."""
    out_path = path or CHECKLIST_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cities = store.list_cities()
    rows = []
    for c in cities:
        if c.last_error and not c.venue_count:
            status = "failed"
        elif c.venue_count > 0 and c.last_synced_at:
            status = "synced"
        else:
            status = "pending"
        rows.append(
            {
                "id": c.id,
                "name": c.name,
                "state": c.state,
                "phase": c.phase,
                "bms_city_slug": c.bms_city_slug,
                "region_code": c.region_code,
                "status": status,
                "venue_count": c.venue_count,
                "last_synced_at": c.last_synced_at,
                "last_error": c.last_error,
            }
        )
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total": len(rows),
            "synced": sum(1 for r in rows if r["status"] == "synced"),
            "pending": sum(1 for r in rows if r["status"] == "pending"),
            "failed": sum(1 for r in rows if r["status"] == "failed"),
        },
        "cities": rows,
    }
    out_path.write_text(
        yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return out_path


def render_checklist_markdown(store: CatalogStore) -> str:
    cities = store.list_cities()
    lines = [
        "# AP & Telangana — BookMyShow catalog scrape checklist",
        "",
        "| Done | Phase | City | State | BMS slug | Region | Venues | Last sync | Notes |",
        "|------|-------|------|-------|----------|--------|--------|-----------|-------|",
    ]
    for c in cities:
        done = "x" if c.venue_count > 0 and not c.last_error else " "
        if c.last_error and not c.venue_count:
            done = "!"
        notes = (c.last_error or "")[:80].replace("|", "/")
        lines.append(
            f"| [{done}] | {c.phase} | {c.name} | {c.state} | `{c.bms_city_slug}` | "
            f"{c.region_code or '—'} | {c.venue_count} | {c.last_synced_at or '—'} | {notes} |"
        )
    lines.extend(
        [
            "",
            "Legend: `[x]` synced · `[ ]` not yet · `[!]` last sync failed",
            "",
            "Phase **1**: Hyderabad, Vijayawada, Vizag, Vizianagaram",
            "",
            "Refresh: `cinecue catalog sync --phase 1` then `cinecue catalog status`",
        ]
    )
    return "\n".join(lines) + "\n"
