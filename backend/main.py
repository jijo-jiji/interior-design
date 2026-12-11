"""
Static Trace — FastAPI Backend
Handles pricing, PDF generation, and CRM lead logging.
The Flutter app calls POST /quote when the salesperson finalises a layout.
"""

from __future__ import annotations

import html
import io
import json
import math
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import os
import re
import secrets
import tempfile
import threading
import base64
from pathlib import Path

try:
    from backend.dxf_exporter import generate_dxf
    from backend.cutlist_generator import generate_cutlist_csv
    from backend import catalog as catalog_lib
    from backend.visualize import owner_pages, router as visualize_router
    from backend.visualize_auth import (LOCAL_COMPANY, auth_on, company_details, current_user, gate as login_gate,
                                        home_company, load as load_accounts, login_everywhere, read_json,
                                        read_session, session_of, user_name, write_json)
    from backend import visualize_projects as client_files
except ImportError:
    from dxf_exporter import generate_dxf
    from cutlist_generator import generate_cutlist_csv
    import catalog as catalog_lib
    from visualize import owner_pages, router as visualize_router
    from visualize_auth import (LOCAL_COMPANY, auth_on, company_details, current_user, gate as login_gate,
                                home_company, load as load_accounts, login_everywhere, read_json,
                                read_session, session_of, user_name, write_json)
    import visualize_projects as client_files

# HTTPS for the browser sales app (needs the `cryptography` package; without
# it the server still runs, over http only).
try:
    try:
        from backend import office_https
    except ImportError:
        import office_https
except ImportError:
    office_https = None

# ─── App ─────────────────────────────────────────────────────────────────────

if os.environ.get("STATIC_TRACE_LOGIN", "").strip().lower() == "everything" and not auth_on():
    # Online with nobody logged in would show every company's quotes to anyone.
    raise RuntimeError("STATIC_TRACE_LOGIN=everything is for putting it online, so it doesn't run with "
                       "VIZ_AUTH=off. Without logins, run it on the office network only.")

