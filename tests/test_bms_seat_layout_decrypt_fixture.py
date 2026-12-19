import json
from pathlib import Path

import pytest

from cinecue.bms_seat_layout import (
    decrypt_bms_seat_layout_str_data,
    parse_decrypted_bms_layout,
)

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "seat_layout_probe"
    / "network.json"
)


@pytest.mark.skipif(not FIXTURE.is_file(), reason="live capture fixture missing")
def test_decrypt_getseatlayout_fixture():
    hits = json.loads(FIXTURE.read_text(encoding="utf-8"))
    hit = next(
        h
        for h in hits
        if "services-in.bookmyshow.com/doTrans.aspx" in h.get("url", "")
        and h.get("json", {}).get("BookMyShow", {}).get("blnSuccess") == "true"
    )
    plain = decrypt_bms_seat_layout_str_data(hit["json"]["BookMyShow"]["strData"])
    seats, areas = parse_decrypted_bms_layout(plain)
    assert len(areas) >= 1
    assert len(seats) > 100
    assert any(s["available"] for s in seats)
