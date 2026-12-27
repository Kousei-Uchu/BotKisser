Server code for the aspen-collection gateway.

The gateway copies this folder to api/the-den/ at deploy time (scripts/sync-api.sh) and serves it as Vercel
functions, because the gateway builds this site as a static export. Routes: /api/auth/*, /api/timezone/*.
The Next route handlers in app/api do the same job when running this repo on its own.
Files starting with _ are shared helpers, not routes.
