from __future__ import annotations

import json
from pathlib import Path

from cinecue.bms_page import (
    looks_like_venue_showtimes_page,
    venue_query_data_from_initial_state,
    venue_showtimes_payload_ready,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_venue_showtimes_payload_ready_from_fixture():
    payload = json.loads((FIXTURES / "bms_byvenue_sample.json").read_text())
    assert venue_showtimes_payload_ready(payload)


def test_looks_like_requires_matching_venue_and_date_in_state():
    payload = json.loads((FIXTURES / "bms_byvenue_sample.json").read_text())
    state = {
        "venueShowtimesFunctionalApi": {
            "queries": {
                "getShowtimesByVenue-ALUC-20261105": {"data": payload},
            }
        }
    }
    html = f"<html><script>window.__INITIAL_STATE__ = {json.dumps(state)};</script></html>"
    assert not looks_like_venue_showtimes_page(
        html, venue_code="ALUC", date_code="20261106"
    )
    state["venueShowtimesFunctionalApi"]["queries"][
        "getShowtimesByVenue-ALUC-20261106"
    ] = {"data": payload}
    html_ok = f"<html><script>window.__INITIAL_STATE__ = {json.dumps(state)};</script></html>"
    assert looks_like_venue_showtimes_page(
        html_ok, venue_code="ALUC", date_code="20261106"
    )


def test_venue_query_data_fuzzy_match():
    state = {
        "venueShowtimesFunctionalApi": {
            "queries": {
                "getShowtimesByVenue-ALUC-20261106": {
                    "data": {"ShowDetails": []},
                }
            }
        }
    }
    data = venue_query_data_from_initial_state(state, "ALUC", "20261106")
    assert data == {"ShowDetails": []}
    assert not venue_showtimes_payload_ready(data)
