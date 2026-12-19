from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from cinecue.adapters.bookmyshow import BookMyShowVenueAdapter
from cinecue.change_detector import diff_new_shows
from cinecue.models import CheckResult
from cinecue.notifications import try_dispatch_notifications
from cinecue.state_store import JsonStateStore, open_store
from cinecue.url_safety import bookmyshow_venue_url


def load_config(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if path.suffix in (".yaml", ".yml"):
        data = yaml.safe_load(raw)
    else:
        data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Config must be a mapping")
    return data


def get_adapter(name: str):
    if name == "bookmyshow_venue":
        return BookMyShowVenueAdapter()
    raise ValueError(f"Unknown adapter: {name}")


def run_monitor_check(
    config: dict[str, Any],
    *,
    date_code: str | None = None,
    send_notifications: bool = True,
) -> list[CheckResult]:
    adapter = get_adapter(config["adapter"])
    monitor_name = str(config.get("name", "monitor"))
    store = open_store(config)

    dates = [date_code] if date_code else list(config.get("dates") or [])
    if not dates:
        raise ValueError("No dates configured; set dates in config or pass --date")

    results: list[CheckResult] = []
    fetched_at = datetime.now(timezone.utc).isoformat()

    for dc in dates:
        try:
            shows = adapter.fetch_shows(config, dc)
            previous = store.get_known_keys(monitor_name, dc)
            cached = store.get_last_shows(monitor_name, dc)
            display_shows = shows
            shows_from_cache = False
            if not shows and cached:
                display_shows = cached
                shows_from_cache = True
            added, baseline = diff_new_shows(shows, previous)
            if shows:
                store.record_success(monitor_name, dc, shows)
            results.append(
                CheckResult(
                    monitor_name=monitor_name,
                    date_code=dc,
                    fetched_at=fetched_at,
                    shows=display_shows,
                    added=added,
                    baseline_established=baseline and previous is None,
                    fetch_failed=False,
                    consecutive_failures=0,
                    shows_from_cache=shows_from_cache,
                )
            )
        except Exception as exc:
            failures = store.record_failure(monitor_name, dc, str(exc))
            cached = store.get_last_shows(monitor_name, dc)
            results.append(
                CheckResult(
                    monitor_name=monitor_name,
                    date_code=dc,
                    fetched_at=fetched_at,
                    shows=cached or [],
                    added=[],
                    baseline_established=False,
                    fetch_error=str(exc),
                    fetch_failed=True,
                    consecutive_failures=failures,
                    shows_from_cache=cached is not None and len(cached) > 0,
                )
            )
    if send_notifications:
        results = try_dispatch_notifications(config, store, results)
    return results


def run_check_once(
    config_path: Path,
    *,
    date_code: str | None = None,
    send_notifications: bool = True,
) -> list[CheckResult]:
    config = load_config(config_path)
    return run_monitor_check(
        config, date_code=date_code, send_notifications=send_notifications
    )


def reset_monitor_state(config_path: Path) -> list[str]:
    config = load_config(config_path)
    monitor_name = str(config.get("name", config_path.stem))
    store = open_store(config)
    store.reset_monitor(monitor_name)
    removed: list[str] = [f"sqlite:{store.path} (monitor={monitor_name})"]
    legacy = config.get("state_path")
    if legacy:
        json_path = Path(legacy)
        if json_path.exists():
            json_path.unlink()
            removed.append(str(json_path))
    return removed


def warmup_from_config(config_path: Path, *, headless: bool, wait_seconds: float) -> Path:
    from cinecue.browser import resolve_browser_profile_path, warmup_storage_state

    config = load_config(config_path)
    region = config["region_code"]
    venue = config["venue_code"]
    slug = config.get("venue_slug", "x")
    dates = config.get("dates") or ["20261106"]
    date_code = str(dates[0])
    storage = Path(config.get("storage_state_path", "data/browser_state.json"))
    profile_dir = resolve_browser_profile_path(config)
    url = bookmyshow_venue_url(region, slug, venue, date_code)
    warmup_storage_state(
        url,
        storage,
        venue_code=venue,
        date_code=date_code,
        region_code=region,
        profile_dir=profile_dir,
        headless=headless,
        wait_seconds=wait_seconds,
    )
    return storage
