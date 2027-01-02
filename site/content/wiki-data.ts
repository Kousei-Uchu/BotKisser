// Built-in wiki pages: each one's first version. Edits made on the site are stored separately and shown over these.
export type WikiAccess = "public" | "member" | "staff" | "admin"

export type WikiPage = {
  slug: string[] // route segments
  title: string
  group: string
  subgroup?: string
  summary: string
  access: WikiAccess
  body: string
}

export const wikiGroups = ["Home", "Start Here", "The Den", "Guides", "Botkisser", "Botkisser Commands", "ARG", "Staff & Admin", "Community"]

export const wikiPages: WikiPage[] = [
  {
    "slug": [],
    "title": "The Den Wiki",
    "group": "Home",
    "summary": "How The Den and Botkisser work, in one place.",
    "access": "public",
    "body": "**The Den** is a friendly, SFW furry community for ages 13 and up. This is its wiki.\n\n## New here?\n\n- [Quick Start](/wiki/start/quick-start): getting in, getting set up, getting around.\n- [Server Rules](/wiki/the-den/rules)\n- [Verification](/wiki/start/verification): why we do it, how to finish it and how to check on it.\n- [Ban Appeals](/wiki/start/ban-appeals)\n- [FAQ](/wiki/the-den/faq)\n- [Privacy Policy](/wiki/botkisser/privacy-policy)\n\n## Members\n\nSign in with Discord to see the rest.\n\n- [Finding your way around the wiki](/wiki/guides/wiki)\n- [Channel Guide](/wiki/the-den/channels)\n- [Roles](/wiki/the-den/roles-and-channels)\n- [Commands](/wiki/botkisser/commands)\n- [Musical Memories ARG](/wiki/arg/musical-memories)\n"
  },
  {
    "slug": [
      "start",
      "quick-start"
    ],
    "title": "Quick Start Guide",
    "group": "Start Here",
    "summary": "Everything you need to get in, get set up and get around.",
    "access": "public",
    "body": "## 1. Join the server\n\nUse the invite: [discord.gg/VARKBNRNz2](https://discord.gg/VARKBNRNz2). You need to be 13 or older.\n\n## 2. Read the rules\n\nThey're short: [Server Rules](/wiki/the-den/rules).\n\n## 3. Verify\n\nFill in the form at [theden.rens.place/verify](/verify), or press **Apply / Verify** in the server where it's posted. Details are on the [Verification](/wiki/start/verification) page. Staff review it, and you'll get a DM with the answer.\n\n## 4. Get set up\n\n- Your application becomes your intro. You can edit it later on the same form.\n- Set your timezone on the form so others can use `/time` to see your local time.\n- Check your notification settings for the server so you only get the pings you want.\n\n## 5. Get around\n\n- [Channel Guide](/wiki/the-den/channels): where things go.\n- `/play` for the Den Arcade, `/music` for the shared music player.\n- `/level` and `/leaderboard` for chat levels.\n\n## If something's wrong\n\nUse `/report` to tell staff privately, or `/ticket create` for help. See [Reporting & Getting Help](/wiki/guides/help).\n"
  },
  {
    "slug": [
      "start",
      "verification"
    ],
    "title": "Verification",
    "group": "Start Here",
    "summary": "Why we verify, how to do it, where to get help and how to check your status.",
    "access": "public",
    "body": "## Why we do it\n\nThe Den has members as young as 13. Verification lets staff meet each person before they get full access, keep the server SFW and age-appropriate, and keep out spam and people who've been removed before. Your age is used for age roles and safety checks and isn't shown on your intro.\n\n## How to do it\n\n1. Join the server.\n2. Open [theden.rens.place/verify](/verify), or press **Apply / Verify** in the server where it's posted.\n3. Select **Connect Discord** so we know the application is yours.\n4. Read the rules and tick that you agree.\n5. Fill in the form. Fields marked **Public** can appear on your intro. Fields marked **Private** are for staff only.\n6. Submit.\n\n## Tracking your approval\n\nGo back to [the form](/verify) and connect Discord. **Application status** shows one of these:\n\n| Status | What it means |\n| --- | --- |\n| submitted | Waiting for staff. You can still change your answers. |\n| interview | Staff would like a chat first. Look for a private channel in the server. |\n| accepted | You're in. You get the member role, your intro is posted and you can edit it any time. |\n| denied | Not accepted. You're told by DM, and the form lets you submit again. |\n\nBotkisser also DMs you the decision. If your DMs are closed you won't get it, so check the page.\n\n## Getting help\n\nAsk a staff member in the server, or open a ticket with `/ticket create`. If the form won't load or won't connect, tell staff what you saw and when.\n"
  },
  {
    "slug": [
      "start",
      "ban-appeals"
    ],
    "title": "Ban Appeals",
    "group": "Start Here",
    "summary": "How to ask to come back.",
    "access": "public",
    "body": "## How to appeal\n\n1. Open [theden.rens.place/ban-appeal](/ban-appeal).\n2. Select **Connect Discord**. This works even though you're not in the server.\n3. Tell us what happened from your side, why you want to return and what will be different.\n4. Submit.\n\nYour answers are private to staff.\n\n## What helps\n\n- Be honest, including about the parts that don't look good.\n- Say what you'd do differently, in your own words.\n- Send one appeal. Submitting again replaces your earlier answers.\n\n## After you send it\n\nStaff review appeals in Discord. There's no status page for appeals yet. Don't use another account to follow up or get around a ban, as that counts against the appeal.\n"
  },
  {
    "slug": [
      "the-den",
      "about"
    ],
    "title": "About The Den",
    "group": "The Den",
    "summary": "What The Den is and who runs it.",
    "access": "public",
    "body": "**The Den** is a Discord community for furries: a place to chat, share art and projects, play games and make friends. It's SFW and for ages 13 and up. It was founded in 2024.\n\n## What we do\n\n- Community chat, daily questions and weekly events.\n- Art, writing and fursuit sharing.\n- Game nights, voice hangouts and holiday events.\n- The Den Arcade and the Musical Memories ARG.\n\n## Who runs it\n\nAspen is the organiser. Staff help moderate. Botkisser, the server's bot, is built and run by Aspen alone.\n"
  },
  {
    "slug": [
      "the-den",
      "rules"
    ],
    "title": "Server Rules",
    "group": "The Den",
    "summary": "The rules that keep The Den safe and welcoming.",
    "access": "public",
    "body": "The short version: be kind, use common sense and listen to staff. Discord's Terms of Service and Community Guidelines apply too.\n\n## Rules\n\n{{rules}}\n\n## Enforcement\n\nStaff use warnings, timeouts, kicks and bans depending on what happened. If you think a decision was wrong, open a ticket. If you're banned, see [Ban Appeals](/wiki/start/ban-appeals).\n\n## Reporting\n\nUse `/report` to tell staff privately, or `/ticket create` for support.\n"
  },
  {
    "slug": [
      "the-den",
      "faq"
    ],
    "title": "FAQ",
    "group": "The Den",
    "summary": "Common questions.",
    "access": "public",
    "body": "## How do I join?\n\nFollow the [Quick Start Guide](/wiki/start/quick-start).\n\n## How long does verification take?\n\nIt depends on when staff are around. Check your status on [the form](/verify).\n\n## Why can't I see much of the wiki?\n\nMost pages are for members. Sign in with Discord once you're in the server.\n\n## Why can't I use a command?\n\nSome are for staff or admins. Each [command page](/wiki/botkisser/commands) says who can use it. Those pages are for members.\n\n## Who runs Botkisser?\n\nAspen, the organiser. Nobody else manages it.\n\n## I was banned. What now?\n\nSee [Ban Appeals](/wiki/start/ban-appeals).\n"
  },
  {
    "slug": [
      "the-den",
      "channels"
    ],
    "title": "Channel Guide",
    "group": "The Den",
    "summary": "What each channel is for.",
    "access": "member",
    "body": "## Using channels well\n\n- Put things in the channel that fits, and follow its pinned messages.\n- Keep it SFW everywhere, including voice.\n- Use tickets for anything private.\n\n## The list\n\nThis comes from the server itself and shows channels members can see.\n\n{{channels}}\n"
  },
  {
    "slug": [
      "the-den",
      "roles-and-channels"
    ],
    "title": "Roles",
    "group": "The Den",
    "summary": "Staff roles, member roles and what they mean.",
    "access": "member",
    "body": "| Role | What it's for |\n| --- | --- |\n| Organiser | Aspen. Runs The Den and Botkisser. |\n| Administrator | Server administration. |\n| Moderator and Assistant Moderator | Reports, rules and safety. |\n| Helper | Helps members with questions. |\n| Member | Verified members, given when your application is accepted. |\n| Age, game and event roles | Optional or automatic extras. |\n\nCurrent staff are listed on the [home page of the site](/). For channels, see the [Channel Guide](/wiki/the-den/channels).\n"
  },
  {
    "slug": [
      "the-den",
      "events"
    ],
    "title": "Events",
    "group": "The Den",
    "summary": "Community events.",
    "access": "member",
    "body": "- **Game nights:** Minecraft, Among Us, Webfishing, VRChat and more.\n- **Voice:** big hangouts and art streams.\n- **Arcade:** daily games with `/play`.\n- **Seasonal:** holiday events and the [ARG](/wiki/arg/musical-memories).\n\nEvents are announced in the server.\n"
  },
  {
    "slug": [
      "guides",
      "wiki"
    ],
    "title": "How to Use the Wiki",
    "group": "Guides",
    "summary": "Reading, editing, history, blame and discussion.",
    "access": "member",
    "body": "## Getting around\n\n- The sidebar lists every page you can see. On a phone, open **All wiki pages**.\n- **Search** looks through titles and page text.\n- **Recent changes** shows who edited what.\n\n## The tabs on a page\n\n| Tab | What it does |\n| --- | --- |\n| Article | The live page. |\n| Discussion | Talk about the page. |\n| Edit or Suggest edit | Change it. |\n| History | Every version, with its author and a diff. Older versions can be restored. |\n| Blame | Who wrote each line. |\n\n## Editing\n\nSign in with Discord and you can edit anything you can read. Write a short edit summary so others know why.\n\n- **Open pages** publish straight away.\n- **Core pages** (the home page, rules, about, start guides, privacy policy, and the ARG, Botkisser and staff pages) go to [Suggestions](/wiki/review) until staff approve them. Staff publish directly.\n\nIf someone saves while you're writing, your change is combined with theirs. If you both changed the same lines, you're shown the newer text and nothing is lost.\n\n## Your name is on it\n\nEvery edit, suggestion and comment is tied to your Discord account. Names, colours and roles come from the server. If you're timed out in Discord, removed, or blocked from wiki editing, you can't post.\n\n## Writing pages\n\nPages use Markdown: `## Heading`, `**bold**`, `- list`, `[link](/wiki/the-den/faq)` and tables. Put `:::details Title` and `:::` around spoilers. A line with only `{{rules}}` or `{{channels}}` shows live server data.\n\n## Good pages\n\nKeep facts accurate, don't post personal details, and keep spoilers hidden.\n"
  },
  {
    "slug": [
      "guides",
      "help"
    ],
    "title": "Reporting & Getting Help",
    "group": "Guides",
    "summary": "Which route to use when something's wrong.",
    "access": "member",
    "body": "| You want to | Use |\n| --- | --- |\n| Report a person, a message or a safety worry privately | `/report` |\n| Talk something through with staff | `/ticket create` |\n| Ask a quick question | A staff member in the server |\n| Fix a wiki mistake | **Edit** on the page |\n\n## Reporting\n\n`/report` asks what kind of problem it is, who it's about and what happened. Message links help.\n\n## Tickets\n\nA ticket is a private channel for you and staff. You can add someone with `/ticket add`. When it's sorted, staff ask you to confirm closing it.\n\n## Emergencies\n\nStaff aren't emergency services or counsellors. If someone is in immediate danger, contact your local emergency number (000 in Australia), then tell staff.\n"
  },
  {
    "slug": [
      "guides",
      "moderator-applications"
    ],
    "title": "Moderator Application Guide",
    "group": "Guides",
    "summary": "What the application asks and how to answer it.",
    "access": "member",
    "body": "## Applying\n\nOpen [theden.rens.place/moderator-application](/moderator-application) and connect Discord. Your answers are private to staff.\n\n## What it asks\n\n| Question | What to tell us |\n| --- | --- |\n| Preferred name, age, timezone | The basics. |\n| Availability | The days and times you're usually around. |\n| Experience | Moderating or looking after any community. None is fine if you say so. |\n| Why moderate The Den | What you want to do for it. |\n| Handling a conflict | Walk through what you'd actually do, step by step. |\n\n## What makes a good moderator\n\nStaying calm, being fair to people you don't like, knowing when to ask for help and keeping private things private.\n\n## After applying\n\nStaff review applications in Discord. There's no status page for these. Read the [Staff Moderation Guide](/wiki/staff/moderation-guide) once you're on the team.\n"
  },
  {
    "slug": [
      "botkisser",
      "privacy-policy"
    ],
    "title": "Privacy Policy",
    "group": "Botkisser",
    "summary": "What Botkisser and this wiki store, and why.",
    "access": "public",
    "body": "Botkisser is built and run by Aspen. This page says what it keeps.\n\n## Message logging\n\n**Botkisser records what Discord sends it, including the full text of messages, and edits and deletions where Discord provides them.** This is kept in a database with no automatic deletion. Deleted and edited messages can also be posted to staff log channels. Treat anything you post in the server as recorded.\n\n## Other things it stores\n\n- Discord IDs, names and avatars, plus server, channel, message and role IDs.\n- Moderation records: warnings, notes, cases and durations.\n- Levels, activity counts, game results and debrief data.\n- Tickets, verification applications, ban appeals and moderator applications, with your answers.\n- Your timezone, if you give it.\n- Your online status and the names of games Discord shows you playing, for activity stats.\n- Wiki edits, suggestions and discussion posts, with your Discord identity. Members can see these in page histories.\n\n## Services it uses\n\n- **Google Gemini:** some Arcade games send what you type as an answer to Gemini to be judged, and use it to write questions. Don't put personal details in game answers.\n- **Vercel** hosts the website, and **Upstash** (Redis) stores website data, including wiki history.\n- **Discord**, and for music, services such as YouTube and Spotify.\n\n## Why\n\nTo run the features, moderate the server, keep a record of staff actions and stop abuse.\n\n## What we don't do\n\nWe don't sell personal data.\n\n## Questions and removal\n\nContact Aspen on Discord or open a ticket. Some moderation records may be kept for safety.\n\n> This is a plain-language notice, not formal legal advice.\n"
  },
  {
    "slug": [
      "botkisser",
      "overview"
    ],
    "title": "Botkisser Overview",
    "group": "Botkisser",
    "summary": "What Botkisser does.",
    "access": "member",
    "body": "**Botkisser** is The Den's own bot, built and run by Aspen alone.\n\n| Area | Examples |\n| --- | --- |\n| Moderation | warnings, timeouts, bans, purge, rule enforcement, reports |\n| Community | verification, levels, intros, fireboard, sticky messages, reaction roles |\n| Support | tickets |\n| Fun | Arcade, music, Minecraft, debriefs |\n| Records | activity stats and event logging, see the [Privacy Policy](/wiki/botkisser/privacy-policy) |\n\nFound a bug? Tell Aspen or open a ticket.\n"
  },
  {
    "slug": [
      "botkisser",
      "getting-started"
    ],
    "title": "Getting Started",
    "group": "Botkisser",
    "summary": "Commands to try first.",
    "access": "member",
    "body": "- `/play` to open an Arcade game\n- `/music` for the music player\n- `/level` and `/leaderboard`\n- `/time` to see a member's local time\n- `/debrieflink` for your Den Debrief\n- `/report` and `/ticket create` for help\n\nType `/` in Discord to see what's available to you.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "leveling"
    ],
    "title": "Leveling",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "XP and levels from chatting.",
    "access": "member",
    "body": "Chatting earns XP. Check yourself with `/level`, and compare with `/leaderboard`. Use the [Level XP Calculator](/wiki/level-calculator) to see what a level takes. Going from level N to the next takes 75 + 100 × (N − 1) XP.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "moderation"
    ],
    "title": "Moderation",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Actions and records.",
    "access": "staff",
    "body": "Botkisser handles warnings, timeouts, kicks, bans, purges, locks and case history. How to use them is in the [Staff Moderation Guide](/wiki/staff/moderation-guide). Every command is listed in the [Commands Reference](/wiki/botkisser/commands).\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "tickets"
    ],
    "title": "Tickets",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Private channels with staff.",
    "access": "member",
    "body": "Open one with `/ticket create`. Add or remove someone with `/ticket add` and `/ticket remove`. Staff post the ticket panel and request closing with `/ticket-staff`.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "debrief"
    ],
    "title": "Den Debrief",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Your year in review.",
    "access": "member",
    "body": "`/debrief` opens it, `/debrieflink` DMs your personal page and `/debriefposter` DMs your poster. Don't share someone else's link or poster without permission.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "fireboard"
    ],
    "title": "Fireboard",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Popular messages, collected.",
    "access": "member",
    "body": "Messages that get enough reactions are featured on the fireboard. See `/fireleaderboard`, or `/fireboard` with a message link.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "sticky-messages"
    ],
    "title": "Sticky Messages",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Keep a message at the bottom of a channel.",
    "access": "staff",
    "body": "`/sticky set`, `/sticky edit` and `/sticky remove`. Use them sparingly.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "reaction-roles"
    ],
    "title": "Reaction Roles",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Roles from reactions.",
    "access": "admin",
    "body": "`/reactionrole add`, `remove` and `list`. The bot's role must sit above any role it hands out.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "rules-system"
    ],
    "title": "Rules System",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Showing and enforcing rules.",
    "access": "staff",
    "body": "`/rules show` quotes a rule, `/enforce` applies it and `/report` is how members report. Tiers are listed in [Rules for Staff](/wiki/staff/rules).\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "interviews"
    ],
    "title": "Interviews",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Applications and interview channels.",
    "access": "admin",
    "body": "`/interview post-button` posts the Apply / Verify button and `/interview close` closes an interview channel. The member's view is on [Verification](/wiki/start/verification).\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "site-sync"
    ],
    "title": "Site Sync",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "How server data reaches the site.",
    "access": "admin",
    "body": "Botkisser writes rules, enforcement tiers, channels, staff and server details to the site's generated data, then deploys. Aspen alone manages this. Pages edited in the browser override the repository's text.\n"
  },
  {
    "slug": [
      "botkisser",
      "features",
      "analytics"
    ],
    "title": "Analytics",
    "group": "Botkisser",
    "subgroup": "Features",
    "summary": "Activity records.",
    "access": "staff",
    "body": "`/activity` and `/messages_leaderboard` show activity. By default any member can run them. What is recorded is set out in the [Privacy Policy](/wiki/botkisser/privacy-policy). Don't share private records.\n"
  },
  {
    "slug": [
      "botkisser",
      "games",
      "arcade"
    ],
    "title": "Den Arcade",
    "group": "Botkisser",
    "subgroup": "Games",
    "summary": "Daily games in Discord and the browser.",
    "access": "member",
    "body": "Open a game with `/play` and see scores with `/stats`. Some games use Google Gemini to judge answers, so don't type personal details into them.\n"
  },
  {
    "slug": [
      "botkisser",
      "games",
      "fun-commands"
    ],
    "title": "Fun Commands",
    "group": "Botkisser",
    "subgroup": "Games",
    "summary": "Small games and pictures.",
    "access": "member",
    "body": "`/fun roll`, `flip`, `rps`, `pokemon` and `dadjoke`. `/pic cat`, `dog` and `fox`. Also `/haj` and `/heart`.\n"
  },
  {
    "slug": [
      "botkisser",
      "games",
      "minecraft"
    ],
    "title": "Minecraft",
    "group": "Botkisser",
    "subgroup": "Games",
    "summary": "The server commands.",
    "access": "member",
    "body": "`/mc setup` explains how to join and `/mc start` starts the server.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands"
    ],
    "title": "Commands Reference",
    "group": "Botkisser",
    "summary": "Every slash command.",
    "access": "member",
    "body": "Each page shows Discord’s default permission. Server settings can change it: see [Command Permissions](/wiki/botkisser/commands/permissions).\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| [/activity](/wiki/botkisser/commands/activity) | Everyone | User analytics |\n| [/announce](/wiki/botkisser/commands/announce) | Manage Server | Send an announcement with markdown formatting. |\n| [/ban](/wiki/botkisser/commands/ban) | Ban Members | Ban a member from the server |\n| [/case](/wiki/botkisser/commands/case) | Timeout Members | The /case commands. |\n| [/channel](/wiki/botkisser/commands/channel) | Manage Channels | The /channel commands. |\n| [/clean](/wiki/botkisser/commands/clean) | Manage Messages | Clean up the bot's responses |\n| [/cleanup_db](/wiki/botkisser/commands/cleanup_db) | Manage Server | Clean up old entries from the database |\n| [/crisis](/wiki/botkisser/commands/crisis) | Timeout Members | The /crisis commands. |\n| [/debrief](/wiki/botkisser/commands/debrief) | Everyone | Open your Den Debrief. |\n| [/debrief-admin](/wiki/botkisser/commands/debrief-admin) | Administrator | The /debrief-admin commands. |\n| [/debrieflink](/wiki/botkisser/commands/debrieflink) | Everyone | DM yourself a link to your page ✨ |\n| [/debriefposter](/wiki/botkisser/commands/debriefposter) | Everyone | DM yourself your Den Debrief poster 🖼️ |\n| [/enforce](/wiki/botkisser/commands/enforce) | Timeout Members | Enforce a server rule against a member (with confirmation). |\n| [/fireboard](/wiki/botkisser/commands/fireboard) | Everyone | View fireboard stats for a message. |\n| [/fireleaderboard](/wiki/botkisser/commands/fireleaderboard) | Everyone | See the fireboard leaderboard. |\n| [/fun](/wiki/botkisser/commands/fun) | Everyone | The /fun commands. |\n| [/haj](/wiki/botkisser/commands/haj) | Everyone | Give someone a custom Blåhaj totem |\n| [/heart](/wiki/botkisser/commands/heart) | Everyone | Unit Heart |\n| [/ignored](/wiki/botkisser/commands/ignored) | Manage Server | List ignored users, roles, and channels |\n| [/interview](/wiki/botkisser/commands/interview) | Manage Channels | The /interview commands. |\n| [/intro](/wiki/botkisser/commands/intro) | Everyone | Send your intro or someone else's |\n| [/kick](/wiki/botkisser/commands/kick) | Kick Members | Kick a member from the server |\n| [/leaderboard](/wiki/botkisser/commands/leaderboard) | Everyone | Check the server's leaderboard. |\n| [/level](/wiki/botkisser/commands/level) | Everyone | Check the level and XP of a user. |\n| [/level-admin](/wiki/botkisser/commands/level-admin) | Manage Server | The /level-admin commands. |\n| [/lockdown](/wiki/botkisser/commands/lockdown) | Manage Channels | The /lockdown commands. |\n| [/mc](/wiki/botkisser/commands/mc) | Everyone | The /mc commands. |\n| [/members](/wiki/botkisser/commands/members) | Manage Roles | List members in specified roles |\n| [/messages_leaderboard](/wiki/botkisser/commands/messages_leaderboard) | Everyone | Most active users |\n| [/music](/wiki/botkisser/commands/music) | Everyone | Get the link to the shared music player. |\n| [/mute](/wiki/botkisser/commands/mute) | Timeout Members | Mute a member |\n| [/note](/wiki/botkisser/commands/note) | Timeout Members | The /note commands. |\n| [/pic](/wiki/botkisser/commands/pic) | Everyone | The /pic commands. |\n| [/play](/wiki/botkisser/commands/play) | Everyone | Play a game |\n| [/purge](/wiki/botkisser/commands/purge) | Manage Messages | The /purge commands. |\n| [/reactionrole](/wiki/botkisser/commands/reactionrole) | Manage Roles | The /reactionrole commands. |\n| [/refresh_intros](/wiki/botkisser/commands/refresh_intros) | Manage Server | Refresh the intro Excel file |\n| [/report](/wiki/botkisser/commands/report) | Everyone | Report an issue to staff privately. |\n| [/rules](/wiki/botkisser/commands/rules) | Everyone | Show information about a server rule. |\n| [/softban](/wiki/botkisser/commands/softban) | Ban Members | Softban a member (kick with message deletion) |\n| [/stats](/wiki/botkisser/commands/stats) | Everyone | Leaderboard and your stats |\n| [/sticky](/wiki/botkisser/commands/sticky) | Manage Messages | The /sticky commands. |\n| [/temprole](/wiki/botkisser/commands/temprole) | Manage Roles | Assign a temporary role |\n| [/ticket](/wiki/botkisser/commands/ticket) | Everyone | The /ticket commands. |\n| [/ticket-staff](/wiki/botkisser/commands/ticket-staff) | Manage Channels | The /ticket-staff commands. |\n| [/time](/wiki/botkisser/commands/time) | Everyone | See the current time for a member |\n| [/unban](/wiki/botkisser/commands/unban) | Ban Members | Unban a user from the server |\n| [/unmute](/wiki/botkisser/commands/unmute) | Timeout Members | Unmute a member |\n| [/voice](/wiki/botkisser/commands/voice) | Deafen Members | The /voice commands. |\n| [/warn](/wiki/botkisser/commands/warn) | Timeout Members | Warn a member |\n| [/warnings](/wiki/botkisser/commands/warnings) | Timeout Members | The /warnings commands. |\n"
  },
  {
    "slug": [
      "level-calculator"
    ],
    "title": "Level XP Calculator",
    "group": "Botkisser",
    "summary": "XP and messages needed for a level.",
    "access": "member",
    "body": "Use the [Level XP Calculator](/wiki/level-calculator).\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "activity"
    ],
    "title": "/activity",
    "group": "Botkisser Commands",
    "summary": "User analytics",
    "access": "member",
    "body": "User analytics\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/activity [member]` | Everyone | User analytics |\n\n`<required>` `[optional]`\n\n## Notes\n\nBy default anyone can view any member’s activity.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "announce"
    ],
    "title": "/announce",
    "group": "Botkisser Commands",
    "summary": "Send an announcement with markdown formatting.",
    "access": "staff",
    "body": "Send an announcement with markdown formatting.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/announce <content> [channel]` | Manage Server | Send an announcement with markdown formatting. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "ban"
    ],
    "title": "/ban",
    "group": "Botkisser Commands",
    "summary": "Ban a member from the server",
    "access": "staff",
    "body": "Ban a member from the server\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/ban <member> [duration] [reason]` | Ban Members | Ban a member from the server |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "case"
    ],
    "title": "/case",
    "group": "Botkisser Commands",
    "summary": "The /case commands.",
    "access": "staff",
    "body": "The /case commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/case history <member> [page]` | Timeout Members | View moderation logs for a member |\n| `/case view <case_id>` | Timeout Members | View details of a specific case |\n| `/case reason <case_id> <reason>` | Timeout Members | Update reason for a mod log case |\n| `/case active <member> [page]` | Timeout Members | View active moderations for a member |\n| `/case stats <member>` | Timeout Members | View moderation statistics for a moderator |\n| `/case duration <case_id> <limit>` | Timeout Members | Change duration of a timed moderation |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "channel"
    ],
    "title": "/channel",
    "group": "Botkisser Commands",
    "summary": "The /channel commands.",
    "access": "staff",
    "body": "The /channel commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/channel lock [channel] [duration] [message]` | Manage Channels | Lock a text channel |\n| `/channel unlock [channel] [message]` | Manage Channels | Unlock a previously locked channel |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "clean"
    ],
    "title": "/clean",
    "group": "Botkisser Commands",
    "summary": "Clean up the bot's responses",
    "access": "staff",
    "body": "Clean up the bot's responses\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/clean [amount]` | Manage Messages | Clean up the bot's responses |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "cleanup_db"
    ],
    "title": "/cleanup_db",
    "group": "Botkisser Commands",
    "summary": "Clean up old entries from the database",
    "access": "staff",
    "body": "Clean up old entries from the database\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/cleanup_db` | Manage Server | Clean up old entries from the database |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "crisis"
    ],
    "title": "/crisis",
    "group": "Botkisser Commands",
    "summary": "The /crisis commands.",
    "access": "staff",
    "body": "The /crisis commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/crisis start <member>` | Timeout Members | Put a member in the Crisis Channel |\n| `/crisis end <member>` | Timeout Members | Allow a member to move from Crisis Channel |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "debrief"
    ],
    "title": "/debrief",
    "group": "Botkisser Commands",
    "summary": "Open your Den Debrief.",
    "access": "member",
    "body": "Open your Den Debrief.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/debrief [debug] [member]` | Everyone | Open your Den Debrief. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "debrief-admin"
    ],
    "title": "/debrief-admin",
    "group": "Botkisser Commands",
    "summary": "The /debrief-admin commands.",
    "access": "staff",
    "body": "The /debrief-admin commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/debrief-admin post` | Administrator | Post a 12 Days launch button in this channel |\n| `/debrief-admin refresh` | Administrator | Force-reload every open debrief window (admin only) |\n| `/debrief-admin render [publish] [deploy_site] [render_only] [year] [rescan_days] [review] [help]` | Administrator | Render the Den Debrief now (admin only) |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "debrieflink"
    ],
    "title": "/debrieflink",
    "group": "Botkisser Commands",
    "summary": "DM yourself a link to your page ✨",
    "access": "member",
    "body": "DM yourself a link to your page ✨\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/debrieflink` | Everyone | DM yourself a link to your page ✨ |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "debriefposter"
    ],
    "title": "/debriefposter",
    "group": "Botkisser Commands",
    "summary": "DM yourself your Den Debrief poster 🖼️",
    "access": "member",
    "body": "DM yourself your Den Debrief poster 🖼️\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/debriefposter` | Everyone | DM yourself your Den Debrief poster 🖼️ |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "enforce"
    ],
    "title": "/enforce",
    "group": "Botkisser Commands",
    "summary": "Enforce a server rule against a member (with confirmation).",
    "access": "staff",
    "body": "Enforce a server rule against a member (with confirmation).\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/enforce [user] [rule] [severity] [reason]` | Timeout Members | Enforce a server rule against a member (with confirmation). |\n\n`<required>` `[optional]`\n\n## Notes\n\nIf you lack the permission for the action, it is sent for admin review.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "fireboard"
    ],
    "title": "/fireboard",
    "group": "Botkisser Commands",
    "summary": "View fireboard stats for a message.",
    "access": "member",
    "body": "View fireboard stats for a message.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/fireboard <link>` | Everyone | View fireboard stats for a message. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "fireleaderboard"
    ],
    "title": "/fireleaderboard",
    "group": "Botkisser Commands",
    "summary": "See the fireboard leaderboard.",
    "access": "member",
    "body": "See the fireboard leaderboard.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/fireleaderboard` | Everyone | See the fireboard leaderboard. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "fun"
    ],
    "title": "/fun",
    "group": "Botkisser Commands",
    "summary": "The /fun commands.",
    "access": "member",
    "body": "The /fun commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/fun roll [dice]` | Everyone | Roll a dice. Format: NdM (e.g., 2d6) |\n| `/fun flip` | Everyone | Flip a coin. |\n| `/fun rps <choice>` | Everyone | Play Rock, Paper, Scissors. |\n| `/fun pokemon` | Everyone | Play Who's That Pokémon? |\n| `/fun dadjoke` | Everyone | Tell a dad joke. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "haj"
    ],
    "title": "/haj",
    "group": "Botkisser Commands",
    "summary": "Give someone a custom Blåhaj totem",
    "access": "member",
    "body": "Give someone a custom Blåhaj totem\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/haj <player> <variant>` | Everyone | Give someone a custom Blåhaj totem |\n\n`<required>` `[optional]`\n\n## Notes\n\n`player` is a Minecraft username and `variant` picks the Blåhaj.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "heart"
    ],
    "title": "/heart",
    "group": "Botkisser Commands",
    "summary": "Unit Heart",
    "access": "member",
    "body": "Unit Heart\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/heart <memorycode>` | Everyone | Unit Heart |\n\n`<required>` `[optional]`\n\n## Notes\n\n`memorycode` is required.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "ignored"
    ],
    "title": "/ignored",
    "group": "Botkisser Commands",
    "summary": "List ignored users, roles, and channels",
    "access": "staff",
    "body": "List ignored users, roles, and channels\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/ignored` | Manage Server | List ignored users, roles, and channels |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "interview"
    ],
    "title": "/interview",
    "group": "Botkisser Commands",
    "summary": "The /interview commands.",
    "access": "staff",
    "body": "The /interview commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/interview post-button` | Manage Channels | Post a Q&A start button in this channel. |\n| `/interview close` | Manage Channels | Close interview channel. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "intro"
    ],
    "title": "/intro",
    "group": "Botkisser Commands",
    "summary": "Send your intro or someone else's",
    "access": "member",
    "body": "Send your intro or someone else's\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/intro [member] [row_num]` | Everyone | Send your intro or someone else's |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "kick"
    ],
    "title": "/kick",
    "group": "Botkisser Commands",
    "summary": "Kick a member from the server",
    "access": "staff",
    "body": "Kick a member from the server\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/kick <member> [reason]` | Kick Members | Kick a member from the server |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "leaderboard"
    ],
    "title": "/leaderboard",
    "group": "Botkisser Commands",
    "summary": "Check the server's leaderboard.",
    "access": "member",
    "body": "Check the server's leaderboard.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/leaderboard` | Everyone | Check the server's leaderboard. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "level"
    ],
    "title": "/level",
    "group": "Botkisser Commands",
    "summary": "Check the level and XP of a user.",
    "access": "member",
    "body": "Check the level and XP of a user.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/level [member]` | Everyone | Check the level and XP of a user. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "level-admin"
    ],
    "title": "/level-admin",
    "group": "Botkisser Commands",
    "summary": "The /level-admin commands.",
    "access": "staff",
    "body": "The /level-admin commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/level-admin set <member> <level>` | Manage Server | Set a user's level. |\n| `/level-admin add-xp <member> <amount>` | Manage Server | Add XP to a user. |\n| `/level-admin remove-xp <member> <amount>` | Manage Server | Remove XP from a user. |\n| `/level-admin grant <member> <amount>` | Manage Server | Grant levels to a user. |\n| `/level-admin revoke <member> <amount>` | Manage Server | Revoke levels from a user. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "lockdown"
    ],
    "title": "/lockdown",
    "group": "Botkisser Commands",
    "summary": "The /lockdown commands.",
    "access": "staff",
    "body": "The /lockdown commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/lockdown start [message]` | Manage Channels | Lock all text channels (except excluded) |\n| `/lockdown end [message]` | Manage Channels | End server lockdown and unlock affected channels |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "mc"
    ],
    "title": "/mc",
    "group": "Botkisser Commands",
    "summary": "The /mc commands.",
    "access": "member",
    "body": "The /mc commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/mc start` | Everyone | Start the Season 3 Minecraft Server |\n| `/mc setup` | Everyone | Setup instructions for joining the Minecraft server. |\n\n`<required>` `[optional]`\n\n## Notes\n\nBy default anyone can start the server. Server settings in Discord may restrict it.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "members"
    ],
    "title": "/members",
    "group": "Botkisser Commands",
    "summary": "List members in specified roles",
    "access": "staff",
    "body": "List members in specified roles\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/members <roles>` | Manage Roles | List members in specified roles |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "messages_leaderboard"
    ],
    "title": "/messages_leaderboard",
    "group": "Botkisser Commands",
    "summary": "Most active users",
    "access": "member",
    "body": "Most active users\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/messages_leaderboard` | Everyone | Most active users |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "music"
    ],
    "title": "/music",
    "group": "Botkisser Commands",
    "summary": "Get the link to the shared music player.",
    "access": "member",
    "body": "Get the link to the shared music player.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/music` | Everyone | Get the link to the shared music player. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "mute"
    ],
    "title": "/mute",
    "group": "Botkisser Commands",
    "summary": "Mute a member",
    "access": "staff",
    "body": "Mute a member\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/mute <member> [duration] [reason]` | Timeout Members | Mute a member |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "note"
    ],
    "title": "/note",
    "group": "Botkisser Commands",
    "summary": "The /note commands.",
    "access": "staff",
    "body": "The /note commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/note add <member> <text>` | Timeout Members | Add a note about a member |\n| `/note list <member>` | Timeout Members | View notes for a member |\n| `/note edit <member> <index> <text>` | Timeout Members | Edit a note about a member |\n| `/note delete <member> <index>` | Timeout Members | Delete a note about a member |\n| `/note clear <member>` | Timeout Members | Delete all notes for a member |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "pic"
    ],
    "title": "/pic",
    "group": "Botkisser Commands",
    "summary": "The /pic commands.",
    "access": "member",
    "body": "The /pic commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/pic cat` | Everyone | Get a random cat picture. |\n| `/pic dog` | Everyone | Get a random dog picture. |\n| `/pic fox` | Everyone | Get a random fox picture. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "play"
    ],
    "title": "/play",
    "group": "Botkisser Commands",
    "summary": "Play a game",
    "access": "member",
    "body": "Play a game\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/play [game] [mode]` | Everyone | Play a game |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "purge"
    ],
    "title": "/purge",
    "group": "Botkisser Commands",
    "summary": "The /purge commands.",
    "access": "staff",
    "body": "The /purge commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/purge after <message_id_or_link>` | Manage Messages | Delete all messages after the given message ID or link |\n| `/purge between <message_id_1> <message_id_2>` | Manage Messages | Delete all messages between two message IDs or links |\n| `/purge count <number>` | Manage Messages | Delete a number of recent messages |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "reactionrole"
    ],
    "title": "/reactionrole",
    "group": "Botkisser Commands",
    "summary": "The /reactionrole commands.",
    "access": "staff",
    "body": "The /reactionrole commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/reactionrole add <message> <emoji> <role>` | Manage Roles | Make an emoji on a message give (and un-reacting remove) a role |\n| `/reactionrole remove <message> <emoji>` | Manage Roles | Stop an emoji on a message giving its role |\n| `/reactionrole list` | Manage Roles | Show this server's reaction roles |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "refresh_intros"
    ],
    "title": "/refresh_intros",
    "group": "Botkisser Commands",
    "summary": "Refresh the intro Excel file",
    "access": "staff",
    "body": "Refresh the intro Excel file\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/refresh_intros` | Manage Server | Refresh the intro Excel file |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "report"
    ],
    "title": "/report",
    "group": "Botkisser Commands",
    "summary": "Report an issue to staff privately.",
    "access": "member",
    "body": "Report an issue to staff privately.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/report [report_type] [details]` | Everyone | Report an issue to staff privately. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "rules"
    ],
    "title": "/rules",
    "group": "Botkisser Commands",
    "summary": "Show information about a server rule.",
    "access": "member",
    "body": "Show information about a server rule.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/rules show <rule> [ephemeral]` | Everyone | Show information about a server rule. |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "softban"
    ],
    "title": "/softban",
    "group": "Botkisser Commands",
    "summary": "Softban a member (kick with message deletion)",
    "access": "staff",
    "body": "Softban a member (kick with message deletion)\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/softban <member> [reason]` | Ban Members | Softban a member (kick with message deletion) |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "stats"
    ],
    "title": "/stats",
    "group": "Botkisser Commands",
    "summary": "Leaderboard and your stats",
    "access": "member",
    "body": "Leaderboard and your stats\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/stats <game>` | Everyone | Leaderboard and your stats |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "sticky"
    ],
    "title": "/sticky",
    "group": "Botkisser Commands",
    "summary": "The /sticky commands.",
    "access": "staff",
    "body": "The /sticky commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/sticky set <message>` | Manage Messages | Stick a message to the channel |\n| `/sticky remove` | Manage Messages | Remove sticky message from this channel |\n| `/sticky edit <new_message>` | Manage Messages | Edit the sticky message in this channel |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "temprole"
    ],
    "title": "/temprole",
    "group": "Botkisser Commands",
    "summary": "Assign a temporary role",
    "access": "staff",
    "body": "Assign a temporary role\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/temprole <member> <role> <duration>` | Manage Roles | Assign a temporary role |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "ticket"
    ],
    "title": "/ticket",
    "group": "Botkisser Commands",
    "summary": "The /ticket commands.",
    "access": "member",
    "body": "The /ticket commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/ticket create` | Everyone | Create a ticket |\n| `/ticket add <member>` | Everyone | Add member to ticket |\n| `/ticket remove <member>` | Everyone | Remove member from ticket |\n\n`<required>` `[optional]`\n\n## Notes\n\nWhoever opened a ticket can also add and remove people.\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "ticket-staff"
    ],
    "title": "/ticket-staff",
    "group": "Botkisser Commands",
    "summary": "The /ticket-staff commands.",
    "access": "staff",
    "body": "The /ticket-staff commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/ticket-staff panel` | Manage Channels | Post ticket panel |\n| `/ticket-staff request-close` | Manage Channels | Request ticket close (staff) |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "time"
    ],
    "title": "/time",
    "group": "Botkisser Commands",
    "summary": "See the current time for a member",
    "access": "member",
    "body": "See the current time for a member\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/time <member>` | Everyone | See the current time for a member |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "unban"
    ],
    "title": "/unban",
    "group": "Botkisser Commands",
    "summary": "Unban a user from the server",
    "access": "staff",
    "body": "Unban a user from the server\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/unban <user_id> [reason]` | Ban Members | Unban a user from the server |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "unmute"
    ],
    "title": "/unmute",
    "group": "Botkisser Commands",
    "summary": "Unmute a member",
    "access": "staff",
    "body": "Unmute a member\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/unmute <member> [reason]` | Timeout Members | Unmute a member |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "voice"
    ],
    "title": "/voice",
    "group": "Botkisser Commands",
    "summary": "The /voice commands.",
    "access": "staff",
    "body": "The /voice commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/voice deafen <member>` | Deafen Members | Deafen a member in voice channel |\n| `/voice undeafen <member>` | Deafen Members | Undeafen a member in voice channel |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "warn"
    ],
    "title": "/warn",
    "group": "Botkisser Commands",
    "summary": "Warn a member",
    "access": "staff",
    "body": "Warn a member\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/warn <member> [reason]` | Timeout Members | Warn a member |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "warnings"
    ],
    "title": "/warnings",
    "group": "Botkisser Commands",
    "summary": "The /warnings commands.",
    "access": "staff",
    "body": "The /warnings commands.\n\n## Usage\n\n| Command | Who | What it does |\n| --- | --- | --- |\n| `/warnings list <member>` | Timeout Members | View warnings for a member |\n| `/warnings delete <member> <index>` | Timeout Members | Delete a warning from a member |\n\n`<required>` `[optional]`\n"
  },
  {
    "slug": [
      "botkisser",
      "commands",
      "permissions"
    ],
    "title": "Command Permissions",
    "group": "Botkisser Commands",
    "summary": "Server-specific permission overrides.",
    "access": "member",
    "body": "{{command-permissions}}\n"
  },
  {
    "slug": [
      "arg",
      "musical-memories"
    ],
    "title": "Musical Memories",
    "group": "ARG",
    "subgroup": "Overview",
    "summary": "Overview of the Musical Memories ARG project.",
    "access": "member",
    "body": "**Musical Memories** is an alternate-reality game (ARG) project for The Den.\n\nIt mixes story, puzzles, Discord community play, and web-based moments. Players follow clues, solve puzzles, and uncover story pieces over time.\n\n## Status\n\n- **Arc 1** — completed. See the [Arc 1 summary](/wiki/arg/arc-1) and [Archive](/wiki/arg/archive).\n- **Arc 2** — on hold: play stopped on 6 January 2026. See [Arc 2](/wiki/arg/arc-2).\n- **Winter Signal** — seasonal story game. See [Winter Signal](/wiki/arg/archive/winter-signal).\n\n## How it works (general)\n\n- Clues may appear in Discord, on the site, or in other places.\n- Puzzles are meant to be solved by reasoning and collaboration.\n- The wiki keeps lore/records organized so players can catch up.\n\n## Archive\n\nThe full Musical Memories archive is now native to the wiki: [Open ARG Archive](/wiki/arg/archive).\n\n## Notes for editors\n\nARG pages are core pages, so member edits wait for staff approval. Keep unreleased answers out.\n"
  },
  {
    "slug": [
      "arg",
      "archive"
    ],
    "title": "ARG Archive",
    "group": "ARG",
    "subgroup": "Overview",
    "summary": "Archive of earlier ARG material.",
    "access": "member",
    "body": "This section preserves older ARG material natively in the wiki.\n\n## Musical Memories\n\n- [Archive Overview](/wiki/arg/archive/overview)\n- [Caveats](/wiki/arg/archive/caveats)\n\n### Arc 1 (Jul–Sep 2025)\n\n- [Synopsis](/wiki/arg/archive/arc-1-synopsis)\n- [Final Transmission](/wiki/arg/archive/arc-1-transmission)\n- [Timeline](/wiki/arg/archive/arc-1-timeline)\n- [Puzzle Chain](/wiki/arg/archive/arc-1-puzzles)\n- [The 15 Memories](/wiki/arg/archive/arc-1-memories)\n- [Tracking Sheet](/wiki/arg/archive/arc-1-tracking-sheet)\n- [Pinned Messages](/wiki/arg/archive/arc-1-pins)\n- [Open Questions](/wiki/arg/archive/arc-1-open-questions)\n\n### Arc 2 (Dec 2025 – Jan 2026)\n\n- [Synopsis](/wiki/arg/archive/arc-2-synopsis)\n- [Timeline](/wiki/arg/archive/arc-2-timeline)\n- [Puzzle Chain](/wiki/arg/archive/arc-2-puzzles)\n- [Pinned Messages](/wiki/arg/archive/arc-2-pins)\n- [Open Questions](/wiki/arg/archive/arc-2-open-questions)\n\n### Winter Signal (Dec 2026)\n\n- [Overview](/wiki/arg/archive/winter-signal)\n- [Days 1–12](/wiki/arg/archive/winter-signal-days)\n- [N's Final Message](/wiki/arg/archive/winter-signal-final-message)\n"
  },
  {
    "slug": [
      "arg",
      "arc-1"
    ],
    "title": "Arc 1",
    "group": "ARG",
    "subgroup": "Overview",
    "summary": "Arc 1 summary and history.",
    "access": "member",
    "body": "Arc 1 of *Musical Memories* is complete.\n\n## Summary\n\nArc 1 introduced the ARG format to The Den: clues, community puzzle-solving, and story reveals. The detailed historical record is preserved in the [ARG Archive](/wiki/arg/archive).\n\n## Key points\n\n- Arc 1 is **finished**.\n- The original wiki is preserved natively in the ARG Archive.\n- Canon/history should be preserved; don't rewrite what players were told.\n\n## Where to read\n\n- [Arc 1 Synopsis](/wiki/arg/archive/arc-1-synopsis)\n- [Arc 1 Timeline](/wiki/arg/archive/arc-1-timeline)\n- [Arc 1 Puzzle Chain](/wiki/arg/archive/arc-1-puzzles)\n- [Arc 1 Final Transmission](/wiki/arg/archive/arc-1-transmission)\n- [The 15 Memories](/wiki/arg/archive/arc-1-memories)\n- [Full ARG Archive](/wiki/arg/archive)\n"
  },
  {
    "slug": [
      "arg",
      "arc-2"
    ],
    "title": "Arc 2",
    "group": "ARG",
    "subgroup": "Overview",
    "summary": "Arc 2 status (no spoilers).",
    "access": "member",
    "body": "Arc 2 is the second chapter of *Musical Memories*.\n\n## Status\n\nPlay stopped on 6 January 2026 with the puzzle unsolved. The archive below records what happened, so expect spoilers there.\n\n## Archive\n\n- [Arc 2 Synopsis (archive)](/wiki/arg/archive/arc-2-synopsis)\n- [Arc 2 Timeline (archive)](/wiki/arg/archive/arc-2-timeline)\n- [Arc 2 Puzzle Chain (archive)](/wiki/arg/archive/arc-2-puzzles)\n- [Full ARG Archive](/wiki/arg/archive)\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "overview"
    ],
    "title": "Archive Overview",
    "group": "ARG",
    "subgroup": "Overview",
    "summary": "Overview of the Musical Memories archive.",
    "access": "member",
    "body": "This archive covers both arcs, up to 15 April 2026, and [Winter Signal](/wiki/arg/archive/winter-signal) (13 to 24 December 2026).\n\nMusical Memories is a Discord ARG run around an account called Nyvix (username unit.heart). It played out mainly in the server's heart channel from 17 July 2025 to 6 January 2026, in two arcs.\n\n- The channel holds 2,825 messages from 18 accounts, with 16 pinned.\n- The most active posters there are Kitty, Aspen and Imperfect Imp.\n- All times in this doc are UTC.\n\n| Name | Role |\n| --- | --- |\n| Aspen | Runs the game, with help from staff |\n| Kitty | Main solver |\n| Imperfect Imp | Main solver |\n| Nyvix | The ARG account (earlier named drkkssr) |\n| Vixie, Howl, Kumik, mint | Regular participants |\n| Botkisser | Server bot, used in puzzles |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-synopsis"
    ],
    "title": "Arc 1 — Synopsis",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "Arc 1 plot synopsis.",
    "access": "member",
    "body": "The first arc runs from 17 July to the finale on 12 August, then an epilogue that trails off on 2 September. Its core is a puzzle chain: find 15 songs, turn their memory numbers into a phrase, use the phrase to reorder the lyrics into a story, make a bot say a code, and follow the code to a final page.\n\n## The awakening (17 July – 1 August)\n\nA stranger calling itself Unit H-3ΔR₮ (\"Unit Heart\") appears in the server. It seems to be a robot whose memories and emotions are corrupted. It DMs Kitty and gives her the task of rebuilding \"the memory of the music that once was\", and tells her not to face it alone. The account had first joined on 15 July and was banned within hours. Staff un-banned it on 17 July and Aspen gave it a higher role, with the aim of making Kitty the only person who could interact with it.\n\nThe players learn that the answers are songs by furry musicians. Aspen, who helps run the game, nudges them away from a long tangent about YonKaGor. The first solid find is \"I Need Somebody\" by Verplex, reached through green and purple as the artist's colours.\n\nIn late July the account goes quiet, and Aspen supplies \"Memory 0x41\" on its behalf. Nyvix then returns with an encoded string; Kitty decodes it on 1 August and gets its real name, Nyvix. Aspen later says the first WAV file, \"Memory 0x1\", was only a pointer into the ARG and belonged to a scrapped first plot.\n\n## The numbered memories (2–9 August)\n\nFrom 2 August, Nyvix and Aspen DM numbered lyric fragments (\"Memory 0x45: The sunrise somehow washes me awake.\") to a widening circle of players. Fifteen fragments exist, each pointing to a song, and holders are asked to pass them on in heart. Nyvix names the last holders on 6 August. The players then notice that the hex numbers are ASCII codes, so the 15 memories also spell 15 letters. Imperfect Imp collects them, and Kitty solves the anagram on 9 August: \"Musical Memories\", the name of the whole game. Nyvix answers: \"Maybe we androids are friends? ... Friends grant entry.\"\n\n## The story (9–10 August)\n\nThe phrase is also a key. Putting the 15 lyric fragments in the order that spells \"MUSICAL MEMORIES\" gives a story. Repeated letters (three Ms, two Is, two Es, two Ss) leave several lines interchangeable, so the players test orders with Aspen. The finished text reads as a person being guilt-tripped by an ex into blaming themselves, and Aspen says that is the right track. A sixteenth song, \"You're Just Like Pop Music\", sits outside the ordering.\n\n## Botkisser, the video and the finale (10–12 August)\n\n\"Friends grant entry\" points to the server bot Botkisser, the second android. The players must discover that it answers to a command, and then guess a code: every wrong guess returns \"X\". After brute-force attempts the bot returns disPxPyevwc, which is a YouTube video ID for a Weezer-themed clip celebrating that Unit Heart is saved. Aspen says the video itself is the hint: a single hidden frame near the end (about 1:51) shows https://the-fur-den.vercel.app and the word COLOUR in faint lettering on the blue background. Before it, the video counts down from 10, then shows “Wow! Nice job!”, “You did it!!!!!!”, “COOL!”, “Congrats!”, “why are you still here?”, “well uhhhhhhhh here you go i guess!” and “wait...... this colour.....”. On 12 August Kitty samples the blue of the Weezer background, #009BCE, and Imperfect Imp works out it belongs in the path, not after a #. the-fur-den.vercel.app/009BCE (the Den’s website at the time, now theden.rens.place) opens the finale, a long story written by Aspen. Kitty and Imperfect Imp finish it that night. Aspen says every hint lyric is woven into it, and that some doors are \"left open\".\n\nBehind the scenes, Aspen later says she restructured the whole ARG halfway through and rebuilt it around earlier theories by Imperfect Imp: guessing the plotline, the YouTube video and the hex codes.\n\n## The finale story\n\nContent note: the finale deals with an abusive relationship and thoughts of suicide. This summary leaves out the details.\n\nThe finale text is Nyvix's first-person account of his life, told through the 15 songs in solving order. Nyvix was a Protogen who loved music, who grew up never knowing his maker and wanted to feel love (song 1). He met a fox who said he loved him, but the relationship was abusive (songs 2 and 3). After he ran, he felt worthless and had thoughts of ending his life (songs 4 and 5; details omitted here). He missed the fox and wandered in the rain (songs 6 and 7), told everyone he was fine (song 8) and gave up on love (song 9). In despair he damaged his own charging port (song 10), tried to forget it all (songs 11 and 12), and uploaded part of himself to a computer in a bunker (song 13). He was left trapped, watching sunrises with no battery (song 14), and ends on \"Birds and Foxes\", an homage to the life he wished he had led (song 15). The players' reassembly restores him, and he thanks the Den: \"What makes a life is the memories, the good and the bad. You gave me back mine... My musical memories.\" The text closes with: \"when you finish a chapter... it leaves a door open for stories to come.\" Sudalis is not named in it.\n\n## Epilogue: Sudalis (17 August – 2 September)\n\nAspen pins the full finale text on 22 August. The name Sudalis first appears on 17 August, when the Nyvix account tells Kitty by DM: \"In any case, not all was found. Sudalis did well at puppeteering.\" Players read Sudalis as whoever had been puppeteering Nyvix. Aspen steers them with puns and hints: \"not quite an anagram\", \"UwUntu\", then the Linux command sudo. She confirms \"Super User\" (not \"Substitute User\"), says the three Ms were significant, then that zero-width characters make the M count unreliable, then that the Ms \"were a decoy\". Nyvix posts \"I was uploaded to a computer\" on 31 August. The thread ends on 2 September without a resolution, and on 10 September Aspen says she may stop after one arc (see Open questions).\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-transmission"
    ],
    "title": "Arc 1 — Final Transmission",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "The final transmission text from Arc 1.",
    "access": "member",
    "body": "The finale page at theden.rens.place/009BCE played Nyvix's final transmission after the players solved the Arc 1 puzzle chain.\n\n**Content warning (Arc 1 finale / distressing themes):** includes references to abuse, suicidal ideation, self-harm, and despair.\n\n:::details Click to reveal\nDear Den,\n\nThank you for your help.\n\nMy name is Nyvix. Thanks to your help, I remember who I was, who I am.\n\nI was a Protogen. All I wanted was to be someone’s other half.\n\nI loved music. It resonated with me… It was the language of my world… my universe.\n\nYou re-membered my story, retold it.\n\nI suppose I owe you an explanation as to what you have just done.\n\nI was a lonely man, desperate for love.\n\nI never knew my maker, they died when I was very young.\n\nThis left a void in my heart, a negative space where love should be. I wanted to feel love.\n\nThis is the first piece of the puzzle that you just put back together: I need Somebody, by Verplex.\n\nThere came a time where I grew up. I became an adult. I found someone, a fox. He told me he loved me, and I believed him.\n\nIt still hurts to admit, but that sly fox did horrible things to me. Things no one should ever experience. I never realised what was happening, I thought this was love.\n\nWhen I eventually realised, I would question him about why he did what he did. He always played off his abuse and said he knew how I felt. He would tell me, \"I know too well how it feels.\" He would tell me this is how it’s meant to be.\n\nThis was the second memory you recovered: Infamous, by Ivycomb.\n\nAfter a few years of tolerating the pain, because I couldn’t live without love any longer, I snapped. I couldn’t take it anymore. He threatened my life. I ran. And whenever I looked back, I was struck by the hindsight that I didn’t know I was used.\n\nOur third piece: Fallacy, by YonKaGor.\n\nAs you could probably imagine, his actions left a massive impact on me. I felt worthless. I wanted to die. I justified my thoughts, that if I died, I won’t matter anyway.\n\nSong 4: Another Mistake, by YonKaGor.\n\nUnfortunately, I only got worse. I didn’t accept help, I figured it was no use. I thought it’s too late.\n\nThis is the 5th song: Too Late 2, by Snuffles.\n\nAlthough he did terrible things, I still missed him. I missed his precious words, the three he told me every day. I ran, only to be drenched by the rain. I liked it, though it left echoes of you, loud enough to be heard throughout the universe. Each drop whispered promises you never kept.\n\nThis was song 6: Linger in the Rain, by YonKaGor. I loved the song but could never remember the lyrics.\n\nOut in this rain, I felt free, but I couldn’t shake the nagging feeling. Feeling cold, feel alone.\n\nThis was song number 7: this thought, by Snuffles.\n\nEveryone always asked how my day was, every single day. I told them I was fine because my feelings weren’t anything special. \"I’m sure it’s normal,\" I told myself.\n\nThis was song number 8: It’s normal, by YonKaGor.\n\nI gave up on life, and life gave up on me. I never tried again to find love. I can’t ever fuck it up if I never even bother. Looking back… this was the worst thing to do.\n\nSong 9: KATAMARI, by femtanyl. The screaming of the song echoed the everlasting static left in my head.\n\nIt all got too much for me. The lack of support. The guilt. The hurt. The fear. The love. The longing.\n\nI did the only thing I could think of to silence the voices.\n\nI was getting desperate.\n\nTrigger warning: I messed around with my charger. I wasn’t solar, like these new toasters. I removed the power transformer and plugged myself in. (Don’t ask how a Protogen charges, by the way.)\n\nRemoving this part meant I had 17 times the charging voltage flowing into me (Get your mind out of the gutter). It fried the charging port. I could never recharge. I’ve tried so many times, but yet again, I was left to continue suffering... for now.\n\nThis was memory number 10: Top 10 Things to Do Before You Die.\n\nI then did my best to try and forget all of this. I figured it would be easier on my heart, to leave them all behind, all the crusades of guilt. It took a while… to remember to forget them all… when I was feeling like it was all too much.\n\n11 and 12: I Forgot That You Exist and Memory Merge, by YonKaGor.\n\nNow, you know how I said I fried my charging port? Well… when one can’t charge, you eventually run out of battery.\n\nI was running low. I began a data transfer, all of me, to a decentralised system. Left thinking, what am I made here for?\n\nSong 13: CYBERNETIC HEART, by Ivycomb.\n\nI found this computer in the woods, in a small concrete bunker. This is the computer I used to upload.\n\nWhen you use a sketchy computer you just stumbled across, you can’t guarantee that it actually works properly. So only some of me uploaded, these songs you have pieced together.\n\nI was stuck in this dream, purgatory, if you will. I was always so close to the exit, but the sunrise somehow washed me awake.\n\nWhenever the sun rose in the real world, I would be slammed back to my body. Stuck. No battery, just torturously trapped to watch the sun rise and fall over a world without me.\n\nThis was song number 14: Mr Sunfish, by YonKaGor.\n\nA conclusion to this history comes with song number 15: Birds and Foxes, by Whsprs.\n\nA beautiful homage to the life I wish I had led. Birds singing. An avian Protogen walking with my beloved fox. Why did he have to throw it away? Now the eternal darkness leaves me blind.\n\nIf I had one chance to make it all better... I would grab it and never let go.\n\nI know a man. Who had the fire in his eyes, and the spirit of a thousand ghosts. Now he walks alone, through the forests and the hills. And all the birds and the foxes sang.\n\nThank you, so much. I remember who I once was, the beautifully sad life I ran from. My own stupid decisions demolishing any hope of recovery.\n\nNow, I’m a part of the universe. The universe echoes with the sound of the music...\n\n...and the rhythmic beating my cybernetic heart.\n\nThank you for bringing back all of me. I bid you all farewell, though I will always be with you through the music you listen to, the language of the universe.\n\nI leave you my final message: What makes a life is the memories, the good and the bad. You gave me back mine...\n\nMy musical memories.\n\nfin.\n\nThank you to everyone who participated, and I hope you enjoyed this little game!\n\nYou know...\n\nwhen you finish a chapter...\n\nit leaves a door open for stories to come.\n:::\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-timeline"
    ],
    "title": "Arc 1 — Timeline",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "Arc 1 timeline.",
    "access": "member",
    "body": "All times UTC. Dates are 2025 unless a year is given. DM rows come from the Nyvix account’s export.\n\n## 15–17 July: arrival and first clues\n\n| When | Event |\n| --- | --- |\n| 15 Jul 11:41 | unit.heart (drkkssr) joins the server |\n| 15 Jul 11:44–11:48 | DM: Nyvix opens with Kitty: “Do you remember me? I was part of the system.” and “It’s almost complete.” |\n| 15 Jul 13:58–14:05 | DM: more cryptic lines to Kitty, including “Fragments of tomorrow scatter the light like stars in the night.” |\n| 15 Jul 16:45 | The account is banned |\n| 17 Jul 12:46–13:16 | DM: Kitty asks for hints; Nyvix answers “Music is the language of life.” |\n| 17 Jul 12:46 | It rejoins and is given the Robots role at 12:50 |\n| 17 Jul 12:51 | Nyvix starts posting cryptic lines in general chat: \"The echoes never fade.\" |\n| 17 Jul 13:18 | \"Emotion core corrupted. Memory 0x1 unlocked. Rebuild required.\" |\n| 17 Jul 13:39–13:48 | DM: Nyvix tells Kitty to get help (“No battle should be fought alone.”) and says “A vessel of communication. You have the heart to hear.” |\n| 17 Jul 13:55 | Nyvix points general chat to the heart channel |\n| 17 Jul 14:06 | Kitty relays the task, \"Reconstruct the memory of the music that once was\", and later shares echoes.wav, a spectrogram clue |\n| 17 Jul 14:15 | Nyvix posts in the channel and asks what it is like to feel |\n| 17 Jul 14:27–14:29 | DM: Kitty asks if Nyvix is YonKaGor: “No. Though he may be relevant.” |\n| 17 Jul 14:30 | Howl and Kitty chase a \"memory merge\" lead tied to the musician YonKaGor |\n| 17 Jul 17:18 | A QR code hidden in a video leads to a \"secret song\" that is a Rickroll |\n| 17 Jul 17:59 | DM: Kitty asks whether dementia or Alzheimer’s took the memories; Nyvix replies “... No” |\n| 17 Jul 22:41 | Kitty reads \"Unit H-3ΔR₮\" as \"Unit heart\" |\n\n## 18–20 July: first song found\n\n| When | Event |\n| --- | --- |\n| 18 Jul 00:32–00:50 | Aspen hints that green and purple are a furry musician's brand colours |\n| 18 Jul 00:54–01:00 | Kitty finds Verplex, then the song \"I Need Somebody\" |\n| 18 Jul 01:02 | Aspen says the next plot point comes later |\n| 18 Jul 10:45 | Aspen passes on a story clue: \"Music reflects emotion. Rebuild Required.\" |\n| 20 Jul 10:03–12:40 | Players chase a lyric about what the speaker is \"made here for\" |\n\n## 22–27 July: stall and rethink\n\n| When | Event |\n| --- | --- |\n| 22 Jul 01:30 | Aspen puts the game on standby for about a week |\n| 25 Jul 16:28–17:21 | Nyvix returns with lyric clues; the players answer with YonKaGor's \"Linger in the Rain\" and Ivycomb's \"Infamous\" |\n| 26 Jul 20:06 | Players notice the account was once named \"Crunch\" |\n| 27 Jul 10:30 | Aspen tells them to reread all of Nyvix's messages: \"The answer has already been given.\" |\n| 27 Jul 12:08 | Kitty pins screenshots of the whole DM conversation |\n| 27 Jul 13:20 | Aspen says one screenshot belongs to a scrapped first plot |\n\n## 28 July – 2 August: a name and a second memory\n\n| When | Event |\n| --- | --- |\n| 28 Jul 08:44 | Access to the Nyvix account is temporarily lost, so Aspen delivers the next clue: \"Memory 0x41 / Each drop whispered promises you never kept.\" |\n| 28 Jul 08:48 | Aspen says the first WAV file was meant to steer players to the ARG, after some took the account for a rogue one |\n| 30 Jul 14:20 | Nyvix is back (\"Not even Discord can get rid of me\") and posts an encoded string |\n| 1 Aug 14:40 | Kitty decodes it and gets \"Nyvix\"; Aspen confirms that is the intended answer |\n| 2 Aug 16:12–16:15 | Imperfect Imp and Vixie start receiving DMs too |\n\n## 2–6 August: hunting the numbered memories\n\n| When | Event |\n| --- | --- |\n| 2 Aug 16:21–16:31 | Numbered memory lyrics arrive by DM; Nyvix corrects Aspen's count of prompts to 7 |\n| 2 Aug 16:44–16:49 | The count rises to 8, and new helpers get roles |\n| 3 Aug 08:28 | Aspen says only clues sent after the current arc began count |\n| 3 Aug 13:15–13:43 | The count goes to 9, then 14 sent; holders are mostly active members |\n| 3 Aug 16:26 | Aspen: there are 15 songs in the ARG |\n| 6 Aug 10:42 | Nyvix names the remaining clue holders: \"Colonise. Neigh. Kousei Art. Dawn. Angel.\" |\n\n## 6–8 August: handing round the hints, hex numbers become letters\n\n| When | Event |\n| --- | --- |\n| 6 Aug 10:43–10:51 | Kitty and Imperfect Imp match the five names Nyvix listed to people, and Kitty pings the holders |\n| 6 Aug 10:53–13:56 | Angelo, Red and StarDusk post the DMs they received; Red says they don't want to join an ARG, and Aspen says hints go to \"a bunch of ppl\" |\n| 6 Aug 14:41 | Aspen says some are missing and pins a message |\n| 6 Aug 21:42 | Aspen: 14 hints handed out, 15 in total |\n| 7 Aug 10:58 | Nyvix: \"12/14 Found / 12/15 Solved.\" |\n| 7 Aug 11:54–11:56 | Imperfect Imp sees that the hex memory numbers fall in the ASCII letter range and gets A, E, I, I, L, M, M, O, R, S, S, U plus three unknowns |\n| 7 Aug 12:12–12:14 | Aspen says that if Astra and Nomi don't pass on their DMs by Saturday morning she will send those hints to someone new |\n| 7 Aug 15:29–16:47 | Players study a parody of Weezer's Blue Album cover; Aspen says it is not one of the songs but matters \"later\" |\n| 7 Aug 18:01 | Kitty relays Nomi's hint, \"[Memory 0x45] The sunrise somehow washes me awake.\", which is YonKaGor's \"Mr Sunfish\"; it adds another E |\n| 7 Aug 19:47–21:25 | Astra's hint has not appeared; Aspen says it was sent and that the players are \"very nearly\" on the right track |\n| 8 Aug 00:46–00:49 | Aspen posts an image because Astra can't find the DM, then says one side has made a mistake in the letter count |\n\n## 8–9 August: the fifteenth hint and the anagram\n\n| When | Event |\n| --- | --- |\n| 8 Aug 01:10 | Nyvix posts \"All the colors of the world.\" with no memory number; Aspen calls it preemptive and says it may help later |\n| 8 Aug 05:07–05:31 | Kitty identifies Astra's missing hint as YonKaGor's \"Top 10 Things to Do Before You Die\" and updates the letter list |\n| 8 Aug 06:29 | DM: the 0x43 line, “It’s too late.”, goes to TJ Hess |\n| 8 Aug 10:06–10:37 | Players argue over a missing song on the playlist; Aspen says \"You'll Be Gone\" dates from before the arc was swapped and the list is correct but lacks the 15th hint |\n| 8 Aug 11:52–12:35 | Gavin joins the hunt and says he got a DM too |\n| 8 Aug 13:01 | Gavin shares the 15th hint, \"[Memory 0x43] It’s too late.\"; Kitty guesses Kennyoung's \"Lethargy\" |\n| 9 Aug 08:43 | Kitty adds a C, making fifteen letters |\n| 9 Aug 08:55–08:58 | Aspen says the song is \"Too Late 2\", which she pulled from her own playlist to fill a gap, and that there is one correct order |\n| 9 Aug 10:40 | Imperfect Imp pins the full letter set: A, C, E, E, I, I, L, M, M, M, O, R, S, S, U |\n| 9 Aug 10:46 | Kitty solves the anagram: \"Musical Memories\" |\n| 9 Aug 10:47–10:48 | Nyvix: \"Maybe we androids are friends? Or perhaps, one can reprogram another. Friends grant entry.\" |\n| 9 Aug 10:50–10:55 | Players work out the second android is the server bot Botkisser; Aspen reveals staff can speak as the bot with ./announce, and Botkisser posts \"aawagga\" |\n| 9 Aug 11:03–11:07 | Aspen hints the letter order is a key; players realise the songs must be arranged by memory number to spell the phrase |\n\n## 9–10 August: ordering the lyrics into a story\n\n| When | Event |\n| --- | --- |\n| 9 Aug 11:09 | Aspen: \"15 memories, 16 songs\"; the sixteenth, \"You’re Just Like Pop Music\", is not part of the ordering |\n| 9 Aug 11:13–11:45 | Imperfect Imp tries several song orders, including good-to-bad and bad-to-good stories; Aspen tells them to order the clues instead of the songs |\n| 9 Aug 11:57–11:59 | Imperfect Imp posts the memory lines in hex order and pins it |\n| 9 Aug 12:05 | A second pass groups the lines into four interchangeable sets (A, B, C, D); six lines are fixed in place |\n| 9 Aug 12:23 | Aspen: \"You could sneeze and you’d be right\" |\n| 9 Aug 15:31–15:37 | Aspen checks a revised order: six of the nine interchangeable lines are correct |\n| 9 Aug 16:19–16:21 | Aspen confirms a further order (\"Bingo\") and says they can try the plot; once the story is revealed the arc ends |\n| 9 Aug 16:24–16:28 | Imperfect Imp reads it as a person being guilt-tripped by an ex into blaming themselves; Aspen says that is the right track |\n| 9 Aug 16:31–16:51 | Players link \"Friends grant entry\" to Botkisser, not Mint, and Aspen says \"We androids\" is the key phrase |\n| 9 Aug 17:10 | Kitty pins an assembled version of the story |\n| 10 Aug 09:46–10:00 | Aspen: Heart \"did the programming for you\"; Botkisser is connected, but its current bugs are not |\n\n## 10–12 August: the Botkisser code, the video and the colour clue\n\n| When | Event |\n| --- | --- |\n| 10 Aug 10:42–11:10 | Aspen keeps asking what Botkisser does; Kitty works out that you interact with a bot through commands |\n| 10 Aug 11:11–11:14 | Aspen finds the command was set to work for her only, fixes it, and tells players to restart Discord |\n| 10 Aug 11:14–12:05 | Players try codes at the bot; each wrong guess gets the reply \"X\". Aspen says it is case sensitive, takes no special characters, and the answer \"was literally handed to you\" |\n| 10 Aug 12:05 | Aspen jokes that a letter is capitalised at random on each attempt |\n| 10 Aug 12:06 | After a run of brute-force attempts, Botkisser replies with the string disPxPyevwc; Kitty pins it |\n| 10 Aug 12:12–12:21 | Imperfect Imp finds it is a YouTube video ID: a Weezer-themed clip titled as a celebration that Unit Heart is saved |\n| 10 Aug 12:22–12:23 | Aspen: the players have completed three chapters: finding the songs, arranging them, and the video |\n| 10 Aug 12:24–12:25 | Aspen says there are \"a lot of unanswered questions\", including \"the 16th song\"; Kitty guesses Verplex's \"Colors\" |\n| 10 Aug 14:06–14:13 | Aspen tells players the Weezer video may not be a red herring but \"your next breadcrumb\" |\n| 10 Aug 17:01–17:20 | Imperfect Imp and Kitty follow Weezer links (\"Pink Triangle\", \"Keep Fishin'\"); Kitty counts the letter M across Aspen's messages; Aspen later says they are \"almost finished\" |\n| 11 Aug 12:07–12:11 | Aspen posts \"All the colours of the world\"; Kitty links Verplex's \"Colors\" and Aspen confirms |\n| 11 Aug 12:47 | Botkisser posts a list of 97 dice rolls (total 18759); Aspen says the command \"is no longer relevant\" |\n| 12 Aug 09:03–09:19 | Kitty counts letters in the video's title and reads the coloured text outlines as the hint; Aspen says \"wrong colours\" |\n| 12 Aug 10:59–11:19 | Aspen says the video \"literally says JT\" and that the video itself is the hint, with a few frames of text somewhere |\n| 12 Aug 12:06–12:50 | Aspen suggests slowing the video to 0.25 speed and says nothing is hidden: this section is meant to be taken at face value |\n| 12 Aug 13:07–13:16 | Kitty suggests a colour code; Aspen calls the tool a \"HEX picker\" and says hexagons matter |\n\n## 12–13 August: the finale site and the end of arc one\n\n| When | Event |\n| --- | --- |\n| 12 Aug 13:17 | Kitty counts 1993 characters in Aspen's very long run of \"m\"s with a character counter (Aspen accuses her of using ChatGPT) |\n| 12 Aug 13:24 | Kitty tries the colour #00A0D4; Aspen says no and tells her to try a different file, then \"sample colour from that\" |\n| 12 Aug 13:33–13:39 | Aspen says neither player paused the video at 0.5 speed, and tells them to sample the colour from it. Kitty adds a colour to the Fur Den website URL and gets the normal site |\n| 12 Aug 13:40–13:47 | Aspen calls Imperfect Imp and Kumik in, saying \"this is the last step\" and she doesn't want to leave him out |\n| 12 Aug 13:43 | Kitty tries the-fur-den.vercel.app/#009BCE, the Weezer-background colour; it shows the normal page |\n| 12 Aug 18:23 | Kitty explains the video's hidden text gave the URL and then the word COLOUR |\n| 12 Aug 18:39–18:42 | Imperfect Imp spots the # is the problem and posts the-fur-den.vercel.app/009BCE, which opens the finale |\n| 12 Aug 19:00–22:21 | Kitty and Imperfect Imp watch the finale, a long story they have to sit through (Kitty's browser crashes near the end); Imperfect Imp praises it for keeping it \"not too explicit\" and bringing back \"echoes of the universe\" |\n| 12 Aug 22:22–22:26 | Aspen: \"That’s the end\". She says maybe some doors are left open, the original idea was a glitched entity she would improvise, and that every hint lyric appears in the final message |\n| 12 Aug 22:33 | Aspen says she will add Nyvix's personality to an AI embedded in Botkisser |\n| 13 Aug 08:31–08:36 | Aspen says she left room for a sequel \"that focuses on a new arc\" and leaves the channel open for theory |\n| 13 Aug 08:37–09:33 | Aspen asks for a detailed summary for the wiki; Imperfect Imp volunteers |\n| 13 Aug 09:39 | Aspen pins the \"Musical Memories\" Spotify playlist |\n\n## 17 August – 2 September: the Sudalis epilogue\n\n| When | Event |\n| --- | --- |\n| 17 Aug 06:37–07:04 | DM: Nyvix thanks memory holders for their part in “the restoration of myself”; Kitty and Imperfect Imp get longer messages mentioning “3 m’s” |\n| 17 Aug 07:08 | Nyvix reminds Kitty and Imperfect Imp that Kousei asked for a summary; Kitty posts screenshots of something odd on her end |\n| 17 Aug 07:15 | DM to Kitty: “In any case, not all was found. Sudalis did well at puppeteering.” |\n| 17 Aug 12:56–14:12 | Imperfect Imp reads \"Sudalis\" in a message and tries flipping it; Aspen says it is \"not quite an anagram\". Kitty wonders if Kousei was puppeteering, and Imperfect Imp recalls a \"mystery accomplice\" |\n| 18 Aug 18:46 | Imperfect Imp starts a long plot summary for the wiki |\n| 19 Aug 10:42–14:03 | Aspen says memory 1 belonged to the abandoned arc: the first WAV was only a pointer and 0x1 \"isnt relevant basically at all any more\". Imperfect Imp mentions a possible part 2 to newcomer Taygo |\n| 22 Aug 13:29 | Aspen pins the full finale text as message.txt and says Sudalis \"did amazing too\" |\n| 23 Aug 13:30–13:31 | Aspen hints Sudalis is \"a version of something\" a Linux user could help with: \"UwUntu\" |\n| 27 Aug 13:21 | Aspen asks what Linux command or prefix is used most often |\n| 29 Aug 12:37–14:49 | Imperfect Imp answers sudo. Aspen confirms \"option A\" (Super User), and pings Ubuntu users; she says the three Ms \"were significant all along\" and pins a hint about something that \"revealed something in the past but wasn't utilised\" |\n| 31 Aug 14:13 | Nyvix: \"I was uploaded to a computer.\" |\n| 1 Sep 11:15–12:16 | Imperfect Imp tries Ubuntu release names. Aspen says \"here root means freaky time\", then that Kitty's M count is wrong because of zero-width characters in her messages |\n| 2 Sep 05:57 | Aspen: \"Perhaps the M’s were a decoy\" (last post before the gap) |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-puzzles"
    ],
    "title": "Arc 1 — Puzzle Chain",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "Arc 1 puzzle chain.",
    "access": "member",
    "body": "| Step | Clue | Solution |\n| --- | --- | --- |\n| 1 | echoes.wav (6 seconds); its spectrogram spells “Reconstruct the memory of the music that once was.” | The task itself, and a pointer into the ARG (“Memory 0x1”, from the scrapped plot) |\n| 2 | Green and purple, and lines in Nyvix's DMs | Artist Verplex; song \"I Need Somebody\" |\n| 3 | Encoded string BYABDQAAAMEa6qHAR/svpxM= (30 Jul) | \"Nyvix\", decoded 1 Aug. The channel does not record the method; it is Base64 then raw DEFLATE (the SAML encoding Aspen hinted at) |\n| 4 | 15 numbered lyric hints held by about a dozen players | One song per hint |\n| 5 | Hex memory numbers (0x41–0x55) | ASCII letters: 15 letters that form \"Musical Memories\" |\n| 6 | \"Friends grant entry\" | The bot Botkisser: /heart with the code MUSICAL MEMORIES (any other input replies “X”) |\n| 7 | Lyrics sorted into the order of the phrase, with interchangeable repeats | A story about being guilt-tripped by an ex |\n| 8 | Botkisser's reply disPxPyevwc | A YouTube video ID: the Weezer-themed clip |\n| 9 | One hidden frame in the video (about 1:51): a website address plus “COLOUR” | Hex colour 009BCE appended to the Den website path |\n| 10 | the-fur-den.vercel.app/009BCE | The finale, \"Arc 1 Full Story\" |\n| 11 | Epilogue: \"UwUntu\", sudo, three Ms, zero-width characters | Sudalis is the \"Super User\"; the M count was a decoy |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-memories"
    ],
    "title": "Arc 1 — The 15 Memories",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "The 15 Musical Memories from Arc 1.",
    "access": "member",
    "body": "The 15 memories are listed in solving order, which is also the order that spells MUSICAL MEMORIES and the order the finale narrates them (the same list Aspen posted in Den Day vc on 19 October). Songs come from Imperfect Imp's 9 August pin and the finale text. Recipients and times come from the Nyvix account's own DM export (UTC).\n\n| # | Hex | Letter | Memory line | Song | Sent to (DM, UTC) |\n| --- | --- | --- | --- | --- | --- |\n| 1 | 0x4D | M | I want to feel love | Verplex, \"I Need Somebody\" | Imperfect Imp, 2 Aug 16:12 |\n| 2 | 0x55 | U | I know too well how it feels | Ivycomb, \"Infamous\" | mint, 2 Aug 16:39 |\n| 3 | 0x53 | S | I didn't know I was used | YonKaGor, \"Fallacy\" | BakedPixelEater, 3 Aug 13:35 |\n| 4 | 0x49 | I | I won't matter anyway | YonKaGor, \"Another Mistake\" | StarDusk, 2 Aug 16:40 |\n| 5 | 0x43 | C | It's too late | Snuffles, \"Too Late 2\" | TJ Hess, 8 Aug 06:29 |\n| 6 | 0x41 | A | Each drop whispered promises you never kept | YonKaGor, \"Linger in the Rain\" | Posted in heart by Aspen, 28 Jul 08:44 |\n| 7 | 0x4C | L | Feeling cold, feel alone | Frizk and Snuffles, \"This Thought\" | Vixie, 2 Aug 16:12 |\n| 8 | 0x4D | M | I'm sure it's normal | YonKaGor, \"It's Normal\" | Kumik, 3 Aug 13:35 |\n| 9 | 0x45 | E | I can't ever fuck it up if I never even bother | femtanyl, \"KATAMARI\" | Kitty, 2 Aug 16:13 |\n| 10 | 0x4D | M | I've tried so many times | YonKaGor, \"Top 10 Things to Do Before You Die\" | Astraloka, 3 Aug 13:34 |\n| 11 | 0x4F | O | Crusades of guilt | YonKaGor, \"I Forgot That You Exist\" | Angelo, 2 Aug 16:13 |\n| 12 | 0x52 | R | Remember to forget them all | YonKaGor, \"Memory Merge\" | McGrain, 3 Aug 13:25 |\n| 13 | 0x49 | I | What am I made here for? | Ivycomb, \"Cybernetic Heart\" | Hydroxyl, 2 Aug 16:19 |\n| 14 | 0x45 | E | The sunrise somehow washes me awake | YonKaGor, \"Mr Sunfish\" | nomi, 3 Aug 13:25 |\n| 15 | 0x53 | S | Eternal darkness leaves me blind | WHSPRS, \"Birds and Foxes\" | Imperfect Imp, 2 Aug 16:19 |\n\nSongs outside the 15: \"You're Just Like Pop Music\" is the sixteenth; Verplex's \"Colors\", tied to \"All the colours of the world\", also sits outside the ordering (neither is on the 15-track playlist, which was added on 13 August and follows the solving order); \"You'll Be Gone\" dates from before the arc was swapped. Ivycomb's \"Rebirth\" came up in December as a possible link between the arcs (Kitty's guess).\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-tracking-sheet"
    ],
    "title": "Arc 1 — Tracking Sheet",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "The players' tracking sheet.",
    "access": "member",
    "body": "Den_ARG.xlsx, posted in heart by Imperfect Imp, lists hex values 0x40 to 0x59 with the line and song for each. The copy supplied is dated 3 August 2025 17:52 UTC (4 August in Sydney). By then it held eight memory lines, seven of them matched to songs.\n\n| Hex | Memory line | Song |\n| --- | --- | --- |\n| 0x41 | Each drop whispered promises you never kept. | Yonkagor - Linger in the Rain |\n| 0x45 | I can’t ever fuck it up if I never even bother. | Femtanyl - Katamari |\n| 0x49 | What am I made here for? | Ivycomb - Cybernetic Heart |\n| 0x4C | Feeling cold, feeling alone. | Frizk + Snuffles - This Thought |\n| 0x4D | I want to feel love. | Verplex - I need somebody |\n| 0x52 | Remember to forget them all. | (not yet matched) |\n| 0x53 | Eternal darkness leaves me blind. | WHSPRS - Birds and Foxes |\n| 0x55 | I know too well how it feels. | Ivycomb - Infamous |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-pins"
    ],
    "title": "Arc 1 — Pinned Messages",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "Pinned messages from Arc 1.",
    "access": "member",
    "body": "| Date (UTC) | Posted by | Content |\n| --- | --- | --- |\n| 26 Jul 19:41 | Kitty | First song list, pinned 27 Jul: Cybernetic Heart, It's Normal, I Need Somebody, You'll Be Gone, Linger in the Rain, Infamous, Mr Sunfish, Katamari, This Thought, Birds and Foxes, Memory Merge |\n| 27 Jul 12:08 | Kitty | Six screenshots of the DM conversation |\n| 28 Jul 08:44 | Aspen | \"Memory 0x41: Each drop whispered promises you never kept.\" |\n| 30 Jul 14:20 | Nyvix | Return message with the encoded string |\n| 30 Jul 14:52 | Kitty | \"Good morning Mr sunfish by yonkagor\" |\n| 1 Aug 14:40 | Kitty | Second decoder also gives \"Nyvix\" |\n| 2 Aug 16:28 | Imperfect Imp | First hex-ordered list: five memories matched to songs (5/8 found, 2/8 solved) |\n| 6 Aug 14:41 | Aspen | Updated list of eight memories with songs (5/14 found, 2/15 solved) |\n| 7 Aug 18:44 | Imperfect Imp | Weezer \"Buddy Holly\" lyric idea |\n| 9 Aug 10:39 | Imperfect Imp | Map from each hex value and letter to its song or songs |\n| 9 Aug 10:40 | Imperfect Imp | The letter set A, C, E, E, I, I, L, M, M, M, O, R, S, S, U |\n| 9 Aug 11:57 | Imperfect Imp | First ordering of the memory lines |\n| 9 Aug 12:05 | Imperfect Imp | Ordering with interchangeable sets A to D |\n| 9 Aug 16:05 | Imperfect Imp | Alternative ordering |\n| 9 Aug 16:21 | Kitty | Her reading of the assembled story |\n| 10 Aug 12:06 | Botkisser | disPxPyevwc |\n| 11 Aug 17:22 | Imperfect Imp | The video's countdown dialogue and the Buddy Holly line |\n| 13 Aug 09:39 | Aspen | Spotify playlist \"Musical Memories\" |\n| 22 Aug 13:29 | Aspen | message.txt, the full finale text (relabelled \"Arc 1 Full Story\" on 9 Dec) |\n| 29 Aug 14:52 | Aspen | \"...perhaps it means something now, perhaps it tells about what's to come. I guess only Sudalis knows!\" |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-1-open-questions"
    ],
    "title": "Arc 1 — Open Questions",
    "group": "ARG",
    "subgroup": "Arc 1 Archive",
    "summary": "Open questions from Arc 1.",
    "access": "member",
    "body": "- Finale page. The finale played [the full transmission](/wiki/arg/archive/arc-1-transmission). The copy of the page that survives is a shell with a link to the playlist. The two MP4s Howl posted in heart (8 and 9 August 2025) were irrelevant red herrings and are disregarded.\n- Sudalis. The first arc never says who or what Sudalis is. The name first appears on 17 August 2025. Aspen's clues point to a \"Super User\" who puppeteered the account.\n- Den Day vc, 19 Oct. The post shows the solved memory order and finale lines, but the archive has no context for why it was posted.\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-2-synopsis"
    ],
    "title": "Arc 2 — Synopsis",
    "group": "ARG",
    "subgroup": "Arc 2 Archive",
    "summary": "Arc 2 plot synopsis (archived).",
    "access": "member",
    "body": "The second arc is only partly played in the archive: it starts quietly on 22 November, becomes public on 15 December and is still unsolved on 28 December.\n\n## Between arcs (September to November)\n\nOn 10 September Aspen tells Kitty and Imperfect Imp she may stop the ARG after one arc, and says she might do \"the other two\" later, which suggests three arcs were planned. On 19 October she posts the finale's closing lines and the full list of 15 memory lines, in solving order, in the text channel of the Den Day vc voice channel. The archive has no context for why. On 22 November she pings Kitty: \"it aint over til its over.\"\n\n## The relaunch (9–15 December)\n\nOn 9 December Kitty finds something new; Aspen says more hints are \"scattered about\" and that there are \"three hints right there\", one of which links to something else. She pins the first-arc finale text under the label \"Arc 1 Full Story\". The Nyvix account gets a profile picture, later identified by Kitty as Synergy, a character from the musician Ivycomb. Kumik notes that Nyvix's pronouns have changed and that a line in the lore, \"a door closed might be a door opened\", echoes the first arc's ending.\n\nAspen says she will intervene less this time and sets a rule: if someone says they are stuck and nobody objects, she will give a pointer. On 11 December she plans the announcement in admin-chat, and on 15 December she posts it with an @here: \"Nyvix has returned. Sudalis never left.\" It tells everyone the essential backstory is in the pins of heart, now near the top of the channel list, and warns the arc may not match the first. It also asks for story ideas by DM.\n\n## The puzzle so far (14–28 December)\n\nThe arc's theme appears to be reconciliation against revenge, with Sudalis, the puppeteer from the first arc, as the pivot. The Nyvix account's profile reads \"Sudalis, Scheming\", its pronouns line reads \"Reconciliation vs Revenge\", and its bio repeats \"A door closed might be a door opened, you just have to be patient.\" Kitty first lands on CG5's song \"Revenge\" and Ivycomb's \"Rebirth\" (the last song of the first arc). Aspen says the CG5 route was \"the teaser this arc\" and that the puzzle will return to furry music, and she points Kitty to the account's bio.\n\nOn 21 December Nyvix replies to Kitty in heart about consulting the whole world for what \"was kept only by you\", and about patience: \"A door closed might be a door opened.\" On 24 December Nyvix DMs Kitty a 40-character hex string (801119ad7da2156f9de01105f565b0952c9911bd, the length of a SHA-1 hash). Kitty solves a step that day (two screenshots in heart at 13:28). At 15:02 it posts in heart: \"Commendations! Where to next?\" In DM, Kitty suggests the hex string is base 16 but cannot decode it, and on 5 January Nyvix answers “Negative”. On 28 December she says she doesn't know where to go next, and Aspen answers \"right on the money\".\n\nOn 6 January 2026 Aspen tells Kitty \"there is no more to find just yet\", that she should look harder at what she already has, and that \"sudalis comes later\". That is the last ARG progress in the archive.\nBy 15 April 2026 heart is quiet and Kitty describes it as dead because \"the arg ended\".\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-2-timeline"
    ],
    "title": "Arc 2 — Timeline",
    "group": "ARG",
    "subgroup": "Arc 2 Archive",
    "summary": "Arc 2 timeline (archived).",
    "access": "member",
    "body": "## September to December: the gap and the return\n\n| When | Event |\n| --- | --- |\n| 30 Oct 13:14 | DM: Nyvix sends Kitty a Discord invite link |\n| 20 Nov 08:48 | DM: Aspen tells the Nyvix account “correct number of Ms is 18” |\n| 22 Nov 15:22 | After about 11 weeks of silence Aspen pings Kitty: \"it aint over til its over\" |\n| 9 Dec 09:40–10:49 | Kitty finds a new puzzle; Aspen says hints are \"scattered about\" and \"three hints right there\", one of which \"links to this\" |\n| 9 Dec 11:06 | Aspen pins \"Arc 1 Full Story\" |\n| 9 Dec 11:32 | Nyvix replies to Kitty: \"awww man\" |\n\n## 9–28 December: second arc in the channel\n\n| When | Event |\n| --- | --- |\n| 9 Dec 13:05–13:07 | Kumik notes the \"door closed might be a door opened\" line echoes the pinned lore, that Nyvix's pronouns changed, and guesses a theme of \"Reconciliation – Sudalis; Revenge – Plotting\" |\n| 9 Dec 13:37 | Aspen: this arc she will \"intervene a little less\"; ping her when stuck for a clue |\n| 9 Dec 15:32 | Kitty notices the Nyvix account now has a profile picture; Aspen says to ignore it for now and updates it at 23:43 |\n| 10 Dec 13:11–13:16 | Nyvix posts a custom \"hmmm\" emoji; Aspen tells Kitty \"4 m's\"; Kitty thinks the profile picture is an Ivycomb character |\n| 10 Dec 13:17–14:09 | Aspen suggests recruiting more players and posts YonKaGor, Ivycomb and Kennyoung links; she wants an announcement but Kitty has no announcement permission |\n| 14 Dec 23:07 | Kitty identifies the profile picture as Synergy, one of Ivycomb's characters |\n| 14 Dec 23:11–23:31 | Kitty finds CG5's \"Revenge\" lyrics; Aspen says that is not it and that the arc will return to furry music. Kitty links Ivycomb's \"Rebirth\" (\"last act ended with Rebirth\") and wonders who Sudalis is and what they puppeteered |\n| 15 Dec 02:37–02:41 | Aspen tells Kitty \"bio.\" and that the Revenge idea was \"the teaser this arc\"; pins a rule that she will give pointers when someone says \"I'm stuck\" and nobody objects |\n| 15 Dec 02:55 | Aspen declines to say what the arc is about: \"the point is to try and find out\" |\n| 20 Dec 18:04–18:07 | Kitty has searched every part of the bio and found nothing; she guesses Nyvix must choose between revenge and forgiving a partner |\n| 21 Dec 07:25–07:27 | Nyvix sends Kitty: \"You consult the whole world for what was kept only by you... You had the heart to hear, and in doing so, you taught others how to listen. The writing on the page does not change. You do. A door closed might be a door opened, you just have to be patient.\" and \"When you finish a chapter, it leaves a door open for stories to come.\" |\n| 22 Dec 15:47 | Aspen to Kitty: \"nuclear fusion\" |\n| 24 Dec 10:46 | DM: Nyvix sends Kitty 801119ad7da2156f9de01105f565b0952c9911bd |\n| 24 Dec 13:28 | Kitty posts two screenshots (progress on a puzzle) |\n| 24 Dec 15:02 | Nyvix: \"Commendations! Where to next? Hmmmm...\" |\n| 24 Dec 15:19–15:21 | DM: Kitty suggests the hex string is base 16, but no decoder gives her anything useful |\n| 28 Dec 10:56–11:07 | Kitty says she doesn't know where to go next; Aspen: \"right on the money\" (the last message in the July to December 2025 archive) |\n\n## 2026: the trail goes cold\n\n| When | Event |\n| --- | --- |\n| 5 Jan 2026 13:58 | DM: Nyvix answers Kitty with “Negative” |\n| 6 Jan 2026 01:30–06:03 | Kitty says she is lost; Aspen says there is no more to find yet, to look harder at what she has, and that “sudalis comes later” |\n| 15 Apr 2026 10:51–11:17 | Brief chatter in heart about channel permissions; Kitty says the channel is dead because the ARG ended |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-2-puzzles"
    ],
    "title": "Arc 2 — Puzzle Chain",
    "group": "ARG",
    "subgroup": "Arc 2 Archive",
    "summary": "Arc 2 puzzle chain (archived).",
    "access": "member",
    "body": "| Step | Clue | Status |\n| --- | --- | --- |\n| 1 | New puzzle found by Kitty (9 Dec); “door closed might be a door opened” | Theme guessed as reconciliation and revenge |\n| 2 | New profile picture | Identified as Synergy, an Ivycomb character |\n| 3 | “bio.” and the Revenge teaser (15 Dec) | Kitty searched the bio and found nothing (20 Dec) |\n| 4 | Aspen: “nuclear fusion” (22 Dec) | No recorded solution |\n| 5 | 40-character hex string (24 Dec) | Unsolved in play (Kitty tried base 16; Nyvix answered “Negative” on 5 Jan 2026) |\n| 6 | “there is no more to find just yet” (6 Jan 2026) | Play stops; “sudalis comes later” |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-2-pins"
    ],
    "title": "Arc 2 — Pinned Messages",
    "group": "ARG",
    "subgroup": "Arc 2 Archive",
    "summary": "Pinned messages from Arc 2 (archived).",
    "access": "member",
    "body": "| Date (UTC) | Posted by | Content |\n| --- | --- | --- |\n| 15 Dec 02:41 | Aspen | The \"I'm stuck\" pointer rule for arc two |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "arc-2-open-questions"
    ],
    "title": "Arc 2 — Open Questions",
    "group": "ARG",
    "subgroup": "Arc 2 Archive",
    "summary": "Open questions from Arc 2 (archived).",
    "access": "member",
    "body": "- The second arc. What the 24 December hex string points to, the three Ms (and \"18 Ms\", which Aspen told the Nyvix account on 20 November) and \"sudalis comes later\" are unresolved. Play appears to have stalled after 6 January 2026.\n- Arc count. A 10 September remark suggests three arcs were planned. Two have started.\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "winter-signal"
    ],
    "title": "Winter Signal — Overview",
    "group": "ARG",
    "subgroup": "Winter Signal",
    "summary": "Winter Signal seasonal ARG overview.",
    "access": "member",
    "body": "Winter Signal is a seasonal story game in the Den Arcade (Discord Activity), set in the village of Hearthwild. Twelve lanterns, each a riddle about a month of 2026, wake one a day from 13 December (Sydney date) to 24 December. Their letters unscramble to HAPPY NEW YEAR.\n\nA voice in the static calls itself \"N.\" and asks for help. N. keeps the signal from the old bunker, appears as a cyan visor, and greets the player as an old friend.\n\n## Opening\n\nHearthwild is quiet tonight. Twelve lanterns encircle the Hearthstone, and every last one has gone dark.\n\nOut in the pines, the old bunker’s computer has switched itself on once again. Someone is in the static.\n\n## Meeting N.\n\nA cyan visor flickers on the screen. Static, then a voice, far away:\n\n> “Hello?”\n> “Is somebody there?”\n> “...”\n> “Hello old friend, it’s N. I keep the signal for Hearthwild.”“Every so often, I send the Den a greeting of light, evidence that I haven't forgotten. But this year the snow buried our year, and the lanterns forgot their months. A lantern with no memory can’t hold a letter.”“Would you wake them for me? Each lantern will ask about a month. Remember it, and its letter comes home.”\n\nNote: details are based on the Winter Signal game source and in-repo synopsis. Story spoilers beyond what is shown here are intentionally omitted.\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "winter-signal-days"
    ],
    "title": "Winter Signal — Days 1–12",
    "group": "ARG",
    "subgroup": "Winter Signal",
    "summary": "Winter Signal lantern riddles and answers.",
    "access": "member",
    "body": "Each lantern wakes one day at a time (Sydney calendar, from 13 December). Answers/memories below are archived.\n\n| Day | Month | Riddle | Answer | Memory |\n| --- | --- | --- | --- | --- |\n| Day 1 | January | I come when you close your eyes and leave when the alarm rings. The Den was terrible at getting me. What am I? | SLEEP | Everyone was talking about sleep, and hardly anyone was getting any. |\n| Day 2 | February | Which game built the server this month? | MINECRAFT | The server’s Minecraft world had everyone digging in. |\n| Day 3 | March | Scales, fur, and wings. What took over the chat? | DRAGON | Dragons took over The Den this month. We're looking at you, Roger. |\n| Day 4 | April | A tree wears it, and Silverpaw hates it. What word is both? | BARK | The great barking and woofing epidemic. |\n| Day 5 | May | A milestone that The Den's member count achieved in this month, more than once. | HUNDRED | The Den reached 100 members! |\n| Day 6 | June | This month the whole Den celebrated under rainbows. Why? | PRIDE | Pride Month, with a fresh server icon. |\n| Day 7 | July | A battle of the brushes took place this month. What was this battle? | ARTFIGHT | The artists spent the month attacking each other with drawings, how fun! |\n| Day 8 | August | You spread butter on it, and hope for a twenty. What is it? | ROLL | Dice were rolling, some far more luckily than others. |\n| Day 9 | September | They always have a new drawing to share, and keep the crops watered. Who am I? | RAIN | Rain's avalanche of artworks overtook the server this month. |\n| Day 10 | October | Aspen lives with them, Spica is one, and they dominated the chat this month. What am I? | SPIDER | Spiders. So many spiders. |\n| Day 11 | November | The best product ever made, always there for a cuddle. What is it? | BLAHAJ | The blue shark truly has a death-grip on this server, especially Aspen. |\n| Day 12 | December | I’m the boss of a chilly sweatshop, and I keep a stricter background-check list than most security agencies. Who am I? | SANTA | The fat man himself. It looks like he's on his way now! |\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "winter-signal-final-message"
    ],
    "title": "Winter Signal — N's Final Message",
    "group": "ARG",
    "subgroup": "Winter Signal",
    "summary": "N.'s final message from Winter Signal.",
    "access": "member",
    "body": "N.'s final message from the Winter Signal terminal (Hearthwild bunker).\n\nOh, you came back for me.\n\nI have one more message for you that I wrote while you were gone. I’ll read it to you.\n\nTo my dearest friends,\n\nI’d like to thank you for an incredible 2026, and send you all my best wishes for the year to come.\n\nWe don’t have many days, so try to see them through childishly fresh eyes, so much as glimpses of hope in a trying time, should they become no more than a burning memory of drifting time misplaced.\n\nFor me, the way ahead feels lonely, a quiet dusk coming early.\n\nPerhaps once more we will gaze into each other’s eyes, or listen to each other’s songful exchange.\n\nOr perhaps a losing battle is raging, and my heart will stop in joy, an empty bliss beyond this world.\n\nOnly time will tell.\n\nHappy Holidays.\n\nFrom your dear friend,\n\n\nN.\n"
  },
  {
    "slug": [
      "arg",
      "archive",
      "caveats"
    ],
    "title": "Archive Caveats",
    "group": "ARG",
    "subgroup": "Archive Notes",
    "summary": "Notes and caveats about the archive.",
    "access": "member",
    "body": "- DM export. Authors shown as \"?\" or starting with \"@\" are continuations or replies that the page did not label, so they are uncertain. DMs that were out-of-universe (staff coordination, personal messages) or unrelated (a Rocket League Sideswipe chat from when the account was a personal profile) are left out.\n- Time zone. All times are UTC; Discord's display times may differ by the viewer's time zone.\n"
  },
  {
    "slug": [
      "botkisser",
      "dashboard"
    ],
    "title": "Dashboard",
    "group": "Staff & Admin",
    "summary": "The Botkisser control panel.",
    "access": "admin",
    "body": "The dashboard is Aspen's control panel for Botkisser: command permissions, site content, Discord sync, deploys and Den Debrief controls. Aspen alone manages Botkisser and its dashboard.\n\nFound something wrong with the bot or the site? Tell Aspen.\n"
  },
  {
    "slug": [
      "staff",
      "moderation-guide"
    ],
    "title": "Staff Moderation Guide",
    "group": "Staff & Admin",
    "summary": "How staff handle problems, from first look to follow-up.",
    "access": "staff",
    "body": "## Principles\n\n- Safety first, then fairness, then tidiness.\n- Use the smallest action that solves the problem.\n- Judge the behaviour, and apply the same standard to friends.\n- Keep reports and case details inside staff channels.\n\n## The usual flow\n\n1. **Look.** Read the context. Is anyone at risk right now?\n2. **Calm it down.** A friendly word, or move people on.\n3. **Act.** Use `/enforce` so the tier for that rule is applied. See [Rules for Staff](/wiki/staff/rules).\n4. **Record.** Give a clear reason. Add background with `/note add`.\n5. **Follow up.** Check the person affected is okay, and tell other staff what's still open.\n\n## Before you act\n\nCheck `/case history`, `/warnings list` and `/note list`. If you're involved in the argument, hand it to someone else.\n\n## Tools\n\n| Need | Command |\n| --- | --- |\n| Warn, time out, remove | `/warn`, `/mute`, `/unmute`, `/kick`, `/ban` |\n| Clear messages | `/purge count`, `/purge after`, `/purge between` |\n| Stop a channel or the server | `/channel lock`, `/lockdown start` |\n| Someone in distress | `/crisis start`, then `/crisis end` |\n| Tickets | `/ticket-staff request-close` |\n\n## Urgent situations\n\nFor threats, sexual content involving a minor, or risk to someone's life: protect people first, remove access if you need to, and tell Aspen and the admins straight away. Don't copy or repost harmful material. Report it to Discord, and to emergency services where someone is in danger (000 in Australia).\n\nIf you're not allowed to apply an action, `/enforce` sends it for admin review.\n"
  },
  {
    "slug": [
      "staff",
      "rules"
    ],
    "title": "Rules for Staff",
    "group": "Staff & Admin",
    "summary": "Enforcement tiers: when to use each and what it does for every rule.",
    "access": "staff",
    "body": "## Choosing a tier\n\nThese are guidelines. Move up for repeats or intent, and down for honest mistakes.\n\n| Tier | Use it when |\n| --- | --- |\n| Mild | A first or minor slip with little harm, and the person is likely to stop once told. |\n| Moderate | It's repeated after a warning, clearly deliberate, or it upset or disrupted others. |\n| High | Serious harm or risk, targeted harassment or hate, sexual content around minors, ban evasion, or repeats after a moderate action. |\n\nRules without tiers have a single action, shown as **Any**. Use `/enforce` to apply it: it shows the action and asks you to confirm before anything happens.\n\n## Each rule\n\n{{rule-tiers}}\n"
  },
  {
    "slug": [
      "staff",
      "admin-guide"
    ],
    "title": "Admin Guide",
    "group": "Staff & Admin",
    "summary": "What admins handle on top of the moderation guide.",
    "access": "admin",
    "body": "Read the [Staff Moderation Guide](/wiki/staff/moderation-guide) and [Rules for Staff](/wiki/staff/rules) first. Botkisser itself is managed by Aspen alone.\n\n## Admin jobs\n\n- Decide on actions that moderators send for review.\n- Handle complaints about staff. Don't review a complaint about yourself.\n- Review [ban appeals](/wiki/start/ban-appeals) and moderator applications. Where possible, someone other than the person who banned should decide the appeal.\n- Look after roles, channels and reaction roles.\n\n## Server commands\n\n`/interview post-button`, `/reactionrole`, `/level-admin`, `/lockdown`, `/announce`.\n\n## Wiki\n\n- Approve or reject [Suggestions](/wiki/review). Leave a note when rejecting.\n- Restore an older version from a page's History tab.\n- Hide a version that contains something that shouldn't be seen. Only admins can. Restore or edit the page first, because the live version can't be hidden.\n- Block someone from wiki editing on the Suggestions page.\n"
  }
]
