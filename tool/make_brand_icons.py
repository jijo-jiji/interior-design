"""Draws Static Trace's app icons from the logo (option E, "Traced cabinet"):
the mark on the teal tile, as in assets/brand/static-trace-icon.svg.

    backend/.venv/Scripts/python.exe tool/make_brand_icons.py

Writes the browser and home-screen icons (web/favicon.png, web/icons/*), which
`flutter build web` copies into the sales app, and the Android launcher icons
(android/app/src/main/res/mipmap-*/ic_launcher.png). Drawn 8 times larger and
scaled down, so the lines are smooth.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
TEAL = (0x3D, 0x6B, 0x69, 255)
PAPER = (0xFA, 0xF7, 0xF2, 255)
SS = 8  # drawn this many times larger, then scaled down

# The mark in its 64 x 64 box (assets/brand/static-trace-mark.svg).
OUTLINE = [(32, 8), (54, 20), (54, 44), (32, 56), (10, 44), (10, 20), (32, 8)]
INNER = [[(10, 20), (32, 32), (54, 20)], [(32, 32), (32, 56)]]
FRONT = [(32, 32), (54, 20), (54, 44), (32, 56)]
CORNERS = FRONT


def icon(size: int, mark: float, radius: float = 0.0, line: float = 3.6, dot: float = 4.6) -> Image.Image:
    """The icon at `size` px: `mark` is the mark's share of the tile, `radius` the
    corner rounding as a share of the size (0: a full square, for icons that the
    phone shapes itself)."""
    big = size * SS
    k = big * mark / 64

    def at(p):
        return ((p[0] - 32) * k + big / 2, (p[1] - 32) * k + big / 2)

    tile = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    if radius:
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * radius, fill=TEAL)
    else:
        d.rectangle((0, 0, big, big), fill=TEAL)

    face = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(face).polygon([at(p) for p in FRONT], fill=PAPER[:3] + (round(255 * 0.22),))
    tile = Image.alpha_composite(tile, face)

    d = ImageDraw.Draw(tile)
    w = max(1, round(line * k))
    for path in [OUTLINE, *INNER]:
        d.line([at(p) for p in path], fill=PAPER, width=w, joint="curve")
    for p in OUTLINE + [q for path in INNER for q in path]:  # round the line ends and joins
        x, y = at(p)
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=PAPER)
    r = dot * k
    for p in CORNERS:
        x, y = at(p)
        d.ellipse((x - r, y - r, x + r, y + r), fill=PAPER)
    return tile.resize((size, size), Image.LANCZOS)


def save(img: Image.Image, rel: str, opaque: bool) -> None:
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    (img.convert("RGB") if opaque else img).save(path, optimize=True)
    print("wrote", rel, img.size)


# Browser tab: a rounded tile, lines a little thicker so they hold at 32 px.
save(icon(32, 0.78, radius=0.22, line=4.4, dot=5.4), "web/favicon.png", opaque=False)
# Home screen (iPhone, Android): a full square; the phone rounds the corners.
for n in (180, 192, 512):
    save(icon(n, 0.64), f"web/icons/Icon-{n}.png", opaque=True)
# Maskable: the mark inside the middle 80%, which every phone shape keeps.
for n in (192, 512):
    save(icon(n, 0.52), f"web/icons/Icon-maskable-{n}.png", opaque=True)
# Android app (APK): rounded tiles.
for folder, n in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
    thick = 1.2 if n <= 72 else 1.0
    save(icon(n, 0.66, radius=0.22, line=3.6 * thick, dot=4.6 * thick),
         f"android/app/src/main/res/mipmap-{folder}/ic_launcher.png", opaque=False)
