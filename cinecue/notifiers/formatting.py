from __future__ import annotations

import html

from cinecue.models import ShowRecord

_SEP = "────────────────"


def _format_date_hint(date_code: str) -> str:
    if len(date_code) == 8 and date_code.isdigit():
        y, m, d = date_code[:4], date_code[4:6], date_code[6:8]
        return f"{d}/{m}/{y}"
    return date_code


def _show_detail_line(show: ShowRecord) -> str:
    parts = [show.show_time_label, show.format, show.language]
    return " · ".join(p for p in parts if p)


def format_new_show_message(
    show: ShowRecord,
    *,
    monitor_name: str,
    venue_label: str | None = None,
    use_html: bool = False,
) -> str:
    theatre = venue_label or show.venue_code
    date_hint = _format_date_hint(show.date_code)
    movie_link = show.movie_booking_url or show.booking_url
    venue_link = show.booking_url
    title = show.movie_title
    time_line = _show_detail_line(show)

    if use_html:
        blocks: list[str] = [
            "🎬 <b>New showtime</b>",
            "",
            f"<b>{html.escape(title)}</b>",
            "",
            f"📍 {html.escape(theatre)} · <code>{html.escape(show.venue_code)}</code>",
            f"📅 {html.escape(date_hint)}",
            f"🕐 {html.escape(time_line)}",
        ]
        if show.screen_name:
            blocks.append(f"🎭 {html.escape(show.screen_name)}")
        blocks.append("")
        blocks.append("🔗 <b>Book on BookMyShow</b>")
        if venue_link:
            v = html.escape(venue_link, quote=True)
            blocks.append(f'📆 <a href="{v}">All showtimes this day</a>')
        if movie_link and movie_link != venue_link:
            m = html.escape(movie_link, quote=True)
            blocks.append(
                f'🎟 <a href="{m}">This movie · {html.escape(date_hint)}</a>'
            )
        elif movie_link:
            m = html.escape(movie_link, quote=True)
            blocks.append(f'🎟 <a href="{m}">Open booking</a>')
        blocks.append("")
        blocks.append(
            f"<i>Monitor · {html.escape(monitor_name)}</i>"
        )
        return "\n".join(blocks)

    lines: list[str] = [
        "🎬 New showtime",
        "",
        title,
        "",
        f"📍 {theatre} · {show.venue_code}",
        f"📅 {date_hint}",
        f"🕐 {time_line}",
    ]
    if show.screen_name:
        lines.append(f"🎭 {show.screen_name}")
    lines.extend(["", "🔗 Book on BookMyShow", ""])
    if venue_link:
        lines.append(f"📆 All showtimes this day")
        lines.append(venue_link)
        lines.append("")
    if movie_link and movie_link != venue_link:
        lines.append(f"🎟 This movie · {date_hint}")
        lines.append(movie_link)
        lines.append("")
    elif movie_link:
        lines.append("🎟 Open booking")
        lines.append(movie_link)
        lines.append("")
    lines.append(f"Monitor · {monitor_name}")
    return "\n".join(lines)


def format_batch_message(
    shows: list[ShowRecord],
    *,
    monitor_name: str,
    venue_label: str | None = None,
    use_html: bool = False,
) -> str:
    if len(shows) == 1:
        return format_new_show_message(
            shows[0],
            monitor_name=monitor_name,
            venue_label=venue_label,
            use_html=use_html,
        )

    first = shows[0]
    theatre = venue_label or first.venue_code
    date_hint = _format_date_hint(first.date_code)
    title = first.movie_title
    venue_link = first.booking_url
    movie_link = first.movie_booking_url or first.booking_url

    if use_html:
        header = (
            f"🆕 <b>{len(shows)} new showtimes</b>\n\n"
            f"<b>{html.escape(title)}</b>\n"
            f"📍 {html.escape(theatre)} · <code>{html.escape(first.venue_code)}</code>\n"
            f"📅 {html.escape(date_hint)}"
        )
    else:
        header = (
            f"🆕 {len(shows)} new showtimes\n\n"
            f"{title}\n"
            f"📍 {theatre} · {first.venue_code}\n"
            f"📅 {date_hint}"
        )

    lines: list[str] = [header, ""]
    if use_html:
        lines.append("<b>Showtimes</b>")
    else:
        lines.append("Showtimes:")

    for show in sorted(shows, key=lambda s: s.show_time_label or ""):
        detail = _show_detail_line(show)
        if use_html:
            lines.append(f"🕐 {html.escape(detail)}")
        else:
            lines.append(f"• {detail}")

    lines.append("")
    if use_html:
        lines.append("🔗 <b>Book on BookMyShow</b>")
        if venue_link:
            v = html.escape(venue_link, quote=True)
            lines.append(f'📆 <a href="{v}">All showtimes this day</a>')
        if movie_link and movie_link != venue_link:
            m = html.escape(movie_link, quote=True)
            lines.append(
                f'🎟 <a href="{m}">This movie · {html.escape(date_hint)}</a>'
            )
        elif movie_link:
            m = html.escape(movie_link, quote=True)
            lines.append(f'<a href="{m}">Open booking</a>')
        lines.append("")
        lines.append(f"<i>Monitor · {html.escape(monitor_name)}</i>")
    else:
        lines.append("🔗 Book on BookMyShow")
        if venue_link:
            lines.append("📆 All showtimes this day:")
            lines.append(venue_link)
        if movie_link and movie_link != venue_link:
            lines.append(f"🎟 This movie · {date_hint}:")
            lines.append(movie_link)
        elif movie_link:
            lines.append("🎟 Open booking:")
            lines.append(movie_link)
        lines.append("")
        lines.append(f"Monitor · {monitor_name}")

    return "\n".join(lines)
