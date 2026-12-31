"""Publish the games: venv/bin/python -m utils.arcade.deploy (uses the vercel and gh CLIs)

--release only applies config.json's "debrief" settings (release time, testers), live, without redeploying."""
import json, os, re, secrets, shutil, subprocess as sp, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KEYS = ("DISCORD_APP_ID", "DISCORD_CLIENT_SECRET", "ARCADE_SERVER_ID", "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN",
        "GEMINI_API_KEY", "GEMINI_MODEL", "GAME_TZ")
SITE = Path("data/arcade-site")

def sh(*cmd, text=None, check=True):
    r = sp.run(cmd, cwd=SITE, input=text, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"{' '.join(cmd[:3])} failed: {r.stderr or r.stdout}")
    return r

def debrief_settings(old):
    """config.json -> "debrief": {"release_at": "2026-12-25 00:00", "winter_start": "2026-12-13",
    "winter": true, "debug_user_ids": ["123..."]}. winter_start is the Sydney date lantern 1 wakes;
    "winter": false switches the Hearthwild gate off.
    release_at is Australia/Sydney wall-clock time; "" means open now. It must be there, so that a missing
    or mistyped setting stops the deploy instead of giving the surprise away."""
    try:
        cfg = json.loads(Path("config.json").read_text(encoding="utf-8-sig"))["debrief"]
        raw = str(cfg["release_at"]).strip()
        release = datetime.fromisoformat(raw).isoformat() if raw else ""
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f'Debrief: add "debrief": {{"release_at": "2026-12-25 00:00", "debug_user_ids": []}} to config.json '
                         f'({type(e).__name__}: {e})')
    if release:
        d = datetime.fromisoformat(release)
        d = d if d.tzinfo else d.replace(tzinfo=ZoneInfo("Australia/Sydney"))
        print(f"Debrief opens {d.astimezone(ZoneInfo('Australia/Sydney')):%a %d %b %Y %H:%M %Z}")
    else:
        print("Debrief release_at is empty: open to everyone now")
    return {"release": release, "debug_ids": [str(x) for x in cfg.get("debug_user_ids", [])],
            "winter": cfg.get("winter", True) is not False, "winter_start": str(cfg.get("winter_start") or "2026-12-13"),
            "debug_key": str(cfg.get("debug_key") or old.get("debug_key") or secrets.token_urlsafe(9))}

def test_link():
    """Printed after publishing: the countdown page with ?debug=<key>, which skips the wait in a browser."""
    from utils.arcade.store import load
    host, rec = Path("data/arcade_host.txt"), load("debrief")
    if host.exists() and rec.get("release"):
        print(f"Your test link: https://{host.read_text().strip()}/debrief/teaser.html?debug={rec['debug_key']}")

def set_release():
    from utils.arcade.store import load, save
    rec = load("debrief")
    if not rec.get("base"):
        raise SystemExit("Nothing staged yet: run a full deploy first")
    rec |= debrief_settings(rec)
    if rec["release"] and not (SITE / "debrief/teaser.html").exists():
        raise SystemExit("The published site has no countdown page: re-render, sync, then run a full deploy")
    save("debrief", rec)
    print("Live now")
    test_link()

def stage_debrief(src_dir=None):
    """Copy the synced/rendered den-debrief output into the site and publish who owns which page.

    The debrief can be rendered on the Mac and synced in, or rendered locally inside Botkisser.
    DEBRIEF_DIR (or src_dir) is the folder containing index.html, u/, assets/ and pages.json
    ({discord id: token}). The database and links.txt never leave the render machine.
    """
    raw = src_dir or os.getenv("DEBRIEF_DIR", "")
    candidates = [Path(raw).expanduser()] if raw else []
    # Local in-bot render output (Pi / inside Botkisser).
    candidates += [
        Path("data/den_debrief/site"),
        Path("utils/den_debrief/den-debrief"),
    ]
    src = None
    for cand in candidates:
        if (cand / "index.html").exists() and (cand / "pages.json").exists():
            src = cand
            break
    if src is None:
        print("Debrief skipped: no rendered output found "
              "(set DEBRIEF_DIR or render into data/den_debrief/site; needs index.html and pages.json)")
        return
    try:
        owners = json.loads((src / "pages.json").read_text())
    except ValueError as e:
        raise SystemExit(f"Debrief: pages.json is not valid JSON ({e}); re-run export_for_bot.py on the Mac")
    from utils.arcade.store import load, save
    old = load("debrief")
    settings = debrief_settings(old)
    if settings["release"] and not (src / "teaser.html").exists():
        raise SystemExit("Debrief: release_at is set but there is no teaser.html. Re-render and sync from the Mac first.")
    # The real pages sit in a folder with a random name, which the server only hands out once they are open.
    # Only the countdown page has a fixed address. The name is kept between deploys.
    base = old.get("base") or "r" + secrets.token_urlsafe(12)
    dest = SITE / "debrief" / base
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(src / "index.html", dest / "index.html")
    shutil.copytree(src / "u", dest / "u")
    if (src / "assets").exists():
        shutil.copytree(src / "assets", dest / "assets")
    if (src / "teaser.html").exists():
        shutil.copy(src / "teaser.html", SITE / "debrief/teaser.html")
    pages = {str(uid): tok for uid, tok in owners.items() if (src / "u" / f"{tok}.html").exists()}
    save("debrief", {"pages": pages, "base": base, **settings})
    print(f"Debrief staged: {len(pages)} personal pages")

