import { NextResponse } from "next/server"
import defaults from "@/content/forms.default.json"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

const DEFAULT = defaults

export async function GET() {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return NextResponse.json(DEFAULT)
  try {
    const res = await fetch(UPSTASH_URL, {
      method: "POST",
      headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
      body: JSON.stringify(["GET", "site:forms"]),
      cache: "no-store",
    })
    const data = await res.json() as any
    if (data?.result) {
      const parsed = JSON.parse(data.result)
      if (parsed && Array.isArray(parsed.forms)) {
        // Merge in any missing default forms (e.g. newly added ban-appeal/mod apps)
        const ids = new Set([...parsed.forms.map((f: any) => f.id), ...(parsed.removed || [])])
        for (const df of DEFAULT.forms) {
          if (!ids.has(df.id)) parsed.forms.push(df as any)
        }
        return NextResponse.json(parsed)
      }
    }
  } catch {}
  return NextResponse.json(DEFAULT)
}
