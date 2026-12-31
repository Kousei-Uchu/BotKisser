export type StaffMember = {
  id: string
  name: string
  username: string
  avatar: string | null
  role: string
  roleId: string
  order: number
}

type RoleConfig = { id: string; label: string }

const GUILD = process.env.DISCORD_GUILD_ID || "1071601574616498248"
const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

function parseRoleConfig(raw: unknown): RoleConfig[] | null {
  try {
    const parsed = typeof raw === "string" ? JSON.parse(raw) : raw
    if (Array.isArray(parsed)) {
      const roles = parsed
        .filter((r: any) => r && r.id && r.label)
        .map((r: any) => ({ id: String(r.id), label: String(r.label) }))
      if (roles.length) return roles
    }
  } catch { /* ignore */ }
  return null
}

async function redisRoleConfig(): Promise<RoleConfig[] | null> {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return null
  try {
    const res = await fetch(UPSTASH_URL, {
      method: "POST",
      headers: { Authorization: `Bearer ${UPSTASH_TOKEN}` },
      body: JSON.stringify(["GET", "site:staff_roles"]),
      cache: "no-store",
    } as any)
    if (!res.ok) return null
    const data = (await res.json()) as any
    return parseRoleConfig(data?.result)
  } catch {
    return null
  }
}

// Optional explicit mapping: STAFF_ROLE_MAP='[{"id":"123","label":"Organiser"}, ...]'
// Order in the array = display order (first match wins per member).
async function configuredRoles(): Promise<RoleConfig[] | null> {
  const env = parseRoleConfig(process.env.STAFF_ROLE_MAP || process.env.SITE_STAFF_ROLES)
  if (env) return env
  return await redisRoleConfig()
}

// Fallback: match guild roles by name when no explicit map is set.
const NAME_PRIORITY: { match: RegExp; label: string }[] = [
  { match: /\borganis(er|or)\b/i, label: "Organiser" },
  { match: /\badministrator\b/i, label: "Administrator" },
  { match: /\badmin\b/i, label: "Administrator" },
  { match: /\bassistant\s+mod(erator)?\b/i, label: "Assistant Moderator" },
  { match: /\bmod(erator)?\b/i, label: "Moderator" },
  { match: /\bhelper\b/i, label: "Helper" },
]

function labelForRoleName(name: string): { label: string; priority: number } | null {
  for (let i = 0; i < NAME_PRIORITY.length; i++) {
    if (NAME_PRIORITY[i].match.test(name)) return { label: NAME_PRIORITY[i].label, priority: i }
  }
  return null
}

type DiscordRole = { id: string; name: string; position: number }
type DiscordMember = { user: { id: string; username: string; global_name?: string | null; avatar?: string | null }; nick?: string | null; roles: string[]; avatar?: string | null }

async function discordGet(path: string) {
  const bot = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN
  if (!bot) return null
  const res = await fetch(`https://discord.com/api/v10${path}`, {
    headers: { Authorization: `Bot ${bot}` },
    next: { revalidate: 300 },
  } as any)
  if (!res.ok) return null
  return res.json()
}

async function fetchAllMembers(): Promise<DiscordMember[] | null> {
  const bot = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN
  if (!bot) return null
  const out: DiscordMember[] = []
  let after = "0"
  for (let page = 0; page < 10; page++) {
    const res = await fetch(`https://discord.com/api/v10/guilds/${GUILD}/members?limit=1000&after=${after}`, {
      headers: { Authorization: `Bot ${bot}` },
      next: { revalidate: 300 },
    } as any)
    if (!res.ok) return null
    const list = (await res.json()) as DiscordMember[]
    out.push(...list)
    if (list.length < 1000) break
    after = list[list.length - 1].user.id
  }
  return out
}

function avatarUrl(m: DiscordMember): string | null {
  if (m.avatar) return `https://cdn.discordapp.com/guilds/${GUILD}/users/${m.user.id}/avatars/${m.avatar}.webp?size=256`
  if (m.user.avatar) return `https://cdn.discordapp.com/avatars/${m.user.id}/${m.user.avatar}.webp?size=256`
  return null
}

export async function getStaffMembers(): Promise<StaffMember[]> {
  const explicit = await configuredRoles()

  // Need members; also need roles when no explicit map is provided.
  const [members, roles] = await Promise.all([
    fetchAllMembers(),
    explicit ? Promise.resolve(null) : discordGet(`/guilds/${GUILD}/roles`) as Promise<DiscordRole[] | null>,
  ])
  if (!members) return []

  const roleConfig = explicit ?? (() => {
    const list = Array.isArray(roles) ? roles : []
    // Build config from guild roles that look like staff roles, ordered by our priority then by Discord role position desc.
    const matched: { id: string; label: string; priority: number; position: number }[] = []
    for (const r of list) {
      const hit = labelForRoleName(r.name)
      if (hit) matched.push({ id: r.id, label: hit.label, priority: hit.priority, position: r.position || 0 })
    }
    matched.sort((a, b) => a.priority - b.priority || b.position - a.position)
    // Deduplicate by role id, keep first (highest priority).
    const seen = new Set<string>()
    return matched.filter((m) => (seen.has(m.id) ? false : (seen.add(m.id), true))).map((m) => ({ id: m.id, label: m.label }))
  })()

  if (!roleConfig.length) return []

  const orderOf = new Map(roleConfig.map((r, i) => [r.id, i]))
  const labelOf = new Map(roleConfig.map((r) => [r.id, r.label]))

  const staff: StaffMember[] = []
  for (const m of members) {
    if (m.user?.id && (m.user as any).bot) continue
    // Pick highest-priority staff role (lowest index in config).
    let best: { id: string; order: number } | null = null
    for (const rid of (m.roles || [])) {
      const ord = orderOf.get(rid)
      if (ord === undefined) continue
      if (!best || ord < best.order) best = { id: rid, order: ord }
    }
    if (!best) continue
    staff.push({
      id: m.user.id,
      name: m.nick || m.user.global_name || m.user.username,
      username: m.user.username,
      avatar: avatarUrl(m),
      role: labelOf.get(best.id) || "Staff",
      roleId: best.id,
      order: best.order,
    })
  }

  staff.sort((a, b) => a.order - b.order || a.name.localeCompare(b.name))
  return staff
}