def stage_winter():
    """Publish the redacted Hearthwild page and keep its answers in Redis."""
    src = Path("winter/source.html")
    if not src.exists():
        print("Hearthwild skipped: winter/source.html not found")
        return
    from utils.arcade import winter
    from utils.arcade.store import save
    page, secret = winter.build(src.read_text(encoding="utf-8"))
    (SITE / "winter").mkdir(parents=True, exist_ok=True)
    (SITE / "winter/hearthwild.html").write_text(page, encoding="utf-8")
    save("winter", secret)
    print("Hearthwild staged")

def stage_music():
    src = Path("music/player.html")
    if not src.exists():
        print("Music skipped: music/player.html not found")
        return
    (SITE / "music").mkdir(parents=True, exist_ok=True)
    (SITE / "music/player.html").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    print("Music player staged")

def main():
    name = os.getenv("VERCEL_PROJECT", "den-arcade")
    for d in ("cogs", "utils", "games", "api", "debrief", "winter", "music", "time"):
        shutil.rmtree(SITE / d, ignore_errors=True)
    # only arcade files are staged: never .env or the rest of the bot
    paths = [
        "cogs/arcade.py",
        *map(str, Path("utils/arcade").glob("*.py")),
        *map(str, Path("utils/music").glob("*.py")),
        *map(str, Path("games").glob("*.*")),
    ]
    files = {p: Path(p).read_text() for p in paths if not Path(p).name.startswith(".")}
    files |= {"api/index.py": Path("utils/arcade/web.py").read_text(), "utils/__init__.py": "",
              "utils/music/__init__.py": Path("utils/music/__init__.py").read_text() if Path("utils/music/__init__.py").exists() else "",
              "utils/config_manager.py": "class ConfigManager:\n    def __init__(self, f): pass\n    def load_config(self): return {}\n",
              "requirements.txt": "discord.py>=2.6\ntzdata\n", ".gitignore": ".vercel\n.env*\n__pycache__\n",
              "vercel.json": '{"rewrites": [{"source": "/((?!debrief/).*)", "destination": "/api/index?p=/$1"}]}'}
    files["time/nye-tracker.html"] = Path("time/nye-tracker.html").read_text(encoding="utf-8")
    for rel, data in files.items():
        (SITE / rel).parent.mkdir(parents=True, exist_ok=True)
        (SITE / rel).write_text(data)
    (SITE / "debrief").mkdir(exist_ok=True)
    stage_debrief()
    stage_winter()
    stage_music()
    if not (SITE / ".vercel").exists():
        sh("vercel", "project", "add", name, check=False)
        sh("vercel", "link", "--yes", "--project", name)
    for key in KEYS:
        if os.getenv(key):
            sh("vercel", "env", "add", key, "production", "--force", text=os.environ[key])
    url = sh("vercel", "deploy", "--prod", "--yes").stdout.split()[-1]
    seen = sh("vercel", "inspect", url, check=False)
    hosts = re.findall(r"https://([\w-]+\.vercel\.app)", seen.stdout + seen.stderr)
    host = min(hosts or [url.removeprefix("https://")], key=len)
    Path("data/arcade_host.txt").write_text(host)
    print("Published to https://" + host)
    test_link()
    # private GitHub backup
    if not (SITE / ".git").exists():
        sh("git", "init", "-b", "main")
    sh("git", "add", "-A")
    sh("git", "-c", "user.name=arcade", "-c", "user.email=kouseicomms@gmail.com", "commit", "-m", "Publish arcade", check=False)
    if sh("git", "remote", "get-url", "origin", check=False).returncode:
        sh("gh", "auth", "setup-git", check=False)
        r = sh("gh", "repo", "create", name, "--private", "--source=.", "--push", check=False)
    else:
        r = sh("git", "push", "origin", "main", check=False)
    if r.returncode:
        print("GitHub backup skipped:", r.stderr.strip())

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    set_release() if "--release" in sys.argv else main()
