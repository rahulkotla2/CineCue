from cinecue.catalog.parse_venues import (
    normalize_venue_record,
    venues_from_initial_state,
)


def test_venues_from_initial_state():
    state = {
        "fetchVenuesListingApi": {
            "queries": {
                '{"city":"hyderabad"}': {
                    "data": {
                        "venues": [
                            {
                                "VenueCode": "ALUC",
                                "VenueName": "Allu Cinemas: Kokapet",
                                "RegionCode": "HYD",
                                "VenueAddress": "Hyderabad",
                                "VenueUrlName": "allu-cinemas-kokapet",
                            }
                        ]
                    }
                }
            }
        }
    }
    raw = venues_from_initial_state(state)
    assert len(raw) == 1
    row = normalize_venue_record(
        raw[0],
        city_id="hyderabad",
        bms_city_slug="hyderabad",
        region_code_hint="HYD",
    )
    assert row["venue_code"] == "ALUC"
    assert row["venue_slug"] == "allu-cinemas-kokapet"
    assert row["region_code"] == "HYD"
