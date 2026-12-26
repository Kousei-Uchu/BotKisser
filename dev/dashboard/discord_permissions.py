"""Edit Discord's own slash-command permissions (Server Settings > Integrations).

Reading uses the bot. Writing needs a user's OAuth token with the
applications.commands.permissions.update scope; bot tokens are refused.
Tokens are kept in memory only, so reconnect after a restart.
"""
from __future__ import annotations

import base64
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

from flask import jsonify, redirect, request, session, url_for

API = "https://discord.com/api/v10"
SCOPE = "applications.commands.permissions.update"


def register(app, run_discord, require_bot, selected_guild_id, error_class, audit):
    tokens: dict[str, tuple[str, float]] = {}

    def call(method, path, headers, body):
        req = urllib.request.Request(API + path, data=body, method=method, headers={
            "User-Agent": "DiscordBot (https://github.com/Kousei-Uchu/Botkisser, 1.0)", **headers})
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                detail = json.load(exc)
                message = detail.get("error_description") or detail.get("message") or exc.reason
            except ValueError:
                message = exc.reason
            raise error_class(f"Discord refused the request: {message}", 502) from exc
        except urllib.error.URLError as exc:
            raise error_class("Couldn't reach Discord.", 502) from exc

    def client_secret():
        return os.getenv("DISCORD_CLIENT_SECRET", "")

    def redirect_uri():
        return os.getenv("DASHBOARD_OAUTH_REDIRECT") or url_for("oauth_callback", _external=True)

    def token():
        value, expires = tokens.get(session.get("oauth_key", ""), ("", 0))
        return value if time.time() < expires else ""

    @app.get("/oauth/connect")
    def oauth_connect():
        if not client_secret():
            raise error_class("Set DISCORD_CLIENT_SECRET in the bot's .env first.", 400)
        session["oauth_state"] = secrets.token_urlsafe(32)
        query = urllib.parse.urlencode({
            "response_type": "code", "client_id": require_bot().application_id,
            "scope": SCOPE, "state": session["oauth_state"], "redirect_uri": redirect_uri()})
        return redirect("https://discord.com/oauth2/authorize?" + query)

    @app.get("/oauth/callback")
    def oauth_callback():
        # The session cookie is SameSite=Strict, so it isn't sent on the way back from
        # Discord. This page reloads from our own origin, which does send it.
        query = urllib.parse.urlencode({k: request.args.get(k, "") for k in ("code", "state")})
        target = url_for("oauth_finish") + "?" + query
        return f'<!doctype html><meta http-equiv="refresh" content="0;url={target.replace("&", "&amp;")}">'

    @app.get("/oauth/finish")
    def oauth_finish():
        expected = session.pop("oauth_state", "")
        supplied = request.args.get("state", "")
        if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
            raise error_class("That sign-in expired. Try connecting again.", 400)
        code = request.args.get("code", "")
        if not code:
            return redirect("/")
        basic = base64.b64encode(f"{require_bot().application_id}:{client_secret()}".encode()).decode()
        result = call("POST", "/oauth2/token",
                      {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
                      urllib.parse.urlencode({"grant_type": "authorization_code", "code": code,
                                              "redirect_uri": redirect_uri()}).encode())
        session["oauth_key"] = secrets.token_urlsafe(32)
        tokens[session["oauth_key"]] = (result["access_token"], time.time() + int(result.get("expires_in", 3600)) - 60)
        return redirect("/")

    @app.get("/api/discord-permissions")
    def discord_permissions():
        guild_id = selected_guild_id()

        async def load():
            bot = require_bot()
            commands = await bot.tree.fetch_commands()
            entries = await bot.http.get_guild_application_command_permissions(bot.application_id, int(guild_id))
            by_id = {str(e["id"]): e["permissions"] for e in entries}
            return {
                "commands": sorted(({"id": str(c.id), "name": c.name,
                                     "default": c.default_member_permissions.value if c.default_member_permissions else None,
                                     "overrides": by_id.get(str(c.id))}
                                    for c in commands if c.type.value == 1), key=lambda c: c["name"]),
                "app_wide": by_id.get(str(bot.application_id), []),
            }

        return jsonify({**run_discord(load()), "guild_id": str(guild_id), "connected": bool(token()),
                        "configured": bool(client_secret()), "redirect_uri": redirect_uri()})

    @app.put("/api/discord-permissions/<int:command_id>")
    def save_discord_permissions(command_id):
        if not token():
            raise error_class("Connect Discord first.", 401)
        payload = request.get_json(silent=True) or {}
        rows = payload.get("permissions")
        if not isinstance(rows, list) or len(rows) > 100:
            raise error_class("Send at most 100 overrides.", 400)
        try:
            clean = [{"id": str(int(r["id"])), "type": int(r["type"]), "permission": bool(r["permission"])} for r in rows]
        except (KeyError, TypeError, ValueError) as exc:
            raise error_class("Every override needs a role, member or channel ID.", 400) from exc
        if any(r["type"] not in (1, 2, 3) for r in clean):
            raise error_class("Unknown override type.", 400)
        guild_id = selected_guild_id(payload)
        call("PUT", f"/applications/{require_bot().application_id}/guilds/{int(guild_id)}/commands/{command_id}/permissions",
             {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"},
             json.dumps({"permissions": clean}).encode())
        audit("discord_permissions.update", f"command={command_id} overrides={len(clean)}")
        return jsonify({"saved": True})
