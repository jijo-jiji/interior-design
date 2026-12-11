"""Client projects for the AI room visualizer.

A salesperson keeps one project per client: the client's name and phone, the
room photo, the painted cabinet mask, and every picture made for them
("versions"), so they can reopen the client later and share the best one.

Each project is a folder under VISUALIZE_PROJECTS_DIR (default
backend/data/visualizer, not kept in git):

    <id>/project.json   client, phone, notes, options and the version list
    <id>/photo.jpg      the room photo (extension follows the upload)
    <id>/mask.png       the painted mask, if any
    <id>/v1.png ...     the pictures
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone  # noqa: F401 - timezone also for share_until
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageOps, UnidentifiedImageError

try:
    from backend.visualize_auth import LOCAL_COMPANY, current_user, load as load_accounts, read_json, write_json
except ImportError:
    from visualize_auth import LOCAL_COMPANY, current_user, load as load_accounts, read_json, write_json
try:
    from backend.visualize_drawing import can_draw, clean_corners, drawn_photo
except ImportError:
    from visualize_drawing import can_draw, clean_corners, drawn_photo

PROJECTS_DIR = os.environ.get(
    "VISUALIZE_PROJECTS_DIR", os.path.join(os.path.dirname(__file__), "data", "visualizer"))
def _look_choices():
    """The visualizer's own option lists (imported late: visualize imports this module)."""
    try:
        from backend.visualize import COUNTERTOPS, FINISHES, HARDWARE, STYLES
    except ImportError:  # run from inside backend/
        from visualize import COUNTERTOPS, FINISHES, HARDWARE, STYLES
    return COUNTERTOPS, FINISHES, HARDWARE, STYLES


LANGS = ("en", "ms")  # the client's language: WhatsApp message and their view page
_ID = re.compile(r"^[a-z0-9]{10}$")
_FILE = re.compile(r"^(photo\.(jpg|png|webp)|mask\.png|v\d{1,4}\.(png|jpg|webp))$")
_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
_lock = threading.Lock()
SHARE_DAYS = 30  # a client link works this long after it was made; sending it again later makes a new one

router = APIRouter(prefix="/projects")
share_router = APIRouter(prefix="/share")  # client view links: no login needed
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{16}$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dir(pid: str) -> str:
    if not _ID.match(pid or ""):
        raise HTTPException(status_code=404, detail="Project not found.")
    path = os.path.join(PROJECTS_DIR, pid)
    if not os.path.isfile(os.path.join(path, "project.json")):
        raise HTTPException(status_code=404, detail="Project not found.")
    return path


def _read(pid: str) -> dict[str, Any]:
    return read_json(os.path.join(_dir(pid), "project.json"))


def own_project(pid: str, request: Request) -> dict[str, Any]:
    """The project, if it belongs to the logged-in user's company (else 404)."""
    p = _read(pid)
    if p.get("company", LOCAL_COMPANY) != current_user(request)["company"]:
        raise HTTPException(status_code=404, detail="Project not found.")
    return p


def _write(project: dict[str, Any]) -> None:
    write_json(os.path.join(PROJECTS_DIR, project["id"], "project.json"), project)


def _public(project: dict[str, Any]) -> dict[str, Any]:
    """The project with file URLs the page can load."""
    base = f"/api/visualize/projects/{project['id']}/files/"
    out = dict(project)
    out["photo_url"] = base + project["photo"] if project.get("photo") else None
    out["mask_url"] = base + "mask.png" if project.get("has_mask") else None
    out["versions"] = [{**v, "image_url": base + v["file"]} for v in project.get("versions", [])]
    out["share_url"] = f"/visualize/view.html?t={project['share']}" if _share_on(project) else None
    out["share_until"] = (datetime.fromtimestamp(_share_made(project) + SHARE_DAYS * 86400, timezone.utc).isoformat(timespec="seconds")
                          if out["share_url"] else None)
    out.pop("share", None)
    out.pop("share_made", None)
    out.pop("deleted_versions", None)  # kept for training only, never shown
    out["plan"] = plan_text(project)
    out["look_changed"] = look_changed(project)
    sig = design_sig(project)
    out["versions"] = [{**v, "kind": picture_kind(v), "outdated": _outdated(v, sig)} for v in out["versions"]]
    out.update(picture_state(project))
    out["can_draw"] = bool(project.get("photo")) and can_draw(project.get("design"))
    out["drawn"] = out["can_draw"] and bool(project.get("corners"))
    return out


def _share_made(project: dict[str, Any]) -> float:
    if project.get("share_made"):
        return float(project["share_made"])
    return datetime.fromisoformat(project["created"]).timestamp()  # made before links ran out


def _share_on(project: dict[str, Any]) -> bool:
    return bool(project.get("share")) and time.time() - _share_made(project) < SHARE_DAYS * 86400


def record_consent(pid: str, request: Request, cloud: str | None, training: bool) -> None:
    """What the client agreed to, ticked by the salesperson: their photo going to a
    cloud engine to make the picture, and (only if ticked) our using it to train our
    own AI. Unticking the second takes the photo out of training again."""
    who = current_user(request)["email"] or "this PC"
    with _lock:
        p = own_project(pid, request)
        consent = dict(p.get("consent") or {})
        if cloud:
            consent["cloud"] = {"to": cloud, "at": _now(), "by": who}
        consent["training"] = {"at": _now(), "by": who} if training else None
        p["consent"] = consent
        _write(p)


def _without_place(data: bytes, content_type: str) -> bytes:
    """The photo as it will be kept: upright, and without what the phone wrote in
    the file (where it was taken, the phone). The picture itself is the same."""
    try:
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im)
        out = io.BytesIO()
        if content_type == "image/png":
            im.save(out, "PNG")
        elif content_type == "image/webp":
            im.save(out, "WEBP", quality=95)
        else:
            im.convert("RGB").save(out, "JPEG", quality=95)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=400, detail="Could not read the photo.") from exc
    return out.getvalue()


def _clean(text: str, limit: int) -> str:
    return " ".join((text or "").split())[:limit]


def save_version(pid: str, result: dict[str, Any], meta: dict[str, Any], mask: bytes | None) -> dict[str, Any]:
    """Store one picture from /api/visualize in the project. Returns the version."""
    head, _, b64 = result["image"].partition(",")
    mime = head.removeprefix("data:").split(";")[0]
    data = base64.b64decode(b64)
    with _lock:
        project = _read(pid)
        # Deleted pictures keep their number and file (see delete_version)
        n = max((v["n"] for v in project["versions"] + project.get("deleted_versions", [])), default=0) + 1
        name = f"v{n}.{_EXT.get(mime, 'png')}"
        folder = _dir(pid)
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
        if mask:
            with open(os.path.join(folder, "mask.png"), "wb") as f:
                f.write(mask)
            project["has_mask"] = True
        if meta.get("followed_plan") and "design_sig" not in meta:  # what it followed (asked when it was asked for)
            meta = {**meta, "design_sig": design_sig(project)}
        version = {"n": n, "file": name, "created": _now(), **meta,
                   "model": result.get("model"), "seconds": result.get("seconds")}
        project["versions"].append(version)
        project["options"] = {k: meta[k] for k in ("style", "finish", "countertop", "hardware", "mode", "notes")
                              if k in meta}
        project["updated"] = version["created"]
        _write(project)
    return {**version, "image_url": f"/api/visualize/projects/{pid}/files/{name}",
            "kind": picture_kind(version), "outdated": False}


