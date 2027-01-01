"""The visualizer's logins, its picture limit, and the two ways the server runs.

On the office network (main.py as it is) the login covers the visualizer only, so
the tablets and the clients' quote pages keep working. Online
(STATIC_TRACE_LOGIN=everything, see testing_modes.Online) the login covers
everything and each company sees only its own. Engines here are stand-ins; nothing
is sent anywhere and nothing is charged.

Run from the repo root:  python -m pytest backend/test_visualize_online.py
"""

import asyncio
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import time

from urllib.parse import quote

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.pop("VIZ_AUTH", None)  # logins on, as on a real server

from backend import main, visualize as V, visualize_auth as A, visualize_credits as C, visualize_projects as P  # noqa: E402
from backend.testing_modes import Office, Online  # noqa: E402

PASSWORD = "a-test-password"
HASH = A.hash_password(PASSWORD)  # slow on purpose, so once


def _photo() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), "#b08040").save(buf, "JPEG")
    return buf.getvalue()


PICTURE = {"mode": "live", "model": "stand-in",
           "image": "data:image/jpeg;base64," + base64.b64encode(_photo()).decode()}


@pytest.fixture(autouse=True)
def scratch(tmp_path, monkeypatch):
    """Scratch accounts, clients and Studio data, and no keys."""
    monkeypatch.setattr(A, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(A, "ACCOUNTS", str(tmp_path / "accounts.json"))
    monkeypatch.setattr(A, "SECRET_FILE", str(tmp_path / "session.key"))
    monkeypatch.setattr(A, "_fails", {})
    monkeypatch.setattr(P, "PROJECTS_DIR", str(tmp_path / "visualizer"))
    db = tmp_path / "projects_db.json"
    shutil.copyfile(main.DB_PATH, db)
    monkeypatch.setattr(main, "DB_PATH", str(db))
    for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "VIZ_AUTH", "VIZ_SECURE_COOKIE"):
        monkeypatch.delenv(key, raising=False)
    companies = {"alpha": {"name": "Alpha", "quota": 1}, "bravo": {"name": "Bravo", "quota": 50},
                 "free": {"name": "No limit", "quota": None}}
    A.save({"companies": companies,
            "users": {f"{who}@{c}.test": {"company": c, "name": who, "role": "admin" if who == "boss" else "sales",
                                          "password": HASH} for c in companies for who in ("boss", "sales")}})


@pytest.fixture
def engines(monkeypatch):
    """Stand-in engines. Each makes a picture after a moment, or does what `does` says."""
    does = {"result": PICTURE, "wait": 0.0, "charge": False, "fail": None, "made": []}

    async def make(engine, charged=lambda usd: None):
        await asyncio.sleep(does["wait"])
        does["made"].append(engine)
        if does["charge"]:
            charged(None)
        if does["fail"]:
            raise does["fail"]
        return dict(does["result"])

    async def comfy(*args, **kwargs):
        return await make("comfyui")

    async def gemini(data, prompt, quality, mask, charged=lambda usd: None):
        return await make("gemini", charged)

    monkeypatch.setattr(V, "_comfyui_edit", comfy)
    monkeypatch.setattr(V, "_gemini_edit", gemini)
    return does  # OpenAI's is left real: without a key it only makes the demo picture


def login_page(back_to: str) -> str:
    """The login page, coming back to back_to afterwards."""
    return "/visualize/login.html?next=" + quote(back_to, safe="")


