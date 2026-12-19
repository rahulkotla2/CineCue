from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from cinecue.adapters.bookmyshow_seat_layout import BookMyShowSeatLayoutAdapter
from cinecue.models import SeatAlertRecord, SeatCheckResult
from cinecue.notifications import try_dispatch_seat_notifications
from cinecue.seat_change_detector import diff_new_available_seats
from cinecue.seat_layout_data import build_layout_seats
from cinecue.seat_monitor_helpers import (
    build_seat_alert_records,
    current_available_seat_keys,
)
from cinecue.state_store import open_store


def run_seat_monitor_check(
    config: dict[str, Any],
    *,
    send_notifications: bool = True,
) -> SeatCheckResult:
    monitor_name = str(config.get("name", "monitor"))
    scope = str(config.get("session_id") or config["dates"][0])
    store = open_store(config)
    fetched_at = datetime.now(timezone.utc).isoformat()
    adapter = BookMyShowSeatLayoutAdapter()

    if not config.get("section_monitor_keys"):
        return SeatCheckResult(
            monitor_name=monitor_name,
            scope=scope,
            fetched_at=fetched_at,
            fetch_failed=True,
            fetch_error="No price sections selected for monitoring",
        )

    try:
        all_seats, meta = adapter.fetch_available_seats(config)
        areas_meta = meta.get("areas") if isinstance(meta.get("areas"), list) else None
        layout_seats = build_layout_seats(all_seats, config=config)
        from cinecue.seat_layout_structure import layout_area_order

        area_order = layout_area_order(
            areas_meta=areas_meta,
            layout_seats=layout_seats,
            catalog=config.get("section_catalog"),
        )
        available_records = build_seat_alert_records(all_seats, config=config)
        current_keys = current_available_seat_keys(available_records)
        previous_keys = store.get_known_seat_keys(monitor_name, scope)
        added_keys, baseline = diff_new_available_seats(current_keys, previous_keys)

        if previous_keys is None and not current_keys:
            return SeatCheckResult(
                monitor_name=monitor_name,
                scope=scope,
                fetched_at=fetched_at,
                fetch_failed=False,
                baseline_established=False,
                layout_seats=layout_seats,
                layout_area_order=area_order,
                available_seats=available_records,
            )

        store.record_seat_snapshot(monitor_name, scope, current_keys)

        by_key = {r.seat_key: r for r in available_records}
        added = [by_key[k] for k in sorted(added_keys) if k in by_key]

        result = SeatCheckResult(
            monitor_name=monitor_name,
            scope=scope,
            fetched_at=fetched_at,
            available_seats=available_records,
            added=added,
            layout_seats=layout_seats,
            layout_area_order=area_order,
            baseline_established=baseline and not added,
        )
    except Exception as exc:
        failures = store.record_seat_failure(monitor_name, scope, str(exc))
        return SeatCheckResult(
            monitor_name=monitor_name,
            scope=scope,
            fetched_at=fetched_at,
            fetch_failed=True,
            fetch_error=str(exc),
            consecutive_failures=failures,
        )

    if send_notifications:
        result = try_dispatch_seat_notifications(config, store, result)
    return result
