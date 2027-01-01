"""AI room visualizer: put proposed cabinets into a client's room photo.

The client's photo goes to an image-edit model with a prompt built from the
chosen cabinet options. Three engines:

* ``openai``  - OpenAI's image models (paid per image), Images "edits" endpoint.
* ``comfyui`` - a ComfyUI server on this machine (free, uses your GPU).
* ``gemini``  - Google's Gemini image models (paid per image), Interactions API.

The two cloud engines get the photo as a fresh JPEG, without what the phone wrote
in the file (place, device), and a painted mask is held to by pasting only the
painted part of their picture into the photo.

Without an OpenAI key the ``openai`` provider runs in demo mode and returns the
uploaded photo, so the page can be tested end to end for free.

Environment:
    OPENAI_API_KEY        enables real OpenAI generation
    OPENAI_IMAGE_MODEL    defaults to "gpt-image-2.6-sunburst"
    OPENAI_IMAGE_COMPLEXITY  low, medium or high, for the 2.6 models; defaults to
                          "low": OpenAI says higher "can introduce unwanted changes"
    GEMINI_API_KEY        enables the gemini provider (Google AI Studio key)
    GEMINI_IMAGE_MODEL    defaults to "gemini-nano-banana-2.1"
    COMFYUI_URL           defaults to "http://127.0.0.1:8188"
    COMFYUI_WORKFLOW      API-format workflow JSON; defaults to
                          backend/comfy_workflows/flux_kontext_gguf.json
    COMFYUI_TIMEOUT       seconds to wait for a local render, default 900
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import random
import re
import threading
import time
import uuid
from typing import Any, Callable

import httpx
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, Response, UploadFile
from PIL import Image, ImageChops, ImageFilter, ImageOps, UnidentifiedImageError

try:
    from backend.visualize_auth import (ENGINES, costs_money, current_user, engine_for, give_back, pictures_this_month, reserve_picture,
                                        sales_engine, router as auth_router)
    from backend.visualize_credits import (NoCredit, allowed_quality, for_user, gemini_cost, hold, openai_cost, out_of_credit,
                                           release, settle, add_feedback, pages as owner_pages, router as credits_router)
    from backend.visualize_drawing import can_draw, drawn_photo
    from backend.visualize_projects import (design_sig, own_project, plan_text, record_consent, router as projects_router,
                                            save_version, share_router)
except ImportError:  # run from inside backend/
    from visualize_auth import (ENGINES, costs_money, current_user, engine_for, give_back, pictures_this_month, reserve_picture,
                                sales_engine, router as auth_router)
    from visualize_credits import (NoCredit, allowed_quality, for_user, gemini_cost, hold, openai_cost, out_of_credit,
                                   release, settle, add_feedback, pages as owner_pages, router as credits_router)
    from visualize_drawing import can_draw, drawn_photo
    from visualize_projects import (design_sig, own_project, plan_text, record_consent, router as projects_router, save_version,
                                    share_router)

router = APIRouter(prefix="/api/visualize", tags=["visualize"])

OPENAI_EDITS_URL = "https://api.openai.com/v1/images/edits"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
OPENAI_IMAGE_MODEL = "gpt-image-2.6-sunburst"  # their detailed-editing model
OPENAI_PIXELS = 1536 * 1024  # about this many in the picture, whatever its shape
# Output sizes Gemini offers; the photo's shape is matched to the nearest one.
GEMINI_RATIOS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]
# Called by an engine once it has charged, or may have: with the cost in US$ when known.
Charged = Callable[[float | None], None]
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

COMFYUI_URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
_WF_DIR = os.path.join(os.path.dirname(__file__), "comfy_workflows")
# Local models the page can pick. COMFYUI_WORKFLOW overrides the FLUX one.
COMFYUI_WORKFLOWS: dict[str, str] = {
    "flux_kontext": os.environ.get("COMFYUI_WORKFLOW", os.path.join(_WF_DIR, "flux_kontext_gguf.json")),
    "qwen_edit": os.path.join(_WF_DIR, "qwen_image_edit_2511_gguf.json"),
}
COMFYUI_TIMEOUT = float(os.environ.get("COMFYUI_TIMEOUT", "900"))

# Local speed presets: fewer steps and a smaller working image = faster.
# Time per step grows faster than linearly with image size, so megapixels
# matters as much as step count on small GPUs.
COMFYUI_PRESETS: dict[str, dict[str, Any]] = {
    "low": {"{{STEPS}}": 12, "{{MEGAPIXELS}}": 0.5},    # fast draft
    "medium": {"{{STEPS}}": 16, "{{MEGAPIXELS}}": 0.75},
    "high": {"{{STEPS}}": 20, "{{MEGAPIXELS}}": 1.0},   # best for closing
}

# Door descriptions are explicit about shape so the model replaces the old
# doors instead of repainting them.
STYLES: dict[str, str] = {
    "shaker": "shaker doors (flat recessed centre panel inside a square frame)",
    "flat_modern": "completely flat, smooth slab doors (no frame, no raised panel, no arches, no mouldings)",
    "fluted": "vertically fluted (ribbed) doors",
    "glass_display": "glass-front upper doors and plain flat lower doors",
}

FINISHES: dict[str, str] = {
    "white_matte": "bright pure white matte",
    "sage_green": "muted sage green satin",
    "navy": "deep navy blue satin",
    "light_oak": "natural light oak wood grain",
    "walnut": "rich dark walnut wood grain",
    "charcoal": "matte charcoal grey",
}

COUNTERTOPS: dict[str, str] = {
    "white_quartz": "white quartz countertop with subtle grey veining",
    "black_granite": "polished black granite countertop",
    "oak_butcher": "solid oak butcher-block countertop",
    "concrete": "honed grey concrete-look countertop",
}

HARDWARE: dict[str, str] = {
    "brushed_brass": "brushed brass bar handles",
    "matte_black": "matte black bar handles",
    "stainless": "brushed stainless steel handles",
    "none": "no visible handles (push-to-open)",
}


# renovate: old cabinets to replace. empty: bare walls. furnished: a room with no
# kitchen yet but furniture along its walls (a desk, shelves, a chair), cleared away
# where the kitchen goes: kept, it pushed the kitchen into odd places (2026-12-07).
MODES = {"renovate", "empty", "furnished"}

CLEAR_FURNITURE = (
    "First clear the walls where the kitchen goes: take away the loose furniture and clutter there "
    "(desks, tables, shelves, chairs, fans, boxes, bags, cables and whatever stands on them or hangs "
    "on those walls), showing the plain wall and floor behind them. "
)
KEEP_ROOM_SHELL = (
    "Keep the room itself exactly the same: walls, windows, doors, ceiling, lights, floor, "
    "camera angle and lighting. Photorealistic."
)

# How a cabinet mask is used. "v1" is the version the user liked (2026-11-26,
# hand-painted mask on photo 1). "v1_every" won the fixed-seed bench against it
# on 2026-11-28 (8 of 9 good renders vs 7 of 9) and is the default. Others are
# experiments: compare them with visualize_bench.py before changing the default.
RECIPES: dict[str, dict] = {
    # Blur the painted area (keeping its colour), pad tall photos, paste the
    # result back over the painted area only. Short prompt.
    "v1": {"hide": "blur", "paste": True, "pad": True, "wording": "v1"},
    # v1 plus one prompt line asking for every cabinet to change (photo 1 kept
    # a wood peninsula on 2 of 3 seeds with v1).
    "v1_every": {"hide": "blur", "paste": True, "pad": True, "wording": "v1_every"},
    # Plain colourless fill, the AI's whole picture returned as is, longer prompt.
    "fill_raw": {"hide": "fill", "paste": False, "pad": False, "wording": "v2"},
    # v1_every, but the pasted area grows to where the new cabinets carry on
    # past the painted edge (a half-painted cabinet smeared into the old one).
    "v1_stretch": {"hide": "blur", "paste": "stretch", "pad": True, "wording": "v1_every"},
}
DEFAULT_RECIPE = "v1_stretch"

KEEP_ROOM = (
    "Keep everything else exactly the same: walls, windows, ceiling, lights, floor, "
    "appliances, room layout, camera angle and lighting. Photorealistic."
)


def build_prompt(style: str, finish: str, countertop: str, hardware: str, notes: str,
                 mode: str = "renovate", wording: str = "v1", plan: str = "", drawn: bool = False) -> str:
    """Short, direct edit instructions; instruction-edit models follow these best.
    ``plan`` is the client's cabinet plan in words (visualize_projects.plan_text):
    with it, the new cabinets are laid out as in the quote. ``drawn``: the design is
    drawn into the photo as grey boxes (visualize_drawing), to be made real."""
    try:
        door, colour, top, handles = (
            STYLES[style], FINISHES[finish], COUNTERTOPS[countertop], HARDWARE[hardware])
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=f"Unknown option: {exc.args[0]}") from exc
    if mode not in MODES:
        raise HTTPException(status_code=400, detail="Mode must be renovate, empty or furnished.")

    if drawn:  # as on the fixed-seed test of 2026-12-03 (3 of 3 followed the design)
        prompt = (
            "The grey boxes are a sketch of the new kitchen. Turn them into real fitted cabinets, keeping every box, "
            "the hood, the sink and the hob exactly where and as big as they are. "
            f"Finish: base and wall cabinets with {colour} {door}, a {top} and {handles}. "
            "No grey sketch lines may remain. "
            + ("Remove the old cabinets the sketch does not cover, showing the wall behind them. " if mode == "renovate" else "")
            + ("Take away the furniture and clutter in front of the sketch and the walls it is on, showing the "
               "plain wall and floor. " + KEEP_ROOM_SHELL if mode == "furnished" else KEEP_ROOM)
        )
    elif mode == "renovate" and wording in ("v1", "v1_every"):
        every = ("Change every cabinet in the photo, upper and lower, on every wall: none may keep its old "
                 "colour or doors. ") if wording == "v1_every" else ""
        prompt = (
            f"Replace every existing kitchen cabinet door and drawer front with new {door}, "
            f"painted {colour}. None of the old door shape, panels or colour may remain. "
            f"Replace the existing countertop with a {top}. Use {handles}. "
            + every + (f"Lay the new cabinets out as in this plan: {plan}. Do not add an island. " if plan
                       else "Do not add an island or any new cabinets. ") + KEEP_ROOM
        )
    elif mode == "renovate":
        prompt = (
            f"Replace every existing kitchen cabinet door, drawer front and visible cabinet side panel with new {door}, "
            f"painted {colour}. None of the old door shape, panels or colour may remain. "
            f"Replace the existing countertop with a {top}. Use {handles}. "
            "Change every cabinet in the photo, upper and lower, on every wall: none may keep its old "
            "colour or doors. "
            + (f"Lay the new cabinets out as in this plan: {plan}. Do not add an island. " if plan
               else "Do not add an island or any new cabinets. ") + KEEP_ROOM
        )
    elif mode == "furnished":
        prompt = (
            "Turn this room into a kitchen. " + CLEAR_FURNITURE
            + f"Then add a fitted kitchen along the back wall: base and wall cabinets with {colour} {door}, "
            f"a {top} and {handles}. "
            + (f"Lay it out as in this plan: {plan}. " if plan else "") + KEEP_ROOM_SHELL
        )
    else:
        prompt = (
            f"Add a fitted kitchen along the back wall: base and wall cabinets with {colour} {door}, "
            f"a {top} and {handles}. "
            + (f"Lay it out as in this plan: {plan}. " if plan else "") + KEEP_ROOM
        )
    if notes.strip():
        prompt += f" Also: {notes.strip()[:300]}"
    return prompt


# ─── What the cloud engines share ────────────────────────────────────────────

def _photo_to_send(data: bytes) -> tuple[Image.Image, bytes]:
    """The photo upright, and a fresh JPEG of it to send: at most 2048 px, and
    without what the phone wrote in the file (place, device)."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    send = img.copy()
    send.thumbnail((2048, 2048))
    buf = io.BytesIO()
    send.save(buf, format="JPEG", quality=92)
    return img, buf.getvalue()


