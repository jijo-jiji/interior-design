"""Collects kitchen photos from Wikimedia Commons for marking (mark.py).

    python tool/wall_corner_training/collect_commons.py OUT_DIR [--count 300]

Searches Commons for kitchen interiors, keeps only photos whose licence
allows commercial use with credit (CC0, public domain, CC BY, CC BY-SA; no
NC or ND), skips drawings, small pictures and titles that are plainly not a
home kitchen, and saves each at 1280 px wide as OUT_DIR/commons-NNNN-slug.jpg
with OUT_DIR/sources.json (title, licence, author, page) for the credits.
Photos already listed in OUT_DIR/../kitchen-sources.json are left out.
Paced to be polite to Commons; a few hundred photos take 15-20 minutes.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
UA = "interior-design-wall-training/0.2 (collecting CC-licensed kitchen photos for an internal model; Python urllib)"
API = "https://commons.wikimedia.org/w/api.php"

SEARCHES = [
    "kitchen interior", "fitted kitchen", "modern kitchen", "kitchen cabinets", "apartment kitchen",
    "home kitchen", "domestic kitchen", "kitchen renovation", "kitchen counter", "small kitchen",
    "galley kitchen", "kitchen with window", "Einbauküche", "Küche Wohnung", "cuisine équipée",
    "cucina moderna", "cocina moderna", "keuken", "kök", "dapur",
]
# Not a home kitchen's wall: skipped by title.
BAD_WORDS = re.compile(
    r"restaurant|commercial|industrial|ship|boat|train|caravan|camp|museum|medieval|castle|monaster|"
    r"palace|manor|outdoor|garden|kitchenaid|utensil|knife|knives|pot\b|pan\b|recipe|food|dish|meal|"
    r"cooking|chef|menu|drawing|plan\b|floorplan|diagram|sketch|render|3d|model\b|dollhouse|toy|"
    r"hotel|hospital|school|canteen|cafeteria|barracks|soup kitchen|field kitchen|open kitchen", re.I)
# Empty rooms facing one wall: what salespeople usually photograph.
ROOM_SEARCHES = [
    "apartment room empty", "empty room", "empty apartment", "unfurnished apartment", "vacant apartment",
    "empty living room", "empty bedroom", "empty room window", "bare room", "unfurnished room",
    "apartment interior empty", "new apartment interior", "condominium unit interior", "renovated room",
    "room before renovation", "leere Wohnung", "leerer Raum", "appartement vide", "pièce vide",
    "habitación vacía", "stanza vuota", "lege kamer", "pusty pokój", "rumah kosong",
]
ROOM_BAD_WORDS = re.compile(
    r"museum|church|chapel|cathedral|castle|palace|prison|cell\b|hospital|school|classroom|office|"
    r"warehouse|factory|garage|barn|ruin|abandoned|derelict|gallery|exhibition|theatre|theater|hall\b|"
    r"stadium|station|airport|drawing|plan\b|floorplan|diagram|render|3d|model\b|dollhouse|toy|"
    r"bathroom|toilet|shower|staircase|stairs|corridor|hallway|attic|basement|cellar|sauna", re.I)
OK_LICENCE = re.compile(r"^(cc0|public domain|pd\b|cc[- ]by(?:[- ]sa)?[- ]?\d)", re.I)
BAD_LICENCE = re.compile(r"\b(nc|nd)\b", re.I)


def get(url, tries=6, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError) as e:
            code = getattr(e, "code", None)
            dropped = not isinstance(e, urllib.error.HTTPError)  # a timeout or a dropped connection
            if (code not in (429, 500, 502, 503) and not dropped) or attempt == tries - 1:
                raise
            wait = int(getattr(e, "headers", {}).get("Retry-After", 0) or 0) or 10 * (attempt + 1)
            print(f"  waiting {wait}s ({code})", flush=True)
            time.sleep(wait)


def api(**params):
    # POSTed: fifty file titles at once overrun a URL's length.
    params.update(format="json", formatversion="2")
    return json.loads(get(API, data=urllib.parse.urlencode(params).encode()))


def search(query, limit):
    """File titles matching a search, bitmaps only."""
    titles, offset = [], 0
    while len(titles) < limit:
        r = api(action="query", list="search", srnamespace=6, srlimit=50, sroffset=offset,
                srsearch=f'{query} filetype:bitmap')
        hits = r["query"]["search"]
        titles += [h["title"] for h in hits]
        if "continue" not in r or not hits:
            break
        offset = r["continue"]["sroffset"]
        time.sleep(1.5)
    return titles[:limit]


def info(titles, width):
    """imageinfo for up to 50 titles: url at width, size, mime, licence, author."""
    r = api(action="query", prop="imageinfo", titles="|".join(titles), iiurlwidth=width,
            iiprop="url|size|mime|extmetadata", iiextmetadatafilter="LicenseShortName|Artist|Credit")
    return [p for p in r["query"]["pages"] if p.get("imageinfo")]


# "Kitchens by country" is left out: 130 subcategories, mostly not homes, and
# Commons' rate limit makes each one cost half a minute.
CATEGORIES = ["Category:Home kitchens by country", "Category:Kitchen cabinets", "Category:Kitchen islands"]
# Subcategories that aren't home kitchens.
BAD_CATS = re.compile(r"restaurant|hotel|field|mobile|in art|kitchenware|stove|museum|monaster|castle|"
                      r"historic|military|ship|railway|outdoor|camp|school|hospital|utensil|sink|tap|faucet|"
                      r"hinge|door|molding|pie safe|sideboard", re.I)


def category_files(root, depth, limit, seen_cats):
    """File titles in a category and its subcategories, [depth] levels down."""
    if root in seen_cats or depth < 0 or BAD_CATS.search(root[9:]):
        return []
    seen_cats.add(root)
    files, subs, cont = [], [], {}
    while True:
        r = api(action="query", list="categorymembers", cmtitle=root, cmtype="file|subcat", cmlimit=200, **cont)
        for m in r["query"]["categorymembers"]:
            (subs if m["ns"] == 14 else files).append(m["title"])
        if "continue" not in r:
            break
        cont = {"cmcontinue": r["continue"]["cmcontinue"]}
        time.sleep(1.5)
    time.sleep(1.5)
    for s in subs:
        if len(files) >= limit:
            break
        files += category_files(s, depth - 1, limit - len(files), seen_cats)
    return files[:limit]


def slug(title):
    s = re.sub(r"\.[a-z]+$", "", title[5:], flags=re.I)
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:40] or "photo"


def strip(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--count", type=int, default=300)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--min-px", type=int, default=1000, help="smallest original width accepted")
    ap.add_argument("--categories", action="store_true",
                    help="walk Commons' kitchen categories instead of text search (far more on-topic)")
    ap.add_argument("--depth", type=int, default=2, help="how many levels of subcategories to walk")
    ap.add_argument("--rooms", action="store_true",
                    help="empty rooms facing one wall, as salespeople photograph them, instead of kitchens")
    args = ap.parse_args()
    global SEARCHES, BAD_WORDS
    if args.rooms:
        SEARCHES = ROOM_SEARCHES
        BAD_WORDS = ROOM_BAD_WORDS
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sources_path = out / "sources.json"
    sources = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.exists() else []
    have = {s["title"] for s in sources}
    already = out.parent / "kitchen-sources.json"
    if already.exists():
        have |= {s["title"] for s in json.loads(already.read_text(encoding="utf-8"))}

    # 1. Candidate titles from every search, deduplicated, obviously wrong ones out.
    candidates, seen = [], set(have)
    if args.categories:
        seen_cats = set()
        for cat in CATEGORIES:
            found = category_files(cat, args.depth, 4000, seen_cats)
            new = [t for t in found if t not in seen and not BAD_WORDS.search(t)]
            seen.update(new)
            candidates += new
            print(f"{cat[9:]!r}: {len(found)} files, {len(new)} new candidates", flush=True)
    for q in SEARCHES if not args.categories else []:
        found = search(q, 150)
        new = [t for t in found if t not in seen and not BAD_WORDS.search(t)]
        seen.update(new)
        candidates += new
        print(f"{q!r}: {len(found)} hits, {len(new)} new candidates", flush=True)
        time.sleep(1.5)
    print(f"{len(candidates)} candidates in all", flush=True)

    # 2. Licence, size and type, 50 at a time; download the ones that pass.
    n = len(sources)
    stats = {"licence": 0, "small": 0, "type": 0, "shape": 0}
    for i in range(0, len(candidates), 50):
        if n >= args.count:
            break
        for p in info(candidates[i:i + 50], args.width):
            if n >= args.count:
                break
            ii = p["imageinfo"][0]
            md = ii.get("extmetadata", {})
            licence = strip(md.get("LicenseShortName", {}).get("value"))
            if not OK_LICENCE.search(licence) or BAD_LICENCE.search(licence):
                stats["licence"] += 1
                continue
            if ii.get("mime") != "image/jpeg":
                stats["type"] += 1
                continue
            w, h = ii.get("width", 0), ii.get("height", 0)
            if w < args.min_px or h < 600:
                stats["small"] += 1
                continue
            if not 0.6 <= w / h <= 2.2:
                stats["shape"] += 1
                continue
            try:
                img = get(ii.get("thumburl") or ii["url"])
            except urllib.error.HTTPError as e:
                print(f"  skipped {p['title']}: {e.code}")
                continue
            n += 1
            name = f"commons-{n:04d}-{slug(p['title'])}.jpg"
            (out / name).write_bytes(img)
            sources.append({"file": name, "title": p["title"], "licence": licence,
                            "author": strip(md.get("Artist", {}).get("value"))[:120],
                            "page": ii.get("descriptionurl"), "original_px": [w, h]})
            sources_path.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"{n:4d} {licence:14s} {p['title'][5:75]}", flush=True)
            time.sleep(2)
        time.sleep(1.5)
    print(f"done: {n} photos in {out}; left out for licence {stats['licence']}, type {stats['type']}, "
          f"size {stats['small']}, shape {stats['shape']}")


if __name__ == "__main__":
    main()
