// The signed-in person as Discord sees them right now, so kicks, bans and role changes apply within a minute.
import { cache } from "react"
import { getWikiUser, type WikiUser } from "@/lib/wiki-auth"
import { discordGet, fetchMember, GUILD } from "@/lib/discord-member"
import { levelFromUser, type Level } from "@/lib/wiki-permissions"

export type Author = { id: string; username: string; globalName?: string | null; avatar?: string | null; avatarUrl?: string; level?: string; color?: string | null }
export type Viewer = { user: WikiUser | null; level: Level; author: Author | null; timedOutUntil: string | null }

function avatarUrl(id: string, userHash?: string | null, guildHash?: string | null) {
  if (guildHash) return `https://cdn.discordapp.com/guilds/${GUILD}/users/${id}/avatars/${guildHash}.png?size=64`
  if (userHash) return `https://cdn.discordapp.com/avatars/${id}/${userHash}.png?size=64`
  return "https://cdn.discordapp.com/embed/avatars/0.png"
}

export const getViewer = cache(async (): Promise<Viewer> => {
  const user = await getWikiUser()
  if (!user) return { user: null, level: "public", author: null, timedOutUntil: null }
  const member = await fetchMember(user.id)
  let color: string | null = null
  if (member) {
    const all: any[] = (await discordGet(`/guilds/${GUILD}/roles`, 300_000)) || []
    const top = all.filter((r) => user.roles.includes(r.id) && r.color).sort((a, b) => b.position - a.position)[0]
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