async def _cloud_photo(data: bytes, mask: bytes | None) -> tuple[Image.Image, bytes, tuple[Image.Image, Image.Image] | None]:
    """The upright photo, the JPEG to send, and with a painted mask what pasting
    back needs. In a thread: a big photo takes seconds, and the server goes on."""
    if mask:
        try:
            await asyncio.to_thread(_load_paste_tools)
        except ImportError as exc:  # found out now, not after the picture is paid for
            raise HTTPException(status_code=500, detail="Painting doesn't work on this server yet (numpy and scipy aren't "
                                                        "installed). Clear the painting, or ask the owner of this server.") from exc
    try:
        img, jpeg = await asyncio.to_thread(_photo_to_send, data)
        masked = (await asyncio.to_thread(_prep_mask, data, mask, "blur"))[1:] if mask else None
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=400, detail="Could not read the photo.") from exc
    return img, jpeg, masked


async def _cloud_result(result: bytes, mime: str, masked: tuple[Image.Image, Image.Image] | None) -> tuple[bytes, str]:
    """The engine's picture. With a painted mask only its painted part, pasted into
    the photo the same way as the local engine's."""
    if masked is None:
        return result, mime
    return await asyncio.to_thread(_finish_masked, result, *masked, RECIPES[DEFAULT_RECIPE]["paste"]), "image/png"


# Nothing was charged when a request never arrived whole. Any other way it ends
# without an answer may be after the engine made the picture, so it counts.
NEVER_ARRIVED = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout, httpx.WriteError, httpx.WriteTimeout,
                 httpx.ProxyError, httpx.UnsupportedProtocol, httpx.LocalProtocolError)


async def _send_paid(url: str, charged: Charged, timeout: httpx.Timeout, **request: Any) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, **request)
    except (httpx.HTTPError, asyncio.CancelledError) as exc:  # cancelled: this server is being stopped
        if not isinstance(exc, NEVER_ARRIVED):
            charged(None)
        raise
    if resp.status_code in (502, 504) or 520 <= resp.status_code <= 527:  # a gateway stopped waiting for the engine
        charged(None)
    return resp


# ─── OpenAI ──────────────────────────────────────────────────────────────────

def _openai_size(w: int, h: int) -> tuple[int, int]:
    """The picture size to ask for: the photo's own shape, about OPENAI_PIXELS.
    OpenAI takes sides in multiples of 16, up to 3:1 (checked by the caller)."""
    sizes = [(a, max(16, round(a * h / w / 16) * 16)) for a in range(16 * 30, 16 * 150, 16)]
    near = [(a, b) for a, b in sizes if 0.75 < a * b / OPENAI_PIXELS < 1.35]
    return min(near, key=lambda s: (round(abs(s[0] * h / (s[1] * w) - 1), 3), abs(s[0] * s[1] - OPENAI_PIXELS)))


OPENAI_NO_CREDIT = "The OpenAI account has no credit left. Ask the owner of this server."
# The engines that get the client's photo, and the tick the salesperson gives first.
CLOUD = {"openai": "OpenAI", "gemini": "Google"}
NEEDS_CONSENT = "First tick that the client agreed to their photo being sent to {0}."
OPENAI_REFUSED = "OpenAI refused this photo or note. Try another photo or other words."


