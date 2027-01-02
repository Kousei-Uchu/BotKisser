# The Den wiki

The wiki at `/wiki` is for server members. Each edit keeps its author's Discord identity, with history, diff, blame and discussion on every page. Edits to core pages wait for staff approval.

## Setup

The website needs `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`, `DISCORD_TOKEN` (for live roles and timeouts), `WIKI_SESSION_SECRET` and the `WIKI_*` ID lists in `.env.example`.

## Tests

From `site/`: `node --experimental-strip-types --test tests/wiki-lib.mjs`
