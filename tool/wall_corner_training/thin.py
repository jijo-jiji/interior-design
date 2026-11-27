"""Thins repeated photo series: python thin.py PHOTO_DIR [--per 6]

Commons uploaders often add dozens of photos of one kitchen. Many near-
identical views would teach the model that one kitchen, so only the first
[per] photos whose titles start with the same four words are kept; the rest
move to PHOTO_DIR/rejected/ (nothing is deleted).
"""
import argparse
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--per", type=int, default=6)
args = ap.parse_args()
folder = Path(args.folder)
sources = json.loads((folder / "sources.json").read_text(encoding="utf-8"))
present = {p.name for p in folder.glob("*.jpg")}
groups = defaultdict(list)
for s in sources:
    if s["file"] in present:
        key = " ".join(re.findall(r"\w+", s["title"][5:].lower())[:4])
        groups[key].append(s["file"])
out = folder / "rejected"
out.mkdir(exist_ok=True)
moved = []
for key, files in groups.items():
    for f in files[args.per:]:
        shutil.move(str(folder / f), out / f)
        moved.append(f"{f}\tsame series as {files[0]} ({key})")
with (out / "why.txt").open("a", encoding="utf-8") as w:
    w.write("\n" + "\n".join(moved) + "\n")
print(f"{len(moved)} moved as repeats; {len(present) - len(moved)} photos left; "
      f"largest series: {max(len(v) for v in groups.values())}")
