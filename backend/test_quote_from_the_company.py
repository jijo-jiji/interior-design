"""A quote that is the company's own, and a client file that follows it.

1. The client's link has no payment: "I'd like to go ahead" tells the salesperson.
2. The PDF and the client's page say who the quote is from (the company's details,
   typed by its admin) and who made it.
3. Neither adds a guarantee or promise the company didn't write.
4. The wall photo the sales app kept becomes the client's room photo (and goes when
   the client says no to keeping it).
5. The visualizer starts from the quote's look.
6. The sales app on a tablet opens a page in the browser without a second login.

Run from the repo root:  python -m pytest backend/test_quote_from_the_company.py
"""

import base64
import io
import json
import os
import sys
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("VIZ_AUTH", None)

from backend import main, visualize_auth as A, visualize_projects as P  # noqa: E402

PASSWORD = "a-test-password"
HASH = A.hash_password(PASSWORD)


@pytest.fixture(autouse=True)
def scratch(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(A, "DATA_DIR", str(data))
    monkeypatch.setattr(A, "ACCOUNTS", str(data / "accounts.json"))
    monkeypatch.setattr(A, "SECRET_FILE", str(data / "session.key"))
    monkeypatch.setattr(A, "_fails", {})
    monkeypatch.setattr(A, "_handoffs", {})
    monkeypatch.setattr(P, "PROJECTS_DIR", str(tmp_path / "client_files"))
    for name, folder in (("DB_PATH", "projects_db.json"), ("PDF_DIR", "pdfs"), ("PLAN_DIR", "plans"),
                         ("PICTURE_DIR", "pictures"), ("WALL_PHOTO_DIR", "wall_photos")):
        monkeypatch.setattr(main, name, str(tmp_path / folder))
    monkeypatch.setattr(main, "catalogs", main.catalog_lib.CatalogStore(tmp_path / "catalog_store"))
    monkeypatch.setattr(main, "_company_catalogs", {})
    monkeypatch.setattr(main, "_pdf_store", {})
    monkeypatch.setenv("STATIC_TRACE_LOGIN", "everything")
    A.save({"companies": {"mine": {"name": "Unipact", "quota": 100}, "kayu": {"name": "Kayu Kabinet", "quota": 50}},
            "users": {"me@mine.test": {"company": "mine", "name": "Adam", "role": "admin", "password": HASH, "owner": True},
                      "ali@mine.test": {"company": "mine", "name": "Ali bin Abu", "role": "sales", "password": HASH},
                      "boss@kayu.test": {"company": "kayu", "name": "Boss", "role": "admin", "password": HASH}}})


def client(email=None, **kw) -> TestClient:
    c = TestClient(main.app, follow_redirects=False, **kw)
    if email:
        assert c.post("/api/visualize/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return c


def photo_url(colour="#808080", w=640, h=480) -> str:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), colour).save(buf, "JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


CAPTURE = {"corners": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]], "photo_px": [640, 480]}


def send(c, quote_id, **more):
    body = {"quote_id": quote_id, "client_name": "Puan Aminah", "client_phone": "0123456789",
            "salesperson_id": "demo_agent_01", "style_archetype": "japandi", "benchtop_material": "quartz_calacatta",
            "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150},
            "placed_cabinets": [{"cabinet_type": "base_600", "label": "Base 600", "width_mm": 600, "height_mm": 850,
                                 "depth_mm": 600, "x_mm": 0}], **more}
    r = c.post("/quote", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def token(sent):
    return sent["client_url"].removeprefix("/c/")


def pdf_text(c, quote_id) -> str:
    r = c.get(f"/pdf/{quote_id}")
    assert r.status_code == 200
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(r.content)).pages)


