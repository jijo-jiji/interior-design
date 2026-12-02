"""The limits that keep the owner's AI credit from running out. The engines are
stand-ins here: nothing is sent and nothing is charged.

Run from the repo root:  python -m pytest backend/test_visualize_credits.py
"""

import asyncio
import base64
import io
import json
import os
import sys
import threading
import time

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("VIZ_AUTH", None)  # logins on, as on a real server

from backend import visualize as V, visualize_auth as A, visualize_credits as C, visualize_projects as P  # noqa: E402
from backend.testing_modes import Online  # noqa: E402

PASSWORD = "a-test-password"
HASH = A.hash_password(PASSWORD)


def _photo() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), "#b08040").save(buf, "JPEG")
    return buf.getvalue()


PICTURE = {"mode": "live", "model": "OpenAI · stand-in", "image": "data:image/jpeg;base64," + base64.b64encode(_photo()).decode()}


@pytest.fixture(autouse=True)
def scratch(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(A, "ACCOUNTS", str(tmp_path / "accounts.json"))
    monkeypatch.setattr(A, "SECRET_FILE", str(tmp_path / "session.key"))
    monkeypatch.setattr(A, "_fails", {})
    monkeypatch.setattr(P, "PROJECTS_DIR", str(tmp_path / "visualizer"))
    # Starting the server (with TestClient(...)) gives old quotes their client files: not the sample's.
    from backend import main
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "projects_db.json"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_IMAGE_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")  # OpenAI costs money here
    companies = {c: {"name": c.title(), "quota": 100, "engines": ["openai"], "sales_engine": "openai"} for c in ("alpha", "bravo")}
    users = {f"{who}@{c}.test": {"company": c, "name": who, "role": "admin" if who == "boss" else "sales", "password": HASH}
             for c in companies for who in ("boss", "ali", "siti", "tan")}
    users["boss@alpha.test"]["owner"] = True
    A.save({"companies": companies, "users": users})


@pytest.fixture
def engine(monkeypatch):
    """The stand-in OpenAI: costs `usd` a picture, or fails as told."""
    does = {"usd": 0.0512, "wait": 0.0, "fail": None, "charge_then_fail": False, "qualities": []}

    async def openai(data, content_type, prompt, quality, mask, charged=lambda usd: None):
        does["qualities"].append(quality)
        await asyncio.sleep(does["wait"])
        if does["fail"] and not does["charge_then_fail"]:
            raise does["fail"]
        charged(does["usd"])
        if does["fail"]:
            raise does["fail"]
        return dict(PICTURE)

    async def comfy(*args, **kwargs):
        does["qualities"].append("free")
        return dict(PICTURE)
    monkeypatch.setattr(V, "_openai_edit", openai)
    monkeypatch.setattr(V, "_comfyui_edit", comfy)
    return does


def client(email: str) -> TestClient:
    c = Online()
    assert c.post("/api/visualize/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return c


@pytest.fixture
def owner():
    return client("boss@alpha.test")


@pytest.fixture
def ali():
    with client("ali@alpha.test") as c:
        yield c


def ask(c: TestClient, **form):
    return c.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")},
                  data={"local_model": "qwen_edit", "provider": "openai", "consent_cloud": "true", **form})


def left(engine_name="openai"):
    return C._read()["engines"].get(engine_name, {}).get("left")


def credit(owner, usd, engine_name="openai"):
    r = owner.put("/api/visualize/owner/credit", json={"engine": engine_name, "left_usd": usd})
    assert r.status_code == 200, r.text
    return r.json()


def limits(owner, **new):
    r = owner.put("/api/visualize/owner/limits", json=new)
    assert r.status_code == 200, r.text


def wait_for(c, job):
    for _ in range(80):
        d = c.get(f"/api/visualize/jobs/{job}").json()
        if d["status"] != "running":
            return d
        time.sleep(0.05)
    raise AssertionError("still running")


# ─── The credit ──────────────────────────────────────────────────────────────

def test_nothing_is_spent_before_the_owner_says_how_much_there_is(ali, engine):
    r = ask(ali)
    assert r.status_code == 403 and "aren't set up" in r.json()["detail"]
    assert engine["qualities"] == [] and A.pictures_this_month("alpha")[0] == 0


def test_each_picture_takes_its_real_cost(owner, ali, engine):
    credit(owner, 4.79)
    assert ask(ali).status_code == 200
    assert left() == pytest.approx(4.7388)
    engine["usd"] = 0.0594
    assert ask(ali).status_code == 200
    assert left() == pytest.approx(4.6794)
    assert C._read()["days"][C.today()]["usd"] == pytest.approx(0.1106) and C._read()["held"] == {}


def test_it_stops_before_the_credit_is_gone(owner, ali, engine):
    credit(owner, 0.30)  # 0.25 is kept back, and a medium picture is held at 0.06
    r = ask(ali)
    assert r.status_code == 403 and "almost used up" in r.json()["detail"] and engine["qualities"] == []
    assert A.pictures_this_month("alpha")[0] == 0  # a refused picture isn't counted
    credit(owner, 0.32)
    assert ask(ali).status_code == 200
    assert ask(ali).status_code == 403
    assert left() == pytest.approx(0.2688)
    limits(owner, reserve_usd=0.1)
    assert ask(ali).status_code == 200


def test_people_starting_together_cannot_pass_the_credit(owner, engine):
    credit(owner, 0.25 + 0.06 + 0.01)  # one picture's worth
    engine["wait"] = 0.4
    people = [client(f"{n}@{c}.test") for n, c in (("ali", "alpha"), ("siti", "alpha"), ("tan", "bravo"), ("ali", "bravo"))]
    for c in people:
        c.__enter__()
    answers = [ask(c, background="true") for c in people]
    assert [r.status_code for r in answers] == [200, 403, 403, 403]
    assert wait_for(people[0], answers[0].json()["job"])["status"] == "done"
    assert engine["qualities"] == ["medium"] and left() == pytest.approx(0.2688)
    for c in people:
        c.__exit__(None, None, None)


def test_people_starting_together_cannot_pass_the_days_budget(owner, engine):
    credit(owner, 50)
    limits(owner, per_day_usd=0.10)  # room for one picture held at 0.06, not two
    engine["wait"] = 0.4
    people = [client(e) for e in ("ali@alpha.test", "tan@bravo.test")]
    for c in people:
        c.__enter__()
    answers = [ask(c, background="true") for c in people]
    assert [r.status_code for r in answers] == [200, 429] and "Today's AI budget" in answers[1].json()["detail"]
    assert wait_for(people[0], answers[0].json()["job"])["status"] == "done"
    for c in people:
        c.__exit__(None, None, None)


def test_a_days_spending_is_capped_for_everyone_together(owner, ali, engine):
    credit(owner, 50)
    limits(owner, per_day_usd=0.12)
    assert ask(ali).status_code == 200
    assert ask(client("tan@bravo.test")).status_code == 200  # 0.0512 spent, 0.06 held: 0.1112
    r = ask(client("siti@alpha.test"))
    assert r.status_code == 429 and "Today's AI budget" in r.json()["detail"]


def test_tomorrow_starts_again(owner, ali, engine, monkeypatch):
    credit(owner, 50)
    limits(owner, per_day_usd=0.06, per_person_per_day=1)
    assert ask(ali).status_code == 200
    assert ask(ali).status_code == 429
    monkeypatch.setattr(C, "today", lambda: "2099-01-01")
    assert ask(ali).status_code == 200


def test_a_new_day_starts_at_midnight_in_malaysia(monkeypatch):
    from datetime import datetime, timezone

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 2, 16, 30, tzinfo=timezone.utc).astimezone(tz)  # 00:30 on the 3rd there
    monkeypatch.setattr(C, "datetime", Clock)
    assert C.today() == "2026-12-03"


