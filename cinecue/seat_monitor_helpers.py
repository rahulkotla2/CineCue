from __future__ import annotations

from typing import Any

from cinecue.models import SeatAlertRecord
from cinecue.seat_change_detector import seat_availability_key


def selected_area_codes(config: dict[str, Any]) -> set[str]:
    keys = set(config.get("section_monitor_keys") or [])
    if not keys:
        return set()
    out: set[str] = set()
    for row in config.get("section_catalog") or []:
        if not isinstance(row, dict):
            continue
        mk = str(row.get("monitor_key") or "")
        code = str(row.get("area_cat_code") or row.get("area_code") or "")
        if mk in keys and code:
            out.add(code)
    return out


def catalog_entry_for_area(
    config: dict[str, Any], area_code: str
) -> dict[str, Any] | None:
    for row in config.get("section_catalog") or []:
        row_code = str(row.get("area_cat_code") or row.get("area_code") or "")
        if row_code == str(area_code):
            return row
    return None


def _format_show_date_label(config: dict[str, Any]) -> str:
    dates = config.get("dates") or []
    if not dates:
        return ""
    code = str(dates[0])
    if len(code) == 8 and code.isdigit():
        d, m, y = code[6:8], code[4:6], code[0:4]
        return f"{d}/{m}/{y}"
    return code


def build_seat_alert_records(
    seat_rows: list[dict[str, Any]],
    *,
    config: dict[str, Any],
    only_available: bool = True,
) -> list[SeatAlertRecord]:
    areas = selected_area_codes(config)
    if not areas:
        return []

    ctx = config.get("show_context") or {}
    event_title = str(ctx.get("event_title") or "")
    show_time = str(ctx.get("show_time") or "")
    venue_name = str(
        ctx.get("venue_name") or config.get("venue_label") or config.get("venue_code") or ""
    )
    language = str(ctx.get("language") or "")
    show_date_label = _format_show_date_label(config)
    booking_url = str(config.get("source_url") or "")

    records: list[SeatAlertRecord] = []
    for row in seat_rows:
        if only_available and row.get("available") is not True:
            continue
        area_code = str(row.get("area_code") or "")
        if area_code not in areas:
            continue
        cat = catalog_entry_for_area(config, area_code) or {}
        monitor_key = str(cat.get("monitor_key") or "")
        section_name = str(cat.get("name") or row.get("area") or monitor_key)
        price = str(cat.get("price") or "")
        r = str(row.get("row") or "")
        s = str(row.get("seat") or "")
        key = seat_availability_key(area_code=area_code, row=r, seat=s)
        records.append(
            SeatAlertRecord(
                seat_key=key,
                row=r,
                seat=s,
                section_name=section_name,
                section_monitor_key=monitor_key,
                area_code=area_code,
                price=price,
                booking_url=booking_url,
                event_title=event_title,
                show_time_label=show_time,
                venue_name=venue_name,
                show_date_label=show_date_label,
                language=language,
            )
        )
    records.sort(key=lambda x: (x.section_name, x.row, int(x.seat) if x.seat.isdigit() else x.seat))
    return records


def current_available_seat_keys(records: list[SeatAlertRecord]) -> set[str]:
    return {r.seat_key for r in records}