DETAILS = {"name": "Unipact Kabinet Sdn Bhd", "address": "12 Jalan Kayu\n47000 Sungai Buloh, Selangor",
           "phone": "03-6157 1234", "email": "hello@unipact.test", "website": "unipact.test",
           "reg_no": "202401012345 (1234567-X)", "sst_no": "B16-2401-32000123",
           "terms": "50% deposit on order, the rest on installation.\n\nPrices hold for the validity of this quote.",
           "valid_days": 30}


# ─── 1. No payment on the client's link: they say they'd like to go ahead ────

def test_the_client_says_they_would_like_to_go_ahead_and_the_salesperson_sees_it():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-GO-1")
    went = client().post(f"/api/client/{token(sent)}/go-ahead").json()
    quote = ali.get("/api/projects/QT-GO-1").json()
    assert quote["client_go_ahead_at"] == went["at"] and quote["deposit_paid"] == 0
    assert ali.get(f"/api/visualize/projects/{sent['client_id']}").json()["quote"]["go_ahead_at"] == went["at"]
    send(ali, "QT-GO-1")  # sent again: it stays
    assert ali.get("/api/projects/QT-GO-1").json()["client_go_ahead_at"] == went["at"]


def test_nobody_marks_a_deposit_paid_from_the_clients_link():
    sent = send(client("ali@mine.test"), "QT-GO-2")
    outsider = client()
    assert outsider.post(f"/api/client/{token(sent)}/deposit").status_code in (404, 405)
    assert outsider.post("/api/client/not-a-real-token-1234/go-ahead").status_code == 404


def test_the_page_shows_no_payment_form():
    page = open(os.path.join(main.PORTAL_DIR, "index.html"), encoding="utf-8").read()
    for gone in ("4242", "CVC", "Apple Pay", "Google Pay", "Pay RM250", "fully refundable", "Fixed 30-Day",
                 "Verified Proposal", "Precision CNC", "/deposit"):
        assert gone not in page, gone
    assert "go-ahead" in page


# ─── 2. Who the quote is from ────────────────────────────────────────────────

def test_the_companys_admin_types_its_details_and_only_they_can():
    me = client("me@mine.test")
    saved = me.put("/api/visualize/auth/company", json=DETAILS)
    assert saved.status_code == 200 and saved.json()["reg_no"] == DETAILS["reg_no"] and saved.json()["valid_days"] == 30
    assert client("ali@mine.test").put("/api/visualize/auth/company", json={"phone": "1"}).status_code == 403
    assert client("ali@mine.test").get("/api/visualize/auth/company").json()["can_edit"] is False
    assert client("boss@kayu.test").get("/api/visualize/auth/company").json()["name"] == "Kayu Kabinet"
    assert A.load()["companies"]["mine"]["name"] == "Unipact Kabinet Sdn Bhd"


@pytest.mark.parametrize("bad", [{"email": "not-an-email"}, {"valid_days": 0.5}, {"valid_days": 400},
                                 {"phone": "1" * 41}, {"terms": "x" * 1501}])
def test_details_that_dont_fit_are_refused(bad):
    assert client("me@mine.test").put("/api/visualize/auth/company", json=bad).status_code == 400


def test_the_pdf_says_who_it_is_from_and_who_made_it():
    client("me@mine.test").put("/api/visualize/auth/company", json=DETAILS)
    ali = client("ali@mine.test")
    send(ali, "QT-PDF-1")
    text = pdf_text(ali, "QT-PDF-1")
    for shown in ("Unipact Kabinet Sdn Bhd", "12 Jalan Kayu", "47000 Sungai Buloh", "03-6157 1234",
                  "hello@unipact.test", "202401012345", "B16-2401-32000123", "Prepared by Ali bin Abu",
                  "Valid until", "50% deposit on order", "For Unipact Kabinet Sdn Bhd", "No deposit yet"):
        assert shown in text, shown
    assert "demo_agent_01" not in text


