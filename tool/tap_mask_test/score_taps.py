"""Would tapping cabinets beat painting them with a finger? Scores SAM 2.1 outlines from
taps against the bench's hand-traced masks, next to visualize_bench.messy_mask.

    python tool/tap_mask_test/score_taps.py SAM2_DIR OUT_DIR

SAM2_DIR holds the four files listed in backend/models/README.md. A tap on something
already selected is skipped, as a person would. Each tap is shifted by up to 1% of the
photo; three rounds. Not used by the app.
"""
import io, random, sys, time
from pathlib import Path
import numpy as np
import onnxruntime as ort
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.visualize_bench import messy_mask  # noqa: E402

# One tap per door, drawer, side panel and worktop, in % of the photo.
TAPS = {
    "1_old_wood_kitchen": ("1_old_wood_kitchen_mask", [(5, 8), (19, 14), (27, 30), (20, 36), (24, 70), (33, 70), (33, 61), (26, 57.5),
        (35, 41), (39, 37), (44, 37), (48, 41), (36, 63), (34, 54), (55, 54), (90, 60), (57, 63), (62, 63), (60, 56.5),
        (67, 39), (69.5, 38), (73, 37), (77.5, 34), (82.5, 31), (90, 27), (98, 25), (67, 62), (71, 66), (76, 72), (85, 82),
        (67, 57), (71, 59), (77, 62), (86, 66), (96, 80)]),
    "2_white_kitchen": ("2_white_kitchen_hand_mask", [(1.5, 38), (9, 38), (22, 34), (22, 42), (31, 38), (33, 32), (37, 35), (20, 54), (5, 66),
        (5, 59), (22, 66), (36, 57), (36, 61.5), (36, 67), (41, 58), (72, 37), (76, 40), (82, 40), (74, 50.5), (90, 60), (68, 58), (73, 62)]),
    "3_empty_room": ("3_empty_room_hand_mask", [(51, 50), (54, 33), (60, 28), (63.5, 30), (59, 41), (63.5, 42), (84, 15), (93, 11), (86, 33),
        (95, 31), (68, 56.2), (78, 58), (56, 62), (59.5, 59), (59.5, 61.5), (59.5, 64), (63.5, 65), (69.5, 67), (76, 70), (98.5, 75)]),
}
MEAN, STD = np.array((.485, .456, .406), np.float32), np.array((.229, .224, .225), np.float32)


def score(m, gt):
    return {"iou": (m & gt).sum() / (m | gt).sum(), "missed": (gt & ~m).sum() / gt.sum(), "spill": (m & ~gt).sum() / gt.sum()}


def main(sam, out):
    cpu = ["CPUExecutionProvider"]
    enc = ort.InferenceSession(str(sam / "vision_encoder.onnx"), providers=cpu)
    dec = ort.InferenceSession(str(sam / "prompt_encoder_mask_decoder.onnx"), providers=cpu)
    for name, (mask_name, taps) in TAPS.items():
        img = Image.open(ROOT / "test_photos" / f"{name}.jpg").convert("RGB")
        w, h = img.size
        raw = (ROOT / "test_photos/masks" / f"{mask_name}.png").read_bytes()
        gt = np.asarray(Image.open(io.BytesIO(raw)).convert("L").resize((w, h))) > 127
        messy = np.asarray(Image.open(io.BytesIO(messy_mask(raw))).convert("L").resize((w, h))) > 127
        t = time.time()
        x = (np.asarray(img.resize((1024, 1024), Image.BILINEAR), np.float32) / 255 - MEAN) / STD
        emb = enc.run(None, {"pixel_values": x.transpose(2, 0, 1)[None]})
        t_enc = time.time() - t
        feeds = {f"image_embeddings.{i}": e for i, e in enumerate(emb)}
        show = lambda s: "  ".join(f"{k} {v:4.0%}" for k, v in s.items())
        print(f"\n{name}  (reading the photo {t_enc:.1f}s)\n  finger painting      {show(score(messy, gt))}")
        for pick in ("best", "largest"):
            rounds, used, secs, worst = [], [], [], []
            for r in range(3):
                rnd = random.Random(r)
                sel = np.zeros((h, w), bool)
                n = 0
                for px, py in taps:
                    px, py = min(99.5, px + rnd.uniform(-1, 1)), min(99.5, py + rnd.uniform(-1, 1))
                    if sel[int(py * h / 100), int(px * w / 100)]:
                        continue
                    t = time.time()
                    o = dec.run(None, {"input_points": np.array([[[[px * 10.24, py * 10.24]]]], np.float32),
                                       "input_labels": np.array([[[1]]], np.int64),
                                       "input_boxes": np.zeros((1, 0, 4), np.float32), **feeds})
                    secs.append(time.time() - t)
                    iou, masks = o[0][0, 0], o[1][0, 0]
                    good = [int(iou.argmax())] if pick == "best" else [i for i in range(len(iou)) if iou[i] >= .8 * iou.max()]
                    m = masks[max(good, key=lambda i: (masks[i] > 0).sum())]
                    m = np.asarray(Image.fromarray(m.astype(np.float32)).resize((w, h), Image.BILINEAR)) > 0
                    if r == 0:
                        worst.append(((m & ~gt).sum() / gt.sum(), (round(px), round(py))))
                    sel |= m
                    n += 1
                k = np.ones((9, 9))  # close the thin gaps between neighbouring doors
                sel = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(sel, 20, mode="edge"), k, iterations=2))[20:-20, 20:-20]
                rounds.append(score(sel, gt)); used.append(n)
                if r == 0:
                    o = np.asarray(img, np.float32).copy()
                    for a, c in ((sel & gt, (0, 200, 0)), (sel & ~gt, (255, 0, 0)), (gt & ~sel, (0, 80, 255))):
                        o[a] = o[a] * .5 + np.array(c) * .5
                    Image.fromarray(o.astype(np.uint8)).save(out / f"{name}_{pick}.jpg")
            avg = {k: np.mean([s[k] for s in rounds]) for k in rounds[0]}
            print(f"  taps, {pick:8s} guess  {show(avg)}   iou per round {[round(float(s['iou']), 2) for s in rounds]}  taps {used}  "
                  f"{np.mean(secs) * 1000:.0f} ms a tap  worst spills {[(f'{a:.0%}', p) for a, p in sorted(worst)[-2:]]}")


main(Path(sys.argv[1]), Path(sys.argv[2]))
