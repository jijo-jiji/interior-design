#!/usr/bin/env bash
# Puts a new version of the app in place without losing anything the app saved.
#     bash deploy/update_app.sh NEW_BACKEND APP_DIR
#
# Code is replaced. What the app wrote itself is carried over: files that weren't
# in the version installed last time, or whose contents changed since (quotes,
# prices, photos, certificates). The whole old folder also stays in
# APP_DIR/backend.previous until the next update.
set -euo pipefail
NEW="${1:?folder of the new backend}"
APP="${2:?app folder}"
[ -f "$NEW/main.py" ] && [ -f "$NEW/visualize.py" ] || { echo "Not the app's backend: $NEW"; exit 1; }
MANIFEST="$APP/installed.sha256"  # what the last update put in place

mkdir -p "$APP"
rm -rf "$APP/backend.new"
cp -r "$NEW" "$APP/backend.new"
rm -rf "$APP/backend.new/data"  # client data never comes from a bundle
(cd "$APP/backend.new" && find . -type f ! -path '*/__pycache__/*' -exec sha256sum {} +) > "$APP/installed.new"

# Part of the app, so the new version's copy is the right one.
is_code() {
  case "$1" in
    ./static/*|./comfy_workflows/*|*/__pycache__/*) return 0 ;;
    *.py|*.pyc|*.js|*.html|*.css|*.md|*.txt|*.sh|*.ps1) return 0 ;;
  esac
  return 1
}

# Still what the last update put in place. (A line of the list is the 64-character
# sum, two characters, then ./path.)
unchanged() {
  [ -f "$MANIFEST" ] || return 1
  local now; now="$(cd "$APP/backend" && sha256sum "$1" | cut -c1-64)"
  awk -v f="$1" -v s="$now" '{n=substr($0, 67); if (n == f && substr($0, 1, 64) == s) same=1} END {exit !same}' "$MANIFEST"
}

kept=0
if [ -d "$APP/backend" ]; then
  while IFS= read -r -d '' f; do
    case "$f" in
      ./models/*) [ -e "$APP/backend.new/$f" ] && continue ;;  # models stay when the bundle has none
      *)
        is_code "$f" && continue
        unchanged "$f" && continue
        # First update since there was no list of what was installed: a file that
        # is the same as the new version's needs no keeping.
        cmp -s "$APP/backend/$f" "$APP/backend.new/$f" && continue
        ;;
    esac
    mkdir -p "$(dirname "$APP/backend.new/$f")"
    cp -p "$APP/backend/$f" "$APP/backend.new/$f"
    kept=$((kept + 1))
    [ "$kept" -le 8 ] && echo "    kept ${f#./}"
  done < <(cd "$APP/backend" && find . -type f -print0)
fi
echo "    $kept file(s) the app had saved were kept"

rm -rf "$APP/backend.previous"
if [ -d "$APP/backend" ]; then mv "$APP/backend" "$APP/backend.previous"; fi
mv "$APP/backend.new" "$APP/backend"
mv "$APP/installed.new" "$MANIFEST"
