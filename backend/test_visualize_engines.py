"""What the visualizer sends to the cloud picture engines, and what it does with
the answers. OpenAI and Google are stand-ins here: nothing is sent and nothing is
charged. Their rules are from the official documentation as of 2026-12-01.

Run from the repo root:  python -m pytest backend/test_visualize_engines.py
"""

import asyncio
import base64
import email
import email.policy
import importlib.util
import io
import json
import os
import sys
import threading

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import visualize as V  # noqa: E402

KEY = "sk-test-0123456789abcdef"
NEW = (20, 160, 60)  # the colour the stand-in engine paints everything
REAL_CLIENT = httpx.AsyncClient
# Pasting a painted part back needs scipy (it is in requirements.txt).
paste_back = pytest.mark.skipif(importlib.util.find_spec("scipy") is None, reason="scipy is not installed")


def photo(w=1600, h=1200, orientation=None) -> bytes:
    """A room-like photo; with the place in it, as phones do."""
    im = Image.linear_gradient("L").resize((w, h)).convert("RGB")
    ImageDraw.Draw(im).rectangle([w * .3, h * .4, w * .7, h * .8], fill=(150, 90, 40))
    ex = Image.Exif()
    ex[0x010F] = "PhoneMaker"
    ex[0x8825] = {1: "N", 2: (3.0, 8.0, 24.0), 3: "E", 4: (101.0, 41.0, 12.0)}
    if orientation:
        ex[0x0112] = orientation
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92, exif=ex.tobytes())
    return buf.getvalue()


def painted(w=800, h=600) -> bytes:
    """As the page makes it: opaque strokes on a see-through picture."""
    m = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(m).rectangle([w * .4, h * .45, w * .6, h * .7], fill=(224, 48, 42, 255))
    buf = io.BytesIO()
    m.save(buf, "PNG")
    return buf.getvalue()


def picture(size) -> str:
    buf = io.BytesIO()
    Image.new("RGB", size, NEW).save(buf, "JPEG", quality=95)
    return base64.b64encode(buf.getvalue()).decode()


def form(request: httpx.Request) -> dict:
    """The multipart form of a request: name -> text, or (type, bytes) for the photo."""
    head = b"Content-Type: " + request.headers["content-type"].encode() + b"\r\n\r\n"
    msg = email.message_from_bytes(head + request.content, policy=email.policy.HTTP)
    out = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        body = part.get_payload(decode=True)
        out[name] = (part.get_content_type(), body) if part.get_filename() else body.decode()
    return out


@pytest.fixture
def web(monkeypatch):
    """Answers the engines' requests; `web.calls` keeps them."""
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "OPENAI_IMAGE_MODEL", "OPENAI_IMAGE_COMPLEXITY", "GEMINI_IMAGE_MODEL"):
        monkeypatch.delenv(k, raising=False)

    class Web:
        calls: list = []
        answer = None

    web = Web()
    web.calls = []

    def handle(request):
        web.calls.append(request)
        return web.answer(request)
    monkeypatch.setattr(V.httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handle), **kw))
    return web


@pytest.fixture
def openai(web, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)

    def answer(request):
        w, h = map(int, form(request)["size"].split("x"))
        return httpx.Response(200, json={"created": 1, "data": [{"b64_json": picture((w, h))}], "output_format": "jpeg"})
    web.answer = answer
    return web


def run_openai(data=None, quality="medium", mask=None, charged=None, prompt="Replace the cabinets"):
    return asyncio.run(V._openai_edit(data or photo(), "image/jpeg", prompt, quality, mask, charged or (lambda usd: None)))


def image(result) -> tuple[str, Image.Image]:
    head, _, b64 = result["image"].partition(",")
    return head, Image.open(io.BytesIO(base64.b64decode(b64)))


# ─── OpenAI: what is sent ────────────────────────────────────────────────────

def test_openai_gets_the_request_its_documentation_asks_for(openai):
    r = run_openai(quality="high")
    req = openai.calls[0]
    f = form(req)
    assert len(openai.calls) == 1 and str(req.url) == "https://api.openai.com/v1/images/edits" and req.method == "POST"
    assert req.headers["authorization"] == f"Bearer {KEY}"
    assert f["model"] == "gpt-image-2.6-sunburst" and f["prompt"] == "Replace the cabinets" and f["n"] == "1"
    assert f["quality"] == "high" and f["output_format"] == "jpeg" and f["complexity"] == "low"
    assert set(f) == {"model", "prompt", "quality", "size", "n", "output_format", "complexity", "image"}
    assert f["image"][0] == "image/jpeg"
    assert r["mode"] == "live" and "gpt-image-2.6-sunburst" in r["model"] and KEY not in json.dumps(r)