def login(client: TestClient, email: str) -> TestClient:
    r = client.post("/api/visualize/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return client


@pytest.fixture
def office():
    with Office(follow_redirects=False) as c:
        yield c


@pytest.fixture
def online():
    with Online(follow_redirects=False) as c:
        yield c


def ask(client: TestClient, **form):
    return client.post("/api/visualize", files={"photo": ("a.jpg", _photo(), "image/jpeg")},
                       data={"local_model": "qwen_edit", "provider": "comfyui", "consent_cloud": "true", **form})


def used(company: str) -> int:
    return (A.load()["companies"][company].get("usage") or {}).get(A.month(), 0)


# ─── 1. The office server ────────────────────────────────────────────────────

@pytest.mark.parametrize("method,path", [
    ("POST", "/quote"), ("GET", "/api/projects"), ("GET", "/api/catalog"), ("GET", "/api/projects/QT-816BB0DC"),
    ("GET", "/studio/"), ("GET", "/portal/"), ("GET", "/view/QT-816BB0DC"), ("GET", "/pdf/QT-NONE"), ("GET", "/health"),
])
def test_the_tablets_and_clients_need_no_login_on_the_office_server(office, method, path):
    r = office.request(method, path, json={} if method == "POST" else None)
    assert r.status_code not in (401, 403), (path, r.status_code)
    assert "login.html" not in r.headers.get("location", "")


@pytest.mark.parametrize("path", ["/visualize", "/visualize/", "/visualize/index.html", "/visualize/measure.html",
                                  "/visualize/i18n.js.bak", "/visualize/i18n.jsx", "/visualize/join.html/x", "/visualize/samples/old-kitchen.jpg",
                                  "/visualize/login.html/", "/visualize/view.html.bak"])
def test_the_visualizers_pages_ask_for_a_login(office, online, path):
    for client in (office, online):
        r = client.get(path)
        assert r.status_code == 307 and r.headers["location"] == login_page(path), (path, r.status_code)


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/visualize/options"), ("GET", "/api/visualize/projects"), ("POST", "/api/visualize"),
    ("POST", "/api/visualize/auto-mask"), ("POST", "/api/visualize/tap-photo"), ("POST", "/api/visualize/tap"), ("GET", "/api/visualize/jobs/abc"), ("PUT", "/api/visualize/auth/sales-engine"),
])
def test_the_visualizers_api_asks_for_a_login(office, online, method, path):
    for client in (office, online):
        assert client.request(method, path).status_code == 401, path


def test_the_login_page_and_the_clients_view_page_are_open(office, online):
    for client in (office, online):
        assert client.get("/visualize/login.html").status_code == 200
        assert client.get("/visualize/view.html").status_code == 200
        assert client.get("/api/visualize/share/" + "x" * 16).status_code == 404
        assert client.get("/health").status_code == 200


def test_options_and_mask_ask_for_a_login_even_without_the_gate(monkeypatch):
    """The routes check for themselves, so a fooled or forgotten gate opens nothing."""
    from fastapi import FastAPI
    bare = FastAPI()
    bare.include_router(V.router)
    c = TestClient(bare)
    assert c.get("/api/visualize/options").status_code == 401
    assert c.post("/api/visualize/auto-mask", files={"photo": ("a.jpg", _photo(), "image/jpeg")}).status_code == 401
    assert c.get("/api/visualize/projects").status_code == 401


# ─── 2. Online: everything behind the login, each company its own ──────────────

# What stays open online: a client's own link (and the page that shows it), a
# tablet's first set-up, the app download, the health check.
OPEN_ONLINE = {"/c/{token}", "/api/client/{token}", "/api/client/{token}/deposit", "/api/client/{token}/pdf",
               "/api/client/{token}/picture/{n}", "/api/client/{token}/pictures", "/api/client/{token}/ai/{n}",
               "/api/client/{token}/before", "/setup", "/setup/{filename}", "/download/apk", "/health",
               "/portal",  # the proposal page itself: it shows nothing without a client's link
               "/"}  # the landing page for a visitor; the front page only once logged in


def test_online_every_office_route_asks_for_a_login(online):
    office_routes = sorted({r.path for r in main.app.routes if getattr(r, "path", "")
                            and not r.path.startswith(("/visualize", "/api/visualize"))} - OPEN_ONLINE)
    assert "/api/projects" in office_routes and "/quote" in office_routes and "/studio" in office_routes
    for path in office_routes:
        url = path.replace("{quote_id}", "QT-816BB0DC").replace("{n}", "0").replace("{filename}", "x")
        for method in ("GET", "POST", "PUT"):
            for u in (url, url + "/", url + "/index.html"):
                r = online.request(method, u, json={})
                if method == "GET" and not u.startswith("/api/"):
                    assert r.status_code == 307 and r.headers["location"].startswith("/visualize/login.html?next="), (u, r.status_code)
                else:
                    assert r.status_code == 401, (method, u, r.status_code)


def test_a_login_from_another_company_cannot_reach_quotes_or_prices_online(online):
    login(online, "sales@bravo.test")
    assert online.get("/api/projects").json() == []  # the office's quotes are its owner's
    assert online.get("/api/projects/QT-816BB0DC").status_code == 404
    assert online.put("/api/projects/QT-816BB0DC", json={"total_price": 1}).status_code == 404
    assert online.get("/pdf/QT-816BB0DC").status_code == 404
    assert online.put("/api/catalog", json={"cabinets": {"base_600": 1}}).status_code == 403  # a salesperson


