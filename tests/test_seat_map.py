from cinecue.seat_layout_data import build_layout_seats
from cinecue.seat_layout_structure import (
    build_row_grid,
    build_section_blocks,
    layout_area_order,
)
from cinecue.seat_map import (
    render_theatre_map_png,
    seat_markers_for_alerts,
)


def test_build_layout_seats_includes_unmonitored():
    config = {
        "section_monitor_keys": ["GOLD"],
        "section_catalog": [
            {"name": "Platinum", "monitor_key": "PLAT", "area_cat_code": "A1"},
            {"name": "Gold", "monitor_key": "GOLD", "area_cat_code": "A2"},
        ],
    }
    rows = [
        {"row": "A", "seat": "1", "available": True, "area_code": "A1", "area": "Platinum"},
        {"row": "A", "seat": "2", "available": False, "area_code": "A2", "area": "Gold"},
    ]
    layout = build_layout_seats(rows, config=config)
    assert len(layout) == 2
    by_code = {s["area_code"]: s for s in layout}
    assert by_code["A1"]["monitored"] is False
    assert by_code["A2"]["monitored"] is True


def test_section_blocks_follow_bms_area_order():
    layout = [
        {"area_code": "A2", "row": "B", "seat": "1", "section_name": "Gold", "monitored": True},
        {"area_code": "A1", "row": "A", "seat": "1", "section_name": "Platinum", "monitored": False},
    ]
    order = layout_area_order(
        areas_meta=[
            {"area_code": "A1", "area_description": "Platinum"},
            {"area_code": "A2", "area_description": "Gold"},
        ],
        layout_seats=layout,
    )
    blocks = build_section_blocks(layout, order)
    assert [b.area_code for b in blocks] == ["A1", "A2"]
    assert build_row_grid(blocks[0].seats)[0][0] == "A"


def test_render_theatre_map_png_bytes():
    seats = [
        {
            "row": "A",
            "seat": "1",
            "seat_key": "a:A:1",
            "available": True,
            "monitored": False,
            "area_code": "p",
            "section_name": "Platinum",
        },
        {
            "row": "K",
            "seat": "8",
            "seat_key": "b:K:8",
            "available": True,
            "monitored": True,
            "area_code": "g",
            "section_name": "Gold",
        },
    ]
    png = render_theatre_map_png(
        seats,
        title="Hall",
        highlight_keys={"b:K:8"},
        area_order=["p", "g"],
    )
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(png) > 500


def test_seat_markers_for_alerts():
    layout = [
        {"seat_key": "a", "row": "P", "seat": "8"},
        {"seat_key": "b", "row": "Q", "seat": "3"},
    ]
    assert seat_markers_for_alerts(layout, {"b"}) == ["Q·3"]
