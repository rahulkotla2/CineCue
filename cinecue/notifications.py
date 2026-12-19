from __future__ import annotations

import time

from cinecue.models import CheckResult, SeatCheckResult
from cinecue.notifiers.formatting import format_batch_message
from cinecue.notifiers.seat_formatting import format_seat_batch_message
from cinecue.notifiers.telegram import (
    TelegramConfigError,
    TelegramSendError,
    load_telegram_settings,
    send_telegram_message,
    send_telegram_photo,
)
from cinecue.state_store import SqliteMonitorStore


def dispatch_notifications(
    config: dict,
    store: SqliteMonitorStore,
    results: list[CheckResult],
) -> list[CheckResult]:
    settings = load_telegram_settings(config)
    if settings is None:
        return results

    venue_label = config.get("venue_label")
    monitor_name = str(config.get("name", "monitor"))
    updated: list[CheckResult] = []

    for result in results:
        if result.fetch_failed or not result.added:
            updated.append(result)
            continue

        pending = store.filter_unnotified(monitor_name, result.added)
        if not pending:
            result.notified_show_keys = []
            updated.append(result)
            continue

        message = format_batch_message(
            pending,
            monitor_name=monitor_name,
            venue_label=venue_label,
            use_html=True,
        )
        try:
            send_telegram_message(settings, message, parse_mode="HTML")
        except TelegramSendError as exc:
            result.notification_errors = [str(exc)]
            result.notified_show_keys = []
            updated.append(result)
            continue

        store.mark_notified(monitor_name, [s.show_key for s in pending])
        result.notified_show_keys = [s.show_key for s in pending]
        result.notification_errors = []
        updated.append(result)

    return updated


def dispatch_seat_notifications(
    config: dict,
    store: SqliteMonitorStore,
    result: SeatCheckResult,
) -> SeatCheckResult:
    settings = load_telegram_settings(config)
    if settings is None:
        return result

    monitor_name = str(config.get("name", "monitor"))
    if result.fetch_failed or not result.added:
        return result

    pending = store.filter_unnotified_seats(monitor_name, result.added)
    if not pending:
        result.notified_seat_keys = []
        return result

    html_msg = format_seat_batch_message(
        pending, monitor_name=monitor_name, use_html=True
    )
    warnings: list[str] = []
    delivered = False

    try:
        from cinecue.seat_map import render_alert_maps_for_seats
    except ImportError:
        render_alert_maps_for_seats = None  # type: ignore[misc, assignment]

    layout = result.layout_seats or []
    maps: list[tuple[str, bytes]] = []
    if layout and render_alert_maps_for_seats:
        maps = render_alert_maps_for_seats(
            layout,
            pending,
            focus_on_highlights=False,
            area_order=result.layout_area_order or None,
            catalog=config.get("section_catalog"),
        )

    if maps:
        from cinecue.seat_map import seat_markers_for_alerts

        alert_keys = {s.seat_key for s in pending}
        markers = seat_markers_for_alerts(layout, alert_keys)
        marker_line = ", ".join(markers) if markers else ""
        for idx, (_section_title, png) in enumerate(maps):
            cap_lines = [html_msg]
            if marker_line:
                cap_lines.append(f"\n📍 On map (yellow): {marker_line}")
            cap_lines.append("\n🎬 Hall map · yellow = new seat(s)")
            caption = "\n".join(cap_lines)[:1024]
            try:
                send_telegram_photo(
                    settings, png, caption=caption, parse_mode="HTML"
                )
                delivered = True
            except TelegramSendError as exc:
                warnings.append(f"Seat map image: {exc}")
            if idx < len(maps) - 1:
                time.sleep(1.0)

    if not delivered:
        try:
            send_telegram_message(settings, html_msg, parse_mode="HTML")
            delivered = True
        except TelegramSendError as exc:
            result.notification_errors = warnings + [str(exc)]
            result.notified_seat_keys = []
            return result
    elif warnings:
        try:
            send_telegram_message(
                settings,
                html_msg + "\n\n<i>(Map image failed — see text above.)</i>",
                parse_mode="HTML",
            )
        except TelegramSendError:
            pass

    if not delivered:
        result.notification_errors = warnings or ["Telegram delivery failed"]
        result.notified_seat_keys = []
        return result

    store.mark_notified(monitor_name, [s.seat_key for s in pending])
    result.notified_seat_keys = [s.seat_key for s in pending]
    result.notification_errors = warnings
    return result


def try_dispatch_seat_notifications(
    config: dict,
    store: SqliteMonitorStore,
    result: SeatCheckResult,
) -> SeatCheckResult:
    try:
        return dispatch_seat_notifications(config, store, result)
    except TelegramConfigError as exc:
        if result.added and not result.fetch_failed:
            result.notification_errors = [str(exc)]
        return result


def try_dispatch_notifications(
    config: dict,
    store: SqliteMonitorStore,
    results: list[CheckResult],
) -> list[CheckResult]:
    try:
        return dispatch_notifications(config, store, results)
    except TelegramConfigError as exc:
        for result in results:
            if result.added and not result.fetch_failed:
                result.notification_errors = [str(exc)]
        return results
