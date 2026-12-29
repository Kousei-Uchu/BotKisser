#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

RED=$'\033[31m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'; DIM=$'\033[2m'; NC=$'\033[0m'
missing=0
warn=0

have_env() {
  local key="$1"
  local file="${2:-.env}"
  [ -f "$file" ] || return 1
  local line
  line=$(grep -E "^${key}=" "$file" | tail -n 1 || true)
  [ -n "$line" ] || return 1
  local val="${line#*=}"
  [ -n "$val" ]
}

check_local() {
  local key="$1"; local req="$2"; local note="${3:-}"
  if have_env "$key" ".env"; then
    printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "$key" "$DIM(.env)$NC"
  elif [ "$req" = "required" ]; then
    printf "%sMISSING%s %-35s %s %s\n" "$RED" "$NC" "$key" "$DIM(.env)$NC" "$note"
    missing=$((missing+1))
  else
    printf "%sWARN%s    %-35s %s %s\n" "$YELLOW" "$NC" "$key" "$DIM(.env)$NC" "$note"
    warn=$((warn+1))
  fi
}

vercel_ls=""
vercel_has() {
  local key="$1"
  [ -n "$vercel_ls" ] || return 1
  printf '%s\n' "$vercel_ls" | grep -qE "(^|[[:space:]])${key}([[:space:]]|$)"
}

check_vercel() {
  local key="$1"; local req="$2"; local note="${3:-}"
  if [ -z "$vercel_ls" ]; then
    printf "%sSKIP%s    %-35s %s %s\n" "$YELLOW" "$NC" "$key" "$DIM(vercel)$NC" "(vercel CLI not available/linked)"
    warn=$((warn+1))
    return
  fi
  if vercel_has "$key"; then
    printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "$key" "$DIM(vercel:the-den)$NC"
  elif [ "$req" = "required" ]; then
    printf "%sMISSING%s %-35s %s %s\n" "$RED" "$NC" "$key" "$DIM(vercel:the-den)$NC" "$note"
    missing=$((missing+1))
  else
    printf "%sWARN%s    %-35s %s %s\n" "$YELLOW" "$NC" "$key" "$DIM(vercel:the-den)$NC" "$note"
    warn=$((warn+1))
  fi
}

echo "== Checking .env =="
echo ""
echo "-- Bot core --"
check_local DISCORD_TOKEN required
check_local DISCORD_CLIENT_SECRET required
if have_env DISCORD_GUILD_ID .env || have_env DISCORD_GUILD .env || have_env ARCADE_SERVER_ID .env; then
  printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "DISCORD_GUILD_ID (or alt)" "$DIM(.env)$NC"
else
  printf "%sMISSING%s %-35s %s %s\n" "$RED" "$NC" "DISCORD_GUILD_ID (or alt)" "$DIM(.env)$NC" "set DISCORD_GUILD_ID or DISCORD_GUILD or ARCADE_SERVER_ID"
  missing=$((missing+1))
fi
if have_env DISCORD_APP_ID .env || have_env DISCORD_CLIENT_ID .env; then
  printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "DISCORD_APP_ID/CLIENT_ID" "$DIM(.env)$NC"
else
  printf "%sWARN%s    %-35s %s %s\n" "$YELLOW" "$NC" "DISCORD_APP_ID/CLIENT_ID" "$DIM(.env)$NC" "needed for linked roles/scripts"
  warn=$((warn+1))
fi

echo ""
echo "-- Data / arcade / site --"
check_local UPSTASH_REDIS_REST_URL required
check_local UPSTASH_REDIS_REST_TOKEN required
check_local ARCADE_SERVER_ID optional "used by arcade/web"

echo ""
echo "-- Web applications / linked roles --"
if have_env DEN_APPLY_REVIEW_CHANNEL_ID .env; then
  printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "DEN_APPLY_REVIEW_CHANNEL_ID" "$DIM(.env)$NC"