app = FastAPI(
    title="Static Trace API",
    version="1.0.0",
    description="Pricing engine and PDF quotation generator for kitchen layouts.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
# Login (see visualize_auth.py; VIZ_AUTH=off for local use only). Normally it covers
# the visualizer, and quotes, prices and the Studio have none: keep this server on the
# office network. With STATIC_TRACE_LOGIN=everything it covers everything, and each
# company sees only its own quotes and price list.
app.middleware("http")(login_gate)

# Set by `python main.py` when the secure (https) server is running.
app.state.https_port = None


@app.middleware("http")
async def fresh_pages(request: Request, call_next):
    """The apps' pages and code are checked with the server each time they open (an
    unchanged file answers 304, so it stays quick): after an update the new version
    shows on the next load, not a stale copy. The Studio's code files carry their
    version in their names, so the browser keeps those."""
    response = await call_next(request)
    path = request.scope["path"]
    if (path.startswith(("/sales", "/visualize", "/portal", "/studio")) and not path.startswith("/studio/assets/")
            and "cache-control" not in response.headers):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.middleware("http")
async def sales_app_over_https(request: Request, call_next):
    """Browsers only allow the camera on https, so the sales app at
    http://...:8000/sales is sent to the same page on the https port."""
    https_port = app.state.https_port
    path = request.url.path
    if (
        https_port
        and request.url.scheme == "http"
        and (path == "/sales" or path.startswith("/sales/"))
    ):
        host = request.url.hostname or "localhost"
        if ":" in host:  # IPv6 literal
            host = f"[{host}]"
        target = request.url.replace(scheme="https", netloc=f"{host}:{https_port}")
        return RedirectResponse(str(target), status_code=307)
    return await call_next(request)

# ─── Catalogue ───────────────────────────────────────────────────────────────
# Prices, sizes, finishes, tax and the pricing rules are data, not code: see
# catalog.py. The store keeps the current catalogue and every earlier version.
catalogs = catalog_lib.CatalogStore()
_company_catalogs: dict[tuple[str, str], "catalog_lib.CatalogStore"] = {}


# ─── Whose quotes and prices (STATIC_TRACE_LOGIN=everything) ──────────────────

def _viewer_company(request: Request | None) -> str | None:
    """With the login on everything, the company of whoever asks. Otherwise None:
    the office network sees every quote and the one price list, as before."""
    if request is None or not login_everywhere():
        return None
    return current_user(request)["company"]


def _own(project: dict[str, Any] | None, request: Request, home: str | None = None) -> dict[str, Any]:
    """The quote if it is the asker's company's; else 404, as if there were none.
    Quotes from before the logins belong to the server owner's company."""
    company = _viewer_company(request)
    if not project or (company is not None and (project.get("company") or home or home_company()) != company):
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _catalogs(request: Request | None = None) -> "catalog_lib.CatalogStore":
    """The price list of whoever asks: each company its own (it starts as the sample),
    the owner's company the one the office had. Without the login on everything,
    the office's one."""
    return _catalogs_of(_viewer_company(request))


def _catalogs_of(company: str | None) -> "catalog_lib.CatalogStore":
    """A company's price list (None: the office's one)."""
    if company is None or company == home_company():
        return catalogs
    key = (str(catalogs.directory), company)
    if key not in _company_catalogs:
        _company_catalogs[key] = catalog_lib.CatalogStore(Path(catalogs.directory) / "companies" / company)
    return _company_catalogs[key]

# ─── Schemas ─────────────────────────────────────────────────────────────────

class WallSpec(BaseModel):
    width_mm: float
    height_mm: float
    depth_mm: float
    shape: str = "singleWall"
    return_mm: float = 0.0
    return_side: str = "left"  # an L's side wall, seen from the room: "left" or "right"
    aisle_mm: float = 0.0

class ObstacleSpec(BaseModel):
    type: str
    distance_from_left_mm: float
    distance_from_floor_mm: float
    width_mm: float
    height_mm: float
    # An opening to be made in a solid wall (sales app wall card): the
    # catalogue's wall_work.openings key ("hidden_door", "door", "window").
    # Priced on the quote. None for a door or window that is already there.
    work: str | None = None
    # Which wall it is on: 0 the main wall, 1 an L-shape's return wall. On
    # the return wall distance_from_left_mm is from that wall's own left end,
    # as you face it (its right end is the corner), as it was measured.
    wall: int = 0

class PlacedCabinet(BaseModel):
    # Keep anything else the apps send: dropping fields here used to lose the
    # generator's kind, side-wall position and mounting height on every quote.
    model_config = ConfigDict(extra="allow")

    cabinet_type: str
    label: str = ""
    width_mm: float
    height_mm: float
    depth_mm: float
    x_mm: float = 0.0
    y_mm: float = 0.0
    z_mm: float = 0.0
    wall_index: int = 0
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    # Generated layouts (sales app): how it's drawn, which wall, where.
    kind: str | None = None
    run: str = "main"
    offset_mm: float | None = None
    mount_mm: float | None = None
    generated: bool = False

class QuoteRequest(BaseModel):
    quote_id: str | None = None
    # The client file the quote is for (the visualizer's client), when the quote was
    # started from one. Without it the quote gets its own, or keeps the one it had.
    client_id: str | None = None
    wall: WallSpec
    obstacles: list[ObstacleSpec] = []
    placed_cabinets: list[PlacedCabinet] = []
    salesperson_id: str = "demo_agent_01"
    style_archetype: str = "japandi"
    benchtop_material: str | None = None
    client_name: str | None = None
    client_phone: str | None = None
    client_email: str | None = None
    client_lang: str | None = None  # the client's language (en, ms): the message and their files
    deposit_paid: float = 0.0
    signature_base64: str | None = None
    # The catalogue version the app priced this with. The server prices with
    # the same version, so a quote made offline against an older price list
    # still prints the number the client was shown.
    catalog_version: int | None = None
    # The floor plan the room was read from (sales app, floor plan route),
    # for the Room and House views: the picture as a data URL, plus walls
    # and rooms in mm from the kitchen's corner. The picture is stored as a
    # file; the project keeps its address.
    floor_plan: dict[str, Any] | None = None
    # How the wall was measured on the photo (sales app, camera route): its
    # four corners as fractions of the photo, the photo's size and lens, how
    # the phone was held. For checking a design against a tape later, and as
    # labelled photos for a learned corner finder.
    capture: dict[str, Any] | None = None
    # The wall photo itself (a JPEG or PNG data URL), kept with the corners as
    # a labelled photo. keep_wall_photo is the client's choice on the quote
    # sheet: False removes any copy kept before.
    wall_photo: str | None = None
    keep_wall_photo: bool = True
    # Pictures of the design (the 3D page's "Save picture"): data URLs, JPEG
    # or PNG, up to MAX_PICTURES. The server stores them as files, prints
    # them in the quote PDF and serves them to the client.
    design_images: list[str] = []
    # How the design was dressed in the pictures (sales app "Look"): doors,
    # backsplash, decor, light. Presentation only; the quote says what in it
    # is not part of the price.
    scene: dict[str, Any] | None = None
    # The finish over the wall (sales app wall card): {"kind": "paint" |
    # "tiles" | "panels", "area_m2": 9.72, "colour": "#d9d4cc"}. Priced per
    # square metre from the catalogue's wall_work.finishes.
    wall_finish: dict[str, Any] | None = None
    # Pipes, the gas point, sockets... noted on the wall (sales app wall card):
    # [{"kind": "gas", "wall": 0, "from_left_mm": 600, "from_floor_mm": 1400}],
    # each at its centre. Not priced; for the office, the 3D and the AI picture.
    site_points: list[Any] = []

class LineItem(BaseModel):
    description: str
    qty: int
    unit_price: float
    total: float

class QuoteResponse(BaseModel):
    client_url: str | None = None  # the link for the client: /c/<token>, opens without a login
    client_id: str | None = None  # the client file (AI pictures): /visualize/?p=<client_id>
    quote_id: str
    salesperson_id: str
    created_at: str
    line_items: list[LineItem]
    subtotal: float
    gst: float
    total_price: float
    pdf_url: str

# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "static-trace-api"}


def _catalog_for(request: "QuoteRequest", store: "catalog_lib.CatalogStore | None" = None) -> "catalog_lib.Catalog":
    """The catalogue version the app priced with, else the current one."""
    store = store or catalogs
    if request.catalog_version is not None:
        found = store.get_version(request.catalog_version)
        if found is not None:
            return found
    return store.current()


def price_quote(
    request: QuoteRequest,
    catalog: "catalog_lib.Catalog | None" = None,
) -> tuple[list[LineItem], float, float, float]:
    """Prices a layout: (line_items, subtotal, tax, total).

    Pure — no database, no PDF — so the pricing contract can be tested against
    the mobile CPQEngine and the Studio without side effects. See
    test/fixtures/pricing_cases.json. Pass [catalog] to price against a
    specific catalogue (the contract test uses the sample one).
    """
    catalog = catalog or _catalog_for(request)
    lines, subtotal, tax, total = catalog_lib.price_layout(
        catalog,
        [(c.cabinet_type, c.width_mm) for c in request.placed_cabinets],
        [o.type for o in request.obstacles],
        request.style_archetype,
        request.benchtop_material,
        wall_work=[o.work for o in request.obstacles if o.work],
        wall_finish=_clean_wall_finish(request.wall_finish),
    )
    return [LineItem(**line) for line in lines], subtotal, tax, total


@app.post("/quote", response_model=QuoteResponse)
def create_quote(request: QuoteRequest, http: Request):
    quote_id = request.quote_id if (request.quote_id and request.quote_id.startswith("QT-")) else f"QT-{uuid.uuid4().hex[:8].upper()}"
    if not _QUOTE_ID.fullmatch(quote_id):  # it names the quote's files: QT- and letters, digits, dashes only
        raise HTTPException(status_code=400, detail="A quote number is QT- followed by letters, digits and dashes.")

    # A quote sent again keeps its company and client link; another company's
    # quote number can't be taken over.
    company = _viewer_company(http)
    before = _load_projects_db().get(quote_id)
    if before is not None and company is not None and (before.get("company") or home_company()) != company:
        raise HTTPException(status_code=409, detail="That quote number belongs to someone else.")

    catalog = _catalog_for(request, _catalogs(http))
    line_items, subtotal, gst, total_price = price_quote(request, catalog)

    # Pictures first, so the PDF can print them. A quote sent again without
    # new pictures keeps the ones it had.
    pictures = _store_pictures(quote_id, request.design_images)

    # The wall photo, only with the corners marked on it (a photo without
    # them teaches nothing), and only if the client agreed.
    capture = _clean_capture(request.capture)
    wall_photo_kept = _store_wall_photo(
        quote_id, request.wall_photo if capture else None, request.keep_wall_photo)

    # Who the quote is from: the company's details and the salesperson's name, for the PDF.
    quote_company = company or (before or {}).get("company") or (home_company() if auth_on() else LOCAL_COMPANY)
    salesperson = (user_name(current_user(http)["email"]) if company is not None
                   else _known_salesperson(request.salesperson_id))

    # Generate PDF (the client's AI picture joins it below, once the client file is linked)
    with _pdf_lock:
        pdf_path = _generate_pdf(
            quote_id=quote_id,
            request=request,
            line_items=line_items,
            subtotal=subtotal,
            gst=gst,
            total_price=total_price,
            catalog=catalog,
            pictures=[path for path, _ in pictures],
            scene=_clean_scene(request.scene),
            wall_photo_kept=wall_photo_kept,
            business=company_details(quote_company),
            salesperson=salesperson,
        )
        _write_pdf_info(quote_id, None)
    _keep_signature(quote_id, request.signature_base64)

    # Store path for /pdf/<id> retrieval
    _pdf_store[quote_id] = pdf_path

    # Save to persistent projects DB
    record = {
        "quote_id": quote_id,
        "salesperson_id": request.salesperson_id,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "client_name": request.client_name or "Client Walk-in",
        "client_phone": request.client_phone or "",
        "client_email": request.client_email or "",
        "deposit_paid": request.deposit_paid,
        "style_archetype": request.style_archetype,
        "benchtop_material": request.benchtop_material,
        "catalog_version": catalog.version,
        "wall": request.wall.dict(),
        "obstacles": [o.dict() for o in request.obstacles],
        "placed_cabinets": [c.dict() for c in request.placed_cabinets],
        "line_items": [li.dict() for li in line_items],
        "subtotal": round(subtotal, 2),
        "gst": gst,
        "total_price": total_price,
        "pdf_path": pdf_path,
        "pdf_url": f"/pdf/{quote_id}",
        "has_signature": bool(request.signature_base64),
        "salesperson_name": salesperson,
        "client_token": (before or {}).get("client_token") or secrets.token_urlsafe(16),
    }
    if company is not None:
        record["company"] = company
        record["made_by"] = current_user(http)["email"]
    elif (before or {}).get("company"):
        record["company"] = before["company"]
    if request.floor_plan:
        record["floor_plan"] = _store_floor_plan(quote_id, request.floor_plan)
    if capture:
        if wall_photo_kept:
            capture["photo_kept"] = True
        record["capture"] = capture
    look = _clean_scene(request.scene)
    if look:
        record["scene"] = look
    wall_finish = _clean_wall_finish(request.wall_finish)
    if wall_finish:
        record["wall_finish"] = wall_finish
    site_points = clean_site_points(request.site_points)
    if site_points:
        record["site_points"] = site_points
    if request.client_lang in client_files.LANGS:
        record["client_lang"] = request.client_lang
    if pictures:
        record["pictures"] = [f"/api/projects/{quote_id}/picture/{n}" for n in range(1, len(pictures) + 1)]
    with _db_lock:
        db = _load_projects_db()
        now = db.get(quote_id)
        if now is not None and company is not None and (now.get("company") or home_company()) != company:
            raise HTTPException(status_code=409, detail="That quote number belongs to someone else.")
        record["client_token"] = (now or {}).get("client_token") or record["client_token"]
        # A client file named by the request only counts for a logged-in company (on the
        # office network nobody logs in, so a quote keeps the file it had or gets its own).
        named = request.client_id if company is not None else None
        record["client_id"] = named or (now or before or {}).get("client_id")
        record["client_go_ahead_at"] = (now or {}).get("client_go_ahead_at")
        # How often the client opened their link: a quote sent again keeps the count
        # (0 from the start, so the list can say "Not opened yet").
        record["client_opens"] = int((now or {}).get("client_opens") or 0)
        if (now or {}).get("client_opened_at"):
            record["client_opened_at"] = now["client_opened_at"]
        # The wall photo goes to the client file when it was kept; when the client said no
        # to keeping it (this time), a copy there goes too.
        record["client_id"] = _link_client_file(
            record, wall_photo=_wall_photo_path(quote_id) if wall_photo_kept else None,
            photo_said_no=bool(capture) and not wall_photo_kept)
        db[quote_id] = record
        _save_projects_db(db)

    # The client's AI picture on the PDF, when their file has one that fits this quote.
    _refresh_pdf_picture(quote_id)

    return QuoteResponse(
        quote_id=quote_id,
        salesperson_id=request.salesperson_id,
        created_at=record["created_at"],
        line_items=line_items,
        subtotal=round(subtotal, 2),
        gst=gst,
        total_price=total_price,
        pdf_url=f"/pdf/{quote_id}",
        client_url=f"/c/{record['client_token']}",
        client_id=record["client_id"],
    )


# ─── Persistent Project Database ──────────────────────────────────────────────
# Where quotes and their files live: next to this file on the office PC, or, online,
# STATIC_TRACE_DATA_DIR (the data folder with the logins, kept apart from the code).
_DATA_DIR = os.environ.get("STATIC_TRACE_DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_DATA_DIR, "projects_db.json")
PDF_DIR = os.path.join(_DATA_DIR, "generated_pdfs")
# Floor plan pictures, one per quote: kept out of projects_db.json, which
# would grow by hundreds of KB per plan.
PLAN_DIR = os.path.join(_DATA_DIR, "plan_images")
# Pictures of the design, a few per quote, kept out of projects_db.json too.
PICTURE_DIR = os.path.join(_DATA_DIR, "design_pictures")
MAX_PICTURES = 6
MAX_PICTURE_BYTES = 6 * 1024 * 1024
_pdf_store: dict[str, str] = {}

_QUOTE_ID = re.compile(r"^QT-[A-Za-z0-9-]{1,40}$")
MAX_PLAN_IMAGE_BYTES = 8 * 1024 * 1024
# Wall photos the camera route measured from, kept with their corners as
# labelled photos for training a corner finder (see _store_wall_photo).
WALL_PHOTO_DIR = os.path.join(_DATA_DIR, "wall_photos")
MAX_WALL_PHOTO_BYTES = 8 * 1024 * 1024
WALL_PHOTO_LONG_SIDE = 2400


def _wall_photo_path(quote_id: str) -> str:
    return os.path.join(WALL_PHOTO_DIR, f"{quote_id}.jpg")


def _store_wall_photo(quote_id: str, data_url: str | None, keep: bool) -> bool:
    """Keeps the wall photo a quote was measured from, or removes it when the
    client said no. Returns whether the quote now has one.

    Saved upright (as the app showed it, so the corners line up) and without
    the photo's metadata: a phone photo can carry the home's GPS position.
    Never served back out: it is training data, not part of the quote."""
    if not _QUOTE_ID.match(quote_id):
        return False
    path = _wall_photo_path(quote_id)
    if not keep:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return False
    if isinstance(data_url, str):
        for prefix in ("data:image/jpeg;base64,", "data:image/png;base64,"):
            if data_url.startswith(prefix):
                try:
                    raw = base64.b64decode(data_url[len(prefix):], validate=True)
                except ValueError:
                    break
                if len(raw) <= MAX_WALL_PHOTO_BYTES:
                    _write_wall_photo(raw, path)
                break
    return os.path.exists(path)


def _write_wall_photo(raw: bytes, path: str) -> None:
    from PIL import Image, ImageOps

    try:
        with Image.open(io.BytesIO(raw)) as photo:
            if photo.format not in ("JPEG", "PNG"):
                return
            upright = ImageOps.exif_transpose(photo).convert("RGB")
    except Exception:
        return
    upright.thumbnail((WALL_PHOTO_LONG_SIDE, WALL_PHOTO_LONG_SIDE))
    os.makedirs(WALL_PHOTO_DIR, exist_ok=True)
    # No exif= argument: nothing of the original's metadata is written.
    upright.save(path, "JPEG", quality=90)


def _number(value: Any) -> float | None:
    """A plain finite number, or None (bools and strings are not numbers)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _clean_corners(raw: Any, count: int = 4, low: float = 0, high: float = 1) -> list[list[float]] | None:
    """[count] [x, y] points, each a fraction of the photo (between low and
    high), or None."""
    if not (isinstance(raw, list) and len(raw) == count):
        return None
    clean = []
    for corner in raw:
        if not (isinstance(corner, list) and len(corner) == 2):
            return None
        xy = [_number(v) for v in corner]
        if any(v is None or not low <= v <= high for v in xy):
            return None
        clean.append(xy)
    return clean


def _clean_capture(raw: Any) -> dict[str, Any] | None:
    """The photo measurement, keeping only the fields the app sends, as plain
    numbers in range, so a project file can't fill up with a client's junk.
    Without four sensible corners there is nothing worth keeping."""
    if not isinstance(raw, dict):
        return None
    clean_corners = _clean_corners(raw.get("corners"))
    if clean_corners is None:
        return None
    out: dict[str, Any] = {"method": "corners", "corners": clean_corners}
    # Where the wall-corner model put them, if it found them: beside the
    # corners confirmed, it measures the model.
    suggested = _clean_corners(raw.get("suggested_corners"))
    if suggested is not None:
        out["suggested_corners"] = suggested
        # Found from the depth map's flat patches, or by our corner model.
        if raw.get("suggested_by") in ("planes", "learned"):
            out["suggested_by"] = raw["suggested_by"]
    # In a kitchen the bottom corners are marked where the floor meets the
    # cabinets; this is where the wall itself meets the floor behind them
    # (bottom-right, bottom-left), which the wall was measured from. It can
    # sit a little off the photo's edge.
    wall_bottom = _clean_corners(raw.get("wall_bottom"), count=2, low=-0.1, high=1.1)
    if wall_bottom is not None:
        out["wall_bottom"] = wall_bottom
    # Where the wall's size came from: worked out from the photo (measured
    # from an A4 sheet on the wall, or by the worktop's or a door's standard
    # height, or an assumed ceiling), or typed.
    if raw.get("size_from") in ("sheet", "worktop", "door", "assumed", "typed"):
        out["size_from"] = raw["size_from"]
    # The A4 sheet's corners on the photo, if one was marked.
    sheet = _clean_corners(raw.get("sheet"))
    if sheet is not None:
        out["sheet"] = sheet
    size = raw.get("photo_px")
    if isinstance(size, list) and len(size) == 2:
        wh = [_number(v) for v in size]
        if all(v is not None and 0 < v <= 20000 for v in wh):
            out["photo_px"] = [int(v) for v in wh]
    for key, low, high in (("focal_px", 1, 100000), ("photo_aspect", 0.05, 20)):
        v = _number(raw.get(key))
        if v is not None and low <= v <= high:
            out[key] = v
    if raw.get("focal_source") in ("photo", "corners", "assumed"):
        out["focal_source"] = raw["focal_source"]
    tilt = raw.get("tilt_deg")
    if isinstance(tilt, dict):
        angles = {k: _number(tilt.get(k)) for k in ("roll", "pitch")}
        if all(v is not None and -180 <= v <= 180 for v in angles.values()):
            out["tilt_deg"] = angles
    return out


def _store_floor_plan(quote_id: str, plan: dict[str, Any]) -> dict[str, Any]:
    """Saves the plan's picture as a file and points the plan at it. A plan
    already pointing at a stored picture (a design sent again) is kept."""
    stored = dict(plan)
    image = stored.get("image")
    prefix = "data:image/png;base64,"
    if isinstance(image, str) and image.startswith(prefix) and _QUOTE_ID.match(quote_id):
        try:
            png = base64.b64decode(image[len(prefix):], validate=True)
        except ValueError:
            png = b""
        if png.startswith(b"\x89PNG") and len(png) <= MAX_PLAN_IMAGE_BYTES:
            os.makedirs(PLAN_DIR, exist_ok=True)
            with open(os.path.join(PLAN_DIR, f"{quote_id}.png"), "wb") as f:
                f.write(png)
            stored["image"] = f"/api/projects/{quote_id}/plan.png"
        else:
            stored.pop("image", None)
    return stored


_PICTURE_TYPES = {
    "data:image/jpeg;base64,": (b"\xff\xd8\xff", ".jpg", "image/jpeg"),
    "data:image/png;base64,": (b"\x89PNG", ".png", "image/png"),
}


def _picture_files(quote_id: str) -> list[tuple[str, str]]:
    """A quote's stored pictures in order: (file path, media type)."""
    found = []
    if not _QUOTE_ID.match(quote_id):
        return found
    for n in range(1, MAX_PICTURES + 1):
        for _, ext, media in _PICTURE_TYPES.values():
            path = os.path.join(PICTURE_DIR, f"{quote_id}-{n}{ext}")
            if os.path.exists(path):
                found.append((path, media))
                break
    return found


def _accept_pictures(images: list[str]) -> list[tuple[bytes, str]]:
    """The pictures worth keeping: JPEG or PNG (the first bytes decide, not the
    label), within the size limit, at most MAX_PICTURES. Each as (bytes, ext)."""
    accepted: list[tuple[bytes, str]] = []
    for image in images[:MAX_PICTURES]:
        for prefix, (magic, ext, _) in _PICTURE_TYPES.items():
            if isinstance(image, str) and image.startswith(prefix):
                try:
                    raw = base64.b64decode(image[len(prefix):], validate=True)
                except ValueError:
                    break
                if raw.startswith(magic) and len(raw) <= MAX_PICTURE_BYTES:
                    accepted.append((raw, ext))
                break
    return accepted


def _write_pictures(quote_id: str, accepted: list[tuple[bytes, str]]) -> None:
    """Replaces a quote's stored pictures with [accepted]."""
    os.makedirs(PICTURE_DIR, exist_ok=True)
    for _, old_ext, _ in _PICTURE_TYPES.values():
        for n in range(1, MAX_PICTURES + 1):
            try:
                os.remove(os.path.join(PICTURE_DIR, f"{quote_id}-{n}{old_ext}"))
            except FileNotFoundError:
                pass
    for n, (raw, ext) in enumerate(accepted, start=1):
        with open(os.path.join(PICTURE_DIR, f"{quote_id}-{n}{ext}"), "wb") as f:
            f.write(raw)


def _store_pictures(quote_id: str, images: list[str]) -> list[tuple[str, str]]:
    """Saves the design pictures a quote came with and returns every picture
    the quote now has. Nothing that is not a usable picture is kept; with no
    usable new pictures the quote keeps the ones it had."""
    if not _QUOTE_ID.match(quote_id):
        return []
    accepted = _accept_pictures(images)
    if accepted:
        _write_pictures(quote_id, accepted)
    return _picture_files(quote_id)


# Requests run side by side (online, several companies at once): whatever reads the
# quotes file, changes it and saves it holds this, so no change is lost.
_db_lock = threading.RLock()


def _load_projects_db() -> dict[str, Any]:
    try:
        return read_json(DB_PATH)
    except FileNotFoundError:
        return {}
    except ValueError as exc:  # never save over a file that can't be read
        raise HTTPException(status_code=500, detail="The quotes file can't be read. Nothing was changed.") from exc


def _save_projects_db(data: dict[str, Any]) -> None:
    try:
        write_json(DB_PATH, data)
    except OSError as e:
        print("[DB Error]", e)


def _file_company(record: dict[str, Any]) -> str:
    """Whose the quote's client file is: the quote's company; quotes from before the
    logins, the server owner's company (with logins off, this PC's)."""
    return record.get("company") or (home_company() if auth_on() else LOCAL_COMPANY)


def _link_client_file(record: dict[str, Any], wall_photo: str | None = None, photo_said_no: bool = False) -> str:
    """The quote's client file, made or brought up to date (visualize_projects.link_quote)."""
    return client_files.link_quote(record, _file_company(record), record.get("made_by") or "",
                                   f"/c/{record['client_token']}" if record.get("client_token") else None,
                                   wall_photo=wall_photo, photo_said_no=photo_said_no)


# What the apps send when nobody is logged in to say who made the quote.
_PLACEHOLDER_SALESPEOPLE = {"", "demo_agent_01"}


def _known_salesperson(salesperson_id: str | None) -> str:
    """A salesperson's name sent by the app, or nothing for the app's placeholder."""
    name = " ".join(str(salesperson_id or "").split())[:60]
    return "" if name in _PLACEHOLDER_SALESPEOPLE else name


def link_old_quotes() -> int:
    """Old data moved over: every quote that has no client file yet gets one. Runs when
    the server starts; does nothing the second time. Returns how many it made."""
    made = 0
    with _db_lock:
        try:
            db = _load_projects_db()
        except HTTPException as exc:
            print("[client files]", exc.detail)
            return 0
        for quote_id, record in db.items():
            if not isinstance(record, dict) or record.get("draft"):
                continue
            if client_files.has_file(record.get("client_id"), _file_company(record)):
                continue
            if not record.get("client_token"):
                record["client_token"] = secrets.token_urlsafe(16)
            record.setdefault("quote_id", quote_id)
            kept = (record.get("capture") or {}).get("photo_kept")
            record["client_id"] = client_files.link_quote(
                record, _file_company(record), record.get("made_by") or "", f"/c/{record['client_token']}",
                when=record.get("updated_at") or record.get("created_at"),
                wall_photo=_wall_photo_path(quote_id) if kept and _QUOTE_ID.fullmatch(quote_id) else None)
            made += 1
        if made:
            _save_projects_db(db)
    return made


@app.on_event("startup")
def _move_old_quotes_over() -> None:
    made = link_old_quotes()
    if made:
        print(f"[client files] {made} quote(s) got their client file")


def _normalize_project(project: dict[str, Any]) -> dict[str, Any]:
    p = dict(project)
    quote_id = p.get("quote_id") or p.get("id") or ""
    p["id"] = quote_id
    p["quote_id"] = quote_id
    
    style = p.get("style_archetype") or p.get("style") or "japandi"
    p["style"] = style
    p["style_archetype"] = style

    # Normalize cabinets list. Every stored field is kept (kind, run,
    # offset_mm, mount_mm, generated…), so both apps can redraw exactly what
    # was designed; the missing ones are filled in.
    raw_cabs = p.get("placed_cabinets") or p.get("cabinets") or []
    wall = p.get("wall") or {}
    wall_w_m = float(wall.get("width_mm") or 3600.0) / 1000.0
    normalized_cabs = []
    normalized_placed = []

    for idx, c in enumerate(raw_cabs):
        cab_type = c.get("type") or c.get("cabinet_type") or "base_600"
        cab_id = c.get("id") or f"cab-{idx + 1}"

        width_m = c.get("width")
        if width_m is None and "width_mm" in c:
            width_m = float(c["width_mm"]) / 1000.0
        if width_m is None:
            width_m = 0.8 if cab_type == "base_800" else 0.6

        height_m = c.get("height")
        if height_m is None and "height_mm" in c:
            height_m = float(c["height_mm"]) / 1000.0
        if height_m is None:
            height_m = 2.1 if cab_type == "tall_600" else (0.7 if cab_type == "wall_600" else 0.85)

        depth_m = c.get("depth")
        if depth_m is None and "depth_mm" in c:
            depth_m = float(c["depth_mm"]) / 1000.0
        if depth_m is None:
            depth_m = 0.32 if cab_type == "wall_600" else 0.6

        # `x` (studio): left edge in metres from the left end of the wall.
        # `x_mm` (sales app, DXF): centre in mm from the centre of the wall.
        x_m = c.get("x")
        raw_x_mm = c.get("x_mm")
        if x_m is None:
            if raw_x_mm is not None:
                x_m = float(raw_x_mm) / 1000.0 + wall_w_m / 2.0 - width_m / 2.0
            elif "distance_from_left_mm" in c:
                x_m = float(c["distance_from_left_mm"]) / 1000.0
            else:
                x_m = 0.05 + idx * 0.65
        x_m = max(0.0, round(float(x_m), 3))
        centre_x_mm = (
            raw_x_mm
            if raw_x_mm is not None
            else round((x_m + width_m / 2.0 - wall_w_m / 2.0) * 1000.0)
        )
        kind = c.get("kind")
        is_wall_mounted = (
            (c.get("mount_mm") or 0) > 0
            or kind in ("wall", "hood")
            or cab_type.startswith(("wall", "rangehood"))
        )

        normalized_cabs.append({
            **c,
            "id": cab_id,
            "type": cab_type,
            "cabinet_type": cab_type,
            "width": width_m,
            "height": height_m,
            "depth": depth_m,
            "width_mm": round(width_m * 1000.0),
            "height_mm": round(height_m * 1000.0),
            "depth_mm": round(depth_m * 1000.0),
            "x": x_m,
            "x_mm": centre_x_mm,
            "distance_from_left_mm": round(x_m * 1000.0),
            "isWallMounted": is_wall_mounted,
        })

        normalized_placed.append({
            **c,
            "id": cab_id,
            "cabinet_type": cab_type,
            "label": c.get("label") or f"{cab_type.replace('_', ' ').title()}",
            "width_mm": round(width_m * 1000.0),
            "height_mm": round(height_m * 1000.0),
            "depth_mm": round(depth_m * 1000.0),
            "x_mm": centre_x_mm,
            "y_mm": c.get("y_mm", 0.0),
            "z_mm": c.get("z_mm", 0.0),
            "wall_index": c.get("wall_index", 1 if c.get("run") == "return" else 0),
        })

    p["cabinets"] = normalized_cabs
    p["placed_cabinets"] = normalized_placed
    return p


# ─── Studio Web Workbench REST Endpoints ─────────────────────────────────────

def _with_link(project: dict[str, Any]) -> dict[str, Any]:
    p = _normalize_project(project)
    p["client_url"] = f"/c/{p['client_token']}" if p.get("client_token") else None
    p["ai_pictures"] = client_files.picture_count(p.get("client_id"))
    return p


@app.get("/api/projects")
def list_projects(request: Request):
    """Returns the projects / quotes submitted by mobile sales reps or studio
    (with the login on everything, the asker's company's only)."""
    db = _load_projects_db()
    company, home = _viewer_company(request), home_company()
    items = [_with_link(item) for item in db.values()
             if not item.get("draft") and (company is None or (item.get("company") or home) == company)]
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return items


@app.get("/api/projects/{quote_id}")
def get_project(quote_id: str, request: Request):
    """Retrieves full project JSON for 3D Studio inspection and editing."""
    return _with_link(_own(_load_projects_db().get(quote_id), request))


@app.post("/api/projects/{quote_id}/client-link")
def make_client_link(quote_id: str, request: Request):
    """The client's link for a quote made before there were links."""
    with _db_lock:
        db = _load_projects_db()
        project = _own(db.get(quote_id), request)
        if not project.get("client_token"):
            project["client_token"] = secrets.token_urlsafe(16)
            _save_projects_db(db)
    return {"client_url": f"/c/{project['client_token']}"}


@app.get("/api/projects/{quote_id}/plan.png")
def get_project_plan(quote_id: str, request: Request):
    """The floor plan picture a project's room was read from."""
    _own(_load_projects_db().get(quote_id), request)
    path = os.path.join(PLAN_DIR, f"{quote_id}.png")
    if not _QUOTE_ID.match(quote_id) or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="No floor plan for this project")
    return FileResponse(path, media_type="image/png")


@app.get("/api/projects/{quote_id}/picture/{n}")
def get_project_picture(quote_id: str, n: int, request: Request):
    """One picture of a project's design (1 is the first)."""
    if login_everywhere():
        _own(_load_projects_db().get(quote_id), request)
    return _picture_response(quote_id, n)


def _picture_response(quote_id: str, n: int):
    files = _picture_files(quote_id)
    if n < 1 or n > len(files):
        raise HTTPException(status_code=404, detail="No such picture for this project")
    path, media = files[n - 1]
    return FileResponse(path, media_type=media, headers={"Cache-Control": "no-cache"})


class PicturesUpload(BaseModel):
    images: list[str]


@app.post("/api/projects/{quote_id}/pictures")
def upload_pictures(quote_id: str, body: PicturesUpload, request: Request):
    """Pictures of a design taken before the quote is sent (the app's
    "Pictures" button), stored so the client can open them from a link. A
    quote sent later brings its own and replaces these."""
    if not _QUOTE_ID.match(quote_id):
        raise HTTPException(status_code=404, detail="Unknown quote")
    company = _viewer_company(request)
    if company is not None:  # its own company's quote, or one not sent yet
        before = _load_projects_db().get(quote_id)
        if before is not None:
            _own(before, request)
    accepted = _accept_pictures(body.images)
    if not accepted:
        raise HTTPException(status_code=422, detail="No usable pictures (JPEG or PNG, within the size limit)")
    _write_pictures(quote_id, accepted)
    urls = [f"/api/projects/{quote_id}/picture/{n}" for n in range(1, len(accepted) + 1)]
    with _db_lock:
        db = _load_projects_db()
        if quote_id in db:
            db[quote_id]["pictures"] = urls
        elif company is not None:
            # Not sent yet: a draft that is this company's, so the pictures have an owner
            # and a client link. The Studio doesn't list drafts; sending the quote takes it over.
            db[quote_id] = {"quote_id": quote_id, "draft": True, "company": company,
                            "made_by": current_user(request)["email"], "client_name": "",
                            "created_at": datetime.utcnow().isoformat() + "Z", "pictures": urls,
                            "client_token": secrets.token_urlsafe(16)}
        if quote_id in db:
            _save_projects_db(db)
    page = f"/api/client/{db[quote_id]['client_token']}/pictures" if company is not None else f"/pictures/{quote_id}"
    return {"count": len(urls), "urls": urls, "page_url": page}


# What the design screen may put in a quote not sent yet, for its client file (the
# AI picture follows the client, the cabinets and the look).
_DESIGN_KEYS = ("client_name", "client_phone", "wall", "obstacles", "placed_cabinets",
                "style_archetype", "benchtop_material", "scene", "total_price", "site_points", "client_lang")


@app.post("/api/projects/{quote_id}/client-file")
def make_client_file(quote_id: str, body: dict[str, Any], request: Request):
    """The client file of a design, for its AI picture (the sales app's "See it in their
    room"), made before the quote is sent if need be. A sent quote keeps its own: the
    design in the body only fills a draft. Returns {"client_id"}."""
    if not _QUOTE_ID.match(quote_id):
        raise HTTPException(status_code=404, detail="Unknown quote")
    company = _viewer_company(request)
    design = {k: body[k] for k in _DESIGN_KEYS if k in body}
    if "scene" in design:
        design["scene"] = _clean_scene(design["scene"]) or {}
    if "site_points" in design:
        design["site_points"] = clean_site_points(design["site_points"])
    if design.get("client_lang") not in client_files.LANGS:
        design.pop("client_lang", None)
    # Only the shapes the rest of the server reads (a sent quote is checked by QuoteRequest).
    if not isinstance(design.get("wall", {}), dict):
        design.pop("wall")
    for key in ("obstacles", "placed_cabinets"):
        if key in design:
            design[key] = [x for x in design[key] if isinstance(x, dict)][:200] if isinstance(design[key], list) else []
    for key in ("client_name", "client_phone", "style_archetype", "benchtop_material"):
        if key in design and not isinstance(design[key], str):
            design.pop(key)
    if "total_price" in design and (isinstance(design["total_price"], bool)
                                    or not isinstance(design["total_price"], (int, float))):
        design.pop("total_price")
    with _db_lock:
        db = _load_projects_db()
        record = db.get(quote_id)
        if record is not None:
            _own(record, request)
        if record is None or record.get("draft"):
            # Not sent yet: a draft that is this company's (as the Pictures button makes),
            # brought up to date with the design. Sending the quote takes it over.
            record = {**(record or {}), **design, "quote_id": quote_id, "draft": True}
            if company is not None:
                record["company"] = company
                record.setdefault("made_by", current_user(request)["email"])
            record.setdefault("created_at", datetime.utcnow().isoformat() + "Z")
            record.setdefault("client_token", secrets.token_urlsafe(16))
            record["updated_at"] = datetime.utcnow().isoformat() + "Z"
            # A client with pictures (or measurements) and no design yet: the design joins
            # their file. link_quote only takes it when it is the same company's.
            named = body.get("client_id")
            if not record.get("client_id") and isinstance(named, str):
                record["client_id"] = named
        record["client_id"] = _link_client_file(record)
        db[quote_id] = record
        _save_projects_db(db)
    return {"client_id": record["client_id"]}


@app.get("/pictures/{quote_id}", response_class=HTMLResponse)
def pictures_page(quote_id: str, request: Request):
    """What the client opens from the message: the pictures of their design,
    big on a phone, each with a Save link. The quote id is checked, so the
    page only ever holds file addresses the server made."""
    if login_everywhere():
        _own(_load_projects_db().get(quote_id), request)
    return _pictures_html(quote_id, f"/api/projects/{quote_id}/picture")


def _pictures_html(quote_id: str, base: str) -> HTMLResponse:
    files = _picture_files(quote_id)
    if not files:
        raise HTTPException(status_code=404, detail="No pictures for this project")
    db = _load_projects_db()
    name = (db.get(quote_id) or {}).get("client_name") or ""
    heading = f"Your kitchen design" + (f", {name}" if name else "")
    note = _scene_note((db.get(quote_id) or {}).get("scene"))
    figures = "".join(
        f'<figure><img src="{base}/{n}" alt="Picture {n} of your kitchen design">'
        f'<figcaption><a href="{base}/{n}" download="kitchen-{quote_id}-{n}.jpg">Save picture {n}</a></figcaption></figure>'
        for n in range(1, len(files) + 1)
    )
    return HTMLResponse(
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{html.escape(heading)}</title>"
        "<style>body{margin:0;font-family:system-ui,sans-serif;background:#faf7f2;color:#241f1b}"
        "main{max-width:60rem;margin:0 auto;padding:1rem}h1{font-size:1.25rem}"
        "figure{margin:0 0 1.5rem}img{width:100%;height:auto;border-radius:.75rem;display:block}"
        "figcaption{padding:.5rem 0}a{color:#8f5238;font-weight:600}p{color:#574a3e;font-size:.9rem}</style></head><body><main>"
        f"<h1>{html.escape(heading)}</h1>{figures}"
        "<p>These pictures show the design. Colours and finishes may look slightly different from the real materials. "
        f"{html.escape(note)}</p>"
        "</main></body></html>"
    )


@app.put("/api/projects/{quote_id}")
def update_project(quote_id: str, updated: dict[str, Any], request: Request):
    """Saves studio modifications (repositioned cabinets, style changes)."""
    with _db_lock:
        db = _load_projects_db()
        project = _own(db.get(quote_id), request)

        # Handle cabinets update from either web or mobile schema
        if "cabinets" in updated or "placed_cabinets" in updated:
            raw_cabs = updated.get("cabinets") or updated.get("placed_cabinets") or []
            project["cabinets"] = raw_cabs
            project["placed_cabinets"] = raw_cabs

        if "style" in updated or "style_archetype" in updated:
            style = updated.get("style") or updated.get("style_archetype")
            project["style"] = style
            project["style_archetype"] = style

        # Explicit `in` check so the studio can clear the benchtop with null.
        if "benchtop_material" in updated:
            project["benchtop_material"] = updated["benchtop_material"]

        if "wall" in updated:
            project["wall"] = updated["wall"]
        if "wall_finish" in updated:
            project["wall_finish"] = _clean_wall_finish(updated["wall_finish"])
        if "site_points" in updated:
            project["site_points"] = clean_site_points(updated["site_points"])
        if "subtotal" in updated:
            project["subtotal"] = updated["subtotal"]
        if "gst" in updated:
            project["gst"] = updated["gst"]
        if "total_price" in updated:
            project["total_price"] = updated["total_price"]
        if "line_items" in updated:
            project["line_items"] = updated["line_items"]

        project["updated_at"] = datetime.utcnow().isoformat() + "Z"

        normalized = _normalize_project(project)
        if normalized.get("client_token"):  # the client file shows the quote as it is now
            normalized["client_id"] = _link_client_file(normalized)
        db[quote_id] = normalized
        _save_projects_db(db)
    return {"status": "updated", "project": normalized}


@app.post("/api/projects/{quote_id}/deposit")
def pay_project_deposit(quote_id: str, request: Request):
    """Processes customer online slot deposit reservation (RM250)."""
    _own(_load_projects_db().get(quote_id), request)
    return _deposit(quote_id)


def _deposit(quote_id: str):
    with _db_lock:
        db = _load_projects_db()
        project = db[quote_id]
        project["deposit_paid"] = 250.0
        project["deposit_paid_at"] = datetime.utcnow().isoformat() + "Z"
        project["updated_at"] = datetime.utcnow().isoformat() + "Z"
        db[quote_id] = project
        _save_projects_db(db)
    return {"status": "success", "deposit_paid": 250.0, "message": "Manufacturing queue reserved"}


def _require_admin(supplied: str | None) -> None:
    if not catalog_lib.admin_key_ok(supplied):
        raise HTTPException(
            status_code=401,
            detail="Changing the catalogue needs the admin key.",
        )


@app.get("/api/catalog")
def get_catalog(request: Request, version: int | None = None):
    """The catalogue: modules and prices, pricing rules, finishes, benchtops,
    labour, tax and the layout generator's sizes. ``?version=N`` returns an
    earlier version (the one a quote was priced with). With the login on
    everything, the asker's company's own."""
    store = _catalogs(request)
    found = store.current() if version is None else store.get_version(version)
    if found is None:
        raise HTTPException(status_code=404, detail=f"Catalogue version {version} not found")
    doc = found.api_dict()
    doc["requires_admin_key"] = bool(os.environ.get("CATALOG_ADMIN_KEY")) and not login_everywhere()
    return doc


@app.get("/api/catalog/versions")
def list_catalog_versions(request: Request):
    store = _catalogs(request)
    return {"current": store.current().version, "versions": store.versions()}


@app.put("/api/catalog")
def update_catalog(
    payload: dict[str, Any],
    request: Request,
    x_admin_key: str | None = Header(default=None),
):
    """Saves a new catalogue version.

    Send the whole catalogue document (as GET returns it, without the derived
    flat maps) plus ``base_version``, the version you started from: a 409 says
    someone else saved in between. The older partial form
    (``{"cabinets": {type: price}, "styles": {...}, "labour_rate_per_cabinet": n}``)
    still works.
    """
    if login_everywhere():  # the company's admin, instead of a shared key
        if current_user(request).get("role") != "admin":
            raise HTTPException(status_code=403, detail="Only your company's admin can change the price list.")
    else:
        _require_admin(x_admin_key)
    store = _catalogs(request)
    try:
        if "modules" in payload or "families" in payload:
            document = {k: v for k, v in payload.items() if k != "base_version"}
            new = store.save(document, payload.get("base_version"))
        else:
            new = store.update_legacy(payload)
    except catalog_lib.CatalogConflict as err:
        raise HTTPException(status_code=409, detail=str(err))
    except catalog_lib.ValidationError as err:
        raise HTTPException(
            status_code=422,
            detail=[
                {"where": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
                for e in err.errors()
            ],
        )
    return {"status": "catalog_updated", "catalog": new.api_dict()}


@app.get("/api/export/{quote_id}/dxf")
def export_dxf(quote_id: str, request: Request):
    """Exports project geometry to AutoCAD R12 ASCII DXF for factory cutting."""
    project = _own(_load_projects_db().get(quote_id), request)

    dxf_content = generate_dxf(project)
    return Response(
        content=dxf_content,
        media_type="application/dxf",
        headers={
            "Content-Disposition": f'attachment; filename="{quote_id}.dxf"',
        },
    )


@app.get("/api/export/{quote_id}/cutlist")
def export_cutlist(quote_id: str, request: Request):
    """Exports CNC precision cutting schedule CSV for factory nesting & beam saws."""
    project = _own(_load_projects_db().get(quote_id), request)

    cutlist_csv = generate_cutlist_csv(project)
    return Response(
        content=cutlist_csv,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{quote_id}_cutting_schedule.csv"',
        },
    )


@app.get("/pdf/{quote_id}")
def get_pdf(quote_id: str, request: Request):
    if login_everywhere():
        _own(_load_projects_db().get(quote_id), request)
    return _pdf_response(quote_id)


def _pdf_response(quote_id: str):
    if not _QUOTE_ID.fullmatch(quote_id):  # never a path: "..\\x" would leave the folder on Windows
        raise HTTPException(status_code=404, detail="PDF not found")
    _refresh_pdf_picture(quote_id)  # a picture made or chosen since the quote was saved
    path = _pdf_store.get(quote_id)
    if not path or not os.path.exists(path):
        # _pdf_store is in-memory, so after a restart fall back to the stored
        # path and then to the on-disk proposal folder.
        db = _load_projects_db()
        project = db.get(quote_id) or {}
        stored = project.get("pdf_path")
        on_disk = os.path.join(PDF_DIR, f"{quote_id}.pdf")

        if stored and os.path.exists(stored):
            path = stored
        elif os.path.exists(on_disk):
            path = on_disk
        else:
            raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"{quote_id}.pdf",
    )