# ─── People ──────────────────────────────────────────────────────────────────

def test_a_person_has_so_many_a_day(owner, ali, engine):
    credit(owner, 50)
    limits(owner, per_day_usd=100)
    assert [ask(ali).status_code for _ in range(6)] == [200] * 5 + [429]
    r = ask(ali)
    assert "your 5 pictures for today" in r.json()["detail"]
    assert ask(client("siti@alpha.test")).status_code == 200  # someone else still can
    assert A.pictures_this_month("alpha")[0] == 6  # the refused ones aren't counted


def test_one_at_a_time(owner, ali, engine):
    credit(owner, 50)
    engine["wait"] = 0.4
    first = ask(ali, background="true")
    r = ask(ali, background="true")
    assert first.status_code == 200 and r.status_code == 429 and "finish first" in r.json()["detail"]
    wait_for(ali, first.json()["job"])
    engine["wait"] = 0
    assert ask(ali).status_code == 200


def test_the_companys_own_boss_has_the_same_limits(owner, engine):
    credit(owner, 50)
    limits(owner, per_person_per_day=1)
    boss = client("boss@bravo.test")
    assert ask(boss).status_code == 200 and ask(boss).status_code == 429


# ─── When a picture fails ────────────────────────────────────────────────────

def test_a_failed_picture_costs_nothing(owner, ali, engine):
    credit(owner, 4)
    engine["fail"] = HTTPException(status_code=502, detail="OpenAI is busy. Try again in a minute.")
    assert ask(ali).status_code == 502
    assert left() == 4 and C._read()["held"] == {} and C._read()["days"][C.today()]["people"]["ali@alpha.test"] == 0
    assert A.pictures_this_month("alpha")[0] == 0


