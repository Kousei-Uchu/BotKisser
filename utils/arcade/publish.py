"""Debrief settings for the website (pages are published by utils.site.deploy).

venv/bin/python -m utils.arcade.publish            record who owns which rendered debrief page
venv/bin/python -m utils.arcade.publish --release  apply config.json's "debrief" settings, live"""
import json, os, secrets, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

def rendered(src_dir=None):
    """The folder holding the rendered debrief (index.html, u/, assets/, pages.json), or None."""
    raw = src_dir or os.getenv("DEBRIEF_DIR", "")
    candidates = [Path(raw).expanduser()] if raw else []
    candidates += [Path("data/den_debrief/site"), Path("utils/den_debrief/den-debrief")]
    return next((c for c in candidates if (c / "index.html").exists()), None)

def host():
    return os.getenv("ARCADE_HOST") or "theden.rens.place"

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
    """Printed after staging: the countdown page with ?debug=<key>, which skips the wait in a browser."""
    from utils.arcade.store import load
    rec = load("debrief")
    if rec.get("release"):
        print(f"Your test link: https://{host()}/debrief/teaser?debug={rec['debug_key']}")

def set_release():
    from utils.arcade.store import load, save
    rec = load("debrief")
    if not rec.get("base"):
        raise SystemExit("Nothing staged yet: render the debrief first")
    rec |= debrief_settings(rec)
    src = rendered()
    if rec["release"] and not (src and (src / "teaser.html").exists()):
        raise SystemExit("There is no countdown page: re-render, sync, then deploy the site")
    save("debrief", rec)
    print("Live now")
    test_link()

def stage_debrief(src_dir=None):
    """Publish who owns which page. The database and links.txt never leave the render machine.
    pages.json is {discord id: token}."""
    src = rendered(src_dir)
    if src is None or not (src / "pages.json").exists():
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
    pages = {str(uid): tok for uid, tok in owners.items() if (src / "u" / f"{tok}.html").exists()}
    save("debrief", {"pages": pages, "base": base, **settings})
    print(f"Debrief staged: {len(pages)} personal pages")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    if "--release" in sys.argv:
        set_release()
    else:
        stage_debrief()
        test_link()