# ─── A quote's dates, in Malaysia ────────────────────────────────────────────
# The server keeps times in UTC; the date on a quote is the company's own day. Malaysia
# is UTC+8 all year (no summer time): a quote saved before 8 in the morning used to say
# the day before, and its "Valid until" came a day early.
LOCAL_TIME = timezone(timedelta(hours=8))


def _local_day(when_utc: datetime | None = None) -> date:
    """The day in Malaysia at a UTC time (plain or with its zone); today without one."""
    when = when_utc or datetime.utcnow()
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(LOCAL_TIME).date()


def _quote_days(when_utc: datetime | None, valid_days: Any) -> tuple[date, date | None]:
    """A quote's date and the last day it holds (None when the company set no days)."""
    day = _local_day(when_utc)
    holds = day + timedelta(days=valid_days) if isinstance(valid_days, int) and valid_days > 0 else None
    return day, holds


# ─── The client's AI picture on the PDF ──────────────────────────────────────
# The PDF is what gets forwarded to the husband or wife, so it carries the AI picture
# of the client's own room when there is one that fits the quote. A picture can be made
# or chosen after the quote was saved: the PDF is then made again from the saved quote
# the next time it is opened. Beside each PDF, <quote>.pdf.json says which picture it
# printed, and <quote>.signature.png keeps the client's signature for that.