def test_a_picture_charged_but_lost_is_paid_for(owner, ali, engine):
    credit(owner, 4)
    engine.update(fail=HTTPException(status_code=502, detail="OpenAI answered without a picture."), charge_then_fail=True)
    assert ask(ali).status_code == 502
    assert left() == pytest.approx(4 - 0.0512) and C._read()["days"][C.today()]["people"]["ali@alpha.test"] == 1


def test_when_the_cost_isnt_known_what_was_held_is_taken(owner, ali, engine):
    credit(owner, 4)
    engine["usd"] = None  # a timeout, or an answer that doesn't say
    assert ask(ali).status_code == 200
    assert left() == pytest.approx(4 - 0.06)
    with open(os.path.join(A.DATA_DIR, "pictures.jsonl"), encoding="utf-8") as f:
        assert json.loads(f.readline())["cost"] == "held, not known"


def test_when_the_engine_says_there_is_no_credit_it_is_believed(owner, ali, engine):
    credit(owner, 4)
    engine["fail"] = C.NoCredit(status_code=502, detail="The OpenAI account has no credit left. Ask the owner of this server.")
    assert ask(ali).status_code == 502
    assert left() == 0 and A.pictures_this_month("alpha")[0] == 0
    engine["fail"] = None
    asked = len(engine["qualities"])
    assert ask(ali).status_code == 403 and len(engine["qualities"]) == asked  # not asked again until a top-up
    credit(owner, 5)
    assert ask(ali).status_code == 200


def test_openai_and_gemini_say_no_credit_in_a_way_that_is_understood(monkeypatch):
    import httpx
    real = httpx.AsyncClient
    for engine_name, status, body in (("openai", 429, {"error": {"code": "insufficient_quota", "message": "x"}}),
                                      ("gemini", 429, {"error": {"message": "Your prepayment credits are depleted."}}),
                                      ("gemini", 402, {"error": {"message": "Payment Required"}})):
        monkeypatch.setenv("GEMINI_API_KEY", "dummy")
        monkeypatch.setattr(V.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(lambda r: httpx.Response(status, json=body)), **kw))
        with pytest.raises(C.NoCredit):
            asyncio.run(V._openai_edit(_photo(), "image/jpeg", "x", "low", None) if engine_name == "openai" else V._gemini_edit(_photo(), "x", "low", None))


def test_failing_over_and_over_is_stopped_too(owner, ali, engine):
    credit(owner, 50)
    limits(owner, per_person_per_day=2)
    engine["fail"] = HTTPException(status_code=502, detail="OpenAI error: status 500")
    assert [ask(ali).status_code for _ in range(7)] == [502] * 6 + [429]
    r = ask(ali)
    assert "Too many tries failed" in r.json()["detail"] and len(engine["qualities"]) == 6
    assert "Too many tries failed" in ali.get("/api/visualize/mine").json()["off"]
    assert left() == 50 and A.pictures_this_month("alpha")[0] == 0
    engine["fail"] = None
    assert ask(client("siti@alpha.test")).status_code == 200  # someone else still can
    limits(owner, per_person_per_day=3)
    assert ask(ali).status_code == 200


