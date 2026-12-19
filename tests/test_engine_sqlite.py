from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from cinecue.adapters.bookmyshow import parse_showtimes_from_payload
from cinecue.engine import reset_monitor_state, run_check_once
from cinecue.models import ShowRecord
from cinecue.state_store import JsonStateStore, SqliteMonitorStore

FIXTURES = Path(__file__).parent / "fixtures"


def _sample_shows() -> list[ShowRecord]:
    payload = json.loads((FIXTURES / "bms_byvenue_sample.json").read_text(encoding="utf-8"))
    return parse_showtimes_from_payload(
        payload,
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
    )


def test_sqlite_success_then_failure_preserves_keys(tmp_path: Path):
    db = tmp_path / "monitor.db"
    store = SqliteMonitorStore(db)
    shows = _sample_shows()
    store.record_success("m1", "20261106", shows)
    keys_before = store.get_known_keys("m1", "20261106")
    assert keys_before == {s.show_key for s in shows}

    failures = store.record_failure("m1", "20261106", "network error")
    assert failures == 1
    keys_after = store.get_known_keys("m1", "20261106")
    assert keys_after == keys_before
    cached = store.get_last_shows("m1", "20261106")
    assert cached is not None
    assert len(cached) == len(shows)


def test_sqlite_failure_does_not_emit_added_on_engine(tmp_path: Path, monkeypatch):
    cfg_path = tmp_path / "monitor.yaml"
    db_path = tmp_path / "monitor.db"
    cfg_path.write_text(
        f"""
name: test-monitor
adapter: bookmyshow_venue
region_code: HYD
venue_code: ALUC
dates: ["20261106"]
movie_title_contains: Ramayana
database_path: {db_path.as_posix()}
""",
        encoding="utf-8",
    )
    shows = _sample_shows()
    adapter = MagicMock()
    adapter.fetch_shows.side_effect = [
        shows,
        RuntimeError("fetch failed"),
    ]

    with patch("cinecue.engine.get_adapter", return_value=adapter):
        first = run_check_once(cfg_path)[0]
        assert first.fetch_failed is False
        assert first.baseline_established is True
        assert len(first.shows) == 2

        second = run_check_once(cfg_path)[0]
        assert second.fetch_failed is True
        assert second.added == []
        assert second.consecutive_failures == 1
        assert second.shows_from_cache is True
        assert len(second.shows) == 2


def test_sqlite_import_from_legacy_json(tmp_path: Path):
    json_path = tmp_path / "legacy.json"
    legacy = JsonStateStore(json_path)
    legacy.set_known_keys("20261106", {"key-a", "key-b"})

    db = tmp_path / "monitor.db"
    store = SqliteMonitorStore(db)
    n = store.import_json_baseline("m1", legacy, ["20261106"])
    assert n == 1
    assert store.get_known_keys("m1", "20261106") == {"key-a", "key-b"}


def test_reset_monitor_state(tmp_path: Path):
    cfg_path = tmp_path / "monitor.yaml"
    db_path = tmp_path / "monitor.db"
    json_path = tmp_path / "legacy.json"
    JsonStateStore(json_path).set_known_keys("20261106", {"x"})
    cfg_path.write_text(
        f"""
name: reset-me
adapter: bookmyshow_venue
region_code: HYD
venue_code: ALUC
dates: ["20261106"]
movie_title_contains: Ramayana
database_path: {db_path.as_posix()}
state_path: {json_path.as_posix()}
""",
        encoding="utf-8",
    )
    store = SqliteMonitorStore(db_path)
    store.record_success("reset-me", "20261106", _sample_shows())
    reset_monitor_state(cfg_path)
    assert store.get_known_keys("reset-me", "20261106") is None
    assert not json_path.exists()