def test_online_the_studio_and_the_sales_app_need_a_login(online):
    for path in ("/studio/", "/studio/three.min.js", "/sales/", "/visualize/measure.html"):
        assert online.get(path).status_code == 307, path
    if os.path.isfile(main.LANDING_PAGE):  # the main address: what Static Trace is, and "Log in"
        assert online.get("/").status_code == 200 and "/landing/assets/" in online.get("/").text
    login(online, "sales@bravo.test")
    for path in ("/studio/", "/studio/three.min.js", "/visualize/measure.html"):
        assert online.get(path).status_code == 200, path


def test_online_the_front_page_shows_the_whole_system(online, office):
    login(online, "sales@bravo.test")
    page = online.get("/")
    assert page.status_code == 200
    for link in ('href="/sales/"', 'href="/visualize/"', 'href="/studio/"'):
        assert link in page.text
    assert office.get("/").headers["location"] == "/studio"  # the office keeps its own front page


def test_a_login_says_where_to_go_after(online, office):
    r = online.post("/api/visualize/auth/login", json={"email": "sales@bravo.test", "password": PASSWORD})
    assert r.json() == {"ok": True, "everywhere": True}
    r = office.post("/api/visualize/auth/login", json={"email": "sales@bravo.test", "password": PASSWORD})
    assert r.json() == {"ok": True, "everywhere": False}