def test_a_refused_photo_counts(owner, ali, monkeypatch):
    """With the real OpenAI code: it may be charged for looking, so it does count."""
    credit(owner, 4)
    real = httpx.AsyncClient
    answer = httpx.Response(400, json={"error": {"code": "moderation_blocked", "message": "safety"}})
    monkeypatch.setattr(V.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(lambda r: answer), **kw))
    r = ask(ali)
    assert r.status_code == 502 and "refused this photo" in r.json()["detail"]
    assert left() == pytest.approx(4 - 0.06) and C._read()["held"] == {}
    assert ali.get("/api/visualize/mine").json()["left_today"] == 4


def test_stopping_the_server_counts_what_was_being_made(owner, ali, monkeypatch):
    """Stopped the proper way, the picture's task is cancelled: OpenAI goes on making it."""
    credit(owner, 4)
    real, sent = httpx.AsyncClient, threading.Event()

    async def never_answers(request):
        sent.set()
        await asyncio.sleep(60)
    monkeypatch.setattr(V.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(never_answers), **kw))
    job = ask(ali, background="true").json()["job"]
    assert sent.wait(20)
    ali.portal.call(V._jobs[job]["task"].cancel)
    for _ in range(100):
        if C._read()["held"] == {}:
            break
        time.sleep(0.05)
    assert left() == pytest.approx(4 - 0.06) and C._read()["held"] == {}


def test_a_restart_counts_what_was_being_made_as_charged(owner, ali, engine):
    credit(owner, 4)
    state = C._read()
    state["held"]["abc"] = {"engine": "openai", "usd": 0.06, "who": "ali@alpha.test", "company": "alpha", "quality": "medium", "day": C.today()}
    C._save(state)
    C._started.clear()  # the server starts again
    assert ali.get("/api/visualize/mine?engine=openai").status_code == 200
    assert left() == pytest.approx(3.94) and C._read()["held"] == {}


# ─── When something can't be written down ────────────────────────────────────

def test_the_picture_isnt_lost_when_the_list_of_pictures_is_open_elsewhere(owner, ali, engine):
    credit(owner, 4)
    os.mkdir(os.path.join(A.DATA_DIR, "pictures.jsonl"))  # can't be opened for writing
    assert ask(ali).status_code == 200
    assert left() == pytest.approx(4 - 0.0512) and C._read()["held"] == {}


def test_a_restart_counts_them_all_even_when_the_list_of_pictures_is_open_elsewhere(owner, ali, engine):
    credit(owner, 4)
    state = C._read()
    state["held"] = {n: {"engine": "openai", "usd": 0.06, "who": f"{n}@alpha.test", "company": "alpha", "quality": "medium", "day": C.today()} for n in ("ali", "siti")}
    C._save(state)
    os.mkdir(os.path.join(A.DATA_DIR, "pictures.jsonl"))
    C._started.clear()  # the server starts again
    assert ali.get("/api/visualize/mine").status_code == 200
    assert left() == pytest.approx(3.88) and C._read()["held"] == {}


@pytest.mark.parametrize("error", [OSError("disk full"), ValueError("damaged")])
def test_the_picture_isnt_lost_when_its_cost_cant_be_saved_and_stays_held(owner, ali, engine, monkeypatch, error):
    credit(owner, 0.35)

    def no(*args):
        raise error
    monkeypatch.setattr(V, "settle", no)
    assert ask(ali).status_code == 200
    assert left() == 0.35 and len(C._read()["held"]) == 1  # still set aside
    r = ask(client("siti@alpha.test"))
    assert r.status_code == 403 and "almost used up" in r.json()["detail"]


def test_one_that_failed_gives_back_what_was_held_even_when_the_months_count_cant_be(owner, ali, engine, monkeypatch):
    credit(owner, 4)
    engine["fail"] = HTTPException(status_code=502, detail="OpenAI is busy. Try again in a minute.")

    def no(*args):
        raise OSError("disk full")
    monkeypatch.setattr(V, "give_back", no)
    r = ask(ali)
    assert r.status_code == 502 and "busy" in r.json()["detail"] and C._read()["held"] == {}


@pytest.mark.parametrize("damage", ["", "{", "[]"])
def test_with_damaged_credits_nothing_is_spent_or_counted(owner, engine, damage):
    credit(owner, 4)
    with open(os.path.join(A.DATA_DIR, "credits.json"), "w") as f:
        f.write(damage)
    c = Online(raise_server_exceptions=False)
    assert c.post("/api/visualize/auth/login", json={"email": "ali@alpha.test", "password": PASSWORD}).status_code == 200
    assert ask(c).status_code == 500
    assert engine["qualities"] == [] and A.pictures_this_month("alpha")[0] == 0


