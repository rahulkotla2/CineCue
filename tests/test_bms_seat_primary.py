from cinecue.bms_seat_primary import _browser_api_headers, _primary_request_params


def test_primary_params_from_config():
    config = {
        "event_code": "ET001",
        "dates": ["20261106"],
        "region_code": "HYD",
        "venue_code": "ALUC",
    }
    assert _primary_request_params(config) == {
        "eventCode": "ET001",
        "dateCode": "20261106",
        "regionCode": "HYD",
        "venueCode": "ALUC",
    }


def test_browser_api_headers_include_referer():
    h = _browser_api_headers("https://in.bookmyshow.com/movies/HYD/seat-layout/x")
    assert h["Referer"].startswith("https://in.bookmyshow.com")
    assert h["Origin"] == "https://in.bookmyshow.com"
