from cinecue.bms_links import build_booking_urls


def test_movie_url_uses_lowercase_region():
    venue, movie = build_booking_urls(
        region_code="HYD",
        venue_slug="allu-cinemas-kokapet",
        venue_code="ALUC",
        date_code="20261106",
        event_url="ramayana",
        event_code="ET00499999",
    )
    assert venue.endswith("/buytickets/ALUC/20261106")
    assert "/buytickets/ramayana-hyd/movie-hyd-ET00499999-MT/20261106" in movie
    assert "movie-HYD" not in movie


def test_venue_url_embeds_date_for_mobile():
    venue, _ = build_booking_urls(
        region_code="HYD",
        venue_slug="allu-cinemas-kokapet",
        venue_code="ALUC",
        date_code="20261106",
    )
    assert "cinemas/HYD/allu-cinemas-kokapet/buytickets/ALUC/20261106" in venue
