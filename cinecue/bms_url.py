from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from cinecue.url_safety import bookmyshow_venue_url, validate_https_url

_VENUE_PATH = re.compile(
    r"^/cinemas/(?P<region>[A-Za-z0-9]+)/(?P<slug>[^/]+)/buytickets/"
    r"(?P<venue>[A-Z0-9]+)/(?P<date>\d{8})/?$"
)

_SEAT_LAYOUT_PATH = re.compile(
    r"^/movies/(?P<region>[A-Za-z0-9]+)/seat-layout/"
    r"(?P<event>[A-Z0-9]+)/(?P<venue>[A-Z0-9]+)/(?P<session>\d+)/(?P<date>\d{8})/?$"
)


@dataclass(frozen=True)
class BookMyShowSeatLayoutUrl:
    region_code: str
    event_code: str
    venue_code: str
    session_id: str
    date_code: str
    canonical_url: str


@dataclass(frozen=True)
class BookMyShowVenueUrl:
    region_code: str
    venue_slug: str
    venue_code: str
    date_code: str
    canonical_url: str


def normalize_bms_date_code(raw: str) -> str:
    s = raw.strip().replace("-", "")
    if not re.fullmatch(r"\d{8}", s):
        raise ValueError("Date must be YYYYMMDD or YYYY-MM-DD")
    return s


def compose_bookmyshow_venue_url(
    *,
    region_code: str,
    venue_slug: str,
    venue_code: str,
    date_code: str,
) -> BookMyShowVenueUrl:
    region = region_code.strip().upper()
    venue = venue_code.strip().upper()
    slug = venue_slug.strip().lower()
    if not region or not venue or not slug:
        raise ValueError("Region, theatre slug, and venue code are required")
    normalized_date = normalize_bms_date_code(date_code)
    canonical = bookmyshow_venue_url(region, slug, venue, normalized_date)
    return BookMyShowVenueUrl(
        region_code=region,
        venue_slug=slug,
        venue_code=venue,
        date_code=normalized_date,
        canonical_url=canonical,
    )


def parse_bookmyshow_seat_layout_url(url: str) -> BookMyShowSeatLayoutUrl:
    cleaned = validate_https_url(
        url.strip(), allowed_hosts=frozenset({"in.bookmyshow.com"})
    )
    parsed = urlparse(cleaned)
    match = _SEAT_LAYOUT_PATH.match(parsed.path)
    if not match:
        raise ValueError(
            "URL must be a BookMyShow seat-layout link for one show, e.g. "
            "https://in.bookmyshow.com/movies/HYD/seat-layout/ET00523252/ALUC/6709/20261106"
        )
    region = match.group("region").upper()
    event = match.group("event").upper()
    venue = match.group("venue").upper()
    session = match.group("session")
    date_code = match.group("date")
    canonical = (
        f"https://in.bookmyshow.com/movies/{region}/seat-layout/"
        f"{event}/{venue}/{session}/{date_code}"
    )
    return BookMyShowSeatLayoutUrl(
        region_code=region,
        event_code=event,
        venue_code=venue,
        session_id=session,
        date_code=date_code,
        canonical_url=canonical,
    )


def parse_bookmyshow_venue_url(url: str) -> BookMyShowVenueUrl:
    cleaned = validate_https_url(
        url.strip(), allowed_hosts=frozenset({"in.bookmyshow.com"})
    )
    parsed = urlparse(cleaned)
    match = _VENUE_PATH.match(parsed.path)
    if not match:
        raise ValueError(
            "URL must be a BookMyShow venue showtimes link, e.g. "
            "https://in.bookmyshow.com/cinemas/HYD/theatre-slug/buytickets/ALUC/20261106"
        )
    region = match.group("region").upper()
    venue = match.group("venue").upper()
    date_code = match.group("date")
    slug = match.group("slug")
    canonical = (
        f"https://in.bookmyshow.com/cinemas/{region}/{slug}/"
        f"buytickets/{venue}/{date_code}"
    )
    return BookMyShowVenueUrl(
        region_code=region,
        venue_slug=slug,
        venue_code=venue,
        date_code=date_code,
        canonical_url=canonical,
    )
