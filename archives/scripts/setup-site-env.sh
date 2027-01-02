#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 - <<'PY'
import os, subprocess, pathlib

root = pathlib.Path('.')
env_path = root/'.env'
lines = env_path.read_text().splitlines() if env_path.exists() else []
env = {}
for line in lines:
    if '=' in line and not line.startswith('#'):
        k,v = line.split('=',1)
        env[k]=v

def save_env(k,v):
    for i,line in enumerate(lines):
        if line.startswith(k+'='):
            lines[i]=f'{k}={v}'
            break
    else:
        lines.append(f'{k}={v}')
    env[k]=v
    env_path.write_text('\n'.join(lines)+'\n')

# existing vercel env names (the-den project)
vercel_existing = set()
try:
    r = subprocess.run(['vercel','env','ls','production'], cwd='site', text=True, capture_output=True)
    out = (r.stdout or '') + '\n' + (r.stderr or '')
    for name in ["DISCORD_CLIENT_ID","DISCORD_CLIENT_SECRET","DISCORD_GUILD_ID","WIKI_SESSION_SECRET","WIKI_ADMIN_IDS","WIKI_ASPEN_IDS","WIKI_MOD_ROLE_IDS","WIKI_HELPER_ROLE_IDS","UPSTASH_REDIS_REST_URL","UPSTASH_REDIS_REST_TOKEN","DISCORD_APP_ID","ARCADE_SERVER_ID"]:
        if name in out:
            vercel_existing.add(name)
except Exception as e:
    print('Could not read Vercel envs (will still prompt):', e)

def vercel_has(k):
    return k in vercel_existing

def vercel_add(k,v):
    p = subprocess.run(['vercel','env','add',k,'production'], cwd='site', input=v+'\n', text=True, capture_output=True)
    if p.returncode != 0:
        print(f'  ! vercel env add failed for {k}: {(p.stderr or p.stdout).strip()}')
    else:
        print(f'  + added {k} to Vercel (production)')

pi_items = [
    ("SITE_AUTO_SYNC","1"),
    ("SITE_AUTO_DEPLOY","0"),
    ("SITE_AUTO_SYNC_DEBOUNCE_SECONDS","300"),
]
vercel_items = [
    ("DISCORD_CLIENT_ID", env.get("DISCORD_APP_ID","") or env.get("DISCORD_CLIENT_ID","")),
    ("DISCORD_CLIENT_SECRET", env.get("DISCORD_CLIENT_SECRET","")),
    ("DISCORD_GUILD_ID", env.get("DISCORD_GUILD_ID","") or env.get("DISCORD_GUILD","") or env.get("ARCADE_SERVER_ID","")),
    ("WIKI_SESSION_SECRET",""),
    ("WIKI_ADMIN_IDS",""),
    ("WIKI_ASPEN_IDS",""),
    ("WIKI_MOD_ROLE_IDS",""),
    ("WIKI_HELPER_ROLE_IDS",""),
    ("UPSTASH_REDIS_REST_URL", env.get("UPSTASH_REDIS_REST_URL","")),
    ("UPSTASH_REDIS_REST_TOKEN", env.get("UPSTASH_REDIS_REST_TOKEN","")),
]

try:
    _tty = open("/dev/tty")
except Exception:
    _tty = None
def ask(prompt: str) -> str:
    print(prompt, end="", flush=True)
    if _tty:
        line = _tty.readline()
        if not line:
            return ""
        return line.rstrip("\n")
    return input()

print('== Pi .env ==')
for k,default in pi_items:
    if env.get(k):
        print(f'skip {k} (already set in .env)')
        continue
    val = ask(f'{k} [default {default}]: ').strip()
    save_env(k, val or default)
    print(f'  + set {k} in .env')

print('\n== Vercel the-den (production) ==')
for k,default in vercel_items:
    if vercel_has(k):
        print(f'skip {k} (already set in Vercel)')
        # also save to local .env if missing and we have a default
        if not env.get(k) and default:
            save_env(k, default)
            print(f'  + also saved {k} to .env from default')
        continue
    if env.get(k):
        val = ask(f'{k} already in .env; press Enter to reuse it for Vercel, or type a different value: ').strip() or env[k]
    else:
        prompt = f'{k}'
        if default: prompt += f' [Enter to use default/from .env: {"(set)" if default else ""}]'
        prompt += ': '
        val = ask(prompt).strip() or default
    if not val:
        print(f'  - skipped {k} (no value)')
        continue
    vercel_add(k,val)
    if not env.get(k):
        save_env(k,val)
        print(f'  + saved {k} to .env')

print('\nDone. Restart bot: ./bot.sh restart')
print('Also ensure Discord OAuth redirect URI exists: https://theden.rens.place/api/auth/callback')
PY
