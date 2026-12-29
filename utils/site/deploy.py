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
import os
import shutil
import subprocess as sp
from pathlib import Path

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


def _run(cmd: list[str], *, cwd: Path) -> sp.CompletedProcess[str]:
    return sp.run(cmd, cwd=str(cwd), text=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Deploy The Den Site to Vercel")
    ap.add_argument("--no-sync", action="store_true", help="Skip syncing generated site data before deploy")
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
            cmd = ["vercel", "link", "--yes", "--project", project_name]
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
    cmd = ["vercel", "deploy", "--prod", "--yes", "--archive=tgz"]
    print(f"Deploying staged site ({STAGE}) to Vercel...")
    r = _run(cmd, cwd=STAGE)
    if r.returncode:
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main()
