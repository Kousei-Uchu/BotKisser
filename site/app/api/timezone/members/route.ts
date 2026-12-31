import { NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"
import COORDS from "@/lib/zone-coords.json"

const URL_ = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

async function redis(cmd: unknown[]) {
  const res = await fetch(URL_!, { method: "POST", headers: { Authorization: `Bearer ${TOKEN}` }, body: JSON.stringify(cmd), cache: "no-store" })
  if (!res.ok) throw new Error(`Upstash ${res.status}`)
  return (await res.json() as any).result
}

const parse = (raw: string | null) => { try { return raw ? JSON.parse(raw) : null } catch { return null } }

function offsetOf(zone: string): number | null {
  try {
    const name = new Intl.DateTimeFormat("en-US", { timeZone: zone, timeZoneName: "longOffset" })
      .formatToParts(new Date()).find((p) => p.type === "timeZoneName")!.value
    const m = name.match(/([+-])(\d\d):(\d\d)/)
    return m ? (m[1] === "-" ? -1 : 1) * (+m[2] * 60 + +m[3]) : 0
  } catch { return null }
}

async function scanIds(pattern: string): Promise<string[]> {
  const out: string[] = []
  let cur = "0"
  for (let i = 0; i < 20; i++) {
    const res = await redis(["SCAN", cur, "MATCH", pattern, "COUNT", 500])
    cur = String(res?.[0] ?? "0")
    for (const k of (res?.[1] || [])) out.push(String(k))
    if (cur === "0") break
  }
  return out
}

// Current server members, for fresh names and avatars. Needs the bot's Server Members intent.
let cache: { at: number; map: Map<string, any> } | null = null
async function guildMembers() {
  // Preferred: the member list the bot copies over (cogs/timezone_sync.py)
  const roster = parse(await redis(["GET", "bot:members"]).catch(() => null))
  if (roster) return new Map<string, any>(Object.entries(roster).map(([id, m]: [string, any]) => [id, { user: { id, username: m.username }, nick: m.name, avatarUrl: m.avatar }]))
  if (cache && Date.now() - cache.at < 5 * 60_000) return cache.map
  const bot = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN
  const guild = process.env.DISCORD_GUILD_ID || "1071601574616498248"
  if (!bot) return null
  const map = new Map<string, any>()
  let after = "0"
  for (let page = 0; page < 10; page++) {
    const res = await fetch(`https://discord.com/api/v10/guilds/${guild}/members?limit=1000&after=${after}`, { headers: { Authorization: `Bot ${bot}` }, cache: "no-store" })
    if (!res.ok) return null
    const list = await res.json() as any[]
    for (const m of list) map.set(m.user.id, m)
    if (list.length < 1000) break
    after = list[list.length - 1].user.id
  }
  cache = { at: Date.now(), map }
  return map
}

// Legacy GitHub timezone store fallback (old Member Times source).
let ghCache: { at: number; map: Map<string, any> } | null = null
async function githubTimezones() {
  if (ghCache && Date.now() - ghCache.at < 5 * 60_000) return ghCache.map
  const token = process.env.GITHUB_TOKEN
  const repo = process.env.GITHUB_REPO
  if (!token || !repo) return null
  const [owner, name] = repo.split("/")
  const headers = { Authorization: `token ${token}`, Accept: "application/vnd.github.v3+json" }
  const listRes = await fetch(`https://api.github.com/repos/${owner}/${name}/contents/timezones`, { headers, cache: "no-store" })
  if (!listRes.ok) return null
  const files = await listRes.json() as any[]
  const map = new Map<string, any>()
  for (const file of (Array.isArray(files) ? files : [])) {
    if (!file?.name?.endsWith(".json")) continue
    const r = await fetch(file.download_url, { cache: "no-store" })
    if (!r.ok) continue
    const data = await r.json().catch(() => null)
    const id = String(data?.discordId || data?.uuid || file.name.replace(/\.json$/, ""))
    if (id && data?.timezone) map.set(id, data)
  }
  ghCache = { at: Date.now(), map }
  return map
}

export async function GET() {
  const user = await getWikiUser()
  if (!user) return NextResponse.json({ error: "Sign in with Discord first" }, { status: 401 })
  if (!user.guildMember) return NextResponse.json({ error: "Only server members can see this" }, { status: 403 })
  try {
    const [saved, apps, guild, gh] = await Promise.all([
      redis(["LRANGE", "site:timezones", 0, 999]).catch(() => []),
      redis(["LRANGE", "lr:apps", 0, 499]).catch(() => []),
      guildMembers().catch(() => null),
      githubTimezones().catch(() => null),
    ])
    // Zones the bot holds (copied over by cogs/timezone_sync.py)
    const botZones: Record<string, string> = parse(await redis(["GET", "bot:timezones"]).catch(() => null)) || {}
    // Prefer real guild member IDs when available; fall back to known Redis/GitHub IDs.
    let base: string[] = guild ? [...guild.keys()] : [...new Set<string>([...(saved || []), ...(apps || []), ...(gh ? [...gh.keys()] : []), user.id])]
    if (!guild) {
      // No guild token in env: include Redis-scanned IDs so prefill-only users are discoverable.
      const [tzKeys, preKeys] = await Promise.all([
        scanIds("site:timezone:*").catch(() => []),
        scanIds("intro:prefill:id:*").catch(() => []),
      ])
      for (const k of tzKeys) base.push(String(k).replace(/^site:timezone:/, ""))
      for (const k of preKeys) base.push(String(k).replace(/^intro:prefill:id:/, ""))
    }
    const ids = [...new Set<string>([...base, ...Object.keys(botZones), user.id])].filter(Boolean)
    const [records, answers, prefills] = await Promise.all([
      redis(["MGET", ...ids.map((id) => `site:timezone:${id}`)]),
      redis(["MGET", ...ids.map((id) => `lr:app:${id}`)]),
      redis(["MGET", ...ids.map((id) => `intro:prefill:id:${id}`)]),
    ])
    let you: string | null = null
    const members = ids.flatMap((id, i) => {
      const rec = parse(records[i])
      const app = parse(answers[i])
      const prefill = parse(prefills[i])
      const legacy = gh?.get(id)
      const zone = String(rec?.timezone || app?.answers?.timezone || prefill?.answers?.timezone || botZones[id] || legacy?.timezone || "").trim()
      const offset = zone ? offsetOf(zone) : null
      if (offset === null) return []
      if (id === user.id) you = zone
      const live = guild?.get(id)
      if (guild && !live) return [] // left the server
      const username = live?.user.username || rec?.discordUsername || app?.username || prefill?.username || legacy?.discordUsername || id
      const avatar = live?.avatarUrl ? live.avatarUrl : live?.user.avatar
        ? `https://cdn.discordapp.com/avatars/${id}/${live.user.avatar}.png?size=64`
        : rec?.avatarUrl || legacy?.avatarUrl || null
      // Where the zone's reference city is. Zones like Etc/GMT+5 have no place, so use their offset on the equator.
      const [lat, lon] = (COORDS as unknown as Record<string, number[]>)[zone] ?? [0, offset / 4]
      return [{ id, username, name: live?.nick || live?.user.global_name || rec?.discordDisplayName || legacy?.discordDisplayName || username, avatar, offset, lat, lon, zone }]
    })
    return NextResponse.json({ you, members })
  } catch (error) {
    console.error("Member times error:", error)
    return NextResponse.json({ error: "Couldn't load member times" }, { status: 502 })
  }
}
