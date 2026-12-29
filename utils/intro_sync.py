import os, json, re
from pathlib import Path

def _normalize(v):
    if v is None:
        return ""
    if isinstance(v, float):
        if v.is_integer():
            return format(int(v), 'd')
        return str(v).strip()
    if isinstance(v, int):
        return str(v)
    s = str(v).strip()
    if re.fullmatch(r'\d+\.0+', s):
        return s.split('.')[0]
    return s

def _map_row(row: dict) -> dict:
    # Map known excel column names to form field IDs.
    m = {}
    aliases = {
        "preferredName": ["preferred name", "what's your preferred name?", "whats your preferred name?"],
        "pronouns": ["pronouns", "what pronouns do you feel comfortable with?"],
        "redditUsername": ["reddit username", "what is your reddit username? include 'u/'", "reddit"],
        "pronounsPage": ["pronouns page", "please link your pronouns page!"],
        "about": ["about", "tell me about you! max 1024 chars", "tell me about you!"],
        "age": ["age", "how old are you?"],
        "birthday": ["birthday", "birthday? format 'dd/mm/yyyy' (optional)"],
        "favouriteQuote": ["favourite quote", "favorite quote"],
        "fursonaName": ["fursona name", "fursona's name?"],
        "fursonaSpecies": ["fursona species", "fursona species?"],
        "aboutFursona": ["about fursona", "about your fursona? max 1024 chars"],
        "joinGoals": ["join goals", "what are you hoping to get out of joining?"],
        "discoverySource": ["discovery source", "where did you find out about us?"],
    }
    lower = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for field, keys in aliases.items():
        for k in keys:
            if k in lower and _normalize(lower[k]) and _normalize(lower[k]).lower() not in {"n/a", "skipped"}:
                m[field] = _normalize(lower[k])
                break
    return m

def sync_intro_prefill(excel_path: str) -> int:
    from utils.arcade.store import cmd as store_cmd
    import openpyxl
    p = Path(excel_path)
    if not p.exists():
        return 0
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    ws = wb["Responses"] if "Responses" in wb.sheetnames else wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return 0
    headers = rows[0]
    count = 0
    for row in rows[1:]:
        rec = dict(zip(headers, row))
        username = _normalize(rec.get("Username") or rec.get("username") or "")
        uid = _normalize(rec.get("User ID") or rec.get("Discord ID") or rec.get("user_id") or "")
        mapped = _map_row(rec)
        if not mapped:
            continue
        payload = json.dumps({"username": username, "user_id": uid, "answers": mapped})
        def _set(key, value):
            for i in range(4):
                try:
                    store_cmd("SET", key, value)
                    return True
                except Exception:
                    if i == 3:
                        raise
            return False
        if username:
            _set("intro:prefill:" + username.lower(), payload)
            count += 1
        if uid.isdigit():
            _set(f"intro:prefill:id:{uid}", payload)
    return count
