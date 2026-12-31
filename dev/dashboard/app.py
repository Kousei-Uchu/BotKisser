from __future__ import annotations

import asyncio
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import sqlite3
import subprocess as sp
import sys
import threading
import time
from contextlib import contextmanager
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import discord
from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, session, url_for
from flask.json.provider import DefaultJSONProvider
from werkzeug.serving import make_server

from dev.dashboard import discord_permissions


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GUILD_ID = "1071601574616498248"
SENSITIVE_KEY = re.compile(r"(token|secret|password|credential|api.?key|private.?key|webhook)", re.I)
MAX_CONFIG_BYTES = 256 * 1024
DISCORD_TIMEOUT = 20
logger = logging.getLogger(__name__)


class DashboardError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as file:
            config = json.load(file)
    except FileNotFoundError as exc:
        raise DashboardError("Configuration file was not found.", 404) from exc
    except json.JSONDecodeError as exc:
        raise DashboardError("Configuration file contains invalid JSON.", 409) from exc
    if not isinstance(config, dict):
        raise DashboardError("Configuration root must be a JSON object.", 409)
    return config


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "[hidden]" if SENSITIVE_KEY.search(key) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _reject_new_sensitive(value: Any) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if SENSITIVE_KEY.search(key):
                raise DashboardError(f"Sensitive field '{key}' cannot be added through this editor.")
            _reject_new_sensitive(item)
    elif isinstance(value, list):
        for item in value:
            _reject_new_sensitive(item)


