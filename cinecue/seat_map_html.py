from __future__ import annotations

import html
from typing import Any

from cinecue.seat_layout_structure import (
    build_row_grid,
    build_section_blocks,
    layout_area_order,
)

SEAT_GAP = 2


def _format_seat_marker(seat: dict[str, Any]) -> str:
    r = str(seat.get("row") or "").strip()
    s = str(seat.get("seat") or "").strip()
    if r and s:
        return f"{r}·{s}"
    return s or r or "?"


def _hall_stats(seats: list[dict[str, Any]]) -> tuple[int, int, int]:
    monitored = [s for s in seats if s.get("monitored") is not False]
    avail = sum(1 for s in monitored if s.get("available") is True)
    sold = len(monitored) - avail
    sections = len({s.get("area_code") for s in seats if s.get("area_code")})
    return avail, sold, sections


def _row_width(n_seats: int, cell: int, gap: int = SEAT_GAP) -> int:
    if n_seats <= 0:
        return 0
    return n_seats * (cell + gap) - gap


def _compute_cell_and_max_row_w(blocks: list[Any]) -> tuple[int, int]:
    """Match frontend TheatreSeatMap compact sizing."""
    max_w = 40
    gap = SEAT_GAP
    for block in blocks:
        for _, row_seats in build_row_grid(block.seats):
            max_w = max(max_w, _row_width(len(row_seats), 10, gap))
    cell = max(7, min(11, int(520 / max(max_w / 11, 1))))
    max_row_w = 40
    for block in blocks:
        for _, row_seats in build_row_grid(block.seats):
            max_row_w = max(max_row_w, _row_width(len(row_seats), cell, gap))
    return cell, max_row_w


def _seat_inline_style(seat: dict[str, Any], highlight_keys: set[str]) -> str:
    key = str(seat.get("seat_key") or "")
    hi = key in highlight_keys
    monitored = seat.get("monitored") is not False
    available = seat.get("available") is True
    if hi:
        return "background:#fbbf24;border:1.5px solid #fde68a"
    if not monitored:
        if available:
            return "background:#475569;border:1px solid #64748b"
        return "background:#27272a;border:1px solid #3f3f46"
    if available:
        return "background:#059669;border:1px solid rgba(16,185,129,0.8)"
    return "background:#52525b;border:1px solid #71717a"


