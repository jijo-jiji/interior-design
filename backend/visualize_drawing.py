"""The client's design drawn into their room photo, for the AI picture to follow.

The salesperson marks the main wall's four corners on the photo (ceiling left,
ceiling right, floor right, floor left). With the wall's measured width and
height that gives the camera: from it, every cabinet of the design is drawn as
a grey box where it will stand, in the photo's own perspective. The AI is then
asked to turn the grey boxes into real cabinets (step 5, part 3: on the
fixed-seed test of 2026-12-03 this followed the design 3 times out of 3, the
words alone 0 times).

Wall coordinates are mm: x from the wall's left corner, y up from the floor,
d out from the wall into the room.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageDraw

FACE, SIDE, TOP, LINE = (205, 205, 205, 255), (170, 170, 170, 255), (228, 228, 228, 255), (40, 40, 40, 255)
WORKTOP = (150, 150, 150, 255)


# ─── The camera, from the four corners ───────────────────────────────────────

def _homography(src: list[tuple[float, float]], dst: list[tuple[float, float]]) -> np.ndarray:
    rows = []
    for (x, y), (u, v) in zip(src, dst):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.asarray(rows, dtype=float))
    h = vt[-1].reshape(3, 3)
    return h / h[2, 2]


class Camera:
    """Projects wall points (x, y, d in mm) to photo pixels."""

    def __init__(self, corners_px: list[tuple[float, float]], wall_mm: float, height_mm: float, size: tuple[int, int]):
        w, h = size
        cx, cy = w / 2, h / 2
        wall = [(0, height_mm), (wall_mm, height_mm), (wall_mm, 0), (0, 0)]
        # Pixel y runs down; centre the pixels on the photo's middle.
        H = _homography(wall, [(u - cx, v - cy) for u, v in corners_px])
        # The focal length from the wall being a rectangle (two right angles);
        # a wall seen nearly face-on can't tell it: then a phone's usual lens.
        f2 = []
        h1, h2 = H[:, 0], H[:, 1]
        if abs(h1[2] * h2[2]) > 1e-12:
            f2.append(-(h1[0] * h2[0] + h1[1] * h2[1]) / (h1[2] * h2[2]))
        if abs(h1[2] ** 2 - h2[2] ** 2) > 1e-12:
            f2.append(-(h1[0] ** 2 + h1[1] ** 2 - h2[0] ** 2 - h2[1] ** 2) / (h1[2] ** 2 - h2[2] ** 2))
        longest = max(w, h)
        good = [np.sqrt(v) for v in f2 if v > 0 and 0.45 * longest <= np.sqrt(v) <= 2.5 * longest]
        f = float(np.median(good)) if good else 0.72 * longest
        K = np.array([[f, 0, 0], [0, f, 0], [0, 0, 1.0]])
        Ki = np.linalg.inv(K)
        a, b, c = Ki @ H[:, 0], Ki @ H[:, 1], Ki @ H[:, 2]
        lam = 2 / (np.linalg.norm(a) + np.linalg.norm(b))
        if (lam * c)[2] < 0:  # the wall is in front of the camera
            lam = -lam
        r1, r2, t = lam * a, lam * b, lam * c
        u, _, vt = np.linalg.svd(np.column_stack([r1, r2, np.cross(r1, r2)]))
        R = u @ vt
        if (-(R.T @ t))[2] < 0:  # "out from the wall" must point at the camera
            R[:, 2] = -R[:, 2]
        self.H, self.K, self.R, self.t, self.c = H, K, R, t, (cx, cy)
        self.eye = -(R.T @ t)  # the camera, in wall mm

    def _lens(self, x: float, y: float, d: float) -> np.ndarray:
        p = self.K @ (self.R @ np.array([x, y, d]) + self.t)
        return p[:2] / max(p[2], 1e-6)

    def __call__(self, x: float, y: float, d: float = 0.0) -> tuple[float, float]:
        # On the wall, exactly where the marked corners put it (a marked wall's shape
        # rarely fits its measured size and a true camera at once: a floor corner
        # hidden behind old cabinets is guessed); out from it, as the camera sees.
        p = self.H @ np.array([x, y, 1.0])
        u, v = p[:2] / p[2]
        if d:
            du, dv = self._lens(x, y, d) - self._lens(x, y, 0)
            u, v = u + du, v + dv
        return float(u + self.c[0]), float(v + self.c[1])


# ─── The design as boxes ─────────────────────────────────────────────────────

def _num(v: Any, default: float) -> float:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return v if v > 0 else default


def kind_of(c: dict[str, Any]) -> str:
    t = str(c.get("type") or "")
    if t.startswith(("rangehood", "hood")):
        return "hood"
    if c.get("row") == "upper" or t.startswith("wall"):
        return "wall"
    for start, kind in (("base_sink", "sink"), ("sink", "sink"), ("base_hob", "hob"), ("hob", "hob"),
                        ("base_drawer", "drawer"), ("oven", "oven"), ("tall", "tall"), ("fridge", "fridge"),
                        ("filler", "filler")):
        if t.startswith(start):
            return kind
    return "base"


def boxes_of(design: dict[str, Any]) -> list[dict[str, float | str]]:
    """The main wall's cabinets as boxes: kind, x (left edge), w, y (bottom), h, d, in mm."""
    wall = design.get("wall") or {}
    width = _num(wall.get("width_mm"), 3000)
    out = []
    for c in design.get("cabinets") or []:
        if c.get("wall", 0) != 0:
            continue  # only the main wall is marked on the photo
        kind = kind_of(c)
        w = _num(c.get("width_mm"), 600)
        x = width / 2 + (c.get("x_mm") or 0) - w / 2
        if kind == "hood":
            y, h, d = _num(c.get("mount_mm"), 1550), 200.0, _num(c.get("depth_mm"), 500)
        elif kind == "wall":
            h = _num(c.get("height_mm"), 700)
            y, d = _num(c.get("mount_mm"), 1450), _num(c.get("depth_mm"), 350)
        elif kind in ("tall", "oven", "fridge"):
            y, h, d = 0.0, _num(c.get("height_mm"), 2100), _num(c.get("depth_mm"), 600)
        else:
            y, h, d = 0.0, _num(c.get("height_mm"), 870), _num(c.get("depth_mm"), 600)
        out.append({"kind": kind, "x": x, "w": w, "y": y, "h": h, "d": d})
    return out


