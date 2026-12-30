import { NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

export async function GET() {
  const user = await getWikiUser()
  if (!user) return NextResponse.json({ error: "Not authenticated" }, { status: 401 })
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return NextResponse.json({ error: "Leaderboard unavailable" }, { status: 503 })
  try {
    const res = await fetch(UPSTASH_URL, {
      method: "POST",
      headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
      body: JSON.stringify(["GET", "site:leaderboard"]),
      cache: "no-store",
    })
    const data = await res.json() as any
    if (!data?.result) return NextResponse.json({ rows: [], updatedAt: null, me: user.id })
    const parsed = JSON.parse(data.result)
    return NextResponse.json({
      guildName: parsed.guildName || "The Den",
      updatedAt: parsed.updatedAt || null,
      rows: Array.isArray(parsed.rows) ? parsed.rows : [],
      me: user.id,
    })
  } catch {
    return NextResponse.json({ error: "Leaderboard unavailable" }, { status: 503 })
  }
}
