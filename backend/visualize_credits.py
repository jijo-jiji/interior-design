"""What the paid picture engines cost, and the limits that keep the credit from running out.

The owner of the server buys credit at OpenAI or Google; everyone's pictures use
it. This keeps count of what is left and stops a picture *before* it is made when
it would go past a limit:

* credit left on the engine, down to a reserve the owner keeps for themselves;
* a day's spending, all companies together;
* pictures per person per day, one at a time, and three times as many tries (ones
  that fail aren't counted as pictures, but shouldn't go on all day either);
* a stop switch.

(A company's pictures per month are counted in visualize_auth.py.)

A picture's cost is held before it starts, so pictures started together can't pass
a limit between them, and replaced by the real cost once it is known. Until the
owner says how much credit an engine has, it makes no pictures: nothing is spent
by accident.

Everything is in ``<VISUALIZE_DATA_DIR>/credits.json``; every paid picture is also
a line in ``pictures.jsonl`` there, to check against OpenAI's or Google's own bill.
Amounts are in US dollars, as both charge; the page shows ringgit too.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request

try:
    from backend import visualize_auth as auth
except ImportError:  # run from inside backend/
    import visualize_auth as auth

MALAYSIA = timezone(timedelta(hours=8))  # a new day starts at midnight there
RM = 4.5  # ringgit per US dollar, to show amounts
QUALITIES = ("low", "medium", "high")
DEFAULTS: dict[str, Any] = {
    "stopped": False,
    "per_day_usd": 1.0,           # all companies together
    "per_person_per_day": 5,
    "quality": "medium",          # the best a paid picture is made at
    "reserve_usd": 0.25,          # credit left for the owner
}
# What a picture is taken to cost before it is made. OpenAI: a little above what
# gpt-image-2.6-sunburst really cost on 2026-12-02 (medium 0.051, high 0.059).
OPENAI_HOLD = {"low": 0.05, "medium": 0.06, "high": 0.075}
OPENAI_TOKENS = {"text": 5.0, "image": 8.0, "out": 30.0}  # US$ per million, the 2.5 and 2.6 models
# Gemini's list prices for a 1K and a 2K picture, plus a little for the photo sent.
GEMINI_PRICES = {"gemini-nano-banana-2.1": (0.0336, 0.0504), "gemini-3.1-flash-lite-image": (0.0336, 0.0336),
                 "gemini-3.1-flash-image": (0.067, 0.101), "gemini-3-pro-image": (0.134, 0.134)}
GEMINI_UNKNOWN = (0.15, 0.15)  # a model not listed here: held high
GEMINI_PHOTO = 0.001

TRIES = 3  # times the pictures per person per day, counting the ones that fail

_lock = threading.RLock()
_started: set[str] = set()  # data folders whose leftovers from an earlier run were settled
router = APIRouter(prefix="/owner")


class NoCredit(HTTPException):
    """The engine refused because the account has no credit left."""


def _path(name: str) -> str:
    return os.path.join(auth.DATA_DIR, name)


def today() -> str:
    return datetime.now(MALAYSIA).strftime("%Y-%m-%d")


def _load() -> dict[str, Any]:
    """The state. The first time after the server starts, pictures that were being
    made when it stopped are settled: they may have been charged."""
    data = _read()
    if auth.DATA_DIR not in _started:
        _started.add(auth.DATA_DIR)
        if data["held"]:
            for hid in list(data["held"]):
                settle(hid, None, "unfinished when the server stopped")
            data = _read()
    return data


def _read() -> dict[str, Any]:
    try:
        data = auth.read_json(_path("credits.json"))
    except FileNotFoundError:
        data = {}
    data["limits"] = {**DEFAULTS, **(data.get("limits") or {})}
    data.setdefault("engines", {})  # engine -> {"left": US$}
    data.setdefault("days", {})     # day -> {"usd": spent, "people": {email: pictures}, "tries": {email: tries}}
    data.setdefault("held", {})     # id -> {"engine", "usd", "who", "day"}: pictures being made
    return data


def _save(data: dict[str, Any]) -> None:
    os.makedirs(auth.DATA_DIR, exist_ok=True)
    for day in sorted(data["days"])[:-40]:  # enough to look back on
        del data["days"][day]
    auth.write_json(_path("credits.json"), data)


# ─── What a picture costs ────────────────────────────────────────────────────

def openai_cost(usage: Any) -> float | None:
    """US$ from the tokens OpenAI says it used; None when it doesn't say."""
    try:
        sent = usage["input_tokens_details"]
        out = float(usage["output_tokens"])
        usd = (float(sent.get("text_tokens") or 0) * OPENAI_TOKENS["text"] + float(sent.get("image_tokens") or 0) * OPENAI_TOKENS["image"]
               + out * OPENAI_TOKENS["out"]) / 1_000_000
    except (TypeError, KeyError, ValueError, AttributeError):
        return None
    return round(usd, 5) if 0 < usd < 5 else None


