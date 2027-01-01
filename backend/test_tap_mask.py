"""Tap-to-select: a tap on a cabinet gives the outline of that piece, without specks.
The outline model is a stand-in here, so the tests need no model files.

Run from the repo root:  python -m pytest backend/test_tap_mask.py
"""
import io

import numpy as np
import pytest
from PIL import Image

from backend import visualize as V
from backend.test_visualize_online import _photo, login, office, scratch  # noqa: F401 - fixtures

pytest.importorskip("scipy")


class Encoder:
    reads = 0

    def run(self, _, feeds):
        Encoder.reads += 1
        assert feeds["pixel_values"].shape == (1, 3, 1024, 1024)
        return [np.zeros((1, 1, 1, 1), np.float32)] * 3


class Decoder:
    """Outlines the left half of the photo, with a speck in the far corner."""
    def run(self, _, feeds):
        Decoder.point = feeds["input_points"][0, 0, 0].tolist()
        m = np.full((1, 1, 3, 256, 256), -5, np.float32)
        m[..., 0, :, :] = 5  # the biggest guess, but one it doubts: not taken
        m[..., 1:, :, :128] = 5
        m[..., 1:, 250:, 250:] = 5
        return [np.array([[[0.3, 0.9, 0.95]]], np.float32), m]


@pytest.fixture
def sam(monkeypatch):
    Encoder.reads = 0
    monkeypatch.setattr(V, "_sam_sessions", (Encoder(), Decoder()))
    monkeypatch.setattr(V, "_tap_photos", {})


def read(c):
    return c.post("/api/visualize/tap-photo", files={"photo": ("a.jpg", _photo(), "image/jpeg")})


def test_a_tap_outlines_the_piece_without_the_speck(office, sam):  # noqa: F811
    login(office, "sales@bravo.test")
    tid = read(office).json()["id"]
    for _ in range(2):
        r = office.post("/api/visualize/tap", data={"id": tid, "x": 0.25, "y": 0.5})
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert Encoder.reads == 1  # the slow part once a photo, not once a tap
    assert Decoder.point == [256, 512]
    m = Image.open(io.BytesIO(r.content))
    assert m.size == (64, 48)  # the photo's own size
    assert m.getpixel((16, 24)) == 255 and m.getpixel((48, 24)) == 0
    assert m.getpixel((63, 47)) == 0  # the speck is gone


def test_a_photo_is_only_for_its_own_company_and_only_the_last_few_are_kept(office, sam):  # noqa: F811
    login(office, "sales@bravo.test")
    first = read(office).json()["id"]
    spot = {"x": 0.25, "y": 0.5}
    assert office.post("/api/visualize/tap", data={"id": first, "x": 2, "y": 0.5}).status_code == 422
    login(office, "sales@alpha.test")
    assert office.post("/api/visualize/tap", data={"id": first, **spot}).status_code == 404
    for _ in range(V.TAP_KEEP):
        read(office)
    assert len(V._tap_photos) == V.TAP_KEEP and first not in V._tap_photos


def test_without_the_model_the_page_hides_tapping(office, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(V, "_sam_sessions", None)
    monkeypatch.setattr(V, "SAM_DIR", str(tmp_path))
    login(office, "sales@bravo.test")
    assert office.get("/api/visualize/options").json()["tap"] is False
    assert read(office).status_code == 503


def test_clean_outline_keeps_a_small_tapped_piece_and_both_sides_of_a_chair():
    on = np.zeros((300, 400), bool)
    on[100:200, 20:150] = on[100:200, 170:300] = True  # one cabinet, a chair in front
    on[150, 60] = False  # a pinhole
    on[280:283, 390:393] = True  # a speck on the floor
    out = V.clean_outline(on, 50, 120)
    assert out[150, 30] and out[150, 250] and out[150, 60]
    assert not out[150, 160] and not out[281, 391]
    on[10:14, 10:14] = True  # tiny, but it is what was tapped
    assert V.clean_outline(on, 12, 12)[12, 12]
    assert not V.clean_outline(np.zeros((30, 40), bool), 5, 5).any()
