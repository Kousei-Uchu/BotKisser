from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import discord

LEVELS = ["Public", "Helper", "Mod", "Admin", "Aspen Only", "Hidden"]
DEFAULT_LEVEL = "Public"
ASPEN_DEFAULT_IDS = {"887499302744772688"}


def _load_config(path: str | Path = "config.json") -> dict[str, Any]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_command_level(command_name: str, config: dict[str, Any] | None = None) -> str:
    config = config or _load_config()
    perms = config.get("command_permissions", {})
    level = perms.get(command_name)
    if isinstance(level, dict):
        level = level.get("level")
    if level in LEVELS:
        return level
    return DEFAULT_LEVEL


def set_command_level(command_name: str, level: str, path: str | Path = "config.json") -> dict[str, Any]:
    if level not in LEVELS:
        raise ValueError(f"Invalid level: {level}")
    p = Path(path)
    config = _load_config(p)
    perms = config.setdefault("command_permissions", {})
    if level == DEFAULT_LEVEL:
        perms.pop(command_name, None)
    else:
        perms[command_name] = level
    p.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return config


def _ids(config: dict[str, Any], key: str) -> set[str]:
    vals = (((config.get("permissions") or {}).get(key)) or [])
    if isinstance(vals, (str, int)):
        vals = [vals]
    return {str(v) for v in vals}


def is_allowed(interaction: discord.Interaction, command_name: str, config: dict[str, Any] | None = None) -> tuple[bool, str]:
    config = config or _load_config()
    level = get_command_level(command_name, config)
    if level == "Public":
        return True, ""
    if level == "Hidden":
        return False, "This command is disabled."
    user = interaction.user
    if not isinstance(user, discord.Member):
        # DMs/user installs: only public/aspen by id
        if level == "Aspen Only":
            return (str(user.id) in (_ids(config, "aspen_user_ids") or ASPEN_DEFAULT_IDS)), "This command is restricted."
        return False, "This command is not available here."

    aspen_ids = _ids(config, "aspen_user_ids") or ASPEN_DEFAULT_IDS
    admin_roles = _ids(config, "admin_role_ids")
    mod_roles = _ids(config, "mod_role_ids")
    helper_roles = _ids(config, "helper_role_ids")
    user_roles = {str(r.id) for r in user.roles}

    is_aspen = str(user.id) in aspen_ids
    is_admin = user.guild_permissions.administrator or bool(user_roles & admin_roles)
    is_mod = is_admin or user.guild_permissions.manage_guild or user.guild_permissions.manage_messages or bool(user_roles & mod_roles)
    is_helper = is_mod or bool(user_roles & helper_roles)

    ok = {
        "Aspen Only": is_aspen,
        "Admin": is_admin,
        "Mod": is_mod,
        "Helper": is_helper,
    }.get(level, False)
    if ok:
        return True, ""
    return False, f"This command is restricted ({level})."
