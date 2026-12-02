"""Trying it out: companies invited for a trial, invite links, the client's consent,
photos kept without their place, client links that end, and feedback. The engine
is a stand-in: nothing is sent and nothing is charged.

Run from the repo root:  python -m pytest backend/test_visualize_trials.py
"""

import asyncio
import base64
import io
import json
import os
import sys
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("VIZ_AUTH", None)  # logins on, as on a real server

from backend import visualize as V, visualize_app, visualize_auth as A, visualize_credits as C, visualize_projects as P  # noqa: E402

PASSWORD = "a-test-password"
HASH = A.hash_password(PASSWORD)


def _photo(size=(64, 48), exif=False, orientation=None, fmt="JPEG") -> bytes:
    im = Image.new("RGB", size, "#b08040")
    buf = io.BytesIO()
    kw = {}
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "PhoneMaker"
        ex[0x8825] = {1: "N", 2: (3.0, 8.0, 24.0), 3: "E", 4: (101.0, 41.0, 12.0)}
        if orientation:
            ex[0x0112] = orientation
        kw["exif"] = ex.tobytes()
    im.save(buf, fmt, **kw)
    return buf.getvalue()


PICTURE = {"mode": "live", "model": "OpenAI · stand-in", "image": "data:image/jpeg;base64," + base64.b64encode(_photo()).decode()}


