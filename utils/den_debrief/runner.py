"""Run the Den Debrief from inside Botkisser (no second bot, no Mac).

Renders the debrief using the already-connected Discord bot/guild, exports the
page map, stages it for the arcade site, and optionally publishes to Vercel.

Intended to run on the Pi as part of the Botkisser process.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sqlite3
import subprocess as sp
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
BOT_ROOT = HERE.parent.parent


def _ensure_import_path() -> None:
    # den_debrief.py uses bare imports (den_words, den_geo, ...).
    p = str(HERE)
    if p not in sys.path:
        sys.path.insert(0, p)


def _env(name: str, default: str = "") -> str:
    return str(os.environ.get(name, default))


def default_db_path() -> Path:
    return Path(_env("DEN_DEBRIEF_DB", str(BOT_ROOT / "data" / "den_debrief" / "den_debrief.db")))


def default_out_dir() -> Path:
    return Path(_env("DEN_DEBRIEF_OUT", str(BOT_ROOT / "data" / "den_debrief" / "site")))


def sydney_now() -> datetime:
    return datetime.now(ZoneInfo("Australia/Sydney"))


def build_args(*, render_only: bool = False, year: int | None = None, rescan_days: int | None = None,
               review: bool = False) -> argparse.Namespace:
    _ensure_import_path()
    from den_debrief import load_env  # type: ignore

    load_env()
    # Also load bot .env if present (Botkisser usually already has it loaded).
    bot_env = BOT_ROOT / ".env"
    if bot_env.exists():
        load_env(bot_env)

    year = int(year) if year is not None else int(_env("DEN_DEBRIEF_YEAR", str(sydney_now().year)))
    tz = _env("DEN_TZ", "Australia/Sydney")
    guild = int(_env("DEN_DEBRIEF_GUILD") or _env("DISCORD_GUILD") or 0) or None
    bot_dir = _env("DEN_BOT_DIR") or str(BOT_ROOT)
    os.environ.setdefault("DEN_BOT_DIR", bot_dir)
    rescan_days = int(rescan_days) if rescan_days is not None else int(_env("DEN_RESCAN_DAYS", "7"))
    return argparse.Namespace(
        guild=guild,
        year=year,
        tz=tz,
        tz_file=_env("DEN_TZ_FILE") or (str(HERE / "den_timezones.csv") if (HERE / "den_timezones.csv").exists() else None),
        tz_db=_env("DEN_TZ_DB") or (str(BOT_ROOT / "data" / "bot.db") if (BOT_ROOT / "data" / "bot.db").exists() else "data/bot.db"),
        tz_min_confidence=_env("DEN_TZ_MIN_CONFIDENCE", "low"),
        db=default_db_path(),
        out=default_out_dir(),
        title=_env("DEN_DEBRIEF_TITLE", "Den Debrief"),
        founded=_env("DEN_DEBRIEF_FOUNDED", "2024-10-16"),
        lang=_env("DEN_LANG", "en"),
        tone=_env("DEN_DEBRIEF_TONE") or None,
        exclude=set(),
        workers=int(_env("DEN_DEBRIEF_WORKERS", "6")),
        no_ui=True,
        no_menu=True,
        ignore_categories=_env("DEN_IGNORE_CATEGORIES", "entrance,admin,staff,tickets,logs,moderation"),
        include_private=_env("DEN_INCLUDE_PRIVATE", "").lower() in {"1", "true", "yes"},
        public_threshold=float(_env("DEN_PUBLIC_THRESHOLD", "0.5")),
        no_quotes=_env("DEN_NO_QUOTES", "").lower() in {"1", "true", "yes"},
        no_globe=_env("DEN_NO_GLOBE", "").lower() in {"1", "true", "yes"},
        globe_optout=_env("DEN_GLOBE_OPTOUT", ""),
        no_presence=_env("DEN_NO_PRESENCE", "").lower() in {"1", "true", "yes"},
        presence_min_msgs=int(_env("DEN_PRESENCE_MIN_MSGS", "75")),
        presence_min_days=int(_env("DEN_PRESENCE_MIN_DAYS", "10")),
        presence_days_from=_env("DEN_PRESENCE_DAYS_FROM", "0"),
        presence_optout=_env("DEN_PRESENCE_OPTOUT", ""),
        min_msgs=int(_env("DEN_MIN_MSGS", "100")),
        rescan_days=rescan_days,
        render_only=render_only,
        no_first_scan=_env("DEN_NO_FIRST_SCAN", "").lower() in {"1", "true", "yes"},
        no_botlogs=_env("DEN_NO_BOTLOGS", "").lower() in {"1", "true", "yes"},
        bot_dir=bot_dir,
        xp_check=False,
        word_people=0,
        word_report=False,
        review=review,
        review_file=Path(_env("DEN_REVIEW_FILE")) if _env("DEN_REVIEW_FILE") else None,  # default: next to the DB
    )


def export_pages(out_dir: Path, db_path: Path) -> int:
    """Write pages.json mapping Discord user id -> token (like export_for_bot.py)."""
    if not (out_dir / "index.html").exists():
        raise FileNotFoundError(f"{out_dir}/index.html not found: render the debrief first")
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} not found")
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT id, token FROM users WHERE token IS NOT NULL").fetchall()
    finally:
        con.close()
    pages = {str(uid): tok for uid, tok in rows if (out_dir / "u" / f"{tok}.html").exists()}
    (out_dir / "pages.json").write_text(json.dumps(pages), encoding="utf-8")
    return len(pages)


def stage_to_store(out_dir: Path) -> dict:
    """Stage rendered output into the arcade site and update the debrief store record."""
    from utils.arcade.deploy import stage_debrief
    from utils.arcade.store import load

    try:
        stage_debrief(src_dir=str(out_dir))
    except SystemExit as e:
        raise RuntimeError(f"stage_debrief failed: {e}") from e
    return load("debrief")


def publish_vercel() -> str:
    """Run the full arcade deploy (stages + vercel publish). Returns stdout tail."""
    # Use the same module entrypoint as manual deploys.
    env = os.environ.copy()
    env.setdefault("DEBRIEF_DIR", str(default_out_dir()))
    r = sp.run(
        [sys.executable, "-m", "utils.arcade.deploy"],
        cwd=str(BOT_ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    if r.returncode:
        raise RuntimeError(f"deploy failed (exit {r.returncode}):\n{out[-4000:]}")
    return out[-2000:]


async def render_debrief(bot, *, render_only: bool = False, publish: bool = True, deploy_site: bool = False,
                         year: int | None = None, rescan_days: int | None = None, review_hook=None) -> dict:
    """Render (and optionally publish) the Den Debrief using the running bot.

    review_hook: optional `async def hook(db, args) -> bool|None`, awaited after the crawl and before the render
    (the Discord review walkthrough). Returning False cancels the render."""
    try:
        _ensure_import_path()
        from den_debrief import run_for_guild  # type: ignore

        args = build_args(render_only=render_only, year=year, rescan_days=rescan_days, review=review_hook is not None)
        if not args.guild:
            # Fall back to the first guild the bot is in.
            if bot.guilds:
                args.guild = bot.guilds[0].id
            else:
                raise RuntimeError("No DISCORD_GUILD configured and bot is in no guilds")

        guild = bot.get_guild(int(args.guild))
        if guild is None:
            try:
                guild = await bot.fetch_guild(int(args.guild))
            except Exception:
                guild = None
        if guild is None:
            raise RuntimeError(f"Bot is not in guild {args.guild}")

        args.out.mkdir(parents=True, exist_ok=True)
        args.db.parent.mkdir(parents=True, exist_ok=True)

        # Crawl uses Discord API (async) but the heavy render is offloaded to a thread.
        print("STAGE: Reading messages", flush=True)
        ok = await run_for_guild(guild, args, offload_render=True, review_hook=review_hook)
        if ok is False:
            return {"ok": False, "reason": "cancelled"}

        print("STAGE: Saving the page map", flush=True)
        page_count = await asyncio.to_thread(export_pages, args.out, args.db)
        result = {
            "ok": True,
            "guild": guild.id,
            "year": args.year,
            "out": str(args.out),
            "db": str(args.db),
            "pages": page_count,
        }

        if publish or deploy_site:
            print("STAGE: Staging pages", flush=True)
            # Stage first so the store/pages map is updated even if Vercel deploy fails.
            try:
                rec = await asyncio.to_thread(stage_to_store, args.out)
                result["staged"] = True
                result["release"] = rec.get("release")
                result["base"] = rec.get("base")
            except Exception as e:
                result["staged"] = False
                result["stage_error"] = str(e)

        if deploy_site:
            print("STAGE: Deploying to Vercel", flush=True)
            # Full Vercel deploy so static pages go live.
            try:
                result["deploy_output"] = await asyncio.to_thread(publish_vercel)
                result["deployed"] = True
            except Exception as e:
                result["deployed"] = False
                result["deploy_error"] = str(e)

        return result
    except SystemExit as e:
        raise RuntimeError(f"Debrief exited unexpectedly: {e}") from e
