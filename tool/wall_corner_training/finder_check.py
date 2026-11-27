"""Runs the app's own depth-patch corner finder on real photos, and scores it.

    python tool/wall_corner_training/finder_check.py OUT_DIR PHOTO [PHOTO ...]

The finder (lib/features/trace/utils/corner_finder.dart) is what places the
corners on an empty wall in the app. It's Dart, so this works in three steps:
  1. here: each photo's depth map, made as the app makes it (Depth Anything
     V2 Small, short side 518 px), saved to OUT_DIR;
  2. `flutter test test/finder_on_photos_test.dart` with FINDER_DIR=OUT_DIR
     runs the real finder on them (this script starts it);
  3. here again: its corners scored against PHOTO.json (from mark.py) where
     there is one, and drawn on the photo (red; marked corners white).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
REPO = Path(__file__).resolve().parents[2]
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def depth_of(session, photo: Image.Image) -> np.ndarray:
    """Inverse depth, as corner_suggester_device.dart computes it."""
    w, h = photo.size
    s = 518 / min(w, h)
    dw, dh = int(round(w * s / 14)) * 14, int(round(h * s / 14)) * 14
    x = np.asarray(photo.resize((dw, dh), Image.BICUBIC), np.float32) / 255
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)
    return session.run(None, {session.get_inputs()[0].name: x})[0][0].astype("<f4")


def main():
    out, photos = Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]]
    out.mkdir(parents=True, exist_ok=True)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    depth_model = ort.InferenceSession(str(REPO / "assets" / "models" / "wall_depth.onnx"), opts,
                                       providers=["CPUExecutionProvider"])
    index = []
    for i, p in enumerate(photos):
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        d = depth_of(depth_model, im)
        name = f"{i:04d}.depth"
        (out / name).write_bytes(d.tobytes())
        index.append({"photo": str(p.resolve()), "depth": name, "w": int(d.shape[1]), "h": int(d.shape[0]),
                      "photo_px": list(im.size)})
        print(f"depth {i + 1}/{len(photos)} {p.name}", flush=True)
    (out / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")

    # The app's finder, in Dart.
    env = dict(os.environ, FINDER_DIR=str(out.resolve()))
    flutter = "flutter.bat" if os.name == "nt" else "flutter"
    r = subprocess.run([flutter, "test", "test/finder_on_photos_test.dart"], cwd=REPO, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not (out / "found.json").exists():
        sys.exit("the Dart finder failed:\n" + r.stdout[-3000:] + r.stderr[-2000:])
    found = json.loads((out / "found.json").read_text(encoding="utf-8"))

    placed = scored = 0
    errors = []
    for item, corners in zip(index, found):
        p = Path(item["photo"])
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        w, h = im.size
        line = f"{p.stem[:40]:40s} "
        truth = None
        tj = p.with_suffix(".json")
        if tj.exists():
            t = json.loads(tj.read_text(encoding="utf-8"))
            if "wall_corners_px" in t:
                tw, th = t.get("photo_px", [w, h])
                truth = np.array(t["wall_corners_px"], float) * [w / tw, h / th]
        if corners is None:
            line += "no corners (left for hand placing)"
        else:
            placed += 1
            c = np.array(corners) * [w, h]
            line += "placed"
            if truth is not None:
                e = np.hypot(*(c - truth).T)
                scored += 1
                errors.append(e.max() / w)
                line += f", worst corner {e.max():.0f} px ({e.max() / w:.1%} of the width)"
        print(line)
        view = im.copy()
        dr = ImageDraw.Draw(view)
        if truth is not None:
            q = [tuple(v) for v in truth]
            dr.line(q + [q[0]], fill=(255, 255, 255), width=max(3, w // 300))
        if corners is not None:
            q = [tuple(v) for v in np.array(corners) * [w, h]]
            dr.line(q + [q[0]], fill=(255, 40, 40), width=max(3, w // 300))
        view.thumbnail((900, 900))
        view.save(out / f"{p.stem}.jpg", quality=85)
    print(f"\nplaced corners on {placed} of {len(index)} photos", end="")
    if errors:
        print(f"; on the {scored} marked ones the worst corner was a median {np.median(errors):.1%} "
              f"of the width (max {max(errors):.1%})")
    else:
        print()


if __name__ == "__main__":
    main()
