#!/usr/bin/env bash
# Deletes regenerable build output. Never touches databases, .env, csv, backups or source.
#
# Default removes:  den-debrief/index.html, links.txt, u/, assets/av/, assets/emoji/
#                   (keeps den-debrief/assets/fame and assets/icon.png in case they are hand-placed)
#                   plus all __pycache__, .DS_Store and den-debrief-source-*.zip
# --all   removes the whole den-debrief/ output folder instead
# -y      skips the confirmation prompt
set -euo pipefail
cd "$(dirname "$0")/.."

ALL=0; YES=0
for a in "$@"; do
  case "$a" in
    --all) ALL=1 ;;
    -y|--yes) YES=1 ;;
    *) echo "Usage: scripts/clean.sh [--all] [-y]"; exit 1 ;;
  esac
done

OUT=den-debrief
CANDIDATES=()
if [ "$ALL" -eq 1 ]; then
  CANDIDATES+=("$OUT")
else
  CANDIDATES+=("$OUT/index.html" "$OUT/teaser.html" "$OUT/links.txt" "$OUT/u" "$OUT/assets/av" "$OUT/assets/emoji")
fi
while IFS= read -r p; do
  CANDIDATES+=("$p")
done < <(find . -path ./.venv -prune -o \( -type d -name __pycache__ -o -type f -name .DS_Store -o -type f -name 'den-debrief-source-*.zip' \) -print)

echo "=== WILL DELETE ==="
FOUND=()
for t in "${CANDIDATES[@]}"; do
  if [ -e "$t" ]; then
    FOUND+=("$t")
    du -sh "$t"
  fi
done

if [ "${#FOUND[@]}" -eq 0 ]; then
  echo "Nothing to clean."; exit 0
fi

if [ "$YES" -ne 1 ]; then
  printf "Delete the above? [y/N] "
  read -r reply
  case "$reply" in y|Y|yes|YES) ;; *) echo "Cancelled."; exit 0 ;; esac
fi

for t in "${FOUND[@]}"; do
  rm -rf -- "$t"
done
echo "Cleaned ${#FOUND[@]} item(s)."
