"""Logins for the online visualizer: companies, their salespeople, and sessions.

Each cabinet company is one account with its own clients; each salesperson
logs in with an email and password. Accounts live in
``<VISUALIZE_DATA_DIR>/accounts.json`` (default backend/data, not in git) and
are managed with ``python backend/visualize_admin.py``.

Login is ON unless the server is started with ``VIZ_AUTH=off`` (only for
running on your own PC). What it covers depends on which server runs:

* ``main.py``, the office server, has the tablets' quotes, the Studio and the
  clients' quote pages beside the visualizer. There the login covers the
  visualizer's pages and API, and the rest works as it does without it.
* ``visualize_app.py``, the one to put online, has the visualizer only. There
  every page needs a login.

Either way the login page, the client view links (/share) and /health are open.

    VIZ_AUTH=off            no login (local use only; never put this online)
    VIZ_SECURE_COOKIE=1     send the session cookie over HTTPS only (set this online)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

DATA_DIR = os.environ.get("VISUALIZE_DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
ACCOUNTS = os.path.join(DATA_DIR, "accounts.json")
SECRET_FILE = os.path.join(DATA_DIR, "session.key")
COOKIE = "viz_session"
SESSION_DAYS = 30
LOCAL_COMPANY = "local"  # owner of projects made with login off
_lock = threading.Lock()

# Paths anyone may open. Everything else that the login covers needs a session.
_OPEN = re.compile(r"/(health|visualize/login\.html|visualize/view\.html|api/visualize/auth/(login|logout|me)"
                   r"|api/visualize/share/.*)")

router = APIRouter(prefix="/auth")


def auth_on() -> bool:
    return os.environ.get("VIZ_AUTH", "on").lower() not in {"off", "0", "false", "no"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ─── The small JSON files ────────────────────────────────────────────────────
# Windows won't replace a file while something has it open, nor open one that is
# being replaced: with people's requests reading, one save in twenty failed. So here
# they take turns, and another program (a virus scanner, visualize_admin.py) is
# waited for.
_file = threading.Lock()


def patient(do: Callable[[], Any]) -> Any:
    for wait in (0.01, 0.02, 0.05, 0.1, 0.2, 0.4):
        try:
            return do()
        except PermissionError:
            time.sleep(wait)
    return do()


def read_json(path: str) -> Any:
    def read() -> Any:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    with _file:
        return patient(read)


def write_json(path: str, data: Any) -> None:
    def write() -> None:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(path + ".tmp", path)
    with _file:
        patient(write)


# ─── Accounts file ───────────────────────────────────────────────────────────

def load() -> dict[str, Any]:
    try:
        return read_json(ACCOUNTS)
    except FileNotFoundError:
        return {"companies": {}, "users": {}}


def save(data: dict[str, Any]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    write_json(ACCOUNTS, data)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def check_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=2 ** 14, r=8, p=1)
        return hmac.compare_digest(got, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


# ─── Usage (pictures per company per month, for the monthly quota) ──────────

def month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def reserve_picture(company: str, engine: str) -> str | None:
    """Count a picture before it is made, or refuse it when the month's pictures
    are used up. Counting first, under the lock, means pictures started at the
    same moment can't go past the limit together. Returns the month it was
    counted in, for give_back, or None when nothing is counted."""
    if not auth_on():
        return None
    with _lock:
        data = load()
        c = data["companies"].get(company)
        quota = (c or {}).get("quota")
        if costs_money(engine) and not quota:
            raise HTTPException(status_code=403, detail="Paid pictures need a monthly limit first. "
                                                        "Ask the owner of this server to set one.")
        if c is None:
            return None
        usage, this_month = c.setdefault("usage", {}), month()
        if quota and usage.get(this_month, 0) >= quota:
            raise HTTPException(status_code=429, detail=f"This month's {quota} pictures are used up. "
                                                        "Ask your admin to add more.")
        usage[this_month] = usage.get(this_month, 0) + 1
        save(data)
    return this_month


def pictures_this_month(company: str) -> tuple[int, int | None]:
    """How many a company has made this month, and its limit (None: no limit)."""
    c = load()["companies"].get(company) or {}
    return (c.get("usage") or {}).get(month(), 0), c.get("quota")


def give_back(company: str, counted_in: str | None) -> None:
    """Undo reserve_picture for a picture that wasn't made."""
    if not counted_in:
        return
    with _lock:
        data = load()
        usage = (data["companies"].get(company) or {}).get("usage") or {}
        if usage.get(counted_in, 0) > 0:
            usage[counted_in] -= 1
            save(data)


