"""One client file (Static Trace step 3) and one client link (step 5).

Every quote has a client file in the visualizer, made the first time it is sent and
kept up to date after; the visualizer's client list shows the quote, the quotes show
the AI pictures, and the client's own link shows the design, the price and the
pictures of their room together. Old quotes get their file when the server starts.

Run from the repo root:  python -m pytest backend/test_client_file.py
"""

import base64
import io
import json
import os
import sys
import threading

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
    {"cabinet_type": "wall_600", "label": "Wall 600", "width_mm": 600, "height_mm": 700, "depth_mm": 320, "x_mm": -300},
]


def send(c, quote_id, client_name="Puan Aminah", phone="0123456789", **more):
    body = {"quote_id": quote_id, "client_name": client_name, "client_phone": phone,
            "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150}, "placed_cabinets": CABINETS, **more}
    r = c.post("/quote", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def a_picture(colour="#c9a24f") -> str:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), colour).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def add_ai_picture(pid, colour="#c9a24f"):
    """A picture as the visualizer saves one (no engine needed)."""
    return P.save_version(pid, {"image": a_picture(colour), "model": "test"}, {"style": "shaker"}, None)


def add_room_photo(c, pid):
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), "#888888").save(buf, "JPEG")
    r = c.put(f"/api/visualize/projects/{pid}/photo", files={"photo": ("room.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text


def db():
    return json.load(open(main.DB_PATH, encoding="utf-8"))


# ─── One client file ─────────────────────────────────────────────────────────

def test_a_quote_gets_its_client_file_and_the_file_shows_the_quote():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-FILE-1")
    pid = sent["client_id"]
    assert db()["QT-FILE-1"]["client_id"] == pid
    listed = ali.get("/api/visualize/projects").json()
    assert [(p["id"], p["client"], p["phone"], p["quote_id"]) for p in listed] == [(pid, "Puan Aminah", "0123456789", "QT-FILE-1")]
    assert listed[0]["total"] == sent["total_price"]
    file = ali.get(f"/api/visualize/projects/{pid}").json()
    assert file["quote"]["client_url"] == sent["client_url"]
    assert file["made_by"] == "ali@mine.test"
    assert "sink cabinet 800 mm" in file["plan"] and "upper: wall cabinet 600 mm" in file["plan"]


def test_sending_again_keeps_the_same_file_and_brings_it_up_to_date():
    ali = client("ali@mine.test")
    first = send(ali, "QT-FILE-2")
    again = send(ali, "QT-FILE-2", client_name="Puan Aminah binti Ali", phone="0199999999",
                 placed_cabinets=CABINETS[:1])
    assert again["client_id"] == first["client_id"]
    file = ali.get(f"/api/visualize/projects/{first['client_id']}").json()
    assert (file["client"], file["phone"]) == ("Puan Aminah binti Ali", "0199999999")
    assert "sink" not in file["plan"]
    assert len(ali.get("/api/visualize/projects").json()) == 1


def test_a_quote_without_a_name_keeps_the_name_the_file_has():
    ali = client("ali@mine.test")
    pid = send(ali, "QT-FILE-3")["client_id"]
    send(ali, "QT-FILE-3", client_name="Client Walk-in", phone="")
    file = ali.get(f"/api/visualize/projects/{pid}").json()
    assert (file["client"], file["phone"]) == ("Puan Aminah", "0123456789")


def test_a_quote_started_from_a_visualizer_client_joins_that_client():
    ali = client("ali@mine.test")
    made = ali.post("/api/visualize/projects", data={"client": "Encik Tan", "phone": "0111"}).json()
    sent = send(ali, "QT-FILE-4", client_name="Encik Tan", client_id=made["id"])
    assert sent["client_id"] == made["id"]
    assert [p["id"] for p in ali.get("/api/visualize/projects").json()] == [made["id"]]


def test_another_companys_client_file_cannot_be_joined():
    boss = client("boss@kayu.test")
    theirs = boss.post("/api/visualize/projects", data={"client": "Their client"}).json()["id"]
    sent = send(client("ali@mine.test"), "QT-FILE-5", client_id=theirs)
    assert sent["client_id"] != theirs
    assert P._read(theirs).get("quote") is None
    assert [p["id"] for p in boss.get("/api/visualize/projects").json()] == [theirs]


def test_each_company_sees_only_its_own_client_files():
    send(client("ali@mine.test"), "QT-FILE-6")
    send(client("boss@kayu.test"), "QT-FILE-7")
    assert [p["quote_id"] for p in client("me@mine.test").get("/api/visualize/projects").json()] == ["QT-FILE-6"]
    assert [p["quote_id"] for p in client("boss@kayu.test").get("/api/visualize/projects").json()] == ["QT-FILE-7"]


def test_the_studios_changes_reach_the_client_file():
    me = client("me@mine.test")
    pid = send(me, "QT-FILE-8")["client_id"]
    r = me.put("/api/projects/QT-FILE-8", json={"placed_cabinets": [
        {"cabinet_type": "tall_600", "width_mm": 600, "height_mm": 2100, "depth_mm": 600, "x_mm": 0}], "total_price": 1234.5})
    assert r.status_code == 200
    file = me.get(f"/api/visualize/projects/{pid}").json()
    assert file["quote"]["total"] == 1234.5
    assert file["plan"] == "Main wall, 3000 mm wide, left to right, lower: tall cabinet 600 mm"


def test_the_quotes_show_their_ai_pictures():
    me = client("me@mine.test")
    pid = send(me, "QT-FILE-9")["client_id"]
    assert me.get("/api/projects/QT-FILE-9").json()["ai_pictures"] == 0
    add_ai_picture(pid)
    add_ai_picture(pid, "#336699")
    listed = me.get("/api/projects").json()
    assert [(q["quote_id"], q["client_id"], q["ai_pictures"]) for q in listed] == [("QT-FILE-9", pid, 2)]


def test_deleting_a_client_with_a_quote_keeps_the_client_and_the_quote():
    me = client("me@mine.test")
    pid = send(me, "QT-FILE-10")["client_id"]
    add_room_photo(me, pid)
    add_ai_picture(pid)
    assert me.delete(f"/api/visualize/projects/{pid}").json() == {"ok": True, "kept": True}
    file = me.get(f"/api/visualize/projects/{pid}").json()
    assert (file["client"], file["photo"], file["versions"], file["quote"]["id"]) == ("Puan Aminah", None, [], "QT-FILE-10")
    assert sorted(os.listdir(os.path.join(P.PROJECTS_DIR, pid))) == ["project.json"]
    assert me.get("/api/projects/QT-FILE-10").status_code == 200


def test_deleting_a_client_without_a_quote_removes_them():
    me = client("me@mine.test")
    pid = me.post("/api/visualize/projects", data={"client": "Only pictures"}).json()["id"]
    assert me.delete(f"/api/visualize/projects/{pid}").json() == {"ok": True}
    assert me.get(f"/api/visualize/projects/{pid}").status_code == 404


# ─── Old data moved over ─────────────────────────────────────────────────────

def _old_quotes():
    os.makedirs(os.path.dirname(main.DB_PATH), exist_ok=True)
    A.write_json(main.DB_PATH, {
        "QT-OLD-A": {"quote_id": "QT-OLD-A", "client_name": "Old client", "client_phone": "0100",
                     "created_at": "2026-10-01T10:00:00Z", "total_price": 999.0, "wall": {"width_mm": 2400},
                     "placed_cabinets": CABINETS},
        "QT-OLD-B": {"quote_id": "QT-OLD-B", "client_name": "Kayu's client", "company": "kayu",
                     "created_at": "2026-10-02T10:00:00Z", "client_token": "kayu-token-0123456789"},
        "QT-DRAFT": {"quote_id": "QT-DRAFT", "draft": True, "company": "mine", "client_token": "draft-token-0123456789"},
    })


def test_old_quotes_get_their_client_files_when_the_server_starts():
    _old_quotes()
    assert main.link_old_quotes() == 2
    quotes = db()
    assert "client_id" not in quotes["QT-DRAFT"]
    mine = client("me@mine.test").get("/api/visualize/projects").json()
    assert [(p["client"], p["phone"], p["quote_id"], p["total"]) for p in mine] == [("Old client", "0100", "QT-OLD-A", 999.0)]
    assert mine[0]["updated"].startswith("2026-10-01")  # in the list where the quote's date puts it
    assert P._read(quotes["QT-OLD-A"]["client_id"])["quote"]["client_url"] == f"/c/{quotes['QT-OLD-A']['client_token']}"
    kayu = client("boss@kayu.test").get("/api/visualize/projects").json()
    assert [p["quote_id"] for p in kayu] == ["QT-OLD-B"]
    assert quotes["QT-OLD-B"]["client_token"] == "kayu-token-0123456789"


def test_moving_over_twice_changes_nothing():
    _old_quotes()
    main.link_old_quotes()
    first = db()
    assert main.link_old_quotes() == 0
    assert db() == first
    assert len(os.listdir(P.PROJECTS_DIR)) == 2


def test_a_file_missing_on_this_computer_is_made_again_under_its_own_id():
    # A fresh copy of the code: the quotes name their files, the folder isn't there.
    _old_quotes()
    main.link_old_quotes()
    named = db()["QT-OLD-A"]["client_id"]
    import shutil
    shutil.rmtree(P.PROJECTS_DIR)
    assert main.link_old_quotes() == 2
    assert db()["QT-OLD-A"]["client_id"] == named
    assert P._read(named)["client"] == "Old client"


def test_in_the_office_mode_old_quotes_are_the_owners_companys(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    _old_quotes()
    main.link_old_quotes()
    assert P._read(db()["QT-OLD-A"]["client_id"])["company"] == "mine"


def test_with_logins_off_they_are_this_pcs(monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    monkeypatch.setenv("VIZ_AUTH", "off")
    _old_quotes()
    main.link_old_quotes()
    assert P._read(db()["QT-OLD-A"]["client_id"])["company"] == A.LOCAL_COMPANY
    assert [p["quote_id"] for p in TestClient(main.app).get("/api/visualize/projects").json()] == ["QT-OLD-A"]


# ─── The quotes file ─────────────────────────────────────────────────────────

def test_a_quotes_file_that_cant_be_read_is_never_saved_over():
    os.makedirs(os.path.dirname(main.DB_PATH), exist_ok=True)
    with open(main.DB_PATH, "w", encoding="utf-8") as f:
        f.write('{"QT-KEEP": {"quote_id": "QT-KEEP"')  # cut off
    r = client("me@mine.test").post("/quote", json={"quote_id": "QT-NEW", "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150}})
    assert r.status_code == 500
    assert open(main.DB_PATH, encoding="utf-8").read() == '{"QT-KEEP": {"quote_id": "QT-KEEP"'
    assert main.link_old_quotes() == 0


def test_quotes_sent_at_the_same_time_are_all_kept():
    ali = client("ali@mine.test")
    errors = []

    def go(n):
        try:
            send(ali, f"QT-BUSY-{n}")
        except Exception as exc:  # noqa: BLE001 - reported below
            errors.append(exc)

    threads = [threading.Thread(target=go, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert sorted(db()) == sorted(f"QT-BUSY-{n}" for n in range(8))
    assert len({q["client_id"] for q in db().values()}) == 8


# ─── One client link ─────────────────────────────────────────────────────────

def _token(sent):
    return sent["client_url"].removeprefix("/c/")


def test_the_client_link_shows_the_pictures_of_their_room():
    me = client("me@mine.test")
    sent = send(me, "QT-LINK-1")
    pid, token = sent["client_id"], _token(sent)
    add_room_photo(me, pid)
    add_ai_picture(pid)
    add_ai_picture(pid, "#336699")
    page = client().get(f"/api/client/{token}").json()
    assert page["room_pictures"] == [f"/api/client/{token}/ai/1", f"/api/client/{token}/ai/2"]
    assert page["room_photo"] == f"/api/client/{token}/before"
    assert page["company_name"] == "Unipact"
    assert "client_id" not in page and "made_by" not in page
    outsider = client()
    assert outsider.get(f"/api/client/{token}/ai/2").headers["content-type"] == "image/png"
    assert outsider.get(f"/api/client/{token}/before").headers["content-type"] == "image/jpeg"
    for bad in ("/ai/0", "/ai/3", "/ai/x"):
        assert outsider.get(f"/api/client/{token}{bad}").status_code in (404, 422)


def test_once_one_is_chosen_the_client_sees_only_that_one():
    me = client("me@mine.test")
    sent = send(me, "QT-LINK-2")
    pid, token = sent["client_id"], _token(sent)
    add_ai_picture(pid)
    second = add_ai_picture(pid, "#336699")
    me.patch(f"/api/visualize/projects/{pid}", json={"picked": second["n"]})
    page = client().get(f"/api/client/{token}").json()
    assert page["room_pictures"] == [f"/api/client/{token}/ai/1"]
    one = client().get(f"/api/client/{token}/ai/1").content
    assert one == open(os.path.join(P.PROJECTS_DIR, pid, second["file"]), "rb").read()


def test_without_pictures_the_link_shows_no_room_photo():
    me = client("me@mine.test")
    sent = send(me, "QT-LINK-3")
    add_room_photo(me, sent["client_id"])
    page = client().get(f"/api/client/{_token(sent)}").json()
    assert (page["room_pictures"], page["room_photo"]) == ([], None)
    assert client().get(f"/api/client/{_token(sent)}/before").status_code == 404


def test_a_wrong_token_shows_nothing():
    for path in ("", "/ai/1", "/before"):
        assert client().get(f"/api/client/not-a-real-token-123456{path}").status_code == 404


def test_the_visualizer_shows_the_client_link_to_send():
    me = client("me@mine.test")
    sent = send(me, "QT-LINK-4")
    assert me.get(f"/api/visualize/projects/{sent['client_id']}").json()["quote"]["client_url"] == sent["client_url"]


# ─── The plan in words ───────────────────────────────────────────────────────

def test_the_plan_from_a_quote_reads_left_to_right():
    design = P.design_of({"wall": {"width_mm": 4200, "return_mm": 2400, "shape": "lShape"}, "placed_cabinets": [
        {"cabinet_type": "tall_600", "width_mm": 600, "x_mm": 1500},
        {"cabinet_type": "base_hob_600", "width_mm": 600, "x_mm": -1500},
        {"cabinet_type": "filler_base", "width_mm": 50, "x_mm": 1900},
        {"cabinet_type": "rangehood_900", "width_mm": 900, "x_mm": -1500},
        {"cabinet_type": "corner_900", "width_mm": 900, "x_mm": 0, "run": "return"}]})
    assert P.plan_text({"design": design}) == (
        "Main wall, 4200 mm wide, left to right, lower: hob cabinet with the cooktop on it 600 mm, tall cabinet 600 mm; "
        "upper: cooker hood 900 mm. Return wall, 2400 mm wide, on the left of the main wall, left to right, "
        "lower: corner cabinet 900 mm")


def test_a_side_wall_on_the_right_reads_from_the_corner_out():
    cabinets = [{"cabinet_type": "base_sink_900", "width_mm": 900, "run": "return", "offset_mm": 1050},
                {"cabinet_type": "base_450", "width_mm": 450, "run": "return", "offset_mm": 1725}]
    right = P.design_of({"wall": {"width_mm": 1040, "return_mm": 2276, "shape": "lShape", "return_side": "right"},
                         "placed_cabinets": cabinets})
    assert right["wall"]["return_side"] == "right"
    assert P.plan_text({"design": right}) == (
        "Return wall, 2276 mm wide, on the right of the main wall, left to right, "
        "lower: sink cabinet 900 mm, base cabinet 450 mm")
    left = P.design_of({"wall": {"width_mm": 1040, "return_mm": 2276, "shape": "lShape"}, "placed_cabinets": cabinets})
    assert "return_side" not in left["wall"]  # the left is the default
    assert P.plan_text({"design": left}).endswith("lower: base cabinet 450 mm, sink cabinet 900 mm")  # far end first


def test_the_plan_from_the_measure_page_when_there_is_no_quote():
    project = {"measure": {"walls": [{"length": 3000}], "layout": {"result": {"walls": [
        {"name": "Wall A", "base": [{"kind": "sink", "x": 600, "width": 800}, {"kind": "cabinet", "x": 0, "width": 600}],
         "upper": [{"kind": "hood", "x": 1400, "width": 900}]}]}}}}
    assert P.plan_text(project) == ("Wall A, 3000 mm long, left to right, lower: cabinet 600 mm, sink cabinet 800 mm; "
                                    "upper: cooker hood 900 mm")


def test_no_plan_no_words():
    assert P.plan_text({}) == ""
    assert P.plan_text({"design": {"cabinets": [{"type": "filler_base", "width_mm": 50}]}}) == ""


# ─── The AI picture follows the quote (step 4) ───────────────────────────────

@pytest.fixture
def engine(monkeypatch):
    """The free engine on this PC, stood in for: what it was asked, and a picture back."""
    from backend import visualize as V
    asked = []

    async def fake(data, filename, content_type, prompt, *rest):
        asked.append(prompt)
        return {"image": a_picture("#445566"), "model": "stand-in", "mode": "local"}

    monkeypatch.setattr(V, "_comfyui_edit", fake)
    return asked


def make_picture(c, pid, **form):
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), "#888888").save(buf, "JPEG")
    r = c.post("/api/visualize", data={"provider": "comfyui", "local_model": "qwen_edit", "project_id": pid, **form},
               files={"photo": ("room.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_picture_follows_the_quotes_cabinets(engine):
    me = client("me@mine.test")
    pid = send(me, "QT-PIC-1")["client_id"]
    made = make_picture(me, pid)
    assert "Lay the new cabinets out as in this plan: Main wall, 3000 mm wide, left to right, lower: base cabinet 800 mm, " \
           "sink cabinet 800 mm; upper: wall cabinet 600 mm. Do not add an island." in engine[0]
    assert "any new cabinets" not in engine[0]
    assert made["version"]["followed_plan"] is True
    # ...and lands in the client's file, so the client's link shows it.
    token = db()["QT-PIC-1"]["client_token"]
    assert client().get(f"/api/client/{token}").json()["room_pictures"] == [f"/api/client/{token}/ai/1"]


def test_the_plan_can_be_left_out(engine):
    me = client("me@mine.test")
    pid = send(me, "QT-PIC-2")["client_id"]
    made = make_picture(me, pid, follow_plan="false")
    assert "plan" not in engine[0] and "Do not add an island or any new cabinets." in engine[0]
    assert made["version"]["followed_plan"] is False


def test_a_client_without_a_plan_gets_the_picture_as_before(engine):
    me = client("me@mine.test")
    pid = me.post("/api/visualize/projects", data={"client": "Only pictures"}).json()["id"]
    make_picture(me, pid)
    assert "plan" not in engine[0]


def test_another_companys_client_file_gets_no_picture(engine):
    pid = send(client("ali@mine.test"), "QT-PIC-3")["client_id"]
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), "#888888").save(buf, "JPEG")
    r = client("boss@kayu.test").post("/api/visualize", data={"provider": "comfyui", "local_model": "qwen_edit", "project_id": pid},
                                      files={"photo": ("room.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 404
    assert engine == []


# ─── Found in the audit ──────────────────────────────────────────────────────

@pytest.mark.parametrize("bad", ["QT-../../escaped", "QT-..\..\escaped", "QT-a/b", "QT-1\n", "QT-" + "x" * 41, "QT-a b"])
def test_a_quote_number_that_is_a_path_is_refused_and_nothing_is_written(bad, tmp_path):
    r = client("ali@mine.test").post("/quote", json={"quote_id": bad, "client_name": "X",
                                                     "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150}})
    assert r.status_code == 400
    assert not os.path.exists(main.DB_PATH) or bad not in db()
    assert not list(tmp_path.rglob("escaped*")) and not os.path.exists(os.path.join(os.path.dirname(main.PDF_DIR), "escaped.pdf"))


@pytest.mark.parametrize("bad", ["..%5C..%5Csecret", "..%2F..%2Fsecret", "QT-1%0A"])
def test_a_pdf_is_never_read_from_a_path(bad, monkeypatch):
    monkeypatch.delenv("STATIC_TRACE_LOGIN")  # the office network, where /pdf/ is open
    assert TestClient(main.app).get(f"/pdf/{bad}").status_code == 404


def test_on_the_office_network_a_quote_cannot_join_a_client_file_it_names(monkeypatch):
    theirs = client("me@mine.test").post("/api/visualize/projects", data={"client": "Private client"}).json()["id"]
    monkeypatch.delenv("STATIC_TRACE_LOGIN")
    sent = send(TestClient(main.app), "QT-OFFICE-1", client_id=theirs)  # a tablet: nobody logged in
    assert sent["client_id"] != theirs
    assert P._read(theirs).get("quote") is None and P._read(theirs)["client"] == "Private client"


def test_ids_with_a_line_break_are_not_client_files():
    assert P.picture_count("abcdefghij\n") == 0
    assert P.client_pictures("abcdefghij\n") == (None, [])
    assert P.has_file("abcdefghij\n", "mine") is False


# ─── The design screen's "See it in their room": a client file before the quote is sent ───

def design_body(**more):
    return {"client_name": "Puan Aminah", "client_phone": "0123456789",
            "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150}, "placed_cabinets": CABINETS,
            "scene": {"doors": "shaker", "made_up": "x"}, **more}


def test_a_design_not_sent_yet_gets_a_client_file_that_follows_it():
    ali = client("ali@mine.test")
    r = ali.post("/api/projects/QT-DESIGN-1/client-file", json=design_body())
    assert r.status_code == 200, r.text
    pid = r.json()["client_id"]
    draft = db()["QT-DESIGN-1"]
    assert draft["draft"] and draft["company"] == "mine" and draft["client_id"] == pid
    assert "made_up" not in draft["scene"]
    file = ali.get(f"/api/visualize/projects/{pid}").json()
    assert (file["client"], file["phone"]) == ("Puan Aminah", "0123456789")
    assert "sink cabinet 800 mm" in file["plan"]
    # The Studio still doesn't list a draft
    assert all(p.get("quote_id") != "QT-DESIGN-1" for p in ali.get("/api/projects").json())


def test_asking_again_keeps_the_same_file_and_follows_the_changed_design():
    ali = client("ali@mine.test")
    first = ali.post("/api/projects/QT-DESIGN-2/client-file", json=design_body()).json()["client_id"]
    again = ali.post("/api/projects/QT-DESIGN-2/client-file", json=design_body(placed_cabinets=CABINETS[:1])).json()
    assert again["client_id"] == first
    assert "sink" not in ali.get(f"/api/visualize/projects/{first}").json()["plan"]


def test_sending_the_quote_keeps_the_file_made_for_the_design():
    ali = client("ali@mine.test")
    pid = ali.post("/api/projects/QT-DESIGN-3/client-file", json=design_body()).json()["client_id"]
    sent = send(ali, "QT-DESIGN-3")
    assert sent["client_id"] == pid
    assert not db()["QT-DESIGN-3"].get("draft")
    # A sent quote keeps its own design: a body asked with later only names its file
    after = ali.post("/api/projects/QT-DESIGN-3/client-file", json=design_body(placed_cabinets=[])).json()
    assert after["client_id"] == pid and db()["QT-DESIGN-3"]["placed_cabinets"]


def test_another_companys_design_gets_no_client_file():
    send(client("ali@mine.test"), "QT-DESIGN-4")
    r = client("boss@kayu.test").post("/api/projects/QT-DESIGN-4/client-file", json=design_body())
    assert r.status_code == 404


def test_a_client_file_for_a_design_needs_a_login_and_a_quote_number():
    assert client().post("/api/projects/QT-DESIGN-5/client-file", json=design_body()).status_code == 401
    assert client("ali@mine.test").post("/api/projects/not-a-quote/client-file", json=design_body()).status_code == 404


# ─── Pipes and points on the wall (one app, step 2) ───

POINTS = [{"kind": "gas", "wall": 0, "from_left_mm": 600, "from_floor_mm": 1400},
          {"kind": "drain", "from_left_mm": 1500.4, "from_floor_mm": 300},
          {"kind": "made_up", "from_left_mm": 10, "from_floor_mm": 10},
          {"kind": "socket", "from_left_mm": -5, "from_floor_mm": 1100},
          {"kind": "socket", "from_left_mm": "x", "from_floor_mm": 1100}]


def test_a_quote_keeps_its_pipes_and_points_and_drops_what_it_doesnt_know():
    ali = client("ali@mine.test")
    send(ali, "QT-POINTS-1", site_points=POINTS)
    assert db()["QT-POINTS-1"]["site_points"] == [
        {"kind": "gas", "wall": 0, "from_left_mm": 600, "from_floor_mm": 1400},
        {"kind": "drain", "wall": 0, "from_left_mm": 1500, "from_floor_mm": 300}]


def test_the_ai_picture_is_told_where_the_pipes_and_points_are():
    ali = client("ali@mine.test")
    pid = send(ali, "QT-POINTS-2", site_points=POINTS)["client_id"]
    plan = ali.get(f"/api/visualize/projects/{pid}").json()["plan"]
    assert plan.endswith("Fixed points on the main wall (from the left corner, up from the floor): "
                         "gas point at 600 mm, 1400 mm; drain pipe at 1500 mm, 300 mm")
    assert "sink cabinet 800 mm" in plan


def test_a_design_not_sent_yet_takes_its_points_to_the_picture():
    ali = client("ali@mine.test")
    pid = ali.post("/api/projects/QT-POINTS-3/client-file", json=design_body(site_points=POINTS[:1])).json()["client_id"]
    assert "gas point at 600 mm, 1400 mm" in ali.get(f"/api/visualize/projects/{pid}").json()["plan"]


def test_the_studio_keeps_the_points_when_it_saves():
    ali = client("ali@mine.test")
    send(ali, "QT-POINTS-4", site_points=POINTS[:1])
    r = ali.put("/api/projects/QT-POINTS-4", json={"site_points": POINTS[1:2]})
    assert r.status_code == 200, r.text
    assert db()["QT-POINTS-4"]["site_points"] == [{"kind": "drain", "wall": 0, "from_left_mm": 1500, "from_floor_mm": 300}]


def test_the_old_measure_pages_points_reach_the_picture_too():
    project = {"measure": {"walls": [{"name": "Wall A", "length": 3600, "items": [
        {"type": "pipe", "from_left": 900, "from_floor": 500}, {"type": "beam", "from_left": 0, "from_floor": 2400}]}]}}
    assert P.plan_text(project) == "Fixed points on the Wall A (from the left corner, up from the floor): water pipe at 900 mm, 500 mm"


def test_a_design_in_the_wrong_shape_is_left_out_not_a_server_error():
    ali = client("ali@mine.test")
    r = ali.post("/api/projects/QT-DESIGN-3/client-file",
                 json=design_body(wall=[], placed_cabinets=["sink", CABINETS[0]], obstacles="x", total_price="lots"))
    assert r.status_code == 200, r.text
    draft = db()["QT-DESIGN-3"]
    assert "wall" not in draft and draft["placed_cabinets"] == [CABINETS[0]] and draft["obstacles"] == []
    assert "total_price" not in draft


def test_the_water_heater_is_said_where_the_design_puts_it_at_its_centre():
    measure = {"walls": [wall("Wall A", 3600, items=[
        {"type": "water_heater", "from_left": 100, "from_floor": 1800, "width": 400, "height": 600}])]}
    assert "water heater at 300 mm, 2100 mm" in P.plan_text({"measure": measure})


# ─── Measured on the measure page, designed in the sales app ───

def wall(name, length, height=2700, windows=(), items=()):
    return {"name": name, "length": length, "height": height, "windows": list(windows), "items": list(items)}


def test_one_measured_wall_is_the_main_wall_with_its_windows_doors_and_points():
    d = P.design_from_measure({"walls": [wall("Wall A", 3600, 2650,
        windows=[{"from_left": 1200, "width": 1000, "sill": 1050, "height": 1100}],
        items=[{"type": "door", "from_left": 2700, "width": 800},
               {"type": "gas", "from_left": 2000, "from_floor": 600},
               {"type": "water_heater", "from_left": 100, "from_floor": 1800, "width": 400, "height": 600}])]})
    assert d["wall"] == {"width_mm": 3600.0, "height_mm": 2650.0, "depth_mm": 150.0, "shape": "singleWall", "return_mm": 0.0}
    assert d["obstacles"] == [
        {"type": "window", "wall": 0, "distance_from_left_mm": 1200, "distance_from_floor_mm": 1050,
         "width_mm": 1000, "height_mm": 1100},
        {"type": "door", "wall": 0, "distance_from_left_mm": 2700, "distance_from_floor_mm": 0.0,
         "width_mm": 800, "height_mm": 2100.0}]
    assert d["site_points"] == [{"kind": "gas", "wall": 0, "from_left_mm": 2000, "from_floor_mm": 600},
                                {"kind": "water_heater", "wall": 0, "from_left_mm": 300, "from_floor_mm": 2100}]
    assert d["notes"] == []


def test_two_walls_make_an_l_with_wall_b_as_the_main_wall():
    # Going around the kitchen, Wall B has the corner on its left: the sales app's L.
    d = P.design_from_measure({"walls": [
        wall("Wall A", 2000, items=[{"type": "socket", "from_left": 500, "from_floor": 1100},
                                    {"type": "door", "from_left": 100, "width": 800}]),
        wall("Wall B", 3600, items=[{"type": "drain", "from_left": 1500, "from_floor": 300}]),
        wall("Wall C", 1800)]})
    assert d["wall"]["shape"] == "lShape" and d["wall"]["width_mm"] == 3600 and d["wall"]["return_mm"] == 2000
    assert {(p["kind"], p["wall"]) for p in d["site_points"]} == {("socket", 1), ("drain", 0)}
    # Wall A's door is on the return wall, from Wall A's own left end, as measured
    assert d["obstacles"] == [{"type": "door", "wall": 1, "distance_from_left_mm": 100, "distance_from_floor_mm": 0.0,
                               "width_mm": 800, "height_mm": 2100.0}]
    assert any("Wall C" in n for n in d["notes"]) and not any("door" in n for n in d["notes"])


def test_a_window_on_wall_a_stays_in_the_design_of_an_l():
    # It used to be dropped without a word: only the main wall's windows were read.
    d = P.design_from_measure({"walls": [
        wall("Wall A", 3600, windows=[{"from_left": 1200, "width": 1000, "sill": 1050, "height": 1000}]),
        wall("Wall B", 2400, windows=[{"from_left": 3000, "width": 1000, "sill": 1050, "height": 1000}])]})
    assert d["obstacles"] == [{"type": "window", "wall": 1, "distance_from_left_mm": 1200,
                               "distance_from_floor_mm": 1050, "width_mm": 1000, "height_mm": 1000}]
    assert d["notes"] == ["A window on Wall B runs past the wall's end, so it isn't in the 3D design."]


def test_a_design_needs_the_walls_lengths():
    for walls in ([], [wall("Wall A", None)], [wall("Wall A", 3000), wall("Wall B", None)]):
        with pytest.raises(P.HTTPException):
            P.design_from_measure({"walls": walls})


def test_the_sales_app_starts_its_design_from_the_clients_measurements():
    ali = client("ali@mine.test")
    pid = ali.post("/api/projects/QT-MEASURE-1/client-file", json={"client_name": "Puan Aini"}).json()["client_id"]
    assert ali.get(f"/api/visualize/projects/{pid}/design").status_code == 400  # nothing measured yet
    r = ali.put(f"/api/visualize/projects/{pid}/measure", json={"walls": [wall("Wall A", 3200)]})
    assert r.status_code == 200, r.text
    d = ali.get(f"/api/visualize/projects/{pid}/design").json()
    assert d["client_id"] == pid and d["client"] == "Puan Aini" and d["wall"]["width_mm"] == 3200
    assert client("boss@kayu.test").get(f"/api/visualize/projects/{pid}/design").status_code == 404


def test_the_photo_can_send_the_measurements_back_with_wall_a_changed():
    # The photo of the wall reads the measurements, puts its Wall A in, and sends them all back.
    ali = client("ali@mine.test")
    pid = ali.post("/api/projects/QT-MEASURE-2/client-file", json={"client_name": "Encik Lim"}).json()["client_id"]
    ali.put(f"/api/visualize/projects/{pid}/measure", json={
        "walls": [wall("Wall A", 3000, items=[{"type": "gas", "from_left": 2000, "from_floor": 600}]), wall("Wall B", 2000)],
        "layout": {"settings": {"counter": 870}, "walls": [{}, {"upper": False}]}})
    measure = ali.get(f"/api/visualize/projects/{pid}").json()["measure"]
    wall_a = {"name": "Wall A", "length": 3612.0, "height": 2698.0,
              "windows": [{"from_left": 1200.0, "sill": 1050.0, "width": 1000.0, "height": 1100.0}],
              "items": [{"type": "door", "label": "", "from_left": 2700.0, "from_floor": None, "width": 800.0,
                         "height": 2100.0, "out": None}, *measure["walls"][0]["items"]]}
    body = {k: v for k, v in measure.items() if k != "updated"} | {"walls": [wall_a, *measure["walls"][1:]]}
    r = ali.put(f"/api/visualize/projects/{pid}/measure", json=body)
    assert r.status_code == 200, r.text
    d = ali.get(f"/api/visualize/projects/{pid}/design").json()
    assert d["wall"]["return_mm"] == 3612 and d["wall"]["width_mm"] == 2000
    assert d["site_points"] == [{"kind": "gas", "wall": 1, "from_left_mm": 2000, "from_floor_mm": 600}]


# ─── One client list and one message (one app, step 3) ───

def a_picture_only_client(c, name="Cik Ros") -> str:
    r = c.post("/api/visualize/projects", data={"client": name, "phone": "0199", "lang": "ms"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_the_client_list_says_each_clients_language_and_if_they_were_measured():
    ali = client("ali@mine.test")
    pid = a_picture_only_client(ali)
    ali.put(f"/api/visualize/projects/{pid}/measure", json={"walls": [{"name": "Wall A", "length": 3000}]})
    row = next(p for p in ali.get("/api/visualize/projects").json() if p["id"] == pid)
    assert row["lang"] == "ms" and row["measured"] is True and row["quote_id"] is None


def test_a_design_for_a_client_with_pictures_joins_their_file():
    ali = client("ali@mine.test")
    pid = a_picture_only_client(ali)
    r = ali.post("/api/projects/QT-JOIN-1/client-file", json={"client_name": "Cik Ros", "client_id": pid})
    assert r.json()["client_id"] == pid
    assert ali.get(f"/api/visualize/projects/{pid}").json()["quote"]["id"] == "QT-JOIN-1"
    # Sending the quote keeps it there
    assert send(ali, "QT-JOIN-1", client_name="Cik Ros")["client_id"] == pid


def test_another_companys_client_file_cannot_be_joined():
    pid = a_picture_only_client(client("boss@kayu.test"))
    got = client("ali@mine.test").post("/api/projects/QT-JOIN-2/client-file", json={"client_id": pid}).json()["client_id"]
    assert got != pid


def test_the_clients_language_is_kept_with_the_quote_and_their_file():
    ali = client("ali@mine.test")
    sent = send(ali, "QT-LANG-1", client_lang="ms")
    assert db()["QT-LANG-1"]["client_lang"] == "ms"
    assert ali.get(f"/api/visualize/projects/{sent['client_id']}").json()["lang"] == "ms"
    send(ali, "QT-LANG-2", client_lang="fr")
    assert "client_lang" not in db()["QT-LANG-2"]


# ─── The client page: parts in any order (one app, step 4) ───

def a_made_picture(pid, **look):
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buf, "PNG")
    image = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return P.save_version(pid, {"image": image, "model": "test"}, look, None)


def test_the_look_picked_for_a_picture_starts_the_design():
    ali = client("ali@mine.test")
    pid = a_picture_only_client(ali)
    a_made_picture(pid, style="shaker", finish="white_matte", countertop="white_quartz", hardware="none")
    ali.put(f"/api/visualize/projects/{pid}/measure", json={"walls": [{"name": "Wall A", "length": 3000}]})
    look = ali.get(f"/api/visualize/projects/{pid}/design").json()["look"]
    # The colour and handles as picked: "minimalist" alone has charcoal base cabinets
    assert look == {"style_archetype": "minimalist", "benchtop_material": "quartz_calacatta",
                    "scene": {"doors": "shaker", "colour": "white_matte", "handles": "none"}}


def test_the_designs_colour_and_handles_go_back_to_the_picture():
    quote = {"style_archetype": "minimalist", "benchtop_material": "quartz_calacatta",
             "scene": {"doors": "shaker", "colour": "white_matte", "handles": "brushed_brass"}}
    assert P.look_of(quote) == {"finish": "white_matte", "hardware": "brushed_brass",
                                "countertop": "white_quartz", "style": "shaker"}
    # Without them, the style's own, as before
    assert P.look_of({"style_archetype": "minimalist"})["hardware"] == "none"


def test_a_look_with_no_style_match_still_keeps_its_colour():
    assert P.sales_look_of({"finish": "navy", "countertop": "oak_butcher", "style": "fluted"}) ==         {"scene": {"colour": "navy"}}
    assert P.sales_look_of(None) == {}
    assert P.sales_look_of({"finish": "light_oak", "hardware": "stainless"})["style_archetype"] == "nordic"


def test_the_client_page_knows_when_the_design_look_changed_after_the_picture():
    ali = client("ali@mine.test")
    pid = a_picture_only_client(ali)
    a_made_picture(pid, style="flat_modern", finish="light_oak", countertop="white_quartz", hardware="brushed_brass")
    assert ali.get(f"/api/visualize/projects/{pid}").json()["look_changed"] is False  # no design look yet
    send(ali, "QT-LOOK-1", client_id=pid, style_archetype="japandi", benchtop_material="quartz_calacatta")
    assert ali.get(f"/api/visualize/projects/{pid}").json()["look_changed"] is False  # the same look
    send(ali, "QT-LOOK-1", client_id=pid, style_archetype="industrial", benchtop_material="quartz_calacatta")
    row = next(p for p in ali.get("/api/visualize/projects").json() if p["id"] == pid)
    assert row["look_changed"] is True
    a_made_picture(pid, **P._read(pid)["options"])  # a new picture in the new look
    assert ali.get(f"/api/visualize/projects/{pid}").json()["look_changed"] is False


# ─── The picture follows the measure (one app, step 5) ───

KITCHEN = {
    "wall": {"width_mm": 3000, "height_mm": 2700, "depth_mm": 150},
    # x_mm: the cabinet's middle from the middle of the wall
    "placed_cabinets": [
        {"cabinet_type": "base_sink_800", "width_mm": 800, "height_mm": 850, "depth_mm": 600, "x_mm": -500},       # 600-1400 from the left
        {"cabinet_type": "base_hob_600", "width_mm": 600, "height_mm": 850, "depth_mm": 600, "x_mm": 300},         # 1500-2100
        {"cabinet_type": "rangehood_600", "width_mm": 600, "height_mm": 400, "depth_mm": 500, "x_mm": 300, "kind": "hood"},
        {"cabinet_type": "wall_600", "width_mm": 600, "height_mm": 700, "depth_mm": 350, "x_mm": 1100, "kind": "wall"},  # 2300-2900
    ],
    "obstacles": [{"type": "window", "distance_from_left_mm": 700, "width_mm": 600,
                   "distance_from_floor_mm": 1000, "height_mm": 1000}],
    "site_points": [{"kind": "gas", "wall": 0, "from_left_mm": 1800, "from_floor_mm": 300},
                    {"kind": "hood_vent", "wall": 0, "from_left_mm": 1800, "from_floor_mm": 2200}],
}


def test_the_picture_is_told_the_windows_and_what_sits_where():
    plan = P.plan_text({"design": P.design_of(KITCHEN)})
    assert "Windows and doors on the main wall (from the left corner): window 700 mm from the left, 600 mm wide, its sill 1000 mm up" in plan
    assert "gas point at 1800 mm" in plan
    assert ("On the main wall the sink cabinet is under the window, no wall cabinets in front of the window, "
            "the hob is at the gas point, the cooker hood is under the vent hole") in plan


def test_a_wall_cabinet_over_the_window_is_not_called_clear():
    kitchen = {**KITCHEN, "placed_cabinets": KITCHEN["placed_cabinets"] +
               [{"cabinet_type": "wall_600", "width_mm": 600, "height_mm": 700, "depth_mm": 350, "x_mm": -500, "kind": "wall"}]}
    plan = P.plan_text({"design": P.design_of(kitchen)})
    assert "the sink cabinet is under the window" in plan
    assert "no wall cabinets in front of the window" not in plan


def test_measured_walls_tell_their_windows_and_doors_before_any_design():
    plan = P.plan_text({"measure": {"walls": [{"name": "Wall A", "length": 3000, "windows": [
        {"from_left": 900, "sill": 1050, "width": 1200, "height": 1000}],
        "items": [{"type": "door", "from_left": 2200, "width": 800}]}]}})
    assert plan == ("Windows and doors on Wall A (from the left corner): window 900 mm from the left, 1200 mm wide, "
                    "its sill 1050 mm up; door 2200 mm from the left, 800 mm wide")


def test_a_design_picture_is_marked_when_the_design_changes_after_it():
    ali = client("ali@mine.test")
    pid = send(ali, "QT-FOLLOW-1", **KITCHEN)["client_id"]
    look = {"style": "flat_modern", "finish": "light_oak", "countertop": "white_quartz", "hardware": "brushed_brass"}
    a_made_picture(pid, **look)  # a look picture: the plan unticked
    a_made_picture(pid, **look, followed_plan=True, design_sig=P.design_sig(P._read(pid)))
    got = ali.get(f"/api/visualize/projects/{pid}").json()
    assert [v["kind"] for v in got["versions"]] == ["look", "design"]
    assert got["picture_kind"] == "design" and got["design_changed"] is False and got["has_plan"] is True
    # The sink moves: the design picture no longer shows the design
    moved = [{**KITCHEN["placed_cabinets"][0], "x_mm": -1000}] + KITCHEN["placed_cabinets"][1:]
    send(ali, "QT-FOLLOW-1", **{**KITCHEN, "placed_cabinets": moved})
    got = ali.get(f"/api/visualize/projects/{pid}").json()
    assert got["design_changed"] is True and [v["outdated"] for v in got["versions"]] == [False, True]
    row = next(p for p in ali.get("/api/visualize/projects").json() if p["id"] == pid)
    assert row["design_changed"] is True and row["picture_kind"] == "design"
    # Sent again unchanged: nothing new to say
    a_made_picture(pid, **look, followed_plan=True, design_sig=P.design_sig(P._read(pid)))
    assert ali.get(f"/api/visualize/projects/{pid}").json()["design_changed"] is False


def test_a_phone_can_fetch_the_sales_apps_name_and_icons_without_logging_in():
    # Adding the app to a phone's home screen fetches these without the login cookie.
    for path in ("/sales/manifest.json", "/sales/favicon.png", "/sales/icons/Icon-180.png"):
        assert A._OPEN_EVERYWHERE.fullmatch(path), path
    for path in ("/sales/", "/sales/main.dart.js", "/sales/icons/../main.dart.js", "/sales/manifest.json.bak"):
        assert not A._OPEN_EVERYWHERE.fullmatch(path), path


def test_a_blind_corner_is_named_as_one():
    design = P.design_of({"wall": {"width_mm": 2276, "return_mm": 1040, "shape": "lShape", "return_side": "right"},
                          "placed_cabinets": [{"cabinet_type": "corner_blind_1000", "width_mm": 1000, "x_mm": 638}]})
    assert "blind corner cabinet (its end hidden in the corner) 1000 mm" in P.plan_text({"design": design})
