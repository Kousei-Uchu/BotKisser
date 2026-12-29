"""Backfill Discord User IDs into the intro responses sheet.

Reads intro channel messages, finds "Here is <@id>'s intro!" posts, matches them to
sheet rows, and fills a User ID column.

Usage (on Pi, read-only against Discord; writes a NEW xlsx by default):
  python scripts/backfill_intro_ids.py
  python scripts/backfill_intro_ids.py --inplace   # overwrites the sheet (makes .bak first)

Requires DISCORD_TOKEN in env/.env and intro.channel_id in config.json.
"""
import os, re, json, asyncio, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import openpyxl
import aiohttp
from dotenv import load_dotenv
from utils.config_manager import ConfigManager

load_dotenv(ROOT / '.env')

def norm(s): return str(s or "").strip().lower()

async def fetch_intro_messages(channel_id: int, token: str):
    headers = {"Authorization": f"Bot {token}"}
    msgs = []
    before = None
    async with aiohttp.ClientSession() as session:
        while True:
            url = f"https://discord.com/api/v10/channels/{channel_id}/messages?limit=100"
            if before: url += f"&before={before}"
            async with session.get(url, headers=headers) as r:
                if r.status != 200:
                    print("Discord API error", r.status, await r.text())
                    break
                batch = await r.json()
            if not batch:
                break
            msgs.extend(batch)
            before = batch[-1]["id"]
            if len(batch) < 100:
                break
    return msgs

async def fetch_user(user_id: int, token: str):
    headers = {"Authorization": f"Bot {token}"}
    async with aiohttp.ClientSession() as session:
        async with session.get(f"https://discord.com/api/v10/users/{user_id}", headers=headers) as r:
            if r.status == 200:
                return await r.json()
    return None

async def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--inplace", action="store_true")
    args = ap.parse_args()

    cfg = ConfigManager('config.json').load_config() or {}
    intro_cfg = cfg.get('intro') or {}
    channel_id = intro_cfg.get('channel_id')
    excel_path = Path(intro_cfg.get('excel_file_path', 'responses.xlsx'))
    token = os.environ.get('DISCORD_TOKEN')
    if not channel_id or not token:
        raise SystemExit('Missing intro.channel_id or DISCORD_TOKEN')
    if not excel_path.exists():
        raise SystemExit(f'Missing sheet: {excel_path}')

    msgs = await fetch_intro_messages(int(channel_id), token)
    print(f'Fetched {len(msgs)} messages from intro channel')

    # build mention -> info
    mention_map = {}  # uid -> {username, global_name, names...}
    for m in msgs:
        content = m.get('content') or ''
        match = re.search(r"Here is <@!?(\d+)>'s intro!", content)
        if not match:
            continue
        uid = match.group(1)
        # collect names from embed
        names = set()
        for emb in m.get('embeds') or []:
            for f in emb.get('fields') or []:
                if norm(f.get('name')) in {'preferred name', "what's your preferred name?"}:
                    names.add(norm(f.get('value')))
                if norm(f.get('name')) == 'username':
                    names.add(norm(f.get('value')))
        mention_map[uid] = names

    print(f'Found {len(mention_map)} intro posts with mentions')

    # resolve usernames for mentioned IDs (helps match sheet Username)
    id_to_names = {}
    for uid, names in mention_map.items():
        user = await fetch_user(int(uid), token)
        allnames = set(names)
        if user:
            allnames.add(norm(user.get('username')))
            allnames.add(norm(user.get('global_name')))
            # also "username#discriminator" old style not needed
            print(f'  {uid} -> {user.get("username")} / {user.get("global_name")} names={allnames}')
        id_to_names[uid] = allnames

    wb = openpyxl.load_workbook(excel_path)
    ws = wb["Responses"] if "Responses" in wb.sheetnames else wb.active
    headers = list(next(ws.iter_rows(min_row=1, max_row=1, values_only=True)))
    if 'User ID' not in headers:
        headers.append('User ID')
        ws.cell(row=1, column=len(headers), value='User ID')
    col = {h:i for i,h in enumerate(headers)}
    uid_col = col['User ID'] + 1

    updated = 0
    for row_idx in range(2, ws.max_row + 1):
        existing = ws.cell(row=row_idx, column=uid_col).value
        if str(existing or '').strip().isdigit():
            continue
        row = {h: ws.cell(row=row_idx, column=col[h]+1).value for h in headers if h in col}
        sheet_username = norm(row.get('Username'))
        sheet_pref = norm(row.get('Preferred Name'))
        matched_uid = None
        for uid, names in id_to_names.items():
            # match by discord username/global name against sheet Username
            if sheet_username and sheet_username in names:
                matched_uid = uid
                break
            # or match by preferred name
            if sheet_pref and sheet_pref in names:
                matched_uid = uid
                break
        if matched_uid:
            ws.cell(row=row_idx, column=uid_col, value=int(matched_uid))
            updated += 1
            print(f'Row {row_idx}: {row.get("Username")} <- {matched_uid}')

    if args.inplace:
        backup = excel_path.with_suffix('.xlsx.bak')
        shutil.copy2(excel_path, backup)
        wb.save(excel_path)
        print(f'Saved inplace (backup: {backup}). Updated {updated} rows.')
    else:
        out = excel_path.with_name(excel_path.stem + '.with_ids.xlsx')
        wb.save(out)
        print(f'Saved {out}. Updated {updated} rows. Review then replace original if happy.')

if __name__ == '__main__':
    asyncio.run(main())