_pdf_lock = threading.Lock()


def _signature_path(quote_id: str) -> str:
    return os.path.join(PDF_DIR, f"{quote_id}.signature.png")


def _pdf_info_path(quote_id: str) -> str:
    return os.path.join(PDF_DIR, f"{quote_id}.pdf.json")


def _write_pdf_info(quote_id: str, picture_key: str | None) -> None:
    """Which AI picture the PDF printed (None: none)."""
    try:
        write_json(_pdf_info_path(quote_id), {"ai_picture": picture_key})
    except OSError as exc:
        print(f"[pdf] {quote_id}: {exc}")


def _keep_signature(quote_id: str, signature_base64: str | None) -> None:
    """The client's signature as a file beside the PDF (which prints it already), so the
    PDF can be made again with a picture and still carry it. A quote sent again without
    one drops it, as its PDF does."""
    path = _signature_path(quote_id)
    try:
        data = base64.b64decode(signature_base64) if signature_base64 else b""
    except Exception:
        data = b""
    try:
        if data:
            os.makedirs(PDF_DIR, exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
        elif os.path.exists(path):
            os.remove(path)
    except OSError as exc:
        print(f"[pdf] {quote_id}: the signature wasn't kept ({exc})")


def _utc(text: Any) -> datetime | None:
    """A time as stored ("2026-12-12T08:30:00Z"), as a plain UTC datetime."""
    if not isinstance(text, str) or not text:
        return None
    try:
        when = datetime.fromisoformat(text.strip().removesuffix("Z"))
    except ValueError:
        return None
    if when.tzinfo is not None:
        when = when.astimezone(timezone.utc).replace(tzinfo=None)
    return when


def _refresh_pdf_picture(quote_id: str) -> None:
    """The quote's PDF made again when the AI picture it should print changed: a picture
    made or chosen after the quote was saved, or one that no longer fits the quote (the
    design changed after it). Anything that goes wrong leaves the PDF as it was: it is
    still the quote."""
    try:
        record = _load_projects_db().get(quote_id)
        if not record or record.get("draft") or not record.get("client_id"):
            return
        picture = client_files.pdf_picture(record.get("client_id"), _file_company(record))
        want = picture["key"] if picture else None

        def printed() -> str | None:
            try:
                return (read_json(_pdf_info_path(quote_id)) or {}).get("ai_picture")
            except (OSError, ValueError, AttributeError):
                return None

        if want == printed():
            return
        signature = None
        if record.get("has_signature"):
            try:
                with open(_signature_path(quote_id), "rb") as f:
                    signature = base64.b64encode(f.read()).decode()
            except OSError:
                return  # signed before signatures were kept: never print it without one
        with _pdf_lock:
            if want == printed():  # made meanwhile
                return
            _rebuild_pdf(quote_id, record, picture, signature)
            _write_pdf_info(quote_id, want)
    except Exception as exc:
        print(f"[pdf] {quote_id}: not made again with the picture ({exc})")


def _rebuild_pdf(quote_id: str, record: dict[str, Any], picture: dict[str, Any] | None,
                 signature: str | None) -> None:
    """The PDF made again from the saved quote: the same prices, date and signature, with
    ``picture`` (client_files.pdf_picture) or without one. Written beside the old one,
    then put in its place, so nobody downloads half a file."""
    keys = ("wall", "obstacles", "placed_cabinets", "salesperson_id", "style_archetype", "benchtop_material",
            "client_name", "client_phone", "client_email", "client_lang", "deposit_paid", "catalog_version",
            "scene", "wall_finish", "site_points")
    request = QuoteRequest(quote_id=quote_id, signature_base64=signature,
                           **{k: record[k] for k in keys if record.get(k) is not None})
    catalog = _catalog_for(request, _catalogs_of(record.get("company") if login_everywhere() else None))
    os.makedirs(PDF_DIR, exist_ok=True)
    final = os.path.join(PDF_DIR, f"{quote_id}.pdf")
    part = final + ".part"
    _generate_pdf(
        quote_id=quote_id,
        request=request,
        line_items=[LineItem(**li) for li in record.get("line_items") or []],
        subtotal=float(record.get("subtotal") or 0),
        gst=float(record.get("gst") or 0),
        total_price=float(record.get("total_price") or 0),
        catalog=catalog,
        pictures=[path for path, _ in _picture_files(quote_id)],
        scene=record.get("scene"),
        wall_photo_kept=bool((record.get("capture") or {}).get("photo_kept")),
        business=company_details(_file_company(record)),
        salesperson=record.get("salesperson_name") or "",
        ai_picture=picture,
        when=_utc(record.get("created_at")),
        out_path=part,
    )
    os.replace(part, final)
    _pdf_store[quote_id] = final


# ─── PDF Generation ──────────────────────────────────────────────────────────

_SCENE_OPTIONS = {
    "doors": {"slab", "shaker", "raised"},
    "backsplash": {"none", "subway", "hex"},
    "mood": {"day", "evening"},
    # The cabinets' colour and handles, in the AI picture page's words (the
    # same choices there and on the design's Look sheet). Missing: the style's.
    "colour": {"white_matte", "sage_green", "navy", "light_oak", "walnut", "charcoal"},
    "handles": {"brushed_brass", "matte_black", "stainless", "none"},
}
_COLOUR_NAMES = {"white_matte": "Pure white", "sage_green": "Sage green", "navy": "Navy blue",
                 "light_oak": "Light oak", "walnut": "Walnut", "charcoal": "Charcoal"}
_HANDLE_NAMES = {"brushed_brass": "Brushed brass handles", "matte_black": "Matte black handles",
                 "stainless": "Stainless handles", "none": "Handleless"}


def walls_text(wall: Any) -> str:
    """The walls in a line, both of an L: '2400 mm + 3600 mm (L-shape)'. A
    client who measures the room should find every wall we measured."""
    if not isinstance(wall, dict):
        wall = wall.dict()  # a WallSpec
    width, back = float(wall.get("width_mm") or 0), float(wall.get("return_mm") or 0)
    shape = wall.get("shape") or "singleWall"
    if shape == "lShape" and back > 0:
        return f"{width:,.0f} mm + {back:,.0f} mm (L-shape)"
    return f"{width:,.0f} mm"


_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")

# What can be noted on a wall besides doors and windows (the visualizer's old
# measure page used the same words).
SITE_POINT_KINDS = ("drain", "pipe", "gas", "socket", "switch", "hood_vent", "water_heater")
MAX_SITE_POINTS = 40


def clean_site_points(raw: Any) -> list[dict[str, Any]]:
    """The wall's pipes and points as kept: known kinds, sizes in mm within 0 to
    20000, at most MAX_SITE_POINTS; anything else is dropped."""
    out: list[dict[str, Any]] = []
    for p in raw if isinstance(raw, list) else []:
        if not isinstance(p, dict) or p.get("kind") not in SITE_POINT_KINDS:
            continue
        try:
            left, up = float(p.get("from_left_mm")), float(p.get("from_floor_mm"))
        except (TypeError, ValueError):
            continue
        if not (0 <= left <= 20000 and 0 <= up <= 20000):
            continue
        out.append({"kind": p["kind"], "wall": 1 if p.get("wall") == 1 else 0,
                    "from_left_mm": round(left), "from_floor_mm": round(up)})
        if len(out) == MAX_SITE_POINTS:
            break
    return out


def _clean_wall_finish(raw: Any) -> dict[str, Any] | None:
    """The wall finish as priced and drawn: its kind, the area in m² (to the
    hundredth, as priced) and, for paint, its colour. Anything else is dropped."""
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    if not isinstance(kind, str) or not kind or len(kind) > 40:
        return None
    try:
        area = round(float(raw.get("area_m2") or 0), 2)
    except (TypeError, ValueError):
        return None
    if not (0 < area <= 1000):
        return None
    out: dict[str, Any] = {"kind": kind, "area_m2": area}
    colour = raw.get("colour")
    if isinstance(colour, str) and _COLOUR.match(colour):
        out["colour"] = colour.lower()
    return out


def _clean_scene(scene: dict[str, Any] | None) -> dict[str, Any]:
    """The parts of a design's look the server knows, with nothing else kept."""
    if not isinstance(scene, dict):
        return {}
    out: dict[str, Any] = {}
    for key, allowed in _SCENE_OPTIONS.items():
        if scene.get(key) in allowed:
            out[key] = scene[key]
    for key in ("decor", "room"):
        if isinstance(scene.get(key), bool):
            out[key] = scene[key]
    return out


def _scene_note(scene: dict[str, Any] | None) -> str:
    """What in the pictures is not part of the quote (printed under them)."""
    scene = _clean_scene(scene)
    shown = []
    if scene.get("decor", False):
        shown.append("The decor (plates, plants, jars and similar)")
    if scene.get("backsplash", "none") != "none":
        shown.append("the backsplash tile" if shown else "The backsplash tile")
    note = ""
    if shown:
        note = (" and ".join(shown) + (" shown are" if len(shown) > 1 else " shown is")
                + " not part of this quote.")
    if scene.get("doors", "slab") != "slab":
        note += " The door style shown is for illustration."
    if scene.get("room", False):
        note += " The room around the kitchen shown is for illustration."
    return note.strip()


def _pdf_pictures(paths: list[str], max_h: float = 95 * mm) -> list[RLImage]:
    """The design pictures sized to share one row of the page (170 mm wide):
    one fills it, two sit side by side, none taller than max_h. A file that
    can't be read is skipped."""
    paths = paths[:2]
    width = 170 * mm / max(len(paths), 1) - 2 * mm
    cells = []
    for path in paths:
        try:
            w, h = ImageReader(path).getSize()
        except Exception:
            continue
        height = width * h / w
        if height > max_h:  # a very tall picture: fit the height instead
            height = max_h
            width_here = height * w / h
        else:
            width_here = width
        cells.append(RLImage(path, width=width_here, height=height))
    return cells


def _pdf_ai_picture(path: str, max_h: float) -> RLImage | None:
    """The client's AI picture across the page (170 mm), narrower when it would be taller
    than max_h; as a JPEG of a sensible size, so the PDF stays small enough to send on
    a phone. None when it can't be read."""
    try:
        from PIL import Image as PILImage
        with PILImage.open(path) as img:
            img = img.convert("RGB")
            img.thumbnail((1600, 1600))
            w, h = img.size
            data = io.BytesIO()
            img.save(data, "JPEG", quality=85)
        data.seek(0)
    except Exception:
        return None
    width = 170 * mm
    height = width * h / w
    if height > max_h:
        height = max_h
        width = height * w / h
    return RLImage(data, width=width, height=height)


def _ai_picture_note(kind: str) -> str:
    """Under the AI picture: what it is, and what in it is not the quote."""
    what = ("Your own kitchen in this look, pictured by AI from a photo of your room before it was measured."
            if kind == "look" else "Your own kitchen with this design, pictured by AI from a photo of your room.")
    return (what + " An illustration: colours may look slightly different from the real materials, and anything "
            "the AI shows around the cabinets (appliances, decor, the room) is not part of this quote. The cabinets, "
            "sizes and price are as listed below.")


def _generate_pdf(
    quote_id: str,
    request: QuoteRequest,
    line_items: list[LineItem],
    subtotal: float,
    gst: float,
    total_price: float,
    catalog: "catalog_lib.Catalog | None" = None,
    pictures: list[str] | None = None,
    scene: dict[str, Any] | None = None,
    wall_photo_kept: bool = False,
    business: dict[str, Any] | None = None,
    salesperson: str = "",
    ai_picture: dict[str, Any] | None = None,
    when: datetime | None = None,
    out_path: str | None = None,
) -> str:
    """The quote as a PDF, from the company (its name and details, typed by its admin)
    and in its own words: the system adds no guarantee or promise of its own.

    ``ai_picture``: the client's AI picture to print (client_files.pdf_picture). ``when``:
    the quote's date, when it is made again later. ``out_path``: where to write it,
    else <PDF_DIR>/<quote>.pdf."""
    catalog = catalog or _catalog_for(request)
    business = business or {}
    esc = html.escape
    # Proposals used to land in the OS temp directory, so every signed PDF was
    # gone after a cleanup or reboot and /pdf/<id> answered 404 forever. Keep
    # them beside the project database instead.
    os.makedirs(PDF_DIR, exist_ok=True)
    path = out_path or os.path.join(PDF_DIR, f"{quote_id}.pdf")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "title",
        parent=styles["Title"],
        fontSize=20,
        spaceAfter=4,
        textColor=colors.HexColor("#1a1a2e"),
    )
    sub_style = ParagraphStyle(
        "sub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#555577"),
        spaceAfter=12,
    )

    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    story = []

    # Who it is from: the company's name and its details.
    if business.get("name"):
        story.append(Paragraph(f"<b>{esc(business['name'])}</b>", ParagraphStyle(
            "company", parent=styles["Normal"], fontSize=14, leading=17, textColor=colors.HexColor("#1a1a2e"))))
        lines = [esc(line) for line in (business.get("address") or "").split("\n") if line.strip()]
        reach = " &nbsp;·&nbsp; ".join(esc(business[k]) for k in ("phone", "email", "website") if business.get(k))
        numbers = " &nbsp;·&nbsp; ".join(f"{label} {esc(business[k])}" for k, label in
                                        (("reg_no", "Reg. no."), ("sst_no", "SST no.")) if business.get(k))
        for line in lines + [x for x in (reach, numbers) if x]:
            story.append(Paragraph(f"<font size=9 color='#555577'>{line}</font>", styles["Normal"]))
        story.append(Spacer(1, 5 * mm))

    day, holds = _quote_days(when, business.get("valid_days"))
    story.append(Paragraph("Kitchen Cabinet Quotation", title_style))
    story.append(Paragraph(
        " &nbsp;|&nbsp; ".join(x for x in (
            f"Quote {quote_id}",
            f"Date: {day.strftime('%d %b %Y')}",
            f"Valid until {holds.strftime('%d %b %Y')}" if holds else "",
            f"Prepared by {esc(salesperson)}" if salesperson else "",
        ) if x),
        sub_style,
    ))

    # Client & Project Metadata Box
    client_name_str = request.client_name or "Client Walk-in"
    client_contact = f"{request.client_phone or ''} {request.client_email or ''}".strip() or "On-site Consultation"
    style_option = catalog.style_options.get(request.style_archetype)
    style_label = style_option.name if style_option else "Japandi Natural"
    look = _clean_scene(request.scene)
    style_label = ", ".join(x for x in (style_label, _COLOUR_NAMES.get(look.get("colour")),
                                        _HANDLE_NAMES.get(look.get("handles"))) if x)
    deposit_str = f"Deposit received: RM{request.deposit_paid:,.2f}" if request.deposit_paid > 0 else "No deposit yet"

    w = request.wall
    meta_info = [
        [
            Paragraph(f"<b>Client:</b> {esc(client_name_str)} ({esc(client_contact)})", styles["Normal"]),
            Paragraph(f"<b>Style:</b> {esc(style_label)}", styles["Normal"])
        ],
        [
            Paragraph(f"<b>{'Walls' if w.shape == 'lShape' and w.return_mm > 0 else 'Wall'}:</b> "
                      f"{walls_text(w)}, {w.height_mm:,.0f} mm high", styles["Normal"]),
            Paragraph(f"<b>Deposit:</b> {deposit_str}", styles["Normal"])
        ]
    ]
    meta_table = Table(meta_info, colWidths=[95 * mm, 75 * mm])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 6 * mm))

    # The design, as pictures: the client's own room with it (the AI picture) across the
    # page, then the 3D pictures, one or two side by side, each as wide as fits.
    ai_image = _pdf_ai_picture(ai_picture["path"], (85 if pictures else 105) * mm) if ai_picture else None
    picture_cells = _pdf_pictures(pictures or [], (60 if ai_image else 95) * mm)
    if ai_image or picture_cells:
        story.append(Paragraph("<b>Your design</b>", styles["Normal"]))
        story.append(Spacer(1, 2 * mm))
    if ai_image:
        story.append(ai_image)
        story.append(Spacer(1, 1.5 * mm))
        story.append(Paragraph(f"<font size=8 color='#555577'>{esc(_ai_picture_note(ai_picture['kind']))}</font>",
                               styles["Normal"]))
        story.append(Spacer(1, 4 * mm))
    if picture_cells:
        gallery = Table([picture_cells], colWidths=[170 * mm / len(picture_cells)] * len(picture_cells))
        gallery.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(gallery)
        story.append(Paragraph(
            "<font size=8 color='#555577'>Pictures show the design. Colours and finishes may look slightly "
            f"different from the real materials. {html.escape(_scene_note(scene))}</font>",
            styles["Normal"],
        ))
    story.append(Spacer(1, 6 * mm))

    # Line items table
    table_data = [["Description", "Qty", "Unit Price", "Total"]]
    for li in line_items:
        sign = "-" if li.total < 0 else ""
        table_data.append([
            li.description,
            str(li.qty),
            f"RM{abs(li.unit_price):,.2f}",
            f"{sign}RM{abs(li.total):,.2f}",
        ])

    # Subtotal / SST / Total rows
    table_data += [
        ["", "", "Subtotal", f"RM{subtotal:,.2f}"],
        ["", "", f"{catalog.tax.label} ({catalog.tax.rate * 100:g}%)", f"RM{gst:,.2f}"],
        ["", "", "TOTAL (incl. SST)", f"RM{total_price:,.2f}"],
    ]

    col_widths = [95 * mm, 20 * mm, 40 * mm, 35 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)  # its header again on page 2
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 11),
        ("ROWBACKGROUNDS", (0, 1), (-1, -4), [colors.white, colors.HexColor("#f5f5fa")]),
        ("FONTNAME", (0, -3), (-1, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor("#ff8c42")),
        ("FONTSIZE", (0, -1), (-1, -1), 12),
        ("LINEABOVE", (0, -3), (-1, -3), 1, colors.HexColor("#ccccdd")),
        ("LINEBELOW", (0, -1), (-1, -1), 2, colors.HexColor("#1a1a2e")),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (0, -1), 8),
        ("GRID", (0, 0), (-1, -4), 0.3, colors.HexColor("#ddddee")),
    ]))
    story.append(tbl)

    story.append(Spacer(1, 8 * mm))

    # Client Digital Signature Box
    sig_image_widget = None
    if request.signature_base64:
        try:
            sig_raw = base64.b64decode(request.signature_base64)
            sig_tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            sig_tmp.write(sig_raw)
            sig_tmp.close()
            sig_image_widget = RLImage(sig_tmp.name, width=55 * mm, height=20 * mm)
        except Exception:
            sig_image_widget = None

    for_company = f"For {esc(business['name'])}" if business.get("name") else "For the company"
    sig_data = [
        [
            Paragraph(f"<b>Client:</b> {esc(client_name_str)}", styles["Normal"]),
            Paragraph(f"<b>{for_company}:</b> {esc(salesperson)}", styles["Normal"]),
        ],
        [
            sig_image_widget if sig_image_widget else Paragraph("<br/>", styles["Normal"]),
            Paragraph("<br/>", styles["Normal"]),
        ],
        [
            Paragraph("____________________________<br/>Client Signature & Date", styles["Normal"]),
            Paragraph("____________________________<br/>Representative Signature", styles["Normal"]),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[95 * mm, 75 * mm])
    sig_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(sig_table)

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        f"All prices in MYR including {esc(catalog.tax.label)}. Sizes are confirmed on site before production.",
        styles["Normal"],
    ))
    for paragraph in [x for x in (business.get("terms") or "").split("\n\n") if x.strip()]:
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(esc(paragraph).replace("\n", "<br/>"), styles["Normal"]))
    if wall_photo_kept:
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(
            "A photo of your wall is kept on our office server to help us measure more accurately "
            "and to picture your new kitchen. It goes to an AI picture service only if you agree, "
            "and we delete it whenever you ask.",
            styles["Normal"],
        ))

    doc.build(story)
    return path


