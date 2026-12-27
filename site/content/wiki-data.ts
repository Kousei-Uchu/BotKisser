export type WikiAccess = "public" | "member" | "staff" | "admin"
export type WikiPage = {
  slug: string[] // route segments
  title: string
  group: string
  summary: string
  access: WikiAccess
  accessNote?: string
  body: string // markdown-ish/plain text rendered simply
  tags?: string[]
}

export const wikiGroups = [
  "Start Here",
  "The Den",
  "ARG: Musical Memories",
  "Botkisser",
  "Botkisser Commands",
  "Botkisser Features",
  "Arcade & Games",
  "Staff & Admin",
]

const cmd = (name: string, description: string, access: WikiAccess, usage: string, notes: string, accessNote?: string): WikiPage => ({
  slug: ["botkisser", "commands", name.replace(/\s+/g, "-").toLowerCase()],
  title: `/${name}`,
  group: "Botkisser Commands",
  summary: description,
  access,
  accessNote,
  body: `# /${name}\n\n${description}\n\n## Usage\n${usage}\n\n## Notes\n${notes}`,
  tags: ["command"],
})

export const wikiPages: WikiPage[] = [
  {
    slug: [],
    title: "Wiki Home",
    group: "Start Here",
    summary: "Welcome to The Den wiki.",
    access: "member",
    body: `# The Den Wiki

Welcome to The Den wiki. This wiki contains community info, ARG archives, Botkisser documentation, commands, games, and staff/admin references.

## Sections
- **The Den**: community rules, channels, roles, and general info.
- **ARG: Musical Memories**: the ARG archive (including the original wiki page).
- **Botkisser**: features, commands, games, and privacy policy.
- **Staff & Admin**: moderation and operations docs (restricted).

## Access
You are logged in with Discord. Some pages are limited by server role/permission level.`,
  },
  {
    slug: ["the-den", "about"],
    title: "About The Den",
    group: "The Den",
    summary: "What The Den is.",
    access: "member",
    body: `# About The Den

The Den is a cozy SFW furry community for chatting, hanging out, and making friends.

- Founded: 2024
- Focus: friendly, safe, active community
- Main spaces: chat, art, voice, events, games

Use the site home page for the public overview and join link.`,
  },
  {
    slug: ["the-den", "rules"],
    title: "Community Rules",
    group: "The Den",
    summary: "Server rules and expectations.",
    access: "member",
    body: `# Community Rules

The live rules are managed by Botkisser and may be updated by staff. The website home page shows the current public summary.

## Core expectations
1. Be respectful.
2. Keep it SFW (13+).
3. No spam.
4. Listen to staff.
5. Be yourself.
6. Protect privacy.

For the exact current rule wording, use /rules show in Discord or the staff rules dashboard.`,
  },
  {
    slug: ["the-den", "roles-and-channels"],
    title: "Roles & Channels",
    group: "The Den",
    summary: "General server structure (staff details limited).",
    access: "member",
    body: `# Roles & Channels

This page is a general guide. Exact channel/role IDs and staff-only configuration live in the dashboard/config.

## Common areas
- General chat and hangout channels
- Art/media channels
- Voice channels
- Tickets/support
- Bot/arcade features

## Role-based access
Some channels/features are role-gated. If you think you’re missing access, ask staff.`,
  },
  {
    slug: ["the-den", "events"],
    title: "Events & Activities",
    group: "The Den",
    summary: "Community events and activities.",
    access: "member",
    body: `# Events & Activities

The Den runs casual community activities like game nights, VCs, art streams, and special events.

Botkisser also supports arcade/debrief/ARG experiences through the Den Arcade and website.`,
  },
  {
    slug: ["the-den", "faq"],
    title: "FAQ",
    group: "The Den",
    summary: "Common questions.",
    access: "member",
    body: `# FAQ

## How do I join?
Use the Discord invite on the home page.

## Where are the rules?
See /rules show in Discord or the Rules section on the site.

## How do I use Botkisser?
Check the Botkisser Commands and Features sections in this wiki.

## I need help
Open a ticket (if available) or contact staff.`,
  },

  // ARG
  {
    slug: ["arg", "musical-memories"],
    title: "Musical Memories (ARG Wiki)",
    group: "ARG: Musical Memories",
    summary: "Original Musical Memories wiki archive.",
    access: "member",
    body: `# Musical Memories (ARG Wiki)

This is the archived Musical Memories wiki.

Open the full archive page: [Open ARG Wiki archive](/wiki/arg/archive)`,
  },
  {
    slug: ["arg", "archive"],
    title: "ARG Archive (Full Page)",
    group: "ARG: Musical Memories",
    summary: "Embedded original ARG wiki archive.",
    access: "member",
    body: `[[EMBED:/wiki/content.html]]`,
  },
  {
    slug: ["arg", "arc-1"],
    title: "Arc 1 Summary",
    group: "ARG: Musical Memories",
    summary: "Arc 1 summary placeholder.",
    access: "member",
    body: `# Arc 1 Summary

Musical Memories Arc 1 is the original Den ARG. See the full ARG archive for the detailed record.

(Staff can expand this page with an approved summary.)`,
  },
  {
    slug: ["arg", "arc-2"],
    title: "Arc 2 (Planning/Project)",
    group: "ARG: Musical Memories",
    summary: "Arc 2 project page (restricted details as needed).",
    access: "admin",
    accessNote: "Limited to admins by default because Arc 2 contains unreleased/planning material.",
    body: `# Arc 2 (Musical Memories)

Arc 2 is an in-progress ARG/project. Planning docs and internal design material should remain staff-only unless explicitly published.

Public/player-facing info should go in approved pages only.`,
  },

  // Botkisser
  {
    slug: ["botkisser", "overview"],
    title: "Botkisser Overview",
    group: "Botkisser",
    summary: "What Botkisser is and does.",
    access: "member",
    body: `# Botkisser

Botkisser is The Den's Discord bot. It handles moderation, tickets, leveling, analytics, games, debriefs, arcade features, and dashboard-managed site/tools.

## Main areas
- Moderation & safety
- Tickets & support
- Leveling & profiles
- Fun commands & games
- Den Debrief / Arcade / Site tools
- Admin dashboard`,
  },
  {
    slug: ["botkisser", "privacy-policy"],
    title: "Privacy Policy",
    group: "Botkisser",
    summary: "Botkisser privacy policy.",
    access: "member",
    body: `# Botkisser Privacy Policy

_Last updated: 2026-12-27 (foundation draft; confirm before public/legal use)._

## What Botkisser may process
Depending on enabled features, Botkisser may process:
- Discord user IDs, usernames/avatars, server IDs, role IDs, channel IDs
- messages/content needed for moderation, tickets, logging, analytics, debriefs, or command functionality
- usage/event data (e.g. command usage, activity analytics, level/XP data)
- configuration data set by server admins

## Why data is processed
- to provide bot features (moderation, tickets, levels, games, debriefs, dashboards)
- to keep the server safe and operate moderation tools
- to generate analytics/debriefs and improve reliability

## Storage
- Bot data may be stored in local bot databases/files and/or configured services (e.g. Redis/Upstash for arcade data) depending on feature.
- Some data may be included in logs for debugging/operations.

## Access
- Server staff/admins may access data through Discord commands or the admin dashboard as permitted.
- Public website/wiki pages should not expose private member data.

## Removal/requests
For data removal or privacy questions, contact The Den staff/admins.

## Notes
This is a working policy page for the wiki. Review and approve final legal wording before treating it as official.`,
  },
  {
    slug: ["botkisser", "dashboard"],
    title: "Dashboard",
    group: "Botkisser",
    summary: "Admin dashboard overview.",
    access: "admin",
    accessNote: "Dashboard controls/admin data.",
    body: `# Dashboard

The Botkisser dashboard is the admin control panel for bot features, config, moderation data, logs, debriefs, and site management.

## Includes
- overview/config
- moderation/tickets/rules
- analytics/logs/data browser
- debrief controls
- site content/sync/deploy controls`,
  },

  // Features
  {
    slug: ["botkisser", "features", "leveling"],
    title: "Leveling",
    group: "Botkisser Features",
    summary: "XP and levels.",
    access: "member",
    body: `# Leveling

Botkisser tracks XP/levels for members (when enabled).

## Member commands
- /level
- /leaderboard

## Admin commands
- /level-admin set/add-xp/remove-xp/grant/revoke`,
  },
  {
    slug: ["botkisser", "features", "moderation"],
    title: "Moderation",
    group: "Botkisser Features",
    summary: "Moderation and safety tools.",
    access: "staff",
    body: `# Moderation

Moderation tools include warnings, mutes, bans, channel locks, notes, cases, and rule enforcement.

See Staff & Admin and command pages for details.`,
  },
  {
    slug: ["botkisser", "features", "tickets"],
    title: "Tickets",
    group: "Botkisser Features",
    summary: "Support ticket system.",
    access: "member",
    body: `# Tickets

Tickets provide private support channels.

## Member commands
- /ticket create
- /ticket add
- /ticket remove

## Staff commands
- /ticket-staff panel
- /ticket-staff request-close`,
  },
  {
    slug: ["botkisser", "features", "debrief"],
    title: "Den Debrief",
    group: "Botkisser Features",
    summary: "Den Debrief system.",
    access: "member",
    body: `# Den Debrief

Den Debrief generates member/server debrief experiences.

## Member commands
- /debrieflink
- /debriefposter

## Admin commands
- /debrief-admin post/refresh/render`,
  },
  {
    slug: ["botkisser", "features", "fireboard"],
    title: "Fireboard",
    group: "Botkisser Features",
    summary: "Highlighted messages / fire reactions.",
    access: "member",
    body: `# Fireboard

Fireboard tracks highlighted/reacted messages and leaderboard stats.

## Commands
- /fireleaderboard
- /fireboard`,
  },
  {
    slug: ["botkisser", "features", "sticky-messages"],
    title: "Sticky Messages",
    group: "Botkisser Features",
    summary: "Sticky channel messages.",
    access: "staff",
    body: `# Sticky Messages

Sticky messages keep an important message visible in a channel.

## Command
- /sticky set`,
  },
  {
    slug: ["botkisser", "features", "reaction-roles"],
    title: "Reaction Roles",
    group: "Botkisser Features",
    summary: "Reaction role bindings.",
    access: "staff",
    body: `# Reaction Roles

Reaction roles assign/remove roles when users react.

## Commands
- /reactionrole add
- /reactionrole remove
- /reactionrole list`,
  },
  {
    slug: ["botkisser", "features", "rules-system"],
    title: "Rules System",
    group: "Botkisser Features",
    summary: "Rules lookup and enforcement.",
    access: "member",
    body: `# Rules System

Rules are stored/configured in Botkisser and can be shown/enforced via commands.

## Commands
- /rules show
- /enforce (staff)
- /report`,
  },
  {
    slug: ["botkisser", "features", "interviews"],
    title: "Intro Interviews",
    group: "Botkisser Features",
    summary: "Interview/intro flow.",
    access: "staff",
    accessNote: "Contains staff workflow details.",
    body: `# Intro Interviews

Interview tools help staff run intro Q&A flows.

## Commands
- /interview post-button
- /interview close`,
  },
  {
    slug: ["botkisser", "features", "site-sync"],
    title: "Site Sync & Deploy",
    group: "Botkisser Features",
    summary: "Automatic site sync and deploy.",
    access: "admin",
    body: `# Site Sync & Deploy

Botkisser can sync live Discord data into site content and deploy the site.

## Modes
- Manual: dashboard Sync/Publish
- Auto-sync: watches Discord changes and updates generated site data
- Auto-deploy: optional deploy when synced data changes (env-controlled)`,
  },

  // Arcade/games
  {
    slug: ["botkisser", "games", "arcade"],
    title: "Den Arcade",
    group: "Arcade & Games",
    summary: "Discord Activity arcade.",
    access: "member",
    body: `# Den Arcade

The Den Arcade is a Discord Activity with mini-games.

## Games
- Ladder
- Words
- Echo
- Shoals
- Fathom
- Deep Dive

Use /arcade in Discord to launch (if enabled).`,
  },
  {
    slug: ["botkisser", "games", "fun-commands"],
    title: "Fun Commands",
    group: "Arcade & Games",
    summary: "Fun/games commands.",
    access: "member",
    body: `# Fun Commands

## Commands
- /fun roll
- /fun flip
- /fun rps
- /fun pokemon
- /fun dadjoke
- /heart
- /pic cat
- /pic dog
- /pic fox`,
  },
  {
    slug: ["botkisser", "games", "minecraft"],
    title: "Minecraft",
    group: "Arcade & Games",
    summary: "Minecraft server commands.",
    access: "member",
    body: `# Minecraft

## Commands
- /mc start
- /mc setup`,
  },

  // Staff/admin
  {
    slug: ["staff", "moderation-guide"],
    title: "Moderation Guide",
    group: "Staff & Admin",
    summary: "Staff moderation guide.",
    access: "staff",
    body: `# Moderation Guide

Use moderation commands responsibly and log reasons clearly.

## Common commands
- /warn, /warnings list/delete
- /mute, /unmute
- /kick, /ban, /unban, /softban
- /case history/view/reason/duration/active/stats
- /channel lock/unlock, /lockdown start/end

Follow server policy and escalation expectations.`,
  },
  {
    slug: ["staff", "dashboard-guide"],
    title: "Dashboard Guide",
    group: "Staff & Admin",
    summary: "Admin dashboard guide.",
    access: "admin",
    body: `# Dashboard Guide

Admin-only dashboard for bot operations.

Check bot logs, config, command permissions, debrief controls, and site publish tools.`,
  },

  // Commands
  { slug:["botkisser","commands","activity"], title:"/activity", group:"Botkisser Commands", summary:"User analytics.", access:"staff", accessNote:"Staff by default; adjust if permissions differ.", body:"# /activity\n\nUser analytics (server activity stats).\n\n## Usage\n/activity [user]\n\n## Access\nStaff (default).", tags:["command"] },
  { slug:["botkisser","commands","messages-leaderboard"], title:"/messages_leaderboard", group:"Botkisser Commands", summary:"Most active users by messages.", access:"member", body:"# /messages_leaderboard\n\nMost active users by messages.\n\n## Usage\n/messages_leaderboard", tags:["command"] },
  { slug:["botkisser","commands","artfight-link"], title:"/link (ArtFight)", group:"Botkisser Commands", summary:"Link your ArtFight RSS feed.", access:"member", body:"# /link (ArtFight)\n\nLink your ArtFight RSS feed to Discord.\n\n## Usage\n/link <feed>", tags:["command"] },
  { slug:["botkisser","commands","artfight-pause"], title:"/pause (ArtFight)", group:"Botkisser Commands", summary:"Pause ArtFight polling.", access:"member", body:"# /pause (ArtFight)\n\nPause automatic polling of your ArtFight feed.\n\n## Usage\n/pause", tags:["command"] },
  { slug:["botkisser","commands","artfight-resume"], title:"/resume (ArtFight)", group:"Botkisser Commands", summary:"Resume ArtFight polling.", access:"member", body:"# /resume (ArtFight)\n\nResume automatic polling of your ArtFight feed.\n\n## Usage\n/resume", tags:["command"] },
  { slug:["botkisser","commands","artfight-unlink"], title:"/unlink (ArtFight)", group:"Botkisser Commands", summary:"Unlink ArtFight account.", access:"member", body:"# /unlink (ArtFight)\n\nUnlink your ArtFight account from Discord.\n\n## Usage\n/unlink", tags:["command"] },
  { slug:["botkisser","commands","artfight-whois"], title:"/whois (ArtFight)", group:"Botkisser Commands", summary:"Look up linked ArtFight/Discord pair.", access:"staff", accessNote:"Staff/admin only.", body:"# /whois (ArtFight)\n\nLook up a linked ArtFight <-> Discord pair.\n\n## Usage\n/whois <user|name>\n\n## Access\nStaff/Admin.", tags:["command"] },
  { slug:["botkisser","commands","artfight-sync"], title:"/sync (ArtFight)", group:"Botkisser Commands", summary:"Manually sync ArtFight feed.", access:"member", body:"# /sync (ArtFight)\n\nManually sync your ArtFight feed right now.\n\n## Usage\n/sync", tags:["command"] },
  { slug:["botkisser","commands","debrieflink"], title:"/debrieflink", group:"Botkisser Commands", summary:"DM yourself a link to your Den Debrief page.", access:"member", body:"# /debrieflink\n\nDM yourself a link to your page.\n\n## Usage\n/debrieflink", tags:["command"] },
  { slug:["botkisser","commands","debriefposter"], title:"/debriefposter", group:"Botkisser Commands", summary:"DM yourself your Den Debrief poster.", access:"member", body:"# /debriefposter\n\nDM yourself your Den Debrief poster.\n\n## Usage\n/debriefposter", tags:["command"] },
  { slug:["botkisser","commands","debrief-admin-post"], title:"/debrief-admin post", group:"Botkisser Commands", summary:"Post a 12 Days launch button.", access:"admin", accessNote:"Admin only.", body:"# /debrief-admin post\n\nPost a 12 Days launch button in this channel.\n\n## Usage\n/debrief-admin post\n\n## Access\nAdmin only.", tags:["command"] },
  { slug:["botkisser","commands","debrief-admin-refresh"], title:"/debrief-admin refresh", group:"Botkisser Commands", summary:"Force-reload open debrief windows.", access:"admin", accessNote:"Admin only.", body:"# /debrief-admin refresh\n\nForce-reload every open debrief window.\n\n## Usage\n/debrief-admin refresh\n\n## Access\nAdmin only.", tags:["command"] },
  { slug:["botkisser","commands","debrief-admin-render"], title:"/debrief-admin render", group:"Botkisser Commands", summary:"Render the Den Debrief now.", access:"admin", accessNote:"Admin only.", body:"# /debrief-admin render\n\nRender the Den Debrief now.\n\n## Usage\n/debrief-admin render [options]\n\n## Access\nAdmin only.", tags:["command"] },
  { slug:["botkisser","commands","fireleaderboard"], title:"/fireleaderboard", group:"Botkisser Commands", summary:"Fireboard leaderboard.", access:"member", body:"# /fireleaderboard\n\nView fireboard leaderboard.\n\n## Usage\n/fireleaderboard", tags:["command"] },
  { slug:["botkisser","commands","fireboard"], title:"/fireboard", group:"Botkisser Commands", summary:"Fireboard stats for a message.", access:"member", body:"# /fireboard\n\nView fireboard stats for a message.\n\n## Usage\n/fireboard <message>", tags:["command"] },
  { slug:["botkisser","commands","heart"], title:"/heart", group:"Botkisser Commands", summary:"Unit Heart.", access:"member", body:"# /heart\n\nUnit Heart.\n\n## Usage\n/heart", tags:["command"] },
  { slug:["botkisser","commands","fun-roll"], title:"/fun roll", group:"Botkisser Commands", summary:"Roll dice.", access:"member", body:"# /fun roll\n\nRoll a dice. Format: NdM (e.g., 2d6).\n\n## Usage\n/fun roll <NdM>", tags:["command"] },
  { slug:["botkisser","commands","fun-flip"], title:"/fun flip", group:"Botkisser Commands", summary:"Flip a coin.", access:"member", body:"# /fun flip\n\nFlip a coin.\n\n## Usage\n/fun flip", tags:["command"] },
  { slug:["botkisser","commands","fun-rps"], title:"/fun rps", group:"Botkisser Commands", summary:"Rock, Paper, Scissors.", access:"member", body:"# /fun rps\n\nPlay Rock, Paper, Scissors.\n\n## Usage\n/fun rps <choice>", tags:["command"] },
  { slug:["botkisser","commands","fun-pokemon"], title:"/fun pokemon", group:"Botkisser Commands", summary:"Who's That Pokémon?", access:"member", body:"# /fun pokemon\n\nPlay Who's That Pokémon?\n\n## Usage\n/fun pokemon", tags:["command"] },
  { slug:["botkisser","commands","fun-dadjoke"], title:"/fun dadjoke", group:"Botkisser Commands", summary:"Tell a dad joke.", access:"member", body:"# /fun dadjoke\n\nTell a dad joke.\n\n## Usage\n/fun dadjoke", tags:["command"] },
  { slug:["botkisser","commands","pic-cat"], title:"/pic cat", group:"Botkisser Commands", summary:"Random cat picture.", access:"member", body:"# /pic cat\n\nGet a random cat picture.\n\n## Usage\n/pic cat", tags:["command"] },
  { slug:["botkisser","commands","pic-dog"], title:"/pic dog", group:"Botkisser Commands", summary:"Random dog picture.", access:"member", body:"# /pic dog\n\nGet a random dog picture.\n\n## Usage\n/pic dog", tags:["command"] },
  { slug:["botkisser","commands","pic-fox"], title:"/pic fox", group:"Botkisser Commands", summary:"Random fox picture.", access:"member", body:"# /pic fox\n\nGet a random fox picture.\n\n## Usage\n/pic fox", tags:["command"] },
  { slug:["botkisser","commands","mc-start"], title:"/mc start", group:"Botkisser Commands", summary:"Start Minecraft server.", access:"admin", accessNote:"Server control command; restricted.", body:"# /mc start\n\nStart the Season 3 Minecraft Server.\n\n## Usage\n/mc start\n\n## Access\nAdmin only.", tags:["command"] },
  { slug:["botkisser","commands","mc-setup"], title:"/mc setup", group:"Botkisser Commands", summary:"Minecraft setup instructions.", access:"member", body:"# /mc setup\n\nSetup instructions for joining the Minecraft server.\n\n## Usage\n/mc setup", tags:["command"] },
  { slug:["botkisser","commands","intro"], title:"/intro", group:"Botkisser Commands", summary:"Send your intro or someone else's.", access:"member", body:"# /intro\n\nSend your intro or someone else's.\n\n## Usage\n/intro [user]", tags:["command"] },
  { slug:["botkisser","commands","refresh-intros"], title:"/refresh_intros", group:"Botkisser Commands", summary:"Refresh intro Excel file.", access:"admin", accessNote:"Admin only.", body:"# /refresh_intros\n\nRefresh the intro Excel file.\n\n## Usage\n/refresh_intros\n\n## Access\nAdmin only.", tags:["command"] },
  { slug:["botkisser","commands","interview-post-button"], title:"/interview post-button", group:"Botkisser Commands", summary:"Post Q&A start button.", access:"staff", accessNote:"Staff only.", body:"# /interview post-button\n\nPost a Q&A start button in this channel.\n\n## Usage\n/interview post-button\n\n## Access\nStaff (Manage Channels).", tags:["command"] },
  { slug:["botkisser","commands","interview-close"], title:"/interview close", group:"Botkisser Commands", summary:"Close interview channel.", access:"staff", accessNote:"Staff only.", body:"# /interview close\n\nClose interview channel.\n\n## Usage\n/interview close\n\n## Access\nStaff (Manage Channels).", tags:["command"] },
  { slug:["botkisser","commands","level"], title:"/level", group:"Botkisser Commands", summary:"Check level and XP.", access:"member", body:"# /level\n\nCheck the level and XP of a user.\n\n## Usage\n/level [user]", tags:["command"] },
  { slug:["botkisser","commands","leaderboard"], title:"/leaderboard", group:"Botkisser Commands", summary:"Server XP leaderboard.", access:"member", body:"# /leaderboard\n\nCheck the server's leaderboard.\n\n## Usage\n/leaderboard", tags:["command"] },
  { slug:["botkisser","commands","level-admin-set"], title:"/level-admin set", group:"Botkisser Commands", summary:"Set a user's level.", access:"admin", accessNote:"Manage Guild.", body:"# /level-admin set\n\nSet a user's level.\n\n## Usage\n/level-admin set <user> <level>\n\n## Access\nAdmin (Manage Guild).", tags:["command"] },
  { slug:["botkisser","commands","level-admin-add-xp"], title:"/level-admin add-xp", group:"Botkisser Commands", summary:"Add XP to a user.", access:"admin", accessNote:"Manage Guild.", body:"# /level-admin add-xp\n\nAdd XP to a user.\n\n## Usage\n/level-admin add-xp <user> <xp>", tags:["command"] },
  { slug:["botkisser","commands","level-admin-remove-xp"], title:"/level-admin remove-xp", group:"Botkisser Commands", summary:"Remove XP from a user.", access:"admin", accessNote:"Manage Guild.", body:"# /level-admin remove-xp\n\nRemove XP from a user.\n\n## Usage\n/level-admin remove-xp <user> <xp>", tags:["command"] },
  { slug:["botkisser","commands","level-admin-grant"], title:"/level-admin grant", group:"Botkisser Commands", summary:"Grant levels to a user.", access:"admin", accessNote:"Manage Guild.", body:"# /level-admin grant\n\nGrant levels to a user.\n\n## Usage\n/level-admin grant <user> <levels>", tags:["command"] },
  { slug:["botkisser","commands","level-admin-revoke"], title:"/level-admin revoke", group:"Botkisser Commands", summary:"Revoke levels from a user.", access:"admin", accessNote:"Manage Guild.", body:"# /level-admin revoke\n\nRevoke levels from a user.\n\n## Usage\n/level-admin revoke <user> <levels>", tags:["command"] },
  { slug:["botkisser","commands","clean"], title:"/clean", group:"Botkisser Commands", summary:"Clean up bot responses.", access:"staff", body:"# /clean\n\nClean up the bot's responses.\n\n## Usage\n/clean", tags:["command"] },
  { slug:["botkisser","commands","voice-deafen"], title:"/voice deafen", group:"Botkisser Commands", summary:"Deafen a member in voice.", access:"staff", accessNote:"Deafen Members.", body:"# /voice deafen\n\nDeafen a member in voice channel.\n\n## Usage\n/voice deafen <user>", tags:["command"] },
  { slug:["botkisser","commands","voice-undeafen"], title:"/voice undeafen", group:"Botkisser Commands", summary:"Undeafen a member in voice.", access:"staff", accessNote:"Deafen Members.", body:"# /voice undeafen\n\nUndeafen a member in voice channel.\n\n## Usage\n/voice undeafen <user>", tags:["command"] },
  { slug:["botkisser","commands","crisis-start"], title:"/crisis start", group:"Botkisser Commands", summary:"Put member in crisis channel.", access:"staff", accessNote:"Moderate Members.", body:"# /crisis start\n\nPut a member in the Crisis Channel.\n\n## Usage\n/crisis start <user>", tags:["command"] },
  { slug:["botkisser","commands","crisis-end"], title:"/crisis end", group:"Botkisser Commands", summary:"End crisis channel flow.", access:"staff", accessNote:"Moderate Members.", body:"# /crisis end\n\nAllow a member to move from Crisis Channel.\n\n## Usage\n/crisis end <user>", tags:["command"] },
  { slug:["botkisser","commands","kick"], title:"/kick", group:"Botkisser Commands", summary:"Kick a member.", access:"staff", body:"# /kick\n\nKick a member from the server.\n\n## Usage\n/kick <user> [reason]", tags:["command"] },
  { slug:["botkisser","commands","ban"], title:"/ban", group:"Botkisser Commands", summary:"Ban a member.", access:"staff", body:"# /ban\n\nBan a member from the server.\n\n## Usage\n/ban <user> [reason]", tags:["command"] },
  { slug:["botkisser","commands","unban"], title:"/unban", group:"Botkisser Commands", summary:"Unban a user.", access:"staff", body:"# /unban\n\nUnban a user from the server.\n\n## Usage\n/unban <user_id>", tags:["command"] },
  { slug:["botkisser","commands","softban"], title:"/softban", group:"Botkisser Commands", summary:"Softban a member.", access:"staff", body:"# /softban\n\nSoftban a member (kick with message deletion).\n\n## Usage\n/softban <user> [reason]", tags:["command"] },
  { slug:["botkisser","commands","members"], title:"/members", group:"Botkisser Commands", summary:"List members in specified roles.", access:"staff", body:"# /members\n\nList members in specified roles.\n\n## Usage\n/members <roles>", tags:["command"] },
  { slug:["botkisser","commands","announce"], title:"/announce", group:"Botkisser Commands", summary:"Send an announcement.", access:"admin", accessNote:"Admin/staff.", body:"# /announce\n\nSend an announcement with markdown formatting.\n\n## Usage\n/announce ...", tags:["command"] },
  { slug:["botkisser","commands","temprole"], title:"/temprole", group:"Botkisser Commands", summary:"Assign a temporary role.", access:"staff", body:"# /temprole\n\nAssign a temporary role.\n\n## Usage\n/temprole <user> <role> <duration>", tags:["command"] },
  { slug:["botkisser","commands","mute"], title:"/mute", group:"Botkisser Commands", summary:"Mute a member.", access:"staff", body:"# /mute\n\nMute a member.\n\n## Usage\n/mute <user> [duration] [reason]", tags:["command"] },
  { slug:["botkisser","commands","unmute"], title:"/unmute", group:"Botkisser Commands", summary:"Unmute a member.", access:"staff", body:"# /unmute\n\nUnmute a member.\n\n## Usage\n/unmute <user>", tags:["command"] },
  { slug:["botkisser","commands","warn"], title:"/warn", group:"Botkisser Commands", summary:"Warn a member.", access:"staff", body:"# /warn\n\nWarn a member.\n\n## Usage\n/warn <user> [reason]", tags:["command"] },
  { slug:["botkisser","commands","warnings-list"], title:"/warnings list", group:"Botkisser Commands", summary:"View warnings for a member.", access:"staff", body:"# /warnings list\n\nView warnings for a member.\n\n## Usage\n/warnings list <user>", tags:["command"] },
  { slug:["botkisser","commands","warnings-delete"], title:"/warnings delete", group:"Botkisser Commands", summary:"Delete a warning.", access:"staff", body:"# /warnings delete\n\nDelete a warning from a member.\n\n## Usage\n/warnings delete <user> <warning>", tags:["command"] },
  { slug:["botkisser","commands","note-add"], title:"/note add", group:"Botkisser Commands", summary:"Add a staff note.", access:"staff", body:"# /note add\n\nAdd a note about a member.\n\n## Usage\n/note add <user> <note>", tags:["command"] },
  { slug:["botkisser","commands","note-list"], title:"/note list", group:"Botkisser Commands", summary:"View staff notes.", access:"staff", body:"# /note list\n\nView notes for a member.\n\n## Usage\n/note list <user>", tags:["command"] },
  { slug:["botkisser","commands","note-edit"], title:"/note edit", group:"Botkisser Commands", summary:"Edit a staff note.", access:"staff", body:"# /note edit\n\nEdit a note about a member.\n\n## Usage\n/note edit <user> <note> <new>", tags:["command"] },
  { slug:["botkisser","commands","note-delete"], title:"/note delete", group:"Botkisser Commands", summary:"Delete a staff note.", access:"staff", body:"# /note delete\n\nDelete a note about a member.\n\n## Usage\n/note delete <user> <note>", tags:["command"] },
  { slug:["botkisser","commands","note-clear"], title:"/note clear", group:"Botkisser Commands", summary:"Clear all notes for a member.", access:"staff", body:"# /note clear\n\nDelete all notes for a member.\n\n## Usage\n/note clear <user>", tags:["command"] },
  { slug:["botkisser","commands","case-history"], title:"/case history", group:"Botkisser Commands", summary:"View moderation logs for a member.", access:"staff", body:"# /case history\n\nView moderation logs for a member.\n\n## Usage\n/case history <user>", tags:["command"] },
  { slug:["botkisser","commands","case-view"], title:"/case view", group:"Botkisser Commands", summary:"View a moderation case.", access:"staff", body:"# /case view\n\nView details of a specific case.\n\n## Usage\n/case view <case_id>", tags:["command"] },
  { slug:["botkisser","commands","case-reason"], title:"/case reason", group:"Botkisser Commands", summary:"Update case reason.", access:"staff", body:"# /case reason\n\nUpdate reason for a mod log case.\n\n## Usage\n/case reason <case_id> <reason>", tags:["command"] },
  { slug:["botkisser","commands","case-active"], title:"/case active", group:"Botkisser Commands", summary:"View active moderations.", access:"staff", body:"# /case active\n\nView active moderations for a member.\n\n## Usage\n/case active <user>", tags:["command"] },
  { slug:["botkisser","commands","case-stats"], title:"/case stats", group:"Botkisser Commands", summary:"View moderator stats.", access:"staff", body:"# /case stats\n\nView moderation statistics for a moderator.\n\n## Usage\n/case stats <moderator>", tags:["command"] },
  { slug:["botkisser","commands","case-duration"], title:"/case duration", group:"Botkisser Commands", summary:"Change moderation duration.", access:"staff", body:"# /case duration\n\nChange duration of a timed moderation.\n\n## Usage\n/case duration <case_id> <duration>", tags:["command"] },
  { slug:["botkisser","commands","ignored"], title:"/ignored", group:"Botkisser Commands", summary:"List ignored users/roles/channels.", access:"admin", body:"# /ignored\n\nList ignored users, roles, and channels.\n\n## Usage\n/ignored", tags:["command"] },
  { slug:["botkisser","commands","channel-lock"], title:"/channel lock", group:"Botkisser Commands", summary:"Lock a text channel.", access:"staff", body:"# /channel lock\n\nLock a text channel.\n\n## Usage\n/channel lock [channel]", tags:["command"] },
  { slug:["botkisser","commands","channel-unlock"], title:"/channel unlock", group:"Botkisser Commands", summary:"Unlock a text channel.", access:"staff", body:"# /channel unlock\n\nUnlock a previously locked channel.\n\n## Usage\n/channel unlock [channel]", tags:["command"] },
  { slug:["botkisser","commands","lockdown-start"], title:"/lockdown start", group:"Botkisser Commands", summary:"Start server lockdown.", access:"admin", accessNote:"Manage Channels/Admin.", body:"# /lockdown start\n\nLock all text channels (except excluded).\n\n## Usage\n/lockdown start", tags:["command"] },
  { slug:["botkisser","commands","lockdown-end"], title:"/lockdown end", group:"Botkisser Commands", summary:"End server lockdown.", access:"admin", accessNote:"Manage Channels/Admin.", body:"# /lockdown end\n\nEnd server lockdown and unlock affected channels.\n\n## Usage\n/lockdown end", tags:["command"] },
  { slug:["botkisser","commands","purge-after"], title:"/purge after", group:"Botkisser Commands", summary:"Delete messages after a message.", access:"staff", body:"# /purge after\n\nDelete all messages after the given message ID or link.\n\n## Usage\n/purge after <message_id_or_link>", tags:["command"] },
  { slug:["botkisser","commands","purge-between"], title:"/purge between", group:"Botkisser Commands", summary:"Delete messages between two messages.", access:"staff", body:"# /purge between\n\nDelete all messages between two message IDs or links.\n\n## Usage\n/purge between <id1> <id2>", tags:["command"] },
  { slug:["botkisser","commands","purge-count"], title:"/purge count", group:"Botkisser Commands", summary:"Delete a number of recent messages.", access:"staff", body:"# /purge count\n\nDelete a number of recent messages.\n\n## Usage\n/purge count <number>", tags:["command"] },
  { slug:["botkisser","commands","reactionrole-add"], title:"/reactionrole add", group:"Botkisser Commands", summary:"Add a reaction role.", access:"admin", accessNote:"Manage Roles/Admin.", body:"# /reactionrole add\n\nMake an emoji on a message give (and un-reacting remove) a role.\n\n## Usage\n/reactionrole add ...", tags:["command"] },
  { slug:["botkisser","commands","reactionrole-remove"], title:"/reactionrole remove", group:"Botkisser Commands", summary:"Remove a reaction role.", access:"admin", accessNote:"Manage Roles/Admin.", body:"# /reactionrole remove\n\nStop an emoji on a message giving its role.\n\n## Usage\n/reactionrole remove ...", tags:["command"] },
  { slug:["botkisser","commands","reactionrole-list"], title:"/reactionrole list", group:"Botkisser Commands", summary:"List reaction roles.", access:"staff", body:"# /reactionrole list\n\nShow this server's reaction roles.\n\n## Usage\n/reactionrole list", tags:["command"] },
  { slug:["botkisser","commands","rules-show"], title:"/rules show", group:"Botkisser Commands", summary:"Show a server rule.", access:"member", body:"# /rules show\n\nShow information about a server rule.\n\n## Usage\n/rules show <rule>", tags:["command"] },
  { slug:["botkisser","commands","enforce"], title:"/enforce", group:"Botkisser Commands", summary:"Enforce a rule against a member.", access:"staff", body:"# /enforce\n\nEnforce a server rule against a member (with confirmation).\n\n## Usage\n/enforce <rule> <member>", tags:["command"] },
  { slug:["botkisser","commands","report"], title:"/report", group:"Botkisser Commands", summary:"Report an issue to staff privately.", access:"member", body:"# /report\n\nReport an issue to staff privately.\n\n## Usage\n/report ...", tags:["command"] },
  { slug:["botkisser","commands","sticky-set"], title:"/sticky set", group:"Botkisser Commands", summary:"Stick a message to a channel.", access:"staff", body:"# /sticky set\n\nStick a message to the channel.\n\n## Usage\n/sticky set <message>", tags:["command"] },
  { slug:["botkisser","commands","ticket-create"], title:"/ticket create", group:"Botkisser Commands", summary:"Create a support ticket.", access:"member", body:"# /ticket create\n\nCreate a ticket.\n\n## Usage\n/ticket create", tags:["command"] },
  { slug:["botkisser","commands","ticket-add"], title:"/ticket add", group:"Botkisser Commands", summary:"Add member to ticket.", access:"member", body:"# /ticket add\n\nAdd member to ticket.\n\n## Usage\n/ticket add <user>", tags:["command"] },
  { slug:["botkisser","commands","ticket-remove"], title:"/ticket remove", group:"Botkisser Commands", summary:"Remove member from ticket.", access:"member", body:"# /ticket remove\n\nRemove member from ticket.\n\n## Usage\n/ticket remove <user>", tags:["command"] },
  { slug:["botkisser","commands","ticket-staff-panel"], title:"/ticket-staff panel", group:"Botkisser Commands", summary:"Post ticket panel.", access:"staff", body:"# /ticket-staff panel\n\nPost ticket panel.\n\n## Usage\n/ticket-staff panel", tags:["command"] },
  { slug:["botkisser","commands","ticket-staff-request-close"], title:"/ticket-staff request-close", group:"Botkisser Commands", summary:"Request ticket close.", access:"staff", body:"# /ticket-staff request-close\n\nRequest ticket close (staff).\n\n## Usage\n/ticket-staff request-close", tags:["command"] },
  { slug:["botkisser","commands","arcade"], title:"/arcade", group:"Botkisser Commands", summary:"Launch Den Arcade activity.", access:"member", body:"# /arcade\n\nLaunch the Den Arcade Discord Activity.\n\n## Usage\n/arcade", tags:["command"] },
]
]