@router.get("")
def list_projects(request: Request, q: str = ""):
    """Newest first, this company's only. ``q`` filters by client name or phone."""
    company = current_user(request)["company"]
    out = []
    if os.path.isdir(PROJECTS_DIR):
        for pid in os.listdir(PROJECTS_DIR):
            try:
                p = _read(pid)
            except (HTTPException, OSError, ValueError):
                continue
            if p.get("company", LOCAL_COMPANY) != company:
                continue
            if q and q.lower() not in f"{p['client']} {p['phone']}".lower():
                continue
            pub = _public(p)
            shown = next((v for v in pub["versions"] if v["n"] == p.get("picked")), None) or \
                (pub["versions"][-1] if pub["versions"] else None)
            quote = p.get("quote") or {}
            out.append({"id": p["id"], "client": p["client"], "phone": p["phone"], "updated": p["updated"],
                        "versions": len(p["versions"]), "quote_id": quote.get("id"), "total": quote.get("total"),
                        "thumb_url": shown["image_url"] if shown else pub["photo_url"],
                        "lang": p.get("lang", "en"), "measured": bool((p.get("measure") or {}).get("walls")),
                        "look_changed": look_changed(p), **picture_state(p)})
    out.sort(key=lambda p: p["updated"], reverse=True)
    return out


@router.post("")
async def create_project(request: Request, photo: UploadFile | None = File(None), client: str = Form(""),
                         phone: str = Form(""), notes: str = Form(""), lang: str = Form("en")):
    """A new client. The room photo can come now or later (measure first, photo after)."""
    user = current_user(request)
    data = await _read_photo(photo) if photo is not None else None
    pid = _new_id()
    folder = os.path.join(PROJECTS_DIR, pid)
    name = None
    if data is not None:
        name = f"photo.{_EXT[photo.content_type]}"
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
    now = _now()
    project = {"id": pid, "company": user["company"], "made_by": user["email"], "client": _clean(client, 120) or "New client", "phone": _clean(phone, 40),
               "notes": (notes or "")[:2000], "photo": name, "has_mask": False, "created": now,
               "updated": now, "options": {}, "versions": [], "picked": None,
               "lang": lang if lang in LANGS else "en"}
    _write(project)
    return _public(project)


def _new_id() -> str:
    """A new client file's id, with its folder made."""
    while True:
        pid = "".join(secrets.choice("abcdefghijkmnpqrstuvwxyz23456789") for _ in range(10))
        try:
            os.makedirs(os.path.join(PROJECTS_DIR, pid))
            return pid
        except FileExistsError:
            continue


async def _read_photo(photo: UploadFile) -> bytes:
    if photo.content_type not in _EXT:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG or WEBP photo.")
    data = await photo.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Photo is larger than 20 MB.")
    return await asyncio.to_thread(_without_place, data, photo.content_type)


@router.put("/{pid}/photo")
async def add_photo(pid: str, request: Request, photo: UploadFile = File(...), replace: bool = False):
    """Add the room photo to a client made without one (walls measured first). A client
    with a quote can have it replaced (``replace``): they stay one client, with their
    quote; the pictures made so far stay too."""
    data = await _read_photo(photo)
    with _lock:
        p = own_project(pid, request)
        if p.get("photo") and not (replace and p.get("quote")):
            raise HTTPException(status_code=409, detail="This client already has a photo.")
        folder = _dir(pid)
        for old in ([p["photo"]] if p.get("photo") else []) + (["mask.png"] if p.get("has_mask") else []):
            try:
                os.remove(os.path.join(folder, old))
            except OSError:
                pass
        name = f"photo.{_EXT[photo.content_type]}"
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
        p.update(photo=name, has_mask=False, photo_from_quote=False)
        p.pop("corners", None)  # they were marked on the old photo
        p["updated"] = _now()
        _write(p)
    return _public(p)


@router.get("/{pid}")
def get_project(pid: str, request: Request):
    return _public(own_project(pid, request))


@router.patch("/{pid}")
def update_project(pid: str, request: Request, changes: dict[str, Any] = Body(...)):
    """Change client, phone, notes, the client's language, the chosen look (``options``),
    the picked version (``picked``: version number or null), or the main wall's
    corners on the photo (``corners``: four [x, y] fractions, or null)."""
    look = changes.get("options")
    if look is not None:
        COUNTERTOPS, FINISHES, HARDWARE, STYLES = _look_choices()
        allowed = {"style": STYLES, "finish": FINISHES, "countertop": COUNTERTOPS, "hardware": HARDWARE}
        if not isinstance(look, dict) or any(k not in allowed or v not in allowed[k] for k, v in look.items()):
            raise HTTPException(status_code=400, detail="Unknown cabinet option.")
    if "lang" in changes and changes["lang"] not in LANGS:
        raise HTTPException(status_code=400, detail="Language must be en or ms.")
    with _lock:
        p = own_project(pid, request)
        if look:
            p["options"] = {**(p.get("options") or {}), **look}
        if "lang" in changes:
            p["lang"] = changes["lang"]
        if "client" in changes:
            p["client"] = _clean(str(changes["client"]), 120) or "New client"
        if "phone" in changes:
            p["phone"] = _clean(str(changes["phone"]), 40)
        if "notes" in changes:
            p["notes"] = str(changes["notes"])[:2000]
        if "training_consent" in changes:  # given or withdrawn later: a withdrawn photo leaves training
            consent = dict(p.get("consent") or {})
            consent["training"] = ({"at": _now(), "by": current_user(request)["email"] or "this PC"}
                                   if changes["training_consent"] is True else None)
            p["consent"] = consent
        if "corners" in changes:  # the main wall's corners on the photo, for drawing the design in
            try:
                corners = clean_corners(changes["corners"])
            except (ValueError, TypeError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if corners is None:
                p.pop("corners", None)
            else:
                p["corners"] = corners
        if "picked" in changes:
            n = changes["picked"]
            if n is not None and not any(v["n"] == n for v in p["versions"]):
                raise HTTPException(status_code=400, detail="No such version.")
            p["picked"] = n
        p["updated"] = _now()
        _write(p)
    return _public(p)


# ─── Site measurements (one entry per wall, in the order they are measured) ──

ITEM_TYPES = {"pipe", "drain", "socket", "switch", "gas", "hood_vent", "water_heater", "beam", "column", "door", "other"}
_NUM = ("from_left", "from_floor", "width", "height", "out")


def _mm(value: Any, field: str) -> float | None:
    """A size in mm, or None when left empty. Refuses nonsense like -5 or 90000."""
    if value in (None, ""):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"{field} must be a number in mm.") from None
    if not 0 <= v <= 20000:
        raise HTTPException(status_code=400, detail=f"{field} must be between 0 and 20000 mm.")
    return round(v, 1)


