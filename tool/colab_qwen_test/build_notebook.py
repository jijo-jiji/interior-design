"""Builds qwen_speed_test.ipynb and leftover_wood_test.ipynb: the visualizer's fixed-seed bench (visualize_bench.py)
for Google Colab, to time Qwen-Image-Edit on a bigger graphics card.

    python tool/colab_qwen_test/build_notebook.py

The masks, prompts, workflow and paste-back are taken from backend/visualize.py, so the
pictures can be compared with the ones from the PC. Only the repo's own test photos go in.
Run again after changing any of those. A test only: Colab may not host the live app.
"""
import base64
import inspect
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend import visualize as v  # noqa: E402
from backend.visualize_bench import CASES, PHOTOS  # noqa: E402
import tint  # noqa: E402  (beside this file)

RECIPE = v.RECIPES[v.DEFAULT_RECIPE]
SEEDS = [11, 22, 33]
HF = "https://huggingface.co/"

buf = io.BytesIO()
cases = []
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for photo, mask, mode, o in CASES:
        z.write(PHOTOS / photo, photo)
        if mask:
            z.write(PHOTOS / mask, mask)
        cases.append({"photo": photo, "mask": mask, "rgb": tint.FINISH_RGB[o["finish"]], "prompt": v.build_prompt(
            o["style"], o["finish"], o["countertop"], o["hardware"], "", mode, RECIPE["wording"])})
    z.writestr("cases.json", json.dumps(cases))
    z.write(v.COMFYUI_WORKFLOWS["qwen_edit"], "workflow.json")
data = base64.b64encode(buf.getvalue()).decode()

app_code = "\n\n".join(inspect.getsource(f) for f in (
    v._fill_placeholders, v._pad_tall_photo, v._crop_back, v._prep_mask, v._stretch_mask, v._finish_masked))

SETUP = f'''#@title 1. Check the GPU, install ComfyUI, download Qwen (about 38 GB)
import os, subprocess, time
print(subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; free -g | head -2; df -h /content | tail -1",
                     shell=True, capture_output=True, text=True).stdout)
t0 = time.time()
def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode: raise RuntimeError(cmd + "\\n" + (r.stdout + r.stderr)[-3000:])
if not os.path.exists("/content/ComfyUI"):
    sh("git clone --depth 1 https://github.com/comfyanonymous/ComfyUI /content/ComfyUI")
    sh("git clone --depth 1 https://github.com/city96/ComfyUI-GGUF /content/ComfyUI/custom_nodes/ComfyUI-GGUF")
sh("pip install -q -r /content/ComfyUI/requirements.txt -r /content/ComfyUI/custom_nodes/ComfyUI-GGUF/requirements.txt")
sh("which aria2c || (apt-get -qq update && apt-get -qq install -y aria2)")
FILES = {{
  "unet/qwen-image-edit-2511-Q3_K_M.gguf": "{HF}unsloth/Qwen-Image-Edit-2511-GGUF/resolve/main/qwen-image-edit-2511-Q3_K_M.gguf",
  "unet/qwen-image-edit-2511-Q6_K.gguf": "{HF}unsloth/Qwen-Image-Edit-2511-GGUF/resolve/main/qwen-image-edit-2511-Q6_K.gguf",
  "loras/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors": "{HF}lightx2v/Qwen-Image-Edit-2511-Lightning/resolve/main/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
  "text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors": "{HF}Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors",
  "vae/qwen_image_vae.safetensors": "{HF}Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors",
}}
for name, url in FILES.items():
    folder, file = name.split("/")
    sh(f"aria2c -q -c -x 8 -s 8 -d /content/ComfyUI/models/{{folder}} -o {{file}} {{url}}")
    print("got", file, round(time.time() - t0), "s")
print("SETUP DONE in", round(time.time() - t0), "s")
'''

DATA = f'''#@title 2. The 4 test photos, their masks and prompts
import base64, io, json, zipfile
zipfile.ZipFile(io.BytesIO(base64.b64decode("{data}"))).extractall("/content/bench")
CASES = json.load(open("/content/bench/cases.json"))
print("PHOTOS READY:", [c["photo"] for c in CASES])
'''

