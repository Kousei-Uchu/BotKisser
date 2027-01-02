// The signed-in person as Discord sees them right now, so kicks, bans and role changes apply within a minute.
import { cache } from "react"
import { getWikiUser, resolveLevel, type WikiUser } from "@/lib/wiki-auth"
import { levelFromUser, type Level } from "@/lib/wiki-permissions"

export type Author = { id: string; username: string; globalName?: string | null; avatar?: string | null; avatarUrl?: string; level?: string; color?: string | null }
export type Viewer = { user: WikiUser | null; level: Level; author: Author | null; timedOutUntil: string | null }

const GUILD = process.env.DISCORD_GUILD_ID || "1071601574616498248"
const memo = new Map<string, { at: number; value: any }>()

async function discord(path: string, ttl: number): Promise<any> {
  const token = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN
  if (!token) return undefined
  const hit = memo.get(path)
  if (hit && Date.now() - hit.at < ttl) return hit.value
  try {
    const res = await fetch(`https://discord.com/api/v10${path}`, { headers: { Authorization: `Bot ${token}` }, cache: "no-store" })
    // 404 means they have left or been removed; any other failure falls back to the sign-in details
    const value = res.ok ? await res.json() : res.status === 404 ? null : undefined
    if (value !== undefined) memo.set(path, { at: Date.now(), value })
    return value
  } catch {
    return undefined
  }
}

function avatarUrl(id: string, userHash?: string | null, guildHash?: string | null) {
  if (guildHash) return `https://cdn.discordapp.com/guilds/${GUILD}/users/${id}/avatars/${guildHash}.png?size=64`
  if (userHash) return `https://cdn.discordapp.com/avatars/${id}/${userHash}.png?size=64`
  return "https://cdn.discordapp.com/embed/avatars/0.png"
}

export const getViewer = cache(async (): Promise<Viewer> => {
  const session = await getWikiUser()
  if (!session) return { user: null, level: "public", author: null, timedOutUntil: null }
  const member = await discord(`/guilds/${GUILD}/members/${session.id}`, 60_000)
  let user: WikiUser = session
  let color: string | null = null
  if (member === null) user = { ...session, guildMember: false, roles: [], permissionLevel: "Public" }
  else if (member) {
    const roles: string[] = member.roles || []
    user = { ...session, guildMember: true, roles, permissionLevel: resolveLevel(session.id, roles), globalName: member.nick || session.globalName }
    const all: any[] = (await discord(`/guilds/${GUILD}/roles`, 300_000)) || []
    const top = all.filter((r) => roles.includes(r.id) && r.color).sort((a, b) => b.position - a.position)[0]
    if (top) color = `#${top.color.toString(16).padStart(6, "0")}`
  }
  const level = levelFromUser(user)
  const until = member?.communication_disabled_until
  return {
    user, level,
    timedOutUntil: until && new Date(until).getTime() > Date.now() ? until : null,
    author: {
      id: user.id, username: user.username, globalName: user.globalName || null, avatar: user.avatar || null,
      avatarUrl: avatarUrl(user.id, user.avatar, member?.avatar), color,
      level: user.permissionLevel === "Aspen Only" ? "organiser" : level,
    },
  }
})
