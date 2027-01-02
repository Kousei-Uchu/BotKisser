#!/usr/bin/env bash
# Checks that the bot's .env and the site's Vercel project have the settings the code reads.
# Only names are checked and printed, never values.
set -euo pipefail
cd "$(dirname "$0")"

RED=$'\033[31m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'; NC=$'\033[0m'
missing=0
warn=0
vercel_ls=""

env_value() { # name -> value from .env, empty if unset
  [ -f .env ] || return 0
  local line
  line=$(grep -E "^[[:space:]]*(export[[:space:]]+)?$1=" .env | tail -n 1 || true)
  line=${line#*=}; line=${line%$'\r'}; line=${line%\"}; line=${line#\"}; line=${line%\'}; line=${line#\'}
  printf '%s' "$line"
}
local_has() { [ -n "$(env_value "$1")" ]; }
vercel_has() { printf '%s\n' "$vercel_ls" | grep -qE "(^|[[:space:]])$1([[:space:]]|$)"; }

report() { printf '%s%-8s%s %-44s %s\n' "$2" "$1" "$NC" "$3" "${4:-}"; }

# check <local|vercel> <required|optional> "NAME [ALTERNATIVE...]" [note]
check() {
  local where=$1 need=$2 names=$3 note=${4:-} name
  if [ "$where" = vercel ] && [ -z "$vercel_ls" ]; then return 0; fi
  for name in $names; do
    if "${where}_has" "$name"; then report OK "$GREEN" "$name"; return 0; fi
  done
  if [ "$need" = required ]; then
    report MISSING "$RED" "${names// / or }" "$note"; missing=$((missing + 1))
  else
    report unset "$YELLOW" "${names// / or }" "$note"; warn=$((warn + 1))
  fi
}

min_length() { # name length
  local value
  value=$(env_value "$1")
  if [ -n "$value" ] && [ "${#value}" -lt "$2" ]; then
    report SHORT "$RED" "$1" "needs at least $2 characters"; missing=$((missing + 1))
  fi
}

echo "== Bot (.env) =="
[ -f .env ] || echo "${RED}No .env file in $(pwd)${NC}"
echo "-- Core --"
check local required "DISCORD_TOKEN"
check local required "UPSTASH_REDIS_REST_URL" "arcade, music and web applications"
check local required "UPSTASH_REDIS_REST_TOKEN"
check local optional "ALLOWED_GUILD_IDS" "defaults to The Den"
echo "-- Features --"
check local optional "ARCADE_SERVER_ID DISCORD_GUILD_ID DISCORD_GUILD" "home server for the arcade and scripts"
check local optional "DISCORD_APP_ID DISCORD_CLIENT_ID" "linked roles"
check local optional "DISCORD_CLIENT_SECRET" "linked roles"
check local optional "GEMINI_API_KEY" "arcade answer judging"
check local optional "ANTHROPIC_API_KEY" "debrief"
check local optional "FALIX_API_KEY" "/haj"
check local optional "SERVER_ID" "/haj"
check local optional "DEN_VERIFY_URL" "verification link in intro DMs"
check local optional "DEN_APPLY_REVIEW_CHANNEL_ID"
check local optional "DEN_MEMBER_ROLE_ID" "channel guide and web applications"
echo "-- Dashboard --"
check local optional "DASHBOARD_PASSWORD" "without it, DASHBOARD_HOST must be a Tailscale IP"
check local optional "DASHBOARD_SECRET_KEY" "otherwise sessions reset on restart"
min_length DASHBOARD_PASSWORD 16
min_length DASHBOARD_SECRET_KEY 32
echo "-- Site sync and deploy --"
check local optional "SITE_AUTO_SYNC" "1 to enable"
check local optional "SITE_AUTO_DEPLOY"
check local optional "SITE_VERCEL_PROJECT VERCEL_PROJECT SITE_VERCEL_PROJECT_ID VERCEL_PROJECT_ID" "not needed after vercel link"

echo
echo "== Site (Vercel production) =="
if command -v vercel >/dev/null 2>&1 && [ -d site ]; then
  vercel_ls=$(cd site && vercel env ls production 2>/dev/null || true)
fi
if [ -z "$vercel_ls" ]; then
  echo "${YELLOW}Skipped: install the Vercel CLI and run 'vercel link' in site/.${NC}"
  warn=$((warn + 1))
fi
check vercel required "DISCORD_TOKEN BOT_TOKEN" "live membership, roles and timeouts"
check vercel required "DISCORD_CLIENT_ID DISCORD_APP_ID" "sign-in"
check vercel required "DISCORD_CLIENT_SECRET" "sign-in"
check vercel required "WIKI_SESSION_SECRET"
check vercel required "UPSTASH_REDIS_REST_URL KV_REST_API_URL"
check vercel required "UPSTASH_REDIS_REST_TOKEN KV_REST_API_TOKEN"
check vercel required "WIKI_MOD_ROLE_IDS" "without it moderators count as members"
check vercel required "WIKI_ASPEN_IDS WIKI_ADMIN_IDS WIKI_ADMIN_ROLE_IDS" "nobody is a wiki admin without one"
check vercel optional "WIKI_HELPER_ROLE_IDS"
check vercel optional "DEN_MEMBER_ROLE_ID WIKI_MEMBER_ROLE_ID" "has a built-in default"
check vercel optional "DISCORD_GUILD_ID" "defaults to The Den"
check vercel optional "WIKI_WEBHOOK_URL" "wiki edit notices"
check vercel optional "SITE_URL" "links in those notices"
check vercel optional "GEMINI_API_KEY" "arcade puzzles"
check vercel optional "GITHUB_TOKEN" "timezone pages"

echo
echo "== Summary =="
if [ "$missing" -gt 0 ]; then
  echo "${RED}$missing problem(s)${NC}, $warn unset optional or skipped"
  exit 1
fi
echo "${GREEN}All required settings present${NC} ($warn unset optional or skipped)"
