"""One login for everything (STATIC_TRACE_LOGIN=everything): the Studio, the sales
app, the quotes and the price list sit behind the same company logins as the
visualizer, each company sees only its own, and a client opens their proposal from
a link nobody can guess. Without the setting the office works as before.

Run from the repo root:  python -m pytest backend/test_one_login.py
"""

import base64
import io
import os
import re
import sys
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("VIZ_AUTH", None)

from backend import main, visualize_auth as A  # noqa: E402

PASSWORD = "a-test-password"
HASH = A.hash_password(PASSWORD)


@pytest.fixture(autouse=True)
def scratch(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(A, "DATA_DIR", str(data))
    monkeypatch.setattr(A, "ACCOUNTS", str(data / "accounts.json"))
    monkeypatch.setattr(A, "SECRET_FILE", str(data / "session.key"))
    monkeypatch.setattr(A, "_fails", {})
    for name, folder in (("DB_PATH", "projects_db.json"), ("PDF_DIR", "pdfs"), ("PLAN_DIR", "plans"),
                         ("PICTURE_DIR", "pictures"), ("WALL_PHOTO_DIR", "wall_photos")):
        monkeypatch.setattr(main, name, str(tmp_path / folder))
    monkeypatch.setattr(main, "catalogs", main.catalog_lib.CatalogStore(tmp_path / "catalog_store"))
    monkeypatch.setattr(main, "_company_catalogs", {})
    monkeypatch.setattr(main, "_pdf_store", {})
    monkeypatch.setenv("STATIC_TRACE_LOGIN", "everything")
    monkeypatch.delenv("CATALOG_ADMIN_KEY", raising=False)
    A.save({"companies": {"mine": {"name": "Unipact", "quota": 100}, "kayu": {"name": "Kayu Kabinet", "quota": 50}},
            "users": {"me@mine.test": {"company": "mine", "name": "Owner", "role": "admin", "password": HASH, "owner": True},
                      "ali@mine.test": {"company": "mine", "name": "Ali", "role": "sales", "password": HASH},
                      "boss@kayu.test": {"company": "kayu", "name": "Boss", "role": "admin", "password": HASH},
                      "siti@kayu.test": {"company": "kayu", "name": "Siti", "role": "sales", "password": HASH}}})


def client(email=None) -> TestClient:
    c = TestClient(main.app, follow_redirects=False)
    if email:
        r = c.post("/api/visualize/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
    return c


def _picture() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (160, 100), "#c9a24f").save(buf, "JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def quote_body(quote_id, client_name="Puan Aminah", pictures=False):
    body = {"quote_id": quote_id, "client_name": client_name,
            "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150},
            "placed_cabinets": [{"cabinet_type": "base_800", "label": "Base 800", "width_mm": 800, "height_mm": 850, "depth_mm": 600}]}
    if pictures:
        body["design_images"] = [_picture()]
    return body


def send(c, quote_id, **more):
    r = c.post("/quote", json=quote_body(quote_id, **more))
    assert r.status_code == 200, r.text
    return r.json()


def login_page(back_to):
    return "/visualize/login.html?next=" + quote(back_to, safe="")


def base_800_price(quote_json) -> float:
    return next(li["unit_price"] for li in quote_json["line_items"] if "800" in li["description"])


# ─── Logged out ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/studio/", "/studio/index.html", "/sales/", "/view/QT-MINE-1", "/pictures/QT-MINE-1",
                                  "/pdf/QT-MINE-1", "/visualize/", "/setupx", "/download/apk/x", "/healthy"])
def test_every_page_asks_for_a_login_and_comes_back(path):
    r = client().get(path)
    assert r.status_code == 307 and r.headers["location"] == login_page(path), (path, r.status_code, r.headers.get("location"))


def test_the_way_back_keeps_what_was_asked():
    r = client().get("/studio/?project=QT-1&x=a b")
    assert r.headers["location"] == login_page("/studio/?project=QT-1&x=a%20b")


@pytest.mark.parametrize("method,path", [("GET", "/api/projects"), ("GET", "/api/projects/QT-MINE-1"), ("GET", "/api/catalog"),
                                         ("GET", "/api/catalog/versions"), ("PUT", "/api/catalog"), ("POST", "/quote"),
                                         ("PUT", "/api/projects/QT-MINE-1"), ("POST", "/api/projects/QT-MINE-1/deposit"),
                                         ("POST", "/api/projects/QT-MINE-1/client-link"), ("GET", "/api/export/QT-MINE-1/dxf"),
                                         ("GET", "/api/export/QT-MINE-1/cutlist"), ("POST", "/api/projects/QT-MINE-1/pictures"),
                                         ("GET", "/api/projects/QT-MINE-1/picture/1"), ("GET", "/api/visualize/options")])