def clean_measure(body: dict[str, Any]) -> dict[str, Any]:
    walls = body.get("walls")
    if not isinstance(walls, list) or len(walls) > 8:
        raise HTTPException(status_code=400, detail="Send 0 to 8 walls.")
    out = []
    for i, w in enumerate(walls):
        if not isinstance(w, dict):
            raise HTTPException(status_code=400, detail="Each wall must be an object.")
        name = _clean(str(w.get("name") or f"Wall {chr(65 + i)}"), 40)
        windows, items = w.get("windows") or [], w.get("items") or []
        if not isinstance(windows, list) or not isinstance(items, list) or len(windows) > 6 or len(items) > 40:
            raise HTTPException(status_code=400, detail=f"{name}: up to 6 windows and 40 other items.")
        clean_items = []
        for it in items:
            kind = str((it or {}).get("type", "other"))
            if kind not in ITEM_TYPES:
                raise HTTPException(status_code=400, detail=f"Unknown item type {kind!r}.")
            clean_items.append({"type": kind, "label": _clean(str(it.get("label") or ""), 60),
                                **{k: _mm(it.get(k), f"{name} {kind} {k}") for k in _NUM}})
        out.append({
            "name": name,
            "length": _mm(w.get("length"), f"{name} length"),
            "height": _mm(w.get("height"), f"{name} height"),
            "windows": [{k: _mm((win or {}).get(k), f"{name} window {k}") for k in ("from_left", "width", "sill", "height")}
                        for win in windows],
            "items": clean_items,
        })
    measure = {"walls": out, "note": str(body.get("note") or "")[:2000], "updated": _now()}
    # Which way round the walls go: kept only when it is to the left (Wall B at Wall
    # A's left end), so measurements saved before read as they always did.
    if body.get("turn") == "left":
        measure["turn"] = "left"
    if body.get("layout") is not None:
        measure["layout"] = clean_layout(body["layout"], len(out))
    return measure


LAYOUT_SETTINGS = ("counter", "base_depth", "wall_bottom", "wall_height", "wall_depth", "max_width",
                   "sink_width", "hob_width", "fridge_width", "corner_width")
CABINET_KINDS = {"cabinet", "sink", "hob", "corner", "filler", "fridge", "hood"}
_UNIT_NUM = ("x", "width", "bottom", "height", "depth")


def clean_layout(lay: Any, n_walls: int) -> dict[str, Any]:
    """The cabinets placed on the walls (layout.js): the salesperson's options
    and the placed cabinets, so a quote can use them later."""
    if not isinstance(lay, dict):
        raise HTTPException(status_code=400, detail="Cabinet layout must be an object.")
    settings = lay.get("settings") or {}
    walls = lay.get("walls") or []
    if not isinstance(settings, dict) or not isinstance(walls, list):
        raise HTTPException(status_code=400, detail="Cabinet layout is not readable.")
    out: dict[str, Any] = {
        "settings": {k: _mm(settings[k], f"cabinet {k}") for k in LAYOUT_SETTINGS if settings.get(k) not in (None, "")},
        "walls": [],
    }
    for w in walls[:n_walls]:
        w = w if isinstance(w, dict) else {}
        o: dict[str, Any] = {}
        for k in ("base", "upper"):
            if w.get(k) is False:
                o[k] = False
        if w.get("fridge") in ("left", "right"):
            o["fridge"] = w["fridge"]
        out["walls"].append(o)
    look = lay.get("look")
    if isinstance(look, dict):
        COUNTERTOPS, FINISHES, HARDWARE, STYLES = _look_choices()
        allowed = {"style": STYLES, "finish": FINISHES, "countertop": COUNTERTOPS, "hardware": HARDWARE}
        out["look"] = {k: look[k] for k in allowed if look.get(k) in allowed[k]}
    result = lay.get("result")
    if isinstance(result, dict) and isinstance(result.get("walls"), list):
        rw = []
        for w in result["walls"][:n_walls]:
            w = w if isinstance(w, dict) else {}
            rows = {}
            for row in ("base", "upper"):
                units = w.get(row) or []
                if not isinstance(units, list) or len(units) > 60:
                    raise HTTPException(status_code=400, detail="Too many cabinets on one wall.")
                rows[row] = []
                for u in units:
                    u = u if isinstance(u, dict) else {}
                    if u.get("kind") not in CABINET_KINDS:
                        raise HTTPException(status_code=400, detail="Unknown cabinet kind.")
                    rows[row].append({"kind": u["kind"], **{k: _mm(u.get(k), f"cabinet {k}") for k in _UNIT_NUM}})
            rw.append({"name": _clean(str(w.get("name") or ""), 40), **rows})
        summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
        out["result"] = {"walls": rw, "summary": {k: v for k, v in summary.items()
                                                  if isinstance(k, str) and len(k) < 20 and isinstance(v, (int, float))}}
    return out


@router.put("/{pid}/measure")
def save_measure(pid: str, request: Request, body: dict[str, Any] = Body(...)):
    """Replace the client's site measurements (sizes in mm)."""
    measure = clean_measure(body)
    with _lock:
        p = own_project(pid, request)
        p["measure"] = measure
        p["updated"] = measure["updated"]
        _write(p)
    return _public(p)


# ─── From the measurements to the sales app's 3D design ──────────────────────
# The measure page goes around the kitchen: each wall starts at the corner where
# the last one ended, turning into the room. Going right (the default), Wall B
# starts at Wall A's right end: seen from the room Wall B has that corner on its
# left, so the L's return wall (Wall A) is on the main wall's left. Going left
# (measure "turn"), Wall B starts at Wall A's left end and the return wall is on
# the main wall's right. So one wall is the main wall; with two or more, Wall B
# is the main wall and Wall A its return.

DESIGN_POINT_KINDS = {"pipe", "drain", "socket", "switch", "gas", "hood_vent", "water_heater"}
_ITEM_WORDS = {"beam": "beam", "column": "column", "other": "other item", "door": "door"}


