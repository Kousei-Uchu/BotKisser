# Wiki auth foundation

This is a foundation for gated wiki pages. It does **not** enforce auth yet.

## What exists
- `site/content/wiki.json`: wiki page metadata + access levels.
- `site/lib/wiki-access.ts`: helper to evaluate page access against a user shape.
- `site/app/api/wiki/pages/route.ts`: public-safe metadata endpoint (`/api/wiki/pages`).

## Access model (foundation)
- `public`: no login
- `member`: Discord login + guild member
- `staff`: login + guild member + command permission level >= Mod
- `admin`: login + guild member + command permission level >= Admin

`canAccessWikiPage()` expects a user object like:

```json
{ "loggedIn": true, "isGuildMember": true, "commandPermissionLevel": "Mod" }
```

## To fully enable gating
1. Add Discord OAuth login for the site (reuse arcade Discord app / Vercel env vars).
2. Store a signed session cookie (`den_site_session`) with Discord user ID + guild membership + resolved permission level.
3. Serve gated wiki pages through a protected Next.js route/middleware (not static `public/` files).
4. Resolve `commandPermissionLevel` using Botkisser permission config (`utils/command_permissions.py`) / dashboard role mapping.
5. Keep `public` pages static; return 401/403 for gated pages without access.
