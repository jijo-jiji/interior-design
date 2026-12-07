"""Test bench for the AI room visualizer: the same photos, options and seeds
for every version, so two versions can be compared fairly.

Each case is a test photo with fixed cabinet options (and a hand-traced mask
for old kitchens). Each case is rendered once per seed through the running
page server, then everything goes on one contact sheet:
one row per photo, the photo first, then one picture per seed.

    python backend/visualize_bench.py --recipe v1
    python backend/visualize_bench.py --recipe fill_raw --seeds 11 22 33

Needs the page server (port 8011) and ComfyUI running. About 3 minutes a
render on the RTX 2060 Super at "high", so 4 photos x 3 seeds is ~40 minutes.
"""
from __future__ import annotations

import argparse
import base64
import json
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "test_photos"

# photo, mask (None = whole photo), mode, options
CASES = [
    ("1_old_wood_kitchen.jpg", "masks/1_old_wood_kitchen_mask.png", "renovate",
     {"style": "flat_modern", "finish": "white_matte", "countertop": "white_quartz", "hardware": "matte_black"}),
    ("2_white_kitchen.jpg", "masks/2_white_kitchen_hand_mask.png", "renovate",
     {"style": "shaker", "finish": "navy", "countertop": "white_quartz", "hardware": "brushed_brass"}),
    ("3_empty_room.jpg", "masks/3_empty_room_hand_mask.png", "renovate",
     {"style": "shaker", "finish": "sage_green", "countertop": "white_quartz", "hardware": "brushed_brass"}),
    ("4_drawn_empty_room.png", None, "empty",
     {"style": "shaker", "finish": "sage_green", "countertop": "oak_butcher", "hardware": "brushed_brass"}),
]


def post(url: str, fields: dict, files: list[tuple[str, str, str, bytes]]) -> bytes:
    boundary = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for name, filename, ctype, data in files:
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                 f"Content-Type: {ctype}\r\n\r\n").encode() + data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    return urllib.request.urlopen(req, timeout=1800).read()


def sheet(rows: list[tuple[str, list[tuple[str, Path | None]]]], out: Path, title: str, h: int = 300) -> None:
    """rows: (row label, [(cell label, image path or None)])."""
    pad, head = 8, 22
    widths = []
    for _, cells in rows:
        w = 0
        for _, p in cells:
            if p is not None and p.exists():
                im = Image.open(p)
                w += int(im.width * h / im.height) + pad
            else:
                w += h + pad
        widths.append(w)
    W = max(widths) + pad
    H = 30 + len(rows) * (h + head + pad)
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 8), title, fill="black")
    y = 30
    for label, cells in rows:
        x = pad
        for cell_label, p in cells:
            d.text((x, y), f"{label} | {cell_label}" if x == pad else cell_label, fill="black")
            if p is not None and p.exists():
                im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
                im = im.resize((int(im.width * h / im.height), h))
            else:
                im = Image.new("RGB", (h, h), (230, 220, 210))
            canvas.paste(im, (x, y + head))
            x += im.width + pad
        y += h + head + pad
    canvas.save(out, quality=90)