else
  printf "%sWARN%s    %-35s %s %s\n" "$YELLOW" "$NC" "DEN_APPLY_REVIEW_CHANNEL_ID" "$DIM(.env)$NC" "not set; code defaults to intro-DM review channel/config"
  warn=$((warn+1))
fi
check_local DEN_MEMBER_ROLE_ID optional "defaults to intro DMs member role"

echo ""
echo "-- Site auto-sync (Pi bot) --"
check_local SITE_AUTO_SYNC optional "1 to enable"
check_local SITE_AUTO_DEPLOY optional "0/1"
check_local SITE_AUTO_SYNC_DEBOUNCE_SECONDS optional

echo ""
echo "-- Debrief (optional) --"
check_local DEN_TZ optional "defaults Australia/Sydney"
check_local DEN_TZ_DB optional "defaults data/bot.db"
check_local DEN_DEBRIEF_YEAR optional

echo ""
echo "== Checking Vercel env (site project) =="
if command -v vercel >/dev/null 2>&1 && [ -d "site" ]; then
  vercel_ls=$(cd site && vercel env ls production 2>/dev/null || true)
  if [ -z "$vercel_ls" ]; then
    echo "${YELLOW}Could not read Vercel envs. Run 'vercel link' in site/ or set Vercel credentials.${NC}"
  fi
else
  echo "${YELLOW}Vercel CLI or site/ not found; skipping Vercel checks.${NC}"
fi

echo ""
echo "-- Site/wiki auth --"
if [ -n "$vercel_ls" ] && (vercel_has DISCORD_CLIENT_ID || vercel_has DISCORD_APP_ID); then
  printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "DISCORD_CLIENT_ID (or APP_ID)" "$DIM(vercel:the-den)$NC"
elif [ -z "$vercel_ls" ]; then
  printf "%sSKIP%s    %-35s %s\n" "$YELLOW" "$NC" "DISCORD_CLIENT_ID (or APP_ID)" "$DIM(vercel)$NC"; warn=$((warn+1))
else
  printf "%sMISSING%s %-35s %s\n" "$RED" "$NC" "DISCORD_CLIENT_ID (or APP_ID)" "$DIM(vercel:the-den)$NC"; missing=$((missing+1))
fi
check_vercel DISCORD_CLIENT_SECRET required
if [ -n "$vercel_ls" ] && (vercel_has DISCORD_GUILD_ID || vercel_has DISCORD_GUILD || vercel_has ARCADE_SERVER_ID); then
  printf "%sOK%s      %-35s %s\n" "$GREEN" "$NC" "DISCORD_GUILD_ID (or alt)" "$DIM(vercel:the-den)$NC"
elif [ -z "$vercel_ls" ]; then
  printf "%sSKIP%s    %-35s %s\n" "$YELLOW" "$NC" "DISCORD_GUILD_ID (or alt)" "$DIM(vercel)$NC"; warn=$((warn+1))
else
  printf "%sMISSING%s %-35s %s\n" "$RED" "$NC" "DISCORD_GUILD_ID (or alt)" "$DIM(vercel:the-den)$NC"; missing=$((missing+1))
fi
check_vercel WIKI_SESSION_SECRET required "also used by linked-roles signing"

echo ""
echo "-- Wiki/linked-roles storage --"
check_vercel UPSTASH_REDIS_REST_URL required
check_vercel UPSTASH_REDIS_REST_TOKEN required

echo ""
echo "-- Wiki permission mapping --"
check_vercel WIKI_ADMIN_IDS optional
check_vercel WIKI_ASPEN_IDS optional
check_vercel WIKI_MOD_ROLE_IDS optional
check_vercel WIKI_HELPER_ROLE_IDS optional

echo ""
echo "== Summary =="
if [ "$missing" -gt 0 ]; then
  printf "%s%s missing required value(s)%s, %s warning(s)\n" "$RED" "$missing" "$NC" "$warn"
  exit 1
else
  printf "%sAll required values present%s (%s warning(s))\n" "$GREEN" "$NC" "$warn"
  exit 0
fi