def test_the_pdf_says_both_walls_of_an_l_and_the_cabinets_colour():
    ali = client("ali@mine.test")
    send(ali, "QT-PDF-L", style_archetype="minimalist",
         wall={"width_mm": 2400, "height_mm": 2700, "depth_mm": 150, "shape": "lShape", "return_mm": 3600},
         scene={"doors": "shaker", "colour": "white_matte", "handles": "brushed_brass"})
    text = pdf_text(ali, "QT-PDF-L")
    assert "2,400 mm + 3,600 mm (L-shape), 2,700 mm high" in text
    assert "Modern Minimalist, Pure white, Brushed brass handles" in " ".join(text.split())


def test_the_clients_page_says_who_it_is_from():
    client("me@mine.test").put("/api/visualize/auth/company", json=DETAILS)
    sent = send(client("ali@mine.test"), "QT-PAGE-1")
    page = client().get(f"/api/client/{token(sent)}").json()
    assert page["business"]["name"] == "Unipact Kabinet Sdn Bhd" and page["business"]["phone"] == "03-6157 1234"
    assert page["salesperson_name"] == "Ali bin Abu" and page["salesperson_id"] is None
    assert page["valid_until"] and page["valid_until"] > page["created_at"][:10]
    assert "company" not in page and "made_by" not in page


def test_on_the_office_network_the_apps_placeholder_is_not_a_name(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    tablet = TestClient(main.app)
    send(tablet, "QT-PDF-2")
    assert "demo_agent_01" not in pdf_text(tablet, "QT-PDF-2")
    send(tablet, "QT-PDF-3", salesperson_id="Siti")
    assert "Prepared by Siti" in pdf_text(tablet, "QT-PDF-3")


# ─── 3. No promise the company didn't make ───────────────────────────────────

def test_without_details_the_pdf_promises_nothing():
    ali = client("ali@mine.test")
    send(ali, "QT-PDF-4")
    text = pdf_text(ali, "QT-PDF-4")
    for promise in ("locks in", "30 days", "queue", "Slot", "Verified", "Guarantee", "Valid until", "refundable"):
        assert promise not in text, promise
    assert "Unipact" in text  # the company's name, at least


# ─── 4. The sales app's wall photo becomes the room photo ────────────────────

def test_the_wall_photo_kept_becomes_the_clients_room_photo():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-PHOTO-1", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=True)
    file = ali.get(f"/api/visualize/projects/{sent['client_id']}").json()
    assert file["photo"] == "photo.jpg"
    kept = open(main._wall_photo_path("QT-PHOTO-1"), "rb").read()
    assert open(os.path.join(P.PROJECTS_DIR, sent["client_id"], "photo.jpg"), "rb").read() == kept
    assert not (file.get("consent") or {}).get("cloud")  # sending it to an AI service still needs the tick


def test_a_photo_the_client_said_no_to_is_not_copied_and_a_copy_goes():
    ali = client("ali@mine.test")
    no = send(ali, "QT-PHOTO-2", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=False)
    assert ali.get(f"/api/visualize/projects/{no['client_id']}").json()["photo"] is None
    yes = send(ali, "QT-PHOTO-3", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=True)
    P.save_version(yes["client_id"], {"image": photo_url("#336699"), "model": "test"}, {"style": "shaker"}, None)
    send(ali, "QT-PHOTO-3", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=False)  # changed their mind
    file = ali.get(f"/api/visualize/projects/{yes['client_id']}").json()
    assert file["photo"] is None and file["versions"] == []
    assert sorted(os.listdir(os.path.join(P.PROJECTS_DIR, yes["client_id"]))) == ["project.json"]


def test_a_photo_the_salesperson_deleted_does_not_come_back():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-PHOTO-4", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=True)
    ali.delete(f"/api/visualize/projects/{sent['client_id']}")
    send(ali, "QT-PHOTO-4", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=True)
    assert ali.get(f"/api/visualize/projects/{sent['client_id']}").json()["photo"] is None


def test_a_quote_clients_photo_can_be_replaced_and_they_stay_one_client():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-PHOTO-5", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=True)
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), "#123456").save(buf, "PNG")
    files = {"photo": ("new.png", buf.getvalue(), "image/png")}
    url = f"/api/visualize/projects/{sent['client_id']}/photo"
    assert ali.put(url, files=files).status_code == 409  # not without asking to replace
    r = ali.put(url + "?replace=true", files=files)
    assert r.status_code == 200 and r.json()["photo"] == "photo.png" and r.json()["quote"]["id"] == "QT-PHOTO-5"
    assert "photo.jpg" not in os.listdir(os.path.join(P.PROJECTS_DIR, sent["client_id"]))
    plain = ali.post("/api/visualize/projects", data={"client": "No quote"}, files=files).json()["id"]
    assert ali.put(f"/api/visualize/projects/{plain}/photo?replace=true", files=files).status_code == 409