def design_from_measure(measure: dict[str, Any] | None) -> dict[str, Any]:
    """The sales app's starting design (wall, obstacles, site_points) from the
    measure page's walls, and notes on what it could not use."""
    walls = [w for w in (measure or {}).get("walls") or [] if isinstance(w, dict)]
    if not walls or not walls[0].get("length"):
        raise HTTPException(status_code=400, detail="Measure the first wall's length first.")
    if len(walls) >= 2 and not walls[1].get("length"):
        raise HTTPException(status_code=400, detail=f"Measure {walls[1].get('name') or 'Wall B'}'s length first.")
    main, ret = (walls[1], walls[0]) if len(walls) >= 2 else (walls[0], None)
    width = float(main["length"])
    height = float(main.get("height") or (ret or {}).get("height") or 2700)
    notes: list[str] = []
    if len(walls) > 2:
        others = ", ".join(str(w.get("name") or "") for w in walls[2:])
        notes.append(f"The 3D design has {walls[0].get('name')} and {walls[1].get('name')} for now (an L-shape); "
                     f"{others} stay in the measurements.")

    def on_wall(left: float, size: float, length: float) -> bool:
        return left >= 0 and size > 0 and left + size <= length + 1

    # Each wall's windows and doors, the return wall's too (wall 1), each from
    # its own wall's left end, as measured.
    obstacles: list[dict[str, Any]] = []
    for wall_no, wall in ((0, main), (1, ret)):
        if not wall:
            continue
        length = float(wall.get("length") or 0)
        for win in wall.get("windows") or []:
            left, w, h = win.get("from_left"), win.get("width"), win.get("height")
            if left is None or not w or not h:
                notes.append(f"A window on {wall.get('name')} is missing a size, so it isn't in the 3D design.")
                continue
            if not on_wall(left, w, length):
                notes.append(f"A window on {wall.get('name')} runs past the wall's end, so it isn't in the 3D design.")
                continue
            obstacles.append({"type": "window", "wall": wall_no, "distance_from_left_mm": left,
                              "distance_from_floor_mm": win.get("sill") if win.get("sill") is not None else 900.0,
                              "width_mm": w, "height_mm": h})

    points: list[dict[str, Any]] = []
    for wall_no, wall in ((0, main), (1, ret)):
        for it in (wall or {}).get("items") or []:
            kind, left, up = it.get("type"), it.get("from_left"), it.get("from_floor")
            if kind == "door":
                w, h = it.get("width") or 900.0, it.get("height") or 2100.0
                if left is not None and on_wall(left, w, float(wall.get("length") or 0)):
                    obstacles.append({"type": "door", "wall": wall_no, "distance_from_left_mm": left,
                                      "distance_from_floor_mm": 0.0, "width_mm": w, "height_mm": min(h, height)})
                    continue
            elif kind in DESIGN_POINT_KINDS and left is not None and up is not None:
                left, up = _point_centre(it)  # a point is its centre (the plan in words says the same)
                points.append({"kind": kind, "wall": wall_no, "from_left_mm": round(left), "from_floor_mm": round(up)})
                continue
            word = _ITEM_WORDS.get(kind) or _POINT_WORDS.get(kind) or "item"
            notes.append(f"The {word} on {wall.get('name')} isn't in the 3D design"
                         + (" (it needs both sizes)." if kind in DESIGN_POINT_KINDS else "."))
    on_right = bool(ret) and (measure or {}).get("turn") == "left"
    return {
        "wall": {"width_mm": width, "height_mm": height, "depth_mm": 150.0,
                 "shape": "lShape" if ret else "singleWall", "return_mm": float(ret["length"]) if ret else 0.0,
                 **({"return_side": "right"} if on_right else {})},
        "obstacles": obstacles,
        "site_points": points[:40],
        "notes": list(dict.fromkeys(notes)),
    }


@router.get("/{pid}/design")
def design_of_measure(pid: str, request: Request):
    """The client's measurements as the sales app's starting 3D design."""
    p = own_project(pid, request)
    return {"client_id": p["id"], "client": p.get("client") or "", "phone": p.get("phone") or "",
            "look": sales_look_of(p.get("options")), **design_from_measure(p.get("measure"))}


def drawing_of(project: dict[str, Any]) -> tuple[Image.Image, Image.Image, Image.Image] | None:
    """The client's photo (upright), the photo with their design drawn in, and the
    drawing's shape; None when the design or the wall's corners are missing."""
    if not (project.get("photo") and project.get("corners") and can_draw(project.get("design"))):
        return None
    with Image.open(os.path.join(_dir(project["id"]), project["photo"])) as im:
        photo = ImageOps.exif_transpose(im).convert("RGB")
    drawn, shape = drawn_photo(photo, project["design"], project["corners"])
    return photo, drawn, shape


@router.get("/{pid}/drawing.png")
def drawing_png(pid: str, request: Request):
    """The photo with the design drawn in: what the AI will be asked to follow."""
    made = drawing_of(own_project(pid, request))
    if made is None:
        raise HTTPException(status_code=404, detail="Mark the main wall's corners on the photo first.")
    buf = io.BytesIO()
    made[1].save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.delete("/{pid}/versions/{n}")
def delete_version(pid: str, n: int, request: Request):
    with _lock:
        p = own_project(pid, request)
        v = next((v for v in p["versions"] if v["n"] == n), None)
        if v is None:
            raise HTTPException(status_code=404, detail="No such version.")
        p["versions"].remove(v)
        if p.get("picked") == n:
            p["picked"] = None
        # Gone from the salesperson and the client, but the picture, its settings and
        # its Good/Bad stay on the server: the bad ones deleted are what our own AI
        # most needs to learn from. Deleting the whole client removes them too.
        p.setdefault("deleted_versions", []).append({**v, "deleted": _now()})
        p["updated"] = _now()
        _write(p)
    return _public(p)


# Why a picture was bad, as the salesperson ticks it. Kept with the picture, so
# when the engine moves to our own GPU the good and bad pictures (with the photo,
# the settings and the reasons) are ready to learn from.
BAD_REASONS = ("wrong_place", "room_changed", "looks_fake", "old_cabinets", "wrong_look", "other")


@router.put("/{pid}/versions/{n}/rating")
def rate_version(pid: str, n: int, request: Request, rating: dict[str, Any] = Body(...)):
    """Good or bad for one picture: ``{"good": true}`` or
    ``{"good": false, "reasons": [...], "note": "..."}``; ``{"good": null}`` takes it back."""
    good = rating.get("good", "missing")
    if not (good is None or isinstance(good, bool)):  # not 1 or 0: 1 == True in Python
        raise HTTPException(status_code=400, detail="good must be true, false or null.")
    reasons = rating.get("reasons") or []
    if not isinstance(reasons, list) or any(r not in BAD_REASONS for r in reasons):
        raise HTTPException(status_code=400, detail="Unknown reason.")
    note = rating.get("note") or ""
    if not isinstance(note, str):
        raise HTTPException(status_code=400, detail="note must be text.")
    with _lock:
        p = own_project(pid, request)
        v = next((v for v in p["versions"] if v["n"] == n), None)
        if v is None:
            raise HTTPException(status_code=404, detail="No such version.")
        if good is None:
            v.pop("rating", None)
        else:
            v["rating"] = {"good": good, "reasons": [] if good else list(dict.fromkeys(reasons)),
                           "note": "" if good else note.strip()[:500],
                           "by": current_user(request)["email"] or "this PC", "at": _now()}
        _write(p)
    return _public(p)


