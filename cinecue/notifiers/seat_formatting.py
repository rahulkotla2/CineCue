from __future__ import annotations

import html
from collections import defaultdict
from typing import Any

from cinecue.models import SeatAlertRecord

_SEP = "────────────────"


def _format_price(price: str) -> str:
    if not price:
        return ""
    return price if str(price).startswith("₹") else f"₹{price}"


def _context_lines(seat: SeatAlertRecord, *, use_html: bool) -> list[str]:
    title = seat.event_title or "Show"
    theatre = seat.venue_name or "Theatre"
    date = seat.show_date_label or "—"
    lang = seat.language.strip() or "—"
    time = seat.show_time_label.strip() or "—"

    if use_html:
        return [
            f"<b>{html.escape(title)}</b>",
            f"📍 {html.escape(theatre)}",
            f"📅 {html.escape(date)}  ·  🗣 {html.escape(lang)}  ·  🕐 {html.escape(time)}",
        ]
    return [
        title,
        f"📍 {theatre}",
        f"📅 {date}  ·  Language: {lang}  ·  🕐 {time}",
    ]


def _seat_bullet(seat: SeatAlertRecord, *, use_html: bool) -> str:
    price = _format_price(seat.price)
    row_seat = f"Row {seat.row} · Seat {seat.seat}"
    if use_html:
        body = f"💺 {html.escape(seat.section_name)} — Row <b>{html.escape(seat.row)}</b> · Seat <b>{html.escape(seat.seat)}</b>"
        if price:
            body += f" · {html.escape(price)}"
        return body
    line = f"• {seat.section_name}: {row_seat}"
    if price:
        line += f" · {price}"
    return line


def _booking_link_block(booking_url: str, *, use_html: bool) -> list[str]:
    if not booking_url:
        return []
    if use_html:
        link = html.escape(booking_url, quote=True)
        return ["", "🔗 <b>Book this show</b>", f'<a href="{link}">Open on BookMyShow</a>']
    return ["", "🔗 Book this show (one link for all seats below):", booking_url]


def format_seat_alert_message(
    seat: SeatAlertRecord,
    *,
    monitor_name: str,
    use_html: bool = False,
) -> str:
    lines: list[str] = ["🎟 <b>Seat available</b>" if use_html else "🎟 Seat available", ""]
    lines.extend(_context_lines(seat, use_html=use_html))
    lines.extend(["", _seat_bullet(seat, use_html=use_html)])
    lines.extend(_booking_link_block(seat.booking_url, use_html=use_html))
    if use_html:
        lines.extend(["", f"<i>Monitor · {html.escape(monitor_name)}</i>"])
    else:
        lines.extend(["", f"Monitor · {monitor_name}"])
    return "\n".join(lines)


def format_seat_batch_message(
    seats: list[SeatAlertRecord],
    *,
    monitor_name: str,
    use_html: bool = False,
) -> str:
    if not seats:
        return ""
    if len(seats) == 1:
        return format_seat_alert_message(
            seats[0], monitor_name=monitor_name, use_html=use_html
        )

    first = seats[0]
    booking_url = first.booking_url

    if use_html:
        header = f"🆕 <b>{len(seats)} seats available</b>"
    else:
        header = f"🆕 {len(seats)} seats available"

    lines: list[str] = [header, ""]
    lines.extend(_context_lines(first, use_html=use_html))
    lines.append("")

    by_section: dict[str, list[SeatAlertRecord]] = defaultdict(list)
    for seat in seats:
        by_section[seat.section_name].append(seat)

    for section_name in sorted(by_section.keys()):
        group = by_section[section_name]
        if use_html:
            lines.append(f"<b>{html.escape(section_name)}</b>")
        else:
            lines.append(section_name)
        for seat in sorted(
            group,
            key=lambda s: (s.row, int(s.seat) if s.seat.isdigit() else s.seat),
        ):
            lines.append(_seat_bullet(seat, use_html=use_html))
        lines.append("")

    lines.extend(_booking_link_block(booking_url, use_html=use_html))
    if use_html:
        lines.extend(["", f"<i>Monitor · {html.escape(monitor_name)}</i>"])
    else:
        lines.extend(["", f"Monitor · {monitor_name}"])
    return "\n".join(lines).rstrip()


def section_label_from_catalog(catalog: list[dict[str, Any]], monitor_key: str) -> str:
    for row in catalog:
        if row.get("monitor_key") == monitor_key:
            return str(row.get("name") or monitor_key)
    return monitor_key
