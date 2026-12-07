"""Logins for Static Trace: companies, their salespeople, and sessions.

Each cabinet company is one account with its own clients; each salesperson
logs in with an email and password. Accounts live in
``<VISUALIZE_DATA_DIR>/accounts.json`` (default backend/data, not in git) and
are managed with ``python backend/visualize_admin.py``.

Login is ON unless the server is started with ``VIZ_AUTH=off`` (only for
running on your own PC). What it covers depends on how main.py runs:

* On the office network (as it is): the login covers the visualizer's pages and
  API; the tablets' quotes, the Studio and the clients' quote pages work as they
  do without it.
* Online (``STATIC_TRACE_LOGIN=everything``, as deploy/ starts it): every page
  needs a login, and each company sees only its own clients, quotes and prices.

Either way the login page, the client links (/c, /share) and /health are open.

    VIZ_AUTH=off            no login (local use only; never put this online)
    STATIC_TRACE_LOGIN=everything
                            main.py: the login covers everything, not just the
                            visualizer, and each company sees only its own quotes
                            and price list (for putting the whole system online)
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
from datetime import datetime, timedelta, timezone
from urllib.parse import quote as url_quote
from typing import Any, Callable

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

DATA_DIR = os.environ.get("VISUALIZE_DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
ACCOUNTS = os.path.join(DATA_DIR, "accounts.json")
SECRET_FILE = os.path.join(DATA_DIR, "session.key")
COOKIE = "viz_session"
SESSION_DAYS = 30
LOCAL_COMPANY = "local"  # owner of projects made with login off
_lock = threading.Lock()

# Paths anyone may open. Everything else that the login covers needs a session.
_OPEN = re.compile(r"/(health|visualize/login\.html|visualize/view\.html|visualize/join\.html|visualize/i18n\.js"
                   r"|api/visualize/auth/(login|logout|me|invite|join|handoff(/[A-Za-z0-9_-]{20,64})?)"
                   r"|api/visualize/share/.*)")

# With the login on everything: the main address (main.py shows a visitor the
# landing page there, and a logged-in user the front page) and the landing page's
# files, what a client opens from their link (and the static proposal page that
# shows it), a tablet's first set-up, the app's download, and the sales app's name
# and icons (a phone adding it to the home screen fetches them without the login).
_OPEN_EVERYWHERE = re.compile(r"/(landing/(assets/[A-Za-z0-9._-]+|og\.jpg)"
                              r"|c/[A-Za-z0-9_-]{16,64}|api/client/[A-Za-z0-9_-]{16,64}(/[a-z0-9/-]*)?"
                              r"|portal(/.*)?|setup(/[A-Za-z0-9._-]*)?|download/apk|favicon\.ico"
                              r"|sales/(manifest\.json|favicon\.png|icons/Icon-[a-z0-9-]+\.png))?")

router = APIRouter(prefix="/auth")


def auth_on() -> bool:
    return os.environ.get("VIZ_AUTH", "on").lower() not in {"off", "0", "false", "no"}


def login_everywhere() -> bool:
    """STATIC_TRACE_LOGIN=everything: the office server's login covers the Studio, the
    sales app, the quotes and the price list too, and each company sees only its own.
    Without it, only the visualizer: the tablets on the office network work as before."""
    return auth_on() and os.environ.get("STATIC_TRACE_LOGIN", "").strip().lower() == "everything"


def home_company() -> str:
    """The company of the server's owner. Quotes made before there were logins are its."""
    owners = sorted(u["company"] for u in load()["users"].values() if u.get("owner"))
    return owners[0] if owners else LOCAL_COMPANY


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
            f.flush()
            os.fsync(f.fileno())  # or a power cut can leave an empty file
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


# ─── Trials: a company trying it out for a while ─────────────────────────────
# "trial": {"days": 14, "pictures": 20, "ends": "YYYY-MM-DD"} on the company. The
# days start when its first person joins; after the last day its logins stop and
# no picture is made. Its pictures are counted over the whole trial, not by month.
MALAYSIA = timezone(timedelta(hours=8))