def test_every_api_asks_for_a_login(method, path):
    assert client().request(method, path, json={}).status_code == 401


@pytest.mark.parametrize("path", ["/health", "/visualize/login.html", "/visualize/join.html", "/visualize/i18n.js", "/portal/",
                                  "/setup", "/download/apk", "/c/" + "x" * 22, "/api/client/" + "x" * 22])
def test_what_stays_open(path):
    """A client's own link (unknown here: 404), the pages to log in, a tablet's set-up."""
    assert client().get(path).status_code not in (401, 307), path


# ─── The main address: the landing page for a visitor, the front page once logged in ───

built = pytest.mark.skipif(not os.path.isfile(main.LANDING_PAGE), reason="landing page not built (npm run build:landing)")


@built
def test_a_visitor_gets_the_landing_page_at_the_main_address():
    r = client().get("/", headers={"host": "statictrace.example"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.headers["cache-control"] == "no-cache"
    assert 'id="root"' in r.text and "__ORIGIN__" not in r.text
    assert 'content="http://statictrace.example/landing/og.jpg"' in r.text  # full address for link previews
    assert "/landing/assets/" in r.text


def test_logged_in_the_main_address_is_the_front_page():
    r = client("ali@mine.test").get("/")
    assert r.status_code == 200
    with open(main.HOME_PAGE, "rb") as f:
        assert r.content == f.read()


def test_a_switched_off_company_gets_the_landing_page_not_the_front_page():
    c = client("boss@kayu.test")
    data = A.load()
    data["companies"]["kayu"]["disabled"] = True
    A.save(data)
    r = c.get("/")
    assert r.status_code in (200, 307)
    with open(main.HOME_PAGE, "rb") as f:
        assert r.content != f.read()


def test_without_the_landing_page_built_a_visitor_goes_to_the_login(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "LANDING_PAGE", str(tmp_path / "not-built.html"))
    r = client().get("/")
    assert r.status_code == 307 and r.headers["location"] == login_page("/")


@built
def test_the_landing_pages_files_open_without_a_login():
    page = client().get("/").text
    files = re.findall(r'(?:src|href)="(/landing/[^"]+)"', page)
    assert files
    for path in files + ["/landing/og.jpg"]:
        assert client().get(path).status_code == 200, path


@pytest.mark.parametrize("path", ["/landing/", "/landing", "/landing/index.html", "/landingx",
                                  "/landing/assets/more/x.js", "/landing/x.js"])
def test_nothing_else_opens_next_to_the_landing_page(path):
    r = client().get(path)
    assert r.status_code == 307 and r.headers["location"] == login_page(path), (path, r.status_code)


def test_in_the_office_mode_the_main_address_is_still_the_studio(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    r = client().get("/")
    assert r.status_code == 307 and r.headers["location"] == "/studio"


# ─── Each company its own ────────────────────────────────────────────────────

def test_each_company_sees_only_its_own_quotes():
    me, kayu = client("me@mine.test"), client("boss@kayu.test")
    send(me, "QT-MINE-1", pictures=True)
    send(kayu, "QT-KAYU-1")
    os.makedirs(main.PLAN_DIR, exist_ok=True)  # the floor plan the room was read from
    Image.new("RGB", (20, 20), "white").save(os.path.join(main.PLAN_DIR, "QT-MINE-1.png"))
    assert [p["quote_id"] for p in me.get("/api/projects").json()] == ["QT-MINE-1"]
    assert [p["quote_id"] for p in kayu.get("/api/projects").json()] == ["QT-KAYU-1"]
    assert [p["quote_id"] for p in client("ali@mine.test").get("/api/projects").json()] == ["QT-MINE-1"]  # the whole company
    for method, path in (("GET", "/api/projects/QT-MINE-1"), ("PUT", "/api/projects/QT-MINE-1"), ("POST", "/api/projects/QT-MINE-1/deposit"),
                         ("POST", "/api/projects/QT-MINE-1/client-link"), ("GET", "/api/projects/QT-MINE-1/picture/1"),
                         ("GET", "/api/export/QT-MINE-1/dxf"), ("GET", "/api/export/QT-MINE-1/cutlist"), ("GET", "/pdf/QT-MINE-1"),
                         ("GET", "/pictures/QT-MINE-1"), ("GET", "/api/projects/QT-MINE-1/plan.png")):
        assert kayu.request(method, path, json={"client_name": "taken"}).status_code == 404, path
    assert kayu.post("/api/projects/QT-MINE-1/pictures", json={"images": [_picture()]}).status_code == 404
    for path in ("/api/projects/QT-MINE-1", "/api/projects/QT-MINE-1/picture/1", "/api/export/QT-MINE-1/dxf", "/pdf/QT-MINE-1",
                 "/pictures/QT-MINE-1", "/api/projects/QT-MINE-1/plan.png"):
        assert me.get(path).status_code == 200, path
    p = me.get("/api/projects/QT-MINE-1").json()
    assert p["company"] == "mine" and p["made_by"] == "me@mine.test" and p["deposit_paid"] == 0


def test_quotes_from_before_the_logins_belong_to_the_owners_company():
    main._save_projects_db({"QT-OLD-1": {"quote_id": "QT-OLD-1", "client_name": "Old client", "created_at": "2026-11-01T00:00:00Z"}})
    assert [p["quote_id"] for p in client("ali@mine.test").get("/api/projects").json()] == ["QT-OLD-1"]
    assert client("boss@kayu.test").get("/api/projects").json() == []
    assert client("boss@kayu.test").get("/api/projects/QT-OLD-1").status_code == 404


def test_another_companys_quote_number_cannot_be_taken():
    send(client("me@mine.test"), "QT-MINE-1")
    r = client("boss@kayu.test").post("/quote", json=quote_body("QT-MINE-1", client_name="Someone else"))
    assert r.status_code == 409
    assert main._load_projects_db()["QT-MINE-1"]["client_name"] == "Puan Aminah"


def test_sending_a_quote_again_keeps_its_link_and_company():
    me = client("me@mine.test")
    first = send(me, "QT-MINE-1")
    again = send(client("ali@mine.test"), "QT-MINE-1", client_name="Puan Aminah binti Ali")
    assert again["client_url"] == first["client_url"] and main._load_projects_db()["QT-MINE-1"]["company"] == "mine"


def test_the_studio_cannot_move_a_quote_to_another_company():
    me = client("me@mine.test")
    send(me, "QT-MINE-1")
    me.put("/api/projects/QT-MINE-1", json={"company": "kayu", "client_token": "x" * 22, "style": "nordic"})
    stored = main._load_projects_db()["QT-MINE-1"]
    assert stored["company"] == "mine" and stored["client_token"] != "x" * 22 and stored["style"] == "nordic"


# ─── Each company its own price list ─────────────────────────────────────────

def _price_list_with(c, base_800):
    doc = c.get("/api/catalog").json()
    body = {k: v for k, v in doc.items() if k in main.catalog_lib.default_catalog().model_dump()}
    for module in body["modules"]:
        if module["type"] == "base_800":
            module["price"] = base_800
    body["base_version"] = doc["version"]
    return body


def test_each_company_has_its_own_price_list():
    me, kayu, siti = client("me@mine.test"), client("boss@kayu.test"), client("siti@kayu.test")
    sample = base_800_price(send(kayu, "QT-KAYU-1"))
    assert kayu.get("/api/catalog").json()["is_placeholder"] is True  # a new company starts from the sample
    assert me.put("/api/catalog", json=_price_list_with(me, 999.0)).status_code == 200
    assert base_800_price(send(me, "QT-MINE-1")) == 999.0
    assert base_800_price(send(kayu, "QT-KAYU-2")) == sample  # not theirs
    assert siti.put("/api/catalog", json=_price_list_with(siti, 1.0)).status_code == 403  # a salesperson can't
    assert kayu.put("/api/catalog", json=_price_list_with(kayu, 555.0)).status_code == 200
    assert base_800_price(send(siti, "QT-KAYU-3")) == 555.0
    assert base_800_price(send(me, "QT-MINE-2")) == 999.0
    assert me.get("/api/catalog/versions").json()["current"] == 2 and kayu.get("/api/catalog/versions").json()["current"] == 2


def test_the_owners_company_keeps_the_offices_price_list():
    office = main.catalogs.current().model_dump(mode="json")
    office["name"] = "The office's own"
    main.catalogs.save(office, None)  # version 2, made before the logins
    mine = client("me@mine.test").get("/api/catalog").json()
    assert (mine["version"], mine["name"]) == (2, "The office's own")
    assert client("boss@kayu.test").get("/api/catalog").json()["version"] == 1  # another company: the sample


def test_in_this_mode_the_admin_key_is_not_what_locks_prices(monkeypatch):
    monkeypatch.setenv("CATALOG_ADMIN_KEY", "s3cret")
    kayu, siti = client("boss@kayu.test"), client("siti@kayu.test")
    assert kayu.get("/api/catalog").json()["requires_admin_key"] is False
    assert kayu.put("/api/catalog", json=_price_list_with(kayu, 444.0)).status_code == 200
    assert siti.put("/api/catalog", json=_price_list_with(siti, 1.0), headers={"X-Admin-Key": "s3cret"}).status_code == 403


# ─── The client's link ───────────────────────────────────────────────────────

def test_the_client_opens_their_proposal_from_the_link_without_a_login():
    me = client("me@mine.test")
    link = send(me, "QT-MINE-1", pictures=True)["client_url"]
    token = link.removeprefix("/c/")
    assert link.startswith("/c/") and len(token) >= 16
    visitor = client()
    r = visitor.get(link)
    assert r.status_code == 307 and r.headers["location"] == f"/portal/?c={token}"
    p = visitor.get(f"/api/client/{token}").json()
    assert p["client_name"] == "Puan Aminah" and p["line_items"] and p["quote_id"] == "QT-MINE-1"
    assert not {"pdf_path", "client_token", "company", "made_by", "capture"} & set(p)
    assert visitor.get(f"/api/client/{token}/pdf").headers["content-type"] == "application/pdf"
    assert visitor.get(f"/api/client/{token}/picture/1").headers["content-type"].startswith("image/")
    page = visitor.get(f"/api/client/{token}/pictures")
    assert page.status_code == 200 and f"/api/client/{token}/picture/1" in page.text and "/api/projects/" not in page.text
    # The client can't mark a deposit paid; they say they'd like to go ahead, and only that.
    assert visitor.post(f"/api/client/{token}/deposit").status_code in (404, 405)
    went = visitor.post(f"/api/client/{token}/go-ahead").json()
    assert went["ok"] is True and went["at"]
    after = me.get("/api/projects/QT-MINE-1").json()
    assert after["deposit_paid"] == 0 and after["client_go_ahead_at"] == went["at"]
    assert visitor.post(f"/api/client/{token}/go-ahead").json()["at"] == went["at"]  # the first time stays
    for path in (f"/api/client/{token}x", "/api/client/" + "y" * 22 + "/pdf", "/c/" + "y" * 22):
        assert visitor.get(path).status_code == 404, path
    assert visitor.get("/api/client/short").status_code == 401  # not a client link at all


def test_pictures_before_the_quote_belong_to_the_company_and_have_a_client_link():
    ali, kayu = client("ali@mine.test"), client("boss@kayu.test")
    r = ali.post("/api/projects/QT-NEW-1/pictures", json={"images": [_picture()]}).json()
    assert r["page_url"].startswith("/api/client/") and r["page_url"].endswith("/pictures")
    visitor = client()
    assert visitor.get(r["page_url"]).status_code == 200
    assert ali.get("/api/projects").json() == []  # a draft isn't a quote yet
    assert kayu.get("/api/projects/QT-NEW-1/picture/1").status_code == 404
    assert kayu.post("/api/projects/QT-NEW-1/pictures", json={"images": [_picture()]}).status_code == 404
    sent = send(ali, "QT-NEW-1")  # the quote takes the draft over, link and all
    assert sent["client_url"].removeprefix("/c/") in r["page_url"] and "draft" not in main._load_projects_db()["QT-NEW-1"]
    assert [p["quote_id"] for p in ali.get("/api/projects").json()] == ["QT-NEW-1"]
    assert kayu.post("/quote", json=quote_body("QT-NEW-1")).status_code == 409


def test_in_the_office_mode_pictures_before_the_quote_work_as_before(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    r = client().post("/api/projects/QT-NEW-1/pictures", json={"images": [_picture()]}).json()
    assert r["page_url"] == "/pictures/QT-NEW-1" and "QT-NEW-1" not in main._load_projects_db()


def test_the_office_links_by_quote_number_need_a_login_now():
    send(client("me@mine.test"), "QT-MINE-1", pictures=True)
    visitor = client()
    for path in ("/view/QT-MINE-1", "/pictures/QT-MINE-1", "/pdf/QT-MINE-1"):
        assert visitor.get(path).status_code == 307, path
    assert visitor.get("/api/projects/QT-MINE-1/picture/1").status_code == 401


def test_a_quote_from_before_the_links_gets_one():
    main._save_projects_db({"QT-OLD-1": {"quote_id": "QT-OLD-1", "client_name": "Old client"}})
    me = client("ali@mine.test")
    first = me.post("/api/projects/QT-OLD-1/client-link").json()["client_url"]
    assert first == me.post("/api/projects/QT-OLD-1/client-link").json()["client_url"]
    assert client().get(f"/api/client/{first.removeprefix('/c/')}").json()["client_name"] == "Old client"
    assert client("boss@kayu.test").post("/api/projects/QT-OLD-1/client-link").status_code == 404


# ─── The sales app: a token it keeps ─────────────────────────────────────────

def test_the_sales_app_logs_in_with_a_token_it_keeps():
    r = TestClient(main.app).post("/api/visualize/auth/login", json={"email": "ali@mine.test", "password": PASSWORD, "app": True})
    token = r.json()["session"]
    assert r.json()["days"] == A.SESSION_DAYS
    app = TestClient(main.app, cookies=None)
    app.cookies.clear()
    bearer = {"Authorization": f"Bearer {token}"}
    assert app.get("/api/projects", headers=bearer).status_code == 200
    assert app.post("/quote", json=quote_body("QT-APP-1"), headers=bearer).status_code == 200
    assert app.get("/api/visualize/auth/me", headers=bearer).json()["email"] == "ali@mine.test"
    assert main._load_projects_db()["QT-APP-1"]["made_by"] == "ali@mine.test"


def test_who_is_logged_in_says_the_login_covers_everything(monkeypatch):
    me = client("ali@mine.test")
    assert me.get("/api/visualize/auth/me").json()["everywhere"] is True
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    assert me.get("/api/visualize/auth/me").json()["everywhere"] is False


def test_a_browser_login_doesnt_show_the_token():
    r = TestClient(main.app).post("/api/visualize/auth/login", json={"email": "ali@mine.test", "password": PASSWORD})
    assert r.status_code == 200 and "session" not in r.json()


@pytest.mark.parametrize("header", ["Bearer nonsense", "Bearer ", "Basic abc", "bearer" + "x" * 40, ""])
def test_a_bad_token_is_refused(header):
    c = TestClient(main.app)
    assert c.get("/api/projects", headers={"Authorization": header} if header else {}).status_code == 401


def test_a_token_ends_with_a_password_change():
    token = TestClient(main.app).post("/api/visualize/auth/login", json={"email": "ali@mine.test", "password": PASSWORD, "app": True}).json()["session"]
    data = A.load()
    data["users"]["ali@mine.test"]["password"] = A.hash_password("a-new-password")
    A.save(data)
    assert TestClient(main.app).get("/api/projects", headers={"Authorization": f"Bearer {token}"}).status_code == 401


# ─── One login, and the office as before ─────────────────────────────────────

def test_one_login_opens_the_studio_the_quotes_and_the_visualizer():
    me = client("ali@mine.test")
    for path in ("/studio/", "/api/projects", "/api/catalog", "/api/visualize/mine", "/visualize/"):
        assert me.get(path).status_code == 200, path
    assert me.get("/sales/").status_code != 307  # past the login (404 here: the browser app isn't built in tests)


def test_without_the_setting_the_office_works_as_before(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    office = client()
    q = send(office, "QT-OFFICE-1")
    assert q["client_url"].startswith("/c/") and "company" not in main._load_projects_db()["QT-OFFICE-1"]
    for path in ("/studio/", "/api/projects", "/api/catalog", "/view/QT-OFFICE-1", "/pdf/QT-OFFICE-1"):
        assert office.get(path).status_code in (200, 307) and "login" not in office.get(path).headers.get("location", ""), path
    assert office.get("/visualize/").status_code == 307  # the visualizer has its login, as before
    assert office.put("/api/catalog", json=_price_list_with(office, 777.0)).status_code == 200
    assert client("boss@kayu.test").get("/api/projects").json()[0]["quote_id"] == "QT-OFFICE-1"  # one office, one list


def test_with_logins_off_it_is_the_office_mode(monkeypatch):
    main._save_projects_db({"QT-OLD-1": {"quote_id": "QT-OLD-1", "client_name": "Old client"}})
    monkeypatch.setenv("VIZ_AUTH", "off")
    assert [p["quote_id"] for p in client().get("/api/projects").json()] == ["QT-OLD-1"]


def test_switched_back_to_the_office_mode_a_resent_quote_stays_the_companys(monkeypatch):
    send(client("me@mine.test"), "QT-MINE-1")
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    send(client(), "QT-MINE-1", client_name="Sent again in the office")
    assert main._load_projects_db()["QT-MINE-1"]["company"] == "mine"
