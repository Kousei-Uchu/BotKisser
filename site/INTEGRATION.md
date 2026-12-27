# Den Site (integrated into Botkisser)

This folder contains The Den Site (Next.js) moved from `Kousei-Uchu/The-Den-Site` for Botkisser-managed deployment.

## Phase 1 status
- Source copied into `site/` (no runtime wiring yet).
- Intended deployment: Vercel (Next.js build), managed by Botkisser deploy flow.
- Reuse the existing Vercel project to keep domains/env vars/secrets attached to that project.

## Pi-first testing rule
Do not run/test locally. Pull changes on the Pi from remote, then deploy/test there.

## Deploy (Pi)
Link once to the existing Vercel project (keeps existing domains/env vars):

```bash
cd ~/code/The-Den-Bot/site
vercel link --yes --project <existing-den-site-project> --scope <team-or-user>
```

Then deploy:

```bash
cd ~/code/The-Den-Bot
python -m utils.site.deploy
```

Secrets/env vars remain in Vercel project settings (not in this repo).
