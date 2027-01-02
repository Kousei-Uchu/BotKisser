// A member's standing as Discord has it now. Edge-safe, so middleware can use it too.
import type { WikiUser } from "@/lib/wiki-auth"

export const GUILD = process.env.DISCORD_GUILD_ID || "1071601574616498248"
const memo = new Map<string, { at: number; value: any }>()

/** undefined means Discord couldn't be asked; null means there's no such member. */
export async function discordGet(path: string, ttl: number): Promise<any> {
  const token = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN
  if (!token) return undefined
  const hit = memo.get(path)
  if (hit && Date.now() - hit.at < ttl) return hit.value
  try {
    const res = await fetch(`https://discord.com/api/v10${path}`, { headers: { Authorization: `Bot ${token}` }, cache: "no-store" })
    const value = res.ok ? await res.json() : res.status === 404 ? null : undefined
    if (value !== undefined) memo.set(path, { at: Date.now(), value })
    return value
  } catch {
    return undefined
  }
}

export const fetchMember = (id: string) => discordGet(`/guilds/${GUILD}/members/${id}`, 60_000)

const ids = (raw: string | undefined) => new Set((raw || "").split(/[,\s]+/).filter(Boolean))

export function resolveLevel(userId: string, roleIds: string[]): WikiUser["permissionLevel"] {
  const has = (set: Set<string>) => roleIds.some((r) => set.has(r))
  if (ids(process.env.WIKI_ASPEN_IDS).has(userId)) return "Aspen Only"
  if (ids(process.env.WIKI_ADMIN_IDS).has(userId) || has(ids(process.env.WIKI_ADMIN_ROLE_IDS))) return "Admin"
  if (has(ids(process.env.WIKI_MOD_ROLE_IDS))) return "Mod"
  if (has(ids(process.env.WIKI_HELPER_ROLE_IDS))) return "Helper"
  return "Public"
}

/** Replaces what was true at sign-in, so leaving, bans and role changes apply within a minute. */
export async function liveUser(session: WikiUser): Promise<WikiUser> {
  const member = await fetchMember(session.id)
  if (member === undefined) return session
  if (member === null) return { ...session, guildMember: false, roles: [], permissionLevel: "Public" }
  const roles: string[] = member.roles || []
  return { ...session, guildMember: true, roles, permissionLevel: resolveLevel(session.id, roles), globalName: member.nick || session.globalName }
}
