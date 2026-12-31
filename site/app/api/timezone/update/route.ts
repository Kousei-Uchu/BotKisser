import { type NextRequest, NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

async function upstash(cmd: any[]) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) throw new Error("Upstash not configured")
  const res = await fetch(UPSTASH_URL, {
    method: "POST",
    headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(cmd),
    cache: "no-store",
  })
  if (!res.ok) throw new Error(`Upstash ${res.status}`)
  const data = await res.json() as any
  return data.result
}

export async function POST(request: NextRequest) {
  try {
    const user = await getWikiUser()
    if (!user) return NextResponse.json({ error: "Not authenticated" }, { status: 401 })
    if (!user.guildMember) return NextResponse.json({ error: "You must be in the server to use this feature" }, { status: 403 })

    const { timezone } = await request.json()
    try {
      new Intl.DateTimeFormat("en", { timeZone: String(timezone || "-") })
    } catch {
      return NextResponse.json({ error: "Pick a valid timezone" }, { status: 400 })
    }

    const uuid = user.id
    const userData = {
      uuid,
      discordUsername: user.username,
      discordDisplayName: user.globalName || undefined,
      discordId: user.id,
      avatarUrl: user.avatar ? `https://cdn.discordapp.com/avatars/${user.id}/${user.avatar}.png?size=128` : undefined,
      timezone: String(timezone),
      updatedAt: new Date().toISOString(),
    }

    await upstash(["SET", `site:timezone:${uuid}`, JSON.stringify(userData)])
    await upstash(["LREM", "site:timezones", 0, uuid])
    await upstash(["LPUSH", "site:timezones", uuid])
    await upstash(["LTRIM", "site:timezones", 0, 999])

    return NextResponse.json({ success: true, data: userData })
  } catch (error) {
    console.error("Timezone update error:", error)
    return NextResponse.json({ error: "Failed to update timezone" }, { status: 500 })
  }
}
