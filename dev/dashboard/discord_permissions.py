"""Edit Discord's own slash-command permissions (Server Settings > Integrations).

Reading uses the bot. Writing needs a user's OAuth token with the
applications.commands.permissions.update scope; bot tokens are refused.
Tokens are kept in memory only, so reconnect after a restart.
"""
from __future__ import annotations

import base64
import functools
import hmac
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import discord
from discord import app_commands
from flask import jsonify, redirect, request, session, url_for

API = "https://discord.com/api/v10"
SCOPE = "applications.commands.permissions.update"

# Commands that can also manage the matching Discord role permission.
LINKS = {"ban": "ban_members", "unban": "ban_members", "softban": "ban_members", "kick": "kick_members",
         "mute": "moderate_members", "unmute": "moderate_members", "purge": "manage_messages",
         "clean": "manage_messages", "channel": "manage_channels", "lockdown": "manage_channels",
         "temprole": "manage_roles", "reactionrole": "manage_roles", "voice": "deafen_members"}


def register(app, run_discord, require_bot, selected_guild_id, error_class, audit, data_path):
    ladder_file = Path(data_path) / "role_hierarchy.json"
    tokens: dict[str, tuple[str, float]] = {}

    def call(method, path, headers, body, attempts=3):
        req = urllib.request.Request(API + path, data=body, method=method, headers={
            "User-Agent": "DiscordBot (https://github.com/Kousei-Uchu/Botkisser, 1.0)", **headers})
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                detail = json.load(exc)
                wait = float(detail.get("retry_after", 0))
                if exc.code == 429 and attempts > 1 and wait <= 10:
                    time.sleep(wait)
                    return call(method, path, headers, body, attempts - 1)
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

    lock = threading.Lock()

    def read_all():
        try:
            return json.loads(ladder_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise error_class("Couldn't read data/role_hierarchy.json.", 500) from exc

    def read_config(guild_id, existing):
        saved = read_all().get(str(guild_id), {})
        if isinstance(saved, list):  # the first version stored only the ladder
            saved = {"ladder": saved}
        keep = lambda ids: [r for r in ids if r in existing]
        return {"ladder": keep(saved.get("ladder", [])), "always": keep(saved.get("always", [])),
                "levels": {n: v for n, v in saved.get("levels", {}).items() if v == "everyone" or v in existing},
                "extras": {n: keep(v) for n, v in saved.get("extras", {}).items()},
                "linked": [n for n in saved.get("linked", []) if n in LINKS],
                "retry": saved.get("retry", [])}  # commands Discord hasn't accepted yet

    def write_config(guild_id, config):
        with lock:
            everything = {**read_all(), str(guild_id): config}
            ladder_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = ladder_file.with_suffix(".tmp")
            temporary.write_text(json.dumps(everything, indent=2), encoding="utf-8")
            temporary.replace(ladder_file)

    def level_for(config, name):
        level = config["levels"].get(name)
        if level == "everyone" or level in config["ladder"]:
            return level
        return config["ladder"][0] if config["ladder"] else None

    def holders(config, name):
        ladder, level = config["ladder"], level_for(config, name)
        ranked = ladder[:ladder.index(level) + 1] if level in ladder else []
        return list(dict.fromkeys(ranked + config["always"] + config["extras"].get(name, [])))

    def role_rows(rows):
        return {str(r["id"]): bool(r["permission"]) for r in rows if int(r["type"]) == 1}

    def desired(config, name, guild_id):
        level = level_for(config, name)
        if level is None:
            return None
        if level == "everyone":
            return {str(guild_id): True}
        return {str(guild_id): False, **{r: True for r in holders(config, name)}}

    def state_of(config, name, rows, guild_id):
        current, wanted = role_rows(rows), desired(config, name, guild_id)
        if wanted is None:
            return "unmanaged"
        return "synced" if current == wanted else "pending" if not current else "differs"

    def rows_for(config, name, rows, guild_id):
        kept = [{"id": str(r["id"]), "type": int(r["type"]), "permission": bool(r["permission"])}
                for r in rows if int(r["type"]) != 1]
        roles = [{"id": r, "type": 1, "permission": p} for r, p in desired(config, name, guild_id).items()]
        if len(kept) + len(roles) > 100:
            raise error_class(f"/{name} would need more than Discord's limit of 100 overrides.", 400)
        return roles + kept

    def adopt(config, commands, overrides, guild_id):
        """Remember choices made before levels were stored, or made directly in Discord."""
        for command in commands:
            current = role_rows(overrides.get(str(command.id), []))
            if command.name in config["levels"] or not current:
                continue
            for level in ["everyone", *config["ladder"][1:]]:
                trial = {**config, "levels": {command.name: level}}
                if desired(trial, command.name, guild_id) == current:
                    config["levels"][command.name] = level
                    break

    def subcommands(node, prefix):
        found = []
        for option in getattr(node, "options", []):
            if isinstance(option, app_commands.AppCommandGroup):
                name = f"{prefix} {option.name}"
                found += subcommands(option, name) or [{"name": name, "description": option.description}]
        return found

    def load_state(guild_id):
        async def load():
            bot = require_bot()
            commands = await bot.tree.fetch_commands()
            entries = await bot.http.get_guild_application_command_permissions(bot.application_id, int(guild_id))
            guild = bot.get_guild(int(guild_id))
            if guild is None:
                raise error_class("The bot isn't in that server.", 404)
            top = guild.me.top_role.position
            roles = [{"id": str(r.id), "name": r.name, "position": r.position, "value": r.permissions.value,
                      "everyone": r.id == guild.id, "managed": r.managed,
                      "editable": not r.managed and r.position < top and not r.permissions.administrator}
                     for r in sorted(guild.roles, key=lambda r: r.position, reverse=True)]
            return (sorted((c for c in commands if c.type.value == 1), key=lambda c: c.name),
                    {str(e["id"]): e["permissions"] for e in entries}, roles, guild.me.guild_permissions.value)

        commands, overrides, roles, bot_perms = run_discord(load())
        config = read_config(guild_id, {r["id"] for r in roles if not r["everyone"] and not r["managed"]})
        adopt(config, commands, overrides, guild_id)
        return {"guild_id": guild_id, "commands": commands, "overrides": overrides, "roles": roles,
                "bot": discord.Permissions(bot_perms), "config": config}

    def need_token():
        if not token():
            raise error_class("Connect Discord first.", 401)

    def put_rows(guild_id, command_id, rows):
        need_token()
        call("PUT", f"/applications/{require_bot().application_id}/guilds/{int(guild_id)}/commands/{command_id}/permissions",
             {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"},
             json.dumps({"permissions": rows}).encode())

    def apply_config(state, new):
        """Save new settings and update commands, leaving ones edited by hand alone."""
        guild_id, old = state["guild_id"], state["config"]
        todo = []
        for command in state["commands"]:
            rows = state["overrides"].get(str(command.id), [])
            explicit = (new["levels"].get(command.name) != old["levels"].get(command.name)
                        or new["extras"].get(command.name, []) != old["extras"].get(command.name, []))
            before = state_of(old, command.name, rows, guild_id)
            retry = command.name in old["retry"]
            if desired(new, command.name, guild_id) is None or not (explicit or retry or before in ("synced", "pending", "unmanaged")):
                continue
            if before == "unmanaged" and role_rows(rows) and not (explicit or retry):
                continue
            if role_rows(rows) != desired(new, command.name, guild_id):
                todo.append((command, rows_for(new, command.name, rows, guild_id)))
        if todo:
            need_token()
        # Record what's outstanding first, so anything that fails or is never tried gets retried
        new["retry"] = [command.name for command, _ in todo]
        write_config(guild_id, new)
        failed, done = [], 0
        for command, rows in todo:
            try:
                put_rows(guild_id, command.id, rows)
                new["retry"].remove(command.name)
                done += 1
            except error_class as exc:
                failed.append(f"/{command.name} ({exc})")
                if len(failed) >= 3:
                    break
        write_config(guild_id, new)
        if len(todo) > done + len(failed):
            failed.append(f"{len(todo) - done - len(failed)} more not tried")
        audit("discord_permissions.apply", f"commands={len(todo)} updated={done}")
        return {"updated": done, "failed": failed}

    # ---- Discord role permissions ----
    def change(role, perm, grant):
        return {"role_id": role["id"], "role": role["name"], "permission": perm, "grant": grant}

    def blocked_reason(state, role, perm, grant):
        if not role["editable"]:
            return "is above my highest role, managed, or an administrator"
        if not state["bot"].manage_roles:
            return "can't be edited: I lack Manage Roles"
        if not getattr(state["bot"], perm):
            return f"can't be changed: I don't have {perm} myself"
        if role["everyone"] and grant:
            return "is @everyone, which is never granted moderation permissions here"
        return ""

    def diff_roles(state, wanted):
        """wanted: [(role, permission, should_have)] -> (changes, skipped)"""
        changes, skipped = [], []
        for role, perm, grant in wanted:
            if bool(getattr(discord.Permissions(role["value"]), perm)) == grant or perm == "administrator":
                continue
            reason = blocked_reason(state, role, perm, grant)
            if reason:
                skipped.append(f"@{role['name'].lstrip('@')} {reason}")
            else:
                changes.append(change(role, perm, grant))
        return changes, list(dict.fromkeys(skipped))

    def linked_plan(state):
        config, wanted, warnings = state["config"], {}, []
        for name in config["linked"]:
            level = level_for(config, name)
            if level is None:
                continue
            entry = wanted.setdefault(LINKS[name], set())
            if level == "everyone":
                warnings.append(f"/{name} is set to Everyone, so {LINKS[name]} is left alone.")
                wanted[LINKS[name]] = None
            elif entry is not None:
                entry.update(holders(config, name))
        triples = [(role, perm, role["id"] in ids) for perm, ids in wanted.items() if ids is not None
                   for role in state["roles"] if not (role["managed"] or discord.Permissions(role["value"]).administrator)]
        changes, skipped = diff_roles(state, triples)
        return changes, warnings + skipped

    def edit_roles(guild_id, changes):
        need_token()
        by_role = {}
        for item in changes:
            by_role.setdefault(item["role_id"], {})[item["permission"]] = item["grant"]
        failed = []
        for role_id, edits in by_role.items():
            async def edit(role_id=role_id, edits=edits):
                guild = require_bot().get_guild(int(guild_id))
                role = guild.get_role(int(role_id))
                permissions = discord.Permissions(role.permissions.value)
                permissions.update(**edits)
                await role.edit(permissions=permissions, reason="Dashboard command permissions")
            try:
                run_discord(edit())
            except Exception as exc:
                failed.append(f"{role_id}: {type(exc).__name__}")
        audit("role_permissions.apply", f"roles={len(by_role)} failed={len(failed)}")
        return failed

    # ---- routes ----
    changing = threading.Lock()

    def one_at_a_time(view):
        @functools.wraps(view)
        def wrapper(*args, **kwargs):
            with changing:
                return view(*args, **kwargs)
        return wrapper

    def body():
        payload = request.get_json(silent=True) or {}
        return payload, str(selected_guild_id(payload))

    def assignable(state):
        return {r["id"] for r in state["roles"] if not r["everyone"] and not r["managed"]}

    def check_roles(state, ids):
        if not isinstance(ids, list) or len(ids) > 90 or any(not isinstance(i, str) or i not in assignable(state) for i in ids):
            raise error_class("Pick up to 90 roles from this server.", 400)
        return list(dict.fromkeys(ids))

    def find_command(state, name):
        if name not in {c.name for c in state["commands"]}:
            raise error_class(f"There's no command called /{name}.", 400)

    def copy_config(state):
        return json.loads(json.dumps(state["config"]))

    @app.get("/api/discord-permissions")
    def discord_permissions():
        state = load_state(str(selected_guild_id()))
        config, gid = state["config"], state["guild_id"]
        return jsonify({
            "commands": [{"id": str(c.id), "name": c.name, "subcommands": [s["name"] for s in subcommands(c, c.name)],
                          "level": level_for(config, c.name), "extras": config["extras"].get(c.name, []),
                          "state": state_of(config, c.name, state["overrides"].get(str(c.id), []), gid),
                          "permission": LINKS.get(c.name), "linked": c.name in config["linked"]} for c in state["commands"]],
            "roles": [{"id": r["id"], "name": r["name"]} for r in state["roles"] if r["id"] in assignable(state)],
            "ladder": config["ladder"], "always": config["always"], "guild_id": gid,
            "connected": bool(token()), "configured": bool(client_secret()), "redirect_uri": redirect_uri()})

    @app.put("/api/discord-permissions/<int:command_id>")
    @one_at_a_time
    def save_discord_permissions(command_id):
        payload, guild_id = body()
        state = load_state(guild_id)
        command = next((c for c in state["commands"] if str(c.id) == str(command_id)), None)
        if command is None:
            raise error_class("That command no longer exists.", 404)
        need_token()
        new = copy_config(state)
        level = payload.get("level")
        if level != "everyone" and level not in new["ladder"]:
            raise error_class("Pick a role from the hierarchy, or Everyone.", 400)
        new["levels"].pop(command.name, None)
        if level != (new["ladder"] or [None])[0]:
            new["levels"][command.name] = level
        new["extras"][command.name] = check_roles(state, payload.get("extras", []))
        new["linked"] = [n for n in new["linked"] if n != command.name]
        if payload.get("linked") and command.name in LINKS:
            new["linked"].append(command.name)
        rows = state["overrides"].get(str(command_id), [])
        put_rows(guild_id, command_id, rows_for(new, command.name, rows, guild_id))
        new["retry"] = [n for n in new["retry"] if n != command.name]
        write_config(guild_id, new)
        audit("discord_permissions.update", f"command={command.name}")
        return jsonify({"saved": True})

    @app.post("/api/discord-permissions/apply-defaults")
    @one_at_a_time
    def apply_default_permissions():
        _, guild_id = body()
        state = load_state(guild_id)
        if not state["config"]["ladder"]:
            raise error_class("Set up the role hierarchy first.", 400)
        return jsonify(apply_config(state, copy_config(state)))

    @app.put("/api/role-hierarchy")
    @one_at_a_time
    def save_role_hierarchy():
        payload, guild_id = body()
        state = load_state(guild_id)
        new = copy_config(state)
        new["ladder"] = check_roles(state, payload.get("ladder"))
        new["always"] = check_roles(state, payload.get("always", []))
        for command in state["commands"]:
            level = new["levels"].get(command.name)
            if level and level != "everyone" and level not in new["ladder"]:
                raise error_class(f"/{command.name} is set to a role you removed. Change that command first.", 409)
        return jsonify(apply_config(state, new))

    @app.post("/api/role-permissions")
    def role_permissions():
        payload, guild_id = body()
        state = load_state(guild_id)
        changes, notes = linked_plan(state)
        if "apply" not in payload:
            return jsonify({"changes": changes, "notes": notes})
        if payload["apply"] != changes:
            raise error_class("Roles changed since the preview. Try again.", 409)
        return jsonify({"changes": changes, "notes": notes, "failed": edit_roles(guild_id, changes)})

    @app.get("/api/permissions/export")
    def export_permissions():
        state = load_state(str(selected_guild_id()))
        config = state["config"]
        names = {r["id"]: r["name"] for r in state["roles"]}
        ref = lambda i: {"id": i, "name": names.get(i, "")}
        commands = {}
        for c in state["commands"]:
            level = config["levels"].get(c.name)
            commands[c.name] = {
                "description": c.description, "subcommands": subcommands(c, c.name),
                "level": "everyone" if level == "everyone" else ref(level) if level else "default",
                "extra_roles": [ref(i) for i in config["extras"].get(c.name, [])],
                "discord_permission": LINKS.get(c.name), "link_discord_permission": c.name in config["linked"]}
        document = {
            "version": 1, "guild_id": state["guild_id"],
            "hierarchy": [ref(i) for i in config["ladder"]], "always_allowed": [ref(i) for i in config["always"]],
            "commands": commands,
            "roles": [{"id": r["id"], "name": r["name"], "editable": r["editable"],
                       "permissions": sorted(n for n, on in discord.Permissions(r["value"]) if on)} for r in state["roles"]]}
        response = jsonify(document)
        response.headers["Content-Disposition"] = 'attachment; filename="botkisser-permissions.json"'
        return response

    @app.post("/api/permissions/import")
    @one_at_a_time
    def import_permissions():
        payload, guild_id = body()
        document, sections = payload.get("document"), set(payload.get("sections") or [])
        if not isinstance(document, dict) or document.get("version") != 1:
            raise error_class("That isn't a version 1 permissions export.", 400)
        if str(document.get("guild_id")) != guild_id:
            raise error_class("That file is from a different server.", 400)
        state = load_state(guild_id)
        old, new = state["config"], copy_config(state)
        names = {r["id"]: r["name"] for r in state["roles"]}

        def resolve(value):
            role_id, name = (value.get("id"), value.get("name")) if isinstance(value, dict) else (value, value)
            if str(role_id) in names:
                return str(role_id)
            matches = [i for i, n in names.items() if n == name]
            if len(matches) != 1:
                raise error_class(f"Couldn't match the role {name or role_id!r} to exactly one role.", 400)
            return matches[0]

        def role_list(values):
            return check_roles(state, [resolve(v) for v in values])

        try:
            if "hierarchy" in sections:
                if "hierarchy" in document:
                    new["ladder"] = role_list(document["hierarchy"])
                if "always_allowed" in document:
                    new["always"] = role_list(document["always_allowed"])
            if "commands" in sections:
                for name, entry in document.get("commands", {}).items():
                    find_command(state, name)
                    if "level" in entry:
                        new["levels"].pop(name, None)
                        if entry["level"] == "everyone":
                            new["levels"][name] = "everyone"
                        elif entry["level"] != "default":
                            new["levels"][name] = resolve(entry["level"])
                    if "extra_roles" in entry:
                        new["extras"][name] = role_list(entry["extra_roles"])
                    if "link_discord_permission" in entry:
                        new["linked"] = [n for n in new["linked"] if n != name]
                        if entry["link_discord_permission"] and name in LINKS:
                            new["linked"].append(name)
            for name, level in new["levels"].items():
                if level != "everyone" and level not in new["ladder"]:
                    raise error_class(f"/{name} uses a role that isn't in the hierarchy.", 400)
            triples = []
            if "roles" in sections:
                by_id = {r["id"]: r for r in state["roles"]}
                for entry in document.get("roles", []):
                    if "permissions" not in entry:
                        continue
                    role, wanted = by_id[resolve(entry)], set(entry["permissions"])
                    unknown = wanted - set(discord.Permissions.VALID_FLAGS)
                    if unknown:
                        raise error_class(f"Unknown permission: {', '.join(sorted(unknown))}", 400)
                    have = {n for n, on in discord.Permissions(role["value"]) if on}
                    triples += [(role, perm, perm in wanted) for perm in sorted(have ^ wanted)]
        except (AttributeError, TypeError, KeyError) as exc:
            raise error_class("The file has an entry in the wrong shape.", 400) from exc

        changes, notes = diff_roles(state, triples)
        show = lambda i: "everyone" if i == "everyone" else f"@{names.get(i, i)}"
        plan = []
        if new["ladder"] != old["ladder"]:
            plan.append("Hierarchy: " + " > ".join(map(show, new["ladder"])))
        if new["always"] != old["always"]:
            plan.append("Always allowed: " + (", ".join(map(show, new["always"])) or "nobody"))
        for c in state["commands"]:
            n = c.name
            if level_for(new, n) != level_for(old, n):
                plan.append(f"/{n}: {show(level_for(new, n))}")
            if new["extras"].get(n, []) != old["extras"].get(n, []):
                plan.append(f"/{n} extra roles: " + (", ".join(map(show, new["extras"][n])) or "none"))
            if (n in new["linked"]) != (n in old["linked"]):
                plan.append(f"/{n}: {'link' if n in new['linked'] else 'unlink'} Discord permission")
        plan += [f"@{c['role'].lstrip('@')}: {'+' if c['grant'] else '-'} {c['permission']}" for c in changes]
        if "apply" not in payload:
            return jsonify({"plan": plan, "notes": notes})
        if payload["apply"] != plan:
            raise error_class("Things changed since the preview. Preview again.", 409)
        need_token()
        result = apply_config(state, new)
        result["failed"] += edit_roles(guild_id, changes) if changes else []
        return jsonify({**result, "plan": plan, "notes": notes})
