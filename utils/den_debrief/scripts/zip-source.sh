#!/usr/bin/env bash
# Zips the non-sensitive SOURCE of den-debrief (code, template, strings, scripts).
# Allowlist approach: only known source file types are included.
# Never included: .env, *.db, *.csv, .guilds.tsv, *.zip, months/ analysis data,
# den-debrief/ output, backups, __pycache__, .venv, .DS_Store.
set -euo pipefail
cd "$(dirname "$0")/.."

STAMP=$(date +%Y%m%d-%H%M%S)
OUT="den-debrief-source-$STAMP.zip"
LIST=$(mktemp)
trap 'rm -f "$LIST"' EXIT

echo "=== COLLECTING SOURCE FILES ==="
find . \( -path ./.venv -o -path ./den-debrief -o -path ./months -o -name '.backup-*' -o -name __pycache__ \
          -o -name node_modules -o -name .git \) -prune -o \
  -type f \( -name '*.py' -o -name '*.sh' -o -name '*.js' -o -name '*.json' \
          -o -name 'requirements*.txt' -o -name '*template*.html' \
          -o -name 'den_debrief_teaser.html' \) \
  -print | sed 's|^\./||' > "$LIST"

if [ ! -s "$LIST" ]; then
  echo "No source files found, nothing to zip."; exit 1
fi
cat "$LIST"

echo "=== SECRET SCAN (Discord-token-like strings) ==="
PATTERN='[A-Za-z0-9_-]{23,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}'
HITS=$(tr '\n' '\0' < "$LIST" | xargs -0 grep -lE "$PATTERN" 2>/dev/null || true)
if [ -n "$HITS" ]; then
  echo "ABORTING: possible token found in:"
  echo "$HITS"
  exit 1
fi
echo "clean"

echo "=== ZIPPING ==="
zip -q "$OUT" -@ < "$LIST"
ls -lh "$OUT"
echo "Done: $OUT"
