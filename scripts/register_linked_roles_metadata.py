"""Register Discord Linked Roles metadata schema for Botkisser.

Run once (with DISCORD_TOKEN and DISCORD_CLIENT_ID/APP_ID set):
  python scripts/register_linked_roles_metadata.py
"""
import os
import json
import urllib.error
import urllib.request

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

TOKEN = os.environ.get("DISCORD_TOKEN") or os.environ.get("BOT_TOKEN")
APP_ID = os.environ.get("DISCORD_CLIENT_ID") or os.environ.get("DISCORD_APP_ID")

if not TOKEN or not APP_ID:
    raise SystemExit("Missing DISCORD_TOKEN and/or DISCORD_CLIENT_ID/APP_ID")

body = [
    {
        "key": "verified",
        "name": "Botkisser Verified",
        "description": "Has connected their Discord account to Botkisser",
        "type": 7,  # boolean_eq
    },
    {
        "key": "application_submitted",
        "name": "Application Submitted",
        "description": "Has submitted a Den application",
        "type": 7,  # boolean_eq
    },
    {
        "key": "is_member",
        "name": "Accepted Member",
        "description": "Has been accepted into The Den",
        "type": 7,  # boolean_eq
    },
]

req = urllib.request.Request(
    f"https://discord.com/api/v10/applications/{APP_ID}/role-connections/metadata",
    data=json.dumps(body).encode(),
    headers={
        "Authorization": f"Bot {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "Botkisser/1.0 (role-metadata setup)",
    },
    method="PUT",
)
try:
    with urllib.request.urlopen(req) as resp:
        print(resp.status)
        print(resp.read().decode())
except urllib.error.HTTPError as e:
    body = e.read().decode() if e.fp else ""
    raise SystemExit(f"HTTP {e.code} {e.reason}\n{body}")
