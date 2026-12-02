#!/usr/bin/env bash
# Checks update_app.sh on throwaway folders:  bash deploy/test_update_app.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
fails=0
is() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: got '$2', wanted '$3'"; fails=$((fails + 1)); fi; }
read_() { cat "$1" 2>/dev/null || echo "(gone)"; }
has() { [ -e "$1" ] && echo yes || echo no; }

version() {  # a new backend: version number, then the sample quotes
  rm -rf "$T/new"; mkdir -p "$T/new/static/visualize" "$T/new/comfy_workflows" "$T/new/models"
  echo "app $1" > "$T/new/visualize_app.py"; echo "main $1" > "$T/new/main.py"
  echo "page $1" > "$T/new/static/visualize/index.html"; echo "flow $1" > "$T/new/comfy_workflows/qwen.json"
  echo "sample quotes" > "$T/new/projects_db.json"; echo "sizes $1" > "$T/new/catalog_sizes.json"
  mkdir -p "$T/new/data"; echo "must not be shipped" > "$T/new/data/accounts.json"
}
update() { bash "$HERE/update_app.sh" "$T/new" "$T/app" > "$T/log" 2>&1 || { cat "$T/log"; exit 1; }; }
B="$T/app/backend"

version 1; echo "model" > "$T/new/models/wall_segment.onnx"; update
is "first install" "$(read_ "$B/main.py")" "main 1"
is "a bundle's data folder is left out" "$(has "$B/data")" no

# The app saves things, and someone edits code by hand.
echo "REAL QUOTES" > "$B/projects_db.json"
mkdir -p "$B/wall_photos" "$B/catalog_store" "$B/certs" "$B/__pycache__" "$B/generated_pdfs"
echo "photo" > "$B/wall_photos/QT-1 (client's wall).jpg"; echo "prices 7" > "$B/catalog_store/7.json"
echo "key" > "$B/certs/ca.pem"; echo "pdf" > "$B/generated_pdfs/QT-1.pdf"; echo "x" > "$B/__pycache__/main.pyc"
echo "edited by hand" >> "$B/main.py"; echo "old build" > "$B/static/visualize/old.js"

version 2; update
is "the new code is in" "$(read_ "$B/main.py")" "main 2"
is "the new page is in" "$(read_ "$B/static/visualize/index.html")" "page 2"
is "the new workflow is in" "$(read_ "$B/comfy_workflows/qwen.json")" "flow 2"
is "quotes kept" "$(read_ "$B/projects_db.json")" "REAL QUOTES"
is "photos kept, odd names too" "$(read_ "$B/wall_photos/QT-1 (client's wall).jpg")" "photo"
is "price versions kept" "$(read_ "$B/catalog_store/7.json")" "prices 7"
is "certificates kept" "$(read_ "$B/certs/ca.pem")" "key"
is "PDFs kept" "$(read_ "$B/generated_pdfs/QT-1.pdf")" "pdf"
is "models kept when the bundle has none" "$(read_ "$B/models/wall_segment.onnx")" "model"
is "a shipped file the app didn't change is updated" "$(read_ "$B/catalog_sizes.json")" "sizes 2"
is "old build files are gone" "$(has "$B/static/visualize/old.js")" no
is "no stale bytecode" "$(has "$B/__pycache__")" no
is "the whole old version is still there" "$(read_ "$T/app/backend.previous/main.py" | tail -1)" "edited by hand"

version 3; echo "better model" > "$T/new/models/wall_segment.onnx"; update
is "quotes kept on the next update too" "$(read_ "$B/projects_db.json")" "REAL QUOTES"
is "photos kept on the next update too" "$(read_ "$B/wall_photos/QT-1 (client's wall).jpg")" "photo"
is "a new model replaces the old" "$(read_ "$B/models/wall_segment.onnx")" "better model"
is "third version in" "$(read_ "$B/main.py")" "main 3"

# A server set up before update_app.sh: no list of what was installed.
rm -rf "$T/app"; version 1; mkdir -p "$T/app"; cp -r "$T/new" "$B"; rm -rf "$B/data"
echo "REAL QUOTES" > "$B/projects_db.json"; mkdir -p "$B/wall_photos"; echo "photo" > "$B/wall_photos/a.jpg"
version 2; update
is "first update of an older server: quotes kept" "$(read_ "$B/projects_db.json")" "REAL QUOTES"
is "first update of an older server: photos kept" "$(read_ "$B/wall_photos/a.jpg")" "photo"
is "first update of an older server: new code" "$(read_ "$B/main.py")" "main 2"

# A broken bundle changes nothing.
rm -rf "$T/new"; mkdir "$T/new"
if bash "$HERE/update_app.sh" "$T/new" "$T/app" > /dev/null 2>&1; then r=ran; else r=refused; fi
is "a bundle without the app is refused" "$r" refused
is "and nothing changed" "$(read_ "$B/projects_db.json") $(read_ "$B/main.py")" "REAL QUOTES main 2"

echo; if [ "$fails" -eq 0 ]; then echo "All passed"; else echo "$fails FAILED"; exit 1; fi
