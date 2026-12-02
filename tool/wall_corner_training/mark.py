"""A page for marking the wall's corners on photos, to train the corner model.

    python tool/wall_corner_training/mark.py PHOTO_DIR [--port 8765] [--no-model]

Opens in the browser (on this computer only; nothing leaves it). For each
photo: the four corners as the app's salesperson marks them (top-left,
top-right, bottom-right, bottom-left; in a kitchen the bottom ones where the
floor visibly meets the cabinets). The current model's guess is placed
first, so most photos are "looks right, next", with a drag where it's off.

Saves PHOTO.json beside each photo: what evaluate.py scores against and
what training reads. A photo with no usable wall is skipped with a reason.
"""
import argparse
import json
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
MODEL = HERE.parents[1] / "assets" / "models" / "wall_corners.onnx"


class Photos:
    """The photos in a folder, their marks, and the model's guesses."""

    def __init__(self, folder: Path, use_model: bool):
        self.folder = folder
        self.pipe = None
        self.lock = threading.Lock()
        self.guesses: dict[str, dict | None] = {}
        self.sizes: dict[str, tuple[int, int]] = {}
        if use_model and MODEL.exists():
            sys.path.insert(0, str(HERE))
            from evaluate import Pipeline  # noqa: E402

            self.pipe = Pipeline(str(MODEL))
            print("corner model loaded; its guesses are placed first")
        elif use_model:
            print(f"no corner model at {MODEL}: corners start in the photo's corners")

    def names(self) -> list[str]:
        return sorted(p.name for p in self.folder.iterdir()
                      if p.suffix.lower() in PHOTO_TYPES and not p.name.startswith("."))

    def mark_path(self, name: str) -> Path:
        return self.folder / (Path(name).stem + ".json")

    def marks(self, name: str) -> dict | None:
        p = self.mark_path(name)
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None

    def upright(self, name: str) -> Image.Image:
        """The photo as the app sees it: its EXIF rotation applied."""
        im = ImageOps.exif_transpose(Image.open(self.folder / name)).convert("RGB")
        self.sizes[name] = im.size
        return im

    def guess(self, name: str) -> dict | None:
        """The model's corners for a photo, in pixels, with how far off it
        expects to be (fraction of the width), computed once."""
        if self.pipe is None:
            return None
        with self.lock:
            if name in self.guesses:
                return self.guesses[name]
            try:
                im = self.upright(name)
                corners, expected, _, _ = self.pipe(im)
                w, h = im.size
                g = {"wall_corners_px": [[round(float(x) * w, 1), round(float(y) * h, 1)] for x, y in corners],
                     "expected": [round(float(e), 4) for e in expected]}
            except Exception as e:  # a photo the models can't read: no guess
                print(f"no guess for {name}: {e}")
                g = None
            self.guesses[name] = g
            return g

    def prefetch(self, name: str):
        threading.Thread(target=self.guess, args=(name,), daemon=True).start()

    def item(self, name: str) -> dict:
        marks = self.marks(name)
        size = self.sizes.get(name) or self.upright(name).size
        return {"name": name, "photo_px": list(size), "marks": marks, "guess": self.guess(name)}

    def save(self, name: str, body: dict) -> dict:
        """Writes the marks (or a skip), keeping other fields of an existing
        file, such as the photo's source."""
        out = self.marks(name) or {}
        out.pop("skip", None)
        out["photo_px"] = list(self.sizes.get(name) or self.upright(name).size)
        out["marked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if body.get("skip"):
            out.pop("wall_corners_px", None)
            out.pop("marked_by", None)
            out["skip"] = str(body["skip"])[:200]
        else:
            corners = body["wall_corners_px"]
            if len(corners) != 4 or any(len(c) != 2 for c in corners):
                raise ValueError("four [x, y] corners expected")
            out["wall_corners_px"] = [[round(float(x), 1), round(float(y), 1)] for x, y in corners]
            out["marked_by"] = "hand, mark.py with the loupe (about +-3 px)"
            g = self.guesses.get(name)
            if g:
                out["model"] = {"wall_corners_px": g["wall_corners_px"], "expected": g["expected"],
                                "file": MODEL.name}
        self.mark_path(name).write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out


class Handler(BaseHTTPRequestHandler):
    """Serves the page and its API, nothing else (no files from the folder
    it was started in)."""

    photos: Photos
    port: int

    def log_message(self, fmt, *args):  # quiet, bar errors
        if len(args) > 1 and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)

    def _ours(self) -> bool:
        """Whether a request is for this tool: addressed to it (not a page
        on another site using a name that points here), and, for a save,
        sent by its own page."""
        hosts = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        if self.headers.get("Host") not in hosts:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin.removeprefix("http://") in hosts

    def _json(self, data, status=200):
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = unquote(self.path.split("?", 1)[0])
        if not self._ours():
            return self._json({"error": "not for this tool"}, 403)
        try:
            if path == "/":
                page = (HERE / "mark.html").read_bytes()  # read each time: edits show on reload
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
            elif path == "/api/list":
                names = self.photos.names()
                self._json([{"name": n, "marked": bool((m := self.photos.marks(n)) and "wall_corners_px" in m),
                             "skipped": bool(m and m.get("skip"))} for n in names])
            elif path.startswith("/api/item/"):
                name = self._name(path[len("/api/item/"):])
                item = self.photos.item(name)
                names = self.photos.names()
                i = names.index(name)
                if i + 1 < len(names):
                    self.photos.prefetch(names[i + 1])
                self._json(item)
            elif path.startswith("/api/photo/"):
                name = self._name(path[len("/api/photo/"):])
                buf = BytesIO()
                self.photos.upright(name).save(buf, "JPEG", quality=92)
                raw = buf.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
            else:
                self._json({"error": "not found"}, 404)
        except (KeyError, TypeError, ValueError, FileNotFoundError) as e:
            self._json({"error": str(e)}, 400)

    def do_POST(self):
        path = unquote(self.path.split("?", 1)[0])
        if not self._ours():
            return self._json({"error": "not for this tool"}, 403)
        try:
            if not path.startswith("/api/save/"):
                return self._json({"error": "not found"}, 404)
            name = self._name(path[len("/api/save/"):])
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 100_000:  # four corners or a skip reason, not more
                raise ValueError("too much to save")
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("expected an object")
            self._json(self.photos.save(name, body))
        except (KeyError, TypeError, ValueError, FileNotFoundError) as e:
            self._json({"error": str(e)}, 400)

    def _name(self, raw: str) -> str:
        """A photo name from the URL: one of the folder's, nothing else."""
        if raw not in self.photos.names():
            raise FileNotFoundError(f"no such photo: {raw}")
        return raw


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    ap.add_argument("folder", help="the folder of photos; marks are saved beside them")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-model", action="store_true", help="don't place the model's guess first")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    folder = Path(args.folder).resolve()
    if not folder.is_dir():
        sys.exit(f"not a folder: {folder}")

    photos = Photos(folder, use_model=not args.no_model)
    names = photos.names()
    if not names:
        sys.exit(f"no photos (jpg, png, webp) in {folder}")
    marked = sum(1 for n in names if (m := photos.marks(n)) and "wall_corners_px" in m)
    print(f"{len(names)} photos in {folder}, {marked} marked")

    Handler.photos = photos
    Handler.port = args.port
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"marking page: {url}   (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    photos.prefetch(names[0])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