def today() -> str:
    return datetime.now(MALAYSIA).strftime("%Y-%m-%d")


def day_after(date: str, days: int) -> str:
    return (datetime.strptime(date, "%Y-%m-%d") + timedelta(days=days)).strftime("%Y-%m-%d")


def nice_date(date: str) -> str:
    return datetime.strptime(date, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")


def trial_over(company: dict[str, Any]) -> bool:
    ends = (company.get("trial") or {}).get("ends")
    return bool(ends) and today() > ends


def trial_used(company: dict[str, Any]) -> int:
    return sum((company.get("usage") or {}).values())


def trial_info(company: dict[str, Any]) -> dict[str, Any] | None:
    trial = company.get("trial")
    if not trial:
        return None
    used = trial_used(company)
    return {"days": trial.get("days"), "ends": trial.get("ends"), "pictures": trial["pictures"], "used": used,
            "left": max(0, trial["pictures"] - used), "over": trial_over(company)}


def reserve_picture(company: str, engine: str, owner: bool = False) -> str | None:
    """Count a picture before it is made, or refuse it when the month's pictures
    are used up. Counting first, under the lock, means pictures started at the
    same moment can't go past the limit together. Returns the month it was
    counted in, for give_back, or None when nothing is counted. The owner of the
    server is counted but never refused."""
    if not auth_on():
        return None
    with _lock:
        data = load()
        c = data["companies"].get(company)
        quota = (c or {}).get("quota")
        trial = (c or {}).get("trial")
        if trial and not owner:
            if trial_over(c):
                raise HTTPException(status_code=403, detail="This trial has ended.")
            if trial_used(c) >= trial["pictures"]:
                raise HTTPException(status_code=429, detail=f"This trial's {trial['pictures']} pictures are used up. "
                                                            "Ask the person who invited you for more.")
        if costs_money(engine) and not quota and not owner:
            raise HTTPException(status_code=403, detail="Paid pictures need a monthly limit first. "
                                                        "Ask the owner of this server to set one.")
        if c is None:
            return None
        usage, this_month = c.setdefault("usage", {}), month()
        if quota and usage.get(this_month, 0) >= quota and not owner:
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
    if company.get("disabled") or trial_over(company):
        return None
    return {"email": email, "name": user.get("name", ""), "company": user["company"],
            "company_name": company.get("name", user["company"]), "role": user.get("role", "sales"),
            "owner": bool(user.get("owner"))}  # of this server: sees what everyone spends, sets the limits


def session_of(request: Request) -> str | None:
    """The session: the browser's cookie, or the token the sales app keeps and sends
    as "Authorization: Bearer <token>" (an app on a tablet has no cookies)."""
    cookie = request.cookies.get(COOKIE)
    if cookie:
        return cookie
    auth = request.headers.get("authorization", "")
    return auth[7:].strip() if auth[:7].lower() == "bearer " else None


def current_user(request: Request) -> dict[str, Any]:
    """The user for this request. With login off, a stand-in for the local company."""
    if not auth_on():
        return {"email": "", "name": "", "company": LOCAL_COMPANY, "company_name": "", "role": "admin", "owner": True}
    user = getattr(request.state, "user", None) or read_session(session_of(request))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


def _is_visualizer(path: str) -> bool:
    return path in ("/visualize", "/api/visualize") or path.startswith(("/visualize/", "/api/visualize/"))


async def gate(request: Request, call_next):
    """Middleware for the office server (main.py). Normally the login covers the
    visualizer, and the tablets' quotes, the Studio and the clients' quote pages work
    as before. With STATIC_TRACE_LOGIN=everything it covers everything but a client's
    own links, a tablet's set-up and the app download."""
    path = request.scope["path"]
    if login_everywhere():
        if _OPEN_EVERYWHERE.fullmatch(path):
            return await call_next(request)
    elif not _is_visualizer(path):
        return await call_next(request)
    return await gate_everything(request, call_next)


def _login_page(request: Request) -> str:
    """The login page, coming back here afterwards."""
    query = request.scope.get("query_string", b"").decode("latin-1")
    here = request.scope["path"] + (f"?{query}" if query else "")
    return "/visualize/login.html?next=" + url_quote(here, safe="")


async def gate_everything(request: Request, call_next):
    """The login itself: with login on, only logged-in users get past the open
    paths. (gate decides, per path, whether it applies.)"""
    # The path the app routes by. Not request.url.path: older Starlette rebuilds
    # that from the Host header, so a made-up Host could pass for an open page
    # (CVE-2026-48710).
    path = request.scope["path"]
    if auth_on() and not _OPEN.fullmatch(path):
        user = read_session(session_of(request))
        if not user:
            if path.startswith("/api/") or request.method != "GET":
                return JSONResponse({"detail": "Please log in."}, status_code=401)
            return RedirectResponse(url=_login_page(request))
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
    data = load()
    user = data["users"].get(email)
    if not user or user.get("disabled") or not check_password(password, user["password"]):
        _fails.setdefault(key, []).append(time.time())
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    _fails.pop(key, None)
    company = data["companies"].get(user["company"]) or {}
    if trial_over(company):
        raise HTTPException(status_code=403, detail=f"This trial ended on {nice_date(company['trial']['ends'])}. "
                                                    "Ask the person who invited you to extend it.")
    if company.get("disabled"):
        raise HTTPException(status_code=403, detail="This company's logins are switched off.")
    return _logged_in(email, user, app=body.get("app") is True)


def _logged_in(email: str, user: dict[str, Any], app: bool = False) -> JSONResponse:
    """Logged in: the session as a cookie, and for the sales app ({"app": true}) also
    in the answer, for it to keep and send back as a token."""
    session = make_session(email, user["password"][-12:])
    # "everywhere": the login covers the whole system, so the pages go to its front page after.
    resp = JSONResponse({"ok": True, "everywhere": login_everywhere(),
                         **({"session": session, "days": SESSION_DAYS} if app else {})})
    _set_session_cookie(resp, session)
    return resp


def _set_session_cookie(resp: Response, session: str) -> None:
    resp.set_cookie(COOKIE, session, max_age=SESSION_DAYS * 86400,
                    httponly=True, samesite="lax", path="/",
                    secure=os.environ.get("VIZ_SECURE_COOKIE", "") == "1")


@router.post("/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


@router.get("/me")
def me(request: Request):
    if not auth_on():
        return {"auth": False, "owner": True}
    user = read_session(session_of(request))
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    c = load()["companies"].get(user["company"]) or {}
    # "everywhere": the login covers the sales app too, so the browser version shows Log out.
    return {"auth": True, "everywhere": login_everywhere(), **user, "quota": c.get("quota"),
            "used": (c.get("usage") or {}).get(month(), 0),
            "sales_engine": sales_engine(user["company"]), "engines": allowed_engines(user["company"]),
            "trial": trial_info(c)}


# ─── Invite links: a person chooses their own password ───────────────────────
# The link holds a random token; only its hash is saved. It works once, for
# INVITE_DAYS, and makes the login the owner of the server asked for (or, from a
# company's admin, a salesperson of that company). Nobody gets a password by email.
INVITE_DAYS = 7
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}")


def clean_email(value: Any) -> str:
    email = str(value or "").strip().lower()
    if not EMAIL.fullmatch(email):
        raise HTTPException(status_code=400, detail="That email doesn't look right.")
    return email


def _invite_key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def make_invite(data: dict[str, Any], company: str, email: str, name: str, role: str, made_by: str) -> str:
    """Adds an invite to the accounts (save them after) and returns the link."""
    if email in data["users"]:
        raise HTTPException(status_code=409, detail="That email has a login already.")
    now = time.time()
    invites = {k: v for k, v in (data.get("invites") or {}).items() if v["expires"] > now}
    token = secrets.token_urlsafe(32)
    invites[_invite_key(token)] = {"company": company, "email": email, "name": name[:60], "role": role,
                                   "expires": int(now) + INVITE_DAYS * 86400, "made_by": made_by, "created": _now()}
    data["invites"] = invites
    return f"/visualize/join.html?t={token}"


def _open_invite(data: dict[str, Any], token: str, request: Request) -> dict[str, Any]:
    key = f"{request.client.host if request.client else ''}|invite"
    if _too_many(key):
        raise HTTPException(status_code=429, detail="Too many tries. Wait 15 minutes and try again.")
    inv = (data.get("invites") or {}).get(_invite_key(str(token or "")))
    company = data["companies"].get((inv or {}).get("company")) or {}
    if not inv or inv["expires"] < time.time() or not company or company.get("disabled") or trial_over(company):
        _fails.setdefault(key, []).append(time.time())
        raise HTTPException(status_code=404, detail="This link has expired or was used already. Ask for a new one.")
    return inv


@router.get("/invite")
def invite_info(request: Request, t: str = ""):
    """What an invite link is for, for the join page."""
    data = load()
    inv = _open_invite(data, t, request)
    company = data["companies"][inv["company"]]
    return {"company": company.get("name", inv["company"]), "email": inv["email"], "name": inv["name"],
            "role": inv["role"], "trial": trial_info(company)}


@router.post("/join")
def join(request: Request, body: dict[str, Any] = Body(...)):
    """Use an invite link: choose a password, and you're logged in."""
    password = str(body.get("password") or "")
    if len(password) < 10:
        raise HTTPException(status_code=400, detail="The password needs at least 10 characters.")
    hashed = hash_password(password)  # slow on purpose: before the lock
    with _lock:
        data = load()
        inv = _open_invite(data, body.get("t"), request)
        if inv["email"] in data["users"]:
            raise HTTPException(status_code=409, detail="That email has a login already. Log in instead.")
        company = data["companies"][inv["company"]]
        trial = company.get("trial")
        if trial and not trial.get("ends"):  # the trial's days start now
            trial["ends"] = day_after(today(), int(trial["days"]) - 1)
        user = {"company": inv["company"], "name": inv["name"], "role": "admin" if inv["role"] == "admin" else "sales",
                "password": hashed, "created": _now(), "invited_by": inv["made_by"]}
        data["users"][inv["email"]] = user
        del data["invites"][_invite_key(str(body.get("t")))]
        save(data)
    return _logged_in(inv["email"], user)


@router.post("/invite-sales")
def invite_salesperson(request: Request, body: dict[str, Any] = Body(...)):
    """A company's admin invites a salesperson of their own company."""
    user = current_user(request)
    if not auth_on() or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only the company's admin can invite people.")
    email = clean_email(body.get("email"))
    name = " ".join(str(body.get("name") or "").split())[:60]
    with _lock:
        data = load()
        open_ones = [v for v in (data.get("invites") or {}).values() if v["company"] == user["company"] and v["expires"] > time.time()]
        if len(open_ones) >= 20:
            raise HTTPException(status_code=429, detail="20 links are waiting to be used already.")
        link = make_invite(data, user["company"], email, name, "sales", user["email"])
        save(data)
    return {"link": link, "days": INVITE_DAYS}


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


# ─── A company's details: on its quotes and its clients' pages ───────────────
# Typed once by the company's admin (the visualizer's "Your company on quotes"):
# the quote PDF and the client's link show them, so a client sees who the quote
# is from and how to reach them. Nothing here is a promise the system makes up.

DETAIL_FIELDS = {"address": 300, "phone": 40, "email": 120, "website": 120, "reg_no": 60, "sst_no": 60, "terms": 1500}
MULTILINE = {"address", "terms"}


def company_details(company_id: str) -> dict[str, Any]:
    """The company's name and the details its admin typed (empty when not typed)."""
    company = load()["companies"].get(company_id) or {}
    typed = company.get("details") or {}
    out: dict[str, Any] = {"name": company.get("name") or "", **{k: str(typed.get(k) or "") for k in DETAIL_FIELDS}}
    days = typed.get("valid_days")
    out["valid_days"] = days if isinstance(days, int) and 1 <= days <= 365 else None
    return out


def user_name(email: str) -> str:
    """A login's name as typed by whoever made it (the email when there is none)."""
    if not email:
        return ""
    return (load()["users"].get(email) or {}).get("name") or email


def _clean_detail(key: str, value: Any) -> str:
    text = str(value or "")
    if key in MULTILINE:
        lines = [" ".join(line.split()) for line in text.replace("\r", "").split("\n")]
        text = "\n".join(lines).strip()
        while "\n\n\n" in text:
            text = text.replace("\n\n\n", "\n\n")
    else:
        text = " ".join(text.split())
    if len(text) > DETAIL_FIELDS[key]:
        raise HTTPException(status_code=400, detail=f"That is too long: at most {DETAIL_FIELDS[key]} characters.")
    if key == "email" and text and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        raise HTTPException(status_code=400, detail="That email doesn't look right.")
    return text


@router.get("/company")
def get_company(request: Request):
    user = current_user(request)
    return {**company_details(user["company"]), "can_edit": user.get("role") == "admin"}


@router.put("/company")
def set_company(request: Request, body: dict[str, Any] = Body(...)):
    """The company's admin types the details its quotes and client pages show."""
    user = current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only the company's admin can change these.")
    typed = {k: _clean_detail(k, body.get(k)) for k in DETAIL_FIELDS}
    days = body.get("valid_days")
    if days in (None, "", 0):
        typed_days = None
    else:
        try:
            typed_days = int(days)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Valid for: a number of days.") from None
        if not 1 <= typed_days <= 365:
            raise HTTPException(status_code=400, detail="Valid for: between 1 and 365 days.")
    name = " ".join(str(body.get("name") or "").split())[:80]
    with _lock:
        data = load()
        company = data["companies"].setdefault(user["company"], {"name": user["company"]})
        if name:
            company["name"] = name
        company["details"] = {**typed, "valid_days": typed_days}
        save(data)
    return {**company_details(user["company"]), "can_edit": True}


# ─── From the sales app to the browser, without a second login ───────────────
# The app on a tablet keeps its own login, which the tablet's browser doesn't have.
# To open a page there (a client's AI pictures), it asks for a code that works once,
# for a minute; the browser opens it, gets its own login and goes to the page.

HANDOFF_SECONDS = 60
_handoffs: dict[str, tuple[str, float]] = {}  # the code's hash -> (email, until when)
_SAFE_NEXT = re.compile(r"/(?![/\\])[^\s\\\x00-\x1f]*")


def _code_key(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


@router.post("/handoff")
def make_handoff(request: Request):
    user = read_session(session_of(request)) if auth_on() else None
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    code = secrets.token_urlsafe(24)
    now = time.time()
    with _lock:
        for key in [k for k, (_, until) in _handoffs.items() if until < now]:
            del _handoffs[key]
        _handoffs[_code_key(code)] = (user["email"], now + HANDOFF_SECONDS)
    return {"code": code, "seconds": HANDOFF_SECONDS}


@router.get("/handoff/{code}")
def use_handoff(code: str, next: str = "/"):
    with _lock:
        email, until = _handoffs.pop(_code_key(code), ("", 0.0))
    goto = next if _SAFE_NEXT.fullmatch(next or "") else "/"
    user = load()["users"].get(email) if email and until >= time.time() else None
    if not user or not read_session(make_session(email, user["password"][-12:])):
        # Used, too old, or the login was stopped meanwhile: the normal login, then the page.
        return RedirectResponse(url="/visualize/login.html?next=" + url_quote(goto, safe=""), status_code=303)
    resp = RedirectResponse(url=goto, status_code=303)
    _set_session_cookie(resp, make_session(email, user["password"][-12:]))
    return resp
