from __future__ import annotations

import io
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from cinecue.seat_layout_data import alert_records_to_highlight_keys
from cinecue.seat_layout_structure import (
    build_row_grid,
    build_section_blocks,
    layout_area_order,
)

MAX_MAP_WIDTH = 1400
MAX_MAP_HEIGHT = 2600
MIN_CELL = 3
MAX_CELL = 11
BLOCK_GAP = 14
SCREEN_BAR_H = 26
ROW_LABEL_W = 48


def _format_seat_marker(seat: dict[str, Any]) -> str:
    r = str(seat.get("row") or "").strip()
    s = str(seat.get("seat") or "").strip()
    if r and s:
        return f"{r}·{s}"
    return s or r or "?"


def _draw_row_label(
    draw: ImageDraw.ImageDraw,
    *,
    pad: int,
    row_label_w: int,
    y: int,
    cell: int,
    row_label: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> None:
    text = row_label[:6]
    tw = draw.textlength(text, font=font)
    tx = pad + row_label_w - tw - 2
    ty = y + max(0, (cell - 12) // 2)
    draw.text((tx, ty), text, fill=(244, 244, 245), font=font)


def _draw_highlight_seat(
    draw: ImageDraw.ImageDraw,
    *,
    x: int,
    y: int,
    cell: int,
    seat: dict[str, Any],
    font_sm: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> None:
    draw.rectangle([x - 1, y - 1, x + cell + 1, y + cell + 1], outline=(253, 224, 71), width=2)
    sn = str(seat.get("seat") or "")[:4]
    if cell >= 6 and sn:
        tw = draw.textlength(sn, font=font_sm)
        draw.text(
            (x + (cell - tw) / 2, y + max(0, (cell - 9) // 2)),
            sn,
            fill=(24, 24, 27),
            font=font_sm,
        )


def _count_stats(seats: list[dict[str, Any]]) -> tuple[int, int, int]:
    monitored = [s for s in seats if s.get("monitored") is not False]
    avail = sum(1 for s in monitored if s.get("available") is True)
    sold = len(monitored) - avail
    sections = len({s.get("area_code") for s in seats if s.get("area_code")})
    return avail, sold, sections


def _pick_fonts(cell: int):
    try:
        title = ImageFont.truetype("arial.ttf", max(11, cell + 2))
        body = ImageFont.truetype("arial.ttf", max(9, cell))
        sm = ImageFont.truetype("arial.ttf", max(8, cell - 1))
        return title, body, sm
    except OSError:
        d = ImageFont.load_default()
        return d, d, d


def _seat_colors(
    seat: dict[str, Any], highlight_keys: set[str]
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    key = str(seat.get("seat_key") or "")
    monitored = seat.get("monitored") is not False
    available = seat.get("available") is True
    if key in highlight_keys:
        return (250, 204, 21), (253, 224, 71)
    if not monitored:
        if available:
            return (58, 68, 92), (88, 98, 122)
        return (36, 38, 48), (58, 60, 72)
    if available:
        return (34, 197, 94), (74, 222, 128)
    return (52, 52, 58), (82, 82, 91)


def _row_width(row_seats: list[dict[str, Any]], cell: int, gap: int) -> int:
    if not row_seats:
        return 0
    return len(row_seats) * (cell + gap) - gap


def _measure_blocks(
    blocks: list[Any],
    cell: int,
    gap: int,
    row_label_w: int,
) -> tuple[int, int, int]:
    """Return (content_width, content_height, max_row_width)."""
    max_row_w = 0
    content_h = 0
    for bi, block in enumerate(blocks):
        if bi:
            content_h += BLOCK_GAP
        content_h += 20  # section title
        grid = build_row_grid(block.seats)
        row_h = cell + gap
        for _, row_seats in grid:
            max_row_w = max(max_row_w, _row_width(row_seats, cell, gap))
            content_h += row_h
    content_w = row_label_w + max_row_w
    return content_w, content_h, max_row_w


def render_theatre_map_pillow_png(
    seats: list[dict[str, Any]],
    *,
    title: str,
    highlight_keys: set[str] | None = None,
    area_order: list[str] | None = None,
    areas_meta: list[dict[str, Any]] | None = None,
    catalog: list[dict[str, Any]] | None = None,
) -> bytes:
    """Pillow fallback when Playwright HTML capture is unavailable."""
    highlight_keys = highlight_keys or set()
    order = area_order or layout_area_order(
        areas_meta=areas_meta, layout_seats=seats, catalog=catalog
    )
    blocks = build_section_blocks(seats, order)

    if not blocks:
        img = Image.new("RGB", (320, 120), color=(24, 24, 27))
        draw = ImageDraw.Draw(img)
        draw.text((16, 48), "No layout data", fill=(161, 161, 170))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    gap = 2
    row_label_w = ROW_LABEL_W
    pad = 14
    header_h = 52
    legend_h = 30

    cell = MAX_CELL
    while cell >= MIN_CELL:
        _, content_h, _ = _measure_blocks(blocks, cell, gap, row_label_w)
        width = pad * 2 + row_label_w + max(
            _measure_blocks(blocks, cell, gap, row_label_w)[2], 40
        )
        height = (
            pad * 2
            + header_h
            + content_h
            + BLOCK_GAP
            + SCREEN_BAR_H
            + legend_h
        )
        if width <= MAX_MAP_WIDTH and height <= MAX_MAP_HEIGHT:
            break
        cell -= 1
    else:
        cell = MIN_CELL

    _, content_h, max_row_w = _measure_blocks(blocks, cell, gap, row_label_w)
    width = int(pad * 2 + row_label_w + max(max_row_w, 40))
    height = int(
        pad * 2 + header_h + content_h + BLOCK_GAP + SCREEN_BAR_H + legend_h
    )

    avail, sold, section_count = _count_stats(seats)
    title_font, font, font_sm = _pick_fonts(cell)
    try:
        row_font = ImageFont.truetype("arialbd.ttf", max(13, cell + 1))
    except OSError:
        row_font = font

    img = Image.new("RGB", (width, height), color=(24, 24, 27))
    draw = ImageDraw.Draw(img)

    draw.text((pad, pad), title[:72], fill=(250, 250, 250), font=title_font)
    sub = (
        f"{section_count} sections · monitored {avail} avail · {sold} sold · "
        "top = back · bottom = near screen"
    )
    draw.text((pad, pad + 18), sub, fill=(161, 161, 170), font=font_sm)

    y = pad + header_h
    row_h = cell + gap
    grid_left = pad + row_label_w

    for bi, block in enumerate(blocks):
        if bi:
            y += BLOCK_GAP // 2
            draw.line(
                [(pad, y), (width - pad, y)],
                fill=(63, 63, 70),
                width=1,
            )
            y += BLOCK_GAP // 2

        label = block.section_name[:48]
        if block.monitored:
            label += " · watching"
        else:
            label += " · not monitored"
        draw.text((pad, y), label, fill=(212, 212, 216), font=font_sm)
        y += 18

        grid = build_row_grid(block.seats)
        for row_label, row_seats in grid:
            row_w = _row_width(row_seats, cell, gap)
            x = grid_left + max(0, (max_row_w - row_w) // 2)
            _draw_row_label(
                draw,
                pad=pad,
                row_label_w=row_label_w,
                y=y,
                cell=cell,
                row_label=row_label,
                font=row_font,
            )
            for seat in row_seats:
                key = str(seat.get("seat_key") or "")
                highlighted = key in highlight_keys
                fill, outline = _seat_colors(seat, highlight_keys)
                draw.rectangle([x, y, x + cell, y + cell], fill=fill, outline=outline)
                if highlighted:
                    _draw_highlight_seat(
                        draw, x=x, y=y, cell=cell, seat=seat, font_sm=font_sm
                    )
                x += cell + gap
            y += row_h

    screen_y = y + BLOCK_GAP // 2
    bar_x0 = pad
    bar_x1 = width - pad
    draw.rounded_rectangle(
        [bar_x0, screen_y, bar_x1, screen_y + SCREEN_BAR_H],
        radius=4,
        fill=(39, 39, 42),
        outline=(82, 82, 91),
    )
    screen_label = "SCREEN — this way"
    sw = draw.textlength(screen_label, font=font_sm)
    draw.text(
        (width // 2 - sw / 2, screen_y + 6),
        screen_label,
        fill=(161, 161, 170),
        font=font_sm,
    )

    ly = height - legend_h + 4
    lx = pad
    for color, label, step in (
        ((34, 197, 94), "Avail (watch)", 0),
        ((52, 52, 58), "Sold (watch)", 108),
        ((58, 68, 92), "Other sect.", 198),
        ((250, 204, 21), "New seat #", 288),
    ):
        draw.rectangle([lx + step, ly, lx + step + 10, ly + 10], fill=color)
        draw.text((lx + step + 14, ly - 1), label, fill=(161, 161, 170), font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_theatre_map_png(
    seats: list[dict[str, Any]],
    *,
    title: str,
    highlight_keys: set[str] | None = None,
    area_order: list[str] | None = None,
    areas_meta: list[dict[str, Any]] | None = None,
    catalog: list[dict[str, Any]] | None = None,
    prefer_ui_html: bool = True,
) -> bytes:
    """Telegram / export: UI-identical HTML screenshot when possible."""
    if prefer_ui_html:
        try:
            from cinecue.seat_map_html import render_theatre_map_html_png

            return render_theatre_map_html_png(
                seats,
                title=title,
                highlight_keys=highlight_keys,
                area_order=area_order,
                areas_meta=areas_meta,
                catalog=catalog,
            )
        except Exception:
            pass
    return render_theatre_map_pillow_png(
        seats,
        title=title,
        highlight_keys=highlight_keys,
        area_order=area_order,
        areas_meta=areas_meta,
        catalog=catalog,
    )


def render_section_map_png(
    seats: list[dict[str, Any]],
    *,
    title: str,
    highlight_keys: set[str] | None = None,
    focus_on_highlights: bool = False,
    area_order: list[str] | None = None,
    areas_meta: list[dict[str, Any]] | None = None,
    catalog: list[dict[str, Any]] | None = None,
) -> bytes:
    del focus_on_highlights
    return render_theatre_map_png(
        seats,
        title=title,
        highlight_keys=highlight_keys,
        area_order=area_order,
        areas_meta=areas_meta,
        catalog=catalog,
    )


def render_alert_maps_for_seats(
    layout_seats: list[dict[str, Any]],
    alerts: list[Any],
    *,
    focus_on_highlights: bool = False,
    area_order: list[str] | None = None,
    catalog: list[dict[str, Any]] | None = None,
) -> list[tuple[str, bytes]]:
    del focus_on_highlights
    if not layout_seats or not alerts:
        return []
    keys = alert_records_to_highlight_keys(alerts)
    title = "Hall seat map"
    if alerts:
        title = f"{getattr(alerts[0], 'event_title', '') or 'Show'} — new seats".strip()
    order = area_order or layout_area_order(
        areas_meta=None, layout_seats=layout_seats, catalog=catalog
    )
    png = render_theatre_map_png(
        layout_seats,
        title=title[:72],
        highlight_keys=keys,
        area_order=order,
        catalog=catalog,
    )
    return [("Hall", png)]


def seat_markers_for_alerts(
    layout_seats: list[dict[str, Any]], alert_keys: set[str]
) -> list[str]:
    by_key = {str(s.get("seat_key") or ""): s for s in layout_seats}
    out: list[str] = []
    for k in sorted(alert_keys):
        seat = by_key.get(k)
        if seat:
            out.append(_format_seat_marker(seat))
    return out