@router.get("/{pid}/files/{name}")
def project_file(pid: str, name: str, request: Request):
    own_project(pid, request)
    return _file(pid, name)


def _file(pid: str, name: str):
    if not _FILE.match(name):
        raise HTTPException(status_code=404, detail="File not found.")
    path = os.path.join(_dir(pid), name)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(path, headers={"Cache-Control": "no-cache"})


@router.delete("/{pid}")
def delete_project(pid: str, request: Request):
    """Remove the client and all their pictures. A client with a quote keeps their
    file (name, phone, the quote): only the photo, the pictures and the rest go."""
    with _lock:
        p = own_project(pid, request)
        folder = _dir(pid)
        for name in os.listdir(folder):
            if not (p.get("quote") and name == "project.json"):
                os.remove(os.path.join(folder, name))
        if not p.get("quote"):
            os.rmdir(folder)
            return {"ok": True}
        for key in ("consent", "measure", "share", "share_made"):
            p.pop(key, None)
        # quote_photo_removed: the next quote sent doesn't bring the sales app's photo back.
        p.update(photo=None, has_mask=False, versions=[], picked=None, notes="", updated=_now(),
                 photo_from_quote=False, quote_photo_removed=True)
        _write(p)
    return {"ok": True, "kept": True}


@router.post("/{pid}/share")
def make_share_link(pid: str, request: Request):
    """A link the client can open on their phone to see the before/after (no login)."""
    with _lock:
        p = own_project(pid, request)
        if not _share_on(p):
            p["share"] = secrets.token_urlsafe(12)
            p["share_made"] = time.time()
            _write(p)
    return _public(p)


@router.delete("/{pid}/share")
def stop_share_link(pid: str, request: Request):
    """Turn the client link off; a new one can be made later."""
    with _lock:
        p = own_project(pid, request)
        p.pop("share", None)
        p.pop("share_made", None)
        _write(p)
    return _public(p)


# ─── Client view (public, by link) ───────────────────────────────────────────

def _by_token(token: str) -> dict[str, Any]:
    if _TOKEN.match(token or "") and os.path.isdir(PROJECTS_DIR):
        for pid in os.listdir(PROJECTS_DIR):
            try:
                p = _read(pid)
            except (HTTPException, OSError, ValueError):
                continue
            if p.get("share") and secrets.compare_digest(p["share"], token) and _share_on(p):
                return p
    raise HTTPException(status_code=404, detail="This link is not active any more.")


def _shown(p: dict[str, Any]) -> list[dict[str, Any]]:
    """The chosen picture, or every picture when none is chosen yet."""
    picked = [v for v in p["versions"] if v["n"] == p.get("picked")]
    return picked or p["versions"]


@share_router.get("/{token}")
def share_view(token: str):
    p = _by_token(token)
    base = f"/api/visualize/share/{token}/files/"
    company = (load_accounts()["companies"].get(p.get("company")) or {}).get("name", "")
    return {"client": p["client"], "company": company, "lang": p.get("lang", "en"),
            "photo_url": base + p["photo"] if p.get("photo") else None,
            "versions": [{"n": v["n"], "image_url": base + v["file"],
                          **{k: v.get(k) for k in ("style", "finish", "countertop", "hardware")}}
                         for v in _shown(p)]}


@share_router.get("/{token}/files/{name}")
def share_file(token: str, name: str):
    p = _by_token(token)
    if (not p.get("photo") or name != p["photo"]) and name not in {v["file"] for v in _shown(p)}:
        raise HTTPException(status_code=404, detail="File not found.")
    return _file(p["id"], name)


# ─── One client file: the visualizer's client and the quote are one ─────────
# Every quote (sales app, Studio) has a client file here, made the first time it
# is sent, and the file shows that quote. Old quotes get theirs when the office
# server starts (main.link_old_quotes). The quote keeps the file's id as client_id.

QUOTE_NAMES = {"", "Client Walk-in"}  # what a quote says when nobody typed a name


def _valid_id(pid: Any) -> bool:
    """A client file's id, exactly (no path, no line break)."""
    return isinstance(pid, str) and _ID.fullmatch(pid) is not None and "\n" not in pid


def link_quote(quote: dict[str, Any], company: str, made_by: str = "", client_url: str | None = None,
               when: str | None = None, wall_photo: str | None = None, photo_said_no: bool = False) -> str:
    """The client file for ``quote``, kept up to date with it: its client, phone, the
    quote's number, total and link, the cabinet plan and the look (for the AI picture).
    The file named by quote["client_id"] if it is the same company's, else a new one.
    Returns its id.

    ``wall_photo``: the wall photo the sales app measured from, kept because the client
    agreed: it becomes the room photo, when the file has none yet. ``photo_said_no``:
    the client said no to keeping it, so a copy made here goes, with the pictures made
    from it."""
    with _lock:
        pid = quote.get("client_id")
        p = None
        missing = False  # named, but its folder isn't on this computer: made again with that id
        if _valid_id(pid):
            folder = os.path.join(PROJECTS_DIR, pid)
            missing = not os.path.exists(folder)
            if not missing:
                try:
                    p = _read(pid)
                except (HTTPException, OSError, ValueError):
                    p = None
                if p is not None and p.get("company", LOCAL_COMPANY) != company:
                    p = None
        now = when or _now()
        name = _clean(str(quote.get("client_name") or ""), 120)
        if p is None:
            if missing:
                os.makedirs(os.path.join(PROJECTS_DIR, pid))
            else:
                pid = _new_id()
            p = {"id": pid, "company": company, "made_by": made_by, "client": name or "New client", "phone": "",
                 "notes": "", "photo": None, "has_mask": False, "created": now, "updated": now, "options": {},
                 "versions": [], "picked": None, "lang": "en"}
        if name not in QUOTE_NAMES:
            p["client"] = name
        phone = _clean(str(quote.get("client_phone") or ""), 40)
        if phone:
            p["phone"] = phone
        if quote.get("client_lang") in LANGS:
            p["lang"] = quote["client_lang"]
        p["quote"] = {"id": quote.get("quote_id"), "total": quote.get("total_price"),
                      "at": quote.get("updated_at") or quote.get("created_at") or now, "client_url": client_url,
                      "go_ahead_at": quote.get("client_go_ahead_at")}
        p["design"] = design_of(quote)
        # The quote's look starts the picture's options. Only when it changed, so what
        # the salesperson picked in the visualizer since stays.
        look = look_of(quote)
        if look and look != p.get("quote_look"):
            p["options"] = {**(p.get("options") or {}), **look}
            p["quote_look"] = look
        folder = os.path.join(PROJECTS_DIR, pid)
        if photo_said_no and p.get("photo_from_quote"):
            for name in os.listdir(folder):
                if name != "project.json":
                    os.remove(os.path.join(folder, name))
            p.update(photo=None, has_mask=False, versions=[], picked=None, photo_from_quote=False)
        elif wall_photo and not p.get("photo") and not p.get("quote_photo_removed") and os.path.isfile(wall_photo):
            with open(wall_photo, "rb") as src, open(os.path.join(folder, "photo.jpg"), "wb") as dst:
                dst.write(src.read())  # kept upright and without the phone's details already
            p.update(photo="photo.jpg", photo_from_quote=True)
        p["updated"] = max(str(p.get("updated") or ""), now)
        _write(p)
        return pid