# ─── Which picture engines a company may use ─────────────────────────────────
# The owner of this server pays for the paid engines, so only they switch one on
# for a company (viz-admin allow). The company's own admin then picks, among the
# engines their company may use, the one their salespeople get.
ENGINES = ("comfyui", "openai", "gemini")
PAID_ENGINE_KEYS = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}
DEFAULT_SALES_ENGINE = "comfyui"  # the free local GPU: nothing is charged until a paid one is switched on
NOT_SWITCHED_ON = "This engine isn't switched on for your company. Ask the owner of this server."


def costs_money(engine: str) -> bool:
    """Whether a picture on this engine is charged to the server's owner. Without
    its key a paid engine makes no real pictures (a demo, or "needs a key")."""
    key = PAID_ENGINE_KEYS.get(engine)
    return bool(key and os.environ.get(key))


def allowed_engines(company: str) -> list[str]:
    granted = (load()["companies"].get(company) or {}).get("engines") or []
    return [e for e in ENGINES if e in granted or not costs_money(e)]


def sales_engine(company: str) -> str:
    c = load()["companies"].get(company) or {}
    picked = c.get("sales_engine")
    return picked if picked in allowed_engines(company) else DEFAULT_SALES_ENGINE


def engine_for(request: Request, asked: str) -> str:
    """A company's admin uses the engine they pick, if their company may use it;
    salespeople always get their company's engine."""
    if not auth_on():
        return asked
    user = current_user(request)
    if user.get("role") != "admin":
        return sales_engine(user["company"])
    if asked not in allowed_engines(user["company"]):
        raise HTTPException(status_code=403, detail=NOT_SWITCHED_ON)
    return asked


# ─── Sessions: a signed cookie "<email>|<expires>|<password-stamp>|<sig>" ────

def _secret() -> bytes:
    with _lock:
        if not os.path.exists(SECRET_FILE):
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(SECRET_FILE, "wb") as f:
                f.write(secrets.token_bytes(32))
        with open(SECRET_FILE, "rb") as f:
            return f.read()


def _sign(text: str) -> str:
    return hmac.new(_secret(), text.encode(), hashlib.sha256).hexdigest()


def make_session(email: str, stamp: str) -> str:
    text = f"{email}|{int(time.time()) + SESSION_DAYS * 86400}|{stamp}"
    return base64.urlsafe_b64encode(f"{text}|{_sign(text)}".encode()).decode()


def read_session(token: str | None) -> dict[str, Any] | None:
    """The logged-in user (email, name, company, company_name, role), or None."""
    if not token:
        return None
    try:
        email, expires, stamp, sig = base64.urlsafe_b64decode(token.encode()).decode().split("|")
    except (ValueError, UnicodeDecodeError):
        return None
    good = _sign(f"{email}|{expires}|{stamp}")
    # As bytes: compare_digest refuses text that isn't plain ASCII, such as a damaged cookie.
    if not hmac.compare_digest(sig.encode(), good.encode()) or int(expires) < time.time():
        return None
    data = load()
    user = data["users"].get(email)
    # Changing the password or disabling the user ends their old sessions.
    if not user or user.get("disabled") or user["password"][-12:] != stamp:
        return None
    company = data["companies"].get(user["company"]) or {}
    if company.get("disabled"):
        return None
    return {"email": email, "name": user.get("name", ""), "company": user["company"],
            "company_name": company.get("name", user["company"]), "role": user.get("role", "sales"),
            "owner": bool(user.get("owner"))}  # of this server: sees what everyone spends, sets the limits


