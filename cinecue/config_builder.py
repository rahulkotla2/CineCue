from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from cinecue.bms_url import (
    parse_bookmyshow_seat_layout_url,
    parse_bookmyshow_venue_url,
)
from cinecue.runtime_env import resolve_bms_headless


def slug_to_label(slug: str) -> str:
    return slug.replace("-", " ").strip().title()


def build_monitor_config(
    source_url: str,
    *,
    interval_seconds: int = 300,
    telegram_enabled: bool = True,
    job_id: str | None = None,
    data_dir: Path | None = None,
    movie_title_contains: str = "",
    event_group: str | None = None,
) -> dict[str, Any]:
    parsed = parse_bookmyshow_venue_url(source_url)
    data = data_dir or Path("data")
    jid = job_id or f"job-{uuid.uuid4().hex[:12]}"
    label = slug_to_label(parsed.venue_slug)
    out: dict[str, Any] = {
        "name": jid,
        "adapter": "bookmyshow_venue",
        "region_code": parsed.region_code,
        "venue_code": parsed.venue_code,
        "venue_slug": parsed.venue_slug,
        "dates": [parsed.date_code],
        "headless": resolve_bms_headless(),
        "headed_fallback": True,
        "schedule": {"interval_seconds": interval_seconds},
        "storage_state_path": str(data / "browser_state.json"),
        "browser_profile_path": str(data / "bms_chrome_profile"),
        "database_path": str(data / "monitor.db"),
        "venue_label": label,
        "source_url": parsed.canonical_url,
        "notifications": {
            "telegram": {
                "enabled": telegram_enabled,
            }
        },
    }
    if movie_title_contains.strip():
        out["movie_title_contains"] = movie_title_contains.strip()
    if event_group:
        out["event_group"] = event_group
    return out


def build_seat_layout_monitor_config(
    source_url: str,
    *,
    interval_seconds: int = 300,
    telegram_enabled: bool = True,
    job_id: str | None = None,
    data_dir: Path | None = None,
    section_monitor_keys: list[str] | None = None,
) -> dict[str, Any]:
    parsed = parse_bookmyshow_seat_layout_url(source_url)
    data = data_dir or Path("data")
    jid = job_id or f"job-{uuid.uuid4().hex[:12]}"
    label = f"Seats · {parsed.venue_code} · {parsed.session_id}"
    out: dict[str, Any] = {
        "name": jid,
        "adapter": "bookmyshow_seat_layout",
        "tracker_type": "seat_layout",
        "region_code": parsed.region_code,
        "venue_code": parsed.venue_code,
        "event_code": parsed.event_code,
        "session_id": parsed.session_id,
        "dates": [parsed.date_code],
        "headless": resolve_bms_headless(),
        "headed_fallback": True,
        "schedule": {"interval_seconds": interval_seconds},
        "storage_state_path": str(data / "browser_state.json"),
        "browser_profile_path": str(data / "bms_chrome_profile"),
        "database_path": str(data / "monitor.db"),
        "venue_label": parsed.venue_code,
        "source_url": parsed.canonical_url,
        "section_monitor_keys": list(section_monitor_keys or []),
        "section_catalog": [],
        "show_context": {},
        "notifications": {
            "telegram": {
                "enabled": telegram_enabled,
            }
        },
    }
    return out
