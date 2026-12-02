"""Does the local model follow Extra notes written in Malay as well as in English?

Same photo, options and seed; only the note's language changes. The bench's
no-note picture (test_photos/bench/v1_stretch) is shown next to them.

    python backend/visualize_lang_test.py
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

from visualize_bench import CASES, PHOTOS, post, sheet

NOTES = {
    "2_white_kitchen.jpg": ("glass doors on all the upper wall cabinets",
                            "pintu kaca pada semua kabinet dinding atas"),
    "3_empty_room.jpg": ("add LED strip lights under the upper cabinets",
                         "tambah lampu LED di bawah kabinet atas"),
    "4_drawn_empty_room.png": ("add a tall pantry cabinet on the left side",
                               "tambah kabinet pantri tinggi di sebelah kiri"),
}
SEED = 11


def main() -> None:
    out = PHOTOS / "bench" / "malay"
    out.mkdir(parents=True, exist_ok=True)
    rows, log = [], []
    for photo, mask, mode, opts in CASES:
        if photo not in NOTES:
            continue
        stem = Path(photo).stem
        files = [("photo", photo, "image/png" if photo.endswith(".png") else "image/jpeg", (PHOTOS / photo).read_bytes())]
        if mask:
            files.append(("mask", "mask.png", "image/png", (PHOTOS / mask).read_bytes()))
        cells = [("no note", PHOTOS / "bench" / "v1_stretch" / f"{stem}_seed{SEED}.png")]
        for lang, note in zip(("English", "Malay"), NOTES[photo]):
            target = out / f"{stem}_{lang.lower()}.png"
            if not target.exists():
                fields = {**opts, "notes": note, "quality": "high", "provider": "comfyui", "mode": mode,
                          "local_model": "qwen_edit", "seed": SEED}
                res = json.loads(post("http://127.0.0.1:8011/api/visualize", fields, files))
                target.write_bytes(base64.b64decode(res["image"].split(",", 1)[1]))
                log.append({"photo": photo, "lang": lang, "note": note, "seconds": res.get("seconds")})
                print(json.dumps(log[-1]), flush=True)
            cells.append((f"{lang}: {note}", target))
        rows.append((stem, cells))
        sheet(rows, out / "sheet.jpg", f"Extra notes in English vs Malay, seed {SEED}, recipe v1_stretch", h=380)
    print("sheet:", out / "sheet.jpg")


if __name__ == "__main__":
    main()
