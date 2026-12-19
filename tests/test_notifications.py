from __future__ import annotations

from unittest.mock import patch

import pytest

from cinecue.models import CheckResult, ShowRecord
from cinecue.notifications import dispatch_notifications
from cinecue.notifiers.formatting import format_new_show_message
from cinecue.notifiers.telegram import TelegramConfigError, load_telegram_settings
from cinecue.state_store import SqliteMonitorStore


def _show(key: str = "k1") -> ShowRecord:
    return ShowRecord(
        show_key=key,
        venue_code="ALUC",
        date_code="20261106",
        movie_title="Ramayana",
        event_code="ET1",
        event_group="EG1",
        language="Telugu",
        format="IMAX 3D",
        show_time_label="07:30 PM",
        show_date_time="202611061930",
        session_id="s1",
        show_time_code="ST1",
        avail_status=3,
        screen_name="AUDI 1",
        booking_url="https://in.bookmyshow.com/example",
    )


def test_format_message_contains_booking_link():
    text = format_new_show_message(_show(), monitor_name="ramayana-aluc")
    assert "Ramayana" in text
    assert "ALUC" in text
    assert "Showtimes for" in text or "📆" in text or "Book on BookMyShow" in text
    assert "https://in.bookmyshow.com/example" in text


def test_telegram_disabled_returns_none():
    assert load_telegram_settings({}) is None
    assert (
        load_telegram_settings({"notifications": {"telegram": {"enabled": False}}})
        is None
    )


def test_telegram_enabled_requires_credentials(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    with pytest.raises(TelegramConfigError):
        load_telegram_settings({"notifications": {"telegram": {"enabled": True}}})


@patch("cinecue.notifications.send_telegram_message")
def test_dispatch_marks_ledger_after_send(mock_send, tmp_path):
    store = SqliteMonitorStore(tmp_path / "monitor.db")
    config = {
        "name": "m1",
        "notifications": {
            "telegram": {
                "enabled": True,
                "bot_token": "token",
                "chat_id": "123",
            }
        },
    }
    result = CheckResult(
        monitor_name="m1",
        date_code="20261106",
        fetched_at="now",
        added=[_show("k-new")],
    )
    out = dispatch_notifications(config, store, [result])
    assert out[0].notified_show_keys == ["k-new"]
    mock_send.assert_called_once()
    call_kwargs = mock_send.call_args.kwargs
    assert call_kwargs.get("parse_mode") == "HTML"
    assert store.was_notified("m1", "k-new")


@patch("cinecue.notifications.send_telegram_message")
def test_dispatch_skips_already_notified(mock_send, tmp_path):
    store = SqliteMonitorStore(tmp_path / "monitor.db")
    store.mark_notified("m1", ["k-new"])
    config = {
        "name": "m1",
        "notifications": {
            "telegram": {"enabled": True, "bot_token": "t", "chat_id": "1"}
        },
    }
    result = CheckResult(
        monitor_name="m1",
        date_code="20261106",
        fetched_at="now",
        added=[_show("k-new")],
    )
    out = dispatch_notifications(config, store, [result])
    assert out[0].notified_show_keys == []
    mock_send.assert_not_called()


@patch("cinecue.notifications.send_telegram_message", side_effect=Exception("fail"))
def test_dispatch_does_not_mark_on_send_failure(mock_send, tmp_path):
    from cinecue.notifiers.telegram import TelegramSendError

    mock_send.side_effect = TelegramSendError("network down")
    store = SqliteMonitorStore(tmp_path / "monitor.db")
    config = {
        "name": "m1",
        "notifications": {
            "telegram": {"enabled": True, "bot_token": "t", "chat_id": "1"}
        },
    }
    result = CheckResult(
        monitor_name="m1",
        date_code="20261106",
        fetched_at="now",
        added=[_show("k-new")],
    )
    out = dispatch_notifications(config, store, [result])
    assert out[0].notified_show_keys == []
    assert not store.was_notified("m1", "k-new")