# The sales app's look in the visualizer's words: its styles' colours and handles,
# its benchtops, its doors (flat unless the salesperson chose others).
_LOOK_FROM_STYLE = {
    "japandi": {"finish": "light_oak", "hardware": "brushed_brass"},
    "nordic": {"finish": "light_oak", "hardware": "stainless"},
    "minimalist": {"finish": "white_matte", "hardware": "none"},
    "industrial": {"finish": "charcoal", "hardware": "matte_black"},
}
_LOOK_FROM_BENCHTOP = {"quartz_calacatta": "white_quartz", "granite_black": "black_granite", "laminate_matte": "concrete"}
_LOOK_FROM_DOORS = {"slab": "flat_modern", "shaker": "shaker", "raised": "shaker"}


def look_of(quote: dict[str, Any]) -> dict[str, str]:
    """The visualizer's options for a quote's look (style, finish, countertop, handles)."""
    look: dict[str, str] = {}
    style = quote.get("style_archetype") or quote.get("style")
    if style in _LOOK_FROM_STYLE:
        look.update(_LOOK_FROM_STYLE[style])
    top = _LOOK_FROM_BENCHTOP.get(quote.get("benchtop_material") or "")
    if top:
        look["countertop"] = top
    scene = quote.get("scene") or {}
    # A colour or handles picked on the design's Look sheet (or carried from
    # the picture) win over the style's own.
    if scene.get("colour") in _look_choices()[1]:
        look["finish"] = scene["colour"]
    if scene.get("handles") in _look_choices()[2]:
        look["hardware"] = scene["handles"]
    if look:
        doors = scene.get("doors") or "slab"
        look["style"] = _LOOK_FROM_DOORS.get(doors, "flat_modern")
    return look


def sales_look_of(options: Any) -> dict[str, Any]:
    """The other way: the look picked for a picture (before there was a design) as the
    sales app's starting look: its style, benchtop and doors. Only what has a match;
    empty when nothing does (the design then starts from its own default)."""
    if not isinstance(options, dict):
        return {}
    look: dict[str, Any] = {}
    finish = options.get("finish")
    if finish in ("light_oak", "walnut"):
        look["style_archetype"] = "nordic" if options.get("hardware") == "stainless" else "japandi"
    elif finish == "white_matte":
        look["style_archetype"] = "minimalist"
    elif finish == "charcoal":
        look["style_archetype"] = "industrial"
    top = {v: k for k, v in _LOOK_FROM_BENCHTOP.items()}.get(options.get("countertop") or "")
    if top:
        look["benchtop_material"] = top
    scene: dict[str, Any] = {}
    if options.get("style") == "shaker":
        scene["doors"] = "shaker"
    # The colour and handles as they are: the style alone only comes close
    # (white has charcoal base cabinets in "minimalist").
    if finish in _look_choices()[1]:
        scene["colour"] = finish
    if options.get("hardware") in _look_choices()[2]:
        scene["handles"] = options["hardware"]
    if scene:
        look["scene"] = scene
    return look


def look_changed(project: dict[str, Any]) -> bool:
    """Whether the design's look changed after the client's picture was made: the
    picture shown (the chosen one, else the newest) is in another look than the
    design's. False without a design look or without a picture."""
    look = project.get("quote_look") or {}
    versions = project.get("versions") or []
    shown = next((v for v in versions if v.get("n") == project.get("picked")), None) or \
        (versions[-1] if versions else None)
    if not look or shown is None:
        return False
    return any(shown.get(k) != v for k, v in look.items())


def _num(value: Any) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if -100000 < v < 100000 else None


def design_of(quote: dict[str, Any]) -> dict[str, Any]:
    """What the AI picture needs of a quote: the walls and the cabinets on them."""
    wall = quote.get("wall") or {}
    cabinets = []
    for c in (quote.get("placed_cabinets") or [])[:80]:
        if not isinstance(c, dict):
            continue
        kind = str(c.get("cabinet_type") or c.get("type") or "")[:40]
        upper = ((_num(c.get("mount_mm")) or 0) > 0 or c.get("kind") in ("wall", "hood")
                 or kind.startswith(("wall", "rangehood")))
        on_return = c.get("run") == "return" or c.get("wall_index") == 1
        cabinets.append({"type": kind, "width_mm": _num(c.get("width_mm")), "x_mm": _num(c.get("x_mm")) or 0,
                         "row": "upper" if upper else "base", "wall": 1 if on_return else 0,
                         **({"offset_mm": _num(c.get("offset_mm")) or 0} if on_return else {}),
                         # for drawing it into the photo (visualize_drawing)
                         "height_mm": _num(c.get("height_mm")), "depth_mm": _num(c.get("depth_mm")),
                         "mount_mm": _num(c.get("mount_mm"))})
    points = []
    for p in (quote.get("site_points") or [])[:40]:
        if isinstance(p, dict) and p.get("kind") in _POINT_WORDS:
            points.append({"kind": p["kind"], "wall": 1 if p.get("wall") == 1 else 0,
                           "from_left_mm": _num(p.get("from_left_mm")), "from_floor_mm": _num(p.get("from_floor_mm"))})
    openings = []  # the windows and doors, on the main wall or the return wall ("wall": 1)
    for o in (quote.get("obstacles") or [])[:12]:
        if isinstance(o, dict) and o.get("type") in ("window", "door"):
            # "wall" only for the return wall: on the main wall it is left out, so the
            # design's fingerprint (design_sig) stays what it was for pictures made
            # before return-wall openings were kept.
            openings.append({"type": o["type"], **({"wall": 1} if o.get("wall") == 1 else {}),
                             "from_left_mm": _num(o.get("distance_from_left_mm")),
                             "width_mm": _num(o.get("width_mm")), "from_floor_mm": _num(o.get("distance_from_floor_mm")),
                             "height_mm": _num(o.get("height_mm"))})
    return {"wall": {"width_mm": _num(wall.get("width_mm")), "height_mm": _num(wall.get("height_mm")),
                     "shape": str(wall.get("shape") or "singleWall")[:20], "return_mm": _num(wall.get("return_mm")),
                     **({"return_side": "right"} if wall.get("return_side") == "right" else {})},
            "cabinets": cabinets, "site_points": points, "openings": openings}


# The wall's pipes and points in words, for the AI picture (the sales app's wall
# card and the old measure page use the same kinds).
_POINT_WORDS = {"drain": "drain pipe", "pipe": "water pipe", "gas": "gas point", "socket": "socket",
                "switch": "switch", "hood_vent": "cooker hood vent hole", "water_heater": "water heater"}