def _worktops(boxes: list[dict]) -> list[dict]:
    """One worktop over each run of base cabinets that touch."""
    bases = sorted((b for b in boxes if b["kind"] in ("base", "sink", "hob", "drawer", "filler") and b["y"] == 0),
                   key=lambda b: b["x"])
    runs: list[dict] = []
    for b in bases:
        if runs and b["x"] <= runs[-1]["x"] + runs[-1]["w"] + 5:
            r = runs[-1]
            r["w"] = max(r["x"] + r["w"], b["x"] + b["w"]) - r["x"]
            r["h0"] = max(r["h0"], b["h"])
        else:
            runs.append({"x": b["x"], "w": b["w"], "h0": b["h"]})
    return [{"kind": "worktop", "x": r["x"], "w": r["w"], "y": r["h0"], "h": 30.0, "d": 620.0} for r in runs]


# ─── Drawing ─────────────────────────────────────────────────────────────────

def _faces(cam: Camera, b: dict) -> list[tuple[list, tuple]]:
    """The box's faces the camera sees, back to front."""
    x0, x1, y0, y1, d = b["x"], b["x"] + b["w"], b["y"], b["y"] + b["h"], b["d"]
    e = cam.eye
    fill = WORKTOP if b["kind"] == "worktop" else FACE
    faces = []
    if e[1] > y1:
        faces.append(([(x0, y1, 0), (x1, y1, 0), (x1, y1, d), (x0, y1, d)], TOP))
    elif e[1] < y0:
        faces.append(([(x0, y0, 0), (x1, y0, 0), (x1, y0, d), (x0, y0, d)], SIDE))
    if e[0] < x0:
        faces.append(([(x0, y0, 0), (x0, y1, 0), (x0, y1, d), (x0, y0, d)], SIDE))
    elif e[0] > x1:
        faces.append(([(x1, y0, 0), (x1, y1, 0), (x1, y1, d), (x1, y0, d)], SIDE))
    faces.append(([(x0, y0, d), (x1, y0, d), (x1, y1, d), (x0, y1, d)], fill))
    return [([cam(*p) for p in pts], colour) for pts, colour in faces]


def _front(dr: ImageDraw.ImageDraw, cam: Camera, b: dict, lw: int) -> None:
    """Door and drawer lines: what makes each kind clear from the front."""
    x, w, y, h, d, kind = b["x"], b["w"], b["y"], b["h"], b["d"], b["kind"]

    def line(p, q):
        dr.line([cam(*p), cam(*q)], fill=LINE, width=lw)

    if kind in ("base", "sink", "hob"):
        line((x, h - 150, d), (x + w, h - 150, d))  # a drawer over the doors
        if kind == "sink" or (kind == "base" and w > 650):
            line((x + w / 2, 100, d), (x + w / 2, h - 150, d))
    elif kind == "drawer":
        for z in (h / 3, 2 * h / 3):
            line((x, z, d), (x + w, z, d))
    elif kind in ("tall", "wall") and w > 450:
        line((x + w / 2, y + 30, d), (x + w / 2, y + h - 30, d))
    elif kind == "oven":
        dr.polygon([cam(x + 60, 1450, d), cam(x + w - 60, 1450, d), cam(x + w - 60, 850, d), cam(x + 60, 850, d)],
                   outline=LINE, width=2 * lw)


