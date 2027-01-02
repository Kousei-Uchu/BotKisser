# Den Debrief (merged into Botkisser)

This folder contains the Den Debrief generator (moved in from the standalone
`den-debrief` project) so it can run inside Botkisser on the Pi.

## What runs in the bot

- `cogs/debrief.py` keeps the existing `/debrief` launch command and adds:
  - `/debrief_render` (admin): render now, stage, and (by default) deploy.
  - A scheduled render loop: **midnight every night, Australia/Sydney**, with
    the **last automatic run at 2026-12-25 23:59:00 Australia/Sydney**.
- Rendering uses the **already-running Botkisser bot/guild** (no second bot,
  no separate Discord token/client).

## Manual/CLI use (from Botkisser root)

Render-only rebuild (no Discord crawl):

```bash
python utils/den_debrief/den_debrief.py --render-only --db data/den_debrief/den_debrief.db --out data/den_debrief/site
python utils/den_debrief/export_for_bot.py --db data/den_debrief/den_debrief.db --out data/den_debrief/site
```

Full crawl+render standalone (uses DISCORD_TOKEN/DISCORD_GUILD from `.env` or
Botkisser root `.env` fallback):

```bash
python utils/den_debrief/den_debrief.py --db data/den_debrief/den_debrief.db --out data/den_debrief/site
```

## Publish/deploy

`utils/arcade/publish.py` stages debrief output from `DEBRIEF_DIR`, or falls
back to `data/den_debrief/site` when present. The bot's scheduled/requested
render exports `pages.json`, stages to the arcade store, and can run a full
Vercel deploy.

## Notes

- Default in-bot output: `data/den_debrief/site`
- Default in-bot DB: `data/den_debrief/den_debrief.db`
- Bot config: `config.json` `debrief` section (release/debug IDs) as before.
- Do not commit `.env`, DBs, or rendered personal pages.

## Config (env)

- `DEN_DEBRIEF_SCHEDULE_ENABLED` (default `1`) - enable nightly scheduler.
- `DEN_DEBRIEF_SCHEDULE_AT` (default `00:00`, Sydney time) - daily run time.
- `DEN_DEBRIEF_LAST_RUN` (default `2026-12-25 23:59`, Sydney time) - last automatic run.
- `DEN_DEBRIEF_SCHEDULE_PUBLISH` (default `1`) - stage/update store after scheduled render.
- `DEN_DEBRIEF_SCHEDULE_DEPLOY` (default `1`) - run full Vercel deploy after scheduled render.
- `DEN_DEBRIEF_GUILD` / `DISCORD_GUILD` - guild to render.
- `DEN_DEBRIEF_YEAR` (default current Sydney year) - debrief year.
- `DEN_DEBRIEF_DB` / `DEN_DEBRIEF_OUT` - override DB/output paths.
- `DEN_ANALYTICS_DB` - optional explicit analytics.db path.
