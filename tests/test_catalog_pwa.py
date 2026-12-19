from cinecue.catalog.pwa_venues import parse_pwa_venues_payload


def test_parse_pwa_venues():
    data = {
        "BookMyShow": {
            "arrVenue": [
                {
                    "VenueCode": "ALUC",
                    "VenueName": "Allu Cinemas: Kokapet",
                    "RegionCode": "HYD",
                    "VenueAddress": "Hyderabad",
                }
            ]
        }
    }
    rows = parse_pwa_venues_payload(
        data, city_id="hyderabad", bms_city_slug="hyderabad", region_code="HYD"
    )
    assert len(rows) == 1
    assert rows[0]["venue_code"] == "ALUC"
