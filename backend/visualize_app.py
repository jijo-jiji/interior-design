"""The visualizer on its own: the server to put online.

main.py is the office server. Beside the visualizer it has the tablets' quotes,
the price list and the Studio, which have no logins of their own and belong on
the office network only. This app has none of that: just the visualizer's pages
and API, with every page behind the login, so a login from one company can't
reach another's quotes or the prices. The scripts in deploy/ start this one.

    python -m uvicorn visualize_app:app --app-dir backend --host 127.0.0.1 --port 8013
"""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

try:
    from backend.visualize import owner_pages, router as visualize_router
    from backend.visualize_auth import auth_on, gate_everything
except ImportError:  # run from inside backend/
    from visualize import owner_pages, router as visualize_router
    from visualize_auth import auth_on, gate_everything

if not auth_on():
    raise RuntimeError("visualize_app is the online server, so it doesn't run with VIZ_AUTH=off. "
                       "Without logins, run main.py on your own PC instead.")

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
# The measure page's 3D scripts. They live with the Studio; nothing else of it is served.
STUDIO_SCRIPTS = {"three.min.js", "OrbitControls.global.js"}

app = FastAPI(title="AI Room Visualizer", docs_url=None, redoc_url=None, openapi_url=None)
app.middleware("http")(gate_everything)
app.include_router(visualize_router)
app.include_router(owner_pages)  # before /visualize below, so it's this that answers


@app.get("/health")
def health():
    return {"status": "ok", "service": "visualizer"}


@app.get("/studio/{name}")
def studio_script(name: str):
    if name not in STUDIO_SCRIPTS:
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(os.path.join(STATIC, "studio", name), media_type="text/javascript")


app.mount("/visualize", StaticFiles(directory=os.path.join(STATIC, "visualize"), html=True), name="visualize")


@app.get("/")
def home():
    return RedirectResponse(url="/visualize/")