def test_when_the_cost_cant_be_set_aside_nothing_is_sent_or_counted(owner, engine, monkeypatch):
    credit(owner, 4)

    def full(*args):
        raise OSError("disk full")
    monkeypatch.setattr(C, "_save", full)
    c = Online(raise_server_exceptions=False)
    assert c.post("/api/visualize/auth/login", json={"email": "ali@alpha.test", "password": PASSWORD}).status_code == 200
    assert ask(c).status_code == 500
    assert engine["qualities"] == [] and A.pictures_this_month("alpha")[0] == 0


def test_a_saved_file_is_on_the_disk_before_it_replaces_the_old_one(tmp_path, monkeypatch):
    done = []
    real_sync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(A.os, "fsync", lambda fd: (done.append("on disk"), real_sync(fd)))
    monkeypatch.setattr(A.os, "replace", lambda *a: (done.append("replaced"), real_replace(*a)))
    A.write_json(str(tmp_path / "x.json"), {"a": 1})
    assert done == ["on disk", "replaced"]


def test_saving_waits_for_whoever_has_the_file_open(tmp_path, monkeypatch):
    real, refused = os.replace, []

    def busy(*args):
        if len(refused) < 3:
            refused.append(1)
            raise PermissionError(13, "Access is denied")
        return real(*args)
    monkeypatch.setattr(A.os, "replace", busy)
    A.write_json(str(tmp_path / "x.json"), {"a": 1})
    assert A.read_json(str(tmp_path / "x.json")) == {"a": 1} and len(refused) == 3


def test_saving_gives_up_in_the_end(tmp_path, monkeypatch):
    monkeypatch.setattr(A.time, "sleep", lambda s: None)

    def never(*args):
        raise PermissionError(13, "Access is denied")
    monkeypatch.setattr(A.os, "replace", never)
    with pytest.raises(PermissionError):
        A.write_json(str(tmp_path / "x.json"), {"a": 1})


@pytest.mark.parametrize("what", ["accounts", "credits", "project"])
def test_people_reading_while_others_save_never_fail(tmp_path, what):
    """On Windows a file that is being read can't be replaced, and the other way around."""
    os.makedirs(os.path.join(P.PROJECTS_DIR, "abcdefghij"))
    read, write = {"accounts": (A.load, lambda: A.save({"companies": {"x": {"name": "y" * 5000}}, "users": {}})),
                   "credits": (C._read, lambda: C._save({**C._read(), "engines": {"x" * 5000: {"left": 1}}})),
                   "project": (lambda: P._read("abcdefghij"), lambda: P._write({"id": "abcdefghij", "notes": "y" * 5000}))}[what]
    write()
    errors, stop = [], threading.Event()

    def reading():
        while not stop.is_set():
            try:
                read()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
    readers = [threading.Thread(target=reading) for _ in range(4)]
    for t in readers:
        t.start()
    try:
        for _ in range(60):
            write()
            time.sleep(0.002)
    finally:
        stop.set()
        for t in readers:
            t.join()
    assert errors == []


# ─── Logins off: your own PC ─────────────────────────────────────────────────

def test_with_logins_off_you_are_the_owner_and_the_credit_still_holds(engine, monkeypatch):
    monkeypatch.setenv("VIZ_AUTH", "off")
    app = FastAPI()
    app.include_router(V.router)
    c = TestClient(app)
    r = ask(c)
    assert r.status_code == 403 and r.json()["detail"] == C.OWNER_NOT_SET and engine["qualities"] == []
    assert c.get("/api/visualize/auth/me").json() == {"auth": False, "owner": True}
    d = c.get("/api/visualize/mine?engine=openai").json()
    assert (d["paid"], d["owner"], d["off"]) == (True, True, C.OWNER_NOT_SET)  # the page says why, before anything is tried
    credit(c, 0.13)
    assert ask(c, quality="high").status_code == 200 and engine["qualities"] == ["high"]
    assert ask(c).status_code == 200
    r = ask(c)  # 0.0264 left: not enough for one more
    assert r.status_code == 403 and r.json()["detail"] == C.OWNER_NO_CREDIT and left() == pytest.approx(0.13 - 2 * 0.0512)


