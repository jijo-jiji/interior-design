"""An L's side wall keeps its own windows and doors ("wall": 1), and the pictures
made before that keep their fingerprint.

A Design picture is marked "Before the design changed" when the design's
fingerprint (design_sig) changes. Openings on the main wall therefore get no
"wall" field: with one, every design with a window would have changed overnight.

Run from the repo root:  python -m pytest backend/test_side_wall_openings.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("VIZ_AUTH", None)

from backend import visualize_projects as P  # noqa: E402

WINDOW = {"type": "window", "distance_from_left_mm": 1500, "distance_from_floor_mm": 1100,
          "width_mm": 900, "height_mm": 1000}
CABINETS = [{"cabinet_type": "sink_900", "kind": "sink", "x_mm": 150, "width_mm": 900,
             "height_mm": 720, "depth_mm": 600}]


def quote(*obstacles, **wall):
    return {"wall": {"width_mm": 3600, "height_mm": 2700, **wall}, "obstacles": list(obstacles),
            "placed_cabinets": CABINETS}


def test_a_main_wall_opening_has_no_wall_field():
    assert P.design_of(quote(WINDOW))["openings"] == [
        {"type": "window", "from_left_mm": 1500, "width_mm": 900, "from_floor_mm": 1100, "height_mm": 1000}]


def test_pictures_made_before_keep_their_fingerprint():
    # The design as it was saved before side-wall openings were kept.
    before = P.design_of(quote(WINDOW))
    assert P.design_sig({"design": before}) == P.design_sig({"design": P.design_of(quote({**WINDOW, "wall": 0}))})


def test_a_side_wall_opening_says_so_and_changes_the_fingerprint():
    door = {"type": "door", "wall": 1, "distance_from_left_mm": 300, "distance_from_floor_mm": 0,
            "width_mm": 800, "height_mm": 2100}
    design = P.design_of(quote(WINDOW, door, shape="lShape", return_mm=2600))
    assert [o.get("wall", 0) for o in design["openings"]] == [0, 1]
    assert P.design_sig({"design": design}) != P.design_sig({"design": P.design_of(quote(WINDOW, shape="lShape", return_mm=2600))})
