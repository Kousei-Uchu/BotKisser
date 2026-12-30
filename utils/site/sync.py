"""Sync live Discord/config data into site/content/generated.json."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SITE_JSON = ROOT / "site" / "content" / "site.json"
GENERATED_JSON = ROOT / "site" / "content" / "generated.json"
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

    generated["generatedAt"] = datetime.now(timezone.utc).isoformat()
    _write_json(GENERATED_JSON, generated)
    return generated
