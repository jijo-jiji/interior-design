"""Following up a sent quote (the 5 December walkthrough, ideas 15-17).

- The quote PDF carries the client's AI picture of their own room, when there is one
  that fits the quote: made before or after the quote was saved, never one made before
  the design changed or in another look.
- The client's link says what the picture is and whether the design changed after it.
- Opening the link is counted (visits, not reloads) for the salesperson's client list;
  the company's own people checking the link don't count, and the client never sees it.

Run from the repo root:  python -m pytest backend/test_client_follow_up.py
"""

import base64
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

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
    monkeypatch.setattr(P, "PROJECTS_DIR", str(tmp_path / "client_files"))
    for name, folder in (("DB_PATH", "projects_db.json"), ("PDF_DIR", "pdfs"), ("PLAN_DIR", "plans"),
                         ("PICTURE_DIR", "pictures"), ("WALL_PHOTO_DIR", "wall_photos")):
        monkeypatch.setattr(main, name, str(tmp_path / folder))
    monkeypatch.setattr(main, "catalogs", main.catalog_lib.CatalogStore(tmp_path / "catalog_store"))
    monkeypatch.setattr(main, "_company_catalogs", {})
    monkeypatch.setattr(main, "_pdf_store", {})
    monkeypatch.setenv("STATIC_TRACE_LOGIN", "everything")
    A.save({"companies": {"mine": {"name": "Unipact", "quota": 100}, "kayu": {"name": "Kayu Kabinet", "quota": 50}},
            "users": {"me@mine.test": {"company": "mine", "name": "Owner", "role": "admin", "password": HASH, "owner": True},
                      "ali@mine.test": {"company": "mine", "name": "Ali", "role": "sales", "password": HASH},
                      "boss@kayu.test": {"company": "kayu", "name": "Boss", "role": "admin", "password": HASH}}})


