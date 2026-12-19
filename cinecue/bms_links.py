from __future__ import annotations

from cinecue.url_safety import bookmyshow_venue_url, validate_https_url


def build_booking_urls(
    *,
    region_code: str,
    venue_slug: str,
    venue_code: str,
    date_code: str,
    event_url: str = "",
    event_code: str = "",
) -> tuple[str, str]:
    """
    Return (venue_day_url, movie_day_url).

    venue_day_url — cinema + YYYYMMDD; most reliable on mobile for the correct day.
    movie_day_url — film booking for that date (region segment lowercased per BMS URLs).
    """
    venue_day = bookmyshow_venue_url(region_code, venue_slug, venue_code, date_code)
    region_lower = region_code.lower()
    if event_url.strip() and event_code.strip():
        movie_day = (
            f"https://in.bookmyshow.com/buytickets/{event_url.strip()}-{region_lower}/"
            f"movie-{region_lower}-{event_code.strip()}-MT/{date_code}"
        )
        movie_day = validate_https_url(movie_day)
    else:
        movie_day = venue_day
    return venue_day, movie_day