def _contains_sensitive(value: Any) -> bool:
    if isinstance(value, dict):
        return any(SENSITIVE_KEY.search(key) or _contains_sensitive(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_contains_sensitive(item) for item in value)
    return False


def _is_tailscale_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    tailscale_network = (
        ipaddress.ip_network("100.64.0.0/10")
        if isinstance(address, ipaddress.IPv4Address)
        else ipaddress.ip_network("fd7a:115c:a1e0::/48")
    )
    return address in tailscale_network


def _trusted_host(host: str) -> bool:
    """Without a password, refuse public domain names: a website could point one at us (DNS rebinding)."""
    name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    name = name.strip("[]").lower().rstrip(".")
    allowed = {h.strip().lower() for h in os.getenv("DASHBOARD_ALLOWED_HOSTS", "").split(",") if h.strip()}
    if name in allowed or "." not in name or name.endswith(".ts.net"):
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


def _restore_big_ints(original: Any, submitted: Any) -> Any:
    """Turn IDs sent to the browser as text (see _stringify_big_ints) back into numbers."""
    def is_big(value):
        return isinstance(value, str) and value.isdecimal() and int(value) > 2**53 - 1
    if isinstance(submitted, dict):
        original = original if isinstance(original, dict) else {}
        return {key: _restore_big_ints(original.get(key), value) for key, value in submitted.items()}
    if isinstance(submitted, list):
        if isinstance(original, list) and (not original or any(type(item) is int for item in original)):
            return [int(value) if is_big(value) else value for value in submitted]
        original = original if isinstance(original, list) else []
        return [_restore_big_ints(original[i] if i < len(original) else None, value)
                for i, value in enumerate(submitted)]
    return int(submitted) if type(original) is int and is_big(submitted) else submitted


def _restore_sensitive(original: Any, submitted: Any) -> Any:
    if isinstance(original, dict) and isinstance(submitted, dict):
        restored = {}
        for key, value in original.items():
            if SENSITIVE_KEY.search(key):
                submitted_value = submitted.get(key, "[hidden]")
                # "[hidden]" means unchanged; any other explicit value updates the secret.
                if submitted_value == "[hidden]":
                    restored[key] = value
                else:
                    if not isinstance(submitted_value, type(value)) and value is not None:
                        if not (isinstance(value, (int, float)) and isinstance(submitted_value, (int, float))):
                            raise DashboardError(f"Sensitive field '{key}' must keep its existing JSON type.")
                    restored[key] = submitted_value
            elif key in submitted:
                restored[key] = _restore_sensitive(value, submitted[key])
            elif _contains_sensitive(value):
                restored[key] = value
        for key, value in submitted.items():
            if key not in original:
                _reject_new_sensitive({key: value})
                restored[key] = value
        return restored

    if isinstance(original, list) and isinstance(submitted, list):
        if any(_contains_sensitive(item) for item in original) and len(submitted) != len(original):
            raise DashboardError("Lists containing sensitive fields cannot change length.")
        return [
            _restore_sensitive(original[index], value) if index < len(original) else _new_value(value)
            for index, value in enumerate(submitted)
        ]
    if original is not None and type(original) is not type(submitted):
        if not (isinstance(original, (int, float)) and isinstance(submitted, (int, float))):
            raise DashboardError("Configuration values must keep their existing JSON types.")
    return submitted


def _new_value(value: Any) -> Any:
    _reject_new_sensitive(value)
    return value


def _open_readonly(path: Path) -> sqlite3.Connection | None:
    if not path.is_file():
        return None
    connection = sqlite3.connect(
        f"{path.resolve().as_uri()}?mode=ro",
        uri=True,
        timeout=3,
    )
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def _transaction(path: Path, timeout: float = 5) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(path, timeout=timeout)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _stringify_big_ints(value: Any) -> Any:
    """JavaScript rounds integers above 2^53, which corrupts Discord IDs."""
    if isinstance(value, dict):
        return {key: _stringify_big_ints(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_stringify_big_ints(item) for item in value]
    if isinstance(value, int) and abs(value) > 2**53 - 1:
        return str(value)
    return value


class _SafeJSONProvider(DefaultJSONProvider):
    def dumps(self, obj: Any, **kwargs: Any) -> str:
        return super().dumps(_stringify_big_ints(obj), **kwargs)


def _json_rows(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def _validate_id(value: Any, label: str = "ID") -> int:
    text = str(value or "")
    if not text.isdigit() or len(text) > 22:
        raise DashboardError(f"Enter a valid {label}.")
    return int(text)


def _required_text(value: Any, label: str, max_length: int = 500) -> str:
    text = str(value or "").strip()
    if not text:
        raise DashboardError(f"{label} is required.")
    if len(text) > max_length:
        raise DashboardError(f"{label} must be {max_length} characters or fewer.")
    return text


RULE_ACTION_TYPES = {"none", "warn", "timeout", "kick", "ban"}
RULE_SEVERITIES = ("mild", "moderate", "high")


def _normalize_rule_action(value: Any, *, strict: bool = False) -> dict[str, Any]:
    if not isinstance(value, dict):
        value = {}
    action_type = str(value.get("type", "none")).strip().lower() or "none"
    if action_type not in RULE_ACTION_TYPES:
        if strict:
            raise DashboardError(f"Unsupported rule action '{action_type}'.")
        action_type = "none"
    duration = value.get("duration_minutes")
    if duration in ("", None):
        duration = None
    else:
        try:
            duration = int(duration)
        except (TypeError, ValueError) as exc:
            if strict:
                raise DashboardError("Action duration must be a whole number of minutes.") from exc
            duration = None
    if duration is not None and (duration < 1 or duration > 40320):
        if strict:
            raise DashboardError("Action duration must be between 1 and 40320 minutes.")
        duration = max(1, min(40320, duration))
    if action_type != "timeout":
        duration = None
    return {"type": action_type, "duration_minutes": duration}


def _normalize_rule(item: Any, index: int, *, strict: bool = False) -> dict[str, Any]:
    if not isinstance(item, dict):
        if strict:
            raise DashboardError(f"Rule #{index + 1} must be an object.")
        item = {}
    rule_id = str(item.get("id") or "").strip() or f"rule-{index + 1}-{secrets.token_hex(3)}"
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", rule_id):
        if strict:
            raise DashboardError("Rule IDs may contain letters, numbers, dot, underscore, colon, or dash.")
        rule_id = re.sub(r"[^A-Za-z0-9._:-]+", "-", rule_id).strip("-")[:64] or f"rule-{index + 1}"
    title = str(item.get("title") or "").strip()
    description = str(item.get("description") or "").strip()
    if strict:
        title = _required_text(title or f"Rule {index + 1}", "Rule title", 120)
        description = str(item.get("description") or "").strip()
        if len(description) > 1000:
            raise DashboardError("Rule description must be 1000 characters or fewer.")
    else:
        title = title[:120] or f"Rule {index + 1}"
        description = description[:1000]

    enforcement = item.get("enforcement")
    if not isinstance(enforcement, dict):
        # legacy/simple shape fallback
        enforcement = {
            "mode": item.get("mode", "single"),
            "action": item.get("action", {}),
            "mild": (item.get("severities") or {}).get("mild", {}),
            "moderate": (item.get("severities") or {}).get("moderate", {}),
            "high": (item.get("severities") or {}).get("high", {}),
        }
    mode = str(enforcement.get("mode", "single")).strip().lower() or "single"
    if mode not in {"single", "severity"}:
        if strict:
            raise DashboardError("Rule enforcement mode must be 'single' or 'severity'.")
        mode = "single"
    normalized = {
        "id": rule_id,
        "title": title,
        "description": description,
        "enforcement": {
            "mode": mode,
            "action": _normalize_rule_action(enforcement.get("action", {}), strict=strict),
            "mild": _normalize_rule_action(enforcement.get("mild", {}), strict=strict),
            "moderate": _normalize_rule_action(enforcement.get("moderate", {}), strict=strict),
            "high": _normalize_rule_action(enforcement.get("high", {}), strict=strict),
        },
    }
    return normalized

def create_app(
    bot: Any = None,
    *,
    loop: asyncio.AbstractEventLoop | None = None,
    password: str | None = None,
    config_path: str | Path = ROOT / "config.json",
    log_path: str | Path = ROOT / "bot.log",
    data_path: str | Path = ROOT / "data",
    secure_cookie: bool = False,
    tailscale_only: bool = False,
) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / "templates"),
        static_folder=str(Path(__file__).parent / "static"),
    )
    app.json = _SafeJSONProvider(app)
    app.config.update(
        SECRET_KEY=os.getenv("DASHBOARD_SECRET_KEY") or secrets.token_hex(32),
        DASHBOARD_PASSWORD=password if password is not None else os.getenv("DASHBOARD_PASSWORD", ""),
        DASHBOARD_TAILSCALE_ONLY=tailscale_only,
        BOT=bot,
        BOT_LOOP=loop,
        CONFIG_PATH=Path(config_path).resolve(),
        LOG_PATH=Path(log_path).resolve(),
        DATA_PATH=Path(data_path).resolve(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=secure_cookie,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=45),
        MAX_CONTENT_LENGTH=MAX_CONFIG_BYTES,
        STARTED_AT=time.monotonic(),
    )
    config_lock = threading.Lock()
    login_attempts: dict[str, list[float]] = {}

    @app.after_request
    def set_security_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; "
            "img-src 'self' data: https://cdn.discordapp.com https://media.discordapp.net; "
            "connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'"
        )
        if request.endpoint == "debrief_preview_file":
            # A debrief page is a full app with inline scripts. Sandboxing it (no allow-same-origin) makes it run as an
            # opaque origin, so it can never read the dashboard's session or call its API, and it can't make requests at all.
            response.headers["Content-Security-Policy"] = (
                "sandbox allow-scripts allow-popups allow-downloads allow-modals; "
                "default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; media-src 'self' data: blob:; font-src 'self' data:; "
                "connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
            )
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/") or request.endpoint in {"login", "index"}:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.before_request
    def require_authentication():
        if request.endpoint in {"static", "login", "debrief_preview_file", "oauth_callback"}:  # the preview files check their own signed link
            return None
        password = app.config["DASHBOARD_PASSWORD"]
        if not password and not _trusted_host(request.host):
            return "Open the dashboard by its Tailscale address, or add this name to DASHBOARD_ALLOWED_HOSTS.", 403
        if not password and not app.config["DASHBOARD_TAILSCALE_ONLY"]:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Passwordless access requires a Tailscale-only listener."}), 503
            return "Passwordless access requires a Tailscale-only listener.", 503
        if password and not session.get("authenticated"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("login"))
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            expected = session.get("csrf_token", "")
            supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
            if not expected or not supplied or not hmac.compare_digest(expected, supplied):
                abort(403)
        return None

    discord_permissions.register(app, lambda c: _run_discord(c), lambda: _require_bot(),
                                 lambda payload=None: _selected_guild_id(payload), DashboardError,
                                 lambda *a: _audit(*a), data_path)

    @app.errorhandler(DashboardError)
    def handle_dashboard_error(error: DashboardError):
        if request.path.startswith("/api/"):
            return jsonify({"error": str(error)}), error.status
        return str(error), error.status

    @app.errorhandler(sqlite3.Error)
    def handle_database_error(error: sqlite3.Error):
        logger.error("Dashboard database operation failed (%s)", type(error).__name__)
        if request.path.startswith("/api/"):
            return jsonify({"error": "A dashboard database operation failed."}), 503
        return "A dashboard database operation failed.", 503

    @app.get("/login")
    @app.post("/login")
    def login():
        if not app.config["DASHBOARD_PASSWORD"]:
            return redirect(url_for("index"))
        if session.get("authenticated"):
            return redirect(url_for("index"))
        csrf_token = session.setdefault("login_csrf", secrets.token_urlsafe(32))
        error = None
        status = 200
        if request.method == "POST":
            supplied_csrf = request.form.get("csrf_token", "")
            if not supplied_csrf or not hmac.compare_digest(csrf_token, supplied_csrf):
                abort(403)
            remote = request.remote_addr or "unknown"
            now = time.monotonic()
            attempts = [stamp for stamp in login_attempts.get(remote, []) if now - stamp < 300]
            login_attempts[remote] = attempts
            if len(attempts) >= 5:
                error = "Too many failed sign-in attempts. Try again in five minutes."
                status = 429
            elif hmac.compare_digest(request.form.get("password", ""), app.config["DASHBOARD_PASSWORD"]):
                session.clear()
                session.permanent = True
                session["authenticated"] = True
                session["csrf_token"] = secrets.token_urlsafe(32)
                login_attempts.pop(remote, None)
                return redirect(url_for("index"))
            else:
                attempts.append(now)
                login_attempts[remote] = attempts
                error = "Incorrect password."
                status = 401
        return render_template("login.html", csrf_token=csrf_token, error=error), status

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    def index():
        csrf_token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
        return render_template(
            "dashboard.html",
            csrf_token=csrf_token,
            auth_enabled=bool(app.config["DASHBOARD_PASSWORD"]),
        )

    def _require_bot():
        if app.config["BOT"] is None:
            raise DashboardError("The Discord bot is not connected to the dashboard.", 503)
        return app.config["BOT"]

    def _run_discord(coroutine):
        if app.config["BOT"] is None:
            coroutine.close()
            raise DashboardError("The Discord bot is not connected to the dashboard.", 503)
        event_loop = app.config["BOT_LOOP"]
        if event_loop is None or not event_loop.is_running():
            coroutine.close()
            raise DashboardError("The Discord event loop is not running.", 503)
        future = asyncio.run_coroutine_threadsafe(coroutine, event_loop)
        try:
            return future.result(timeout=DISCORD_TIMEOUT)
        except FutureTimeoutError as exc:
            future.cancel()
            raise DashboardError("The Discord request timed out.", 504) from exc
        except discord.HTTPException as exc:
            raise DashboardError(f"Discord API request failed: {exc.text or exc}", 502) from exc

    def _selected_guild_id(payload: dict[str, Any] | None = None) -> str:
        value = request.args.get("guild_id") or (payload or {}).get("guild_id")
        if value is None:
            value = os.getenv("DASHBOARD_GUILD_ID", DEFAULT_GUILD_ID)
        text = str(value)
        if not text.isdigit() or len(text) > 22:
            raise DashboardError("Select a valid server.")
        return text

    async def _get_guild(guild_id: str):
        bot_instance = _require_bot()
        guild = bot_instance.get_guild(int(guild_id))
        if guild is None:
            raise DashboardError("The selected server is not available to the bot.", 404)
        return guild

    def _resolve_names(guild_id: str, member_ids=(), channel_ids=()):
        if app.config["BOT"] is None:
            return {}, {}

        async def resolve():
            guild = await _get_guild(guild_id)
            members = {
                str(member_id): member.display_name
                for member_id in member_ids
                if str(member_id).isdigit()
                and (member := guild.get_member(int(member_id))) is not None
            }
            channels = {
                str(channel_id): channel.name
                for channel_id in channel_ids
                if str(channel_id).isdigit()
                and (channel := guild.get_channel(int(channel_id))) is not None
            }
            return members, channels

        return _run_discord(resolve())

    def _resolve_member_profiles(guild_id: str, member_ids):
        if app.config["BOT"] is None:
            return {}

        async def resolve():
            guild = await _get_guild(guild_id)
            profiles = {}
            for member_id in member_ids:
                if not str(member_id).isdigit():
                    continue
                member = guild.get_member(int(member_id))
                if member is not None:
                    avatar = getattr(member, "display_avatar", None)
                    profiles[str(member_id)] = {
                        "member_name": member.display_name,
                        "avatar_url": str(avatar.url) if avatar else None,
                    }
            return profiles

        return _run_discord(resolve())

    def _audit(action: str, target: str, details: str = "") -> None:
        audit_path = app.config["DATA_PATH"] / "dashboard_audit.db"
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with _transaction(audit_path, timeout=5) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS dashboard_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT NOT NULL,
                    details TEXT NOT NULL
                )"""
            )
            connection.execute(
                "INSERT INTO dashboard_audit (timestamp, action, target, details) VALUES (?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(), action, target, details[:1000]),
            )

    def _record_dashboard_event(
        guild_id: str,
        event_type: str,
        payload: dict[str, Any],
        *,
        actor_id: str | None = None,
        target_id: str | None = None,
        channel_id: str | None = None,
    ) -> None:
        db_path = app.config["DATA_PATH"] / "analytics.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with _transaction(db_path, timeout=5) as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS event_log (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    actor_id TEXT,
                    target_id TEXT,
                    channel_id TEXT,
                    payload_json TEXT NOT NULL
                )
            """)
            connection.execute(
                """INSERT INTO event_log
                   (guild_id, event_type, occurred_at, actor_id, target_id, channel_id, payload_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    guild_id,
                    event_type,
                    datetime.now(timezone.utc).isoformat(),
                    actor_id,
                    target_id,
                    channel_id,
                    json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                ),
            )

    def _write_modlog(guild_id: str, action: str, user_id: int | None, reason: str) -> None:
        db_path = app.config["DATA_PATH"] / "bot.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).isoformat()
        with _transaction(db_path, timeout=10) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS modlogs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL,
                    guild_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    user_id INTEGER,
                    moderator_id INTEGER NOT NULL,
                    reason TEXT,
                    duration TEXT,
                    timestamp TEXT NOT NULL
                )"""
            )
            connection.execute("BEGIN IMMEDIATE")
            case_id = connection.execute(
                "SELECT COALESCE(MAX(case_id), 0) + 1 FROM modlogs WHERE guild_id = ?",
                (guild_id,),
            ).fetchone()[0]
            connection.execute(
                """INSERT INTO modlogs
                   (case_id, guild_id, action, user_id, moderator_id, reason, duration, timestamp)
                   VALUES (?, ?, ?, ?, 0, ?, NULL, ?)""",
                (case_id, guild_id, action, user_id, f"[Dashboard admin] {reason}", timestamp),
            )

    @app.get("/api/session")
    def api_session():
        return jsonify({"authenticated": True, "csrf_token": session["csrf_token"]})

    def _data_db_paths() -> dict[str, Path]:
        data = app.config["DATA_PATH"]
        paths = {}
        for p in sorted(data.glob("*.db")):
            if p.name.endswith(("-shm", "-wal")) or p.name.endswith(".db-shm") or p.name.endswith(".db-wal"):
                continue
            paths[p.name] = p.resolve()
        # include den debrief db if present
        debrief_db = data / "den_debrief" / "den_debrief.db"
        if debrief_db.exists():
            paths["den_debrief/den_debrief.db"] = debrief_db.resolve()
        return paths

    def _resolve_data_db(name: str) -> Path:
        paths = _data_db_paths()
        if name not in paths:
            raise DashboardError("Unknown database.", 404)
        path = paths[name]
        # safety: must be under DATA_PATH
        data_root = app.config["DATA_PATH"].resolve()
        if data_root not in path.parents and path != data_root:
            raise DashboardError("Invalid database path.", 400)
        return path

    @app.get("/api/data/databases")
    def api_data_databases():
        out = []
        for name, path in _data_db_paths().items():
            try:
                size = path.stat().st_size
            except OSError:
                size = None
            out.append({"name": name, "size_bytes": size})
        return jsonify({"databases": out})

    @app.get("/api/data/tables")
    def api_data_tables():
        name = request.args.get("db", "")
        path = _resolve_data_db(name)
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = con.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            tables = []
            for tname, ttype in rows:
                try:
                    count = con.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0]
                except Exception:
                    count = None
                tables.append({"name": tname, "type": ttype, "row_count": count})
        finally:
            con.close()
        return jsonify({"db": name, "tables": tables})

    @app.get("/api/data/rows")
    def api_data_rows():
        name = request.args.get("db", "")
        table = request.args.get("table", "")
        try:
            limit = max(1, min(int(request.args.get("limit", "100")), 500))
            offset = max(0, int(request.args.get("offset", "0")))
        except ValueError as exc:
            raise DashboardError("limit/offset must be numbers.") from exc
        if not re.fullmatch(r"[A-Za-z0-9_]+", table):
            raise DashboardError("Invalid table name.", 400)
        path = _resolve_data_db(name)
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        try:
            exists = con.execute("SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name=?", (table,)).fetchone()
            if not exists:
                raise DashboardError("Unknown table.", 404)
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")').fetchall()]
            total = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            rows = con.execute(f'SELECT * FROM "{table}" LIMIT ? OFFSET ?', (limit, offset)).fetchall()
            out_rows = []
            for row in rows:
                item = {}
                for c in cols:
                    v = row[c]
                    if isinstance(v, (bytes, bytearray)):
                        item[c] = f"<blob {len(v)} bytes>"
                    elif isinstance(v, str) and len(v) > 500:
                        item[c] = v[:500] + "…"
                    else:
                        item[c] = v
                out_rows.append(item)
        finally:
            con.close()
        return jsonify({"db": name, "table": table, "columns": cols, "rows": out_rows, "total": total, "limit": limit, "offset": offset})

    @app.get("/api/features")
    def api_features():
        bot = _require_bot()
        cogs = sorted(bot.cogs.keys())
        commands = []
        for command in sorted(bot.tree.get_commands(), key=lambda item: item.qualified_name):
            commands.append({
                "name": command.qualified_name,
                "description": getattr(command, "description", "") or "",
            })
        # Arcade games
        games = []
        try:
            from cogs.arcade import games as arcade_games
            games = sorted(arcade_games())
        except Exception:
            pass
        # Artfight stats
        artfight = {"linked_users": None}
        try:
            from utils.db_handlers.artfight_db import ArtFightDB
            db = ArtFightDB()
            rows = db.fetchall("SELECT COUNT(*) FROM artfight_users") if hasattr(db, "fetchall") else None
            if rows:
                artfight["linked_users"] = rows[0][0]
        except Exception:
            pass
        # Intro config presence
        config = _read_json(app.config["CONFIG_PATH"])
        intro = config.get("intro", {})
        return jsonify({
            "cogs": cogs,
            "commands": commands,
            "arcade_games": games,
            "artfight": artfight,
            "intro": {"configured": bool(intro), "fields": list(intro.keys())[:20]},
            "debrief": {"cog_loaded": bot.get_cog("Debrief") is not None},
        })

    @app.post("/api/maintenance/cleanup")
    def api_maintenance_cleanup():
        bot = _require_bot()
        cog = bot.get_cog("Maintenance")
        if cog is None:
            raise DashboardError("Maintenance cog is not loaded.", 503)
        async def run_cleanup():
            warn_deleted = cog.mod_db.clean_warnings_duplicates()
            modlog_deleted = cog.mod_db.clean_modlogs_duplicates()
            status_deleted = await asyncio.to_thread(cog.analytics_db.cleanup_old_entries, cog.archive_days, cog.archive_dir)
            return {"warning_duplicates_removed": warn_deleted, "modlog_duplicates_removed": modlog_deleted,
                    "analytics_archived_removed": status_deleted}
        result = _run_discord(run_cleanup())
        _audit("maintenance.cleanup", str(result))
        return jsonify(result)

    @app.get("/api/commands")
    def api_commands():
        async def list_commands():
            bot_instance = _require_bot()
            commands_list = []
            for kind, commands_to_list in (
                ("slash", bot_instance.tree.walk_commands()),
                ("text", bot_instance.walk_commands()),
            ):
                for command in commands_to_list:
                    parts = []
                    parent = command
                    while parent is not None:
                        parts.insert(0, parent.name)
                        parent = getattr(parent, "parent", None)
                    binding = getattr(command, "binding", None)
                    cog = getattr(command, "cog", None)
                    subsystem = type(binding or cog).__name__ if binding or cog else "Bot"
                    description = (
                        getattr(command, "description", None)
                        or getattr(command, "help", None)
                        or getattr(getattr(command, "callback", None), "__doc__", None)
                        or "No description provided."
                    )
                    commands_list.append({
                        "kind": kind,
                        "name": " ".join(parts),
                        "description": str(description),
                        "subsystem": subsystem,
                    })
            commands_list.sort(key=lambda item: (item["subsystem"].casefold(), item["kind"], item["name"].casefold()))
            return commands_list

        return jsonify(_run_discord(list_commands()))

    @app.get("/api/guilds")
    def api_guilds():
        async def get_guilds():
            return [
                {
                    "id": str(guild.id),
                    "name": guild.name,
                    "member_count": guild.member_count or len(guild.members),
                    "icon_url": str(guild.icon.url) if getattr(guild, "icon", None) else None,
                }
                for guild in sorted(_require_bot().guilds, key=lambda item: item.name.casefold())
            ]

        return jsonify(_run_discord(get_guilds()))

    @app.get("/api/resources")
    def api_resources():
        guild_id = _selected_guild_id()

        async def get_resources():
            guild = await _get_guild(guild_id)
            return {
                "guild": {
                    "id": str(guild.id),
                    "name": guild.name,
                    "icon_url": str(guild.icon.url) if getattr(guild, "icon", None) else None,
                },
                "roles": [
                    {
                        "id": str(role.id),
                        "name": role.name,
                        "assignable": role.is_assignable() and not role.permissions.administrator,
                    }
                    for role in guild.roles
                    if role != guild.default_role and not role.managed
                ],
                "channels": [
                    {
                        "id": str(channel.id),
                        "name": channel.name,
                        "type": channel.type.name,
                        "category_id": str(channel.category_id) if channel.category_id else None,
                    }
                    for channel in guild.channels
                ],
            }

        return jsonify(_run_discord(get_resources()))

    @app.get("/api/overview")
    def api_overview():
        async def get_overview():
            bot_instance = _require_bot()
            guilds = [
                {
                    "id": str(guild.id),
                    "name": guild.name,
                    "members": guild.member_count or len(guild.members),
                    "icon_url": str(guild.icon.url) if getattr(guild, "icon", None) else None,
                }
                for guild in bot_instance.guilds
            ]
            return {
                "bot_name": str(bot_instance.user) if bot_instance.user else "Connecting",
                "ready": bot_instance.is_ready(),
                "latency_ms": round(bot_instance.latency * 1000, 1) if bot_instance.is_ready() else None,
                "guilds": guilds,
                "uptime_seconds": int(time.monotonic() - app.config["STARTED_AT"]),
            }

        data = _run_discord(get_overview())
        log_path = app.config["LOG_PATH"]
        data["log_file_present"] = log_path.is_file()
        data["log_size_bytes"] = log_path.stat().st_size if log_path.is_file() else 0
        return jsonify(data)

    @app.get("/api/config")
    def api_config():
        with config_lock:
            config = _read_json(app.config["CONFIG_PATH"])
        return jsonify({"config": _redact(config)})

    @app.put("/api/config")
    def update_config():
        if not request.is_json:
            raise DashboardError("Send configuration as JSON.")
        payload = request.get_json()
        if not isinstance(payload, dict) or not isinstance(payload.get("config"), dict):
            raise DashboardError("Configuration must be a JSON object.")
        path = app.config["CONFIG_PATH"]
        with config_lock:
            current = _read_json(path)
            updated = _restore_sensitive(current, _restore_big_ints(current, payload["config"]))
            missing_sections = set(current) - set(updated)
            if missing_sections:
                raise DashboardError("Existing top-level configuration sections cannot be removed.")
            encoded = json.dumps(updated, indent=2, ensure_ascii=False) + "\n"
            if len(encoded.encode("utf-8")) > MAX_CONFIG_BYTES:
                raise DashboardError("Configuration is too large.", 413)
            temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
            try:
                temporary.write_text(encoded, encoding="utf-8")
                temporary.chmod(0o600)
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
        _audit("config_updated", str(path.name))
        return jsonify({"saved": True, "restart_required": True})

    def _rules_cfg(config: dict[str, Any]) -> dict[str, Any]:
        raw = config.get("moderation_rules")
        if not isinstance(raw, dict):
            raw = {}
        def norm_list(value):
            items = value if isinstance(value, list) else []
            out = []
            for i, item in enumerate(items):
                if isinstance(item, dict):
                    out.append(_normalize_rule(item, i))
            return out
        published = norm_list(raw.get("rules"))
        # draft defaults to published if no draft exists yet
        has_draft = isinstance(raw.get("draft_rules"), list)
        draft = norm_list(raw.get("draft_rules")) if has_draft else [json.loads(json.dumps(r)) for r in published]
        version = raw.get("version")
        try:
            version = max(1, int(version))
        except Exception:
            version = 1 if published else 0
        draft_version = raw.get("draft_version")
        try:
            draft_version = max(0, int(draft_version))
        except Exception:
            draft_version = version
        return {
            "enabled": bool(raw.get("enabled", True)),
            "show_enforcement": bool(raw.get("show_enforcement", False)),
            "review_channel_id": raw.get("review_channel_id"),
            "rules_channel_id": raw.get("rules_channel_id"),
            "published_message_ids": [str(x) for x in (raw.get("published_message_ids") or []) if str(x).isdigit()],
            "version": version,
            "draft_version": draft_version,
            "published_at": raw.get("published_at"),
            "draft_updated_at": raw.get("draft_updated_at"),
            "rules": published,
            "draft_rules": draft,
            "has_unpublished_changes": has_draft and (json.dumps(draft, sort_keys=True) != json.dumps(published, sort_keys=True) or draft_version != version),
        }

    def _save_rules_cfg(current: dict[str, Any], rules_cfg: dict[str, Any]) -> None:
        current["moderation_rules"] = rules_cfg
        encoded = json.dumps(current, indent=2, ensure_ascii=False) + "\n"
        if len(encoded.encode("utf-8")) > MAX_CONFIG_BYTES:
            raise DashboardError("Configuration is too large.", 413)
        path = app.config["CONFIG_PATH"]
        temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
        try:
            temporary.write_text(encoded, encoding="utf-8")
            temporary.chmod(0o600)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    @app.get("/api/rules")
    def api_rules():
        try:
            with config_lock:
                config = _read_json(app.config["CONFIG_PATH"])
        except DashboardError:
            config = {}
        return jsonify({"moderation_rules": _rules_cfg(config)})

    @app.put("/api/rules")
    def save_rules():
        if not request.is_json:
            raise DashboardError("Send rules as JSON.")
        payload = request.get_json()
        if not isinstance(payload, dict):
            raise DashboardError("Rules payload must be a JSON object.")
        source = payload.get("moderation_rules", payload)
        if not isinstance(source, dict):
            raise DashboardError("Rules payload must be a JSON object.")
        enabled = bool(source.get("enabled", True))
        raw_rules = source.get("draft_rules", source.get("rules", []))
        if not isinstance(raw_rules, list):
            raise DashboardError("Rules must be a list.")
        if len(raw_rules) > 200:
            raise DashboardError("Too many rules (max 200).")
        rules = [_normalize_rule(item, index, strict=True) for index, item in enumerate(raw_rules)]
        seen_ids = set()
        for rule in rules:
            if rule["id"] in seen_ids:
                rule["id"] = f"{rule['id']}-{secrets.token_hex(2)}"
            seen_ids.add(rule["id"])

        with config_lock:
            try:
                current = _read_json(app.config["CONFIG_PATH"])
            except DashboardError:
                current = {}
            existing = _rules_cfg(current)
            merged = dict(current.get("moderation_rules") or {})
            merged.update({
                "enabled": enabled,
                "show_enforcement": bool(source.get("show_enforcement", existing.get("show_enforcement", False))),
                "review_channel_id": source.get("review_channel_id", existing.get("review_channel_id")),
                "rules_channel_id": source.get("rules_channel_id", existing.get("rules_channel_id")),
                "published_message_ids": existing.get("published_message_ids", []),
                "version": existing.get("version", 0),
                "published_at": existing.get("published_at"),
                "rules": existing.get("rules", []),
                "draft_rules": rules,
                "draft_version": int(existing.get("draft_version") or 0) + 1,
                "draft_updated_at": datetime.now(timezone.utc).isoformat(),
            })
            _save_rules_cfg(current, merged)
        _audit("rules_draft_saved", "moderation_rules", f"{len(rules)} draft rules")
        try:
            _record_dashboard_event(_selected_guild_id(), "dashboard_rules_draft_saved", {"count": len(rules), "enabled": enabled})
        except Exception:
            logger.debug("Could not record rules draft save event", exc_info=True)
        return jsonify({"saved": True, "moderation_rules": _rules_cfg(current)})

    @app.post("/api/rules/publish")
    def publish_rules():
        if not request.is_json:
            raise DashboardError("Send publish options as JSON.")
        payload = request.get_json() or {}
        guild_id = _selected_guild_id(payload)
        with config_lock:
            try:
                current = _read_json(app.config["CONFIG_PATH"])
            except DashboardError as exc:
                raise DashboardError("Configuration file was not found.", 404) from exc
            existing = _rules_cfg(current)
            draft_rules = existing.get("draft_rules", [])
            merged = dict(current.get("moderation_rules") or {})
            new_version = int(existing.get("version") or 0) + 1
            merged.update({
                "enabled": bool(existing.get("enabled", True)),
                "show_enforcement": bool(existing.get("show_enforcement", False)),
                "review_channel_id": existing.get("review_channel_id"),
                "rules_channel_id": payload.get("rules_channel_id", existing.get("rules_channel_id")),
                "rules": draft_rules,
                "draft_rules": draft_rules,
                "version": new_version,
                "draft_version": int(existing.get("draft_version") or 0),
                "published_at": datetime.now(timezone.utc).isoformat(),
                "draft_updated_at": existing.get("draft_updated_at"),
            })
            rules_channel_id = merged.get("rules_channel_id")
            # publish to channel if configured and bot is available
            published_message_ids = existing.get("published_message_ids", [])
            if rules_channel_id and app.config["BOT"] is not None:
                channel_id_int = _validate_id(rules_channel_id, "rules channel ID")
                async def publish_messages():
                    guild = await _get_guild(guild_id)
                    channel = guild.get_channel(channel_id_int) or await guild.fetch_channel(channel_id_int)
                    if channel is None:
                        raise DashboardError("Rules channel was not found.", 404)
                    bot_member = guild.me
                    if bot_member is None or not channel.permissions_for(bot_member).send_messages:
                        raise DashboardError("The bot cannot send messages in the selected rules channel.", 403)
                    # build new messages (chunked)
                    lines = [f"**Server Rules (v{new_version})**", ""]
                    for i, rule in enumerate(draft_rules, 1):
                        title = rule.get("title", f"Rule {i}")
                        desc = rule.get("description", "")
                        block = f"**{i}. {title}**\n{desc}".strip()
                        lines.append(block)
                        lines.append("")
                    text = "\n".join(lines).strip() or f"**Server Rules (v{new_version})**\n\nNo rules published."
                    chunks = []
                    current = ""
                    for para in text.split("\n\n"):
                        piece = (para + "\n\n")
                        if len(current) + len(piece) > 1900 and current:
                            chunks.append(current.strip())
                            current = piece
                        else:
                            current += piece
                    if current.strip():
                        chunks.append(current.strip())
                    if not chunks:
                        chunks = [text[:1900]]
                    if len(chunks) > 10:
                        raise DashboardError("The rules are too long to publish (over 10 messages). Shorten some.")

                    sent_messages = []
                    try:
                        for chunk in chunks:
                            sent_messages.append(await channel.send(chunk))
                    except Exception:
                        for sent in sent_messages:  # keep the old rules up, not half of the new ones
                            try:
                                await sent.delete()
                            except Exception:
                                pass
                        raise

                    for mid in list(published_message_ids):
                        try:
                            msg = await channel.fetch_message(int(mid))
                            await msg.delete()
                        except Exception:
                            pass
                    return [str(sent.id) for sent in sent_messages]
                published_message_ids = _run_discord(publish_messages())
            merged["published_message_ids"] = published_message_ids
            _save_rules_cfg(current, merged)
        _audit("rules_published", "moderation_rules", f"v{new_version}, {len(draft_rules)} rules")
        try:
            _record_dashboard_event(guild_id, "dashboard_rules_published", {"version": new_version, "count": len(draft_rules)})
        except Exception:
            logger.debug("Could not record rules publish event", exc_info=True)
        return jsonify({"published": True, "moderation_rules": _rules_cfg(current)})

    @app.get("/api/logs")
    def api_logs():
        try:
            limit = max(1, min(int(request.args.get("limit", "200")), 300))
        except ValueError as exc:
            raise DashboardError("Log limit must be a number.") from exc
        path = app.config["LOG_PATH"]
        if not path.is_file():
            return jsonify({"lines": [], "present": False, "truncated": False})
        max_bytes = 256 * 1024
        with path.open("rb") as file:
            size = file.seek(0, os.SEEK_END)
            start = max(0, size - max_bytes)
            file.seek(start)
            content = file.read().decode("utf-8", errors="replace")
        lines = content.splitlines()
        truncated = start > 0
        if len(lines) > limit:
            lines = lines[-limit:]
            truncated = True
        return jsonify({"lines": lines, "present": True, "truncated": truncated, "size_bytes": size})

    @app.get("/api/events")
    def api_events():
        db = _open_readonly(app.config["DATA_PATH"] / "analytics.db")
        if db is None:
            raise DashboardError("The event journal is not initialized yet.", 503)
        try:
            guild_id = request.args.get("guild_id") or os.getenv("DASHBOARD_GUILD_ID", DEFAULT_GUILD_ID)
            if guild_id != "all" and (not guild_id.isdigit() or len(guild_id) > 22):
                raise DashboardError("Select a valid server or all servers.")
            event_type = request.args.get("type", "").strip()[:100]
            query = request.args.get("q", "").strip()[:200]
            try:
                limit = max(1, min(int(request.args.get("limit", "50")), 100))
                before = int(request.args["before"]) if request.args.get("before") else None
            except ValueError as exc:
                raise DashboardError("Event pagination values must be numeric.") from exc
            if before is not None and before < 1:
                raise DashboardError("Event cursor must be positive.")

            scope_filters = []
            scope_params: list[Any] = []
            if guild_id != "all":
                scope_filters.append("guild_id = ?")
                scope_params.append(guild_id)
            base_filters = list(scope_filters)
            base_params = list(scope_params)
            if event_type:
                base_filters.append("event_type = ?")
                base_params.append(event_type)
            if query:
                base_filters.append("payload_json LIKE ?")
                base_params.append(f"%{query}%")
            filters = list(base_filters)
            params = list(base_params)
            if before is not None:
                filters.append("event_id < ?")
                params.append(before)
            where = f"WHERE {' AND '.join(filters)}" if filters else ""
            types_where = f"WHERE {' AND '.join(scope_filters)}" if scope_filters else ""
            rows = _json_rows(db.execute(
                f"""SELECT event_id, guild_id, event_type, occurred_at, actor_id, target_id,
                           channel_id, payload_json
                    FROM event_log {where} ORDER BY event_id DESC LIMIT ?""",
                (*params, limit + 1),
            ).fetchall())
            has_more = len(rows) > limit
            rows = rows[:limit]
            types = _json_rows(db.execute(
                f"""SELECT event_type, COUNT(*) AS count
                    FROM event_log {types_where}
                    GROUP BY event_type ORDER BY event_type""",
                tuple(scope_params),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("The event journal is not ready yet.", 503) from exc
        finally:
            db.close()
        member_ids = {
            str(row[key])
            for row in rows
            for key in ("actor_id", "target_id")
            if row[key]
        }
        channel_ids = {str(row["channel_id"]) for row in rows if row["channel_id"]}
        member_names, channel_names = _resolve_names(guild_id, member_ids, channel_ids) if guild_id != "all" else ({}, {})
        for row in rows:
            row["actor_name"] = member_names.get(str(row["actor_id"]))
            row["target_name"] = member_names.get(str(row["target_id"]))
            row["channel_name"] = channel_names.get(str(row["channel_id"]))
            row["payload"] = json.loads(row.pop("payload_json"))
        return jsonify({
            "events": rows,
            "types": types,
            "has_more": has_more,
            "next_before": rows[-1]["event_id"] if rows and has_more else None,
        })

    @app.get("/api/winter/progress")
    def api_winter_progress():
        guild_id = _selected_guild_id()
        arcade_guild_id = os.getenv("ARCADE_SERVER_ID", "").strip()
        if not arcade_guild_id:
            raise DashboardError("ARCADE_SERVER_ID is required to read Winter Signal progress.", 503)
        if guild_id != arcade_guild_id:
            raise DashboardError("Winter Signal progress is only available for its configured server.", 404)

        try:
            from utils.arcade.store import cmd as redis_command
            from utils.arcade.store import load as redis_load

            member_ids = redis_command("SMEMBERS", "ws:members") or []
            if not isinstance(member_ids, list):
                raise TypeError("Winter Signal member index is not a list.")
            member_ids = sorted({
                str(member_id)
                for member_id in member_ids
                if str(member_id).isdigit() and len(str(member_id)) <= 22
            })
            stored_names = redis_load("names")
            stored_names = stored_names if isinstance(stored_names, dict) else {}
            raw_records = redis_command("MGET", *(f"ws:p:{member_id}" for member_id in member_ids)) if member_ids else []
            if not isinstance(raw_records, list) or len(raw_records) != len(member_ids):
                raise TypeError("Winter Signal progress records are not a list.")
            records = []
            for member_id, raw_record in zip(member_ids, raw_records):
                record = json.loads(raw_record) if raw_record else {}
                if not isinstance(record, dict):
                    record = {}
                raw_lit = record.get("lit", [])
                if not isinstance(raw_lit, (list, tuple, set)):
                    raw_lit = []
                lit = sorted({
                    int(number)
                    for number in raw_lit
                    if str(number).isdigit() and 1 <= int(number) <= 12
                })
                records.append({
                    "user_id": member_id,
                    "member_name": str(stored_names.get(member_id) or f"User {member_id}"),
                    "lit": lit,
                    "lit_count": len(lit),
                    "completed": bool(record.get("done")),
                    "met": bool(record.get("met")),
                })
        except (KeyError, OSError, TypeError, ValueError) as exc:
            raise DashboardError("Could not read Winter Signal progress from Redis.", 503) from exc

        profiles = _resolve_member_profiles(guild_id, member_ids)
        for record in records:
            member_id = record["user_id"]
            profile = profiles.get(member_id) or {}
            record["member_name"] = profile.get("member_name") or record["member_name"]
            record["avatar_url"] = profile.get("avatar_url")
            record["progress_percent"] = round(record["lit_count"] / 12 * 100)
        records.sort(key=lambda item: (-item["lit_count"], not item["completed"], item["member_name"].casefold()))
        return jsonify({
            "members": records,
            "puzzle_count": 12,
            "participants": len(records),
            "completed": sum(record["completed"] for record in records),
            "average_lit": round(sum(record["lit_count"] for record in records) / len(records), 1) if records else 0,
        })

    @app.get("/api/debrief/progress")
    def api_debrief_progress():
        guild_id = _selected_guild_id()
        arcade_guild_id = os.getenv("ARCADE_SERVER_ID", "").strip()
        if not arcade_guild_id:
            raise DashboardError("ARCADE_SERVER_ID is required to read debrief progress.", 503)
        if guild_id != arcade_guild_id:
            raise DashboardError("Debrief progress is only available for its configured server.", 404)

        try:
            from utils.arcade.store import cmd as redis_command
            from utils.arcade.store import load as redis_load

            years = redis_command("SMEMBERS", "debrief:years") or []
            if not isinstance(years, list):
                raise TypeError("Debrief years are not a list.")
            valid_years = [
                int(year) for year in years
                if str(year).isdigit() and 2020 <= int(year) <= 2100
            ]
            year = max(valid_years, default=datetime.now().year)
            member_ids = redis_command("SMEMBERS", f"debrief:members:{year}") or []
            if not isinstance(member_ids, list):
                raise TypeError("Debrief member index is not a list.")
            member_ids = sorted({
                str(member_id)
                for member_id in member_ids
                if str(member_id).isdigit() and len(str(member_id)) <= 22
            })
            raw_records = redis_command(
                "MGET", *(f"debrief:p:{year}:{member_id}" for member_id in member_ids)
            ) if member_ids else []
            if not isinstance(raw_records, list) or len(raw_records) != len(member_ids):
                raise TypeError("Debrief progress records are not a list.")

            stored_names = redis_load("names")
            stored_names = stored_names if isinstance(stored_names, dict) else {}
            debrief = redis_load("debrief")
            pages = debrief.get("pages", {}) if isinstance(debrief, dict) else {}
            pages = pages if isinstance(pages, dict) else {}
            final_ids = set()
            for key in (f"debrief:final:{year}", "debrief:final", "debrief:n_final", "debrief:final_message"):
                try:
                    vals = redis_command("SMEMBERS", key) or []
                    if isinstance(vals, list):
                        final_ids.update(str(v) for v in vals)
                except Exception:
                    pass
            if not final_ids and isinstance(debrief, dict):
                for k in ("final_message_ids", "n_final_ids", "final_ids", "n_final_message_ids"):
                    ids = debrief.get(k) or []
                    if isinstance(ids, list):
                        final_ids.update(str(v) for v in ids)

            records = []
            for member_id, raw_record in zip(member_ids, raw_records):
                record = json.loads(raw_record) if raw_record else {}
                if not isinstance(record, dict):
                    raise TypeError("A debrief progress record is not an object.")
                page_progress = {}
                for view in ("server", "personal"):
                    raw_progress = record.get(view)
                    if raw_progress is None:
                        page_progress[view] = None
                        continue
                    if not isinstance(raw_progress, dict):
                        raise TypeError("A debrief page progress record is not an object.")
                    slide, total = raw_progress.get("slide"), raw_progress.get("total")
                    if (
                        isinstance(slide, bool) or not isinstance(slide, int)
                        or isinstance(total, bool) or not isinstance(total, int)
                        or not (0 <= slide <= total <= 1000 and total)
                    ):
                        raise ValueError("A debrief page progress record has invalid slide counts.")
                    page_progress[view] = {
                        "slide": slide,
                        "total": total,
                        "completed": slide >= total,
                        "progress_percent": round(slide / total * 100),
                    }
                records.append({
                    "user_id": member_id,
                    "member_name": str(stored_names.get(member_id) or f"User {member_id}"),
                    "server": page_progress["server"],
                    "personal": page_progress["personal"],
                    "kind": "full" if page_progress["personal"] or (member_id in pages and not page_progress["server"]) else "server",
                    "story": page_progress["personal"] or page_progress["server"],
                    "personal_available": member_id in pages,
                    "n_final_message_access": member_id in final_ids,
                    "updated_at": record.get("updated_at"),
                })
        except (KeyError, OSError, TypeError, ValueError) as exc:
            raise DashboardError("Could not read debrief progress from Redis.", 503) from exc

        profiles = _resolve_member_profiles(guild_id, member_ids)
        for record in records:
            profile = profiles.get(record["user_id"]) or {}
            record["member_name"] = profile.get("member_name") or record["member_name"]
            record["avatar_url"] = profile.get("avatar_url")
        records.sort(key=lambda item: (
            -(item["story"]["progress_percent"] if item["story"] else 0),
            item["member_name"].casefold(),
        ))
        server_totals = [item["server"]["total"] for item in records if item["server"]]
        personal_totals = [item["personal"]["total"] for item in records if item["personal"]]
        done = [item for item in records if item["story"] and item["story"]["completed"]]
        return jsonify({
            "completed": len(done),
            "full_completed": sum(item["kind"] == "full" for item in done),
            "full_participants": sum(item["kind"] == "full" for item in records),
            "year": year,
            "members": records,
            "participants": len(records),
            "server_total": max(server_totals, default=0),
            "personal_total": max(personal_totals, default=0),
            "server_completed": sum(bool(item["server"] and item["server"]["completed"]) for item in records),
            "personal_completed": sum(bool(item["personal"] and item["personal"]["completed"]) for item in records),
            "personal_available": sum(item["personal_available"] for item in records),
        })

    # ---- debrief preview: open any member's rendered debrief, for debugging.
    # Reads the folder export_for_bot.py syncs from the Mac (DEBRIEF_DIR: index.html, u/, assets/, pages.json).
    PREVIEW_TTL = 3600
    PREVIEW_FILE = re.compile(r"index\.html|u/[A-Za-z0-9_-]+\.html|assets/[A-Za-z0-9_./ -]+")

    def _debrief_dir() -> Path | None:
        raw = os.getenv("DEBRIEF_DIR", "").strip()
        folder = Path(raw).expanduser().resolve() if raw else None
        return folder if folder and (folder / "index.html").is_file() else None

    def _debrief_pages(folder: Path) -> dict[str, str]:
        try:
            pages = json.loads((folder / "pages.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(pages, dict):
            return {}
        return {str(uid): str(tok) for uid, tok in pages.items()
                if str(uid).isdigit() and re.fullmatch(r"[A-Za-z0-9_-]+", str(tok))}

    def _preview_sig(expires: int) -> str:
        return hmac.new(app.config["SECRET_KEY"].encode(), f"debrief-preview.{expires}".encode(), "sha256").hexdigest()[:32]

    def _preview_valid(token: str) -> bool:
        try:
            expires, signature = token.split(".")
            expires = int(expires)
        except ValueError:
            return False
        return expires >= time.time() and hmac.compare_digest(signature, _preview_sig(expires))

    @app.get("/api/reaction-roles")
    def api_reaction_roles():
        try:
            from utils.db_handlers.reactionroles_db import ReactionRolesDB
            rows = ReactionRolesDB().list_all()
        except Exception as exc:
            raise DashboardError(f"Could not read reaction roles: {exc}", 500) from exc
        bindings = []
        for r in rows:
            if isinstance(r, dict):
                d = r
            else:
                try:
                    d = dict(r)
                except Exception:
                    d = {"guild_id": r[0], "channel_id": r[1], "message_id": r[2], "emoji": r[3], "display": r[4], "role_id": r[5]}
            bindings.append({
                "guild_id": str(d.get("guild_id", "")),
                "channel_id": str(d.get("channel_id", "")),
                "message_id": str(d.get("message_id", "")),
                "emoji_key": d.get("emoji", ""),
                "emoji": d.get("display") or d.get("emoji", ""),
                "role_id": str(d.get("role_id", "")),
            })
        return jsonify({"bindings": bindings})

    @app.post("/api/reaction-roles/delete")
    def api_reaction_roles_delete():
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            raise DashboardError("Invalid JSON payload.")
        message_id = str(payload.get("message_id") or "").strip()
        emoji = str(payload.get("emoji") or "").strip()
        if not message_id.isdigit() or not emoji:
            raise DashboardError("message_id and emoji are required.")
        try:
            from utils.db_handlers.reactionroles_db import ReactionRolesDB
            from cogs.reactionroles import emoji_key
            db = ReactionRolesDB()
            removed = db.remove(int(message_id), emoji_key(discord.PartialEmoji.from_str(emoji)))
        except Exception as exc:
            raise DashboardError(f"Could not remove reaction role: {exc}", 500) from exc
        _audit("reactionrole.delete", f"message={message_id} emoji={emoji} removed={removed}")
        return jsonify({"removed": removed})

    site_deploy_state: dict[str, Any] = {"running": False, "last": None}
    site_deploy_lock = threading.Lock()

    def _site_dir() -> Path:
        return ROOT / "site"

    def _site_vercel_link() -> dict[str, Any] | None:
        link = _site_dir() / ".vercel" / "project.json"
        if not link.is_file():
            return None
        try:
            data = json.loads(link.read_text(encoding="utf-8"))
        except Exception:
            return {"path": str(link), "error": "Could not read project.json"}
        if not isinstance(data, dict):
            return {"path": str(link), "error": "Invalid project.json"}
        return {
            "path": str(link),
            "projectId": data.get("projectId"),
            "orgId": data.get("orgId"),
            "projectName": data.get("projectName"),
        }

    def _site_env_local_status() -> dict[str, Any]:
        env_local = _site_dir() / ".env.local"
        if not env_local.is_file():
            return {"present": False, "path": str(env_local)}
        try:
            text = env_local.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return {"present": True, "path": str(env_local), "has_vercel_token": False}
        return {
            "present": True,
            "path": str(env_local),
            "has_vercel_token": ("VERCEL_OIDC_TOKEN" in text or "VERCEL_" in text),
        }

    def _forms_path():
        return ROOT / "data" / "forms.json"

    def _default_forms():
        return _read_json_file(ROOT / "site" / "content" / "forms.default.json", {"forms": []})

    def _load_forms():
        data = _read_json_file(_forms_path(), None)
        if not isinstance(data, dict) or not isinstance(data.get("forms"), list):
            return _default_forms()
        ids = {f.get("id") for f in data["forms"]}
        ids |= set(data.get("removed") or [])
        data["forms"] += [f for f in _default_forms()["forms"] if f["id"] not in ids]
        return data

    def _push_forms_to_upstash(data) -> bool:
        try:
            from utils.arcade.store import cmd as store_cmd
            store_cmd("SET", "site:forms", json.dumps(data))
            return True
        except Exception as e:
            logger.warning("Could not send forms to the site (%s)", type(e).__name__)
            return False

    @app.get("/api/forms")
    def api_forms_get():
        return jsonify(_load_forms())

    @app.put("/api/forms")
    def api_forms_save():
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict) or not isinstance(payload.get("forms"), list):
            raise DashboardError("Invalid forms payload.")
        # basic validation
        cleaned = []
        seen = set()
        for f in payload["forms"]:
            if not isinstance(f, dict): continue
            fid = re.sub(r"[^a-z0-9-]+", "-", str(f.get("id") or "").strip().lower()).strip("-")[:40] or "form"
            if fid in seen:
                raise DashboardError(f"Two forms use the ID '{fid}'. Give each form its own.")
            seen.add(fid)
            questions = []
            for q in (f.get("questions") or []):
                if not isinstance(q, dict): continue
                qid = str(q.get("id") or "").strip()[:60]
                label = str(q.get("label") or "").strip()
                if not qid or not label:
                    raise DashboardError("Every question needs its text and an ID.")
                if any(x["id"] == qid for x in questions):
                    raise DashboardError(f"Two questions in one form use the ID '{qid}'.")
                try:
                    max_length = max(0, int(q.get("maxLength") or 0)) or None
                except (TypeError, ValueError) as exc:
                    raise DashboardError("Max length must be a whole number.") from exc
                qtype = str(q.get("type") or "text").strip().lower()
                if qtype not in {"text","textarea","timezone","select","checkbox","number"}:
                    qtype = "text"
                extra = {k: q[k] for k in ("published", "min", "max") if q.get(k) is not None}
                if str(q.get("description") or "").strip():
                    extra["description"] = str(q["description"]).strip()
                questions.append({
                    **extra,
                    "id": qid,
                    "type": qtype,
                    "label": label,
                    "required": bool(q.get("required")),
                    "placeholder": str(q.get("placeholder") or ""),
                    "maxLength": max_length,
                    "validation": str(q.get("validation") or ""),
                    "options": [str(x) for x in (q.get("options") or []) if str(x).strip()][:100],
                })
            cleaned.append({
                "id": fid,
                "name": str(f.get("name") or fid).strip(),
                "enabled": bool(f.get("enabled", True)),
                "description": str(f.get("description") or ""),
                "questions": questions,
            })
        if "den-application" not in seen:
            raise DashboardError("The Den application can't be deleted. Turn off 'Accepting submissions' instead.")
        removed = [f["id"] for f in _default_forms()["forms"] if f["id"] not in seen]
        data = {"forms": cleaned, "removed": removed}
        _write_json_file(_forms_path(), data)
        published = _push_forms_to_upstash(data)
        _audit("forms.save", f"{len(cleaned)} forms")
        return jsonify({"ok": True, "data": data, "published": published})

    def _staff_roles_path():
        return ROOT / "data" / "staff_roles.json"

    def _load_staff_roles():
        data = _read_json_file(_staff_roles_path(), None)
        if isinstance(data, dict) and isinstance(data.get("roles"), list):
            return data
        # fall back to redis if local file missing
        try:
            from utils.arcade.store import cmd as store_cmd
            raw = store_cmd("GET", "site:staff_roles")
            if raw:
                roles = json.loads(raw)
                if isinstance(roles, list):
                    return {"roles": roles}
        except Exception:
            pass
        return {"roles": []}

    def _push_staff_roles_to_upstash(roles) -> bool:
        try:
            from utils.arcade.store import cmd as store_cmd
            store_cmd("SET", "site:staff_roles", json.dumps(roles))
            return True
        except Exception as e:
            logger.warning("Could not send staff roles to the site (%s)", type(e).__name__)
            return False

    @app.get("/api/site/staff-roles")
    def api_staff_roles_get():
        return jsonify(_load_staff_roles())

    @app.put("/api/site/staff-roles")
    def api_staff_roles_save():
        payload = request.get_json(silent=True) or {}
        raw_roles = payload.get("roles")
        if not isinstance(raw_roles, list):
            raise DashboardError("Invalid staff roles payload.")
        cleaned = []
        seen = set()
        for r in raw_roles:
            if not isinstance(r, dict):
                continue
            role_id = str(r.get("id") or "").strip()
            label = str(r.get("label") or "").strip()
            if not role_id or not label:
                continue
            if not role_id.isdigit():
                raise DashboardError(f"Role ID '{role_id}' must be a Discord role ID (numbers only).")
            if role_id in seen:
                raise DashboardError(f"Role '{role_id}' is listed twice.")
            seen.add(role_id)
            cleaned.append({"id": role_id, "label": label[:60]})
        data = {"roles": cleaned}
        _write_json_file(_staff_roles_path(), data)
        published = _push_staff_roles_to_upstash(cleaned)
        _audit("site.staff_roles.save", f"{len(cleaned)} roles")
        return jsonify({"ok": True, "data": data, "published": published})

    @app.get("/api/site/status")
    def api_site_status():
        site = _site_dir()
        pkg = site / "package.json"
        package_name = None
        if pkg.is_file():
            try:
                package_name = (json.loads(pkg.read_text(encoding="utf-8")) or {}).get("name")
            except Exception:
                package_name = None
        link = _site_vercel_link()
        env_local = _site_env_local_status()
        integration = site / "INTEGRATION.md"
        vercel_linked = bool(link and link.get("projectId"))
        link_mode = "project_json" if vercel_linked else ("git_or_env" if env_local.get("has_vercel_token") else "none")
        return jsonify({
            "available": site.is_dir(),
            "site_dir": str(site),
            "package_name": package_name,
            "has_package_json": pkg.is_file(),
            "has_integration_md": integration.is_file(),
            "vercel_linked": vercel_linked or link_mode == "git_or_env",
            "vercel_link_mode": link_mode,
            "vercel_link": link,
            "vercel_env_local": env_local,
            "deploy_command": "python -m utils.site.deploy",
            "deploy_cwd": str(ROOT),
            "deploy": site_deploy_state,
        })

    @app.post("/api/site/deploy")
    def api_site_deploy():
        site = _site_dir()
        if not site.is_dir() or not (site / "package.json").is_file():
            raise DashboardError("site/ is missing or incomplete.", 404)
        with site_deploy_lock:
            if site_deploy_state.get("running"):
                raise DashboardError("A site deploy is already running.", 409)
            site_deploy_state["running"] = True
            site_deploy_state["started_at"] = datetime.now(timezone.utc).isoformat()
            site_deploy_state["last"] = None

        def run_deploy():
            started = time.time()
            cmd = [sys.executable, "-m", "utils.site.deploy"]
            try:
                r = sp.run(cmd, cwd=str(ROOT), text=True, capture_output=True, timeout=30 * 60)
                output = ((r.stdout or "") + ("\n" + r.stderr if r.stderr else "")).strip()
                result = {
                    "ok": r.returncode == 0,
                    "returncode": r.returncode,
                    "command": " ".join(cmd),
                    "output_tail": output[-8000:],
                    "duration_s": round(time.time() - started, 2),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            except Exception as exc:
                result = {
                    "ok": False,
                    "returncode": None,
                    "command": " ".join(cmd),
                    "output_tail": str(exc),
                    "duration_s": round(time.time() - started, 2),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            with site_deploy_lock:
                site_deploy_state["running"] = False
                site_deploy_state["last"] = result

        threading.Thread(target=run_deploy, name="site-deploy", daemon=True).start()
        _audit("site.deploy", "started")
        return jsonify({"started": True, "command": "python -m utils.site.deploy"})

    def _site_content_path() -> Path:
        return ROOT / "site" / "content" / "site.json"

    def _site_generated_path() -> Path:
        return ROOT / "site" / "content" / "generated.json"

    def _read_json_file(path: Path, default: Any) -> Any:
        if not path.is_file():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default

    def _write_json_file(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def _member_count_display(count: int | None, round_to: int = 25) -> str | None:
        if count is None:
            return None
        try:
            n = int(count)
            step = max(1, int(round_to))
        except Exception:
            return None
        if n <= 0:
            return None
        return f"{(n // step) * step}+"

    def _run_bot_coro(coro, timeout: float = 10):
        loop = app.config.get("BOT_LOOP")
        if loop is None or not loop.is_running():
            return None
        try:
            fut = asyncio.run_coroutine_threadsafe(coro, loop)
            return fut.result(timeout=timeout)
        except Exception:
            return None

    def _sync_site_generated(content: dict[str, Any]) -> dict[str, Any]:
        generated = _read_json_file(_site_generated_path(), {})
        if not isinstance(generated, dict):
            generated = {}
        bot = app.config.get("BOT")
        guild_id = str((content.get("server") or {}).get("guildId") or _selected_guild_id() or "").strip()
        guild = None
        debug: dict[str, Any] = {"bot_available": bot is not None, "guild_id": guild_id}
        if bot is not None and guild_id:
            try:
                guild = bot.get_guild(int(guild_id))
            except Exception:
                guild = None
            debug["cached_guild"] = guild is not None
            if guild is None:
                try:
                    guild = _run_bot_coro(bot.fetch_guild(int(guild_id), with_counts=True))
                except Exception:
                    try:
                        guild = _run_bot_coro(bot.fetch_guild(int(guild_id)))
                    except Exception:
                        guild = None
            debug["fetched_guild"] = guild is not None and not debug.get("cached_guild")

        server = generated.get("server") if isinstance(generated.get("server"), dict) else {}
        server["guildId"] = guild_id or server.get("guildId")
        server["name"] = (getattr(guild, "name", None)) or (content.get("server") or {}).get("name") or server.get("name") or "The Den"
        icon_url = None
        if guild is not None and getattr(guild, "icon", None):
            try:
                icon_url = str(guild.icon.replace(size=256, format="png"))
            except Exception:
                try:
                    icon_url = str(guild.icon.url)
                except Exception:
                    icon_url = None
        if icon_url:
            server["iconUrl"] = icon_url
        member_count = None
        if guild is not None:
            member_count = getattr(guild, "member_count", None) or getattr(guild, "approximate_member_count", None)
        debug["member_count"] = member_count
        debug["guild_name"] = getattr(guild, "name", None) if guild is not None else None
        debug["has_icon"] = bool(getattr(guild, "icon", None)) if guild is not None else False
        if member_count:
            server["memberCount"] = int(member_count)
            round_to = ((content.get("hero") or {}).get("memberCount") or {}).get("roundTo", 25)
            server["memberCountDisplay"] = _member_count_display(int(member_count), round_to) or server.get("memberCountDisplay")
        else:
            manual = ((content.get("hero") or {}).get("memberCount") or {}).get("manual")
            if manual and not server.get("memberCountDisplay"):
                server["memberCountDisplay"] = f"{int(manual)}+"
        generated["server"] = server

        # Theme
        generated["theme"] = content.get("theme") or generated.get("theme") or {"mode": "adaptive", "accentHue": 97}

        # Rules from config (published rules) unless manual mode
        rules_cfg_mode = (content.get("rules") or {}).get("mode", "config")
        if rules_cfg_mode == "manual":
            items = (content.get("rules") or {}).get("items") or []
            generated["rules"] = [{"title": str(r.get("title", "")), "description": str(r.get("description", ""))} for r in items if isinstance(r, dict)]
        else:
            config = _read_json_file(app.config["CONFIG_PATH"], {})
            rules = []
            if isinstance(config, dict):
                mr = config.get("moderation_rules")
                if isinstance(mr, dict) and isinstance(mr.get("rules"), list):
                    for r in mr.get("rules", []):
                        if not isinstance(r, dict):
                            continue
                        title = str(r.get("title") or "").strip()
                        desc = str(r.get("description") or "").strip()
                        if title or desc:
                            rules.append({"title": title, "description": desc})
            if rules:
                generated["rules"] = rules
            elif not generated.get("rules"):
                generated["rules"] = []

        # Testimonials: refresh names/avatars from Discord when bot is available
        items = ((content.get("testimonials") or {}).get("items") or [])
        resolved = []
        for item in items:
            if not isinstance(item, dict):
                continue
            entry = {
                "userId": str(item.get("userId") or "").strip(),
                "name": str(item.get("name") or "").strip(),
                "memberSince": str(item.get("memberSince") or "").strip(),
                "quote": str(item.get("quote") or "").strip(),
                "image": str(item.get("image") or "").strip(),
            }
            if bot is not None and entry["userId"]:
                try:
                    uid = int(entry["userId"])
                    member = guild.get_member(uid) if guild is not None else None
                    user = member or bot.get_user(uid)
                    if user is None and bot is not None:
                        user = _run_bot_coro(bot.fetch_user(uid), timeout=8)
                    if user is not None:
                        entry["name"] = getattr(user, "display_name", None) or getattr(user, "global_name", None) or getattr(user, "name", None) or entry["name"]
                        avatar = getattr(user, "display_avatar", None) or getattr(user, "avatar", None)
                        if avatar:
                            try:
                                entry["image"] = str(avatar.replace(size=256))
                            except Exception:
                                entry["image"] = str(getattr(avatar, "url", entry["image"]))
                except Exception:
                    pass
            resolved.append(entry)
        generated["testimonials"] = resolved
        generated["generatedAt"] = datetime.now(timezone.utc).isoformat()
        generated["_debug_sync"] = debug
        _write_json_file(_site_generated_path(), generated)
        return generated

    @app.get("/api/site/content")
    def api_site_content():
        content = _read_json_file(_site_content_path(), {})
        generated = _read_json_file(_site_generated_path(), {})
        return jsonify({"content": content, "generated": generated})

    @app.put("/api/site/content")
    def api_site_content_save():
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            raise DashboardError("Invalid JSON payload.")
        content = payload.get("content", payload)
        if not isinstance(content, dict):
            raise DashboardError("Content must be a JSON object.")
        if not content or not isinstance(content.get("hero"), dict):
            raise DashboardError("Refusing to save empty/invalid site content.")
        _write_json_file(_site_content_path(), content)
        _audit("site.content.save", "saved")
        return jsonify({"ok": True})

    @app.post("/api/site/sync")
    def api_site_sync():
        content = _read_json_file(_site_content_path(), {})
        if not isinstance(content, dict):
            content = {}
        generated = _sync_site_generated(content)
        _audit("site.sync", "generated.json updated")
        return jsonify({"ok": True, "generated": generated})

    @app.post("/api/site/publish")
    def api_site_publish():
        # sync then deploy
        content = _read_json_file(_site_content_path(), {})
        if not isinstance(content, dict):
            content = {}
        generated = _sync_site_generated(content)
        # reuse deploy endpoint logic
        site = _site_dir()
        if not site.is_dir() or not (site / "package.json").is_file():
            raise DashboardError("site/ is missing or incomplete.", 404)
        with site_deploy_lock:
            if site_deploy_state.get("running"):
                raise DashboardError("A site deploy is already running.", 409)
            site_deploy_state["running"] = True
            site_deploy_state["started_at"] = datetime.now(timezone.utc).isoformat()
            site_deploy_state["last"] = None

        def run_deploy():
            started = time.time()
            cmd = [sys.executable, "-m", "utils.site.deploy"]
            try:
                r = sp.run(cmd, cwd=str(ROOT), text=True, capture_output=True, timeout=30 * 60)
                output = ((r.stdout or "") + ("\n" + r.stderr if r.stderr else "")).strip()
                result = {
                    "ok": r.returncode == 0,
                    "returncode": r.returncode,
                    "command": " ".join(cmd),
                    "output_tail": output[-8000:],
                    "duration_s": round(time.time() - started, 2),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            except Exception as exc:
                result = {
                    "ok": False,
                    "returncode": None,
                    "command": " ".join(cmd),
                    "output_tail": str(exc),
                    "duration_s": round(time.time() - started, 2),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            with site_deploy_lock:
                site_deploy_state["running"] = False
                site_deploy_state["last"] = result

        threading.Thread(target=run_deploy, name="site-deploy", daemon=True).start()
        _audit("site.publish", "sync+deploy started")
        return jsonify({"started": True, "generated": generated, "command": "python -m utils.site.deploy"})

    @app.get("/api/debrief/pages")
    def api_debrief_pages():
        guild_id = _selected_guild_id()
        folder = _debrief_dir()
        if folder is None:
            return jsonify({"available": False, "members": []})
        pages = _debrief_pages(folder)
        stored_names: dict = {}
        try:
            from utils.arcade.store import load as redis_load
            loaded = redis_load("names")
            stored_names = loaded if isinstance(loaded, dict) else {}
        except Exception:  # names are a nicety; the list still works without them
            pass
        profiles = _resolve_member_profiles(guild_id, list(pages))
        members = []
        for uid in pages:
            profile = profiles.get(uid) or {}
            members.append({
                "user_id": uid,
                "member_name": profile.get("member_name") or str(stored_names.get(uid) or f"User {uid}"),
                "avatar_url": profile.get("avatar_url"),
            })
        members.sort(key=lambda item: item["member_name"].casefold())
        return jsonify({"available": True, "members": members})

    @app.post("/api/debrief/render")
    def api_debrief_render():
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            raise DashboardError("Invalid JSON payload.")
        bot = _require_bot()
        cog = bot.get_cog("Debrief")
        if cog is None:
            raise DashboardError("Debrief cog is not loaded.", 503)
        if getattr(cog, "_render_lock", None) is not None and cog._render_lock.locked():
            raise DashboardError("A debrief render is already running.", 409)
        publish = bool(payload.get("publish", True))
        deploy_site = bool(payload.get("deploy_site", True))
        render_only = bool(payload.get("render_only", False))
        year = payload.get("year")
        rescan_days = payload.get("rescan_days")
        if year is not None:
            try:
                year = int(year)
            except (TypeError, ValueError) as exc:
                raise DashboardError("year must be a number.") from exc
        if rescan_days is not None:
            try:
                rescan_days = int(rescan_days)
                if rescan_days < 0:
                    raise ValueError()
            except (TypeError, ValueError) as exc:
                raise DashboardError("rescan_days must be 0 or greater.") from exc

        async def run_render():
            try:
                await cog._run_render(publish=publish, deploy_site=deploy_site, scheduled=False,
                                      render_only=render_only, year=year, rescan_days=rescan_days)
            except Exception:
                logger.exception("Dashboard-triggered debrief render failed")

        loop = app.config["BOT_LOOP"]
        if loop is None or not loop.is_running():
            raise DashboardError("The Discord event loop is not running.", 503)
        loop.call_soon_threadsafe(asyncio.create_task, run_render())
        _audit("debrief.render", f"year={year} rescan_days={rescan_days} render_only={render_only} deploy={deploy_site}")
        return jsonify({"started": True, "render_only": render_only, "year": year, "rescan_days": rescan_days})

    @app.get("/debrief-preview/open/<member_id>")
    def debrief_preview_open(member_id: str):
        folder = _debrief_dir()
        if folder is None:
            return "DEBRIEF_DIR is not set, or has no index.html. Sync the debrief from the Mac first.", 404
        if member_id == "server":
            target = "index.html"
        else:
            token = _debrief_pages(folder).get(member_id) if member_id.isdigit() else None
            if token is None or not (folder / "u" / f"{token}.html").is_file():
                return "That member has no personal page in the last sync.", 404
            target = f"u/{token}.html"
        expires = int(time.time()) + PREVIEW_TTL
        _audit("debrief.preview", member_id)
        # ?guided is how Discord opens it (server story, then onward); with ?plain you get the page as the file is
        guided = "" if request.args.get("plain") else "?guided"
        return redirect(f"/debrief-preview/t/{expires}.{_preview_sig(expires)}/{target}{guided}")

    @app.get("/debrief-preview/t/<token>/<path:sub>")
    def debrief_preview_file(token: str, sub: str):
        folder = _debrief_dir()
        if folder is None or not _preview_valid(token) or not PREVIEW_FILE.fullmatch(sub) or ".." in sub:
            abort(404)
        target = (folder / sub).resolve()
        if folder not in target.parents or not target.is_file():
            abort(404)
        return send_file(target, max_age=0)

    @app.get("/api/user-checkup")
    def api_user_checkup():
        guild_id = _selected_guild_id()
        user_id = request.args.get("user_id", "").strip()
        if not user_id.isdigit():
            raise DashboardError("user_id is required.")
        data_path = app.config["DATA_PATH"]
        analytics_path = data_path / "analytics.db"
        leveling_path = data_path / "leveling.db"
        debrief_db_path = Path(os.getenv("DEN_DEBRIEF_DB", str(data_path / "den_debrief" / "den_debrief.db")))

        async def get_member():
            guild = await _get_guild(guild_id)
            member = guild.get_member(int(user_id))
            if member is None:
                try:
                    member = await guild.fetch_member(int(user_id))
                except Exception:
                    member = None
            user = None
            if member is None:
                try:
                    user = await _require_bot().fetch_user(int(user_id))
                except Exception:
                    user = None
            target = member or user
            roles = []
            status = None
            activities = []
            joined_at = None
            if member is not None:
                roles = [{"id": str(r.id), "name": r.name, "color": str(r.color)} for r in reversed(member.roles) if r.name != "@everyone"]
                status = str(getattr(member, "status", "")) or None
                raw_acts = list(getattr(member, "activities", []) or [])
                for a in raw_acts[:10]:
                    activities.append({
                        "type": str(getattr(a, "type", "")),
                        "name": getattr(a, "name", None),
                        "details": getattr(a, "details", None),
                        "state": getattr(a, "state", None),
                    })
                joined_at = member.joined_at.isoformat() if member.joined_at else None
            profile = {
                "user_id": user_id,
                "name": getattr(target, "name", None),
                "display_name": getattr(member, "display_name", None) or getattr(target, "display_name", None) or getattr(target, "global_name", None),
                "global_name": getattr(target, "global_name", None),
                "avatar_url": str(target.display_avatar.url) if target and getattr(target, "display_avatar", None) else None,
                "bot": bool(getattr(target, "bot", False)) if target else None,
                "created_at": target.created_at.isoformat() if target and getattr(target, "created_at", None) else None,
                "joined_at": joined_at,
                "status": status,
                "activities": activities,
                "roles": roles,
                "in_guild": member is not None,
            }
            return profile

        profile = _run_discord(get_member())

        result = {
            "guild_id": guild_id,
            "profile": profile,
            "analytics": {"user": None, "top_channels": [], "status_changes": [], "recent_events": [], "games": []},
            "leveling": None,
            "moderation": {"warnings": [], "modlogs": []},
            "debrief": {"timezone": None, "timezone_source": None, "page_available": False},
            "notes": [],
        }

        analytics = _open_readonly(analytics_path)
        if analytics is not None:
            try:
                row = analytics.execute(
                    "SELECT user_id, message_count, last_active FROM users WHERE guild_id=? AND user_id=?",
                    (guild_id, user_id),
                ).fetchone()
                if row:
                    result["analytics"]["user"] = dict(row)
                result["analytics"]["top_channels"] = _json_rows(analytics.execute(
                    """SELECT channel_id, SUM(count) AS messages FROM channel_activity
                       WHERE guild_id=? AND user_id=? GROUP BY channel_id ORDER BY messages DESC LIMIT 10""",
                    (guild_id, user_id),
                ).fetchall())
                if analytics.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='status_changes'").fetchone():
                    result["analytics"]["status_changes"] = _json_rows(analytics.execute(
                        """SELECT timestamp, from_status, to_status FROM status_changes
                           WHERE guild_id=? AND user_id=? ORDER BY timestamp DESC LIMIT 100""",
                        (guild_id, user_id),
                    ).fetchall())
                if analytics.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='event_log'").fetchone():
                    result["analytics"]["recent_events"] = _json_rows(analytics.execute(
                        """SELECT event_id, event_type, occurred_at, actor_id, target_id, channel_id, payload_json
                           FROM event_log
                           WHERE guild_id=? AND (actor_id=? OR target_id=? OR payload_json LIKE ?)
                           ORDER BY occurred_at DESC LIMIT 100""",
                        (guild_id, user_id, user_id, f'%"user_id": {user_id}%'),
                    ).fetchall())
                result["analytics"]["games"] = _json_rows(analytics.execute(
                    """SELECT game, SUM(count) AS plays FROM games WHERE guild_id=? AND user_id=?
                       GROUP BY game ORDER BY plays DESC LIMIT 20""",
                    (guild_id, user_id),
                ).fetchall())
            except sqlite3.OperationalError as exc:
                result["notes"].append(f"Analytics unavailable: {exc}")
            finally:
                analytics.close()
        else:
            result["notes"].append("Analytics database not initialized.")

        levels = _open_readonly(leveling_path)
        if levels is not None:
            try:
                row = levels.execute(
                    "SELECT user_id, level, xp FROM leveling WHERE guild_id=? AND user_id=?",
                    (guild_id, user_id),
                ).fetchone()
                if row:
                    d = dict(row)
                    # rank
                    rank = levels.execute(
                        """SELECT COUNT(*)+1 FROM leveling WHERE guild_id=?
                           AND (level > ? OR (level = ? AND xp > ?))""",
                        (guild_id, d["level"], d["level"], d["xp"]),
                    ).fetchone()[0]
                    d["rank"] = rank
                    result["leveling"] = d
            except sqlite3.OperationalError as exc:
                result["notes"].append(f"Leveling unavailable: {exc}")
            finally:
                levels.close()

        # moderation warnings/modlogs
        mod_path = data_path / "moderation.db"
        mod = _open_readonly(mod_path)
        if mod is not None:
            try:
                if mod.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='warnings'").fetchone():
                    result["moderation"]["warnings"] = _json_rows(mod.execute(
                        """SELECT * FROM warnings WHERE guild_id=? AND user_id=? ORDER BY rowid DESC LIMIT 50""",
                        (guild_id, user_id),
                    ).fetchall())
                # modlogs table name may vary
                for tname in ("modlogs", "modlog", "logs"):
                    if mod.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tname,)).fetchone():
                        cols = [r[1] for r in mod.execute(f"PRAGMA table_info({tname})")]
                        if "user_id" in cols:
                            result["moderation"]["modlogs"] = _json_rows(mod.execute(
                                f"""SELECT * FROM {tname} WHERE guild_id=? AND user_id=? ORDER BY rowid DESC LIMIT 50""",
                                (guild_id, user_id),
                            ).fetchall())
                            break
            except sqlite3.OperationalError as exc:
                result["notes"].append(f"Moderation unavailable: {exc}")
            finally:
                mod.close()

        # timezone / debrief
        tz_candidates = []
        env_tz = os.getenv("DEN_DEBRIEF_TZ_FILE", "").strip()
        if env_tz:
            tz_candidates.append(Path(env_tz))
        tz_candidates += [
            Path.home() / "den-debrief" / "den_timezones.csv",
            data_path / "den_debrief" / "private" / "den_timezones.csv",
            data_path / "den_debrief" / "den_timezones.csv",
            ROOT / "utils" / "den_debrief" / "den_timezones.csv",
        ]
        tz_file = next((p for p in tz_candidates if p and p.is_file()), None)
        if tz_file is not None:
            try:
                import csv
                with tz_file.open(encoding="utf-8", newline="") as f:
                    for row in csv.DictReader(f):
                        if str(row.get("user_id") or row.get("id") or "").strip() == user_id:
                            result["debrief"]["timezone"] = row.get("timezone") or row.get("tz") or row.get("tz_name") or None
                            result["debrief"]["timezone_source"] = str(tz_file)
                            break
            except Exception:
                pass
        # debrief DB user presence
        ddb = _open_readonly(debrief_db_path)
        if ddb is not None:
            try:
                if ddb.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone():
                    row = ddb.execute("SELECT * FROM users WHERE id=? LIMIT 1", (user_id,)).fetchone()
                    if row:
                        result["debrief"]["db_user"] = dict(row)
            except sqlite3.OperationalError:
                pass
            finally:
                ddb.close()
        # page availability
        try:
            folder = _debrief_dir()
            pages = _debrief_pages(folder) if folder else {}
            result["debrief"]["page_available"] = user_id in pages
        except Exception:
            pages = {}

        # debrief progress (server + personal) + N's final message access
        try:
            from utils.arcade.store import cmd as redis_command
            from utils.arcade.store import load as redis_load
            years = redis_command("SMEMBERS", "debrief:years") or []
            valid_years = [int(y) for y in years if str(y).isdigit() and 2020 <= int(y) <= 2100]
            year = max(valid_years, default=datetime.now().year)
            raw_record = redis_command("GET", f"debrief:p:{year}:{user_id}")
            rec = json.loads(raw_record) if raw_record else {}
            if not isinstance(rec, dict):
                rec = {}
            progress = {}
            for view in ("server", "personal"):
                rp = rec.get(view)
                if isinstance(rp, dict):
                    slide, total = rp.get("slide"), rp.get("total")
                    if isinstance(slide, int) and isinstance(total, int) and 0 <= slide <= total <= 1000 and total:
                        progress[view] = {
                            "slide": slide, "total": total,
                            "completed": slide >= total,
                            "progress_percent": round(slide / total * 100),
                        }
                    else:
                        progress[view] = None
                else:
                    progress[view] = None
            combined = None
            personal = progress.get("personal")
            server = progress.get("server")
            if personal and server:
                combined = {
                    "slide": personal["slide"] + server["slide"],
                    "total": personal["total"] + server["total"],
                    "completed": personal["completed"] and server["completed"],
                    "progress_percent": round((personal["slide"] + server["slide"]) / (personal["total"] + server["total"]) * 100),
                }
            elif personal or server:
                combined = personal or server
            result["debrief"]["progress"] = {
                "year": year,
                "server": server,
                "personal": personal,
                "combined": combined,
                "updated_at": rec.get("updated_at"),
            }

            final_access = False
            for key in (f"debrief:final:{year}", "debrief:final", "debrief:n_final", "debrief:final_message"):
                try:
                    val = redis_command("SISMEMBER", key, user_id)
                except Exception:
                    val = None
                if val:
                    final_access = True
                    break
            if not final_access:
                drec = redis_load("debrief")
                if isinstance(drec, dict):
                    for k in ("final_message_ids", "n_final_ids", "final_ids", "n_final_message_ids"):
                        ids = drec.get(k) or []
                        if isinstance(ids, list) and str(user_id) in {str(x) for x in ids}:
                            final_access = True
                            break
            result["debrief"]["n_final_message_access"] = final_access
        except Exception as exc:
            result["debrief"]["progress"] = None
            result["debrief"]["n_final_message_access"] = None
            result["notes"].append(f"Debrief progress unavailable: {exc}")

        # resolve channel names
        channel_ids = {str(r["channel_id"]) for r in result["analytics"]["top_channels"] if r.get("channel_id")}
        channel_ids |= {str(r["channel_id"]) for r in result["analytics"]["recent_events"] if r.get("channel_id")}
        if channel_ids:
            _, channel_names = _resolve_names(guild_id, set(), channel_ids)
            for r in result["analytics"]["top_channels"]:
                r["channel_name"] = channel_names.get(str(r.get("channel_id")))
            for r in result["analytics"]["recent_events"]:
                r["channel_name"] = channel_names.get(str(r.get("channel_id")))

        # compute last online from status changes
        last_online = None
        for sc in result["analytics"]["status_changes"]:
            if sc.get("to_status") in ("online", "idle", "dnd"):
                last_online = sc.get("timestamp")
                break
        result["analytics"]["last_online_seen"] = last_online

        return jsonify(result)

    @app.get("/api/members")
    def api_members():
        guild_id = _selected_guild_id()
        query = request.args.get("q", "").strip().casefold()[:100]

        async def get_members():
            guild = await _get_guild(guild_id)
            members = list(guild.members)
            matches = [
                member for member in members
                if not query
                or query in member.display_name.casefold()
                or query in member.name.casefold()
                or query in str(member.id)
            ]
            if query.isdigit() and not any(str(member.id) == query for member in matches):
                try:
                    member = await guild.fetch_member(int(query))
                    matches.append(member)
                except discord.NotFound:
                    pass
            matches.sort(key=lambda member: member.display_name.casefold())
            roles = [
                {
                    "id": str(role.id),
                    "name": role.name,
                    "assignable": role.is_assignable() and not role.permissions.administrator,
                }
                for role in guild.roles
                if role != guild.default_role and not role.managed
            ]
            return {
                "guild": {
                    "id": str(guild.id),
                    "name": guild.name,
                    "icon_url": str(guild.icon.url) if getattr(guild, "icon", None) else None,
                },
                "cached_member_count": len(members),
                "members": [
                    {
                        "id": str(member.id),
                        "name": member.name,
                        "display_name": member.display_name,
                        "bot": member.bot,
                        "avatar_url": str(member.display_avatar.url) if getattr(member, "display_avatar", None) else None,
                        "joined_at": member.joined_at.isoformat() if member.joined_at else None,
                        "roles": [{"id": str(role.id), "name": role.name} for role in member.roles if role != guild.default_role],
                    }
                    for member in matches[:200]
                ],
                "roles": roles,
            }

        return jsonify(_run_discord(get_members()))

    @app.post("/api/members/<member_id>/roles")
    def update_member_roles(member_id: str):
        payload = request.get_json(silent=True) or {}
        user_id = _validate_id(member_id, "member ID")
        role_id = _validate_id(payload.get("role_id"), "role ID")
        action = payload.get("action")
        if action not in {"add", "remove"}:
            raise DashboardError("Role action must be add or remove.")
        guild_id = _selected_guild_id(payload)
        reason = _required_text(payload.get("reason", "Managed from dashboard"), "Reason", 400)

        async def change_role():
            guild = await _get_guild(guild_id)
            member = guild.get_member(user_id)
            role = guild.get_role(role_id)
            bot_member = guild.me
            if member is None or role is None:
                raise DashboardError("Member or role was not found in the selected server.", 404)
            if bot_member is None or not bot_member.guild_permissions.manage_roles:
                raise DashboardError("The bot lacks permission to manage roles.", 403)
            if not role.is_assignable() or role.permissions.administrator:
                raise DashboardError("The bot cannot safely assign or remove this role.", 403)
            if action == "add":
                await member.add_roles(role, reason=f"Dashboard admin: {reason}")
            else:
                await member.remove_roles(role, reason=f"Dashboard admin: {reason}")
            return {"member": member.display_name, "role": role.name}

        result = _run_discord(change_role())
        _audit(f"role_{action}", f"{user_id}:{role_id}", reason)
        return jsonify(result)

    @app.post("/api/members/<member_id>/action")
    def member_action(member_id: str):
        payload = request.get_json(silent=True) or {}
        user_id = _validate_id(member_id, "member ID")
        action = payload.get("action")
        if action not in {"timeout", "clear_timeout", "kick", "ban"}:
            raise DashboardError("Unsupported member action.")
        if action in {"kick", "ban"} and str(payload.get("confirm_id", "")) != str(user_id):
            raise DashboardError("Confirmation must exactly match the member ID.")
        guild_id = _selected_guild_id(payload)
        reason = _required_text(payload.get("reason"), "Reason", 400)
        minutes = None
        if action == "timeout":
            try:
                minutes = int(payload.get("minutes", 0))
            except (TypeError, ValueError) as exc:
                raise DashboardError("Timeout duration must be a number.") from exc
            if not 1 <= minutes <= 40_320:
                raise DashboardError("Timeout duration must be between 1 minute and 28 days.")

        async def perform_action():
            guild = await _get_guild(guild_id)
            member = guild.get_member(user_id)
            if member is None:
                try:
                    member = await guild.fetch_member(user_id)
                except discord.NotFound as exc:
                    raise DashboardError("Member was not found in the selected server.", 404) from exc
            bot_member = guild.me
            if bot_member is None or member.id == guild.owner_id or member.top_role >= bot_member.top_role:
                raise DashboardError("The bot cannot manage this member due to role hierarchy.", 403)
            if action == "timeout":
                if not bot_member.guild_permissions.moderate_members:
                    raise DashboardError("The bot lacks permission to timeout members.", 403)
                await member.timeout(timedelta(minutes=minutes), reason=f"Dashboard admin: {reason}")
            elif action == "clear_timeout":
                if not bot_member.guild_permissions.moderate_members:
                    raise DashboardError("The bot lacks permission to manage timeouts.", 403)
                await member.timeout(None, reason=f"Dashboard admin: {reason}")
            elif action == "kick":
                if not bot_member.guild_permissions.kick_members:
                    raise DashboardError("The bot lacks permission to kick members.", 403)
                await member.kick(reason=f"Dashboard admin: {reason}")
            else:
                if not bot_member.guild_permissions.ban_members:
                    raise DashboardError("The bot lacks permission to ban members.", 403)
                await member.ban(reason=f"Dashboard admin: {reason}", delete_message_seconds=0)
            return {"member": member.display_name, "action": action}

        result = _run_discord(perform_action())
        _write_modlog(guild_id, action, user_id, reason)
        _audit(action, str(user_id), reason)
        return jsonify(result)

    @app.get("/api/analytics")
    def api_analytics():
        guild_id = _selected_guild_id()
        data_path = app.config["DATA_PATH"]
        analytics_path = data_path / "analytics.db"
        leveling_path = data_path / "leveling.db"
        result: dict[str, Any] = {
            "guild_id": guild_id,
            "summary": {"users": 0, "messages": 0, "channels": 0, "events": 0},
            "top_users": [],
            "top_channels": [],
            "busy_hours": [],
            "games": [],
            "levels": [],
        }
        analytics = _open_readonly(analytics_path)
        if analytics is None:
            raise DashboardError("Analytics database is not initialized.", 503)
        try:
            row = analytics.execute(
                "SELECT COUNT(*) AS users, COALESCE(SUM(message_count), 0) AS messages FROM users WHERE guild_id = ?",
                (guild_id,),
            ).fetchone()
            result["summary"] = {
                **dict(row),
                "channels": analytics.execute(
                    "SELECT COUNT(DISTINCT channel_id) FROM channel_activity WHERE guild_id = ?",
                    (guild_id,),
                ).fetchone()[0],
                "events": analytics.execute(
                    "SELECT COUNT(*) FROM event_log WHERE guild_id = ?",
                    (guild_id,),
                ).fetchone()[0]
                if analytics.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'event_log'"
                ).fetchone()
                else 0,
            }
            result["top_users"] = _json_rows(analytics.execute(
                "SELECT user_id, message_count, last_active FROM users WHERE guild_id = ? ORDER BY message_count DESC LIMIT 10",
                (guild_id,),
            ).fetchall())
            result["top_channels"] = _json_rows(analytics.execute(
                """SELECT channel_id, SUM(count) AS messages
                   FROM channel_activity WHERE guild_id = ?
                   GROUP BY channel_id ORDER BY messages DESC LIMIT 10""",
                (guild_id,),
            ).fetchall())
            result["busy_hours"] = _json_rows(analytics.execute(
                "SELECT hour, count FROM server_hours WHERE guild_id = ? ORDER BY hour",
                (guild_id,),
            ).fetchall())
            result["games"] = _json_rows(analytics.execute(
                """SELECT game, SUM(count) AS plays FROM games WHERE guild_id = ?
                   GROUP BY game ORDER BY plays DESC LIMIT 10""",
                (guild_id,),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("Analytics tables are not ready yet.", 503) from exc
        finally:
            analytics.close()
        levels = _open_readonly(leveling_path)
        if levels is None:
            raise DashboardError("Leveling database is not initialized.", 503)
        try:
            result["levels"] = _json_rows(levels.execute(
                """SELECT user_id, level, xp FROM leveling WHERE guild_id = ?
                   ORDER BY level DESC, xp DESC LIMIT 10""",
                (guild_id,),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("Leveling tables are not ready yet.", 503) from exc
        finally:
            levels.close()
        member_ids = {
            str(row["user_id"])
            for key in ("top_users", "levels")
            for row in result[key]
        }
        channel_ids = {str(row["channel_id"]) for row in result["top_channels"]}
        member_names, channel_names = _resolve_names(guild_id, member_ids, channel_ids)
        for key in ("top_users", "levels"):
            for row in result[key]:
                row["member_name"] = member_names.get(str(row["user_id"]))
        for row in result["top_channels"]:
            row["channel_name"] = channel_names.get(str(row["channel_id"]))
        return jsonify(result)

    @app.get("/api/analytics/details")
    def api_analytics_details():
        guild_id = _selected_guild_id()
        dataset = request.args.get("dataset", "members")
        try:
            limit = max(1, min(int(request.args.get("limit", "100")), 200))
            offset = max(0, min(int(request.args.get("offset", "0")), 10_000_000))
        except ValueError as exc:
            raise DashboardError("Analytics pagination values must be numeric.") from exc
        query = request.args.get("q", "").strip()[:100]
        datasets = {
            "members": {
                "path": "analytics.db",
                "base": "SELECT user_id, message_count, last_active FROM users WHERE guild_id = ?",
                "order": "message_count DESC, user_id",
                "search": ("user_id", "message_count", "last_active"),
                "columns": ("member_name", "user_id", "message_count", "last_active"),
            },
            "channels": {
                "path": "analytics.db",
                "base": """SELECT channel_id, SUM(count) AS message_count FROM channel_activity
                           WHERE guild_id = ? GROUP BY channel_id""",
                "order": "message_count DESC, channel_id",
                "search": ("channel_id", "message_count"),
                "columns": ("channel_name", "channel_id", "message_count"),
            },
            "member_hours": {
                "path": "analytics.db",
                "base": "SELECT user_id, hour, count FROM user_hours WHERE guild_id = ?",
                "order": "user_id, hour",
                "search": ("user_id", "hour", "count"),
                "columns": ("member_name", "user_id", "hour", "count"),
            },
            "server_hours": {
                "path": "analytics.db",
                "base": "SELECT hour, count FROM server_hours WHERE guild_id = ?",
                "order": "hour",
                "search": ("hour", "count"),
                "columns": ("hour", "count"),
            },
            "status_changes": {
                "path": "analytics.db",
                "base": """SELECT user_id, timestamp, from_status, to_status
                           FROM status_changes WHERE guild_id = ?""",
                "order": "timestamp DESC",
                "search": ("user_id", "timestamp", "from_status", "to_status"),
                "columns": ("member_name", "user_id", "timestamp", "from_status", "to_status"),
            },
            "games": {
                "path": "analytics.db",
                "base": "SELECT user_id, game, count FROM games WHERE guild_id = ?",
                "order": "count DESC, game",
                "search": ("user_id", "game", "count"),
                "columns": ("member_name", "user_id", "game", "count"),
            },
            "leveling": {
                "path": "leveling.db",
                "base": "SELECT user_id, level, xp FROM leveling WHERE guild_id = ?",
                "order": "level DESC, xp DESC, user_id",
                "search": ("user_id", "level", "xp"),
                "columns": ("member_name", "user_id", "level", "xp"),
            },
        }
        spec = datasets.get(dataset)
        if spec is None:
            raise DashboardError("Choose a supported analytics dataset.")
        db = _open_readonly(app.config["DATA_PATH"] / spec["path"])
        if db is None:
            raise DashboardError(f"The {dataset.replace('_', ' ')} data store is not initialized yet.", 503)
        try:
            base = spec["base"]
            filters = []
            params: list[Any] = [guild_id]
            if query:
                filters.append("(" + " OR ".join(
                    f"CAST({column} AS TEXT) LIKE ?" for column in spec["search"]
                ) + ")")
                params.extend([f"%{query}%"] * len(spec["search"]))
            where = f"WHERE {' AND '.join(filters)}" if filters else ""
            total = db.execute(
                f"SELECT COUNT(*) AS count FROM ({base}) AS dataset {where}",
                tuple(params),
            ).fetchone()["count"]
            rows = _json_rows(db.execute(
                f"""SELECT * FROM ({base}) AS dataset {where}
                    ORDER BY {spec["order"]} LIMIT ? OFFSET ?""",
                (*params, limit, offset),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError(f"The {dataset.replace('_', ' ')} tables are not ready yet.", 503) from exc
        finally:
            db.close()
        member_ids = {str(row["user_id"]) for row in rows if row.get("user_id")}
        channel_ids = {str(row["channel_id"]) for row in rows if row.get("channel_id")}
        member_names, channel_names = _resolve_names(guild_id, member_ids, channel_ids)
        member_profiles = _resolve_member_profiles(guild_id, member_ids)
        for row in rows:
            if row.get("user_id"):
                row["member_name"] = member_names.get(str(row["user_id"]))
                row["avatar_url"] = member_profiles.get(str(row["user_id"]), {}).get("avatar_url")
            if row.get("channel_id"):
                row["channel_name"] = channel_names.get(str(row["channel_id"]))
        return jsonify({
            "dataset": dataset,
            "columns": spec["columns"],
            "rows": rows,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(rows) < total,
        })

    @app.post("/api/leveling/<member_id>")
    def update_leveling(member_id: str):
        payload = request.get_json(silent=True) or {}
        user_id = _validate_id(member_id, "member ID")
        guild_id = _selected_guild_id(payload)
        action = payload.get("action")
        if action not in {"set", "add_xp", "remove_xp", "grant_levels", "revoke_levels"}:
            raise DashboardError("Choose a supported leveling action.")

        def read_integer(key: str, minimum: int, maximum: int) -> int:
            value = payload.get(key)
            if isinstance(value, bool):
                raise DashboardError(f"{key.replace('_', ' ').capitalize()} must be a whole number.")
            try:
                number = int(value)
            except (TypeError, ValueError) as exc:
                raise DashboardError(f"{key.replace('_', ' ').capitalize()} must be a whole number.") from exc
            if number < minimum or number > maximum:
                raise DashboardError(f"{key.replace('_', ' ').capitalize()} must be between {minimum} and {maximum}.")
            return number

        amount = None
        level = None
        xp = None
        if action == "set":
            level = read_integer("level", 1, 100_000)
            xp = read_integer("xp", 0, 10_000_000_000)
            xp_needed = 75 + 100 * (level - 1)
            if xp >= xp_needed:
                raise DashboardError(f"XP for level {level} must be below {xp_needed}.")
        else:
            maximum = 10_000_000_000 if action.endswith("_xp") else 100_000
            amount = read_integer("amount", 1, maximum)

        async def verify_member():
            guild = await _get_guild(guild_id)
            member = guild.get_member(user_id)
            if member is None:
                try:
                    member = await guild.fetch_member(user_id)
                except discord.NotFound as exc:
                    raise DashboardError("Member was not found in the selected server.", 404) from exc
            return member.display_name

        member_name = _run_discord(verify_member())
        db_path = app.config["DATA_PATH"] / "leveling.db"
        with _transaction(db_path, timeout=10) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS leveling (
                    guild_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    level INTEGER NOT NULL DEFAULT 1,
                    xp INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (guild_id, user_id)
                )
            """)
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT level, xp FROM leveling WHERE guild_id = ? AND user_id = ?",
                (guild_id, str(user_id)),
            ).fetchone()
            current_level = row["level"] if row else 1
            current_xp = row["xp"] if row else 0
            new_level = current_level
            new_xp = current_xp

            if action == "set":
                new_level, new_xp = level, xp
            elif action in {"add_xp", "remove_xp"}:
                if action == "add_xp":
                    new_xp += amount
                else:
                    total_xp = sum(75 + 100 * (index - 1) for index in range(1, new_level)) + new_xp
                    total_xp = max(0, total_xp - amount)
                    new_level, new_xp = 1, total_xp
                while new_xp >= 75 + 100 * (new_level - 1):
                    new_xp -= 75 + 100 * (new_level - 1)
                    new_level += 1
            elif action == "grant_levels":
                new_level += amount
                new_xp = 0
            else:
                new_level = max(1, new_level - amount)
                new_xp = 0

            db.execute(
                """INSERT INTO leveling (guild_id, user_id, level, xp) VALUES (?, ?, ?, ?)
                   ON CONFLICT(guild_id, user_id) DO UPDATE SET level = excluded.level, xp = excluded.xp""",
                (guild_id, str(user_id), new_level, new_xp),
            )
        _audit(f"leveling_{action}", str(user_id), f"{member_name}: level {new_level}, {new_xp} XP")
        _record_dashboard_event(
            guild_id,
            f"dashboard_leveling_{action}",
            {"member_name": member_name, "level": new_level, "xp": new_xp, "amount": amount},
            actor_id=None,
            target_id=str(user_id),
        )
        return jsonify({"member_name": member_name, "level": new_level, "xp": new_xp})

    @app.get("/api/moderation")
    def api_moderation():
        guild_id = _selected_guild_id()
        db = _open_readonly(app.config["DATA_PATH"] / "bot.db")
        if db is None:
            raise DashboardError("Moderation database is not initialized.", 503)
        try:
            modlogs = _json_rows(db.execute(
                """SELECT case_id, action, user_id, moderator_id, reason, duration, timestamp
                   FROM modlogs WHERE guild_id = ? ORDER BY id DESC LIMIT 100""",
                (guild_id,),
            ).fetchall())
            warnings = _json_rows(db.execute(
                """SELECT id, guild_id, user_id, reason, moderator_id, timestamp
                   FROM warnings WHERE guild_id = ? ORDER BY id DESC LIMIT 100""",
                (guild_id,),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("Moderation tables are not ready yet.", 503) from exc
        finally:
            db.close()
        member_ids = {
            str(row["user_id"])
            for rows in (modlogs, warnings)
            for row in rows
        }
        member_ids.update(
            str(row["moderator_id"])
            for row in modlogs
            if row["moderator_id"] not in (0, "0", None)
        )
        member_names, _ = _resolve_names(guild_id, member_ids)
        for row in [*modlogs, *warnings]:
            row["member_name"] = member_names.get(str(row["user_id"]))
        for row in modlogs:
            row["moderator_name"] = (
                "Dashboard admin"
                if row["moderator_id"] in (0, "0")
                else member_names.get(str(row["moderator_id"]))
            )
        audit_db = _open_readonly(app.config["DATA_PATH"] / "dashboard_audit.db")
        audit = []
        if audit_db is not None:
            try:
                audit = _json_rows(audit_db.execute(
                    "SELECT timestamp, action, target, details FROM dashboard_audit ORDER BY id DESC LIMIT 100"
                ).fetchall())
            finally:
                audit_db.close()
        return jsonify({"modlogs": modlogs, "warnings": warnings, "audit": audit})

    @app.post("/api/moderation/warnings")
    def create_warning():
        payload = request.get_json(silent=True) or {}
        guild_id = _selected_guild_id(payload)
        user_id = _validate_id(payload.get("user_id"), "member ID")
        reason = _required_text(payload.get("reason"), "Reason", 500)
        db_path = app.config["DATA_PATH"] / "bot.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with _transaction(db_path, timeout=10) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    timestamp TEXT NOT NULL
                )"""
            )
            db.execute(
                "INSERT INTO warnings (guild_id, user_id, reason, moderator_id, timestamp) VALUES (?, ?, ?, 0, ?)",
                (guild_id, str(user_id), reason, datetime.now(timezone.utc).isoformat()),
            )
        _write_modlog(guild_id, "warn", user_id, reason)
        _audit("warning_created", str(user_id), reason)
        return jsonify({"created": True}), 201

    @app.get("/api/moderation/bans")
    def api_bans():
        guild_id = _selected_guild_id()

        async def get_bans():
            guild = await _get_guild(guild_id)
            entries = []
            async for entry in guild.bans(limit=100):
                entries.append({"id": str(entry.user.id), "name": str(entry.user), "reason": entry.reason or ""})
            return entries

        return jsonify(_run_discord(get_bans()))

    @app.post("/api/moderation/unban")
    def unban_member():
        payload = request.get_json(silent=True) or {}
        user_id = _validate_id(payload.get("user_id"), "member ID")
        if str(payload.get("confirm_id", "")) != str(user_id):
            raise DashboardError("Confirmation must exactly match the member ID.")
        guild_id = _selected_guild_id(payload)
        reason = _required_text(payload.get("reason"), "Reason", 400)

        async def perform_unban():
            guild = await _get_guild(guild_id)
            if guild.me is None or not guild.me.guild_permissions.ban_members:
                raise DashboardError("The bot lacks permission to unban members.", 403)
            await guild.unban(discord.Object(id=user_id), reason=f"Dashboard admin: {reason}")
            return {"user_id": str(user_id), "action": "unban"}

        result = _run_discord(perform_unban())
        _write_modlog(guild_id, "unban", user_id, reason)
        _audit("unban", str(user_id), reason)
        return jsonify(result)

    @app.get("/api/tickets")
    def api_tickets():
        guild_id = _selected_guild_id()
        db = _open_readonly(app.config["DATA_PATH"] / "tickets.db")
        if db is None:
            raise DashboardError("Ticket database is not initialized.", 503)
        try:
            rows = _json_rows(db.execute(
                """SELECT ticket_id, guild_id, channel_id, owner_id, created_at, closed_at
                   FROM tickets WHERE guild_id = ? ORDER BY ticket_id DESC LIMIT 200""",
                (int(guild_id),),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("Ticket tables are not ready yet.", 503) from exc
        finally:
            db.close()
        member_ids = {str(row["owner_id"]) for row in rows}
        channel_ids = {str(row["channel_id"]) for row in rows}
        member_names, channel_names = _resolve_names(guild_id, member_ids, channel_ids)
        for row in rows:
            row["owner_name"] = member_names.get(str(row["owner_id"]))
            row["channel_name"] = channel_names.get(str(row["channel_id"]))
        return jsonify({"tickets": rows})

    @app.post("/api/tickets/<ticket_id>/close")
    def close_ticket(ticket_id: str):
        payload = request.get_json(silent=True) or {}
        parsed_id = _validate_id(ticket_id, "ticket ID")
        if str(payload.get("confirm_id", "")) != str(parsed_id):
            raise DashboardError("Confirmation must exactly match the ticket ID.")
        db_path = app.config["DATA_PATH"] / "tickets.db"
        if not db_path.is_file():
            raise DashboardError("Ticket database was not found.", 404)
        with _transaction(db_path, timeout=5) as db:
            db.row_factory = sqlite3.Row
            ticket = db.execute(
                "SELECT ticket_id, guild_id, channel_id, closed_at FROM tickets WHERE ticket_id = ?",
                (parsed_id,),
            ).fetchone()
        if ticket is None or ticket["closed_at"]:
            raise DashboardError("Ticket was not found or is already closed.", 404)
        guild_id = str(ticket["guild_id"])
        channel_id = int(ticket["channel_id"])

        async def delete_channel():
            guild = await _get_guild(guild_id)
            channel = guild.get_channel(channel_id)
            if channel is None:
                return False
            if guild.me is None or not guild.me.guild_permissions.manage_channels:
                raise DashboardError("The bot lacks permission to close ticket channels.", 403)
            await channel.delete(reason="Closed from the local admin dashboard")
            return True

        _run_discord(delete_channel())
        with _transaction(db_path, timeout=5) as db:
            db.execute(
                "UPDATE tickets SET closed_at = ? WHERE ticket_id = ? AND closed_at IS NULL",
                (datetime.now(timezone.utc).isoformat(), parsed_id),
            )
        _audit("ticket_closed", str(parsed_id), f"Channel {channel_id}")
        return jsonify({"closed": True})

    @app.get("/api/stickies")
    def api_stickies():
        db = _open_readonly(app.config["DATA_PATH"] / "sticky.db")
        if db is None:
            return jsonify({"stickies": []})
        try:
            rows = _json_rows(db.execute(
                """SELECT channel_id, message_id, content, last_activity
                   FROM sticky_messages ORDER BY channel_id"""
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("Sticky-message data is not ready yet.", 503) from exc
        finally:
            db.close()
        guild_id = _selected_guild_id()
        _, channel_names = _resolve_names(guild_id, channel_ids=(row["channel_id"] for row in rows))
        stickies = []
        for row in rows:
            channel_name = channel_names.get(str(row["channel_id"]))
            if channel_name is None:
                continue
            row["channel_name"] = channel_name
            row["guild_id"] = guild_id
            row["jump_url"] = f"https://discord.com/channels/{guild_id}/{row['channel_id']}/{row['message_id']}"
            stickies.append(row)
        return jsonify({"stickies": stickies})

    @app.put("/api/stickies/<channel_id>")
    def save_sticky(channel_id: str):
        payload = request.get_json(silent=True) or {}
        parsed_channel_id = _validate_id(channel_id, "channel ID")
        guild_id = _selected_guild_id(payload)
        content = _required_text(payload.get("content"), "Sticky message", 2000)

        async def persist_sticky():
            guild = await _get_guild(guild_id)
            channel = guild.get_channel(parsed_channel_id)
            sticky_cog = _require_bot().get_cog("Sticky")
            if sticky_cog is None:
                raise DashboardError("The Sticky cog is not loaded.", 503)
            if channel is None or channel.guild.id != int(guild_id):
                raise DashboardError("Channel was not found in the selected server.", 404)
            bot_member = guild.me
            if bot_member is None or not channel.permissions_for(bot_member).send_messages:
                raise DashboardError("The bot cannot send messages in this channel.", 403)
            sticky_cog._invalidate(str(parsed_channel_id))
            existing = sticky_cog.db.get(str(parsed_channel_id))
            message = None
            if existing:
                try:
                    message = await channel.fetch_message(existing["message_id"])
                except discord.NotFound:
                    message = None
            if message:
                await message.edit(content=content)
            else:
                message = await channel.send(content)
            sticky_cog.db.set(str(parsed_channel_id), message.id, content)
            sticky_cog.sticky_messages[str(parsed_channel_id)] = message
            return {"channel_name": channel.name, "message_id": str(message.id)}

        result = _run_discord(persist_sticky())
        _audit("sticky_saved", str(parsed_channel_id), f"Updated sticky in #{result['channel_name']}")
        _record_dashboard_event(
            guild_id,
            "dashboard_sticky_saved",
            {"content": content, "channel_name": result["channel_name"]},
            channel_id=str(parsed_channel_id),
        )
        return jsonify(result)

    @app.delete("/api/stickies/<channel_id>")
    def delete_sticky(channel_id: str):
        payload = request.get_json(silent=True) or {}
        parsed_channel_id = _validate_id(channel_id, "channel ID")
        guild_id = _selected_guild_id(payload)

        async def remove_sticky():
            guild = await _get_guild(guild_id)
            channel = guild.get_channel(parsed_channel_id)
            sticky_cog = _require_bot().get_cog("Sticky")
            if sticky_cog is None:
                raise DashboardError("The Sticky cog is not loaded.", 503)
            existing = sticky_cog.db.get(str(parsed_channel_id))
            if existing is None:
                raise DashboardError("No sticky message is configured for this channel.", 404)
            if channel is not None:
                try:
                    message = await channel.fetch_message(existing["message_id"])
                    await message.delete()
                except discord.NotFound:
                    pass
            sticky_cog._invalidate(str(parsed_channel_id))
            sticky_cog.db.remove(str(parsed_channel_id))
            sticky_cog.sticky_messages.pop(str(parsed_channel_id), None)
            return {"channel_name": channel.name if channel else str(parsed_channel_id)}

        result = _run_discord(remove_sticky())
        _audit("sticky_removed", str(parsed_channel_id), f"Removed sticky from #{result['channel_name']}")
        _record_dashboard_event(
            guild_id,
            "dashboard_sticky_removed",
            {"channel_name": result["channel_name"]},
            channel_id=str(parsed_channel_id),
        )
        return jsonify({"removed": True})

    @app.get("/api/fireboard")
    def api_fireboard():
        guild_id = _selected_guild_id()
        db = _open_readonly(app.config["DATA_PATH"] / "bot.db")
        if db is None:
            return jsonify({"entries": [], "leaderboard": []})
        try:
            rows = _json_rows(db.execute(
                """SELECT m.message_id, m.repost_id, m.channel_id, m.reaction_type, m.attachments,
                          m.guild_id, m.author_id, m.content, m.created_at,
                          COUNT(s.user_id) AS fires
                   FROM fireboard_messages m
                   LEFT JOIN fireboard_stats s ON s.message_id = m.message_id
                   GROUP BY m.message_id ORDER BY m.message_id DESC LIMIT 200"""
            ).fetchall())
            leaderboard = _json_rows(db.execute(
                """SELECT s.user_id, COUNT(*) AS fires
                   FROM fireboard_stats s
                   JOIN fireboard_messages m ON m.message_id = s.message_id
                   WHERE m.guild_id = ? OR m.guild_id IS NULL
                   GROUP BY s.user_id ORDER BY fires DESC LIMIT 100""",
                (guild_id,),
            ).fetchall())
        except sqlite3.OperationalError as exc:
            raise DashboardError("Fireboard data is not ready yet.", 503) from exc
        finally:
            db.close()
        author_ids = {str(row["author_id"]) for row in rows if row["author_id"]}
        channel_ids = {str(row["channel_id"]) for row in rows if row["channel_id"]}
        reactor_ids = {str(row["user_id"]) for row in leaderboard}
        member_names, channel_names = _resolve_names(guild_id, author_ids | reactor_ids, channel_ids)
        member_profiles = _resolve_member_profiles(guild_id, author_ids | reactor_ids)
        entries = []
        for row in rows:
            if row["guild_id"] not in (None, guild_id):
                continue
            row["guild_id"] = guild_id
            row["channel_name"] = channel_names.get(str(row["channel_id"]))
            row["author_name"] = member_names.get(str(row["author_id"])) if row["author_id"] else None
            row["author_avatar_url"] = member_profiles.get(str(row["author_id"]), {}).get("avatar_url") if row["author_id"] else None
            row["attachments"] = json.loads(row["attachments"]) if row["attachments"] else []
            row["jump_url"] = f"https://discord.com/channels/{guild_id}/{row['channel_id']}/{row['message_id']}"
            entries.append(row)
        for row in leaderboard:
            row["member_name"] = member_names.get(str(row["user_id"]))
            row["avatar_url"] = member_profiles.get(str(row["user_id"]), {}).get("avatar_url")
        return jsonify({"entries": entries, "leaderboard": leaderboard})

    @app.post("/api/fireboard/<message_id>/remove")
    def remove_fireboard_entry(message_id: str):
        payload = request.get_json(silent=True) or {}
        parsed_message_id = _validate_id(message_id, "message ID")
        if str(payload.get("confirm_id", "")) != str(parsed_message_id):
            raise DashboardError("Confirmation must exactly match the fireboard message ID.")
        guild_id = _selected_guild_id(payload)

        async def remove_entry():
            guild = await _get_guild(guild_id)
            fireboard_cog = _require_bot().get_cog("Fireboard")
            if fireboard_cog is None:
                raise DashboardError("The Fireboard cog is not loaded.", 503)
            record = fireboard_cog.db.get_message(parsed_message_id)
            if record is None or record["guild_id"] not in (None, guild_id):
                raise DashboardError("Fireboard entry was not found in the selected server.", 404)
            settings = _read_json(app.config["CONFIG_PATH"]).get("fireboard", {})
            board_channel = guild.get_channel(int(settings["channel_id"])) if settings.get("channel_id") else None
            if board_channel:
                try:
                    post = await board_channel.fetch_message(record["repost_id"])
                    await post.delete()
                except discord.NotFound:
                    pass
            fireboard_cog.db.delete_message(parsed_message_id)
            return {"message_id": str(parsed_message_id), "channel_id": str(record["channel_id"])}

        result = _run_discord(remove_entry())
        _audit("fireboard_removed", result["message_id"], "Removed from the fireboard")
        _record_dashboard_event(
            guild_id,
            "dashboard_fireboard_removed",
            {"message_id": result["message_id"]},
            channel_id=result["channel_id"],
        )
        return jsonify({"removed": True})

    @app.get("/api/audit")
    def api_audit():
        db = _open_readonly(app.config["DATA_PATH"] / "dashboard_audit.db")
        if db is None:
            return jsonify({"events": []})
        try:
            rows = _json_rows(db.execute(
                "SELECT timestamp, action, target, details FROM dashboard_audit ORDER BY id DESC LIMIT 100"
            ).fetchall())
        finally:
            db.close()
        return jsonify({"events": rows})

    return app


def start_dashboard(bot: Any):
    password = os.getenv("DASHBOARD_PASSWORD", "")
    if password and len(password) < 16:
        logger.warning(
            "Dashboard disabled: DASHBOARD_PASSWORD must be at least 16 characters."
        )
        return None
    configured_secret = os.getenv("DASHBOARD_SECRET_KEY")
    if configured_secret and len(configured_secret) < 32:
        raise RuntimeError("DASHBOARD_SECRET_KEY must contain at least 32 characters.")
    host = os.getenv("DASHBOARD_HOST", "0.0.0.0")
    tailscale_only = not password and _is_tailscale_ip(host)
    if not password and not tailscale_only:
        logger.warning(
            "Dashboard disabled: passwordless access requires DASHBOARD_HOST to be the Pi's Tailscale IP."
        )
        return None
    try:
        port = int(os.getenv("DASHBOARD_PORT", "8080"))
    except ValueError as exc:
        raise RuntimeError("DASHBOARD_PORT must be a valid TCP port.") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("DASHBOARD_PORT must be between 1 and 65535.")

    cert_path = os.getenv("DASHBOARD_TLS_CERT", "")
    key_path = os.getenv("DASHBOARD_TLS_KEY", "")
    if bool(cert_path) != bool(key_path):
        raise RuntimeError("Set both DASHBOARD_TLS_CERT and DASHBOARD_TLS_KEY, or neither.")
    is_loopback = host.lower() == "localhost"
    if not is_loopback:
        try:
            import ipaddress

            is_loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            is_loopback = False
    if not is_loopback and not cert_path and password:
        raise RuntimeError("LAN dashboard access requires DASHBOARD_TLS_CERT and DASHBOARD_TLS_KEY.")
    ssl_context = None
    if cert_path:
        if not Path(cert_path).is_file() or not Path(key_path).is_file():
            raise RuntimeError("Dashboard TLS certificate and key must be existing files.")
        ssl_context = (cert_path, key_path)

    app = create_app(
        bot,
        loop=asyncio.get_running_loop(),
        password=password,
        secure_cookie=ssl_context is not None,
        tailscale_only=tailscale_only,
    )
    server = make_server(host, port, app, threaded=True, ssl_context=ssl_context)
    thread = threading.Thread(target=server.serve_forever, name="den-dashboard", daemon=True)
    thread.start()
    logger.info("Local admin dashboard listening on %s:%s", host, port)
    return server


app = create_app()