def _openai_error(resp: httpx.Response, model: str) -> str:
    """OpenAI's refusal in plain words. Its own text about a wrong key holds part of
    the key, so that text is never passed on."""
    try:
        err = resp.json().get("error")
    except (ValueError, AttributeError):
        err = None
    err = err if isinstance(err, dict) else {}
    code, text = str(err.get("code") or ""), str(err.get("message") or "")
    if resp.status_code == 401:
        return "OpenAI didn't accept the key on the server. Ask the owner of this server."
    if code in ("insufficient_quota", "billing_hard_limit_reached", "credit_balance_exhausted"):
        return OPENAI_NO_CREDIT
    if resp.status_code == 429:
        return "OpenAI is busy. Try again in a minute."
    if code == "moderation_blocked":
        return OPENAI_REFUSED
    if code == "model_not_found" or resp.status_code == 404:
        return f"OpenAI doesn't have the model {model}. Ask the owner of this server."
    return "OpenAI error: " + re.sub(r"\bsk-[\w*-]+", "(key)", text or f"status {resp.status_code}")[:300]


async def _openai_edit(data: bytes, content_type: str, prompt: str, quality: str, mask: bytes | None,
                       charged: Charged = lambda usd: None) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return {
            "mode": "demo",
            "image": f"data:{content_type};base64,{base64.b64encode(data).decode()}",
            "message": "Demo mode: set OPENAI_API_KEY on the server to generate real images.",
        }

    model = os.environ.get("OPENAI_IMAGE_MODEL") or OPENAI_IMAGE_MODEL
    started = time.monotonic()
    img, jpeg, masked = await _cloud_photo(data, mask)
    if max(img.size) > 3 * min(img.size):
        raise HTTPException(status_code=400, detail="This photo is too long and narrow for OpenAI. Crop it first.")
    size = "{}x{}".format(*_openai_size(*img.size))
    fields = {"model": model, "prompt": prompt, "quality": quality, "size": size, "n": "1", "output_format": "jpeg"}
    if model.startswith("gpt-image-2.6"):  # the only ones that have it
        fields["complexity"] = os.environ.get("OPENAI_IMAGE_COMPLEXITY") or "low"
    try:
        # OpenAI: "complex prompts may take up to 2 minutes".
        resp = await _send_paid(OPENAI_EDITS_URL, charged, httpx.Timeout(300, connect=30), data=fields,
                                headers={"Authorization": f"Bearer {api_key}"}, files={"image": ("photo.jpg", jpeg, "image/jpeg")})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="OpenAI can't be reached. Try again.") from exc
    if resp.status_code != 200:
        why = _openai_error(resp, model)
        if why == OPENAI_REFUSED:  # it looked at the photo, or even made the picture: that may be charged
            charged(None)
        raise (NoCredit if why == OPENAI_NO_CREDIT else HTTPException)(status_code=502, detail=why)
    try:
        body = resp.json()
    except ValueError:
        body = None
    charged(openai_cost(body.get("usage")) if isinstance(body, dict) else None)
    try:
        result = base64.b64decode(body["data"][0]["b64_json"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="OpenAI answered without a picture.") from exc
    result, mime = await _cloud_result(result, "image/jpeg", masked)
    return {"mode": "live", "model": f"OpenAI · {model} · {size} {quality}" + (" · cabinet mask" if masked is not None else ""),
            "seconds": round(time.monotonic() - started),
            "image": f"data:{mime};base64,{base64.b64encode(result).decode()}"}


# ─── Google Gemini ───────────────────────────────────────────────────────────

def _gemini_image(body: dict) -> str | None:
    """Base64 of the first output image. The Interactions API answer is read
    first; the older generateContent shapes are accepted too."""
    for step in body.get("steps") or []:
        if step.get("type") == "model_output":
            for block in step.get("content") or []:
                if block.get("type") == "image" and block.get("data"):
                    return block["data"]
    if (body.get("output_image") or {}).get("data"):
        return body["output_image"]["data"]
    for cand in body.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            blob = part.get("inlineData") or part.get("inline_data") or {}
            if blob.get("data"):
                return blob["data"]
    return None


async def _gemini_edit(data: bytes, prompt: str, quality: str, mask: bytes | None,
                       charged: Charged = lambda usd: None) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="Gemini needs GEMINI_API_KEY set on the server.")
    model = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1")
    started = time.monotonic()
    img, jpeg, masked = await _cloud_photo(data, mask)
    ratio = min(GEMINI_RATIOS, key=lambda r: abs(img.width / img.height - int(r.split(":")[0]) / int(r.split(":")[1])))
    body = {
        "model": model,
        "input": [{"type": "text", "text": prompt},
                  {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}],
        "response_format": {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": ratio,
                            "image_size": "2K" if quality == "high" else "1K"},
    }
    try:
        resp = await _send_paid(GEMINI_URL, charged, httpx.Timeout(180), headers={"x-goog-api-key": api_key}, json=body)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Gemini unreachable: {exc}") from exc
    if resp.status_code != 200:
        try:
            detail = resp.json().get("error", {}).get("message", resp.text)
        except ValueError:
            detail = resp.text
        if resp.status_code == 402 or "prepayment credits" in str(detail).lower():
            raise NoCredit(status_code=502, detail="The Google account has no credit left. Ask the owner of this server.")
        raise HTTPException(status_code=502, detail=f"Gemini error: {str(detail)[:500]}")
    try:
        b64 = _gemini_image(resp.json())
    except (ValueError, AttributeError, TypeError):
        b64 = None
    charged(gemini_cost(model, quality) if b64 else None)  # without a picture, what it read may be charged
    if not b64:
        raise HTTPException(status_code=502, detail="Gemini answered without a picture (it may have refused the photo).")
    result, mime = await _cloud_result(base64.b64decode(b64), "image/jpeg", masked)  # JPEG is what Gemini gives
    return {"mode": "live", "model": f"Gemini · {model} · {body['response_format']['image_size']} {ratio}"
                                     + (" · cabinet mask" if masked is not None else ""),
            "seconds": round(time.monotonic() - started),
            "image": f"data:{mime};base64,{base64.b64encode(result).decode()}"}


# ─── Local ComfyUI ───────────────────────────────────────────────────────────

def _fill_placeholders(node: Any, values: dict[str, Any]) -> Any:
    """Swap "{{IMAGE}}", "{{PROMPT}}", "{{SEED}}" string values in the workflow."""
    if isinstance(node, dict):
        return {k: _fill_placeholders(v, values) for k, v in node.items()}
    if isinstance(node, list):
        return [_fill_placeholders(v, values) for v in node]
    if isinstance(node, str) and node in values:
        return values[node]
    return node


def _pad_tall_photo(data: bytes) -> tuple[bytes, tuple[float, float, float, float] | None]:
    """FLUX Kontext tends to reinvent the whole room for tall (portrait) photos.

    Pad a portrait photo out to a square with blurred edge fill so the model
    sees a landscape-ish frame, and return the original area as fractions of
    the padded image so the result can be cropped back.
    """
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    if h <= w:
        return data, None
    canvas = img.resize((h, h)).filter(ImageFilter.GaussianBlur(40))
    left = (h - w) // 2
    canvas.paste(img, (left, 0))
    out = io.BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue(), (left / h, 0.0, (left + w) / h, 1.0)


def _crop_back(data: bytes, box: tuple[float, float, float, float]) -> bytes:
    img = Image.open(io.BytesIO(data))
    w, h = img.size
    crop = img.crop((round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h)))
    out = io.BytesIO()
    crop.save(out, format="PNG")
    return out.getvalue()


