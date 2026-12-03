"""The design drawn into the room photo (one app, step 5 part 3).

The salesperson marks the main wall's four corners; the server draws the design
there as grey boxes, and design pictures on the free engine follow that drawing.

Run from the repo root:  python -m pytest backend/test_drawing.py
"""
import io

import numpy as np
import pytest
from PIL import Image

from backend import visualize as V, visualize_drawing as D, visualize_projects as P
from backend.test_client_file import KITCHEN, add_room_photo, client, scratch, send  # noqa: F401 - scratch is the fixture

FACE_ON = [[0.25, 0.22], [0.75, 0.22], [0.75, 0.73], [0.25, 0.73]]
ANGLED = [[0.18, 0.12], [0.78, 0.24], [0.78, 0.74], [0.18, 0.86]]


@pytest.mark.parametrize("corners", [FACE_ON, ANGLED])
def test_the_camera_puts_the_wall_corners_back_where_they_were_marked(corners):
    cam = D.Camera([(x * 1024, y * 768) for x, y in corners], 3000, 2700, (1024, 768))
    for (x, y), wall in zip(corners, [(0, 2700), (3000, 2700), (3000, 0), (0, 0)]):
        u, v = cam(*wall)
        assert abs(u - x * 1024) < 0.5 and abs(v - y * 768) < 0.5
    assert cam.eye[2] > 1000  # the camera stands in the room, in front of the wall
    # Out from the wall comes towards the camera: a cabinet front looks bigger than its back
    back = np.subtract(cam(1000, 0), cam(1600, 0))
    front = np.subtract(cam(1000, 0, 600), cam(1600, 0, 600))
    assert np.linalg.norm(front) > np.linalg.norm(back)


def test_seen_from_the_left_the_camera_is_left_of_the_wall_middle():
    assert D.Camera([(x * 1024, y * 768) for x, y in ANGLED], 3000, 2700, (1024, 768)).eye[0] < 1500


def test_the_designs_cabinets_become_boxes_where_the_quote_puts_them():
    boxes = D.boxes_of(P.design_of(KITCHEN))
    sink, hob, hood, wall = boxes
    assert (sink["kind"], sink["x"], sink["w"], sink["h"]) == ("sink", 600, 800, 850)
    assert (hob["kind"], hob["x"]) == ("hob", 1500)
    assert hood["kind"] == "hood" and hood["y"] > 1000  # above the worktop
    assert (wall["kind"], wall["x"], wall["y"], wall["d"]) == ("wall", 2300, 1450, 350)


def test_the_drawing_covers_the_cabinets_not_the_whole_photo():
    photo = Image.new("RGB", (1024, 768), "#e0d8cc")
    drawn, shape = D.drawn_photo(photo, P.design_of(KITCHEN), FACE_ON)
    assert drawn.size == photo.size
    cover = np.asarray(shape).mean() / 255
    assert 0.05 < cover < 0.5
    # The sink cabinet (600-1400 mm from the left, low down) is drawn; the left end of the wall is not
    cam = D.Camera([(x * 1024, y * 768) for x, y in FACE_ON], 3000, 2700, (1024, 768))
    assert shape.getpixel(tuple(map(int, cam(1000, 300, 600)))) == 255
    assert shape.getpixel(tuple(map(int, cam(200, 300, 0)))) == 0


@pytest.mark.parametrize("bad", [[[0.1, 0.1]] * 3, [[0.8, 0.2], [0.2, 0.2], [0.2, 0.8], [0.8, 0.8]], [[0, 0], [1, 0], [1, 1], [0, 9]]])
def test_corners_must_be_four_in_order_on_the_photo(bad):
    with pytest.raises(ValueError):
        D.clean_corners(bad)


def test_marking_the_corners_draws_the_design_in():
    ali = client("ali@mine.test")
    pid = send(ali, "QT-DRAW-1", **KITCHEN)["client_id"]
    got = ali.get(f"/api/visualize/projects/{pid}").json()
    assert got["can_draw"] is False  # no photo yet
    add_room_photo(ali, pid)
    got = ali.get(f"/api/visualize/projects/{pid}").json()
    assert got["can_draw"] is True and got["drawn"] is False
    assert ali.get(f"/api/visualize/projects/{pid}/drawing.png").status_code == 404

    r = ali.patch(f"/api/visualize/projects/{pid}", json={"corners": FACE_ON})
    assert r.status_code == 200 and r.json()["drawn"] is True
    png = ali.get(f"/api/visualize/projects/{pid}/drawing.png")
    assert png.status_code == 200 and Image.open(io.BytesIO(png.content)).size == (64, 48)
    assert client("boss@kayu.test").get(f"/api/visualize/projects/{pid}/drawing.png").status_code == 404

    assert ali.patch(f"/api/visualize/projects/{pid}", json={"corners": [[0, 0]]}).status_code == 400
    # A new photo: the corners were marked on the old one
    buf = io.BytesIO()
    Image.new("RGB", (80, 60), "#777777").save(buf, "JPEG")
    ali.put(f"/api/visualize/projects/{pid}/photo?replace=true", files={"photo": ("room.jpg", buf.getvalue(), "image/jpeg")})
    assert ali.get(f"/api/visualize/projects/{pid}").json()["drawn"] is False

    ali.patch(f"/api/visualize/projects/{pid}", json={"corners": FACE_ON})
    assert ali.patch(f"/api/visualize/projects/{pid}", json={"corners": None}).json()["drawn"] is False


def test_the_sizes_kept_for_drawing_do_not_mark_older_pictures_out_of_date():
    design = P.design_of(KITCHEN)
    older = {**design, "cabinets": [{k: v for k, v in c.items() if k not in P._DRAWING_ONLY} for c in design["cabinets"]]}
    assert P.design_sig({"design": design}) == P.design_sig({"design": older})


def test_a_drawn_picture_asks_for_the_sketch_to_be_made_real():
    prompt = V.build_prompt("flat_modern", "white_matte", "white_quartz", "brushed_brass", "", "empty", "v1_every",
                            "Main wall, left to right, lower: sink cabinet 800 mm", drawn=True)
    assert prompt.startswith("The grey boxes are a sketch of the new kitchen.")
    assert "bright pure white matte" in prompt and "No grey sketch lines may remain." in prompt
    assert "Remove the old cabinets" not in prompt
    assert "Remove the old cabinets" in V.build_prompt("shaker", "navy", "concrete", "none", "", "renovate", drawn=True)


def test_with_painted_cabinets_the_drawing_is_pasted_back_too():
    photo = Image.new("RGB", (400, 300), "#d0c8bc")
    painted = Image.new("L", (400, 300), 0)
    painted.paste(255, (0, 0, 40, 40))
    buf = io.BytesIO()
    photo.save(buf, "PNG")
    data, (original, soft) = V._draw_in(buf.getvalue(), (photo, painted), P.design_of(KITCHEN), FACE_ON)
    assert soft.getpixel((20, 20)) == 255  # the painted area stays
    cam = D.Camera([(x * 400, y * 300) for x, y in FACE_ON], 3000, 2700, (400, 300))
    assert soft.getpixel(tuple(map(int, cam(1000, 300, 600)))) > 200  # and the drawn sink is pasted back
    assert Image.open(io.BytesIO(data)).getpixel(tuple(map(int, cam(1000, 300, 600)))) != photo.getpixel((0, 0))