def test_openai_gets_the_photo_upright_and_without_the_place(openai):
    run_openai(photo(orientation=6))  # held upright: stored sideways, 1600 x 1200
    f = form(openai.calls[0])
    sent = Image.open(io.BytesIO(f["image"][1]))
    assert sent.size == (1200, 1600) and len(sent.getexif()) == 0
    assert b"PhoneMaker" not in f["image"][1] and b"GPS" not in f["image"][1]
    w, h = map(int, f["size"].split("x"))
    assert h > w


def test_openai_gets_a_big_photo_made_smaller(openai):
    run_openai(photo(4032, 3024))
    assert Image.open(io.BytesIO(form(openai.calls[0])["image"][1])).size == (2048, 1536)


@pytest.mark.parametrize("w,h", [(4032, 3024), (3024, 4032), (1600, 1067), (1920, 1080), (1080, 1920), (1000, 1000), (2399, 1600),
                                 (3000, 1000), (1000, 3000), (2990, 1000), (1000, 2985), (1284, 2778), (640, 427), (777, 1234), (200, 150)])
def test_openai_sizes_keep_the_photos_shape_and_openais_rules(w, h):
    a, b = V._openai_size(w, h)
    assert a % 16 == 0 and b % 16 == 0
    assert 655_360 <= a * b <= 8_294_400 and max(a, b) <= 2560  # above 2560 x 1440 is "experimental"
    assert max(a, b) <= 3 * min(a, b)
    assert abs((a / b) / (w / h) - 1) < 0.012, (a, b)
    assert 0.75 < a * b / (1536 * 1024) < 1.35  # the cost stays about the same


@pytest.mark.parametrize("w,h,size", [(4032, 3024, (1472, 1104)), (3024, 4032, (1104, 1472)), (1920, 1080, (1792, 1008)),
                                      (1536, 1024, (1536, 1024)), (1000, 1000, (1248, 1248))])
def test_common_photo_shapes_are_matched_exactly(w, h, size):
    """So the new picture lies exactly over the photo, on the slider and when pasting back."""
    assert V._openai_size(w, h) == size and size[0] * h == size[1] * w


def test_a_photo_openai_would_refuse_for_its_shape_is_not_sent(openai):
    with pytest.raises(HTTPException) as e:
        run_openai(photo(4000, 1000))
    assert e.value.status_code == 400 and "long and narrow" in e.value.detail and openai.calls == []


def test_complexity_only_goes_to_the_models_that_have_it(openai, monkeypatch):
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "gpt-image-2.5-flare")
    run_openai()
    f = form(openai.calls[0])
    assert f["model"] == "gpt-image-2.5-flare" and "complexity" not in f
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare")
    monkeypatch.setenv("OPENAI_IMAGE_COMPLEXITY", "high")
    run_openai()
    assert form(openai.calls[1])["complexity"] == "high"


def test_an_empty_setting_means_the_default(openai, monkeypatch):
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "")  # as in /etc/visualizer.env: the line is there, with nothing after =
    monkeypatch.setenv("OPENAI_IMAGE_COMPLEXITY", "")
    run_openai()
    f = form(openai.calls[0])
    assert f["model"] == "gpt-image-2.6-sunburst" and f["complexity"] == "low"


def test_without_a_key_nothing_is_sent(web):
    r = run_openai()
    assert r["mode"] == "demo" and web.calls == []