def _prep_mask(data: bytes, mask_bytes: bytes, hide: str = "blur") -> tuple[bytes, Image.Image, Image.Image]:
    """Hide the painted (cabinet) area from the model so it can't copy the old
    door shapes. Returns that photo as PNG, the upright original, and a
    soft-edged mask for pasting the result back.

    hide="blur": blur the painted area, keeping its colour (recipe v1).
    hide="fill": a plain colourless tone that keeps only light and shadow.
    """
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    w, h = img.size
    mask = Image.open(io.BytesIO(mask_bytes))
    if mask.mode in ("RGBA", "LA"):
        mask = mask.getchannel("A")  # painted strokes are opaque, the rest transparent
    mask = mask.convert("L").resize((w, h)).point(lambda v: 255 if v > 64 else 0)
    if not mask.getbbox():
        raise HTTPException(status_code=400, detail="The cabinet mask is empty. Paint over the cabinets first.")
    grow = max(3, (max(w, h) // 160) | 1)  # odd kernel size, ~0.6% of the photo
    mask = mask.filter(ImageFilter.MaxFilter(grow))
    if hide == "fill":
        import numpy as np
        from scipy import ndimage
        k = 4  # work small: the fill is smooth anyway
        sw, sh = max(1, w // k), max(1, h // k)
        lum = np.asarray(ImageOps.grayscale(img).resize((sw, sh), Image.BOX), dtype=np.float32)
        inside = np.asarray(mask.resize((sw, sh), Image.BOX), dtype=np.float32) / 255
        sigma = max(sw, sh) / 14
        num = ndimage.gaussian_filter(lum * inside, sigma)
        den = ndimage.gaussian_filter(inside, sigma)
        tone = np.where(den > 1e-3, num / np.maximum(den, 1e-3), lum)  # average light inside the cabinets only
        fill = Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8)).resize((w, h), Image.BILINEAR).convert("RGB")
        prepped = Image.composite(fill, img, mask.filter(ImageFilter.GaussianBlur(max(1, grow // 3))))
    else:
        prepped = Image.composite(img.filter(ImageFilter.GaussianBlur(max(w, h) / 40)), img, mask)
    out = io.BytesIO()
    prepped.save(out, format="PNG")
    return out.getvalue(), img, mask.filter(ImageFilter.GaussianBlur(grow / 2))


def _load_paste_tools() -> None:
    """What _stretch_mask needs."""
    import numpy  # noqa: F401
    from scipy import ndimage  # noqa: F401


def _stretch_mask(new: Image.Image, original: Image.Image, soft_mask: Image.Image) -> Image.Image:
    """Grow the paste area to where the AI's picture keeps differing from the
    photo right next to the painted area: the rest of a cabinet that was only
    half painted. Only solid blocks of colour change that touch the painted area and
    stay within a band around it are added, not thin edge lines from the
    AI's small shift."""
    import numpy as np
    from scipy import ndimage
    w, h = original.size
    k = max(1, max(w, h) // 512)  # work at about 512 px
    sw, sh = max(1, w // k), max(1, h // k)
    a = np.asarray(new.resize((sw, sh), Image.BOX), dtype=np.float32)
    b = np.asarray(original.resize((sw, sh), Image.BOX), dtype=np.float32)
    painted = np.asarray(soft_mask.resize((sw, sh), Image.BOX)) > 127
    diff = ndimage.uniform_filter(np.sqrt(((a - b) ** 2).sum(axis=2)), 3)
    # Colour, not just light: the AI also re-shades walls and ceiling near
    # the cabinets, which must not be pasted (grey smudges on 2026-11-28).
    la = np.asarray(new.resize((sw, sh), Image.BOX).convert("LAB"), dtype=np.float32)[..., 1:]
    lb = np.asarray(original.resize((sw, sh), Image.BOX).convert("LAB"), dtype=np.float32)[..., 1:]
    chroma = ndimage.uniform_filter(np.sqrt(((la - lb) ** 2).sum(axis=2)), 3)
    changed = (diff > 45) & (chroma > 12)
    changed = ndimage.binary_opening(changed, iterations=2)  # drop thin lines along shifted edges
    band = ndimage.binary_dilation(painted, iterations=max(4, max(sw, sh) // 12))
    labels, _ = ndimage.label((changed & band) | painted)
    keep = np.unique(labels[painted])
    grown = np.isin(labels, keep[keep > 0])
    grown = ndimage.binary_closing(grown, iterations=2) | painted
    grown = ndimage.binary_fill_holes(grown)
    hard = Image.fromarray((grown * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    grow = max(3, (max(w, h) // 160) | 1)
    return hard.filter(ImageFilter.MaxFilter(grow)).filter(ImageFilter.GaussianBlur(grow / 2))


def _finish_masked(result: bytes, original: Image.Image, soft_mask: Image.Image, paste: bool | str) -> bytes:
    """The AI's picture at the photo's size, pasted back over the painted area
    only (paste=True, so the rest of the photo stays exact), over the painted
    area grown to the new cabinets' edges (paste="stretch"), or as it is."""
    new = Image.open(io.BytesIO(result)).convert("RGB").resize(original.size, Image.LANCZOS)
    if paste == "stretch":
        soft_mask = _stretch_mask(new, original, soft_mask)
    if paste:
        new = Image.composite(new, original, soft_mask)
    out = io.BytesIO()
    new.save(out, format="PNG")
    return out.getvalue()


def _draw_in(data: bytes, masked: tuple[Image.Image, Image.Image] | None, design: dict,
             corners: list) -> tuple[bytes, tuple[Image.Image, Image.Image] | None]:
    """The photo (already with the cabinets hidden, if painted) with the design drawn
    in as grey boxes. With a painted area, the drawing is added to what is pasted back,
    so none of the grey stays."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    drawn, shape = drawn_photo(img, design, corners)
    if masked is not None:
        original, soft = masked
        grow = max(3, (max(img.size) // 160) | 1)
        shape = shape.filter(ImageFilter.MaxFilter(grow)).filter(ImageFilter.GaussianBlur(grow / 2))
        masked = (original, ImageChops.lighter(soft, shape.resize(soft.size)))
    out = io.BytesIO()
    drawn.save(out, format="PNG")
    return out.getvalue(), masked


def _load_workflow(path: str) -> tuple[dict, dict]:
    """Return the API graph and its optional per-quality step overrides."""
    try:
        with open(path, encoding="utf-8") as fh:
            workflow = json.load(fh)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=f"ComfyUI workflow file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"ComfyUI workflow is not valid JSON: {exc}") from exc
    workflow.pop("_readme", None)
    steps_override = workflow.pop("_steps_override", {})
    return workflow, steps_override


def _comfy_error(resp: httpx.Response) -> str:
    """Turn a ComfyUI /prompt validation error into one readable line."""
    try:
        body = resp.json()
    except ValueError:
        return resp.text[:500]
    msgs = []
    if isinstance(body.get("error"), dict):
        msgs.append(body["error"].get("message", ""))
    for node_id, info in (body.get("node_errors") or {}).items():
        for err in info.get("errors", []):
            msgs.append(f"node {node_id} ({info.get('class_type')}): {err.get('message')} {err.get('details', '')}".strip())
    return " | ".join(m for m in msgs if m) or str(body)[:500]


async def comfyui_available() -> bool:
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            return (await client.get(f"{COMFYUI_URL}/system_stats")).status_code == 200
    except httpx.HTTPError:
        return False


async def _comfyui_edit(data: bytes, filename: str, content_type: str, prompt: str, quality: str,
                        local_model: str = "flux_kontext", mask: bytes | None = None,
                        recipe: str = DEFAULT_RECIPE, seed: int | None = None,
                        drawing: tuple[dict, list] | None = None) -> dict:
    """``drawing``: (design, corners) to draw the design into the photo first."""
    steps = RECIPES[recipe]
    workflow_path = COMFYUI_WORKFLOWS[local_model]
    workflow, steps_override = _load_workflow(workflow_path)
    preset = dict(COMFYUI_PRESETS[quality])
    if quality in steps_override:
        preset["{{STEPS}}"] = steps_override[quality]
    started = time.monotonic()
    masked = None
    try:
        if mask:
            data, original, soft = _prep_mask(data, mask, steps["hide"])
            filename, content_type = os.path.splitext(filename)[0] + ".png", "image/png"
            masked = (original, soft)
        if drawing:
            data, masked = _draw_in(data, masked, *drawing)
            filename, content_type = os.path.splitext(filename)[0] + ".png", "image/png"
        pad = local_model == "flux_kontext" or steps["pad"]
        data, crop_box = _pad_tall_photo(data) if pad else (data, None)
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Could not read the photo.") from exc
    if crop_box:
        filename, content_type = os.path.splitext(filename)[0] + ".png", "image/png"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            up = await client.post(
                f"{COMFYUI_URL}/upload/image",
                files={"image": (f"visualize_{uuid.uuid4().hex[:8]}_{filename}", data, content_type)},
                data={"overwrite": "true"},
            )
            if up.status_code != 200:
                raise HTTPException(status_code=502, detail=f"ComfyUI upload failed: {up.text[:300]}")
            image_name = up.json()["name"]
            if up.json().get("subfolder"):
                image_name = f"{up.json()['subfolder']}/{image_name}"

            graph = _fill_placeholders(workflow, {
                "{{IMAGE}}": image_name,
                "{{PROMPT}}": prompt,
                "{{SEED}}": random.randint(0, 2**31 - 1) if seed is None else seed,
                **preset,
            })
            queued = await client.post(f"{COMFYUI_URL}/prompt", json={"prompt": graph, "client_id": uuid.uuid4().hex})
            if queued.status_code != 200:
                raise HTTPException(status_code=502, detail=f"ComfyUI rejected the workflow: {_comfy_error(queued)}")
            prompt_id = queued.json()["prompt_id"]

            while True:
                if time.monotonic() - started > COMFYUI_TIMEOUT:
                    raise HTTPException(status_code=504, detail=f"ComfyUI took longer than {int(COMFYUI_TIMEOUT)}s.")
                await asyncio.sleep(2)
                hist = (await client.get(f"{COMFYUI_URL}/history/{prompt_id}")).json()
                entry = hist.get(prompt_id)
                if not entry:
                    continue
                status = entry.get("status", {})
                if status.get("status_str") == "error":
                    detail = next(
                        (m[1].get("exception_message") for m in status.get("messages", []) if m[0] == "execution_error"),
                        "unknown error",
                    )
                    raise HTTPException(status_code=502, detail=f"ComfyUI failed: {detail}")
                if status.get("completed") or entry.get("outputs"):
                    break

            images = [img for out in entry.get("outputs", {}).values() for img in out.get("images", [])
                      if img.get("type") == "output"]
            if not images:
                raise HTTPException(status_code=502, detail="ComfyUI finished but saved no image. Does the workflow end in a SaveImage node?")
            img = images[0]
            view = await client.get(f"{COMFYUI_URL}/view", params={
                "filename": img["filename"], "subfolder": img.get("subfolder", ""), "type": img["type"],
            })
            view.raise_for_status()
    except httpx.ConnectError as exc:
        raise HTTPException(status_code=502, detail=f"ComfyUI is not running at {COMFYUI_URL}. Start ComfyUI first.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"ComfyUI request failed: {exc}") from exc

    result = view.content
    mime = view.headers.get("content-type", "image/png").split(";")[0]
    if crop_box:
        result, mime = _crop_back(result, crop_box), "image/png"
    if masked is not None:
        result, mime = _finish_masked(result, *masked, steps["paste"]), "image/png"
    return {
        "mode": "live",
        "model": f"ComfyUI · {os.path.basename(workflow_path)} · "
                 f"{preset['{{STEPS}}']} steps @ {preset['{{MEGAPIXELS}}']} MP"
                 + (f" · cabinet mask ({recipe})" if masked is not None else ""),
        "seconds": round(time.monotonic() - started),
        "image": f"data:{mime};base64,{base64.b64encode(result).decode()}",
    }


# ─── Automatic cabinet mask ──────────────────────────────────────────────────
# MLCommons' DeepLabV3+ (ADE20K, Apache 2.0), the same 9 MB model the phone app
# uses for windows and doors (tool/fetch_wall_segmenter.py makes it). Not kept in git.
SEGMENT_MODEL = os.environ.get(
    "VISUALIZE_SEGMENT_MODEL", os.path.join(os.path.dirname(__file__), "models", "wall_segment.onnx"))
ADE_CABINET = 11
_segment_session = None

# Meta's SAM 2.1 small (Apache 2.0), as onnx-community's ONNX export. It turns
# the rough cabinet areas into outlines that follow the real cabinet edges.
SAM_DIR = os.environ.get("VISUALIZE_SAM_DIR", os.path.join(os.path.dirname(__file__), "models", "sam2"))
_SAM_MEAN = (0.485, 0.456, 0.406)
_SAM_STD = (0.229, 0.224, 0.225)
_sam_sessions = None
_sam_lock = threading.Lock()  # one photo is read at a time: reading one is what takes the memory


def sam_installed() -> bool:
    return all(os.path.exists(os.path.join(SAM_DIR, f))
               for f in ("vision_encoder.onnx", "prompt_encoder_mask_decoder.onnx"))


def _sam():
    global _sam_sessions
    with _sam_lock:
        if _sam_sessions is None and sam_installed():
            import onnxruntime as ort
            cpu = ["CPUExecutionProvider"]  # the graphics card is left to ComfyUI
            _sam_sessions = tuple(ort.InferenceSession(os.path.join(SAM_DIR, f), providers=cpu)
                                  for f in ("vision_encoder.onnx", "prompt_encoder_mask_decoder.onnx"))
        return _sam_sessions


def _sam_read(enc, img: Image.Image) -> dict[str, Any]:
    """The photo as SAM sees it: the slow part (seconds), needed once a photo."""
    import numpy as np
    x = np.asarray(img.resize((1024, 1024), Image.BILINEAR), dtype=np.float32) / 255
    x = (x - np.array(_SAM_MEAN, np.float32)) / np.array(_SAM_STD, np.float32)
    with _sam_lock:
        emb = enc.run(None, {"pixel_values": x.transpose(2, 0, 1)[None]})
    return {f"image_embeddings.{i}": emb[i] for i in range(3)}


def _sam_point(dec, feeds: dict[str, Any], x: float, y: float):
    """What SAM outlines at a point (0-1 across and down the photo), 256 x 256, above 0 = in it."""
    import numpy as np
    out = dec.run(None, {
        "input_points": np.array([[[[x * 1024, y * 1024]]]], np.float32),
        "input_labels": np.array([[[1]]], np.int64),
        "input_boxes": np.zeros((1, 0, 4), np.float32),
        **feeds,
    })
    iou, masks = out[0][0, 0], out[1][0, 0]
    # Of SAM's three guesses (a door, the cabinet, the whole run), take the
    # biggest one it is nearly as sure of as its best.
    good = [i for i in range(len(iou)) if iou[i] >= 0.8 * iou.max()]
    return masks[max(good, key=lambda i: (masks[i] > 0).sum())]


def _sam_refine(img: Image.Image, rough):
    """Prompt SAM with points spread over the rough cabinet area, keep what it
    outlines near that area, and fill what it missed from the rough area's
    middle. Returns a full-size boolean mask, or None without the model."""
    import numpy as np
    from scipy import ndimage
    sessions = _sam()
    if sessions is None or not rough.any():
        return None
    enc, dec = sessions
    w, h = img.size
    feeds = _sam_read(enc, img)

    k = 8
    small = rough[::k, ::k]
    inside = ndimage.binary_erosion(small, np.ones((5, 5)))
    step = max(2, max(small.shape) // 24)
    union = np.zeros((256, 256), bool)
    for yy in range(step // 2, small.shape[0], step):
        for xx in range(step // 2, small.shape[1], step):
            if not inside[yy, xx]:
                continue
            union |= _sam_point(dec, feeds, xx * k / w, yy * k / h) > 0

    def full(a):
        return np.asarray(Image.fromarray(a.astype(np.uint8) * 255).resize((w, h), Image.BILINEAR)) > 127

    near = full(ndimage.binary_dilation(small, np.ones((7, 7))))
    # Fill from the rough area's middle only where SAM found nothing close by:
    # where it did, its edges are the better guess.
    sam_small = np.asarray(Image.fromarray(union.astype(np.uint8) * 255).resize(small.shape[::-1], Image.BILINEAR)) > 127
    gaps = ndimage.binary_erosion(small, np.ones((9, 9))) & ~ndimage.binary_dilation(sam_small, np.ones((9, 9)))
    mask = (full(union) & near) | full(gaps)
    mask = ndimage.binary_fill_holes(ndimage.binary_opening(mask, np.ones((9, 9))))
    return mask


# Tapping a cabinet on the page: the photo is read once (tap_read), then each tap
# gives the outline of the piece under the finger (tap_outline). Each read photo
# takes about 16 MB, so only the last few are kept; the page sends its photo
# again when its own has gone.
TAP_KEEP = 8
_tap_photos: dict[str, dict[str, Any]] = {}


def tap_read(data: bytes, company: str) -> str | None:
    """Get a photo ready for tapping. Returns its id, or None without the model."""
    sessions = _sam()
    if sessions is None:
        return None
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    photo = {"company": company, "size": img.size, "feeds": _sam_read(sessions[0], img)}
    tid = uuid.uuid4().hex
    _tap_photos[tid] = photo
    while len(_tap_photos) > TAP_KEEP:
        _tap_photos.pop(next(iter(_tap_photos)), None)
    return tid


def clean_outline(on, x: int, y: int):
    """One tap's outline without its specks: SAM leaves tiny bits elsewhere in the
    photo, and the picture grows each into something on the floor or wall (a white
    slab on 2027-01-01). Keeps the piece under the finger and pieces at least a tenth of
    the biggest (one cabinet seen on both sides of a chair), closes hairline gaps
    and fills holes."""
    import numpy as np
    from scipy import ndimage
    labels, n = ndimage.label(on)
    if not n:
        return on
    size = np.bincount(labels.ravel())
    size[0] = 0
    keep = size >= 0.1 * size.max()
    keep[labels[y, x]] = True
    keep[0] = False
    r = max(1, max(on.shape) // 270)  # 4 px on a 1080 px photo
    solid = ndimage.binary_closing(np.pad(keep[labels], 2 * r, mode="edge"), np.ones((2 * r + 1, 2 * r + 1)))
    return ndimage.binary_fill_holes(solid)[2 * r:-2 * r, 2 * r:-2 * r]


def tap_outline(photo: dict[str, Any], x: float, y: float) -> bytes:
    """White where the tapped piece is, as a PNG the size of the photo."""
    import numpy as np
    w, h = photo["size"]
    guess = Image.fromarray(_sam_point(_sam()[1], photo["feeds"], x, y).astype(np.float32))
    on = np.asarray(guess.resize((w, h), Image.BILINEAR)) > 0
    on = clean_outline(on, min(w - 1, int(x * w)), min(h - 1, int(y * h)))
    out = io.BytesIO()
    Image.fromarray(on.astype(np.uint8) * 255).save(out, format="PNG")
    return out.getvalue()


def _segmenter():
    global _segment_session
    if _segment_session is None and os.path.exists(SEGMENT_MODEL):
        import onnxruntime as ort
        _segment_session = ort.InferenceSession(SEGMENT_MODEL, providers=["CPUExecutionProvider"])
    return _segment_session


def _cut_appliances(img: Image.Image, mask: Image.Image) -> Image.Image:
    """The label model calls ovens, dishwashers and microwaves "cabinet" too, so
    the AI would redraw them. In a coloured (wood or painted) kitchen they stand
    out as big grey or black blocks: take those out of the mask so they stay as
    they are. In a white or grey kitchen they can't be told apart this way, so
    the mask is left alone and the user erases them.
    """
    import numpy as np
    from scipy import ndimage
    w, h = img.size
    k = 8
    sw, sh = max(1, w // k), max(1, h // k)
    hsv = np.asarray(img.resize((sw, sh), Image.BOX).convert("HSV")).astype(int)
    cab = np.asarray(mask.resize((sw, sh), Image.NEAREST)) > 127
    if not cab.any():
        return mask
    grey = cab & (hsv[..., 1] < 100)
    if grey.sum() > 0.5 * cab.sum():
        # White or grey kitchen: appliances are the stainless or black blocks,
        # much darker than the cabinets around them.
        grey = cab & (hsv[..., 2] < np.median(hsv[..., 2][cab]) - 70)
    grey = ndimage.binary_closing(ndimage.binary_opening(grey, np.ones((3, 3))), np.ones((5, 5)))
    labels, _ = ndimage.label(grey)
    cut = np.zeros_like(cab)
    for i, box in enumerate(ndimage.find_objects(labels), 1):
        ys, xs = box
        bh, bw = ys.stop - ys.start, xs.stop - xs.start
        # Skip specks, wide flat bands (a pale worktop or a shadow) and scattered
        # bits. Fill can be low: an appliance seen at an angle is a slanted shape.
        if bh * bw < 0.004 * sw * sh or bh < 0.45 * bw or (labels[box] == i).mean() < 0.25:
            continue
        part = ndimage.binary_fill_holes(labels == i)
        if ys.start > sh / 2:  # base level: keep the worktop strip on top in the mask
            part[: ys.start + max(1, round(0.03 * sh))] = False
        cut |= part
    if not cut.any():
        return mask
    cut = ndimage.binary_dilation(cut, np.ones((3, 3)))
    cut_full = np.asarray(Image.fromarray(cut.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 127
    out = np.asarray(mask).copy()
    out[cut_full] = 0
    return Image.fromarray(out)


def _find_cabinets(img: Image.Image):
    """Boolean cabinet mask the size of img: the label model's rough areas,
    sharpened by SAM when it is installed."""
    import numpy as np
    session = _segmenter()
    w, h = img.size
    x = np.asarray(img.resize((512, 512), Image.BILINEAR), dtype=np.float32) / 127.5 - 1
    scores = session.run(None, {session.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0]
    cells = (scores.argmax(0) == ADE_CABINET).astype(np.uint8) * 255
    rough = np.asarray(Image.fromarray(cells).resize((w, h), Image.BILINEAR)) > 110
    sharp = _sam_refine(img, rough)
    return rough if sharp is None else sharp


def auto_cabinet_mask(data: bytes) -> bytes | None:
    """White where the model sees cabinets (and the worktop on them), as a PNG
    the size of the upright photo. None when the model file is missing."""
    import numpy as np
    session = _segmenter()
    if session is None:
        return None
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    mask = _cut_appliances(img, Image.fromarray(_find_cabinets(img).astype(np.uint8) * 255))
    out = io.BytesIO()
    mask.save(out, format="PNG")
    return out.getvalue()


def _pale_cabinets(img: Image.Image, cab) -> bool:
    """True when most of the cabinets found are white or grey (little colour). There
    the model mixes them up with the white wall around them and misses pieces, as
    _cut_appliances notes too."""
    import numpy as np
    w, h = img.size
    k = 8
    sw, sh = max(1, w // k), max(1, h // k)
    sat = np.asarray(img.resize((sw, sh), Image.BOX).convert("HSV"))[..., 1].astype(int)
    small = np.asarray(Image.fromarray(cab.astype(np.uint8) * 255).resize((sw, sh), Image.NEAREST)) > 127
    return bool(small.any()) and (small & (sat < 100)).sum() > 0.5 * small.sum()


def cabinets_to_change(data: bytes) -> bytes | None:
    """For a photo with nothing painted: the cabinets the model finds, as a mask PNG,
    so only they change and not the whole room. None (the whole photo, as before)
    when the model isn't installed, finds nothing, or the cabinets are white or grey:
    on the bench (2026-12-05) it cut real white cabinets short there."""
    import numpy as np
    if _segmenter() is None:
        return None
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    cab = _find_cabinets(img)
    if not cab.any() or _pale_cabinets(img, cab):
        return None
    mask = _cut_appliances(img, Image.fromarray(cab.astype(np.uint8) * 255))
    if not mask.getbbox():
        return None
    out = io.BytesIO()
    mask.save(out, format="PNG")
    return out.getvalue()


def snap_mask(mask: Image.Image, found: Image.Image) -> Image.Image:
    """A painted mask, tidied against the cabinets the model found (both the same size,
    white = painted / cabinet).

    A finger on a phone spills over the edges, leaves gaps and slips onto the wall or
    floor, and the AI draws cabinets wherever there is paint. So:
    - paint on a found cabinet stays, and a cabinet piece that is mostly painted is
      filled in whole (no gaps);
    - paint off the cabinets goes, when it is thin: a spill along an edge or a slipped
      stroke;
    - a broad painted area off the cabinets stays: a new cabinet painted on purpose
      on an empty wall.
    """
    import numpy as np
    from scipy import ndimage
    w, h = mask.size
    k = max(1, w // 800)  # work at about 800 px wide: the shapes matter, not single pixels
    sw, sh = max(1, w // k), max(1, h // k)
    u = np.asarray(mask.convert("L").resize((sw, sh), Image.BILINEAR)) > 127
    cab = np.asarray(found.convert("L").resize((sw, sh), Image.BILINEAR)) > 127
    if not u.any() or not cab.any():
        return mask
    out = u & cab
    labels, n = ndimage.label(cab)
    if n:
        idx = np.arange(1, n + 1)
        size = ndimage.sum(np.ones_like(cab), labels, idx)
        painted = ndimage.sum(u, labels, idx)
        whole = idx[painted >= 0.5 * size]
        out |= np.isin(labels, whole)
    # Off the cabinets: keep only what is broader than a brush stroke (the page's
    # brush is 5% of the photo's width; a spill along an edge is thinner still).
    r = max(1, round(0.035 * sw))
    yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
    disk = xx * xx + yy * yy <= r * r
    out |= ndimage.binary_opening(u & ~cab, structure=disk)
    if not out.any():  # all of it looked like slips: better the painting as it was than nothing
        return mask
    return Image.fromarray(out.astype(np.uint8) * 255).resize((w, h), Image.BILINEAR).point(lambda v: 255 if v > 127 else 0)


def snap_to_cabinets(data: bytes, mask_bytes: bytes) -> bytes:
    """The painted mask tidied to the cabinets in the photo (see snap_mask), as a PNG.
    Unchanged when the cabinet model isn't installed or finds no cabinets."""
    found = auto_cabinet_mask(data)
    if found is None:
        return mask_bytes
    found_img = Image.open(io.BytesIO(found)).convert("L")
    user = Image.open(io.BytesIO(mask_bytes))
    if user.mode in ("RGBA", "LA"):  # the page sends paint on a see-through canvas
        user = user.getchannel("A")
    user = user.convert("L").resize(found_img.size, Image.BILINEAR)
    out = io.BytesIO()
    snap_mask(user, found_img).save(out, format="PNG")
    return out.getvalue()


# ─── Routes ──────────────────────────────────────────────────────────────────

# The gate asks for a login before any route. These two need nothing from the
# login itself, so they ask for it here as well as relying on the gate.
@router.get("/options", dependencies=[Depends(current_user)])
async def options():
    """Option lists for the page's pickers, plus which providers are ready."""
    return {
        "styles": list(STYLES),
        "finishes": list(FINISHES),
        "countertops": list(COUNTERTOPS),
        "hardware": list(HARDWARE),
        "live": bool(os.environ.get("OPENAI_API_KEY")),
        "providers": {
            "openai": {"ready": bool(os.environ.get("OPENAI_API_KEY"))},
            "comfyui": {"ready": await comfyui_available(), "url": COMFYUI_URL},
            "gemini": {"ready": bool(os.environ.get("GEMINI_API_KEY"))},
        },
        "auto_mask": os.path.exists(SEGMENT_MODEL),
        "tap": sam_installed(),
    }


router.include_router(projects_router)
router.include_router(share_router)
router.include_router(auth_router)
router.include_router(credits_router)


@router.get("/mine")
def mine(request: Request, engine: str = "comfyui"):
    """What the person may still make, for the page. Salespeople: with their
    company's engine, whatever is asked."""
    user = current_user(request)
    if engine not in ENGINES:
        raise HTTPException(status_code=400, detail=f"Engine must be one of {', '.join(ENGINES)}.")
    if user["role"] != "admin":
        engine = sales_engine(user["company"])
    used, quota = pictures_this_month(user["company"])
    return {"engine": engine, "used": used, "quota": quota, **for_user(user, engine)}


@router.post("")
async def visualize(
    request: Request,
    photo: UploadFile = File(...),
    style: str = Form("shaker"),
    finish: str = Form("white_matte"),
    countertop: str = Form("white_quartz"),
    hardware: str = Form("brushed_brass"),
    notes: str = Form(""),
    quality: str = Form("medium"),
    provider: str = Form("openai"),
    mode: str = Form("renovate"),
    local_model: str = Form("flux_kontext"),
    mask: UploadFile | None = File(None),
    recipe: str = Form(DEFAULT_RECIPE),
    seed: int | None = Form(None),
    project_id: str = Form(""),
    background: bool = Form(False),
    consent_cloud: bool = Form(False),
    consent_training: bool = Form(False),
    follow_plan: bool = Form(True),
    snap: bool = Form(False),  # tidy the painting to the cabinets found in the photo (snap_mask)
    # Nothing painted in an old kitchen: change only the cabinets the model finds
    # (cabinets_to_change). Off: on real condo photos (2026-12-05) the model also marked
    # ceilings, floors and hobs as cabinets, which is worse than editing the whole photo.
    find_cabinets: bool = Form(False),
):
    if local_model not in COMFYUI_WORKFLOWS:
        raise HTTPException(status_code=400, detail="local_model must be flux_kontext or qwen_edit.")
    if photo.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG or WEBP photo.")
    data = await photo.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Photo is larger than 20 MB.")
    if quality not in {"low", "medium", "high"}:
        raise HTTPException(status_code=400, detail="Quality must be low, medium or high.")
    if provider not in {"openai", "comfyui", "gemini"}:
        raise HTTPException(status_code=400, detail="Provider must be openai, comfyui or gemini.")
    if recipe not in RECIPES:
        raise HTTPException(status_code=400, detail=f"recipe must be one of {', '.join(RECIPES)}.")

    mask_bytes = await mask.read() if mask is not None else b""
    if len(mask_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Mask is larger than 20 MB.")
    painted_mask = mask_bytes  # what the salesperson painted: kept with the client, shown again on the page
    snapped = False
    if snap and mask_bytes and mode == "renovate":  # an empty room has no cabinets to snap to
        try:
            tidied = await asyncio.to_thread(snap_to_cabinets, data, mask_bytes)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise HTTPException(status_code=400, detail="Could not read the photo or the painting.") from exc
        snapped, mask_bytes = tidied is not mask_bytes, tidied
    found_itself = False
    if find_cabinets and not mask_bytes and mode == "renovate":
        # A salesperson who just takes the photo and presses Generate: change the cabinets
        # the model finds, not the whole room. None found: the whole photo, as before.
        try:
            mask_bytes = await asyncio.to_thread(cabinets_to_change, data) or b""
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise HTTPException(status_code=400, detail="Could not read the photo.") from exc
        found_itself = bool(mask_bytes)

    plan, sig = "", ""
    if project_id:
        client_file = own_project(project_id, request)  # 404 now, not after a 3-minute render
        # The quote's cabinets (or the measure page's), so the picture matches what is sold.
        plan = plan_text(client_file) if follow_plan else ""
        sig = design_sig(client_file) if plan else ""  # to tell later if the design changed after
    provider = engine_for(request, provider)  # salespeople get the engine their owner picked
    drawing = None
    if plan and provider == "comfyui" and client_file.get("corners") and can_draw(client_file.get("design")):
        # The design drawn into the photo, where the wall's corners were marked: the AI
        # follows that far better than words (only on the free local engine for now).
        drawing = (client_file["design"], client_file["corners"])
    cloud = provider in CLOUD and costs_money(provider)  # the photo leaves this server
    if cloud and not consent_cloud:
        raise HTTPException(status_code=400, detail=NEEDS_CONSENT.format(CLOUD[provider]))
    user = current_user(request)
    company, owner = user["company"], bool(user.get("owner"))  # the owner of the server has no limits
    prompt = build_prompt(style, finish, countertop, hardware, notes, mode, RECIPES[recipe]["wording"], plan,
                          drawn=drawing is not None)
    filename = os.path.basename(photo.filename or "room.png")
    content_type = photo.content_type
    quality = allowed_quality(provider, quality, owner)
    if project_id:  # what the client agreed to, with who asked them and when
        record_consent(project_id, request, CLOUD[provider] if cloud else None, consent_training)
    # Last: anything refused above isn't counted.
    counted_in = reserve_picture(company, provider, owner)
    try:
        held = hold(provider, quality, user["email"], company, owner)
    except Exception:  # a limit, or the credits can't be read or saved: nothing is sent
        give_back(company, counted_in)
        raise

    async def render() -> dict[str, Any]:
        made = False  # made or charged: it counts, even if something fails after that
        usd: float | None = None

        def charged(cost: float | None) -> None:
            nonlocal made, usd
            made, usd = True, cost

        result: dict[str, Any] = {}
        try:
            if provider == "comfyui":
                result = await _comfyui_edit(data, filename, content_type, prompt, quality, local_model,
                                             mask_bytes or None, recipe, seed, drawing)
            elif provider == "gemini":
                result = await _gemini_edit(data, prompt, quality, mask_bytes or None, charged)
            else:
                result = await _openai_edit(data, content_type, prompt, quality, mask_bytes or None, charged)
            made = result.get("mode") != "demo"
            out = {"prompt": prompt, "provider": provider, "recipe": recipe, "seed": seed, "snapped": snapped,
                   "found_cabinets": found_itself, **result}
            if project_id and made:
                meta = {"style": style, "finish": finish, "countertop": countertop, "hardware": hardware, "notes": notes,
                        "mode": mode, "quality": quality, "provider": provider, "local_model": local_model,
                        "recipe": recipe, "seed": seed, "prompt": prompt, "followed_plan": bool(plan), "design_sig": sig,
                        "drawn": drawing is not None, "snapped": snapped, "found_cabinets": found_itself}
                out["version"] = save_version(project_id, result, meta, painted_mask or None)
            return out
        except NoCredit:
            out_of_credit(provider)
            raise
        finally:
            try:
                if made:
                    settle(held, usd, str(result.get("model") or ""))
                else:
                    release(held)
                    give_back(company, counted_in)
            except (OSError, ValueError) as exc:  # the disk is full, say: still show the picture; its cost stays held
                print(f"[visualize] the picture's cost could not be written down: {exc!r}")

    if background:
        return {"job": _start_job(render(), company)}
    return await render()


@router.post("/feedback")
def feedback(request: Request, body: dict[str, Any] = Body(...)):
    """What people think: the owner of the server reads it on the Credits page."""
    text = str(body.get("text") or "").strip()[:2000]
    if not text:
        raise HTTPException(status_code=400, detail="Write something first.")
    add_feedback(current_user(request), text)
    return {"ok": True}


# ─── Background pictures ─────────────────────────────────────────────────────
# A picture can take minutes. Behind a tunnel or proxy that cuts requests off
# (Cloudflare: about 100 s), the page starts it as a job and asks for the result
# every few seconds instead of waiting on one long request.
JOB_KEEP_SECONDS = 3600
_jobs: dict[str, dict[str, Any]] = {}


def _start_job(work, company: str) -> str:
    now = time.time()
    for jid in [j for j, v in _jobs.items() if now - v["created"] > JOB_KEEP_SECONDS]:
        _jobs.pop(jid, None)
    jid = uuid.uuid4().hex
    job: dict[str, Any] = {"status": "running", "created": now, "company": company}
    _jobs[jid] = job

    async def run():
        try:
            job["result"] = await work
            job["status"] = "done"
        except HTTPException as e:
            job.update(status="error", code=e.status_code, detail=e.detail)
        except Exception as e:  # noqa: BLE001 - reported to the page, logged here
            print(f"[visualize job {jid}] failed: {e!r}")
            job.update(status="error", code=500, detail="The picture could not be made. Try again.")
    job["task"] = asyncio.create_task(run())
    return jid


@router.get("/jobs/{jid}")
def job_status(jid: str, request: Request):
    """Where a background picture is: running, done (with the picture) or error."""
    job = _jobs.get(jid)
    if not job or job["company"] != current_user(request)["company"]:
        raise HTTPException(status_code=404, detail="This picture job is not known (the server may have restarted).")
    if job["status"] == "running":
        return {"status": "running", "seconds": round(time.time() - job["created"])}
    if job["status"] == "error":
        return {"status": "error", "code": job["code"], "detail": job["detail"]}
    return {"status": "done", "result": job["result"]}


@router.post("/auto-mask", dependencies=[Depends(current_user)])
async def auto_mask(photo: UploadFile = File(...)):
    """Find the cabinets in a photo, as a starting mask the user can touch up."""
    if photo.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG or WEBP photo.")
    data = await photo.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Photo is larger than 20 MB.")
    try:
        mask = await asyncio.to_thread(auto_cabinet_mask, data)
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Could not read the photo.") from exc
    if mask is None:
        raise HTTPException(status_code=503, detail=f"Cabinet finder model not found at {SEGMENT_MODEL}.")
    return Response(content=mask, media_type="image/png")


@router.post("/tap-photo")
async def tap_photo(request: Request, photo: UploadFile = File(...)):
    """Get a photo ready for tapping its cabinets (POST /tap)."""
    user = current_user(request)
    if photo.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG or WEBP photo.")
    data = await photo.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Photo is larger than 20 MB.")
    try:
        tid = await asyncio.to_thread(tap_read, data, user["company"])
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=400, detail="Could not read the photo.") from exc
    if tid is None:
        raise HTTPException(status_code=503, detail="Tapping is not set up on this server. Paint the cabinets instead.")
    return {"id": tid}


@router.post("/tap")
async def tap(request: Request, id: str = Form(...), x: float = Form(..., ge=0, le=1), y: float = Form(..., ge=0, le=1)):
    """The outline of what is at a point of the photo (0-1 across and down), as a mask PNG."""
    company, photo = current_user(request)["company"], _tap_photos.get(id)
    if not photo or photo["company"] != company:
        raise HTTPException(status_code=404, detail="This photo is no longer ready for tapping.")
    return Response(content=await asyncio.to_thread(tap_outline, photo, x, y), media_type="image/png")
