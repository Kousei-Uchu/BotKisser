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
from pathlib import Path

from flask import jsonify, redirect, request, session, url_for

API = "https://discord.com/api/v10"
SCOPE = "applications.commands.permissions.update"


def register(app, run_discord, require_bot, selected_guild_id, error_class, audit, data_path):
    ladder_file = Path(data_path) / "role_hierarchy.json"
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

    def read_ladders():
        try:
            return json.loads(ladder_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise error_class("Couldn't read data/role_hierarchy.json.", 500) from exc

    def write_ladder(guild_id, ladder):
        ladders = {**read_ladders(), str(guild_id): ladder}
        ladder_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = ladder_file.with_suffix(".tmp")
        temporary.write_text(json.dumps(ladders, indent=2), encoding="utf-8")
        temporary.replace(ladder_file)

    def level_of(rows, guild_id, ladder):
        roles = {r["id"]: r["permission"] for r in rows if int(r["type"]) == 1}
        if not roles:
            return "default"
        everyone = roles.pop(str(guild_id), None)
        if not roles:
            return "custom" if everyone is None else "everyone" if everyone else "admins"
        if everyone is False and all(roles.values()) and set(roles) == set(ladder[:len(roles)]):
            return ladder[len(roles) - 1]
        return "custom"

    def rows_for(level, rows, guild_id, ladder):
        kept = [{"id": str(r["id"]), "type": int(r["type"]), "permission": bool(r["permission"])}
                for r in rows if int(r["type"]) != 1]
        allow = lambda role, value: {"id": str(role), "type": 1, "permission": value}
        if level == "default":
            roles = []
        elif level in ("everyone", "admins"):
            roles = [allow(guild_id, level == "everyone")]
        elif level in ladder:
            roles = [allow(guild_id, False)] + [allow(r, True) for r in ladder[:ladder.index(level) + 1]]
        else:
            raise error_class("That role isn't in the role hierarchy.", 400)
        if len(kept) + len(roles) > 100:
            raise error_class("Discord allows at most 100 overrides per command.", 400)
        return roles + kept

    def load_state(guild_id):
        async def load():
            bot = require_bot()
            commands = await bot.tree.fetch_commands()
            entries = await bot.http.get_guild_application_command_permissions(bot.application_id, int(guild_id))
            guild = bot.get_guild(int(guild_id))
            if guild is None:
                raise error_class("The bot isn't in that server.", 404)
            roles = sorted((r for r in guild.roles if r.id != guild.id and not r.managed),
                           key=lambda r: r.position, reverse=True)
            return (sorted((c for c in commands if c.type.value == 1), key=lambda c: c.name),
                    {str(e["id"]): e["permissions"] for e in entries},
                    [{"id": str(r.id), "name": r.name} for r in roles], str(bot.application_id))

        commands, overrides, roles, app_id = run_discord(load())
        existing = {r["id"] for r in roles}
        ladder = [r for r in read_ladders().get(str(guild_id), []) if r in existing]
        return commands, overrides, roles, ladder, app_id

    def put_rows(guild_id, command_id, rows):
        if not token():
            raise error_class("Connect Discord first.", 401)
        call("PUT", f"/applications/{require_bot().application_id}/guilds/{int(guild_id)}/commands/{command_id}/permissions",
             {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"},
             json.dumps({"permissions": rows}).encode())

    @app.get("/api/discord-permissions")
    def discord_permissions():
        guild_id = str(selected_guild_id())
        commands, overrides, roles, ladder, app_id = load_state(guild_id)
        return jsonify({
            "commands": [{"id": str(c.id), "name": c.name,
                          "default": c.default_member_permissions.value if c.default_member_permissions else None,
                          "level": level_of(overrides.get(str(c.id), []), guild_id, ladder)} for c in commands],
            "app_wide": bool(overrides.get(app_id)), "roles": roles, "ladder": ladder, "guild_id": guild_id,
            "connected": bool(token()), "configured": bool(client_secret()), "redirect_uri": redirect_uri()})

    @app.put("/api/discord-permissions/<int:command_id>")
    def save_discord_permissions(command_id):
        payload = request.get_json(silent=True) or {}
        guild_id = str(selected_guild_id(payload))
        _, overrides, _, ladder, _ = load_state(guild_id)
        level = str(payload.get("level", ""))
        put_rows(guild_id, command_id, rows_for(level, overrides.get(str(command_id), []), guild_id, ladder))
        audit("discord_permissions.update", f"command={command_id} level={level}")
        return jsonify({"saved": True})

    @app.put("/api/role-hierarchy")
    def save_role_hierarchy():
        payload = request.get_json(silent=True) or {}
        guild_id = str(selected_guild_id(payload))
        commands, overrides, roles, old, _ = load_state(guild_id)
        new = payload.get("ladder")
        existing = {r["id"] for r in roles}
        if (not isinstance(new, list) or len(new) > 90 or any(not isinstance(r, str) or r not in existing for r in new)
                or len(set(new)) != len(new)):
            raise error_class("The hierarchy must be a list of up to 90 different roles.", 400)
        affected = []
        for command in commands:
            rows = overrides.get(str(command.id), [])
            level = level_of(rows, guild_id, old)
            if level not in old:
                continue
            if level not in new:
                raise error_class(f"/{command.name} is set to a role you removed. Change that command first.", 409)
            updated = rows_for(level, rows, guild_id, new)
            if level_of(rows, guild_id, new) != level:
                affected.append((command, updated))
        if affected and not token():
            raise error_class("Connect Discord first, so existing commands can be updated.", 401)
        write_ladder(guild_id, new)
        failed = []
        for command, rows in affected:
            try:
                put_rows(guild_id, command.id, rows)
            except error_class as exc:
                failed.append(f"/{command.name} ({exc})")
        audit("role_hierarchy.update", f"roles={len(new)} commands={len(affected)} failed={len(failed)}")
        return jsonify({"updated": len(affected) - len(failed), "failed": failed})