# ─── Static Studio Workbench & Customer 3D Portal Mounts ────────────────────
STUDIO_DIR = os.path.join(os.path.dirname(__file__), "static", "studio")
os.makedirs(STUDIO_DIR, exist_ok=True)
app.mount("/studio", StaticFiles(directory=STUDIO_DIR, html=True), name="studio")

PORTAL_DIR = os.path.join(os.path.dirname(__file__), "static", "portal")
os.makedirs(PORTAL_DIR, exist_ok=True)
app.mount("/portal", StaticFiles(directory=PORTAL_DIR, html=True), name="portal")

# The sales app in a browser (Flutter web build): tool/build_web.sh or
# tool/build_web.ps1 writes it here. Same server, so no CORS or address setup.
SALES_DIR = os.path.join(os.path.dirname(__file__), "static", "sales")
try:
    os.makedirs(SALES_DIR, exist_ok=True)
except OSError:  # a read-only code folder online, without the build: /sales/ answers 404
    pass
app.mount("/sales", StaticFiles(directory=SALES_DIR, html=True, check_dir=False), name="sales")

# ─── Device setup (trust the office server, once per tablet) ────────────────

@app.get("/setup", response_class=HTMLResponse)
def device_setup(request: Request):
    """Page a tablet opens once (over http) to trust the https server."""
    if office_https is None:
        return HTMLResponse(
            "<p>HTTPS isn't available: run <code>pip install -r requirements.txt</code> "
            "on the office computer and restart the server.</p>",
            status_code=503,
        )
    certs = office_https.ensure_certificates()
    return office_https.setup_page(
        host=request.url.hostname or "localhost",
        http_port=request.url.port or 80,
        https_port=app.state.https_port,
        fingerprint=certs.ca_fingerprint,
    )


