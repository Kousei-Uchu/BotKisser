"""Deploy The Den Site (Next.js) to Vercel via CLI.

Usage (on Pi):
  python -m utils.site.deploy

CLI deploy route (recommended for this setup):
- Deploys from a staged copy of ./site to avoid uploading unrelated repo files.
- Reuse an existing Vercel project (keeps domains/env vars/secrets on Vercel).

Project resolution (first match wins):
1) site/.vercel/project.json (created by `vercel link` in site/)
2) VERCEL_ORG_ID + VERCEL_PROJECT_ID env vars
3) SITE_VERCEL_PROJECT (+ optional SITE_VERCEL_SCOPE) env vars, then `vercel link`

Link once on the Pi (creates site/.vercel/project.json, gitignored):
  cd ~/code/The-Den-Bot/site
  vercel link --yes --project the-den --scope <team-or-user>

This script intentionally does not copy secrets into the repo.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess as sp
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
STAGE = ROOT / "data" / "site-deploy"

IGNORE_NAMES = {
    "node_modules",
    ".next",
    ".git",
    "__pycache__",
    ".DS_Store",
}
IGNORE_SUFFIXES = {".log"}


def _ignore(name: str) -> bool:
    if name in IGNORE_NAMES:
        return True
    return any(name.endswith(s) for s in IGNORE_SUFFIXES)


def _copy_site(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)

    def ignore(_dir: str, names: list[str]) -> set[str]:
        ignored: set[str] = set()
        for n in names:
            if _ignore(n):
                ignored.add(n)
            # keep .vercel link if present, but never copy env files
            if n.startswith(".env") and n != ".env.example":
                ignored.add(n)
        return ignored

    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)


def _vercel() -> str:
    found = shutil.which("vercel")
    if found:
        return found
    # common Pi/nvm install locations
    home = Path.home()
    for nvm in sorted((home / ".nvm" / "versions" / "node").glob("*/bin/vercel"), reverse=True):
        if nvm.is_file():
            return str(nvm)
    for candidate in [home / ".local/bin/vercel", Path("/usr/local/bin/vercel"), Path("/usr/bin/vercel")]:
        if candidate.is_file():
            return str(candidate)
    return "vercel"

def _run(cmd: list[str], *, cwd: Path) -> sp.CompletedProcess[str]:
    return sp.run(cmd, cwd=str(cwd), text=True)


def _stage_arcade(stage: Path) -> None:
    """Stage arcade pages and static files into the site deploy (single Vercel project)."""
    # Static game files into public/ (for website) and games/ (read by the Activity's game pages)
    pub = stage / "public"
    for src_name, dst_name in (("games", "games"),):
        src = ROOT / src_name
        dst = pub / dst_name
        shutil.rmtree(dst, ignore_errors=True)
        if src.exists():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.json"))  # question banks hold the answers
        # /game/<name> reads games/ from the project folder
        runtime_dst = stage / src_name
        shutil.rmtree(runtime_dst, ignore_errors=True)
        if src.exists():
            shutil.copytree(src, runtime_dst, ignore=shutil.ignore_patterns("*.json"))
    # Music player
    music_src = ROOT / "music/player.html"
    if music_src.exists():
        (pub / "music").mkdir(parents=True, exist_ok=True)
        (pub / "music" / "player.html").write_text(music_src.read_text(encoding="utf-8"), encoding="utf-8")
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    # Winter (redacted) - requires winter/source.html; skip if missing
    winter_src = ROOT / "winter/source.html"
    if winter_src.exists():
        from utils.arcade import winter
        page, secret = winter.build(winter_src.read_text(encoding="utf-8"))
        (pub / "winter").mkdir(parents=True, exist_ok=True)
        (pub / "winter" / "hearthwild.html").write_text(page, encoding="utf-8")
        if all(p["answer"] for p in secret["puzzles"]):
            from utils.arcade.store import save as store_save
            store_save("winter", secret)
        else:
            print("Warning: winter/source.html has blank answers, so the stored answers were left alone.")
        print("Arcade winter staged.")
    else:
        print("Arcade winter skipped (winter/source.html not found)." )
    # Debrief static (teaser/personal pages) - copy if already staged locally
    debrief_base = ""
    try:
        from utils.arcade.store import load as _store_load
        rec = _store_load("debrief") or {}
        debrief_base = str(rec.get("base") or "")
    except Exception as e:
        print(f"Debrief base lookup skipped: {e}")
    from utils.arcade.publish import rendered
    os.chdir(ROOT)
    cand = rendered()
    if cand:
        debrief_root = pub / "debrief"
        shutil.rmtree(debrief_root, ignore_errors=True)
        debrief_root.mkdir(parents=True, exist_ok=True)
        # Teaser lives at /debrief/teaser (no base)
        if (cand / "teaser.html").exists():
            shutil.copy2(cand / "teaser.html", debrief_root / "teaser.html")
        # Personal/server debrief lives under /debrief/<base>/... Only the pages and their assets are
        # public: the render folder also holds links.txt and pages.json, which say whose page is whose.
        dest = debrief_root / debrief_base if debrief_base else debrief_root
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cand / "index.html", dest / "index.html")
        for name in ("u", "assets"):
            if (cand / name).exists():
                shutil.copytree(cand / name, dest / name, ignore=shutil.ignore_patterns("._*", "links.txt", "pages.json"))
        print(f"Arcade debrief static staged (base={'set' if debrief_base else 'missing'}).")
    # Ensure no-debrief page exists (never show server-only debrief)
    no_debrief_src = SITE / "public" / "debrief" / "no-debrief.html"
    if no_debrief_src.exists():
        (pub / "debrief").mkdir(parents=True, exist_ok=True)
        shutil.copy2(no_debrief_src, pub / "debrief" / "no-debrief.html")
    print("Arcade pages and static files staged into site deploy.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Deploy The Den Site to Vercel")
    ap.add_argument("--no-sync", action="store_true", help="Skip syncing generated site data before deploy")
    ap.add_argument("--no-arcade", action="store_true", help="Skip staging arcade backend/static files")
    args = ap.parse_args()

    if not SITE.exists():
        raise SystemExit("site/ not found")
    if not (SITE / "package.json").exists():
        raise SystemExit("site/package.json not found")

    if not args.no_sync:
        try:
            from utils.site.sync import sync_site
            sync_site(bot=None)
            print("Synced site content (config/rules).")
        except Exception as e:
            print(f"Warning: site sync failed ({e}); continuing with existing generated.json")

    _copy_site(SITE, STAGE)

    if not args.no_arcade:
        try:
            _stage_arcade(STAGE)
        except Exception as e:
            # deploying anyway would take the games and debrief off the live site
            raise SystemExit(f"Arcade staging failed ({e}); nothing was deployed. Use --no-arcade to deploy without it.")

    env = os.environ.copy()
    # Preserve Vercel project link from site/ if present.
    link = SITE / ".vercel" / "project.json"
    staged_vercel = STAGE / ".vercel"
    if link.exists():
        staged_vercel.mkdir(parents=True, exist_ok=True)
        shutil.copy2(link, staged_vercel / "project.json")
        print(f"Using existing Vercel project link: {link}")
    else:
        project_id = (env.get("SITE_VERCEL_PROJECT_ID", "").strip() or env.get("VERCEL_PROJECT_ID", "").strip())
        org_id = (env.get("SITE_VERCEL_ORG_ID", "").strip() or env.get("VERCEL_ORG_ID", "").strip())
        project_name = env.get("SITE_VERCEL_PROJECT", "").strip() or env.get("VERCEL_PROJECT", "").strip()
        scope = env.get("SITE_VERCEL_SCOPE", "").strip() or env.get("VERCEL_SCOPE", "").strip()
        if project_id and org_id:
            staged_vercel.mkdir(parents=True, exist_ok=True)
            (staged_vercel / "project.json").write_text(
                '{"projectId":"%s","orgId":"%s","projectName":"%s"}\n' % (project_id, org_id, project_name),
                encoding="utf-8",
            )
            print("Using Vercel project link from env project/org IDs.")
        elif project_name:
            cmd = [_vercel(), "link", "--yes", "--project", project_name]
            if scope:
                cmd += ["--scope", scope]
            print(f"Linking staged site to Vercel project {project_name}...")
            r = _run(cmd, cwd=STAGE)
            if r.returncode:
                raise SystemExit(r.returncode)
            # Persist link back to site/ so future staged deploys are non-interactive.
            staged_link = STAGE / ".vercel" / "project.json"
            site_link = SITE / ".vercel" / "project.json"
            if staged_link.exists() and not site_link.exists():
                site_link.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(staged_link, site_link)
                print(f"Saved Vercel project link to {site_link}")
        else:
            print("No site/.vercel/project.json found.")
            print("Set SITE_VERCEL_PROJECT (and optionally SITE_VERCEL_SCOPE) or run `vercel link` in site/ on the Pi.")

    # Non-interactive deploy from staged directory.
    cmd = [_vercel(), "deploy", "--prod", "--yes", "--archive=tgz"]
    print(f"Deploying staged site ({STAGE}) to Vercel...")
    r = _run(cmd, cwd=STAGE)
    if r.returncode:
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main()