@pytest.fixture(autouse=True)
def scratch(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(A, "ACCOUNTS", str(tmp_path / "accounts.json"))
    monkeypatch.setattr(A, "SECRET_FILE", str(tmp_path / "session.key"))
    monkeypatch.setattr(A, "_fails", {})
    monkeypatch.setattr(P, "PROJECTS_DIR", str(tmp_path / "visualizer"))
    for k in ("GEMINI_API_KEY", "GEMINI_IMAGE_MODEL", "VIZ_SECURE_COOKIE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")  # OpenAI costs money here
    A.save({"companies": {"mine": {"name": "Unipact", "quota": 100, "engines": ["openai"], "sales_engine": "openai"},
                          "other": {"name": "Other", "quota": 50, "engines": ["openai"], "sales_engine": "openai"}},
            "users": {"me@owner.test": {"company": "mine", "name": "Owner", "role": "admin", "password": HASH, "owner": True},
                      "ali@mine.test": {"company": "mine", "name": "Ali", "role": "sales", "password": HASH},
                      "boss@other.test": {"company": "other", "name": "Boss", "role": "admin", "password": HASH}}})


@pytest.fixture
def engine(monkeypatch):
    made = []

    async def openai(data, content_type, prompt, quality, mask, charged=lambda usd: None):
        made.append(data)
        charged(0.0512)
        return dict(PICTURE)
    monkeypatch.setattr(V, "_openai_edit", openai)
    return made


def client(email=None) -> TestClient:
    c = TestClient(visualize_app.app, follow_redirects=False)
    if email:
        r = c.post("/api/visualize/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
    return c


@pytest.fixture
def owner():
    c = client("me@owner.test")
    assert c.put("/api/visualize/owner/credit", json={"engine": "openai", "left_usd": 50}).status_code == 200
    assert c.put("/api/visualize/owner/limits", json={"per_day_usd": 100, "per_person_per_day": 100}).status_code == 200
    return c


def trial(owner, company="Kayu Kabinet", email="Boss@Kayu.test", **more):
    r = owner.post("/api/visualize/owner/trial", json={"company": company, "email": email, "name": "Ah Seng", **more})
    assert r.status_code == 200, r.text
    return r.json()


def token(link: str) -> str:
    return link.split("t=", 1)[1]


def join(link: str, password=PASSWORD) -> TestClient:
    c = client()
    r = c.post("/api/visualize/auth/join", json={"t": token(link), "password": password})
    assert r.status_code == 200, r.text
    return c


def ask(c, **form):
    return c.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")},
                  data={"local_model": "qwen_edit", "provider": "openai", "consent_cloud": "true", **form})


# ─── Inviting a company ──────────────────────────────────────────────────────

def test_the_owner_invites_a_company_for_a_trial(owner):
    r = trial(owner)
    c = A.load()["companies"][r["company"]]
    assert r["company"] == "kayu-kabinet" and r["link"].startswith("/visualize/join.html?t=")
    assert c["trial"] == {"days": 14, "pictures": 20, "ends": None} and c["quota"] == 20
    assert c["engines"] == ["openai"] and c["sales_engine"] == "openai"
    saved = open(A.ACCOUNTS, encoding="utf-8").read()
    assert token(r["link"]) not in saved  # only its fingerprint is kept
    inv = next(iter(A.load()["invites"].values()))
    assert inv["email"] == "boss@kayu.test" and inv["role"] == "admin" and inv["company"] == "kayu-kabinet"


@pytest.mark.parametrize("who", [None, "ali@mine.test", "boss@other.test"])
def test_only_the_owner_invites_companies(owner, who):
    c = client(who)
    for url, body in (("trial", {"company": "X Co", "email": "x@x.test"}), ("invite", {"company": "other", "email": "y@x.test", "role": "admin"})):
        assert c.post(f"/api/visualize/owner/{url}", json=body).status_code in (401, 403)
    assert set(A.load()["companies"]) == {"mine", "other"} and not A.load().get("invites")


@pytest.mark.parametrize("body,status", [({"company": "K", "email": "a@b.test"}, 400), ({"company": "Kayu", "email": "not an email"}, 400),
                                         ({"company": "Kayu", "email": "a@b.test", "pictures": 0}, 400), ({"company": "Kayu", "email": "a@b.test", "days": 400}, 400),
                                         ({"company": "Kayu", "email": "ali@mine.test"}, 409)])
def test_a_bad_invitation_is_refused(owner, body, status):
    assert owner.post("/api/visualize/owner/trial", json=body).status_code == status
    assert set(A.load()["companies"]) == {"mine", "other"}


def test_companies_with_the_same_name_get_their_own_place(owner):
    ids = [trial(owner, "Kayu", f"{n}@kayu.test")["company"] for n in "abc"] + [trial(owner, "Mine", "m@m.test")["company"], trial(owner, "!!", "q@q.test")["company"]]
    assert ids == ["kayu", "kayu-2", "kayu-3", "co-mine", "company"]


# ─── The invite link ─────────────────────────────────────────────────────────

def test_the_link_shows_who_it_is_for(owner):
    link = trial(owner)["link"]
    d = client().get("/api/visualize/auth/invite", params={"t": token(link)}).json()
    assert d["company"] == "Kayu Kabinet" and d["email"] == "boss@kayu.test" and d["name"] == "Ah Seng"
    assert d["trial"]["pictures"] == 20 and d["trial"]["ends"] is None


def test_joining_chooses_a_password_and_starts_the_trial(owner, engine):
    link = trial(owner, days=14)["link"]
    boss = join(link)
    me = boss.get("/api/visualize/auth/me").json()
    assert me["email"] == "boss@kayu.test" and me["role"] == "admin" and me["owner"] is False and me["company"] == "kayu-kabinet"
    assert me["trial"]["ends"] == A.day_after(A.today(), 13) and me["trial"]["left"] == 20
    assert client("boss@kayu.test")  # the password works from now on
    assert ask(boss).status_code == 200 and engine  # and pictures can be made
    assert boss.get("/api/visualize/auth/me").json()["trial"]["left"] == 19


def test_a_link_works_once(owner):
    link = trial(owner)["link"]
    join(link)
    for r in (client().get("/api/visualize/auth/invite", params={"t": token(link)}),
              client().post("/api/visualize/auth/join", json={"t": token(link), "password": "another-password"})):
        assert r.status_code == 404 and "expired or was used" in r.json()["detail"]
    r = TestClient(visualize_app.app).post("/api/visualize/auth/login", json={"email": "boss@kayu.test", "password": "another-password"})
    assert r.status_code == 401  # the second try changed nothing


def test_a_link_runs_out(owner):
    link = trial(owner)["link"]
    data = A.load()
    for inv in data["invites"].values():
        inv["expires"] = time.time() - 1
    A.save(data)
    assert client().get("/api/visualize/auth/invite", params={"t": token(link)}).status_code == 404
    assert client().post("/api/visualize/auth/join", json={"t": token(link), "password": PASSWORD}).status_code == 404
    assert "boss@kayu.test" not in A.load()["users"]


@pytest.mark.parametrize("t", ["", "x", "nope" * 10, None])
def test_a_made_up_link_does_nothing(owner, t):
    trial(owner)
    assert client().post("/api/visualize/auth/join", json={"t": t, "password": PASSWORD}).status_code == 404
    assert len(A.load()["users"]) == 3


def test_guessing_links_is_stopped(owner):
    c = client()
    answers = [c.get("/api/visualize/auth/invite", params={"t": f"guess{i}"}).status_code for i in range(9)]
    assert answers == [404] * 8 + [429]
    link = trial(owner)["link"]
    assert c.post("/api/visualize/auth/join", json={"t": token(link), "password": PASSWORD}).status_code == 429


def test_a_short_password_is_refused_and_the_link_still_works(owner):
    link = trial(owner)["link"]
    r = client().post("/api/visualize/auth/join", json={"t": token(link), "password": "short"})
    assert r.status_code == 400 and "10 characters" in r.json()["detail"]
    join(link)


def test_a_link_cannot_make_an_owner_or_change_its_company(owner):
    link = trial(owner)["link"]
    c = client()
    r = c.post("/api/visualize/auth/join", json={"t": token(link), "password": PASSWORD, "owner": True, "role": "owner", "company": "mine"})
    assert r.status_code == 200
    u = A.load()["users"]["boss@kayu.test"]
    assert not u.get("owner") and u["company"] == "kayu-kabinet" and u["role"] == "admin"
    assert c.get("/api/visualize/owner/credits").status_code == 403


def test_someone_who_joined_meanwhile_is_told_to_log_in(owner):
    link = owner.post("/api/visualize/owner/invite", json={"company": "other", "email": "new@other.test"}).json()["link"]
    data = A.load()
    data["users"]["new@other.test"] = {"company": "other", "name": "", "role": "sales", "password": HASH}
    A.save(data)
    r = client().post("/api/visualize/auth/join", json={"t": token(link), "password": PASSWORD})
    assert r.status_code == 409 and "Log in instead" in r.json()["detail"]


def test_the_owner_makes_a_new_link_for_a_company(owner):
    r = owner.post("/api/visualize/owner/invite", json={"company": "other", "email": "Siti@Other.test", "name": "Siti", "role": "sales"})
    assert r.status_code == 200
    siti = join(r.json()["link"])
    assert siti.get("/api/visualize/auth/me").json()["role"] == "sales"
    assert owner.post("/api/visualize/owner/invite", json={"company": "nobody", "email": "z@z.test"}).status_code == 404


def test_old_links_are_cleared_when_new_ones_are_made(owner):
    trial(owner, "A Co", "a@a.test")
    data = A.load()
    for inv in data["invites"].values():
        inv["expires"] = time.time() - 1
    A.save(data)
    trial(owner, "B Co", "b@b.test")
    assert [v["email"] for v in A.load()["invites"].values()] == ["b@b.test"]


# ─── The company's own admin invites salespeople ─────────────────────────────

def test_a_companys_admin_invites_a_salesperson_of_their_own_company(owner):
    boss = join(trial(owner)["link"])
    r = boss.post("/api/visualize/auth/invite-sales", json={"email": "Ravi@Kayu.test", "name": "Ravi", "company": "mine", "role": "admin"})
    assert r.status_code == 200 and r.json()["days"] == 7
    ravi = join(r.json()["link"])
    me = ravi.get("/api/visualize/auth/me").json()
    assert (me["company"], me["role"], me["owner"]) == ("kayu-kabinet", "sales", False)


def test_a_salesperson_cannot_invite(owner):
    for who in ("ali@mine.test",):
        r = client(who).post("/api/visualize/auth/invite-sales", json={"email": "x@x.test"})
        assert r.status_code == 403
    assert not A.load().get("invites")


def test_a_company_has_at_most_20_links_waiting(owner):
    boss = client("boss@other.test")
    answers = [boss.post("/api/visualize/auth/invite-sales", json={"email": f"p{i}@other.test"}).status_code for i in range(21)]
    assert answers == [200] * 20 + [429]


# ─── The trial's end ─────────────────────────────────────────────────────────

def test_the_trials_pictures_are_counted_over_the_whole_trial(owner, engine):
    boss = join(trial(owner, pictures=3)["link"])
    data = A.load()
    data["companies"]["kayu-kabinet"]["usage"] = {"2026-11": 2}  # a trial over the end of a month
    A.save(data)
    assert ask(boss).status_code == 200
    r = ask(boss)
    assert r.status_code == 429 and "This trial's 3 pictures are used up" in r.json()["detail"]
    assert len(engine) == 1 and A.trial_used(A.load()["companies"]["kayu-kabinet"]) == 3


def test_after_the_last_day_logins_and_pictures_stop(owner, engine, monkeypatch):
    boss = join(trial(owner, days=14)["link"])
    ends = A.load()["companies"]["kayu-kabinet"]["trial"]["ends"]
    monkeypatch.setattr(A, "today", lambda: ends)
    assert boss.get("/api/visualize/auth/me").status_code == 200  # the last day still counts
    monkeypatch.setattr(A, "today", lambda: A.day_after(ends, 1))
    assert boss.get("/api/visualize/projects").status_code == 401
    assert ask(boss).status_code == 401 and engine == []
    r = TestClient(visualize_app.app).post("/api/visualize/auth/login", json={"email": "boss@kayu.test", "password": PASSWORD})
    assert r.status_code == 403 and "This trial ended on" in r.json()["detail"]
    assert client("ali@mine.test").get("/api/visualize/projects").status_code == 200  # nobody else


def test_the_owner_extends_ends_and_turns_a_trial_into_a_customer(owner, monkeypatch):
    boss = join(trial(owner, days=14)["link"])
    url = "/api/visualize/owner/company/kayu-kabinet"
    ends = A.load()["companies"]["kayu-kabinet"]["trial"]["ends"]
    owner.put(url, json={"trial_more_days": 7})
    assert A.load()["companies"]["kayu-kabinet"]["trial"]["ends"] == A.day_after(ends, 7)
    owner.put(url, json={"trial_end": True})
    assert boss.get("/api/visualize/projects").status_code == 401
    owner.put(url, json={"trial_more_days": 7})  # over: 7 days from today
    assert A.load()["companies"]["kayu-kabinet"]["trial"]["ends"] == A.day_after(A.today(), 6)
    assert boss.get("/api/visualize/projects").status_code == 200
    owner.put(url, json={"trial_pictures": 50})
    c = A.load()["companies"]["kayu-kabinet"]
    assert c["trial"]["pictures"] == 50 and c["quota"] == 50
    owner.put(url, json={"trial_off": True})
    assert "trial" not in A.load()["companies"]["kayu-kabinet"]


def test_more_days_before_the_trial_starts_lengthen_it(owner):
    trial(owner, days=14)
    owner.put("/api/visualize/owner/company/kayu-kabinet", json={"trial_more_days": 7})
    assert A.load()["companies"]["kayu-kabinet"]["trial"] == {"days": 21, "pictures": 20, "ends": None}


def test_an_ended_trials_waiting_links_stop_too(owner, monkeypatch):
    link = trial(owner)["link"]
    owner.put("/api/visualize/owner/company/kayu-kabinet", json={"trial_end": True})
    data = A.load()
    data["companies"]["kayu-kabinet"]["trial"]["ends"] = A.day_after(A.today(), -1)
    A.save(data)
    assert client().post("/api/visualize/auth/join", json={"t": token(link), "password": PASSWORD}).status_code == 404


def test_the_owner_sees_each_trial(owner):
    join(trial(owner)["link"])
    owner.post("/api/visualize/owner/invite", json={"company": "kayu-kabinet", "email": "ravi@kayu.test"})
    s = owner.get("/api/visualize/owner/credits").json()
    k = next(c for c in s["companies"] if c["id"] == "kayu-kabinet")
    assert k["trial"]["left"] == 20 and k["people"] == 1 and k["waiting"] == 1


# ─── Asking the client first ─────────────────────────────────────────────────

def project(c, photo=None):
    r = c.post("/api/visualize/projects", data={"client": "Puan Aminah"}, files={"photo": ("a.jpg", photo or _photo(), "image/jpeg")})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_without_the_clients_ok_nothing_is_sent_counted_or_charged(owner, engine):
    ali = client("ali@mine.test")
    for form in ({"consent_cloud": "false"}, {"consent_cloud": ""}):
        r = ali.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")}, data={"local_model": "qwen_edit", "provider": "openai", **form})
        assert r.status_code == 400 and "client agreed" in r.json()["detail"] and "OpenAI" in r.json()["detail"]
    assert engine == [] and A.pictures_this_month("mine")[0] == 0 and C._read()["engines"]["openai"]["left"] == 50


def test_what_the_client_agreed_to_is_kept_with_the_client(owner, engine):
    ali = client("ali@mine.test")
    pid = project(ali)
    assert ask(ali, project_id=pid).status_code == 200
    c = ali.get(f"/api/visualize/projects/{pid}").json()["consent"]
    assert c["cloud"]["to"] == "OpenAI" and c["cloud"]["by"] == "ali@mine.test" and c["training"] is None
    assert ask(ali, project_id=pid, consent_training="true").status_code == 200
    c = ali.get(f"/api/visualize/projects/{pid}").json()["consent"]
    assert c["training"]["by"] == "ali@mine.test"
    r = ali.patch(f"/api/visualize/projects/{pid}", json={"training_consent": False})  # the client changed their mind
    assert r.json()["consent"]["training"] is None and r.json()["consent"]["cloud"]["to"] == "OpenAI"
    ali.patch(f"/api/visualize/projects/{pid}", json={"training_consent": True})
    assert ali.get(f"/api/visualize/projects/{pid}").json()["consent"]["training"] is not None


def test_another_company_cannot_change_a_clients_consent(owner, engine):
    pid = project(client("ali@mine.test"))
    assert client("boss@other.test").patch(f"/api/visualize/projects/{pid}", json={"training_consent": True}).status_code == 404


def test_no_ok_needed_when_the_photo_stays_here(owner, monkeypatch):
    async def comfy(*args, **kwargs):
        return dict(PICTURE)
    monkeypatch.setattr(V, "_comfyui_edit", comfy)
    me = client("me@owner.test")
    assert me.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")}, data={"local_model": "qwen_edit", "provider": "comfyui"}).status_code == 200
    monkeypatch.delenv("OPENAI_API_KEY")  # no key: a demo, nothing leaves the server
    assert me.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")}, data={"local_model": "qwen_edit", "provider": "openai"}).json()["mode"] == "demo"


def test_the_owner_needs_the_clients_ok_too(owner, engine):
    r = owner.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")}, data={"local_model": "qwen_edit", "provider": "openai"})
    assert r.status_code == 400 and engine == []


def test_gemini_names_google(owner, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    data = A.load()
    data["companies"]["mine"]["engines"] = ["openai", "gemini"]
    A.save(data)
    r = owner.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")}, data={"local_model": "qwen_edit", "provider": "gemini"})
    assert r.status_code == 400 and "Google" in r.json()["detail"]


# ─── Photos are kept without their place ─────────────────────────────────────

def test_a_kept_photo_has_no_place_or_phone_in_it_and_stays_upright(owner):
    ali = client("ali@mine.test")
    pid = project(ali, _photo((80, 60), exif=True, orientation=6))  # held upright: stored sideways
    p = ali.get(f"/api/visualize/projects/{pid}").json()
    raw = ali.get(p["photo_url"]).content
    im = Image.open(io.BytesIO(raw))
    assert im.size == (60, 80) and len(im.getexif()) == 0 and b"PhoneMaker" not in raw


def test_a_photo_added_later_is_cleaned_too(owner):
    ali = client("ali@mine.test")
    pid = ali.post("/api/visualize/projects", data={"client": "Measured first"}).json()["id"]
    r = ali.put(f"/api/visualize/projects/{pid}/photo", files={"photo": ("a.jpg", _photo(exif=True), "image/jpeg")})
    raw = ali.get(r.json()["photo_url"]).content
    assert len(Image.open(io.BytesIO(raw)).getexif()) == 0 and b"PhoneMaker" not in raw


@pytest.mark.parametrize("fmt,mime", [("PNG", "image/png"), ("WEBP", "image/webp")])
def test_other_kinds_of_photo_stay_what_they_are(owner, fmt, mime):
    ali = client("ali@mine.test")
    r = ali.post("/api/visualize/projects", data={"client": "x"}, files={"photo": ("a", _photo(fmt=fmt), mime)})
    assert Image.open(io.BytesIO(ali.get(r.json()["photo_url"]).content)).format == fmt


def test_a_photo_that_cannot_be_read_is_refused(owner):
    r = client("ali@mine.test").post("/api/visualize/projects", data={"client": "x"}, files={"photo": ("a.jpg", b"not a photo", "image/jpeg")})
    assert r.status_code == 400 and "Could not read the photo" in r.json()["detail"]
    assert not os.path.isdir(P.PROJECTS_DIR) or os.listdir(P.PROJECTS_DIR) == []


# ─── Client links end ────────────────────────────────────────────────────────

def made(owner_client, engine_made):
    ali = client("ali@mine.test")
    pid = project(ali)
    assert ask(ali, project_id=pid).status_code == 200
    link = ali.post(f"/api/visualize/projects/{pid}/share").json()
    return ali, pid, link["share_url"].split("t=")[1], link


def test_a_client_link_works_for_30_days(owner, engine):
    ali, pid, tok, link = made(owner, engine)
    assert link["share_until"] and client().get(f"/api/visualize/share/{tok}").status_code == 200
    p = P._read(pid)
    p["share_made"] = time.time() - 31 * 86400
    P._write(p)
    assert client().get(f"/api/visualize/share/{tok}").status_code == 404
    assert ali.get(f"/api/visualize/projects/{pid}").json()["share_url"] is None
    new = ali.post(f"/api/visualize/projects/{pid}/share").json()["share_url"].split("t=")[1]  # sending again: a new link
    assert new != tok and client().get(f"/api/visualize/share/{new}").status_code == 200
    assert client().get(f"/api/visualize/share/{tok}").status_code == 404


def test_a_client_link_can_be_switched_off(owner, engine):
    ali, pid, tok, _ = made(owner, engine)
    assert ali.delete(f"/api/visualize/projects/{pid}/share").json()["share_url"] is None
    assert client().get(f"/api/visualize/share/{tok}").status_code == 404
    assert client().get(f"/api/visualize/share/{tok}/files/photo.jpg").status_code == 404


def test_a_link_made_before_links_ran_out_counts_from_the_clients_first_day(owner, engine):
    ali, pid, tok, _ = made(owner, engine)
    p = P._read(pid)
    p.pop("share_made")
    P._write(p)
    assert client().get(f"/api/visualize/share/{tok}").status_code == 200  # made today
    p["created"] = "2026-01-01T00:00:00+00:00"
    P._write(p)
    assert client().get(f"/api/visualize/share/{tok}").status_code == 404


def test_another_company_cannot_switch_a_link_off(owner, engine):
    _, pid, tok, _ = made(owner, engine)
    assert client("boss@other.test").delete(f"/api/visualize/projects/{pid}/share").status_code == 404
    assert client().get(f"/api/visualize/share/{tok}").status_code == 200


# ─── Feedback ────────────────────────────────────────────────────────────────

def test_feedback_reaches_the_owner(owner):
    boss = join(trial(owner)["link"])
    assert boss.post("/api/visualize/feedback", json={"text": "  Nice! But <b>slow</b>  "}).status_code == 200
    f = owner.get("/api/visualize/owner/credits").json()["feedback"]
    assert f[0]["company"] == "Kayu Kabinet" and f[0]["who"] == "boss@kayu.test" and f[0]["text"] == "Nice! But <b>slow</b>"


def test_feedback_needs_words_and_a_login(owner):
    assert client("ali@mine.test").post("/api/visualize/feedback", json={"text": "   "}).status_code == 400
    assert client().post("/api/visualize/feedback", json={"text": "hi"}).status_code == 401
    assert owner.get("/api/visualize/owner/credits").json()["feedback"] == []


def test_long_feedback_is_cut_and_the_newest_comes_first(owner):
    ali = client("ali@mine.test")
    ali.post("/api/visualize/feedback", json={"text": "first"})
    ali.post("/api/visualize/feedback", json={"text": "x" * 5000})
    f = owner.get("/api/visualize/owner/credits").json()["feedback"]
    assert len(f[0]["text"]) == 2000 and f[1]["text"] == "first"


def test_only_the_owner_reads_feedback(owner):
    client("ali@mine.test").post("/api/visualize/feedback", json={"text": "secret"})
    for who in ("ali@mine.test", "boss@other.test"):
        assert "secret" not in client(who).get("/api/visualize/owner/credits").text


# ─── The pages ───────────────────────────────────────────────────────────────

def test_the_join_page_and_the_samples_open_without_a_login():
    c = client()
    assert c.get("/visualize/join.html").status_code == 200
    r = c.get("/visualize/i18n.js")  # the join page needs it before anyone is logged in
    assert r.status_code == 200 and "javascript" in r.headers["content-type"] and "root.I18N" in r.text
    assert c.get("/visualize/login.html").status_code == 200
    r = c.get("/visualize/samples/old-kitchen.jpg")
    assert r.status_code == 307  # behind the login like the rest
    assert client("ali@mine.test").get("/visualize/samples/old-kitchen.jpg").status_code == 200


def test_an_ended_trial_counts_no_picture_even_past_the_login(owner, monkeypatch):
    """A safety net behind the login check: the count itself refuses too."""
    join(trial(owner)["link"])
    owner.put("/api/visualize/owner/company/kayu-kabinet", json={"trial_end": True})
    with pytest.raises(Exception) as e:
        A.reserve_picture("kayu-kabinet", "openai")
    assert e.value.status_code == 403 and "ended" in e.value.detail
    assert A.trial_used(A.load()["companies"]["kayu-kabinet"]) == 0
