import { NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"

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

// Current server members, for fresh names and avatars. Needs the bot's Server Members intent.
let cache: { at: number; map: Map<string, any> } | null = null
async function guildMembers() {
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

export async function GET() {
  const user = await getWikiUser()
  if (!user) return NextResponse.json({ error: "Sign in with Discord first" }, { status: 401 })
  if (!user.guildMember) return NextResponse.json({ error: "Only server members can see this" }, { status: 403 })
  try {
    const [saved, apps, guild] = await Promise.all([
      redis(["LRANGE", "site:timezones", 0, 999]),
      redis(["LRANGE", "lr:apps", 0, 499]),
      guildMembers().catch(() => null),
    ])
    // Prefer real guild member IDs when available; fall back to known Redis IDs.
    const base: string[] = guild ? [...guild.keys()] : [...new Set<string>([...(saved || []), ...(apps || []), user.id])]
    const ids = [...new Set<string>([...base, user.id])]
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
      const zone = String(rec?.timezone || app?.answers?.timezone || prefill?.answers?.timezone || "").trim()
      const offset = zone ? offsetOf(zone) : null
      if (offset === null) return []
      if (id === user.id) you = zone
      const live = guild?.get(id)
      if (guild && !live) return [] // left the server
      const username = live?.user.username || rec?.discordUsername || app?.username || prefill?.username || id
      const avatar = live?.user.avatar
        ? `https://cdn.discordapp.com/avatars/${id}/${live.user.avatar}.png?size=64`
        : rec?.avatarUrl || null
      // Only the offset is sent for other people, never the zone name (it can hint at a city).
      return [{ id, username, name: live?.nick || live?.user.global_name || rec?.discordDisplayName || username, avatar, offset }]
    })
    return NextResponse.json({ you, members })
  } catch (error) {
    console.error("Member times error:", error)
    return NextResponse.json({ error: "Couldn't load member times" }, { status: 502 })
  }
}