def messy_mask(clean: bytes, seed: int = 7) -> bytes:
    """The clean hand mask as a salesperson's finger on a phone paints it: spilling
    past the edges, a few missed spots inside, and a few stray strokes onto the wall
    or floor. The same mess every time (fixed seed), so runs can be compared."""
    import io
    import random
    from PIL import ImageFilter
    rnd = random.Random(seed)
    m = Image.open(io.BytesIO(clean)).convert("L").point(lambda v: 255 if v > 127 else 0)
    w, h = m.size
    brush = round(w * 0.05)  # the page's default brush: 5% of the photo's width
    spill = round(w * 0.02) | 1  # odd size for the filter
    out = m.filter(ImageFilter.MaxFilter(spill))  # paint goes over the edges
    d = ImageDraw.Draw(out)
    inside = [(x, y) for x, y in ((rnd.randrange(w), rnd.randrange(h)) for _ in range(4000)) if m.getpixel((x, y))]
    for x, y in rnd.sample(inside, min(6, len(inside))):  # missed spots
        r = round(w * 0.025)
        d.ellipse((x - r, y - r, x + r, y + r), fill=0)
    edge = [p for p in inside if not m.getpixel((min(w - 1, p[0] + brush), p[1])) or not m.getpixel((p[0], min(h - 1, p[1] + brush)))]
    for x, y in rnd.sample(edge or inside, min(3, len(edge or inside))):  # strays off the edge
        dx, dy = rnd.choice([(1, 0), (0, 1), (1, 1), (-1, 1)])
        n = rnd.uniform(0.08, 0.15) * w
        d.line((x, y, x + dx * n, y + dy * n), fill=255, width=brush)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recipe", default="v1_stretch")
    ap.add_argument("--seeds", type=int, nargs="+", default=[11, 22, 33])
    ap.add_argument("--quality", default="high", choices=["low", "medium", "high"])
    ap.add_argument("--provider", default="comfyui", choices=["comfyui", "gemini", "openai"])
    ap.add_argument("--url", default="http://127.0.0.1:8011/api/visualize")
    ap.add_argument("--out", default=None, help="default: test_photos/bench/<recipe>")
    ap.add_argument("--only", nargs="*", help="photo file names to run (default: all)")
    ap.add_argument("--messy", action="store_true",
                    help="paint the masks as a finger on a phone would (spills, gaps, strays); saved as <photo>_messy_mask.png")
    ap.add_argument("--snap", action="store_true",
                    help="ask the server to tidy the mask to the cabinets it finds; the tidied mask is saved as <photo>_snapped_mask.png")
    ap.add_argument("--no-mask", action="store_true", help="send no painting, as a salesperson who only takes the photo")
    ap.add_argument("--find", action="store_true",
                    help="with nothing painted, the server uses the cabinets it finds; saved as <photo>_found_mask.png")
    ap.add_argument("--photo", help="one photo of your own (any path; kept out of the repo) instead of the cases")
    ap.add_argument("--modes", nargs="+", choices=["renovate", "empty", "furnished"],
                    help="run each photo in these modes, one row each (default: the case's own)")
    ap.add_argument("--project", default="", help="a client's id on the test server: the picture follows their design")
    args = ap.parse_args()

    tag = args.recipe if args.provider == "comfyui" else f"{args.provider}_{args.recipe}"
    out = Path(args.out) if args.out else PHOTOS / "bench" / tag
    out.mkdir(parents=True, exist_ok=True)
    log = []
    rows = []
    cases = CASES
    if args.photo:  # the look of the client's design that went wrong on 2026-12-07
        cases = [(str(Path(args.photo).resolve()), None, "empty",
                  {"style": "flat_modern", "finish": "charcoal", "countertop": "white_quartz", "hardware": "matte_black"})]
    cases = [(p, m, mode, o) for p, m, case_mode, o in cases for mode in (args.modes or [case_mode])]
    for photo, mask, mode, opts in cases:
        if args.only and Path(photo).name not in args.only:
            continue
        stem = Path(photo).stem + (f"_{mode}" if args.modes else "")
        img = (PHOTOS / photo).read_bytes()
        ctype = "image/png" if photo.endswith(".png") else "image/jpeg"
        files = [("photo", Path(photo).name, ctype, img)]
        cells = [("before", PHOTOS / photo)]
        if args.no_mask:
            mask = None
            if args.find:  # what the server will use, worked out the same way here to show on the sheet
                from visualize import auto_cabinet_mask
                found = auto_cabinet_mask(img)
                if found:
                    (out / f"{stem}_found_mask.png").write_bytes(found)
                    cells.append(("found mask", out / f"{stem}_found_mask.png"))
        if mask:
            mask_bytes = (PHOTOS / mask).read_bytes()
            if args.messy:
                mask_bytes = messy_mask(mask_bytes)
                (out / f"{stem}_messy_mask.png").write_bytes(mask_bytes)
                cells.append(("messy mask", out / f"{stem}_messy_mask.png"))
            if args.snap:  # what the server will use, worked out the same way here to show on the sheet
                from visualize import snap_to_cabinets
                (out / f"{stem}_snapped_mask.png").write_bytes(snap_to_cabinets(img, mask_bytes))
                cells.append(("snapped mask", out / f"{stem}_snapped_mask.png"))
            files.append(("mask", "mask.png", "image/png", mask_bytes))
        for seed in args.seeds:
            target = out / f"{stem}_seed{seed}.png"
            fields = {**opts, "notes": "", "quality": args.quality, "provider": args.provider, "mode": mode,
                      "local_model": "qwen_edit", "recipe": args.recipe, "seed": seed,
                      "consent_cloud": "true",  # our own test photos: no client's photo goes out
                      "snap": "true" if args.snap else "false",
                      "find_cabinets": "true" if args.find else "false",
                      **({"project_id": args.project} if args.project else {})}
            t = time.monotonic()
            try:
                res = json.loads(post(args.url, fields, files))
                target.write_bytes(base64.b64decode(res["image"].split(",", 1)[1]))
                entry = {"photo": photo, "seed": seed, "seconds": res.get("seconds"), "model": res.get("model"),
                         "prompt": res.get("prompt")}
            except urllib.error.HTTPError as exc:
                entry = {"photo": photo, "seed": seed, "error": f"{exc.code} {exc.read()[:300]!r}"}
            entry["wall_seconds"] = round(time.monotonic() - t)
            log.append(entry)
            print(json.dumps({k: v for k, v in entry.items() if k != "prompt"}), flush=True)
            cells.append((f"seed {seed}", target if target.exists() else None))
        rows.append((stem, cells))
        (out / "results.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
        sheet(rows, out / "sheet.jpg", f"{args.provider} | recipe {args.recipe} | quality {args.quality} | seeds {args.seeds}")
    print("sheet:", out / "sheet.jpg")


if __name__ == "__main__":
    main()
