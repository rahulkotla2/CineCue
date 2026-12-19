from __future__ import annotations

import json
from pathlib import Path

import pytest

from cinecue.adapters.bookmyshow import parse_showtimes_from_payload
from cinecue.change_detector import diff_new_shows
from cinecue.state_store import JsonStateStore
from cinecue.url_safety import UnsafeUrlError, bookmyshow_venue_url, validate_https_url

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parse_all_movies_when_no_filter():
    payload = _load("bms_byvenue_sample.json")
    shows = parse_showtimes_from_payload(
        payload,
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="",
    )
    assert len(shows) == 3


def test_parse_ramayana_showtimes_when_filtered():
    payload = _load("bms_byvenue_sample.json")
    shows = parse_showtimes_from_payload(
        payload,
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
        venue_slug="allu-cinemas-kokapet",
    )
    assert len(shows) == 2
    keys = {s.show_key for s in shows}
    assert "ALUC:20261106:session:sess-rama-1" in keys
    assert shows[0].format == "IMAX 3D"
    assert shows[0].language == "Telugu"
    assert "buytickets/ALUC/20261106" in shows[0].booking_url
    assert "movie-hyd-ET00499999-MT/20261106" in shows[0].movie_booking_url


def test_diff_baseline_silent():
    payload = _load("bms_byvenue_sample.json")
    shows = parse_showtimes_from_payload(
        payload,
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
    )
    added, baseline = diff_new_shows(shows, previous_keys=None)
    assert baseline is True
    assert added == []


def test_diff_detects_new_show_slot():
    before = parse_showtimes_from_payload(
        _load("bms_byvenue_sample.json"),
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
    )
    after = parse_showtimes_from_payload(
        _load("bms_byvenue_new_show.json"),
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
    )
    previous = {s.show_key for s in before}
    added, baseline = diff_new_shows(after, previous)
    assert baseline is False
    assert len(added) == 1
    assert added[0].session_id == "sess-rama-3"
    assert added[0].show_time_label == "02:15 AM"


def test_state_store_roundtrip(tmp_path: Path):
    store = JsonStateStore(tmp_path / "state.json")
    assert store.get_known_keys("20261106") is None
    store.set_known_keys("20261106", {"a", "b"})
    assert store.get_known_keys("20261106") == {"a", "b"}


def test_bookmyshow_venue_url_allowlist():
    url = bookmyshow_venue_url("HYD", "allu-cinemas-kokapet", "ALUC", "20261106")
    assert url.startswith("https://in.bookmyshow.com/")


def test_blocks_non_https():
    with pytest.raises(UnsafeUrlError):
        validate_https_url("http://in.bookmyshow.com/")


def test_avail_status_change_does_not_add_show():
    """Price/availability-only changes should not create new keys."""
    payload = _load("bms_byvenue_sample.json")
    shows = parse_showtimes_from_payload(
        payload,
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
    )
    mutated = json.loads(json.dumps(_load("bms_byvenue_sample.json")))
    st = mutated["ShowDetails"][0]["Event"][1]["ChildEvents"][0]["ShowTimes"][1]
    st["AvailStatus"] = 3
    shows2 = parse_showtimes_from_payload(
        mutated,
        venue_code="ALUC",
        date_code="20261106",
        region_code="HYD",
        movie_title_contains="Ramayana",
    )
    added, _ = diff_new_shows(shows2, {s.show_key for s in shows})
    assert added == []
