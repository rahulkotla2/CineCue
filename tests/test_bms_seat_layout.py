from cinecue.bms_seat_layout import (
    available_seats,
    parse_legacy_pipe_layout,
    parse_seat_layout_url,
)

SAMPLE_ROW = "1:A:A201:A202:A117:A000"


def test_parse_legacy_pipe_layout():
    seats = parse_legacy_pipe_layout(SAMPLE_ROW)
    by_seat = {s["seat"]: s for s in seats}
    assert by_seat["1"]["available"] is False  # A201 status 2
    assert by_seat["17"]["available"] is True  # A117 status 1
    assert "00" not in by_seat


def test_parse_seat_layout_url():
    u = (
        "https://in.bookmyshow.com/movies/HYD/seat-layout/"
        "ET00523252/ALUC/6709/20261106"
    )
    parts = parse_seat_layout_url(u)
    assert parts["session_id"] == "6709"
    assert parts["venue_code"] == "ALUC"


def test_available_seats_filter():
    seats = [
        {"row": "A", "seat": "1", "available": True},
        {"row": "A", "seat": "2", "available": False},
    ]
    assert len(available_seats(seats)) == 1