# ─── The owner of the server: no limits ──────────────────────────────────────

def test_the_owner_has_no_limits_and_everyone_else_keeps_theirs(owner, ali, engine):
    credit(owner, 50)
    limits(owner, per_person_per_day=1, per_day_usd=0.06, quality="low", stopped=True)
    assert [ask(owner, quality="high").status_code for _ in range(4)] == [200] * 4
    assert engine["qualities"] == ["high"] * 4
    r = ask(ali)
    assert r.status_code == 403 and "paused" in r.json()["detail"]
    limits(owner, stopped=False)
    assert ask(ali, quality="high").status_code == 200 and engine["qualities"][-1] == "low"  # the owner's 4 don't use up the day
    r = ask(ali)
    assert r.status_code == 429 and "your 1 pictures" in r.json()["detail"]
    r = ask(client("siti@alpha.test"))
    assert r.status_code == 429 and "Today's AI budget" in r.json()["detail"]
    assert ask(owner).status_code == 200
    s = owner.get("/api/visualize/owner/credits").json()
    assert s["today"]["pictures"] == 6 and s["today"]["usd"] == pytest.approx(6 * 0.0512)  # all of it shows


def test_the_owner_may_use_the_reserve_but_not_more_than_there_is(owner, ali, engine):
    credit(owner, 0.30)
    assert ask(ali).status_code == 403
    assert [ask(owner).status_code for _ in range(6)] == [200] * 5 + [403]  # 0.044 left: less than one picture
    assert left() == pytest.approx(0.30 - 5 * 0.0512)
    r = ask(owner)
    assert r.json()["detail"] == C.OWNER_NO_CREDIT and len(engine["qualities"]) == 5


def test_the_owner_needs_the_credit_typed_too(owner, engine):
    r = ask(owner)
    assert r.status_code == 403 and r.json()["detail"] == C.OWNER_NOT_SET and engine["qualities"] == []


def test_the_owners_company_has_no_monthly_limit_for_them(owner, ali, engine):
    credit(owner, 50)
    owner.put("/api/visualize/owner/company/alpha", json={"quota": 1})
    assert [ask(owner).status_code for _ in range(3)] == [200] * 3
    r = ask(ali)
    assert r.status_code == 429 and "This month's 1 pictures" in r.json()["detail"]
    assert A.pictures_this_month("alpha")[0] == 3  # still counted


def test_the_owner_may_fail_as_often_as_it_takes(owner, engine):
    credit(owner, 50)
    limits(owner, per_person_per_day=1)
    engine["fail"] = HTTPException(status_code=502, detail="OpenAI is busy. Try again in a minute.")
    assert [ask(owner).status_code for _ in range(5)] == [502] * 5
    engine["fail"] = None
    assert ask(owner).status_code == 200


def test_one_at_a_time_holds_for_the_owner_too(owner, engine):
    """Not a limit: two clicks in a row shouldn't pay twice."""
    credit(owner, 50)
    engine["wait"] = 0.4
    with client("boss@alpha.test") as boss:
        first = ask(boss, background="true")
        assert ask(boss, background="true").status_code == 429
        assert wait_for(boss, first.json()["job"])["status"] == "done"


def test_the_owners_page_shows_no_limits(owner, ali, engine):
    credit(owner, 50)
    limits(owner, stopped=True)
    d = owner.get("/api/visualize/mine?engine=openai").json()
    assert (d["owner"], d["per_day"], d["left_today"], d["quality"], d["off"]) == (True, None, None, "high", None)
    assert "paused" in ali.get("/api/visualize/mine").json()["off"]


# ─── The stop switch and quality ─────────────────────────────────────────────

def test_the_stop_switch(owner, ali, engine):
    credit(owner, 4)
    limits(owner, stopped=True)
    r = ask(ali)
    assert r.status_code == 403 and "paused" in r.json()["detail"] and engine["qualities"] == []
    limits(owner, stopped=False)
    assert ask(ali).status_code == 200


def test_a_paid_picture_is_made_at_most_at_the_allowed_quality(owner, engine):
    credit(owner, 50)
    boss = client("boss@bravo.test")
    for asked, made in (("high", "medium"), ("medium", "medium"), ("low", "low")):
        assert ask(boss, quality=asked).status_code == 200
        assert engine["qualities"][-1] == made
    limits(owner, quality="high")
    ask(boss, quality="high")
    assert engine["qualities"][-1] == "high"


