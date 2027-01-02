#!/usr/bin/env bash
# Mac -> Pi: re-render the debrief from the database, write pages.json, rsync it to the Pi,
# then (optionally) run the arcade deploy on the Pi so the bot's /debrief picks it up.
#
#   PI_TARGET=pi@raspberrypi.local:~/debrief/ scripts/sync-to-pi.sh
#   PI_TARGET=... PI_BOT_DIR=~/code/The-Den-Bot scripts/sync-to-pi.sh --deploy
#
# Flags: --crawl   fetch new Discord messages first (default is render-only)
#        --deploy  after syncing, ssh to the Pi and publish the debrief and deploy the site
# Put PI_TARGET (and PI_BOT_DIR) in .env next to this project to avoid typing them.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a
: "${PI_TARGET:?set PI_TARGET, e.g. pi@raspberrypi.local:~/debrief/}"

CRAWL=0; DEPLOY=0
for a in "$@"; do case "$a" in --crawl) CRAWL=1;; --deploy) DEPLOY=1;; *) echo "unknown flag $a"; exit 1;; esac; done

PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
echo "=== RENDER ==="
if [ "$CRAWL" = 1 ]; then "$PY" den_debrief.py --no-ui --no-menu; else "$PY" den_debrief.py --render-only --no-ui --no-menu; fi
echo "=== EXPORT + RSYNC ==="
"$PY" export_for_bot.py --to "$PI_TARGET"
if [ "$DEPLOY" = 1 ]; then
  HOST="${PI_TARGET%%:*}"
  echo "=== DEPLOY ON PI ==="
  ssh "$HOST" "cd ${PI_BOT_DIR:?set PI_BOT_DIR} && source venv/bin/activate && set -a && . ./.env && set +a && python -m utils.arcade.publish && python -m utils.site.deploy"
fi
echo "=== DONE ==="