def test_online_it_does_not_run_without_logins():
    r = subprocess.run([sys.executable, "-c", "import backend.main"], cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "VIZ_AUTH": "off", "STATIC_TRACE_LOGIN": "everything",
                            "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode != 0 and "VIZ_AUTH=off" in r.stderr


def test_clients_belong_to_one_company(online):
    login(online, "sales@alpha.test")
    pid = online.post("/api/visualize/projects", files={"photo": ("a.jpg", _photo(), "image/jpeg")},
                      data={"client": "Client One"}).json()["id"]
    with Online() as other:
        login(other, "boss@bravo.test")
        assert other.get("/api/visualize/projects").json() == []
        for r in (other.get(f"/api/visualize/projects/{pid}"), other.delete(f"/api/visualize/projects/{pid}"),
                  other.patch(f"/api/visualize/projects/{pid}", json={"client": "x"}),
                  other.get(f"/api/visualize/projects/{pid}/files/photo.jpg"),
                  other.post(f"/api/visualize/projects/{pid}/share"), ask(other, project_id=pid)):
            assert r.status_code == 404
    assert online.get(f"/api/visualize/projects/{pid}").json()["client"] == "Client One"


# ─── 4. Getting round the login ──────────────────────────────────────────────

@pytest.mark.parametrize("server", [Office, Online], ids=["office", "online"])
def test_a_made_up_host_header_opens_nothing(server, monkeypatch):
    """Older Starlette rebuilds request.url from the Host header, so it must not
    decide what is open (CVE-2026-48710). Here request.url gives what such a
    header would: the open page /health."""
    import starlette.requests
    from starlette.datastructures import URL
    monkeypatch.setattr(starlette.requests.HTTPConnection, "url", property(lambda self: URL("http://x/health?/api/visualize")))
    c = server(follow_redirects=False)
    assert c.get("/api/visualize/projects", headers={"Host": "x/health?"}).status_code == 401
    assert c.get("/visualize/measure.html", headers={"Host": "x/health?"}).headers["location"] == login_page("/visualize/measure.html")
    login(c, "sales@bravo.test")
    assert c.get("/api/visualize/projects").status_code == 200


CREDITS_PAGE = ["/visualize/credits.html", "/visualize/CREDITS.HTML", "/visualize/Credits.html", "/visualize/credits.html.",
                "/visualize/credits.html%20", "/visualize//credits.html", "/visualize/./credits.html", "/visualize/credits.html::$DATA",
                "/visualize/credits", "/visualize/credits.htm", "/visualize/credits.html/", "/visualize/%63redits.html"]


@pytest.mark.parametrize("who", ["sales@bravo.test", "boss@bravo.test"])
def test_nobody_but_the_owner_gets_the_credits_page_by_any_name(office, online, who):
    for client in (office, online):
        login(client, who)
        for path in CREDITS_PAGE:
            r = client.get(path)
            assert r.status_code == 404 and "credit" not in r.text.lower(), (path, r.status_code)
        assert client.get("/api/visualize/owner/credits").status_code == 403
        page = client.get("/visualize/").text
        assert 'id="creditsLink"' in page and client.get("/api/visualize/auth/me").json()["owner"] is False  # the link stays hidden


def test_logged_out_the_credits_page_asks_for_a_login(office, online):
    for client in (office, online):
        for path in CREDITS_PAGE[:3]:
            r = client.get(path)
            assert r.status_code == 307 and r.headers["location"] == login_page(path), path


def test_the_owner_gets_the_credits_page(office, online):
    data = A.load()
    data["users"]["boss@free.test"]["owner"] = True
    A.save(data)
    for client in (office, online):
        login(client, "boss@free.test")
        r = client.get("/visualize/credits.html")
        assert r.status_code == 200 and "AI credits" in r.text and r.headers["cache-control"] == "no-store"
        assert client.get("/visualize/CREDITS.HTML").status_code == 404  # only by its one name
        assert client.get("/api/visualize/owner/credits").status_code == 200


def test_with_logins_off_your_own_pc_has_it(monkeypatch):
    monkeypatch.setenv("VIZ_AUTH", "off")
    r = TestClient(main.app).get("/visualize/credits.html")
    assert r.status_code == 200 and "AI credits" in r.text


def test_a_damaged_login_cookie_is_just_logged_out(office, online):
    bad = base64.urlsafe_b64encode("a@b|9999999999|x|é".encode()).decode()
    for cookie in (bad, "nonsense", "", bad[:7]):
        for client in (office, online):
            r = client.get("/api/visualize/projects", headers={"Cookie": f"viz_session={cookie}"})
            assert r.status_code == 401, (cookie, r.status_code)


def test_a_made_up_session_is_refused(online):
    text = f"boss@bravo.test|{int(time.time()) + 999}|{HASH[-12:]}"
    fake = base64.urlsafe_b64encode(f"{text}|{'0' * 64}".encode()).decode()
    assert online.get("/api/visualize/projects", headers={"Cookie": f"viz_session={fake}"}).status_code == 401


# ─── 3. The picture limit and the paid engines ───────────────────────────────

def test_pictures_started_together_cannot_pass_the_limit(online, engines):
    engines["wait"] = 0.4
    login(online, "sales@alpha.test")  # limit: 1
    answers = [ask(online, background="true") for _ in range(5)]
    assert [r.status_code for r in answers] == [200, 429, 429, 429, 429]
    assert "used up" in answers[1].json()["detail"]
    job = answers[0].json()["job"]
    for _ in range(50):
        if online.get(f"/api/visualize/jobs/{job}").json()["status"] != "running":
            break
        time.sleep(0.1)
    assert online.get(f"/api/visualize/jobs/{job}").json()["status"] == "done"
    assert engines["made"] == ["comfyui"] and used("alpha") == 1


def test_a_picture_that_failed_is_given_back(online, engines):
    login(online, "sales@alpha.test")
    engines["fail"] = HTTPException(status_code=502, detail="ComfyUI failed")
    assert ask(online).status_code == 502
    assert used("alpha") == 0
    engines["fail"] = None
    assert ask(online).status_code == 200
    assert used("alpha") == 1
    assert ask(online).status_code == 429


def test_a_refused_request_is_not_counted(online, engines):
    login(online, "sales@alpha.test")
    assert ask(online, style="no-such-style").status_code == 400
    assert ask(online, quality="huge").status_code == 400
    assert ask(online, project_id="abcdefghij").status_code == 404
    assert used("alpha") == 0 and engines["made"] == []


def test_a_demo_picture_is_not_counted(online, engines):
    login(online, "boss@alpha.test")
    r = ask(online, provider="openai")  # no key on the server: the demo, as before
    assert r.status_code == 200 and r.json()["mode"] == "demo"
    assert used("alpha") == 0


def allow(company, *engine_names):
    """Switched on, with plenty of credit (the credit's own limits: test_visualize_credits.py)."""
    data = A.load()
    data["companies"][company]["engines"] = list(engine_names)
    A.save(data)
    state = C._read()
    state["engines"] = {e: {"left": 100} for e in engine_names}
    state["limits"].update(per_day_usd=100, per_person_per_day=100)
    C._save(state)


def test_a_picture_that_was_charged_counts_even_if_it_is_lost(online, engines, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    allow("alpha", "gemini")
    login(online, "boss@alpha.test")
    engines.update(charge=True, fail=RuntimeError("could not paste it back"))
    job = ask(online, provider="gemini", background="true").json()["job"]
    time.sleep(0.3)
    assert online.get(f"/api/visualize/jobs/{job}").json()["status"] == "error"
    assert used("alpha") == 1
    assert ask(online, provider="gemini").status_code == 429


def test_a_client_deleted_while_the_picture_is_made_still_counts(online, engines, monkeypatch):
    login(online, "sales@alpha.test")
    pid = online.post("/api/visualize/projects", files={"photo": ("a.jpg", _photo(), "image/jpeg")},
                      data={"client": "x"}).json()["id"]
    engines["wait"] = 0.4
    job = ask(online, project_id=pid, background="true").json()["job"]
    online.delete(f"/api/visualize/projects/{pid}")
    time.sleep(0.8)
    assert online.get(f"/api/visualize/jobs/{job}").json()["status"] == "error"
    assert used("alpha") == 1


def test_a_paid_engine_is_switched_on_by_the_servers_owner_only(online, engines, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    allow("alpha", "gemini")  # there is credit, and another company may use it
    login(online, "boss@bravo.test")
    assert online.get("/api/visualize/auth/me").json()["engines"] == ["comfyui", "openai"]  # openai: no key, only a demo
    r = ask(online, provider="gemini")
    assert r.status_code == 403 and r.json()["detail"] == A.NOT_SWITCHED_ON
    assert online.put("/api/visualize/auth/sales-engine", json={"engine": "gemini"}).status_code == 403
    assert engines["made"] == [] and used("bravo") == 0

    allow("bravo", "gemini")
    assert online.get("/api/visualize/auth/me").json()["engines"] == ["comfyui", "openai", "gemini"]
    assert ask(online, provider="gemini").status_code == 200
    assert online.put("/api/visualize/auth/sales-engine", json={"engine": "gemini"}).status_code == 200
    with Online() as sales:
        login(sales, "sales@bravo.test")
        assert ask(sales, provider="comfyui").json()["provider"] == "gemini"  # what their admin picked
        allow("bravo")  # taken away again: back to the free engine
        assert ask(sales, provider="gemini").json()["provider"] == "comfyui"


def test_the_companys_own_admin_cannot_switch_one_on_by_any_request(online, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    login(online, "boss@bravo.test")
    online.put("/api/visualize/auth/sales-engine", json={"engine": "comfyui", "engines": ["gemini"], "quota": 9999})
    c = A.load()["companies"]["bravo"]
    assert not c.get("engines") and c["quota"] == 50


def test_a_paid_engine_needs_a_monthly_limit(online, engines, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    allow("free", "gemini")
    login(online, "boss@free.test")
    r = ask(online, provider="gemini")
    assert r.status_code == 403 and "monthly limit" in r.json()["detail"]
    assert engines["made"] == []
    assert ask(online, provider="comfyui").status_code == 200  # the free engine may be unlimited


def test_a_salesperson_cannot_change_the_engine(online):
    login(online, "sales@bravo.test")
    assert online.put("/api/visualize/auth/sales-engine", json={"engine": "comfyui"}).status_code == 403


# ─── The login tool ──────────────────────────────────────────────────────────

@pytest.fixture
def tool(tmp_path, monkeypatch, capsys):
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    import visualize_admin as T
    monkeypatch.setattr(T.A, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(T.A, "ACCOUNTS", str(tmp_path / "accounts.json"))

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["viz-admin", *args])
        T.main()
        return capsys.readouterr().out
    run.module = T
    return run


def test_the_tool_switches_paid_engines_on_and_off(tool):
    tool("allow", "bravo", "gemini")
    assert A.load()["companies"]["bravo"]["engines"] == ["gemini"]
    assert "paid engines on: gemini" in tool("list")
    tool("disallow", "bravo", "gemini")
    assert A.load()["companies"]["bravo"]["engines"] == []
    assert "switched on" in tool("engine", "bravo", "openai")  # choosing it for the salespeople switches it on too
    bravo = A.load()["companies"]["bravo"]
    assert bravo["sales_engine"] == "openai" and bravo["engines"] == ["openai"]
    assert "No monthly limit" in tool("allow", "free", "gemini")


def test_pictures_counted_while_a_password_is_typed_are_kept(tool, monkeypatch):
    def typed():
        A.reserve_picture("bravo", "comfyui")  # someone makes a picture meanwhile
        return "another-password"
    monkeypatch.setattr(tool.module, "ask_password", typed)
    tool("add-user", "bravo", "new@bravo.test")
    assert used("bravo") == 1
    assert "new@bravo.test" in A.load()["users"]


def test_the_accounts_file_holds_no_plain_password(tmp_path):
    text = (tmp_path / "accounts.json").read_text()
    assert PASSWORD not in text and json.loads(text)["users"]["boss@alpha.test"]["password"].startswith("scrypt$")
