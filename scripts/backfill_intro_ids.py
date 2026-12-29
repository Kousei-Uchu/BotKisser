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

async def fetch_user(user_id: int, token: str, session: aiohttp.ClientSession):
    headers = {"Authorization": f"Bot {token}"}
    for _ in range(3):
        async with session.get(f"https://discord.com/api/v10/users/{user_id}", headers=headers) as r:
            if r.status == 200:
                return await r.json()
            if r.status == 429:
                data = await r.json()
                await asyncio.sleep(float(data.get('retry_after', 1)) + 0.2)
                continue
            return None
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

    def norm_val(v):
        s = str(v or '').strip().lower()
        s = re.sub(r'\s+', ' ', s)
        return s

    # build mention -> info
    mention_map = {}  # uid -> {names:set, fields:dict}
    for m in msgs:
        content = m.get('content') or ''
        match = re.search(r"Here is <@!?(\d+)>'s intro!", content)
        if not match:
            continue
        uid = match.group(1)
        names = set()
        fields = {}
        for emb in m.get('embeds') or []:
            for f in emb.get('fields') or []:
                fname = norm(f.get('name'))
                fval = str(f.get('value') or '').strip()
                if fname:
                    fields[fname] = fval
                if fname in {'preferred name', "what's your preferred name?", 'my preferred name:', 'my preferred name'}:
                    names.add(norm_val(fval))
                if fname in {'username', 'my reddit username:', 'my reddit username'}:
                    names.add(norm_val(fval))
        mention_map[uid] = {'names': names, 'fields': fields}

    print(f'Found {len(mention_map)} intro posts with mentions')

    # resolve usernames for mentioned IDs (helps match sheet Username)
    id_to_info = {}
    async with aiohttp.ClientSession() as session:
        for uid, info in mention_map.items():
            user = await fetch_user(int(uid), token, session)
            allnames = set(info['names'])
            uname = ''
            gname = ''
            if user:
                uname = str(user.get('username') or '')
                gname = str(user.get('global_name') or '')
                allnames.add(norm(uname))
                allnames.add(norm(gname))
                print(f'  {uid} -> {uname} / {gname} names={allnames}')
            else:
                print(f'  {uid} -> (fetch failed) names={allnames}')
            id_to_info[uid] = {'names': allnames, 'fields': info['fields'], 'username': uname, 'global_name': gname}

    wb = openpyxl.load_workbook(excel_path)
    ws = wb["Responses"] if "Responses" in wb.sheetnames else wb.active
    headers = list(next(ws.iter_rows(min_row=1, max_row=1, values_only=True)))
    if 'User ID' not in headers:
        headers.append('User ID')
        ws.cell(row=1, column=len(headers), value='User ID')
    col = {h:i for i,h in enumerate(headers)}
    uid_col = col['User ID'] + 1

    def norm_val(v):
        s = str(v or '').strip().lower()
        s = re.sub(r'\s+', ' ', s)
        return s

    # Map sheet column names to embed field names
    field_map = {
        'Preferred Name': ['preferred name', "what's your preferred name?", 'my preferred name:', 'my preferred name'],
        'Pronouns': ['pronouns', 'my pronouns:', 'my pronouns'],
        'Reddit Username': ['reddit username', 'my reddit username:', 'my reddit username'],
        'Pronouns Page': ['pronouns page', 'please link your pronouns page!'],
        'About': ['about', 'more about me:', 'more about me'],
        'Age': ['age', 'my age bracket', 'my age bracket:', 'how old are you?'],
        'Birthday': ['birthday', 'age/birthday', "birthday? format 'dd/mm/yyyy' (optional)"],
        'Favourite Quote': ['favourite quote', 'favorite quote'],
        'Fursona Name': ['fursona name', "my fursona's name:", "my fursona's name"],
        'Fursona Species': ['fursona species', "my fursona's species:", "my fursona's species"],
        'About Fursona': ['about fursona', "my fursona's info:", "my fursona's info"],
        'Join Goals': ['join goals', 'what do you want from the den?'],
        'Discovery Source': ['discovery source', 'how did you find us?'],
    }

    def content_score(row, info):
        fields = info.get('fields') or {}
        # normalize embed fields by name
        emb = {norm_val(k): norm_val(v) for k, v in fields.items()}
        score = 0
        strong = 0
        details = []
        for sheet_col, embed_names in field_map.items():
            sv = norm_val(row.get(sheet_col))
            if not sv or len(sv) < 2:
                continue
            ev = ''
            for en in embed_names:
                if en in emb and emb[en]:
                    ev = emb[en]; break
            if not ev or len(ev) < 2:
                continue
            if sv == ev:
                # weight stronger fields higher
                if sheet_col in ('About', 'About Fursona', 'Favourite Quote', 'Reddit Username', 'Pronouns Page', 'Fursona Name'):
                    score += 3; strong += 1; details.append(sheet_col+'=')
                elif sheet_col in ('Preferred Name', 'Pronouns', 'Birthday', 'Fursona Species'):
                    score += 2; details.append(sheet_col+'=')
                else:
                    score += 1; details.append(sheet_col+'=')
            elif len(sv) >= 20 and (sv in ev or ev in sv):
                # partial match for longer text
                if sheet_col in ('About', 'About Fursona', 'Favourite Quote'):
                    score += 2; strong += 1; details.append(sheet_col+'~')
                else:
                    score += 1; details.append(sheet_col+'~')
        return score, strong, details

    updated = 0
    matched_by_name = 0
    matched_by_content = 0
    used_uids = set()
    # collect existing IDs to avoid duplicates
    for row_idx in range(2, ws.max_row + 1):
        existing = ws.cell(row=row_idx, column=uid_col).value
        if str(existing or '').strip().isdigit():
            used_uids.add(str(existing).strip())

    for row_idx in range(2, ws.max_row + 1):
        existing = ws.cell(row=row_idx, column=uid_col).value
        if str(existing or '').strip().isdigit():
            continue
        row = {h: ws.cell(row=row_idx, column=col[h]+1).value for h in headers if h in col}
        sheet_username = norm(row.get('Username'))
        sheet_pref = norm(row.get('Preferred Name'))

        matched_uid = None
        match_reason = ''

        # 1) name match
        for uid, info in id_to_info.items():
            if uid in used_uids:
                continue
            names = info['names']
            if sheet_username and sheet_username in names:
                matched_uid = uid; match_reason = 'username'; break
        if not matched_uid:
            for uid, info in id_to_info.items():
                if uid in used_uids:
                    continue
                names = info['names']
                if sheet_pref and len(sheet_pref) >= 3 and sheet_pref in names:
                    matched_uid = uid; match_reason = 'preferred-name'; break

        # 2) content match
        if not matched_uid:
            best = None  # (score,strong,uid,details)
            for uid, info in id_to_info.items():
                if uid in used_uids:
                    continue
                score, strong, details = content_score(row, info)
                # confidence threshold: at least 2 strong matches, or 1 strong + 2 others (score>=7), or score>=8
                confident = (strong >= 2) or (strong >= 1 and score >= 7) or (score >= 9)
                if confident:
                    cand = (score, strong, uid, details)
                    if best is None or cand[:2] > best[:2]:
                        # check ambiguity
                        if best is not None and cand[:2] == best[:2]:
                            best = ('AMBIGUOUS', 0, None, [])
                        else:
                            best = cand
            if best and best[0] != 'AMBIGUOUS' and best[2]:
                matched_uid = best[2]
                match_reason = f'content score={best[0]} strong={best[1]} {best[3]}'
            elif best and best[0] == 'AMBIGUOUS':
                print(f'Row {row_idx}: AMBIGUOUS content match for {row.get("Username")} / {row.get("Preferred Name")}')

        if matched_uid:
            ws.cell(row=row_idx, column=uid_col, value=str(matched_uid))
            used_uids.add(matched_uid)
            updated += 1
            if match_reason.startswith('content'):
                matched_by_content += 1
            else:
                matched_by_name += 1
            print(f'Row {row_idx}: {row.get("Username")} <- {matched_uid} ({match_reason})')

    # 3) backfill missing sheet rows from intro messages (no matching row existed)
    added = 0
    # Build a lookup of uid -> discord user info we already fetched? we didn't store it; store minimal.
    # We need to refetch/store during the earlier loop; easiest is to add a cache.
    # (id_to_info already has names/fields; we can derive username from names we printed? no.)
    # Instead, fetch missing-user info now only for unmatched UIDs.
    for uid, info in id_to_info.items():
        if uid in used_uids:
            continue
        fields = info.get('fields') or {}
        emb = {norm(k): str(v or '').strip() for k, v in fields.items()}
        def getf(*names):
            for n in names:
                v = emb.get(norm(n))
                if v:
                    return v
            return ''
        username = info.get('username') or getf('username') or ''
        # build row
        new_row = {
            'Username': username,
            'User ID': str(uid),
            'Preferred Name': getf('preferred name', "what's your preferred name?"),
            'Pronouns': getf('pronouns'),
            'Reddit Username': getf('reddit username'),
            'Pronouns Page': getf('pronouns page'),
            'About': getf('about'),
            'Age': getf('age'),
            'Birthday': getf('birthday', 'age/birthday'),
            'Favourite Quote': getf('favourite quote', 'favorite quote'),
            'Fursona Name': getf('fursona name'),
            'Fursona Species': getf('fursona species'),
            'About Fursona': getf('about fursona'),
            'Join Goals': getf('join goals', 'what do you want from the den?'),
            'Discovery Source': getf('discovery source', 'how did you find us?'),
        }
        # only add if there's any meaningful content at all
        has_content = any(str(new_row.get(k) or '').strip() for k in (
            'Preferred Name','About','Fursona Name','Pronouns','Fursona Species','About Fursona','Favourite Quote','Discovery Source','Join Goals','Reddit Username'))
        if not has_content:
            # still add a minimal row if we at least know the username/id (so ID is recorded)
            if username:
                pass  # add minimal row
            else:
                print(f'Skip {uid}: no content and no username')
                continue
        # append
        row_idx = ws.max_row + 1
        for h, v in new_row.items():
            if h in col:
                ws.cell(row=row_idx, column=col[h]+1, value=v)
            else:
                # add column if missing
                headers.append(h)
                col[h] = len(headers) - 1
                ws.cell(row=1, column=len(headers), value=h)
                ws.cell(row=row_idx, column=len(headers), value=v)
        used_uids.add(uid)
        added += 1
        print(f'Added row {row_idx}: {username} ({uid}) from intro message')

    print(f'Matched by name: {matched_by_name}, by content: {matched_by_content}, total matched: {updated}, added new: {added}')
    if args.inplace:
        backup = excel_path.with_suffix('.xlsx.bak')
        shutil.copy2(excel_path, backup)
        wb.save(excel_path)
        print(f'Saved inplace (backup: {backup}). Updated {updated} rows, added {added} rows.')
    else:
        out = excel_path.with_name(excel_path.stem + '.with_ids.xlsx')
        wb.save(out)
        print(f'Saved {out}. Updated {updated} rows, added {added} rows. Review then replace original if happy.')

if __name__ == '__main__':
    asyncio.run(main())
