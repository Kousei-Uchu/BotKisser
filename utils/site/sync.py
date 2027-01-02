"""Sync live Discord/config data into site/content/generated.json."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SITE_JSON = ROOT / "site" / "content" / "site.json"
GENERATED_JSON = ROOT / "site" / "content" / "generated.json"
# kept apart from generated.json so it is only ever read on the server, behind the wiki's access checks
WIKI_JSON = ROOT / "site" / "content" / "wiki-live.json"
MEMBER_ROLE_ID = int(os.environ.get("DEN_MEMBER_ROLE_ID") or "1388159784221413472")
CONFIG_JSON = ROOT / "config.json"


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _member_count_display(count: int | None, round_to: int = 25) -> str | None:
    if not count:
        return None
    step = max(1, int(round_to))
    return f"{(int(count) // step) * step}+"


def sync_site(bot: Any = None, *, guild_id: str | None = None) -> dict[str, Any]:
    content = _read_json(SITE_JSON, {})
    generated = _read_json(GENERATED_JSON, {})
    if not isinstance(content, dict):
        content = {}
    if not isinstance(generated, dict):
        generated = {}

    gid = str(guild_id or (content.get("server") or {}).get("guildId") or "").strip()
    guild = bot.get_guild(int(gid)) if bot and gid else None

    server = generated.get("server") if isinstance(generated.get("server"), dict) else {}
    server["guildId"] = gid or server.get("guildId")
    server["name"] = getattr(guild, "name", None) or (content.get("server") or {}).get("name") or server.get("name") or "The Den"
    if guild is not None and getattr(guild, "icon", None):
        try:
            server["iconUrl"] = str(guild.icon.replace(size=256, format="png"))
        except Exception:
            server["iconUrl"] = str(guild.icon.url)
    member_count = getattr(guild, "member_count", None) or getattr(guild, "approximate_member_count", None)
    if member_count:
        server["memberCount"] = int(member_count)
        round_to = ((content.get("hero") or {}).get("memberCount") or {}).get("roundTo", 25)
        server["memberCountDisplay"] = _member_count_display(int(member_count), round_to) or server.get("memberCountDisplay")
    generated["server"] = server
    generated["theme"] = content.get("theme") or generated.get("theme") or {"mode": "adaptive", "accentHue": 97}

    # Rules + command permissions from config
    cfg = _read_json(CONFIG_JSON, {})
    if not isinstance(cfg, dict):
        cfg = {}
    if (content.get("rules") or {}).get("mode", "config"):
        mr = cfg.get("moderation_rules") if isinstance(cfg.get("moderation_rules"), dict) else {}
        rules = []
        for r in mr.get("rules", []) if isinstance(mr, dict) else []:
            if isinstance(r, dict) and (r.get("title") or r.get("description")):
                rules.append({"title": str(r.get("title") or "").strip(), "description": str(r.get("description") or "").strip()})
        if rules:
            generated["rules"] = rules
    _sync_wiki(cfg, guild)
    perms = cfg.get("command_permissions")
    if isinstance(perms, dict):
        # keep a simple string map for the site/wiki
        generated["commandPermissions"] = {str(k): str(v) for k, v in perms.items() if isinstance(k, str) and isinstance(v, (str, int, float, bool))}
    # small public-safe bot info
    generated["bot"] = {
        "name": "Botkisser",
        "prefixConfigured": bool(cfg.get("prefix")),
    }

    # Testimonials from cached users
    items = ((content.get("testimonials") or {}).get("items") or [])
    # names and avatars found last time, so a sync without the bot (the deploy step) doesn't lose them
    known = {t.get("userId"): t for t in generated.get("testimonials") or [] if isinstance(t, dict) and t.get("userId")}
    resolved = []
    for item in items:
        if not isinstance(item, dict):
            continue
        entry = {k: str(item.get(k) or "").strip() for k in ("userId", "name", "memberSince", "quote", "image")}
        for key in ("name", "image"):
            entry[key] = known.get(entry["userId"], {}).get(key) or entry[key]
        if bot and entry["userId"].isdigit():
            uid = int(entry["userId"])
            user = guild.get_member(uid) if guild else None
            user = user or bot.get_user(uid)
            if user is not None:
                entry["name"] = getattr(user, "display_name", None) or getattr(user, "global_name", None) or getattr(user, "name", None) or entry["name"]
                avatar = getattr(user, "display_avatar", None) or getattr(user, "avatar", None)
                if avatar:
                    try:
                        entry["image"] = str(avatar.replace(size=256))
                    except Exception:
                        entry["image"] = str(getattr(avatar, "url", entry["image"]))
        resolved.append(entry)
    if resolved:
        generated["testimonials"] = resolved

    # Staff list (baked so the site doesn't need a bot token at runtime)
    try:
        staff = _sync_staff(bot=bot, guild_id=gid)
        if staff:
            generated["staff"] = staff
    except Exception:
        pass

    generated["generatedAt"] = datetime.now(timezone.utc).isoformat()
    _write_json(GENERATED_JSON, generated)
    return generated


def _sync_wiki(cfg: dict[str, Any], guild: Any) -> None:
    """Enforcement tiers and the channels members can see, for the wiki."""
    live = _read_json(WIKI_JSON, {})
    mr = cfg.get("moderation_rules")
    tiers = []
    for r in (mr.get("rules") or []) if isinstance(mr, dict) else []:
        if not isinstance(r, dict):
            continue
        enforcement = r.get("enforcement") if isinstance(r.get("enforcement"), dict) else {}
        tiers.append({
            "title": str(r.get("title") or "").strip(),
            "description": str(r.get("description") or "").strip(),
            "mode": str(enforcement.get("mode") or "single").lower(),
            **{k: enforcement.get(k) for k in ("action", "mild", "moderate", "high")},
        })
    if tiers:
        live["ruleEnforcement"] = tiers
    role = guild.get_role(MEMBER_ROLE_ID) if guild is not None else None
    if role is not None:  # without the bot or the role, keep the last list
        channels = []
        for category, found in guild.by_category():
            seen = [
                {"name": c.name, "topic": getattr(c, "topic", None) or "", "voice": str(c.type) in ("voice", "stage_voice")}
                for c in found if c.permissions_for(role).view_channel
            ]
            if seen:
                channels.append({"category": category.name if category else "Other", "channels": seen})
        live["channels"] = channels
    _write_json(WIKI_JSON, live)


def _staff_roles_config() -> list[dict[str, str]] | None:
    # local dashboard-managed config
    data = _read_json(ROOT / "data" / "staff_roles.json", None)
    if isinstance(data, dict) and isinstance(data.get("roles"), list):
        roles = [{"id": str(r.get("id","")).strip(), "label": str(r.get("label","")).strip()} for r in data["roles"] if isinstance(r, dict)]
        roles = [r for r in roles if r["id"] and r["label"]]
        if roles:
            return roles
    # env
    raw = os.environ.get("STAFF_ROLE_MAP") or os.environ.get("SITE_STAFF_ROLES")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                roles = [{"id": str(r.get("id","")).strip(), "label": str(r.get("label","")).strip()} for r in parsed if isinstance(r, dict)]
                roles = [r for r in roles if r["id"] and r["label"]]
                if roles:
                    return roles
        except Exception:
            pass
    return None


def _sync_staff(*, bot: Any = None, guild_id: str = "") -> list[dict[str, Any]]:
    import os, re, urllib.request
    gid = str(guild_id or os.environ.get("DISCORD_GUILD_ID") or "1071601574616498248").strip()
    token = os.environ.get("DISCORD_TOKEN") or os.environ.get("BOT_TOKEN")
    if not gid or not token:
        return []

    def dget(path: str):
        req = urllib.request.Request(f"https://discord.com/api/v10{path}", headers={"Authorization": f"Bot {token}", "User-Agent": "Botkisser (https://theden.rens.place, 1.0)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())

    # members
    members = []
    after = "0"
    for _ in range(10):
        batch = dget(f"/guilds/{gid}/members?limit=1000&after={after}")
        if not isinstance(batch, list) or not batch:
            break
        members.extend(batch)
        if len(batch) < 1000:
            break
        after = str(batch[-1]["user"]["id"])

    explicit = _staff_roles_config()
    if explicit:
        role_config = explicit
    else:
        roles = dget(f"/guilds/{gid}/roles")
        name_priority = [
            (re.compile(r"\borganis(er|or)\b", re.I), "Organiser"),
            (re.compile(r"\badministrator\b", re.I), "Administrator"),
            (re.compile(r"\badmin\b", re.I), "Administrator"),
            (re.compile(r"\bassistant\s+mod(erator)?\b", re.I), "Assistant Moderator"),
            (re.compile(r"\bmod(erator)?\b", re.I), "Moderator"),
            (re.compile(r"\bhelper\b", re.I), "Helper"),
        ]
        matched = []
        for role in (roles if isinstance(roles, list) else []):
            name = str(role.get("name") or "")
            for pri, (pat, label) in enumerate(name_priority):
                if pat.search(name):
                    matched.append({"id": str(role.get("id")), "label": label, "priority": pri, "position": int(role.get("position") or 0)})
                    break
        matched.sort(key=lambda m: (m["priority"], -m["position"]))
        seen = set(); role_config = []
        for m in matched:
            if m["id"] in seen: continue
            seen.add(m["id"]); role_config.append({"id": m["id"], "label": m["label"]})

    if not role_config:
        return []
    order_of = {r["id"]: i for i, r in enumerate(role_config)}
    label_of = {r["id"]: r["label"] for r in role_config}
    staff = []
    for m in members:
        user = m.get("user") or {}
        if user.get("bot"):
            continue
        best = None
        for rid in (m.get("roles") or []):
            rid = str(rid)
            if rid in order_of and (best is None or order_of[rid] < best["order"]):
                best = {"id": rid, "order": order_of[rid]}
        if not best:
            continue
        uid = str(user.get("id") or "")
        avatar = m.get("avatar")
        user_avatar = user.get("avatar")
        if avatar:
            avatar_url = f"https://cdn.discordapp.com/guilds/{gid}/users/{uid}/avatars/{avatar}.webp?size=256"
        elif user_avatar:
            avatar_url = f"https://cdn.discordapp.com/avatars/{uid}/{user_avatar}.webp?size=256"
        else:
            avatar_url = None
        staff.append({
            "id": uid,
            "name": m.get("nick") or user.get("global_name") or user.get("username") or uid,
            "username": user.get("username") or uid,
            "avatar": avatar_url,
            "role": label_of.get(best["id"], "Staff"),
            "roleId": best["id"],
            "order": best["order"],
        })
    staff.sort(key=lambda s: (s["order"], s["name"].lower()))
    return staff
