from cinecue.bms_seat_seed import section_monitor_key, sections_from_body

BODY = """3D PLATINUM

₹450

SOLD OUT

3D GOLD

₹395

SOLD OUT

3D DIRECTOR CHOICE

₹450

SOLD OUT

3D GOLD.

₹395

AVAILABLE
"""


def test_sections_from_body():
    rows = sections_from_body(BODY)
    assert len(rows) == 4
    keys = {r["monitor_key"] for r in rows}
    assert "3D-PLATINUM" in keys
    assert "3D-GOLD-DOT" in keys
    gold_dot = [r for r in rows if r["name"] == "3D GOLD."]
    assert len(gold_dot) == 1
    assert gold_dot[0]["available"] is True
    sold = [r for r in rows if r["monitor_key"] == "3D-PLATINUM"][0]
    assert sold["available"] is False


def test_section_monitor_key():
    assert section_monitor_key("3D GOLD.") == "3D-GOLD-DOT"