@app.get("/setup/{filename}")
def device_setup_certificate(filename: str):
    """The office CA certificate (public part only) for tablets to install."""
    if office_https is None or filename != office_https.CA_DOWNLOAD_NAME:
        raise HTTPException(status_code=404, detail="Not found")
    certs = office_https.ensure_certificates()
    return Response(
        content=certs.ca_der,
        media_type="application/x-x509-ca-cert",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

# AI room visualizer: client photo + cabinet options -> photoreal render
app.include_router(visualize_router)
app.include_router(owner_pages)  # the owner's Credits page, before /visualize below
VISUALIZE_DIR = os.path.join(os.path.dirname(__file__), "static", "visualize")
os.makedirs(VISUALIZE_DIR, exist_ok=True)
app.mount("/visualize", StaticFiles(directory=VISUALIZE_DIR, html=True), name="visualize")

# ─── The client's link (opens without a login) ────────────────────────────────
_CLIENT_TOKEN = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_NOT_FOR_CLIENTS = ("pdf_path", "client_token", "company", "made_by", "capture", "client_id",
                    "client_opens", "client_opened_at")
# Opening the link again within this long (a reload, the phone waking up) is the same visit.
_VISIT_GAP = timedelta(minutes=30)


def _by_client_token(token: str) -> dict[str, Any]:
    if _CLIENT_TOKEN.match(token or ""):
        for project in _load_projects_db().values():
            known = project.get("client_token")
            if known and secrets.compare_digest(known, token):
                return project
    raise HTTPException(status_code=404, detail="This link is not active any more.")


@app.get("/c/{token}")
def client_link(token: str):
    """What the client opens from the message: their proposal."""
    _by_client_token(token)
    return RedirectResponse(url=f"/portal/?c={token}")


def _count_client_visit(found: dict[str, Any], request: Request) -> None:
    """The client opened their link: how many times (visits, not reloads) and when last,
    for the salesperson's client list. Someone of the quote's own company looking at it
    (a salesperson checking the link) doesn't count. Never stops the page loading."""
    try:
        viewer = read_session(session_of(request)) if auth_on() else None
        if viewer and viewer.get("company") == _file_company(found):
            return
        now = datetime.utcnow()
        with _db_lock:
            db = _load_projects_db()
            record = db.get(found.get("quote_id"))
            if record is None or record.get("client_token") != found.get("client_token"):
                return
            last = _utc(record.get("client_opened_at"))
            if last is None or now - last >= _VISIT_GAP:
                record["client_opens"] = int(record.get("client_opens") or 0) + 1
            record["client_opened_at"] = now.isoformat(timespec="seconds") + "Z"
            _save_projects_db(db)
    except Exception as exc:
        print("[client link] the visit wasn't counted:", exc)


@app.get("/api/client/{token}")
def client_proposal(token: str, request: Request):
    """Everything the client sees on one page: the 3D design, the price, the PDF, and
    the AI pictures of their own room (the one chosen, or all until one is)."""
    found = _by_client_token(token)
    _count_client_visit(found, request)
    project = _normalize_project(found)
    for key in _NOT_FOR_CLIENTS:
        project.pop(key, None)
    photo, pictures = client_files.client_pictures(found.get("client_id"))
    project["room_pictures"] = [f"/api/client/{token}/ai/{n}" for n in range(1, len(pictures) + 1)]
    project["room_photo"] = f"/api/client/{token}/before" if photo else None
    # What the picture shown is, and whether the design or look changed after it.
    state = client_files.client_picture_state(found.get("client_id")) if pictures else {}
    project["room_picture_kind"] = state.get("kind")
    project["room_picture_changed"] = bool(state.get("changed"))
    business = company_details(_file_company(found))
    project["company_name"] = business["name"]
    project["business"] = {k: business[k] for k in ("name", "address", "phone", "email", "website", "terms")}
    project["salesperson_name"] = found.get("salesperson_name") or (user_name(found["made_by"]) if found.get("made_by") else "")
    project["salesperson_id"] = None  # an app's id (demo_agent_01), not a name for the client
    sent = _utc(found.get("created_at"))
    holds = _quote_days(sent, business["valid_days"])[1] if sent else None
    project["valid_until"] = holds.isoformat() if holds else None
    return project


@app.get("/api/client/{token}/ai/{n}")
def client_ai_picture(token: str, n: int):
    found = _by_client_token(token)
    _, pictures = client_files.client_pictures(found.get("client_id"))
    if n < 1 or n > len(pictures):
        raise HTTPException(status_code=404, detail="No such picture.")
    return client_files.client_picture_file(found["client_id"], pictures[n - 1])


@app.get("/api/client/{token}/before")
def client_room_photo(token: str):
    found = _by_client_token(token)
    photo, _ = client_files.client_pictures(found.get("client_id"))
    if not photo:
        raise HTTPException(status_code=404, detail="No photo.")
    return client_files.client_picture_file(found["client_id"], photo)


@app.post("/api/client/{token}/go-ahead")
def client_go_ahead(token: str):
    """The client tells the company they'd like to go ahead. Nothing is paid here: the
    salesperson sees it in the client list, gets in touch, and records any deposit."""
    with _db_lock:
        db = _load_projects_db()
        found = _by_client_token(token)
        record = db.get(found["quote_id"])
        if record is None:
            raise HTTPException(status_code=404, detail="This link is not active any more.")
        if not record.get("client_go_ahead_at"):
            record["client_go_ahead_at"] = datetime.utcnow().isoformat(timespec="seconds") + "Z"
            # Only possible from their page, so they opened it, whatever was counted.
            if not record.get("client_opens"):
                record["client_opens"] = 1
                record["client_opened_at"] = record["client_go_ahead_at"]
            if record.get("client_token"):  # the visualizer's client file shows it too
                record["client_id"] = _link_client_file(record)
            _save_projects_db(db)
    return {"ok": True, "at": record["client_go_ahead_at"]}


@app.get("/api/client/{token}/pdf")
def client_pdf(token: str):
    return _pdf_response(_by_client_token(token)["quote_id"])


@app.get("/api/client/{token}/picture/{n}")
def client_picture(token: str, n: int):
    return _picture_response(_by_client_token(token)["quote_id"], n)


@app.get("/api/client/{token}/pictures", response_class=HTMLResponse)
def client_pictures(token: str):
    return _pictures_html(_by_client_token(token)["quote_id"], f"/api/client/{token}/picture")


@app.get("/view/{quote_id}")
def view_customer_proposal(quote_id: str):
    """Shareable lightweight client-facing 3D proposal portal."""
    return RedirectResponse(url=f"/portal/?id={quote_id}")

@app.get("/download/apk")
def download_mobile_apk():
    """Download the compiled mobile APK directly to phone or browser."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    apk_release = os.path.join(base_dir, "build", "app", "outputs", "flutter-apk", "app-release.apk")
    apk_debug = os.path.join(base_dir, "build", "app", "outputs", "flutter-apk", "app-debug.apk")
    target = apk_release if os.path.exists(apk_release) else apk_debug
    if os.path.exists(target):
        return FileResponse(target, filename="StaticTrace.apk", media_type="application/vnd.android.package-archive")
    raise HTTPException(status_code=404, detail="APK build not found")

HOME_PAGE = os.path.join(os.path.dirname(__file__), "static", "home", "index.html")
# The landing page (frontend/landing, built with `npm run build:landing`): what a
# visitor who isn't logged in sees at the main address, online. Its files are open
# without a login (visualize_auth._OPEN_EVERYWHERE); its index.html is served at /.
LANDING_DIR = os.path.join(os.path.dirname(__file__), "static", "landing")
LANDING_PAGE = os.path.join(LANDING_DIR, "index.html")
app.mount("/landing", StaticFiles(directory=LANDING_DIR, check_dir=False), name="landing")


def _landing_page(request: Request) -> HTMLResponse:
    """The landing page, with this server's address in its link preview tags
    (WhatsApp and others need full addresses there)."""
    with open(LANDING_PAGE, encoding="utf-8") as f:
        page = f.read()
    origin = html.escape(str(request.base_url).rstrip("/"), quote=True)
    return HTMLResponse(page.replace("__ORIGIN__", origin), headers={"Cache-Control": "no-cache"})


@app.get("/")
def root_redirect(request: Request):
    if login_everywhere():  # online
        if read_session(session_of(request)):  # logged in: the front page, with the sales app and the Studio
            return FileResponse(HOME_PAGE, headers={"Cache-Control": "no-cache"})
        if os.path.isfile(LANDING_PAGE):  # a visitor: what Static Trace is, and "Log in"
            return _landing_page(request)
        return RedirectResponse(url="/visualize/login.html?next=%2F")
    return RedirectResponse(url="/studio")  # the office's front page; the visualizer is at /visualize/


# ─── Dev runner ──────────────────────────────────────────────────────────────

HTTP_PORT = 8000
HTTPS_PORT = 8443


async def _serve_all(servers: list[uvicorn.Server]) -> None:
    import asyncio

    await asyncio.gather(*(server.serve() for server in servers))


def _print_addresses(https_running: bool) -> None:
    ip = office_https.primary_lan_ip() if office_https else None
    host = ip or "localhost"
    print("\nStatic Trace office server")
    if https_running:
        print(f"  Sales app (browser):    https://{host}:{HTTPS_PORT}/sales/")
        print(f"  Set up a tablet once:   http://{host}:{HTTP_PORT}/setup")
    print(f"  Android app, Studio:    http://{host}:{HTTP_PORT}")
    if not ip:
        print("  (No Wi-Fi/LAN address found: only this computer can connect.)")
    print()


def serve(https: bool = True) -> None:
    """http on 8000 (Android app, Studio, setup page) and, when possible,
    https on 8443 (the sales app in a browser, so the camera works)."""
    import asyncio

    servers = [uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=HTTP_PORT))]
    if https and office_https is None:
        print("HTTPS is off: run `pip install -r requirements.txt` to turn it on.")
        https = False
    if https:
        certs = office_https.ensure_certificates()
        app.state.https_port = HTTPS_PORT
        servers.append(
            uvicorn.Server(
                uvicorn.Config(
                    app,
                    host="0.0.0.0",
                    port=HTTPS_PORT,
                    ssl_certfile=str(certs.server_cert),
                    ssl_keyfile=str(certs.server_key),
                )
            )
        )
    _print_addresses(https_running=https)
    try:
        asyncio.run(_serve_all(servers))
    except KeyboardInterrupt:
        # Ctrl+C: both servers have already shut down cleanly.
        pass
    print("Server stopped.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Static Trace office server")
    parser.add_argument(
        "--dev",
        action="store_true",
        help="reload on code changes (http only, port 8000)",
    )
    parser.add_argument("--no-https", action="store_true", help="http only")
    args = parser.parse_args()
    if args.dev:
        uvicorn.run("main:app", host="0.0.0.0", port=HTTP_PORT, reload=True)
    else:
        serve(https=not args.no_https)
