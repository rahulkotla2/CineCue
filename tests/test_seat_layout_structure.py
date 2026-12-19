import json
from pathlib import Path

import pytest

from cinecue.bms_seat_layout import (
    decrypt_bms_seat_layout_str_data,
    parse_decrypted_bms_layout,
)
from cinecue.seat_layout_data import build_layout_seats
from cinecue.seat_layout_structure import build_section_blocks, layout_area_order

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "seat_layout_probe"
    / "network.json"
)


@pytest.mark.skipif(not FIXTURE.is_file(), reason="live capture fixture missing")
def test_bms_fixture_sections_are_disjoint_rows():
    hits = json.loads(FIXTURE.read_text(encoding="utf-8"))
    hit = next(
        h
        for h in hits
        if "services-in.bookmyshow.com/doTrans.aspx" in h.get("url", "")
        and h.get("json", {}).get("BookMyShow", {}).get("blnSuccess") == "true"
    )
    plain = decrypt_bms_seat_layout_str_data(hit["json"]["BookMyShow"]["strData"])
    seats, areas = parse_decrypted_bms_layout(plain)
    config = {
        "section_monitor_keys": ["GOLD"],
        "section_catalog": [
            {
                "name": "GOLD",
                "monitor_key": "GOLD",
                "area_cat_code": "0000000003",
            }
        ],
    }
    layout = build_layout_seats(seats, config=config)
    order = layout_area_order(areas_meta=areas, layout_seats=layout)
    blocks = build_section_blocks(layout, order)
    assert len(blocks) == 4
    row_sets = [ {s["row"] for s in b.seats} for b in blocks ]
    assert row_sets[0] == {"A"}
    assert "B" in row_sets[1]
    assert row_sets[-1] == {"K", "L", "M", "N", "O", "P", "Q", "R", "S"}
