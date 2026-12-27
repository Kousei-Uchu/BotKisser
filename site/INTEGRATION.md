# Den Site (integrated into Botkisser)

This folder contains The Den Site (Next.js) moved from `Kousei-Uchu/The-Den-Site` for Botkisser-managed deployment.

## Current status
- Source lives in `site/` (Botkisser repo).
- Preferred deploy route: **Vercel CLI deploy** from Botkisser (`utils/site/deploy.py` stages `site/` into `data/site-deploy/` then deploys).
- Reuse the existing Vercel project to keep domains/env vars/secrets attached to that project.

## Vercel settings (CLI deploy route)
- Keep the same Vercel project (e.g. `the-den`).
- For CLI deploys run from staged `site/` contents, set **Root Directory** to empty/`.` in Vercel project settings.
- Auto-deploy is disabled via `site/vercel.json` (`git.deploymentEnabled.main=false`); you can also set Ignored Build Step to `exit 0`.

## Pi-first testing rule
Do not run/test locally. Pull changes on the Pi from remote, then deploy/test there.

## Deploy (Pi)
Option A: link once (creates `site/.vercel/project.json`, gitignored):

```bash
cd ~/code/The-Den-Bot/site
vercel link --yes --project the-den --scope <team-or-user>
```

Option B: set env vars (e.g. in `.env`):

```bash
SITE_VERCEL_PROJECT=the-den
SITE_VERCEL_SCOPE=<team-or-user>
```

Then deploy:

```bash
cd ~/code/The-Den-Bot
python -m utils.site.deploy
```

Secrets/env vars remain in Vercel project settings (not in this repo).