def build_theatre_map_html(
    *,
    title: str,
    seats: list[dict[str, Any]],
    blocks: list[Any],
    highlight_keys: set[str],
    avail: int,
    sold: int,
    section_count: int,
) -> str:
    cell, max_row_w = _compute_cell_and_max_row_w(blocks)
    marker_parts = []
    for k in sorted(highlight_keys):
        for s in seats:
            if str(s.get("seat_key") or "") == k:
                marker_parts.append(_format_seat_marker(s))
                break

    parts: list[str] = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<style>",
        "*{box-sizing:border-box;margin:0;padding:0}",
        "body{background:#09090b;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;"
        "color:#a1a1aa;padding:16px;-webkit-font-smoothing:antialiased}",
        "#hall-map{width:720px}",
        ".title{font-size:16px;font-weight:600;color:#fafafa;margin-bottom:6px}",
        ".sub{font-size:11px;line-height:1.45;color:#a1a1aa;margin-bottom:12px}",
        ".sub strong{color:#fafafa;font-weight:600}",
        ".card{border:1px solid #3f3f46;border-radius:8px;padding:12px;background:#0c0c0e}",
        ".section-title{font-size:12px;font-weight:600;color:#fafafa;margin:0 0 8px}",
        ".section-title.dim{color:#a1a1aa}",
        ".tag-w{font-weight:400;color:#34d399}",
        ".tag-n{font-weight:400;color:#a1a1aa}",
        ".row{display:flex;align-items:center;gap:8px;margin-bottom:2px}",
        ".row-label{width:36px;flex-shrink:0;text-align:right;font-size:14px;font-weight:700;"
        "color:#f4f4f5;font-variant-numeric:tabular-nums;line-height:1}",
        ".seats-wrap{flex:1;display:flex;justify-content:center;min-width:0}",
        ".seats{display:flex;gap:2px}",
        ".seat{position:relative;border-radius:2px;flex-shrink:0}",
        ".seat-num{position:absolute;inset:0;display:flex;align-items:center;"
        "justify-content:center;font-weight:700;color:#18181b;line-height:1}",
        ".divider{border-top:1px solid rgba(63,63,70,0.8);margin:12px 0}",
        ".screen{margin-top:16px;padding:8px 12px;text-align:center;background:#27272a;"
        "border:1px solid #52525b;border-radius:6px;color:#d4d4d8;font-size:12px;font-weight:500}",
        ".legend{margin-top:10px;display:flex;flex-wrap:wrap;gap:10px 14px;font-size:10px;color:#a1a1aa}",
        ".legend span{display:inline-flex;align-items:center;gap:4px}",
        ".sw{width:10px;height:10px;border-radius:2px;display:inline-block}",
        "</style></head><body><div id='hall-map'>",
        f"<div class='title'>{html.escape(title[:80])}</div>",
        f"<div class='sub'>{section_count} price sections (BMS order) · "
        f"monitored: {avail} available, {sold} sold · top = back of hall · "
        f"<strong>screen at bottom</strong></div>",
        "<div class='card'>",
    ]

    for bi, block in enumerate(blocks):
        if bi:
            parts.append("<div class='divider'></div>")
        st_class = "section-title" if block.monitored else "section-title dim"
        tag = (
            "<span class='tag-w'>· watching</span>"
            if block.monitored
            else "<span class='tag-n'>· not monitored</span>"
        )
        parts.append(
            f"<div class='{st_class}'>{html.escape(block.section_name[:56])}{tag}</div>"
        )
        parts.append("<div>")
        for row_label, row_seats in build_row_grid(block.seats):
            rw = _row_width(len(row_seats), cell)
            parts.append("<div class='row'>")
            parts.append(
                f"<span class='row-label'>{html.escape(str(row_label)[:6])}</span>"
            )
            parts.append(
                f"<div class='seats-wrap' style='max-width:{max_row_w + 8}px'>"
            )
            parts.append(f"<div class='seats' style='width:{rw}px'>")
            for seat in row_seats:
                key = str(seat.get("seat_key") or "")
                hi = key in highlight_keys
                style = _seat_inline_style(seat, highlight_keys)
                parts.append(
                    f"<div class='seat' style='width:{cell}px;height:{cell}px;{style}'>"
                )
                if hi and cell >= 8:
                    fs = max(6, cell * 0.38)
                    sn = html.escape(str(seat.get("seat") or "")[:4])
                    parts.append(
                        f"<span class='seat-num' style='font-size:{fs}px'>{sn}</span>"
                    )
                parts.append("</div>")
            parts.append("</div></div></div>")
        parts.append("</div>")

    parts.append(
        "<div class='screen'>SCREEN — this way</div></div>"
        "<div class='legend'>"
        "<span><i class='sw' style='background:#059669'></i>Available (watching)</span>"
        "<span><i class='sw' style='background:#52525b'></i>Sold (watching)</span>"
        "<span><i class='sw' style='background:#475569'></i>Other sections</span>"
    )
    if marker_parts:
        parts.append(
            "<span><i class='sw' style='background:#fbbf24'></i>New: "
            + html.escape(", ".join(marker_parts[:8]))
            + "</span>"
        )
    parts.append("</div></div></body></html>")
    return "".join(parts)


def render_theatre_map_html_png(
    seats: list[dict[str, Any]],
    *,
    title: str,
    highlight_keys: set[str] | None = None,
    area_order: list[str] | None = None,
    areas_meta: list[dict[str, Any]] | None = None,
    catalog: list[dict[str, Any]] | None = None,
) -> bytes:
    """Screenshot the same HTML layout as the web UI (Playwright)."""
    from playwright.sync_api import sync_playwright

    highlight_keys = highlight_keys or set()
    order = area_order or layout_area_order(
        areas_meta=areas_meta, layout_seats=seats, catalog=catalog
    )
    blocks = build_section_blocks(seats, order)
    if not blocks:
        raise ValueError("No layout blocks")

    avail, sold, section_count = _hall_stats(seats)
    doc = build_theatre_map_html(
        title=title,
        seats=seats,
        blocks=blocks,
        highlight_keys=highlight_keys,
        avail=avail,
        sold=sold,
        section_count=section_count,
    )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": 760, "height": 1200},
                device_scale_factor=2,
            )
            page.set_content(doc, wait_until="load")
            page.wait_for_timeout(80)
            root = page.locator("#hall-map")
            png = root.screenshot(type="png")
            if not png:
                raise RuntimeError("empty screenshot")
            return png
        finally:
            browser.close()
