from cinecue.models import SeatAlertRecord
from cinecue.notifiers.seat_formatting import format_seat_batch_message


def _seat(**kwargs) -> SeatAlertRecord:
    base = dict(
        seat_key="a:P:1",
        row="P",
        seat="1",
        section_name="3D GOLD.",
        section_monitor_key="GOLD",
        area_code="x",
        price="395",
        booking_url="https://in.bookmyshow.com/seat-layout/one",
        event_title="Ramayana",
        show_time_label="10:30 AM",
        venue_name="PVR: Forum, Hyderabad",
        show_date_label="06/11/2026",
        language="Telugu",
    )
    base.update(kwargs)
    return SeatAlertRecord(**base)


def test_batch_one_booking_link_for_multiple_seats():
    msg = format_seat_batch_message(
        [
            _seat(seat_key="a:P:1", seat="1"),
            _seat(seat_key="a:P:2", seat="2"),
            _seat(seat_key="a:Q:3", row="Q", seat="3", section_name="3D PLATINUM"),
        ],
        monitor_name="test",
        use_html=False,
    )
    assert msg.count("https://in.bookmyshow.com/seat-layout/one") == 1
    assert "Telugu" in msg
    assert "06/11/2026" in msg
    assert "10:30 AM" in msg
    assert "PVR: Forum" in msg
    assert "3 seats available" in msg


def test_batch_html_includes_context_once():
    html = format_seat_batch_message(
        [_seat(seat_key="a:P:1"), _seat(seat_key="a:P:2", seat="2")],
        monitor_name="m",
        use_html=True,
    )
    assert html.count("<a href=") == 1
    assert "🗣" in html or "Telugu" in html
    assert "📅" in html