RUN = f'''#@title 3. Start ComfyUI and the bench code
import io, json, os, subprocess, time, uuid, requests
import numpy as np
from typing import Any
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from IPython.display import display

class HTTPException(Exception):
    def __init__(self, status_code=0, detail=""): super().__init__(detail)

# ---- from backend/visualize.py ----
{app_code}

{inspect.getsource(tint.tint_hidden)}# -----------------------------------

URL = "http://127.0.0.1:8188"
PASTE, PAD, HIDE = {RECIPE["paste"]!r}, {RECIPE["pad"]!r}, {RECIPE["hide"]!r}
SEEDS = {SEEDS!r}
WF = json.load(open("/content/bench/workflow.json"))
WF.pop("_readme", None); WF.pop("_steps_override", None)
server = None
TINT = False

def start():
    """A fresh ComfyUI, so the first picture shows a cold start."""
    global server
    if server: server.terminate(); server.wait()
    server = subprocess.Popen(["python", "main.py", "--listen", "127.0.0.1"], cwd="/content/ComfyUI",
                              stdout=open("/content/comfy.log", "a"), stderr=subprocess.STDOUT)
    for _ in range(180):
        try:
            requests.get(URL + "/system_stats", timeout=2); return
        except requests.RequestException: time.sleep(1)
    raise RuntimeError("ComfyUI did not start: " + open("/content/comfy.log").read()[-3000:])

def render(case, seed, model):
    t = time.time()
    data = open("/content/bench/" + case["photo"], "rb").read()
    masked = None
    if case["mask"]:
        data, original, soft = _prep_mask(data, open("/content/bench/" + case["mask"], "rb").read(), HIDE)
        masked = (original, soft)
        if TINT: data = tint_hidden(data, soft, case["rgb"])
    data, box = _pad_tall_photo(data) if PAD else (data, None)
    name = requests.post(URL + "/upload/image", files={{"image": (uuid.uuid4().hex + ".png", data)}}).json()["name"]
    graph = _fill_placeholders(WF, {{"{{{{IMAGE}}}}": name, "{{{{PROMPT}}}}": case["prompt"], "{{{{SEED}}}}": seed,
                                    "{{{{STEPS}}}}": 4, "{{{{MEGAPIXELS}}}}": 1.0}})
    graph["1"]["inputs"]["unet_name"] = model
    r = requests.post(URL + "/prompt", json={{"prompt": graph}})
    if r.status_code != 200: raise RuntimeError(r.text[:2000])
    pid = r.json()["prompt_id"]
    while True:
        time.sleep(0.25)
        e = requests.get(f"{{URL}}/history/{{pid}}").json().get(pid)
        if server.poll() is not None: raise RuntimeError("ComfyUI stopped: " + open("/content/comfy.log").read()[-2000:])
        if not e: continue
        if e["status"]["status_str"] == "error": raise RuntimeError(str(e["status"])[-2000:])
        if e["status"].get("completed"): break
    img = [i for o in e["outputs"].values() for i in o.get("images", [])][0]
    out = requests.get(URL + "/view", params={{"filename": img["filename"], "subfolder": img["subfolder"], "type": img["type"]}}).content
    if box: out = _crop_back(out, box)
    if masked: out = _finish_masked(out, *masked, PASTE)
    return Image.open(io.BytesIO(out)).convert("RGB"), round(time.time() - t, 1)

def bench(model, h=420):
    start()
    times, rows = [], []
    for c in CASES:
        row = [ImageOps.exif_transpose(Image.open("/content/bench/" + c["photo"])).convert("RGB")]
        for s in SEEDS:
            im, sec = render(c, s, model)
            row.append(im); times.append(sec)
            im.save(f"/content/bench/{{model}}_{{c['photo']}}_{{s}}.png")
            print(c["photo"], "seed", s, sec, "s", flush=True)
        rows.append([i.resize((round(i.width * h / i.height), h)) for i in row])
    sheet = Image.new("RGB", (max(sum(i.width + 8 for i in r) for r in rows), (h + 8) * len(rows)), "white")
    for y, r in enumerate(rows):
        x = 0
        for i in r: sheet.paste(i, (x, y * (h + 8))); x += i.width + 8
    warm = sorted(times[1:])
    print("RESULT", json.dumps({{"model": model, "first_s": times[0], "warm_median_s": warm[len(warm) // 2],
                                "warm_min_s": warm[0], "warm_max_s": warm[-1], "all": times}}))
    print(subprocess.run("nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv,noheader", shell=True, capture_output=True, text=True).stdout)
    sheet.save(f"/content/bench/sheet_{{model}}.jpg", quality=88)
    display(Image.open(f"/content/bench/sheet_{{model}}.jpg"))

start(); print("COMFYUI READY")
'''

cells = [
    ("markdown", "# Qwen speed test\nThe visualizer's fixed-seed bench on a Colab GPU: 4 test photos x 3 seeds. Left column: the photo before.\n\nRun cells 1-5, then cell 6 to hand the GPU back so it stops using compute units."),
    ("code", SETUP), ("code", DATA), ("code", RUN),
    ("code", '#@title 4. Q3_K_M: the same model file as on the PC\nbench("qwen-image-edit-2511-Q3_K_M.gguf")'),
    ("code", '#@title 5. Q6_K: a larger, more exact version that does not fit the PC\nbench("qwen-image-edit-2511-Q6_K.gguf")'),
    ("code", '#@title 6. Hand the GPU back (pictures not shown above are lost)\nfrom google.colab import runtime\nruntime.unassign()'),
]


def write(name, cells):
    nb = {"nbformat": 4, "nbformat_minor": 0,
          "metadata": {"accelerator": "GPU", "colab": {"gpuType": "L4", "provenance": []},
                       "kernelspec": {"name": "python3", "display_name": "Python 3"}},
          "cells": [{"cell_type": k, "metadata": {"cellView": "form"} if k == "code" else {}, "source": s.splitlines(True),
                     **({"outputs": [], "execution_count": None} if k == "code" else {})} for k, s in cells]}
    for kind, s in cells:
        if kind == "code":
            compile(s, "cell", "exec")
    out = Path(__file__).with_name(name)
    out.write_text(json.dumps(nb), encoding="utf-8")
    print(out, round(out.stat().st_size / 1e6, 2), "MB")


write("qwen_speed_test.ipynb", cells)

# One change against the speed test's cell 4 (same photos, seeds and model file). The drawn
# room has no mask, so the change can't touch it: left out. No last cell: "Run all" is safe,
# disconnect the runtime by hand afterwards.
q3_only = "\n".join(line for line in SETUP.splitlines() if "Q6_K" not in line).replace("about 38 GB", "about 20 GB")
write("leftover_wood_test.ipynb", [
    ("markdown", "# Leftover wood test\nOne change: the old cabinets are hidden in the new cabinet colour, not their old one. "
                 "Compare with cell 4 of qwen_speed_test. Left column: the photo before.\n\n"
                 "Run all, then Runtime > Disconnect and delete runtime."),
    ("code", q3_only), ("code", DATA), ("code", RUN),
    ("code", '#@title 4. Old cabinets hidden in the new colour\nTINT = True\nCASES = [c for c in CASES if c["mask"]]\n'
             'bench("qwen-image-edit-2511-Q3_K_M.gguf")'),
])