def test_old_quotes_bring_their_kept_photo_when_moved_over():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-PHOTO-6", capture=CAPTURE, wall_photo=photo_url(), keep_wall_photo=True)
    db = json.load(open(main.DB_PATH, encoding="utf-8"))
    import shutil
    shutil.rmtree(os.path.join(P.PROJECTS_DIR, sent["client_id"]))
    A.write_json(main.DB_PATH, db)
    main.link_old_quotes()
    assert P._read(sent["client_id"])["photo"] == "photo.jpg"


# ─── 5. The quote's look ─────────────────────────────────────────────────────

def test_the_visualizer_starts_from_the_quotes_look():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-LOOK-1", scene={"doors": "shaker"})
    options = ali.get(f"/api/visualize/projects/{sent['client_id']}").json()["options"]
    assert options == {"style": "shaker", "finish": "light_oak", "countertop": "white_quartz", "hardware": "brushed_brass"}


def test_what_the_salesperson_picked_stays_until_the_quotes_look_changes():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-LOOK-2")
    url = f"/api/visualize/projects/{sent['client_id']}"
    ali.patch(url, json={"options": {"finish": "navy"}})
    send(ali, "QT-LOOK-2")  # the same look again
    assert ali.get(url).json()["options"]["finish"] == "navy"
    send(ali, "QT-LOOK-2", style_archetype="industrial", benchtop_material="granite_black")
    options = ali.get(url).json()["options"]
    assert (options["finish"], options["countertop"], options["hardware"], options["style"]) == \
           ("charcoal", "black_granite", "matte_black", "flat_modern")


# ─── 6. From the tablet to the browser, logged in ────────────────────────────

def _app_token():
    r = TestClient(main.app).post("/api/visualize/auth/login", json={"email": "ali@mine.test", "password": PASSWORD, "app": True})
    return {"Authorization": f"Bearer {r.json()['session']}"}


def test_the_tablet_opens_the_browser_logged_in():
    code = TestClient(main.app).post("/api/visualize/auth/handoff", headers=_app_token()).json()["code"]
    browser = TestClient(main.app, follow_redirects=False)  # no cookie, no token
    r = browser.get(f"/api/visualize/auth/handoff/{code}", params={"next": "/visualize/?p=abcdefgh23"})
    assert r.status_code == 303 and r.headers["location"] == "/visualize/?p=abcdefgh23"
    assert browser.get("/api/visualize/auth/me").json()["email"] == "ali@mine.test"


def test_a_code_works_once_and_not_for_long(monkeypatch):
    app = TestClient(main.app)
    code = app.post("/api/visualize/auth/handoff", headers=_app_token()).json()["code"]
    first = TestClient(main.app, follow_redirects=False)
    assert first.get(f"/api/visualize/auth/handoff/{code}").headers["location"] == "/"
    again = TestClient(main.app, follow_redirects=False)
    r = again.get(f"/api/visualize/auth/handoff/{code}", params={"next": "/studio/"})
    assert r.headers["location"] == "/visualize/login.html?next=%2Fstudio%2F"
    assert again.get("/api/visualize/auth/me").status_code == 401
    late = app.post("/api/visualize/auth/handoff", headers=_app_token()).json()["code"]
    real = time.time
    monkeypatch.setattr(A.time, "time", lambda: real() + A.HANDOFF_SECONDS + 1)
    assert TestClient(main.app, follow_redirects=False).get(f"/api/visualize/auth/handoff/{late}").headers["location"] \
        .startswith("/visualize/login.html")


