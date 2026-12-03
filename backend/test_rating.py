"""Good or bad on each AI picture, kept with the picture so our own AI can learn
from it later.

Run from the repo root:  python -m pytest backend/test_rating.py
"""
from backend.test_client_file import KITCHEN, add_ai_picture, client, scratch, send  # noqa: F401 - scratch is the fixture


def rate(c, pid, n, **body):
    return c.put(f"/api/visualize/projects/{pid}/versions/{n}/rating", json=body)


def rating_of(c, pid, n):
    return next(v for v in c.get(f"/api/visualize/projects/{pid}").json()["versions"] if v["n"] == n).get("rating")


def test_a_bad_picture_keeps_why_and_a_good_one_just_good():
    ali = client("ali@mine.test")
    pid = send(ali, "QT-RATE-1", **KITCHEN)["client_id"]
    n = add_ai_picture(pid)["n"]

    assert rate(ali, pid, n, good=False, reasons=["wrong_place", "looks_fake", "wrong_place"], note=" hood too low ").status_code == 200
    r = rating_of(ali, pid, n)
    assert (r["good"], r["reasons"], r["note"], r["by"]) == (False, ["wrong_place", "looks_fake"], "hood too low", "ali@mine.test")

    rate(ali, pid, n, good=True, reasons=["looks_fake"], note="x")
    r = rating_of(ali, pid, n)
    assert (r["good"], r["reasons"], r["note"]) == (True, [], "")

    rate(ali, pid, n, good=None)  # taken back
    assert rating_of(ali, pid, n) is None


def test_ratings_are_checked_and_only_for_your_own_pictures():
    ali = client("ali@mine.test")
    pid = send(ali, "QT-RATE-2", **KITCHEN)["client_id"]
    n = add_ai_picture(pid)["n"]
    assert rate(ali, pid, n, good="yes").status_code == 400
    assert rate(ali, pid, n, good=False, reasons=["ugly"]).status_code == 400
    assert rate(ali, pid, n + 1, good=True).status_code == 404
    assert rate(client("boss@kayu.test"), pid, n, good=True).status_code == 404
    assert rating_of(ali, pid, n) is None