def current_user(request: Request) -> dict[str, Any]:
    """The user for this request. With login off, a stand-in for the local company."""
    if not auth_on():
        return {"email": "", "name": "", "company": LOCAL_COMPANY, "company_name": "", "role": "admin", "owner": True}
    user = getattr(request.state, "user", None) or read_session(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


def _is_visualizer(path: str) -> bool:
    return path in ("/visualize", "/api/visualize") or path.startswith(("/visualize/", "/api/visualize/"))


async def gate(request: Request, call_next):
    """Middleware for the office server (main.py): the login covers the
    visualizer. The tablets' quotes, the Studio and the clients' quote pages
    have no login of their own and keep working."""
    if not _is_visualizer(request.scope["path"]):
        return await call_next(request)
    return await gate_everything(request, call_next)


async def gate_everything(request: Request, call_next):
    """Middleware for the online server (visualize_app.py): with login on, only
    logged-in users get past the open paths."""
    # The path the app routes by. Not request.url.path: older Starlette rebuilds
    # that from the Host header, so a made-up Host could pass for an open page
    # (CVE-2026-48710).
    path = request.scope["path"]
    if auth_on() and not _OPEN.fullmatch(path):
        user = read_session(request.cookies.get(COOKIE))
        if not user:
            if path.startswith("/api/") or request.method != "GET":
                return JSONResponse({"detail": "Please log in."}, status_code=401)
            return RedirectResponse(url="/visualize/login.html")
        request.state.user = user
    return await call_next(request)


# ─── Login routes ────────────────────────────────────────────────────────────

_fails: dict[str, list[float]] = {}


def _too_many(key: str) -> bool:
    now = time.time()
    recent = [t for t in _fails.get(key, []) if now - t < 900]
    _fails[key] = recent
    return len(recent) >= 8


@router.post("/login")
def login(request: Request, body: dict[str, Any] = Body(...)):
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    key = f"{request.client.host if request.client else ''}|{email}"
    if _too_many(key):
        raise HTTPException(status_code=429, detail="Too many tries. Wait 15 minutes and try again.")
    user = load()["users"].get(email)
    if not user or user.get("disabled") or not check_password(password, user["password"]):
        _fails.setdefault(key, []).append(time.time())
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    _fails.pop(key, None)
    resp = JSONResponse({"ok": True})
    resp.set_cookie(COOKIE, make_session(email, user["password"][-12:]), max_age=SESSION_DAYS * 86400,
                    httponly=True, samesite="lax", path="/",
                    secure=os.environ.get("VIZ_SECURE_COOKIE", "") == "1")
    return resp


@router.post("/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


@router.get("/me")
def me(request: Request):
    if not auth_on():
        return {"auth": False, "owner": True}
    user = read_session(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    c = load()["companies"].get(user["company"]) or {}
    return {"auth": True, **user, "quota": c.get("quota"), "used": (c.get("usage") or {}).get(month(), 0),
            "sales_engine": sales_engine(user["company"]), "engines": allowed_engines(user["company"])}


@router.put("/sales-engine")
def set_sales_engine(request: Request, body: dict[str, Any] = Body(...)):
    """The owner (admin) picks the engine their salespeople's pictures are made with."""
    if not auth_on():
        raise HTTPException(status_code=400, detail="Turn logins on first; without logins there are no salespeople.")
    user = current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only the company's admin can change this.")
    engine = body.get("engine")
    if engine not in ENGINES:
        raise HTTPException(status_code=400, detail=f"Engine must be one of {', '.join(ENGINES)}.")
    if engine not in allowed_engines(user["company"]):
        raise HTTPException(status_code=403, detail=NOT_SWITCHED_ON)
    with _lock:
        data = load()
        data["companies"].setdefault(user["company"], {"name": user["company"]})["sales_engine"] = engine
        save(data)
    return {"sales_engine": engine}