def test_the_free_engine_has_none_of_these_limits(owner, engine):
    limits(owner, stopped=True, per_person_per_day=1)
    boss = client("boss@bravo.test")
    assert [ask(boss, provider="comfyui", quality="high").status_code for _ in range(3)] == [200] * 3
    assert boss.get("/api/visualize/mine?engine=comfyui").json()["paid"] is False


def test_a_demo_costs_nothing(owner, engine, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    assert ask(client("boss@bravo.test")).status_code == 200 and left() is None


# ─── What the page shows ─────────────────────────────────────────────────────

def test_a_salesperson_sees_what_is_left(owner, ali, engine):
    assert "aren't set up" in ali.get("/api/visualize/mine").json()["off"]
    credit(owner, 50)
    d = ali.get("/api/visualize/mine?engine=comfyui").json()  # whatever is asked: their company's engine
    assert d == {"engine": "openai", "used": 0, "quota": 100, "paid": True, "owner": False, "quality": "medium", "per_day": 5, "left_today": 5, "off": None}
    ask(ali)
    d = ali.get("/api/visualize/mine").json()
    assert d["left_today"] == 4 and d["used"] == 1
    for _ in range(4):
        ask(ali)
    d = ali.get("/api/visualize/mine").json()
    assert d["left_today"] == 0 and "for today" in d["off"]


def test_while_yours_is_being_made_the_page_doesnt_say_you_cant(owner, ali, engine):
    credit(owner, 50)
    engine["wait"] = 0.3
    job = ask(ali, background="true").json()["job"]
    assert ali.get("/api/visualize/mine").json()["off"] is None
    wait_for(ali, job)


def test_mine_needs_a_login_and_a_known_engine(ali):
    assert Online().get("/api/visualize/mine").status_code == 401
    assert ali.get("/api/visualize/mine?engine=nope").status_code == 400


# ─── The owner's page ────────────────────────────────────────────────────────

@pytest.mark.parametrize("who", ["ali@alpha.test", "boss@bravo.test", "siti@bravo.test"])
def test_only_the_owner_sees_or_changes_the_credits(who, engine):
    c = client(who)
    for r in (c.get("/api/visualize/owner/credits"), c.put("/api/visualize/owner/limits", json={"stopped": True}),
              c.put("/api/visualize/owner/credit", json={"engine": "openai", "left_usd": 999}),
              c.put("/api/visualize/owner/company/bravo", json={"quota": 9999, "engines": ["openai", "gemini"]})):
        assert r.status_code == 403
    assert left() is None and A.load()["companies"]["bravo"]["quota"] == 100 and C._read()["limits"]["stopped"] is False
    out = Online()
    assert out.get("/api/visualize/owner/credits").status_code == 401
    assert out.get("/visualize/credits.html", follow_redirects=False).status_code == 307
    assert c.get("/visualize/credits.html").status_code == 404


def test_nobody_becomes_the_owner_from_the_page(owner):
    c = client("boss@bravo.test")
    for url, body in (("/api/visualize/auth/sales-engine", {"engine": "comfyui", "owner": True}), ("/api/visualize/owner/limits", {"owner": True})):
        c.put(url, json=body)
    assert not A.load()["users"]["boss@bravo.test"].get("owner") and c.get("/api/visualize/auth/me").json()["owner"] is False
    assert owner.get("/api/visualize/auth/me").json()["owner"] is True


def test_the_owner_sees_what_each_company_spends(owner, ali, engine):
    credit(owner, 50)
    ask(ali), ask(client("tan@bravo.test")), ask(client("ali@bravo.test"))
    s = owner.get("/api/visualize/owner/credits").json()
    by = {c["id"]: c for c in s["companies"]}
    assert (by["alpha"]["pictures"], by["bravo"]["pictures"]) == (1, 2) and by["bravo"]["usd"] == pytest.approx(0.1024)
    openai = next(e for e in s["engines"] if e["engine"] == "openai")
    assert openai["pictures"] == 3 and openai["left"] == pytest.approx(50 - 3 * 0.0512) and openai["key"] is True
    assert s["today"] == {"usd": pytest.approx(0.1536), "pictures": 3}


def test_the_owner_sets_a_companys_limit_and_engines(owner):
    owner.put("/api/visualize/owner/company/bravo", json={"quota": 30, "engines": ["gemini", "openai"], "sales_engine": "gemini"})
    c = A.load()["companies"]["bravo"]
    assert c["quota"] == 30 and c["engines"] == ["openai", "gemini"] and c["sales_engine"] == "gemini"
    owner.put("/api/visualize/owner/company/bravo", json={"quota": 0, "engines": []})
    c = A.load()["companies"]["bravo"]
    assert c["quota"] is None and c["engines"] == []


@pytest.mark.parametrize("url,body", [
    ("limits", {"per_day_usd": 0}), ("limits", {"per_day_usd": -1}), ("limits", {"per_day_usd": "5"}), ("limits", {"per_day_usd": True}),
    ("limits", {"per_person_per_day": 0}), ("limits", {"per_person_per_day": 100000}), ("limits", {"quality": "max"}), ("limits", {"reserve_usd": -0.1}),
    ("limits", {"per_day_usd": None}), ("credit", {"engine": "openai", "left_usd": -1}), ("credit", {"engine": "openai"}), ("credit", {"engine": "comfyui", "left_usd": 1}),
    ("credit", {"engine": "openai", "left_usd": 99999}), ("company/bravo", {"quota": -5}), ("company/bravo", {"engines": ["comfyui"]}),
    ("company/bravo", {"engines": "openai"}), ("company/bravo", {"sales_engine": "x"}), ("company/nobody", {"quota": 5}),
])
def test_nonsense_is_refused_and_changes_nothing(owner, url, body):
    before = C._read(), A.load()
    assert owner.put(f"/api/visualize/owner/{url}", json=body).status_code in (400, 404)
    assert (C._read(), A.load()) == before


def test_not_a_number_is_refused(owner):
    for text in ('{"engine": "openai", "left_usd": NaN}', '{"engine": "openai", "left_usd": Infinity}'):
        assert owner.put("/api/visualize/owner/credit", content=text, headers={"Content-Type": "application/json"}).status_code in (400, 422)
    assert left() is None


# ─── What a picture costs ────────────────────────────────────────────────────

@pytest.mark.parametrize("text,image,out,usd", [(155, 1452, 1294, 0.0512), (155, 1452, 1567, 0.0594), (174, 1452, 1629, 0.0614), (155, 768, 994, 0.0367)])
def test_openais_cost_is_worked_out_from_what_it_used(text, image, out, usd):
    """The four real pictures of 2026-12-02."""
    cost = C.openai_cost({"input_tokens_details": {"text_tokens": text, "image_tokens": image}, "output_tokens": out, "total_tokens": 1})
    assert cost == pytest.approx(usd, abs=0.0001)


@pytest.mark.parametrize("usage", [None, {}, [], "x", {"output_tokens": 5}, {"input_tokens_details": None, "output_tokens": 5},
                                   {"input_tokens_details": {"image_tokens": "many"}, "output_tokens": 5},
                                   {"input_tokens_details": {}, "output_tokens": 0}, {"input_tokens_details": {}, "output_tokens": 10 ** 9},
                                   {"input_tokens_details": {}, "output_tokens": -5}])
def test_an_odd_answer_about_the_cost_is_not_believed(usage):
    assert C.openai_cost(usage) is None


def test_what_is_held_is_never_less_than_the_real_pictures_cost():
    assert C.OPENAI_HOLD["medium"] > 0.0512 and C.OPENAI_HOLD["high"] > 0.0614


def test_geminis_prices():
    assert C.gemini_cost("gemini-nano-banana-2.1", "medium") == pytest.approx(0.0346)
    assert C.gemini_cost("gemini-nano-banana-2.1", "high") == pytest.approx(0.0514)
    assert C.gemini_cost("a-model-nobody-knows", "low") >= 0.15  # held high


def test_every_paid_picture_is_written_down(owner, ali, engine):
    credit(owner, 4)
    ask(ali)
    with open(os.path.join(A.DATA_DIR, "pictures.jsonl"), encoding="utf-8") as f:
        line = json.loads(f.read())
    assert line["engine"] == "openai" and line["company"] == "alpha" and line["who"] == "ali@alpha.test"
    assert line["usd"] == 0.0512 and line["quality"] == "medium" and line["cost"] == "known" and line["model"] == "OpenAI · stand-in"