@pytest.mark.parametrize("engine", ["openai", "gemini", "comfyui"])
def test_the_painted_area_reaches_every_engine(monkeypatch, engine):
    """Through the route the page uses, not just the engine's own function."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    monkeypatch.setenv("VIZ_AUTH", "off")
    got = {}

    def fake(*args, **kwargs):
        got["mask"] = [a for a in [*args, *kwargs.values()] if a == painted()]

        async def result():
            return {"mode": "live", "model": engine, "image": "data:image/jpeg;base64," + picture((8, 8))}
        return result()
    monkeypatch.setattr(V, {"openai": "_openai_edit", "gemini": "_gemini_edit", "comfyui": "_comfyui_edit"}[engine], fake)
    app = FastAPI()
    app.include_router(V.router)
    r = TestClient(app).post("/api/visualize", data={"provider": engine, "local_model": "qwen_edit"},
                             files={"photo": ("a.jpg", photo(), "image/jpeg"), "mask": ("mask.png", painted(), "image/png")})
    assert r.status_code == 200, r.text
    assert len(got["mask"]) == 1


# ─── OpenAI: what comes back ─────────────────────────────────────────────────

def test_the_whole_picture_is_used_when_nothing_is_painted(openai):
    head, im = image(run_openai())
    assert head == "data:image/jpeg;base64" and im.size == V._openai_size(1600, 1200)


@paste_back
def test_only_the_painted_part_changes(openai):
    original = Image.open(io.BytesIO(photo())).convert("RGB")
    head, im = image(run_openai(mask=painted()))
    assert head == "data:image/png;base64" and im.size == (1600, 1200)
    assert im.getpixel((800, 660)) != original.getpixel((800, 660))  # painted
    assert all(abs(a - b) < 12 for a, b in zip(im.getpixel((800, 660)), NEW))
    for spot in ((30, 30), (1570, 30), (30, 1170), (1570, 1170), (800, 60), (60, 600)):  # far from it: exactly the photo
        assert im.getpixel(spot) == original.getpixel(spot), spot


@paste_back
def test_painting_works_on_a_photo_held_upright(openai):
    _, im = image(run_openai(photo(orientation=6), mask=painted(600, 800)))
    assert im.size == (1200, 1600)
    assert all(abs(a - b) < 12 for a, b in zip(im.getpixel((600, 900)), NEW))


@paste_back
def test_an_empty_mask_is_refused_before_anything_is_sent(openai):
    buf = io.BytesIO()
    Image.new("RGBA", (800, 600), (0, 0, 0, 0)).save(buf, "PNG")
    with pytest.raises(HTTPException) as e:
        run_openai(mask=buf.getvalue())
    assert e.value.status_code == 400 and openai.calls == []


@pytest.mark.parametrize("engine", ["openai", "gemini"])
@pytest.mark.parametrize("missing", ["scipy", "numpy"])
def test_painting_is_refused_before_paying_when_it_could_not_be_pasted_back(openai, gemini, monkeypatch, engine, missing):
    monkeypatch.setitem(sys.modules, missing, None)  # as if it weren't installed
    paid = []
    with pytest.raises(HTTPException) as e:
        run_openai(mask=painted(), charged=paid.append) if engine == "openai" else \
            asyncio.run(V._gemini_edit(photo(), "x", "low", painted(), paid.append))
    assert "Painting doesn't work on this server yet" in e.value.detail and openai.calls == [] and paid == []


def test_without_painting_it_needs_neither(openai, monkeypatch):
    for missing in ("scipy", "numpy"):
        monkeypatch.setitem(sys.modules, missing, None)
    assert run_openai()["mode"] == "live"


@pytest.mark.parametrize("bad", [b"not a picture", b"", photo()[:400]], ids=["text", "empty", "cut off"])
def test_an_unreadable_photo_is_refused_before_anything_is_sent(openai, bad):
    with pytest.raises(HTTPException) as e:
        asyncio.run(V._openai_edit(bad, "image/jpeg", "x", "low", None))
    assert e.value.status_code == 400 and openai.calls == []


@paste_back
def test_heavy_picture_work_does_not_hold_up_the_server(openai, monkeypatch):
    threads = []
    for name in ("_photo_to_send", "_prep_mask", "_finish_masked"):
        real = getattr(V, name)

        def seen(*args, real=real, name=name):
            threads.append((name, threading.current_thread() is threading.main_thread()))
            return real(*args)
        monkeypatch.setattr(V, name, seen)
    run_openai(mask=painted())
    assert [n for n, _ in threads] == ["_photo_to_send", "_prep_mask", "_finish_masked"]
    assert not any(on_main for _, on_main in threads)


# ─── OpenAI: when it goes wrong ──────────────────────────────────────────────

def refuse(status, code=None, message="", raw=None):
    return lambda request: httpx.Response(status, json={"error": {"message": message, "type": "x", "param": None, "code": code}}) \
        if raw is None else httpx.Response(status, content=raw)


@pytest.mark.parametrize("answer,says", [
    (refuse(401, "invalid_api_key", f"Incorrect API key provided: {KEY[:7]}*********cdef."), "didn't accept the key"),
    (refuse(429, "insufficient_quota", "You exceeded your current quota"), "no credit left"),
    (refuse(400, "billing_hard_limit_reached", "Billing hard limit has been reached"), "no credit left"),
    (refuse(429, "credit_balance_exhausted", "Your prepaid credits are used up"), "no credit left"),
    (refuse(429, "rate_limit_exceeded", "Rate limit reached"), "busy"),
    (refuse(400, "moderation_blocked", "Your request was rejected by the safety system"), "refused this photo"),
    (refuse(404, "model_not_found", "The model does not exist"), "doesn't have the model gpt-image-2.6-sunburst"),
    (refuse(403, None, "Your organization must be verified to use the model."), "Your organization must be verified"),
    (refuse(400, "invalid_value", "Invalid size"), "OpenAI error: Invalid size"),
    (refuse(400, None, f"something with {KEY} in it"), "something with (key) in it"),
    (refuse(500, raw=b"<html>oops</html>"), "OpenAI error: status 500"),
    (refuse(503, raw=b"[]"), "OpenAI error: status 503"),
    (refuse(500, raw=b'{"error": "text"}'), "OpenAI error: status 500"),
    (refuse(504, raw=b"<html>Gateway timeout</html>"), "OpenAI error: status 504"),
])
def test_refusals_are_plain_and_never_show_the_key(openai, answer, says):
    openai.answer = answer
    paid = []
    with pytest.raises(HTTPException) as e:
        run_openai(charged=paid.append)
    assert e.value.status_code == 502 and says in e.value.detail, e.value.detail
    assert "sk-" not in e.value.detail and len(e.value.detail) < 330
    # Not charged, but for a photo it looked at and a gateway that stopped waiting for it.
    assert paid == ([None] if "refused this photo" in says or "504" in says else [])


@pytest.mark.parametrize("status,counts", [(400, 0), (404, 0), (429, 0), (500, 0), (502, 1), (503, 0), (504, 1), (520, 1), (524, 1), (527, 1), (528, 0)])
def test_a_gateway_that_stops_waiting_may_hide_a_picture_that_was_made(openai, gemini, status, counts):
    openai.answer = refuse(status, raw=b"<html>x</html>")
    for send in (lambda paid: run_openai(charged=paid.append),
                 lambda paid: asyncio.run(V._gemini_edit(photo(), "x", "low", None, paid.append))):
        paid = []
        with pytest.raises(HTTPException):
            send(paid)
        assert paid == [None] * counts


@pytest.mark.parametrize("body", [b"{}", b'{"data": []}', b'{"data": [{"url": "x"}]}', b'{"data": null}', b"not json", b'{"data": [{"b64_json": null}]}'])
def test_an_answer_without_a_picture_counts_as_charged(openai, body):
    openai.answer = lambda request: httpx.Response(200, content=body)
    paid = []
    with pytest.raises(HTTPException) as e:
        run_openai(charged=lambda usd: paid.append(1))
    assert e.value.detail == "OpenAI answered without a picture." and paid


@paste_back
def test_charged_once_for_a_picture(openai):
    paid = []
    run_openai(mask=painted(), charged=lambda usd: paid.append(1))
    assert paid == [1]


@pytest.mark.parametrize("error,counts", [
    (httpx.ReadTimeout, True), (httpx.ReadError, True), (httpx.RemoteProtocolError, True), (httpx.DecodingError, True),
    (httpx.ConnectError, False), (httpx.ConnectTimeout, False), (httpx.PoolTimeout, False), (httpx.WriteError, False),
    (httpx.WriteTimeout, False), (httpx.ProxyError, False), (httpx.UnsupportedProtocol, False), (httpx.LocalProtocolError, False)])
def test_one_that_was_sent_may_have_been_charged_and_one_that_never_arrived_was_not(openai, gemini, error, counts):
    def answer(request):
        raise error("x", request=request)
    openai.answer = answer
    for says, send in (("OpenAI can't be reached. Try again.", lambda paid: run_openai(charged=paid.append)),
                       ("Gemini unreachable: x", lambda paid: asyncio.run(V._gemini_edit(photo(), "x", "low", None, paid.append)))):
        paid = []
        with pytest.raises(HTTPException) as e:
            send(paid)
        assert e.value.detail == says and paid == ([None] if counts else [])


@pytest.mark.parametrize("engine", ["openai", "gemini"])
def test_one_being_made_when_the_server_stops_may_have_been_charged(monkeypatch, engine):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_API_KEY", "gm-test")

    async def stopped():
        sent = asyncio.Event()

        async def never_answers(request):
            sent.set()
            await asyncio.sleep(60)
        monkeypatch.setattr(V.httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(never_answers), **kw))
        paid = []
        work = asyncio.create_task(V._openai_edit(photo(), "image/jpeg", "x", "low", None, paid.append) if engine == "openai"
                                   else V._gemini_edit(photo(), "x", "low", None, paid.append))
        await asyncio.wait_for(sent.wait(), 20)
        work.cancel()
        with pytest.raises(asyncio.CancelledError):
            await work
        return paid
    assert asyncio.run(stopped()) == [None]


def test_openais_real_cost_is_passed_on(openai):
    usage = {"input_tokens_details": {"text_tokens": 155, "image_tokens": 1452}, "output_tokens": 1294}
    for said, cost in ((usage, 0.05121), (None, None), ("odd", None)):
        openai.answer = lambda request: httpx.Response(200, json={"data": [{"b64_json": picture((16, 16))}], "usage": said})
        paid = []
        run_openai(charged=paid.append)
        assert paid == [cost]


# ─── Gemini: the same care ───────────────────────────────────────────────────

@pytest.fixture
def gemini(web, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gm-test")
    web.answer = lambda request: httpx.Response(200, json={"steps": [
        {"type": "thought", "content": [{"type": "image", "data": picture((8, 8))}]},
        {"type": "model_output", "content": [{"type": "text", "text": "Here"}, {"type": "image", "data": picture((1200, 896))}]}]})
    return web


def test_gemini_gets_the_request_its_documentation_asks_for(gemini):
    asyncio.run(V._gemini_edit(photo(orientation=6), "Replace the cabinets", "high", None))
    req, body = gemini.calls[0], json.loads(gemini.calls[0].content)
    assert str(req.url) == "https://generativelanguage.googleapis.com/v1beta/interactions" and req.headers["x-goog-api-key"] == "gm-test"
    assert body["model"] == "gemini-nano-banana-2.1" and body["input"][0] == {"type": "text", "text": "Replace the cabinets"}
    assert body["response_format"] == {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "3:4", "image_size": "2K"}
    sent = Image.open(io.BytesIO(base64.b64decode(body["input"][1]["data"])))
    assert sent.size == (1200, 1600) and len(sent.getexif()) == 0


@paste_back
def test_gemini_holds_to_the_painted_part(gemini):
    original = Image.open(io.BytesIO(photo())).convert("RGB")
    head, im = image(asyncio.run(V._gemini_edit(photo(), "x", "medium", painted())))
    assert head == "data:image/png;base64" and im.size == (1600, 1200)
    assert all(abs(a - b) < 12 for a, b in zip(im.getpixel((800, 660)), NEW))
    assert im.getpixel((30, 30)) == original.getpixel((30, 30))


def test_gemini_without_credit_costs_nothing(gemini):
    gemini.answer = lambda r: httpx.Response(429, json={"error": {"message": "Your prepayment credits are depleted."}})
    paid = []
    with pytest.raises(HTTPException):
        asyncio.run(V._gemini_edit(photo(), "x", "low", None, paid.append))
    assert paid == []


@pytest.mark.parametrize("answer", [b'{"steps": [{"type": "model_output", "content": [{"type": "text", "text": "no"}]}]}', b"{}", b"[]", b"not json",
                                    b'{"steps": 5}', b'{"steps": ["x"]}'])
def test_gemini_answering_without_a_picture_may_have_charged_for_reading_it(gemini, answer):
    gemini.answer = lambda r: httpx.Response(200, content=answer)
    paid = []
    with pytest.raises(HTTPException) as e:
        asyncio.run(V._gemini_edit(photo(), "x", "low", None, paid.append))
    assert "without a picture" in e.value.detail and paid == [None]


@pytest.mark.parametrize("quality,usd", [("low", 0.0346), ("medium", 0.0346), ("high", 0.0514)])
def test_geminis_price_is_passed_on(gemini, quality, usd):
    paid = []
    asyncio.run(V._gemini_edit(photo(), "x", quality, None, paid.append))
    assert paid == [pytest.approx(usd)]
