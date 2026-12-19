from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LayoutSectionBlock:
    area_code: str
    section_name: str
    section_monitor_key: str
    monitored: bool
    seats: list[dict[str, Any]]


def layout_area_order(
    *,
    areas_meta: list[dict[str, Any]] | None,
    layout_seats: list[dict[str, Any]],
    catalog: list[dict[str, Any]] | None = None,
) -> list[str]:
    """BMS hall order: first area in GETSEATLAYOUT = back row band, last = nearest screen."""
    if areas_meta:
        order = [
            str(a.get("area_code") or "").strip()
            for a in areas_meta
            if str(a.get("area_code") or "").strip()
        ]
        if order:
            return order

    present = {str(s.get("area_code") or "") for s in layout_seats}
    present.discard("")

    if catalog:
        from_catalog = [
            str(row.get("area_cat_code") or row.get("area_code") or "").strip()
            for row in catalog
            if isinstance(row, dict)
        ]
        ordered = [c for c in from_catalog if c in present]
        if ordered:
            tail = [c for c in sorted(present) if c not in ordered]
            return ordered + tail

    seen: list[str] = []
    for seat in layout_seats:
        ac = str(seat.get("area_code") or "")
        if ac and ac not in seen:
            seen.append(ac)
    return seen


def build_row_grid(seats: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    rows_order: list[str] = []
    by_row: dict[str, list[dict[str, Any]]] = {}
    for seat in seats:
        row = str(seat.get("row") or "")
        if row not in by_row:
            rows_order.append(row)
            by_row[row] = []
        by_row[row].append(seat)
    return [(r, by_row[r]) for r in rows_order]


def build_section_blocks(
    layout_seats: list[dict[str, Any]],
    area_order: list[str],
) -> list[LayoutSectionBlock]:
    by_area: dict[str, list[dict[str, Any]]] = {}
    meta: dict[str, tuple[str, str, bool]] = {}
    for seat in layout_seats:
        ac = str(seat.get("area_code") or "")
        if not ac:
            continue
        by_area.setdefault(ac, []).append(seat)
        if ac not in meta:
            meta[ac] = (
                str(seat.get("section_name") or ac),
                str(seat.get("section_monitor_key") or ac),
                seat.get("monitored") is not False,
            )

    blocks: list[LayoutSectionBlock] = []
    seen: set[str] = set()
    for ac in area_order:
        if ac not in by_area or ac in seen:
            continue
        seen.add(ac)
        name, mk, monitored = meta.get(ac, (ac, ac, False))
        blocks.append(
            LayoutSectionBlock(
                area_code=ac,
                section_name=name,
                section_monitor_key=mk,
                monitored=monitored,
                seats=by_area[ac],
            )
        )
    for ac in sorted(by_area.keys()):
        if ac in seen:
            continue
        name, mk, monitored = meta.get(ac, (ac, ac, False))
        blocks.append(
            LayoutSectionBlock(
                area_code=ac,
                section_name=name,
                section_monitor_key=mk,
                monitored=monitored,
                seats=by_area[ac],
            )
        )
    return blocks
