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

import base64
import json
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

PROJECTS_DIR = os.environ.get(
    "VISUALIZE_PROJECTS_DIR", os.path.join(os.path.dirname(__file__), "data", "visualizer"))
_ID = re.compile(r"^[a-z0-9]{10}$")
_FILE = re.compile(r"^(photo\.(jpg|png|webp)|mask\.png|v\d{1,4}\.(png|jpg|webp))$")
_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
_lock = threading.Lock()

router = APIRouter(prefix="/projects")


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
    with open(os.path.join(_dir(pid), "project.json"), encoding="utf-8") as f:
        return json.load(f)


def _write(project: dict[str, Any]) -> None:
    path = os.path.join(PROJECTS_DIR, project["id"], "project.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(project, f, indent=2)
    os.replace(tmp, path)


def _public(project: dict[str, Any]) -> dict[str, Any]:
    """The project with file URLs the page can load."""
    base = f"/api/visualize/projects/{project['id']}/files/"
    out = dict(project)
    out["photo_url"] = base + project["photo"]
    out["mask_url"] = base + "mask.png" if project.get("has_mask") else None
    out["versions"] = [{**v, "image_url": base + v["file"]} for v in project.get("versions", [])]
    return out


def _clean(text: str, limit: int) -> str:
    return " ".join((text or "").split())[:limit]


def save_version(pid: str, result: dict[str, Any], meta: dict[str, Any], mask: bytes | None) -> dict[str, Any]:
    """Store one picture from /api/visualize in the project. Returns the version."""
    head, _, b64 = result["image"].partition(",")
    mime = head.removeprefix("data:").split(";")[0]
    data = base64.b64decode(b64)
    with _lock:
        project = _read(pid)
        n = max((v["n"] for v in project["versions"]), default=0) + 1
        name = f"v{n}.{_EXT.get(mime, 'png')}"
        folder = _dir(pid)
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
        if mask:
            with open(os.path.join(folder, "mask.png"), "wb") as f:
                f.write(mask)
            project["has_mask"] = True
        version = {"n": n, "file": name, "created": _now(), **meta,
                   "model": result.get("model"), "seconds": result.get("seconds")}
        project["versions"].append(version)
        project["options"] = {k: meta[k] for k in ("style", "finish", "countertop", "hardware", "mode", "notes")
                              if k in meta}
        project["updated"] = version["created"]
        _write(project)
    return {**version, "image_url": f"/api/visualize/projects/{pid}/files/{name}"}


@router.get("")
def list_projects(q: str = ""):
    """Newest first. ``q`` filters by client name or phone."""
    out = []
    if os.path.isdir(PROJECTS_DIR):
        for pid in os.listdir(PROJECTS_DIR):
            try:
                p = _read(pid)
            except (HTTPException, OSError, ValueError):
                continue
            if q and q.lower() not in f"{p['client']} {p['phone']}".lower():
                continue
            pub = _public(p)
            shown = next((v for v in pub["versions"] if v["n"] == p.get("picked")), None) or \
                (pub["versions"][-1] if pub["versions"] else None)
            out.append({"id": p["id"], "client": p["client"], "phone": p["phone"], "updated": p["updated"],
                        "versions": len(p["versions"]),
                        "thumb_url": shown["image_url"] if shown else pub["photo_url"]})
    out.sort(key=lambda p: p["updated"], reverse=True)
    return out


@router.post("")
async def create_project(photo: UploadFile = File(...), client: str = Form(""), phone: str = Form(""),
                         notes: str = Form("")):
    if photo.content_type not in _EXT:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG or WEBP photo.")
    data = await photo.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Photo is larger than 20 MB.")
    pid = "".join(secrets.choice("abcdefghijkmnpqrstuvwxyz23456789") for _ in range(10))
    folder = os.path.join(PROJECTS_DIR, pid)
    os.makedirs(folder)
    name = f"photo.{_EXT[photo.content_type]}"
    with open(os.path.join(folder, name), "wb") as f:
        f.write(data)
    now = _now()
    project = {"id": pid, "client": _clean(client, 120) or "New client", "phone": _clean(phone, 40),
               "notes": (notes or "")[:2000], "photo": name, "has_mask": False, "created": now,
               "updated": now, "options": {}, "versions": [], "picked": None}
    _write(project)
    return _public(project)


@router.get("/{pid}")
def get_project(pid: str):
    return _public(_read(pid))


@router.patch("/{pid}")
def update_project(pid: str, changes: dict[str, Any] = Body(...)):
    """Change client, phone, notes, or the picked version (``picked``: version number or null)."""
    with _lock:
        p = _read(pid)
        if "client" in changes:
            p["client"] = _clean(str(changes["client"]), 120) or "New client"
        if "phone" in changes:
            p["phone"] = _clean(str(changes["phone"]), 40)
        if "notes" in changes:
            p["notes"] = str(changes["notes"])[:2000]
        if "picked" in changes:
            n = changes["picked"]
            if n is not None and not any(v["n"] == n for v in p["versions"]):
                raise HTTPException(status_code=400, detail="No such version.")
            p["picked"] = n
        p["updated"] = _now()
        _write(p)
    return _public(p)


@router.delete("/{pid}/versions/{n}")
def delete_version(pid: str, n: int):
    with _lock:
        p = _read(pid)
        v = next((v for v in p["versions"] if v["n"] == n), None)
        if v is None:
            raise HTTPException(status_code=404, detail="No such version.")
        p["versions"].remove(v)
        if p.get("picked") == n:
            p["picked"] = None
        try:
            os.remove(os.path.join(_dir(pid), v["file"]))
        except OSError:
            pass
        p["updated"] = _now()
        _write(p)
    return _public(p)


@router.get("/{pid}/files/{name}")
def project_file(pid: str, name: str):
    if not _FILE.match(name):
        raise HTTPException(status_code=404, detail="File not found.")
    path = os.path.join(_dir(pid), name)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(path, headers={"Cache-Control": "no-cache"})