def _on_top(dr: ImageDraw.ImageDraw, cam: Camera, b: dict, lw: int) -> None:
    """The hob's rings and the sink's basin and tap, on the worktop."""
    x, w, h, d, kind = b["x"], b["w"], b["h"], b["d"], b["kind"]
    top = h + 30
    if kind == "hob":
        r = 0.08 * w
        for cx in (0.3 * w, 0.7 * w):
            for cz in (0.3 * d, 0.65 * d):
                ring = [cam(x + cx + r * np.cos(a), top, cz + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 16)]
                dr.polygon(ring, outline=LINE, width=2 * lw)
    elif kind == "sink":
        dr.polygon([cam(x + 120, top, d - 120), cam(x + w - 120, top, d - 120),
                    cam(x + w - 120, top, d - 450), cam(x + 120, top, d - 450)], outline=LINE, width=2 * lw)
        dr.line([cam(x + w / 2, top, d - 520), cam(x + w / 2, top + 250, d - 520)], fill=LINE, width=3 * lw)


def _box(dr: ImageDraw.ImageDraw, cam: Camera, b: dict, lw: int) -> None:
    for pts, colour in _faces(cam, b):
        dr.polygon(pts, fill=colour, outline=LINE, width=lw)
    _front(dr, cam, b, lw)


def overlay(size: tuple[int, int], design: dict[str, Any], corners: list[list[float]]) -> Image.Image:
    """The design drawn on a transparent picture the size of the photo.
    ``corners``: the main wall's ceiling-left, ceiling-right, floor-right and
    floor-left corners, as fractions of the photo's width and height."""
    w, h = size
    wall = design.get("wall") or {}
    ceiling = _num(wall.get("height_mm"), 2700)
    cam = Camera([(cx * w, cy * h) for cx, cy in corners], _num(wall.get("width_mm"), 3000), ceiling, size)
    boxes = boxes_of(design)
    for hood in [b for b in boxes if b["kind"] == "hood"]:  # a chimney up to the ceiling
        boxes.append({"kind": "chimney", "x": hood["x"] + hood["w"] / 2 - 120, "w": 240.0,
                      "y": hood["y"] + hood["h"], "h": max(0.0, ceiling - hood["y"] - hood["h"]), "d": 260.0})

    def far_first(group):  # by the distance from the camera to the box's front middle
        return sorted(group, key=lambda b: -float(np.linalg.norm(
            np.array([b["x"] + b["w"] / 2, b["y"] + b["h"] / 2, b["d"]]) - cam.eye)))

    tall = ("tall", "oven", "fridge")
    bases = [b for b in boxes if b["y"] == 0 and b["kind"] not in tall]
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(out)
    lw = max(1, round(max(w, h) / 700))
    for b in far_first(bases):
        _box(dr, cam, b, lw)
    for b in _worktops(boxes):
        _box(dr, cam, b, lw)
    for b in bases:
        _on_top(dr, cam, b, lw)
    for b in far_first([b for b in boxes if b["kind"] in tall]):
        _box(dr, cam, b, lw)
    for b in far_first([b for b in boxes if b["y"] > 0]):  # wall cabinets, the hood and its chimney
        _box(dr, cam, b, lw)
    return out


def drawn_photo(photo: Image.Image, design: dict[str, Any], corners: list[list[float]]) -> tuple[Image.Image, Image.Image]:
    """The photo with the design drawn in, and the drawing's own shape (a mask:
    white where it covers the photo)."""
    photo = photo.convert("RGB")
    layer = overlay(photo.size, design, corners)
    out = photo.copy()
    out.paste(layer, (0, 0), layer)
    return out, layer.getchannel("A").point(lambda v: 255 if v else 0)


def can_draw(design: dict[str, Any] | None) -> bool:
    return bool(design and any(c.get("wall", 0) == 0 for c in design.get("cabinets") or []))


def clean_corners(value: Any) -> list[list[float]] | None:
    """Four [x, y] points, each a fraction of the photo (a little outside is fine:
    a corner can be just off the photo). None clears them."""
    if value is None:
        return None
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError("Mark four corners.")
    out = []
    for p in value:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ValueError("Each corner is [x, y].")
        x, y = float(p[0]), float(p[1])
        if not (-0.5 <= x <= 1.5 and -0.5 <= y <= 1.5):
            raise ValueError("A corner is too far off the photo.")
        out.append([round(x, 5), round(y, 5)])
    (tlx, tly), (trx, try_), (brx, bry), (blx, bly) = out
    if not (tlx < trx and blx < brx and tly < bly and try_ < bry):
        raise ValueError("Mark the corners in order: ceiling left, ceiling right, floor right, floor left.")
    return out