def _points_text(title: str, points: list[tuple[str, float | None, float | None]]) -> str:
    """'Fixed points on the main wall (from the left corner, up from the floor): gas point
    at 600 mm, 1400 mm; ...', left to right. Empty without any."""
    said = [f"{_POINT_WORDS[k]} at {_mm_words(left) or '0 mm'}, {_mm_words(up) or '0 mm'}"
            for k, left, up in sorted(points, key=lambda p: p[1] or 0) if k in _POINT_WORDS]
    return f"Fixed points on the {title} (from the left corner, up from the floor): " + "; ".join(said) if said else ""


# A cabinet type in words, by how its name starts. Fillers get no word.
_WORDS = (("base_sink", "sink cabinet"), ("base_hob", "hob cabinet with the cooktop on it"),
          ("base_drawer", "drawer unit"), ("rangehood", "cooker hood"),
          ("corner_blind", "blind corner cabinet (its end hidden in the corner)"), ("corner", "corner cabinet"),
          ("tall", "tall cabinet"), ("fridge", "fridge space"), ("oven", "oven tower"),
          ("wall", "wall cabinet"), ("base", "base cabinet"), ("sink", "sink cabinet"),
          ("hob", "hob cabinet with the cooktop on it"), ("hood", "cooker hood"), ("cabinet", "cabinet"))


def _what(kind: str) -> str | None:
    return next((words for start, words in _WORDS if kind.startswith(start)), None)


def _mm_words(v: float | None) -> str:
    return f"{round(v)} mm" if v else ""


def _point_centre(item: dict[str, Any]) -> tuple[float | None, float | None]:
    """A measured point as (from the left, up from the floor) to its centre: a water
    heater is measured from its bottom left corner, the rest at their centre."""
    left, up = _num(item.get("from_left")), _num(item.get("from_floor"))
    if item.get("type") == "water_heater" and left is not None and up is not None:
        left += (_num(item.get("width")) or 350.0) / 2
        up += (_num(item.get("height")) or 550.0) / 2
    return left, up


def _openings_text(title: str, openings: list[dict[str, Any]]) -> str:
    """'Windows and doors on the main wall (from the left corner): window 1100 mm from the
    left, 1200 mm wide, its sill 1000 mm up; ...', left to right. Empty without any."""
    said = []
    for o in sorted(openings, key=lambda o: o.get("from_left_mm") or 0):
        words = f"{o['type']} {_mm_words(o.get('from_left_mm')) or '0 mm'} from the left"
        if o.get("width_mm"):
            words += f", {_mm_words(o['width_mm'])} wide"
        if o["type"] == "window" and o.get("from_floor_mm"):
            words += f", its sill {_mm_words(o['from_floor_mm'])} up"
        said.append(words)
    return f"Windows and doors on {title} (from the left corner): " + "; ".join(said) if said else ""


def _where_things_go(design: dict[str, Any]) -> list[str]:
    """What sits where on the main wall, from the design: the sink under the window, the
    hood under its vent hole, the hob at the gas point, no wall cabinets over a window.
    The cabinets' x is their middle from the middle of the wall; the rest from the left."""
    width = (design.get("wall") or {}).get("width_mm")
    if not width:
        return []
    spans = []  # (words, row, left, right), from the left corner
    for c in design.get("cabinets") or []:
        if c.get("wall", 0) != 0 or not c.get("width_mm"):
            continue
        middle = (c.get("x_mm") or 0) + width / 2
        spans.append((_what(c.get("type") or "") or "", c.get("row", "base"),
                      middle - c["width_mm"] / 2, middle + c["width_mm"] / 2))

    def over(left: float, right: float, row: str) -> list[str]:
        return [w for w, r, a, b in spans if r == row and min(b, right) - max(a, left) > 0]

    def at(x: float, row: str) -> list[str]:
        return [w for w, r, a, b in spans if r == row and a <= x <= b]

    said = []
    for o in design.get("openings") or []:
        if (o.get("type") != "window" or o.get("wall", 0) != 0 or o.get("from_left_mm") is None
                or not o.get("width_mm")):
            continue
        left, right = o["from_left_mm"], o["from_left_mm"] + o["width_mm"]
        if "sink cabinet" in over(left, right, "base"):
            said.append("the sink cabinet is under the window")
        if not over(left, right, "upper"):
            said.append("no wall cabinets in front of the window")
    for p in design.get("site_points") or []:
        if p.get("wall", 0) != 0 or p.get("from_left_mm") is None:
            continue
        if p.get("kind") == "hood_vent" and "cooker hood" in at(p["from_left_mm"], "upper"):
            said.append("the cooker hood is under the vent hole")
        if p.get("kind") == "gas" and "hob cabinet with the cooktop on it" in at(p["from_left_mm"], "base"):
            said.append("the hob is at the gas point")
    return list(dict.fromkeys(said))


def plan_text(project: dict[str, Any]) -> str:
    """The cabinet plan in words, left to right, for the AI picture: from the quote
    when the client has one, else from the visualizer's own measure page. Empty when
    there is no plan."""
    design = project.get("design")
    walls: list[tuple[str, list[tuple[str, str, float]]]] = []
    if design and design.get("cabinets"):
        w = design.get("wall") or {}
        on_right = w.get("return_side") == "right"
        for index, title in ((0, "Main wall"), (1, "Return wall")):
            units = []
            for c in design["cabinets"]:
                words = _what(c.get("type") or "")
                if c.get("wall", 0) == index and words:
                    # Seen from the room, left to right: along the main wall by x; along a
                    # side wall on the left from its far end to the corner, on the right
                    # from the corner out (offset_mm: from the main wall).
                    along = (c.get("x_mm") or 0) if index == 0 else                         (c.get("offset_mm") or 0) * (1 if on_right else -1)
                    units.append((c.get("row", "base"), f"{words} {_mm_words(c.get('width_mm'))}".strip(), along))
            if units:
                size = w.get("width_mm") if index == 0 else w.get("return_mm")
                where = f", on the {'right' if on_right else 'left'} of the main wall" if index == 1 else ""
                walls.append((title + (f", {_mm_words(size)} wide" if size else "") + where, units))
    else:
        measure = project.get("measure") or {}
        result = (measure.get("layout") or {}).get("result") or {}
        measured = measure.get("walls") or []
        for i, w in enumerate(result.get("walls") or []):
            units = []
            for row in ("base", "upper"):
                for u in w.get(row) or []:
                    words = _what(u.get("kind") or "")
                    if words:
                        units.append((row, f"{words} {_mm_words(u.get('width'))}".strip(), u.get("x") or 0))
            if units:
                size = (measured[i] if i < len(measured) else {}).get("length")
                title = w.get("name") or f"Wall {chr(65 + i)}"
                walls.append((title + (f", {_mm_words(size)} long" if size else ""), units))
    points: list[tuple[str, str]] = []  # (wall title, words)
    if design:
        for index, title in ((0, "main wall"), (1, "return wall")):
            text = _openings_text("the " + title, [o for o in design.get("openings") or []
                                                   if o.get("wall", 0) == index])
            if text:
                points.append((title, text))
        for index, title in ((0, "main wall"), (1, "return wall")):
            text = _points_text(title, [(p.get("kind"), p.get("from_left_mm"), p.get("from_floor_mm"))
                                        for p in design.get("site_points") or [] if p.get("wall", 0) == index])
            if text:
                points.append((title, text))
        where = _where_things_go(design) if walls else []
        if where:
            points.append(("main wall", "On the main wall " + ", ".join(where)))
    else:
        for i, w in enumerate((project.get("measure") or {}).get("walls") or []):
            title = w.get("name") or f"Wall {chr(65 + i)}"
            openings = [{"type": "window", "from_left_mm": _num(x.get("from_left")), "width_mm": _num(x.get("width")),
                         "from_floor_mm": _num(x.get("sill"))} for x in w.get("windows") or [] if isinstance(x, dict)]
            openings += [{"type": "door", "from_left_mm": _num(x.get("from_left")), "width_mm": _num(x.get("width"))}
                         for x in w.get("items") or [] if isinstance(x, dict) and x.get("type") == "door"]
            for text in (_openings_text(title, openings),
                         _points_text(title, [(it.get("type"), *_point_centre(it))
                                              for it in w.get("items") or [] if isinstance(it, dict)])):
                if text:
                    points.append((title, text))
    parts = []
    for title, units in walls:
        rows = []
        for row, label in (("base", "lower"), ("upper", "upper")):
            line = [text for r, text, _ in sorted((u for u in units if u[0] == row), key=lambda u: u[2])]
            if line:
                rows.append(f"{label}: " + ", ".join(line))
        parts.append(f"{title}, left to right, " + "; ".join(rows))
    parts += [text for _, text in points]
    return ". ".join(parts)


