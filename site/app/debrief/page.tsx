import { redirect } from "next/navigation"
import { Navigation } from "@/components/navigation"
import { getWikiUser } from "@/lib/wiki-auth"

const DENMATE_ROLE_ID = process.env.DEN_MEMBER_ROLE_ID || process.env.WIKI_MEMBER_ROLE_ID || "1388159784221413472"
const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

function hasDenmateAccess(user: any) {
  if (!user?.guildMember) return false
  const roles = Array.isArray(user.roles) ? user.roles.map(String) : []
  if (roles.includes(String(DENMATE_ROLE_ID))) return true
  const level = String(user.permissionLevel || "")
  return level === "Admin" || level === "Aspen Only" || level === "Mod" || level === "Helper"
}

async function redisCmd(args: any[]) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return null
  const res = await fetch(UPSTASH_URL, {
    method: "POST",
    headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(args),
    cache: "no-store",
  })
  if (!res.ok) return null
  const data = await res.json().catch(() => null) as any
  return data?.result ?? null
}

function releaseMs(rec: any): number | null {
  const raw = rec?.release
  if (!raw) return null
  const d = new Date(raw)
  if (Number.isNaN(d.getTime())) return null
  return d.getTime()
}

export default async function DebriefPage() {
  const user = await getWikiUser()
  if (!hasDenmateAccess(user)) {
    redirect(`/wiki-login?next=${encodeURIComponent("/debrief")}&reason=${user ? "denmate" : "login"}`)
  }

  let rec: any = null
  try {
    const raw = await redisCmd(["GET", "arc:debrief"])
    if (typeof raw === "string" && raw) rec = JSON.parse(raw)
  } catch {
    rec = null
  }

  const pages = (rec?.pages && typeof rec.pages === "object") ? rec.pages : {}
  const token = user?.id ? pages[String(user.id)] : null
  const base = rec?.base ? `/debrief/${rec.base}` : "/debrief"
  const rel = releaseMs(rec)
  const open = !rel || Date.now() >= rel

  if (!open) {
    return (
      <main className="min-h-screen bg-background">
        <Navigation />
        <div className="mx-auto max-w-3xl px-4 pb-16 pt-28 sm:px-6 text-center">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Den Debrief</p>
          <h1 className="mt-4 text-4xl font-bold tracking-[-0.5px] md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>
            Debrief is coming soon
          </h1>
          <p className="mt-4 text-lg text-muted-foreground">Check back after the release time.</p>
        </div>
      </main>
    )
  }

  if (token) {
    redirect(`${base}/u/${encodeURIComponent(String(token))}.html?guided`)
  }

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="mx-auto max-w-3xl px-4 pb-16 pt-28 sm:px-6 text-center">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Den Debrief</p>
        <h1 className="mt-4 text-4xl font-bold tracking-[-0.5px] md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>
          Whoops! Looks like you don't have a Debrief!
        </h1>
        <p className="mt-4 text-lg text-muted-foreground">Maybe next year...</p>
      </div>
    </main>
  )
}
