"""Deploy The Den Site (Next.js) to Vercel.

Usage (on Pi):
  python -m utils.site.deploy

This deploys the ./site directory as a Vercel project. To reuse an existing Vercel
project (recommended: keeps domains/env vars/secrets on Vercel), link once on the Pi:

  cd site
  vercel link --yes --project <existing-project-name> --scope <team-or-user>

Or set VERCEL_ORG_ID / VERCEL_PROJECT_ID in environment (or .vercel/project.json,
which is gitignored).

This script intentionally does not copy secrets into the repo.
"""
from __future__ import annotations

import os
import subprocess as sp
from pathlib import Path

SITE = Path("site")


def sh(*cmd: str, cwd: Path, check: bool = True) -> sp.CompletedProcess[str]:
    r = sp.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    if check and r.returncode:
        raise SystemExit(f"{' '.join(cmd[:3])} failed:\n{r.stderr or r.stdout}")
    return r


def main() -> None:
    if not SITE.exists():
        raise SystemExit("site/ not found")
    if not (SITE / "package.json").exists():
        raise SystemExit("site/package.json not found")

    # Use existing Vercel project link if present; otherwise rely on CLI context/env.
    linked = SITE / ".vercel" / "project.json"
    if linked.exists():
        print(f"Using existing Vercel project link: {linked}")
    else:
        print("No site/.vercel/project.json found. Vercel CLI will use current login/scope.")
        print("To reuse the existing Den Site Vercel project, run `vercel link` in site/ on the Pi.")

    env = os.environ.copy()
    # Non-interactive deploy; --prod matches normal production publish.
    # --archive=tgz avoids Vercel CLI traversing/uploading unintended files.
    cmd = ["vercel", "deploy", "--prod", "--yes", "--archive=tgz"]
    print("Deploying site/ to Vercel...")
    r = sp.run(cmd, cwd=str(SITE), env=env, text=True)
    if r.returncode:
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main()