_DRAWING_ONLY = ("height_mm", "depth_mm", "mount_mm")


def design_sig(project: dict[str, Any]) -> str:
    """A fingerprint of what a picture follows: the design (walls, cabinets, windows,
    points), else the measured walls. It changes when they change, not when the wording
    of the instructions does. Empty without either."""
    design = project.get("design")
    if design and design.get("cabinets"):
        # Without the sizes added for the drawing (2026-12-03): pictures made before
        # aren't marked as out of date for them.
        what: Any = {**design, "cabinets": [{k: v for k, v in c.items() if k not in _DRAWING_ONLY}
                                            for c in design["cabinets"]]}
    else:
        measure = project.get("measure") or {}
        what = {"walls": measure.get("walls"), "layout": (measure.get("layout") or {}).get("result"),
                # Only when going left, so fingerprints from before stay as they were.
                **({"turn": "left"} if measure.get("turn") == "left" else {})}
        if not what["walls"]:
            return ""
    return hashlib.sha1(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()[:16]


def picture_kind(version: dict[str, Any]) -> str:
    """'design': it followed the client's measured design; 'look': the look on their
    kitchen as it is (before measuring, or with the plan unticked)."""
    return "design" if version.get("followed_plan") else "look"


def _outdated(version: dict[str, Any], sig: str) -> bool:
    """A design picture made before the design changed (older pictures without a
    fingerprint are left as they are)."""
    return picture_kind(version) == "design" and bool(version.get("design_sig")) and version["design_sig"] != sig


def picture_state(project: dict[str, Any]) -> dict[str, Any]:
    """For the client's page: what kind the picture shown is, whether the design changed
    after it, and whether there is a design for a picture to follow."""
    versions = project.get("versions") or []
    shown = next((v for v in versions if v.get("n") == project.get("picked")), None) or         (versions[-1] if versions else None)
    sig = design_sig(project)
    return {"picture_kind": picture_kind(shown) if shown else None,
            "design_changed": bool(shown) and _outdated(shown, sig),
            "has_plan": bool(sig)}


def client_pictures(pid: Any) -> tuple[str | None, list[str]]:
    """For the client's own link: the room photo and the AI pictures to show (the one
    chosen, or all of them until one is). Nothing without a picture."""
    if not _valid_id(pid):
        return None, []
    try:
        p = _read(pid)
    except (HTTPException, OSError, ValueError):
        return None, []
    files = [v["file"] for v in _shown(p)]
    return (p.get("photo") if files else None), files


def client_picture_state(pid: Any) -> dict[str, Any]:
    """For the client's own link: what the picture shown is ("design" or "look") and
    whether the design or the look changed after it was made. Empty without one."""
    if not _valid_id(pid):
        return {}
    try:
        p = _read(pid)
    except (HTTPException, OSError, ValueError):
        return {}
    state = picture_state(p)
    if not state["picture_kind"]:
        return {}
    return {"kind": state["picture_kind"], "changed": state["design_changed"] or look_changed(p)}


def pdf_picture(pid: Any, company: str) -> dict[str, Any] | None:
    """The AI picture for the quote's PDF: the one the client sees (the chosen one, else
    the newest) when it shows the quote as it is now, else the newest that does. A
    picture made before the design changed, or in another look than the quote's, never
    goes in: the PDF must not show a kitchen it doesn't price. ``company``: the quote's,
    so another company's file is never read. None without one.

    Returns {"path", "kind" ("design" or "look"), "key"}; the key changes when another
    picture (or none) should be printed, so the PDF can be made again."""
    if not _valid_id(pid):
        return None
    try:
        p = _read(pid)
    except (HTTPException, OSError, ValueError):
        return None
    if p.get("company", LOCAL_COMPANY) != company:
        return None
    versions = p.get("versions") or []
    if not versions:
        return None
    look = p.get("quote_look") or {}
    sig = design_sig(p)
    shown = next((v for v in versions if v.get("n") == p.get("picked")), None) or versions[-1]
    for v in [shown] + [v for v in reversed(versions) if v is not shown]:
        if _outdated(v, sig) or any(v.get(k) != want for k, want in look.items()):
            continue
        name = str(v.get("file") or "")
        path = os.path.join(PROJECTS_DIR, pid, name)
        if _FILE.match(name) and os.path.isfile(path):
            return {"path": path, "kind": picture_kind(v), "key": f"{pid}/{name}"}
    return None


def picture_count(pid: Any) -> int:
    """How many AI pictures the client file has (0 without one)."""
    if not _valid_id(pid):
        return 0
    try:
        return len(_read(pid).get("versions") or [])
    except (HTTPException, OSError, ValueError):
        return 0


def has_file(pid: Any, company: str) -> bool:
    """Whether ``pid`` is a client file of ``company`` on this computer."""
    if not _valid_id(pid):
        return False
    try:
        return _read(pid).get("company", LOCAL_COMPANY) == company
    except (HTTPException, OSError, ValueError):
        return False


def client_picture_file(pid: str, name: str):
    """One of those files (the caller checked it is one of them)."""
    return _file(pid, name)
