"""Snap to cabinets: a messy painting tidied against the cabinets found in the photo,
so a slip of the finger doesn't become a cabinet in the picture.

Run from the repo root:  python -m pytest backend/test_snap_mask.py
"""
import io

import numpy as np
import pytest
from PIL import Image, ImageDraw

from backend import visualize as V
from backend.test_visualize_online import _photo, login, office, scratch  # noqa: F401 - fixtures

pytest.importorskip("scipy")

W, H = 800, 600
CABINET = (200, 300, 600, 450)  # the cabinets the model found


def shape(*rects, lines=(), holes=()) -> Image.Image:
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for r in rects:
        d.rectangle(r, fill=255)
    for (a, b, width) in lines:
        d.line((*a, *b), fill=255, width=width)
    for (x, y, r) in holes:
        d.ellipse((x - r, y - r, x + r, y + r), fill=0)
    return m


def on(m: Image.Image, x: int, y: int) -> bool:
    return m.getpixel((x, y)) > 127


FOUND = shape(CABINET)


def test_spills_and_slips_go_and_gaps_are_filled():
    x0, y0, x1, y1 = CABINET
    messy = shape((x0 - 16, y0 - 16, x1 + 16, y1 + 16),  # spilled past every edge
                  lines=[((x0, y1), (x0 - 100, y1 + 100), 40)],  # a slip onto the floor
                  holes=[(300, 350, 20), (500, 400, 20)])  # missed spots
    out = V.snap_mask(messy, FOUND)
    assert on(out, 300, 350) and on(out, 500, 400)  # gaps filled
    assert not on(out, x0 - 8, 375) and not on(out, 400, y1 + 8)  # spill trimmed
    assert not on(out, x0 - 70, y1 + 70)  # the slip is gone
    a = np.asarray(out) > 127
    assert abs(int(a.sum()) - (x1 - x0 + 1) * (y1 - y0 + 1)) < 0.03 * a.sum()  # the cabinet, no more


def test_a_new_cabinet_painted_on_an_empty_wall_stays():
    messy = shape(CABINET, (20, 40, 180, 200))  # the cabinets, plus a broad block on the wall
    out = V.snap_mask(messy, FOUND)
    assert on(out, 100, 120) and on(out, 400, 375)


def test_part_of_a_cabinet_run_stays_part():
    x0, y0, x1, y1 = CABINET
    half = shape((x0, y0, x0 + 150, y1))  # only the left end painted: not filled to the whole run
    out = V.snap_mask(half, FOUND)
    assert on(out, x0 + 50, 375) and not on(out, x1 - 30, 375)


def test_nothing_found_or_nothing_kept_leaves_the_painting_as_it_was():
    messy = shape(CABINET)
    assert V.snap_mask(messy, Image.new("L", (W, H), 0)) is messy
    thin = shape(lines=[((20, 20), (300, 40), 10)])  # only a thin stroke, nowhere near a cabinet
    assert V.snap_mask(thin, FOUND) is thin


def test_without_the_cabinet_model_the_painting_is_sent_as_it_is(monkeypatch):
    monkeypatch.setattr(V, "auto_cabinet_mask", lambda data: None)
    assert V.snap_to_cabinets(b"photo", b"mask") == b"mask"


def page_mask(w=64, h=48) -> bytes:
    """As the page makes it: opaque strokes on a see-through picture."""
    m = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(m).rectangle([10, 10, 50, 40], fill=(224, 48, 42, 255))
    buf = io.BytesIO()
    m.save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def engine(monkeypatch):
    """The local engine as a stand-in that keeps the mask it was given."""
    got = {}

    async def comfy(data, filename, content_type, prompt, quality, local_model, mask, *rest):
        got["mask"] = mask
        return {"mode": "live", "model": "stand-in", "image": "data:image/png;base64,"}

    monkeypatch.setattr(V, "_comfyui_edit", comfy)
    monkeypatch.setattr(V, "snap_to_cabinets", lambda data, mask: b"SNAPPED")
    return got


def generate(c, **fields):
    return c.post("/api/visualize",
                  data={"provider": "comfyui", "mode": "renovate", **fields},
                  files={"photo": ("a.jpg", _photo(), "image/jpeg"), "mask": ("mask.png", page_mask(), "image/png")})


def test_snapping_is_asked_for_and_only_in_an_old_kitchen(office, engine):  # noqa: F811
    login(office, "boss@bravo.test")
    r = generate(office)
    assert r.status_code == 200, r.text
    assert engine["mask"] == page_mask() and r.json()["snapped"] is False  # off unless asked

    r = generate(office, snap="true")
    assert engine["mask"] == b"SNAPPED" and r.json()["snapped"] is True

    generate(office, snap="true", mode="empty")  # an empty room has no cabinets to snap to
    assert engine["mask"] == page_mask()


def found(monkeypatch, mask: bytes | None):
    monkeypatch.setattr(V, "cabinets_to_change", lambda data: mask)


def png(fill: int) -> bytes:
    buf = io.BytesIO()
    Image.new("L", (64, 48), fill).save(buf, "PNG")
    return buf.getvalue()


def test_nothing_painted_changes_only_the_cabinets_found_when_asked(office, engine, monkeypatch):  # noqa: F811
    login(office, "boss@bravo.test")

    def bare(**fields):  # a photo and Generate, nothing painted
        return office.post("/api/visualize", data={"provider": "comfyui", "mode": "renovate", **fields},
                           files={"photo": ("a.jpg", _photo(), "image/jpeg")})

    found(monkeypatch, png(255))
    r = bare()
    assert engine["mask"] is None and r.json()["found_cabinets"] is False  # off unless asked: the whole photo
    r = bare(find_cabinets="true")
    assert engine["mask"] == png(255) and r.json()["found_cabinets"] is True
    bare(find_cabinets="true", mode="empty")  # an empty room: nothing to find
    assert engine["mask"] is None

    found(monkeypatch, None)  # nothing found, white cabinets, or no model: the whole photo, as before
    assert bare(find_cabinets="true").json()["found_cabinets"] is False and engine["mask"] is None

    r = generate(office, find_cabinets="true")  # painted: the painting wins
    assert engine["mask"] == page_mask() and r.json()["found_cabinets"] is False


def kitchen(cabinet_rgb) -> Image.Image:
    im = Image.new("RGB", (W, H), (235, 235, 232))  # a white wall
    ImageDraw.Draw(im).rectangle(CABINET, fill=cabinet_rgb)
    return im


def test_white_or_grey_cabinets_are_left_to_the_whole_photo():
    cab = np.asarray(FOUND) > 127
    assert V._pale_cabinets(kitchen((245, 245, 242)), cab)  # white
    assert V._pale_cabinets(kitchen((128, 128, 130)), cab)  # grey
    assert not V._pale_cabinets(kitchen((150, 95, 45)), cab)  # wood
    assert not V._pale_cabinets(kitchen((30, 45, 90)), cab)  # navy paint
    assert not V._pale_cabinets(kitchen((245, 245, 242)), np.zeros_like(cab))  # nothing found