def client(email=None) -> TestClient:
    c = TestClient(main.app, follow_redirects=False)
    if email:
        assert c.post("/api/visualize/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return c


CABINETS = [
    {"cabinet_type": "base_800", "label": "Base 800", "width_mm": 800, "height_mm": 850, "depth_mm": 600, "x_mm": -1100},
    {"cabinet_type": "base_sink_800", "label": "Sink 800", "width_mm": 800, "height_mm": 850, "depth_mm": 600, "x_mm": -300},
]


def send(c, quote_id, **more):
    body = {"quote_id": quote_id, "client_name": "Puan Aminah", "client_phone": "0123456789",
            "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150}, "placed_cabinets": CABINETS, **more}
    r = c.post("/quote", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def a_png(colour="#c9a24f", size=(96, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, colour).save(buf, "PNG")
    return buf.getvalue()


def a_picture(colour="#c9a24f") -> str:
    return "data:image/png;base64," + base64.b64encode(a_png(colour)).decode()


def the_quotes_look(pid):
    return P._read(pid).get("quote_look") or {}


def add_picture(pid, colour="#c9a24f", **meta):
    """An AI picture as the visualizer saves one (no engine needed), in the quote's look
    unless told otherwise; followed_plan=True makes it a picture of the design."""
    return P.save_version(pid, {"image": a_picture(colour), "model": "test"}, {**the_quotes_look(pid), **meta}, None)


def db():
    return json.load(open(main.DB_PATH, encoding="utf-8"))


def printed(quote_id):
    return json.load(open(os.path.join(main.PDF_DIR, f"{quote_id}.pdf.json"), encoding="utf-8"))["ai_picture"]


def images_in(pdf: bytes) -> int:
    return len(re.findall(rb"/Subtype\s*/Image", pdf))


SIGNATURE = base64.b64encode(a_png("#222222", (120, 40))).decode()


# ─── The AI picture on the quote PDF ─────────────────────────────────────────

def test_a_quote_without_an_ai_picture_prints_none():
    me = client("me@mine.test")
    send(me, "QT-FOLLOW-1")
    assert printed("QT-FOLLOW-1") is None
    assert images_in(me.get("/pdf/QT-FOLLOW-1").content) == 0


def test_a_picture_made_before_the_quote_is_saved_is_on_its_pdf():
    me = client("me@mine.test")
    pid = send(me, "QT-FOLLOW-2")["client_id"]
    version = add_picture(pid, followed_plan=True)
    send(me, "QT-FOLLOW-2", client_id=pid)  # saved (again) with the picture there
    assert printed("QT-FOLLOW-2") == f"{pid}/{version['file']}"
    assert images_in(me.get("/pdf/QT-FOLLOW-2").content) == 1


def test_a_picture_made_after_the_quote_was_saved_joins_the_pdf_when_it_is_opened():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-3")
    date_line = re.search(rb"Date: [0-9]{2} [A-Za-z]{3} [0-9]{4}", open(os.path.join(main.PDF_DIR, "QT-FOLLOW-3.pdf"), "rb").read())
    version = add_picture(sent["client_id"], followed_plan=True)
    pdf = me.get("/pdf/QT-FOLLOW-3").content
    assert images_in(pdf) == 1
    assert printed("QT-FOLLOW-3") == f"{sent['client_id']}/{version['file']}"
    # The same quote: its date and its total stay as they were.
    if date_line:  # reportlab may compress the text; the date is checked below too
        assert date_line.group(0) in pdf
    # The client's own link gives the same PDF.
    token = db()["QT-FOLLOW-3"]["client_token"]
    assert images_in(client().get(f"/api/client/{token}/pdf").content) == 1


def test_the_rebuilt_pdf_keeps_the_quotes_date():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-4")
    record = main._load_projects_db()["QT-FOLLOW-4"]
    seen = {}
    real = main._generate_pdf

    def watch(**kw):
        seen["when"] = kw.get("when")
        return real(**kw)

    main._generate_pdf, keep = watch, main._generate_pdf
    try:
        add_picture(sent["client_id"], followed_plan=True)
        me.get("/pdf/QT-FOLLOW-4")
    finally:
        main._generate_pdf = keep
    assert seen["when"] == main._utc(record["created_at"])


def test_a_signed_quote_keeps_its_signature_when_the_picture_joins():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-5", signature_base64=SIGNATURE)
    assert images_in(me.get("/pdf/QT-FOLLOW-5").content) == 1  # the signature
    add_picture(sent["client_id"], followed_plan=True)
    assert images_in(me.get("/pdf/QT-FOLLOW-5").content) == 2  # the signature and the picture


def test_a_quote_signed_before_signatures_were_kept_is_left_as_it_was():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-6", signature_base64=SIGNATURE)
    os.remove(main._signature_path("QT-FOLLOW-6"))
    add_picture(sent["client_id"], followed_plan=True)
    pdf = me.get("/pdf/QT-FOLLOW-6").content
    assert images_in(pdf) == 1  # still the signature, no picture: never a signed PDF without its signature
    assert printed("QT-FOLLOW-6") is None


def test_a_picture_in_another_look_is_never_on_the_pdf():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-7")
    add_picture(sent["client_id"], followed_plan=True, finish="navy")  # the quote isn't navy
    assert images_in(me.get("/pdf/QT-FOLLOW-7").content) == 0


def test_a_picture_made_before_the_design_changed_leaves_the_pdf():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-8")
    add_picture(sent["client_id"], followed_plan=True)
    assert images_in(me.get("/pdf/QT-FOLLOW-8").content) == 1
    # The design changes (another cabinet) and the quote is sent again: that picture no longer fits.
    send(me, "QT-FOLLOW-8", client_id=sent["client_id"], placed_cabinets=CABINETS + [
        {"cabinet_type": "base_600", "label": "Base 600", "width_mm": 600, "height_mm": 850, "depth_mm": 600, "x_mm": 500}])
    assert images_in(me.get("/pdf/QT-FOLLOW-8").content) == 0
    assert printed("QT-FOLLOW-8") is None


def test_the_chosen_picture_is_the_one_printed():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-9")
    pid = sent["client_id"]
    first = add_picture(pid, "#aa3333", followed_plan=True)
    add_picture(pid, "#3333aa", followed_plan=True)
    p = P._read(pid)
    p["picked"] = first["n"]
    P._write(p)
    me.get("/pdf/QT-FOLLOW-9")
    assert printed("QT-FOLLOW-9") == f"{pid}/{first['file']}"


def test_a_picture_of_the_look_before_measuring_is_printed_with_its_own_words():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-10")
    add_picture(sent["client_id"])  # no followed_plan: the look on their kitchen as it is
    assert images_in(me.get("/pdf/QT-FOLLOW-10").content) == 1
    assert "before it was measured" in main._ai_picture_note("look")
    assert "with this design" in main._ai_picture_note("design")
    assert "not part of this quote" in main._ai_picture_note("design")


def test_another_companys_client_file_is_never_printed():
    me = client("me@mine.test")
    theirs = send(client("boss@kayu.test"), "QT-FOLLOW-11")["client_id"]
    add_picture(theirs, followed_plan=True)
    assert main.client_files.pdf_picture(theirs, "mine") is None
    assert main.client_files.pdf_picture(theirs, "kayu") is not None
    send(me, "QT-FOLLOW-12", client_id=theirs)  # can't join their file, so it has no picture
    assert images_in(me.get("/pdf/QT-FOLLOW-12").content) == 0


# ─── What the client's link says about the picture ───────────────────────────

def test_the_clients_link_says_what_the_picture_is_and_if_it_is_out_of_date():
    me = client("me@mine.test")
    sent = send(me, "QT-FOLLOW-13")
    token = db()["QT-FOLLOW-13"]["client_token"]
    page = client().get(f"/api/client/{token}").json()
    assert page["room_picture_kind"] is None and page["room_picture_changed"] is False
    add_picture(sent["client_id"], followed_plan=True)
    page = client().get(f"/api/client/{token}").json()
    assert (page["room_picture_kind"], page["room_picture_changed"]) == ("design", False)
    send(me, "QT-FOLLOW-13", client_id=sent["client_id"], placed_cabinets=CABINETS[:1])
    page = client().get(f"/api/client/{token}").json()
    assert (page["room_picture_kind"], page["room_picture_changed"]) == ("design", True)


# ─── Opening the link, counted for the client list ───────────────────────────

def test_a_new_quote_starts_not_opened():
    me = client("me@mine.test")
    send(me, "QT-OPEN-1")
    listed = {q["quote_id"]: q for q in me.get("/api/projects").json()}
    assert listed["QT-OPEN-1"]["client_opens"] == 0
    assert "client_opened_at" not in listed["QT-OPEN-1"]


def test_opening_the_link_counts_visits_not_reloads():
    me = client("me@mine.test")
    send(me, "QT-OPEN-2")
    token = db()["QT-OPEN-2"]["client_token"]
    aminah = client()
    for _ in range(3):  # opened, then reloaded twice
        assert aminah.get(f"/api/client/{token}").status_code == 200
    record = db()["QT-OPEN-2"]
    assert record["client_opens"] == 1 and record["client_opened_at"].endswith("Z")
    # An hour later she opens it again (to show her husband): a second visit.
    stored = db()
    stored["QT-OPEN-2"]["client_opened_at"] = (datetime.utcnow() - timedelta(hours=1)).isoformat(timespec="seconds") + "Z"
    json.dump(stored, open(main.DB_PATH, "w", encoding="utf-8"))
    aminah.get(f"/api/client/{token}")
    assert db()["QT-OPEN-2"]["client_opens"] == 2
    listed = {q["quote_id"]: q for q in me.get("/api/projects").json()}
    assert listed["QT-OPEN-2"]["client_opens"] == 2


def test_the_company_checking_its_own_link_doesnt_count():
    me = client("me@mine.test")
    send(me, "QT-OPEN-3")
    token = db()["QT-OPEN-3"]["client_token"]
    me.get(f"/api/client/{token}")
    client("ali@mine.test").get(f"/api/client/{token}")
    assert db()["QT-OPEN-3"]["client_opens"] == 0
    client("boss@kayu.test").get(f"/api/client/{token}")  # someone else: it counts
    assert db()["QT-OPEN-3"]["client_opens"] == 1


def test_sending_the_quote_again_keeps_the_count():
    me = client("me@mine.test")
    sent = send(me, "QT-OPEN-4")
    token = db()["QT-OPEN-4"]["client_token"]
    client().get(f"/api/client/{token}")
    when = db()["QT-OPEN-4"]["client_opened_at"]
    send(me, "QT-OPEN-4", client_id=sent["client_id"])
    record = db()["QT-OPEN-4"]
    assert (record["client_opens"], record["client_opened_at"]) == (1, when)


def test_the_client_never_sees_the_count():
    me = client("me@mine.test")
    send(me, "QT-OPEN-5")
    token = db()["QT-OPEN-5"]["client_token"]
    client().get(f"/api/client/{token}")
    page = client().get(f"/api/client/{token}").json()
    assert "client_opens" not in page and "client_opened_at" not in page


def test_only_the_page_itself_counts_not_its_files():
    me = client("me@mine.test")
    send(me, "QT-OPEN-6")
    token = db()["QT-OPEN-6"]["client_token"]
    anyone = client()
    anyone.get(f"/c/{token}")  # the link itself (as WhatsApp fetches it for its preview)
    anyone.get(f"/api/client/{token}/pdf")
    assert db()["QT-OPEN-6"]["client_opens"] == 0


def test_saying_go_ahead_means_the_link_was_opened():
    me = client("me@mine.test")
    send(me, "QT-OPEN-7")
    token = db()["QT-OPEN-7"]["client_token"]
    assert client().post(f"/api/client/{token}/go-ahead").status_code == 200
    record = db()["QT-OPEN-7"]
    assert record["client_opens"] == 1 and record["client_opened_at"] == record["client_go_ahead_at"]


# ─── The dates on a quote are Malaysia's (UTC+8) ─────────────────────────────

def test_a_quote_saved_before_eight_in_the_morning_has_that_days_date():
    from datetime import date, timezone
    assert main._local_day(datetime(2026, 12, 11, 19, 0)) == date(2026, 12, 12)  # 3 am on the 12th
    assert main._local_day(datetime(2026, 12, 11, 15, 59)) == date(2026, 12, 11)  # 11:59 pm on the 11th
    assert main._local_day(datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)) == date(2026, 12, 12)
    assert main._quote_days(datetime(2026, 12, 11, 19, 0), 14) == (date(2026, 12, 12), date(2026, 12, 26))
    assert main._quote_days(datetime(2026, 12, 11, 19, 0), None)[1] is None


def test_the_pdf_prints_the_malaysian_date_and_valid_until(monkeypatch):
    from reportlab import rl_config
    monkeypatch.setattr(rl_config, "pageCompression", 0)  # the text readable in the file
    request = main.QuoteRequest(wall={"width_mm": 3000, "height_mm": 2700, "depth_mm": 150})
    path = main._generate_pdf(
        quote_id="QT-DATE-1", request=request,
        line_items=[main.LineItem(description="Cabinet", qty=1, unit_price=100, total=100)],
        subtotal=100, gst=8, total_price=108, business={"name": "Unipact", "valid_days": 14},
        when=datetime(2026, 12, 11, 19, 0))
    pdf = open(path, "rb").read()
    assert b"12 Dec 2026" in pdf and b"26 Dec 2026" in pdf
    assert b"11 Dec 2026" not in pdf and b"25 Dec 2026" not in pdf


def test_the_clients_link_says_valid_until_in_malaysian_days():
    data = A.load()
    data["companies"]["mine"]["details"] = {"valid_days": 14}
    A.save(data)
    me = client("me@mine.test")
    send(me, "QT-DATE-2")
    stored = db()
    stored["QT-DATE-2"]["created_at"] = "2026-12-11T19:00:00Z"  # 3 am on 12 Dec in Malaysia
    json.dump(stored, open(main.DB_PATH, "w", encoding="utf-8"))
    token = stored["QT-DATE-2"]["client_token"]
    assert client().get(f"/api/client/{token}").json()["valid_until"] == "2026-12-26"


def test_the_clients_page_says_the_company_sees_when_it_was_opened():
    page = open(os.path.join(main.PORTAL_DIR, "index.html"), encoding="utf-8").read()
    assert 'id="seen-note"' in page and "can see when this page was opened" in page

