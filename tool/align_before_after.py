"""Lines up an AI picture (after) with the photo it was made from (before), for
a before/after slider: the AI often zooms or shifts the room a little. Finds the
affine stretch and shift of `after` whose edges best match the photo's edges,
then writes both pictures cropped to the part they share (after-aligned.jpg,
before-aligned.jpg, 1400 px wide), a checkerboard and a half-and-half split to
judge the fit by eye, and the transform (p.json; a second run reuses it).

    backend/.venv/Scripts/python.exe tool/align_before_after.py before.jpg after.jpg out_dir

Used for the landing page's slider (frontend/landing/src/assets/kitchen-*-aligned.jpg):
edge match 0.82, the AI picture is the photo enlarged 1.16 times.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage, optimize

before_path, after_path, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
B = Image.open(before_path).convert("RGB")
A = Image.open(after_path).convert("RGB")
W, H = B.size


def edges(img: Image.Image, k: int) -> np.ndarray:
    g = np.asarray(img.convert("L").resize((W // k, H // k), Image.LANCZOS), dtype=float)
    gx, gy = ndimage.sobel(g, 1), ndimage.sobel(g, 0)
    m = ndimage.gaussian_filter(np.hypot(gx, gy), 1.2)
    return m / (m.std() + 1e-9)


def warp(img: np.ndarray, p, k: int) -> tuple[np.ndarray, np.ndarray]:
    # p maps a before pixel (x, y) to an after pixel: ax = p0 x + p1 y + p2, ay = p3 x + p4 y + p5 (full-size px)
    M = np.array([[p[4], p[3]], [p[1], p[0]]])
    o = np.array([p[5] / k, p[2] / k])
    w = ndimage.affine_transform(img, M, offset=o, order=1, cval=np.nan)
    return np.nan_to_num(w), ~np.isnan(w)


def score(p, eb, ea, k):
    wa, ok = warp(ea, p, k)
    if ok.mean() < 0.6:
        return 1.0
    x, y = eb[ok], wa[ok]
    x, y = x - x.mean(), y - y.mean()
    return -(x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-9)


best = None
saved = out / "p.json"
if saved.exists():
    best = json.load(open(saved))
for k in (() if saved.exists() else (8, 4, 2)):
    eb, ea = edges(B, k), edges(A, k)
    if best is None:  # a coarse search over scale and shift around the centre
        cands = []
        for s in np.linspace(0.8, 1.05, 11):
            for dx in np.linspace(-120, 120, 13):
                for dy in np.linspace(-120, 120, 13):
                    p = [s, 0, (1 - s) * W / 2 + dx, 0, s, (1 - s) * H / 2 + dy]
                    cands.append((score(p, eb, ea, k), p))
        cands.sort(key=lambda c: c[0])
        starts = [c[1] for c in cands[:4]]
    else:
        starts = [best]
    results = [optimize.minimize(score, p0, args=(eb, ea, k), method="Nelder-Mead",
                                 options={"xatol": 1e-4, "fatol": 1e-5, "maxiter": 1500})
               for p0 in starts]
    r = min(results, key=lambda r: r.fun)
    best = list(r.x)
    print(f"k={k} ncc={-r.fun:.4f} p={np.round(best, 4).tolist()}")

p = best
json.dump(p, open(saved, "w"))
# The part of the photo that the AI picture covers: the photo's pixels whose mapped point lands inside `after`.
ys, xs = np.mgrid[0:H, 0:W]
ax = p[0] * xs + p[1] * ys + p[2]
ay = p[3] * xs + p[4] * ys + p[5]
inside = (ax >= 0) & (ax <= A.size[0] - 1) & (ay >= 0) & (ay <= A.size[1] - 1)
# The biggest box inside: the columns that are inside along the middle row, the rows along the middle column, then shrink until every pixel is inside.
cols = np.where(inside[H // 2])[0]
rows = np.where(inside[:, W // 2])[0]
x0, x1, y0, y1 = int(cols.min()), int(cols.max()), int(rows.min()), int(rows.max())
while not inside[y0:y1 + 1, x0:x1 + 1].all():
    x0, x1, y0, y1 = x0 + 1, x1 - 1, y0 + 1, y1 - 1
# keep the photo's 1412:941 shape
want = W / H
cw, ch = x1 - x0, y1 - y0
if cw / ch > want:
    nw = int(ch * want); x0 += (cw - nw) // 2; x1 = x0 + nw
else:
    nh = int(cw / want); y0 += (ch - nh) // 2; y1 = y0 + nh
print("crop", x0, y0, x1, y1)

warped = A.transform((W, H), Image.AFFINE, data=(p[0], p[1], p[2], p[3], p[4], p[5]), resample=Image.BICUBIC)
bc = B.crop((x0, y0, x1, y1)).resize((1400, round(1400 / want)), Image.LANCZOS)
ac = warped.crop((x0, y0, x1, y1)).resize(bc.size, Image.LANCZOS)
bc.save(out / "before-aligned.jpg", quality=86, optimize=True)
ac.save(out / "after-aligned.jpg", quality=86, optimize=True)

# checkerboard and a half-and-half split, to judge the fit
sq = 100
cb = np.array(bc).copy()
an = np.array(ac)
for i in range(0, cb.shape[0], sq):
    for j in range(0, cb.shape[1], sq):
        if (i // sq + j // sq) % 2:
            cb[i:i + sq, j:j + sq] = an[i:i + sq, j:j + sq]
Image.fromarray(cb).save(out / "check-checker.jpg", quality=80)
split = np.array(bc).copy()
split[:, split.shape[1] // 2:] = an[:, split.shape[1] // 2:]
Image.fromarray(split).save(out / "check-split.jpg", quality=80)
json.dump({"p": p, "crop": [x0, y0, x1, y1], "size": list(bc.size)}, open(out / "align.json", "w"), indent=1)
