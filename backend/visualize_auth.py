"""Logins for the online visualizer: companies, their salespeople, and sessions.

Each cabinet company is one account with its own clients; each salesperson
logs in with an email and password. Accounts live in
``<VISUALIZE_DATA_DIR>/accounts.json`` (default backend/data, not in git) and
are managed with ``python backend/visualize_admin.py``.

Login is ON unless the server is started with ``VIZ_AUTH=off`` (only for
running on your own PC). When it is on, every page and API except the login
page, the client view links (/share) and /health needs a logged-in session.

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
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

DATA_DIR = os.environ.get("VISUALIZE_DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
ACCOUNTS = os.path.join(DATA_DIR, "accounts.json")
SECRET_FILE = os.path.join(DATA_DIR, "session.key")
COOKIE = "viz_session"
SESSION_DAYS = 30
LOCAL_COMPANY = "local"  # owner of projects made with login off
_lock = threading.Lock()

# Paths anyone may open. Everything else needs a session when login is on.
_OPEN = re.compile(r"^/(health|visualize/login\.html|visualize/view\.html|api/visualize/auth/(login|logout|me)"
                   r"|api/visualize/share/.*)$")

router = APIRouter(prefix="/auth")


def auth_on() -> bool:
    return os.environ.get("VIZ_AUTH", "on").lower() not in {"off", "0", "false", "no"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ─── Accounts file ───────────────────────────────────────────────────────────

def load() -> dict[str, Any]:
    try:
        with open(ACCOUNTS, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"companies": {}, "users": {}}


def save(data: dict[str, Any]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = ACCOUNTS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, ACCOUNTS)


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


def check_quota(company: str) -> None:
    """Stop a render before it starts when the company used its monthly pictures."""
    if not auth_on():
        return
    c = load()["companies"].get(company) or {}
    quota = c.get("quota")
    if quota and (c.get("usage") or {}).get(month(), 0) >= quota:
        raise HTTPException(status_code=429, detail=f"This month's {quota} pictures are used up. "
                                                    "Ask your admin to add more.")


# ─── Which picture engine a company's salespeople use (the owner decides) ────
ENGINES = ("comfyui", "openai", "gemini")
DEFAULT_SALES_ENGINE = "comfyui"  # the free local GPU: nothing is charged until the owner picks a paid one


def sales_engine(company: str) -> str:
    c = load()["companies"].get(company) or {}
    return c.get("sales_engine") if c.get("sales_engine") in ENGINES else DEFAULT_SALES_ENGINE


def engine_for(request: Request, asked: str) -> str:
    """Owners use the engine they pick; salespeople always get their company's engine."""
    user = current_user(request)
    if user.get("role") == "admin":
        return asked
    return sales_engine(user["company"])


def count_picture(company: str) -> None:
    if not auth_on():
        return
    with _lock:
        data = load()
        c = data["companies"].get(company)
        if c is None:
            return
        usage = c.setdefault("usage", {})
        usage[month()] = usage.get(month(), 0) + 1
        save(data)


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
    if not hmac.compare_digest(sig, _sign(f"{email}|{expires}|{stamp}")) or int(expires) < time.time():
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
            "company_name": company.get("name", user["company"]), "role": user.get("role", "sales")}


def current_user(request: Request) -> dict[str, Any]:
    """The user for this request. With login off, a stand-in for the local company."""
    if not auth_on():
        return {"email": "", "name": "", "company": LOCAL_COMPANY, "company_name": "", "role": "admin"}
    user = getattr(request.state, "user", None) or read_session(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


async def gate(request: Request, call_next):
    """Middleware: with login on, only logged-in users get past the open paths."""
    path = request.url.path
    if auth_on() and not _OPEN.match(path):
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
        return {"auth": False}
    user = read_session(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    c = load()["companies"].get(user["company"]) or {}
    return {"auth": True, **user, "quota": c.get("quota"), "used": (c.get("usage") or {}).get(month(), 0),
            "sales_engine": sales_engine(user["company"])}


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
    with _lock:
        data = load()
        data["companies"].setdefault(user["company"], {"name": user["company"]})["sales_engine"] = engine
        save(data)
    return {"sales_engine": engine}
