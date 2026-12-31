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

type TzRecord = {
  uuid: string
  discordUsername: string
  discordDisplayName?: string
  discordId: string
  avatarUrl?: string
  timezone: string
  updatedAt: string
}

function norm(s: unknown) { return String(s || "").trim().toLowerCase() }

async function getRecord(id: string): Promise<TzRecord | null> {
  const raw = await upstash(["GET", `site:timezone:${id}`]).catch(() => null)
  if (!raw) return null
  try { return JSON.parse(raw) } catch { return null }
}

function fromApp(app: any): TzRecord | null {
  const answers = app?.answers && typeof app.answers === "object" ? app.answers : {}
  const tz = String(answers.timezone || "").trim()
  if (!tz) return null
  const id = String(app.discordId || "").trim()
  if (!id) return null
  const name = String(app.username || "").trim()
  return {
    uuid: id,
    discordUsername: name,
    discordDisplayName: name || undefined,
    discordId: id,
    avatarUrl: undefined,
    timezone: tz,
    updatedAt: String(app.editedAt || app.submittedAt || ""),
  }
}

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const username = searchParams.get("username")

    if (!username) {
      return NextResponse.json({ error: "Username is required" }, { status: 400 })
    }

    const user = await getWikiUser()
    if (!user) return NextResponse.json({ error: "You must be signed in to search for members" }, { status: 401 })
    if (!user.guildMember) return NextResponse.json({ error: "You must be in the server to search for members" }, { status: 403 })

    const q = norm(username)

    // Dedicated timezone records (set via /time page or synced)
    const ids = (await upstash(["LRANGE", "site:timezones", 0, 999]).catch(() => [])) || []
    const seen = new Set<string>()
    for (const id of ids) {
      const uid = String(id || "").trim()
      if (!uid || seen.has(uid)) continue
      seen.add(uid)
      const rec = await getRecord(uid)
      if (!rec?.timezone) continue
      if (norm(rec.discordUsername) === q || norm(rec.discordDisplayName) === q || norm(rec.discordId) === q) {
        return NextResponse.json(rec)
      }
    }

    // Fallback: /verify application answers (same database as verify)
    const appIds = (await upstash(["LRANGE", "lr:apps", 0, 499]).catch(() => [])) || []
    for (const id of appIds) {
      const uid = String(id || "").trim()
      if (!uid || seen.has(uid)) continue
      seen.add(uid)
      const raw = await upstash(["GET", `lr:app:${uid}`]).catch(() => null)
      if (!raw) continue
      let app: any = null
      try { app = JSON.parse(raw) } catch { app = null }
      const rec = fromApp(app)
      if (!rec) continue
      if (norm(rec.discordUsername) === q || norm(rec.discordDisplayName) === q || norm(rec.discordId) === q) {
        return NextResponse.json(rec)
      }
    }

    // Fallback: intro prefill (old intro sheet sync, same as /verify prefill)
    for (const id of appIds) {
      const uid = String(id || "").trim()
      if (!uid) continue
      const raw = await upstash(["GET", `intro:prefill:id:${uid}`]).catch(() => null)
      if (!raw) continue
      let pre: any = null
      try { pre = JSON.parse(raw) } catch { pre = null }
      const answers = pre?.answers && typeof pre.answers === "object" ? pre.answers : {}
      const tz = String(answers.timezone || "").trim()
      const name = String(pre?.username || "").trim()
      if (!tz) continue
      if (norm(name) === q || norm(uid) === q) {
        return NextResponse.json({ uuid: uid, discordUsername: name || uid, discordDisplayName: name || undefined, discordId: uid, avatarUrl: undefined, timezone: tz, updatedAt: String(pre?.updatedAt || "") })
      }
    }

    // Legacy fallback: old GitHub timezone store (read-only)
    const githubToken = process.env.GITHUB_TOKEN
    const githubRepo = process.env.GITHUB_REPO
    if (githubToken && githubRepo) {
      const [owner, repo] = githubRepo.split("/")
      const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/timezones`, {
        headers: { Authorization: `token ${githubToken}`, Accept: "application/vnd.github.v3+json" },
        cache: "no-store",
      })
      if (response.ok) {
        const files = await response.json()
        for (const file of (Array.isArray(files) ? files : [])) {
          if (!file?.name?.endsWith(".json")) continue
          const fileResponse = await fetch(file.download_url, { cache: "no-store" })
          if (!fileResponse.ok) continue
          const userData = await fileResponse.json().catch(() => null)
          if (!userData?.timezone) continue
          if (norm(userData.discordUsername) === q || norm(userData.discordDisplayName) === q || norm(userData.discordId) === q) {
            return NextResponse.json(userData)
          }
        }
      }
    }

    return NextResponse.json({ error: "User not found. They need to set their timezone or submit /verify first." }, { status: 404 })
  } catch (error) {
    console.error("Timezone lookup error:", error)
    return NextResponse.json({ error: "Failed to lookup timezone" }, { status: 500 })
  }
}