def gemini_cost(model: str, quality: str) -> float:
    small, big = GEMINI_PRICES.get(model, GEMINI_UNKNOWN)
    return round((big if quality == "high" else small) + GEMINI_PHOTO, 5)


def _hold_for(engine: str, quality: str) -> float:
    if engine == "openai":
        return OPENAI_HOLD.get(quality, OPENAI_HOLD["high"])
    return gemini_cost(os.environ.get("GEMINI_IMAGE_MODEL") or "gemini-nano-banana-2.1", quality)


# ─── Before and after a picture ──────────────────────────────────────────────

def allowed_quality(engine: str, asked: str) -> str:
    """A paid picture is made at most at the quality the owner allows."""
    if not auth.costs_money(engine):
        return asked
    with _lock:
        best = _load()["limits"]["quality"]
    return asked if QUALITIES.index(asked) <= QUALITIES.index(best) else best


def _no(status: int, text: str) -> HTTPException:
    return HTTPException(status_code=status, detail=text)


def _why_not(data: dict[str, Any], engine: str, usd: float, who: str) -> HTTPException | None:
    """Why this picture can't be made, or None."""
    limits = data["limits"]
    left = (data["engines"].get(engine) or {}).get("left")
    held = [h for h in data["held"].values()]
    day = data["days"].get(today()) or {}
    if limits["stopped"]:
        return _no(403, "AI pictures are paused by the owner of this server.")
    if left is None:
        return _no(403, "AI pictures aren't set up yet. Ask the owner of this server.")
    if any(h["who"] == who for h in held):
        return _no(429, "Wait for your picture to finish first.")
    mine = (day.get("people") or {}).get(who, 0)
    if limits["per_person_per_day"] and mine >= limits["per_person_per_day"]:
        return _no(429, f"You've made your {limits['per_person_per_day']} pictures for today. You can make more tomorrow.")
    if limits["per_person_per_day"] and (day.get("tries") or {}).get(who, 0) >= TRIES * limits["per_person_per_day"]:
        return _no(429, "Too many tries failed today. Ask the owner of this server, or try again tomorrow.")
    if left - sum(h["usd"] for h in held if h["engine"] == engine) - usd < limits["reserve_usd"]:
        return _no(403, "The AI credit is almost used up. Ask the owner of this server to top up.")
    if limits["per_day_usd"] and day.get("usd", 0) + sum(h["usd"] for h in held) + usd > limits["per_day_usd"]:
        return _no(429, "Today's AI budget is used up. You can make more tomorrow.")
    return None


def hold(engine: str, quality: str, who: str, company: str) -> str | None:
    """Set the cost of a paid picture aside before it is made, or refuse it.
    Returns an id for settle or release; None when nothing is charged."""
    if not auth.costs_money(engine):
        return None
    usd = _hold_for(engine, quality)
    with _lock:
        data = _load()
        refused = _why_not(data, engine, usd, who)
        if refused:
            raise refused
        hid = uuid.uuid4().hex
        data["held"][hid] = {"engine": engine, "usd": usd, "who": who, "company": company, "quality": quality, "day": today()}
        day = data["days"].setdefault(today(), {})
        for count in ("people", "tries"):
            counted = day.setdefault(count, {})
            counted[who] = counted.get(who, 0) + 1
        _save(data)
    return hid


