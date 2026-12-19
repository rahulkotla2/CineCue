import pytest

from cinecue.bms_url import (
    compose_bookmyshow_venue_url,
    parse_bookmyshow_venue_url,
)
from cinecue.config_builder import build_monitor_config


def test_parse_venue_url():
    url = (
        "https://in.bookmyshow.com/cinemas/HYD/allu-cinemas-kokapet/"
        "buytickets/ALUC/20261106"
    )
    parsed = parse_bookmyshow_venue_url(url)
    assert parsed.region_code == "HYD"
    assert parsed.venue_code == "ALUC"
    assert parsed.date_code == "20261106"
    assert parsed.venue_slug == "allu-cinemas-kokapet"


def test_build_config_from_url(tmp_path):
    url = (
        "https://in.bookmyshow.com/cinemas/HYD/allu-cinemas-kokapet/"
        "buytickets/ALUC/20261106"
    )
    cfg = build_monitor_config(
        url,
        data_dir=tmp_path,
    )
    assert cfg["adapter"] == "bookmyshow_venue"
    assert cfg["dates"] == ["20261106"]
    assert "movie_title_contains" not in cfg
    assert cfg["name"].startswith("job-")


def test_rejects_non_bms_url():
    with pytest.raises(ValueError):
        parse_bookmyshow_venue_url(
            "https://in.bookmyshow.com/movies/hyderabad/ramayana/ET123"
        )


def test_compose_venue_url():
    parsed = compose_bookmyshow_venue_url(
        region_code="hyd",
        venue_slug="Allu-Cinemas-Kokapet",
        venue_code="aluc",
        date_code="2026-11-06",
    )
    assert parsed.region_code == "HYD"
    assert parsed.venue_code == "ALUC"
    assert parsed.date_code == "20261106"
    assert parsed.venue_slug == "allu-cinemas-kokapet"
    assert "buytickets/ALUC/20261106" in parsed.canonical_url
