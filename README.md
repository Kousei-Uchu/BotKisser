# BotKisser

A full-featured Discord moderation and community bot built with [discord.py](https://github.com/Rapptz/discord.py), backed by SQLite. Designed for The Den server.

---

## Features

| Module | Commands |
|---|---|
| **Moderation** | ban, unban, softban, kick, mute, unmute, warn, temprole, lock, unlock, lockdown, case, modlogs, reason, duration, modstats, notes, deafen, crisis |
| **Leveling** | level, leaderboard, setlevel, addxp, removexp, grantlevel, revokelevel |
| **Tickets** | /ticket, panel button, force-close |
| **Fireboard** | Automatic 🔥-reaction reposts, leaderboard |
| **Arcade / Winter Signal** | Discord Activity games, a twelve-lantern puzzle, `/debrief`, and the admin-only `/debriefpost` announcement |
| **Sticky messages** | Stick/unstick a pinned message that follows the channel |
| **Reaction roles** | `/reactionrole add` binds an emoji on a message to a role: react to get it, un-react to lose it |
| **Analytics** | Message counts, active-hour heatmaps, status tracking |
| **Introductions** | Structured intro DM flow, age-role assignment, Excel export |
| **Fun** | AFK, dice, coinflip, RPS, dad jokes, cat/dog images |
| **Purge** | Bulk-delete after, between, or by count |
| **Logging** | Message edits/deletes, joins/leaves, bans, role/channel changes, voice |

---

## Requirements

- Python 3.11+
- discord.py 2.x
- openpyxl (introdms Excel export)
- python-dotenv

Install everything:

```bash
pip install -r requirements.txt
```

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/your-username/the-den-bot.git
cd the-den-bot
```

### 2. Create your `.env` file

```
DISCORD_TOKEN=your_bot_token_here
```

**Never commit your token.** `.env` is already in `.gitignore`.

### 3. Configure the bot

Copy `config.example.json` to `config.json` and fill in your server's channel IDs, role IDs, and feature toggles. See the [Config Reference](wiki/config-reference.md) wiki page for every field.

### 4. Run the migration (first time only)

If you are upgrading from the old JSON-based version:

```bash
python migrate_json_to_sql.py
```

This copies all existing data from the JSON files into the SQLite databases and is safe to run more than once.

### 5. Start the bot

```bash
python main.py
```

The Winter Signal deploy reads `winter/source.html`, which contains unreleased puzzle answers and story text; that file is excluded by `.gitignore`. The deploy stages a redacted public page and stores the answers in Redis. Set `debrief.winter_start` to the first Sydney calendar date for the puzzle, and `debrief.winter` to `false` to disable the gate.

## Local admin dashboard

The bot can host a web control panel for server status, members and roles, analytics, moderation records/actions, tickets, runtime logs, leveling, Winter Signal participant progress, and `config.json`.

For passwordless access, bind the dashboard to the Pi's Tailscale IP. This makes the panel reachable through Tailscale, not through the Pi's ordinary LAN address:

```env
DASHBOARD_HOST=100.80.0.10
DASHBOARD_PORT=8080
```

Find the Pi's Tailscale IP with `tailscale ip -4`, put that address in `.env`, and restart the bot. Connect the PC and phone to your tailnet, then open `http://<pi-tailscale-ip>:8080`. Passwordless startup is refused unless `DASHBOARD_HOST` is a Tailscale IPv4 or IPv6 address. Anyone who can access the Pi through your tailnet can use the full admin panel.

Tailscale encrypts traffic between tailnet devices; this mode does not use a dashboard password or TLS. If you prefer password authentication, set `DASHBOARD_PASSWORD` to a unique value of at least 16 characters; password-protected LAN access also requires `DASHBOARD_TLS_CERT` and `DASHBOARD_TLS_KEY`. For local-only password access, set `DASHBOARD_HOST=127.0.0.1` and omit the TLS paths. If passwordless mode is selected with a non-Tailscale host address, the dashboard does not start; this does not prevent the bot itself from starting.

Optionally set `DASHBOARD_GUILD_ID` if the bot is connected to multiple servers.

Configuration edits are written atomically, sensitive-looking fields are hidden and preserved, and a bot restart is required to apply config changes. Discord actions use the bot's permissions and role hierarchy checks; kick, ban, unban, and ticket-channel deletion require explicit confirmation. Dashboard actions are recorded in the ignored `data/dashboard_audit.db`.

The Winter Signal dashboard page is limited to `ARCADE_SERVER_ID`; it lists real members who opened the activity and their lit lanterns, using the Winter Signal progress records in Redis. Demo progress is excluded.

The Debrief progress page shows the furthest server and personal slide reached by members who open the published debrief through `/debrief`. Demo previews are excluded. The admin-only `/debriefpost` command posts the 12 Days of Winter Signal announcement in the channel where it is used.

The dashboard's event journal records Discord events dispatched to the bot and dashboard-managed changes in `data/analytics.db`. It retains full message content and any event snapshots exposed by Discord.py (including edits/deletions when available) indefinitely, as requested. It does not capture every Discord platform or network event—only events the bot receives and dispatches. The database can grow without bound; protect and monitor its disk usage, and do not share it as it may contain private conversation content.

---

## Project Structure

```
bot/
├── cogs/               # Feature cogs (one per module)
│   ├── moderation.py
│   ├── leveling.py
│   ├── ticket.py
│   ├── fireboard.py
│   ├── sticky.py
│   ├── reactionroles.py
│   ├── analytics.py
│   ├── listeners.py
│   ├── logging.py (Logging.py)
│   ├── fun.py
│   ├── purge.py
│   └── introdms.py
├── utils/
│   ├── sql_handler.py          # Thread-safe SQLite wrapper
│   ├── config_manager.py       # JSON config loader
│   └── db_handlers/            # Per-feature DB interfaces
│       ├── moderation_db.py
│       ├── leveling_db.py
│       ├── analytics_db.py
│       ├── sticky_db.py
│       ├── reactionroles_db.py
│       ├── ticket_db.py
│       └── fireboard_db.py
├── data/                       # SQLite databases (git-ignored)
├── config.json                 # Your server configuration
├── main.py                     # Bot entry point
└── migrate_json_to_sql.py      # One-shot data migration helper
```

---

## Configuration

All behaviour is controlled by `config.json`. Key sections:

- **`moderation`** — mute role, log channels, DM templates
- **`leveling`** — XP range, level-up message, channel, role rewards
- **`ticket`** — category, staff roles, panel channel
- **`fireboard`** — reaction emoji, threshold, output channel
- **`logging`** — per-event log channel IDs
- **`intro`** — intro channel, age roles, Excel export path
- **`analytics`** — enable/disable tracking

Full field reference: [wiki/config-reference.md](wiki/config-reference.md)

---

## Commands

All commands are slash commands. A full reference is in [wiki/commands.md](wiki/commands.md).

---

## Data storage

All persistent data lives in `data/`. The directory is git-ignored. Each feature uses its own `.db` file:

| File | Contents |
|---|---|
| `data/bot.db` | Mod logs, warnings, notes, timed actions, locked channels, persisted roles |
| `data/leveling.db` | XP and level per user per guild |
| `data/analytics.db` | Message counts, status changes, channel activity, active hours, games |
| `data/sticky.db` | Sticky message contents and channel mapping |
| `data/reactionroles.db` | Which emoji on which message gives which role |
| `data/tickets.db` | Open and closed tickets |
| `data/fireboard.db` | Fireboard repost tracking |

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

---

## License

This project is private and not licensed for public redistribution.