from __future__ import annotations

from typing import Any

from cinecue.models import SeatAlertRecord
from cinecue.seat_change_detector import seat_availability_key


def build_layout_seats(
    seat_rows: list[dict[str, Any]],
    *,
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    """All seats in the hall (available + sold) for one theatre-wide map."""
    from cinecue.seat_monitor_helpers import (
        catalog_entry_for_area,
        selected_area_codes,
    )

    monitored_areas = selected_area_codes(config)
    if not seat_rows:
        return []

    out: list[dict[str, Any]] = []
    for row in seat_rows:
        area_code = str(row.get("area_code") or "")
        if not area_code:
            continue
        cat = catalog_entry_for_area(config, area_code) or {}
        r = str(row.get("row") or "")
        s = str(row.get("seat") or "")
        monitor_key = str(cat.get("monitor_key") or area_code)
        section_name = str(
            cat.get("name") or row.get("area") or area_code or monitor_key
        )
        out.append(
            {
                "row": r,
                "seat": s,
                "available": row.get("available") is True,
                "area_code": area_code,
                "section_monitor_key": monitor_key,
                "section_name": section_name,
                "monitored": area_code in monitored_areas if monitored_areas else False,
                "seat_key": seat_availability_key(area_code=area_code, row=r, seat=s),
            }
        )
    return out


def layout_seats_for_section(
    layout_seats: list[dict[str, Any]], section_monitor_key: str
) -> list[dict[str, Any]]:
    return [
        s
        for s in layout_seats
        if str(s.get("section_monitor_key") or "") == section_monitor_key
    ]


def alert_records_to_highlight_keys(records: list[SeatAlertRecord]) -> set[str]:
    return {r.seat_key for r in records}