@pytest.mark.parametrize("bad", ["//evil.test/x", "https://evil.test", "/\\evil", "/ok\tx", "javascript:alert(1)"])
def test_it_only_goes_to_a_page_on_this_server(bad):
    code = TestClient(main.app).post("/api/visualize/auth/handoff", headers=_app_token()).json()["code"]
    r = TestClient(main.app, follow_redirects=False).get(f"/api/visualize/auth/handoff/{code}", params={"next": bad})
    assert r.headers["location"] == "/"


def test_no_code_without_a_login():
    assert TestClient(main.app).post("/api/visualize/auth/handoff").status_code == 401
    assert TestClient(main.app).post("/api/visualize/auth/handoff", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_a_stopped_login_gets_no_browser_login():
    code = TestClient(main.app).post("/api/visualize/auth/handoff", headers=_app_token()).json()["code"]
    data = A.load()
    data["users"]["ali@mine.test"]["disabled"] = True
    A.save(data)
    r = TestClient(main.app, follow_redirects=False).get(f"/api/visualize/auth/handoff/{code}")
    assert r.headers["location"].startswith("/visualize/login.html")


def test_every_function_the_clients_page_calls_is_there():
    """A page that calls a function it lost stops loading halfway (no price, no 3D):
    every name called as name(...) in its own script is defined in it, or is the browser's."""
    import re
    page = open(os.path.join(main.PORTAL_DIR, "index.html"), encoding="utf-8").read()
    script = "\n".join(re.findall(r"<script(?![^>]*src)[^>]*>([\s\S]*?)</script>", page))
    # Words in quotes and comments aren't calls (a ${...} inside a `template` keeps its code).
    script = re.sub(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"", "''", script)
    script = re.sub(r"`(?:\\.|\$\{[^}]*\}|[^`\\$])*`", lambda m: " ".join(re.findall(r"\$\{([^}]*)\}", m.group(0))), script)
    script = re.sub(r"/\*[\s\S]*?\*/|(?<![:\\])//[^\n]*", "", script)
    defined = set(re.findall(r"function\s+([A-Za-z_]\w*)", script)) | \
        set(re.findall(r"(?:const|let|var)\s+([A-Za-z_]\w*)\s*=", script))
    called = set(re.findall(r"(?<![.\w$])([a-z][A-Za-z0-9_]*)\s*\(", script))
    browser = {"fetch", "setTimeout", "requestAnimationFrame", "encodeURIComponent", "if", "for", "while", "switch",
               "catch", "function", "return", "typeof", "async", "await", "new", "alert", "parseInt", "parseFloat"}
    assert called - defined - browser == set()


# ─── After an update, the new version shows ──────────────────────────────────

def test_the_apps_are_checked_for_a_newer_version_each_time(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")  # the office network: the Studio is open
    c = TestClient(main.app)
    assert c.get("/visualize/login.html").headers["cache-control"] == "no-cache"
    assert c.get("/studio/").headers["cache-control"] == "no-cache"
    assert c.get("/portal/").headers["cache-control"] == "no-cache"
    asset = next(n for n in os.listdir(os.path.join(main.STUDIO_DIR, "assets")) if n.endswith(".js"))
    assert "cache-control" not in c.get(f"/studio/assets/{asset}").headers  # its name changes with each version
    assert c.get("/api/catalog").headers.get("cache-control") != "no-cache"  # the API is left as it is
