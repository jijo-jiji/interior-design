"""Sorts collected photos into usable and not, with the app's label model.

    python tool/wall_corner_training/prune.py PHOTO_DIR [--apply]

For each photo: what share of it the segmentation model calls wall, cabinet,
person, painting. A kitchen wall photo has cabinets and wall and no people.
Prints a verdict per photo; with --apply, moves the rejected ones into
PHOTO_DIR/rejected/ (nothing is deleted) so mark.py shows only the rest.
The marking page's skip still catches what this misses.
"""
import argparse
import shutil
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
MODELS = Path(__file__).resolve().parents[2] / "assets" / "models"
# ADE20K ids, as the app uses them (lib/features/trace/utils/opening_finder.dart).
WALL, FLOOR, CEILING, WINDOW, CABINET, PERSON, DOOR, PAINTING = 1, 4, 6, 9, 11, 13, 15, 23
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}


def shares(seg, photo):
    x = np.asarray(photo.resize((512, 512), Image.BILINEAR), np.float32) / 127.5 - 1
    logits = seg.run(None, {seg.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0]
    ids = logits.argmax(0)
    return {k: float((ids == k).mean()) for k in (WALL, FLOOR, CEILING, CABINET, PERSON, PAINTING)}


def verdict(s):
    if s[PERSON] > 0.02:
        return "people in the photo"
    if s[CABINET] < 0.06:
        return "hardly any cabinets"
    if s[WALL] < 0.06:
        return "hardly any wall"
    if s[PAINTING] > 0.25:
        return "looks like a painting or poster"
    if s[CABINET] > 0.75:
        return "too close: cabinets fill the photo"
    return None


def room_verdict(s):
    """An empty room facing one wall: mostly wall, some floor, no people."""
    if s[PERSON] > 0.02:
        return "people in the photo"
    if s[WALL] < 0.30:
        return "not much wall"
    if s[FLOOR] < 0.04:
        return "no floor showing: the wall's bottom edge may be out of shot"
    if s[CABINET] > 0.25:
        return "a fitted room, not an empty one"
    if s[PAINTING] > 0.15:
        return "pictures cover the wall"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--apply", action="store_true", help="move rejected photos to rejected/")
    ap.add_argument("--rooms", action="store_true", help="judge as empty rooms rather than kitchens")
    args = ap.parse_args()
    judge = room_verdict if args.rooms else verdict
    folder = Path(args.folder)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    seg = ort.InferenceSession(str(MODELS / "wall_segment.onnx"), opts, providers=["CPUExecutionProvider"])
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in PHOTO_TYPES)
    kept, rejected = 0, {}
    for p in files:
        photo = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        s = shares(seg, photo)
        why = judge(s)
        tag = f"wall {s[WALL]:.0%} floor {s[FLOOR]:.0%} cab {s[CABINET]:.0%} person {s[PERSON]:.0%}"
        if why:
            rejected[p] = why
            print(f"  out  {p.name[:48]:48s} {tag}  ({why})")
        else:
            kept += 1
            print(f"  keep {p.name[:48]:48s} {tag}")
    print(f"\n{kept} kept, {len(rejected)} rejected of {len(files)}")
    if args.apply and rejected:
        out = folder / "rejected"
        out.mkdir(exist_ok=True)
        for p, why in rejected.items():
            shutil.move(str(p), out / p.name)
            mark = p.with_suffix(".json")
            if mark.exists():
                shutil.move(str(mark), out / mark.name)
        (out / "why.txt").write_text("\n".join(f"{p.name}\t{why}" for p, why in rejected.items()), encoding="utf-8")
        print(f"moved to {out}")


if __name__ == "__main__":
    main()