def settle(hid: str | None, usd: float | None, model: str = "") -> None:
    """The picture was made (or may have been): take its real cost from the credit,
    or what was held for it when the cost isn't known."""
    if not hid:
        return
    with _lock:
        data = _load()
        h = data["held"].pop(hid, None)
        if h is None:
            return
        cost = round(h["usd"] if usd is None else usd, 5)
        day = data["days"].setdefault(h["day"], {})
        day["usd"] = round(day.get("usd", 0) + cost, 5)
        engine = data["engines"].setdefault(h["engine"], {"left": 0})
        engine["left"] = round((engine.get("left") or 0) - cost, 5)
        _save(data)
        line = {"at": datetime.now(MALAYSIA).isoformat(timespec="seconds"), "engine": h["engine"], "model": model, "quality": h["quality"],
                "company": h["company"], "who": h["who"], "usd": cost, "cost": "held, not known" if usd is None else "known"}

        def write() -> None:
            with open(_path("pictures.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
        try:
            auth.patient(write)
        except OSError as exc:  # someone has it open; what counts is saved above
            print(f"[visualize] a picture is missing from pictures.jsonl: {line} {exc!r}")


def release(hid: str | None) -> None:
    """The picture wasn't made and nothing was charged."""
    if not hid:
        return
    with _lock:
        data = _load()
        h = data["held"].pop(hid, None)
        if h is None:
            return
        people = (data["days"].get(h["day"]) or {}).get("people") or {}
        if people.get(h["who"], 0) > 0:
            people[h["who"]] -= 1
        _save(data)


def out_of_credit(engine: str) -> None:
    """The engine itself says there is no credit: believe it, and stop asking."""
    with _lock:
        data = _load()
        data["engines"].setdefault(engine, {})["left"] = 0
        _save(data)


def for_user(user: dict[str, Any], engine: str) -> dict[str, Any]:
    """What this person may still make, for the page."""
    if not auth.costs_money(engine):
        return {"paid": False}
    with _lock:
        data = _load()
        limits = data["limits"]
        mine = ((data["days"].get(today()) or {}).get("people") or {}).get(user["email"], 0)
        others = {**data, "held": {k: h for k, h in data["held"].items() if h["who"] != user["email"]}}  # not "wait for yours"
        why = _why_not(others, engine, _hold_for(engine, "low"), user["email"])
    per_day = limits["per_person_per_day"]
    return {"paid": True, "quality": limits["quality"], "per_day": per_day or None,
            "left_today": max(0, per_day - mine) if per_day else None, "off": why.detail if why else None}


# ─── The owner's page ────────────────────────────────────────────────────────

def _owner(request: Request) -> dict[str, Any]:
    user = auth.current_user(request)
    if not user.get("owner"):
        raise HTTPException(status_code=403, detail="Only the owner of this server can see this.")
    return user


def _history() -> list[dict[str, Any]]:
    try:
        with open(_path("pictures.jsonl"), encoding="utf-8") as f:
            lines = f.readlines()[-5000:]
    except FileNotFoundError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _summary() -> dict[str, Any]:
    with _lock:
        data, accounts = _load(), auth.load()
    this_month = datetime.now(MALAYSIA).strftime("%Y-%m")
    rows = [r for r in _history() if str(r.get("at", "")).startswith(this_month)]
    spent: dict[str, dict[str, float]] = {}
    for r in rows:
        for key in (f"engine:{r.get('engine')}", f"company:{r.get('company')}"):
            s = spent.setdefault(key, {"usd": 0.0, "pictures": 0})
            s["usd"] = round(s["usd"] + float(r.get("usd") or 0), 5)
            s["pictures"] += 1
    nothing = {"usd": 0.0, "pictures": 0}
    day = data["days"].get(today()) or {}
    return {
        "rm": RM, "limits": data["limits"], "month": this_month,
        "today": {"usd": round(day.get("usd", 0), 5), "pictures": sum((day.get("people") or {}).values())},
        "being_made": len(data["held"]),
        "engines": [{"engine": e, "key": auth.costs_money(e), "left": (data["engines"].get(e) or {}).get("left"),
                     "about": _hold_for(e, data["limits"]["quality"]), **spent.get(f"engine:{e}", nothing)} for e in auth.PAID_ENGINE_KEYS],
        "companies": [{"id": cid, "name": c.get("name", cid), "quota": c.get("quota"), "engines": c.get("engines") or [],
                       "sales_engine": auth.sales_engine(cid), "used": (c.get("usage") or {}).get(auth.month(), 0),
                       **spent.get(f"company:{cid}", nothing)} for cid, c in accounts["companies"].items()],
    }


def _number(value: Any, low: float, high: float, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise HTTPException(status_code=400, detail=f"{what} must be between {low:g} and {high:g}.")
    return value


@router.get("/credits")
def credits(request: Request):
    _owner(request)
    return _summary()


@router.put("/limits")
def set_limits(request: Request, body: dict[str, Any] = Body(...)):
    _owner(request)
    new: dict[str, Any] = {}
    if "stopped" in body:
        new["stopped"] = body["stopped"] is True
    if "per_day_usd" in body:
        new["per_day_usd"] = _number(body["per_day_usd"], 0.01, 1000, "A day's spending in US$")
    if "reserve_usd" in body:
        new["reserve_usd"] = _number(body["reserve_usd"], 0, 1000, "The reserve in US$")
    if "per_person_per_day" in body:
        new["per_person_per_day"] = int(_number(body["per_person_per_day"], 1, 1000, "Pictures per person per day"))
    if "quality" in body:
        if body["quality"] not in QUALITIES:
            raise HTTPException(status_code=400, detail="Quality must be low, medium or high.")
        new["quality"] = body["quality"]
    with _lock:
        data = _load()
        data["limits"].update(new)
        _save(data)
    return _summary()


@router.put("/credit")
def set_credit(request: Request, body: dict[str, Any] = Body(...)):
    """How much credit an engine has now, as OpenAI's or Google's own page shows it."""
    _owner(request)
    engine = body.get("engine")
    if engine not in auth.PAID_ENGINE_KEYS:
        raise HTTPException(status_code=400, detail="Engine must be openai or gemini.")
    left = _number(body.get("left_usd"), 0, 5000, "Credit in US$")
    with _lock:
        data = _load()
        data["engines"].setdefault(engine, {})["left"] = round(left, 5)
        _save(data)
    return _summary()


@router.put("/company/{cid}")
def set_company(cid: str, request: Request, body: dict[str, Any] = Body(...)):
    """A company's pictures per month, and the paid engines it may use."""
    _owner(request)
    with auth._lock:
        accounts = auth.load()
        c = accounts["companies"].get(cid)
        if c is None:
            raise HTTPException(status_code=404, detail="No such company.")
        if "quota" in body:
            c["quota"] = int(_number(body["quota"], 0, 100000, "Pictures per month")) or None
        if "engines" in body:
            engines = body["engines"]
            if not isinstance(engines, list) or any(e not in auth.PAID_ENGINE_KEYS for e in engines):
                raise HTTPException(status_code=400, detail="Engines must be openai or gemini.")
            c["engines"] = [e for e in auth.PAID_ENGINE_KEYS if e in engines]
        if "sales_engine" in body:
            if body["sales_engine"] not in auth.ENGINES:
                raise HTTPException(status_code=400, detail=f"Engine must be one of {', '.join(auth.ENGINES)}.")
            c["sales_engine"] = body["sales_engine"]
        auth.save(accounts)
    return _summary()
