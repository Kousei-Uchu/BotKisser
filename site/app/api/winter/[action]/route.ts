import { getWikiUser } from "@/lib/wiki-auth"
import { parse } from "@/lib/arcade/json"
import { cmd, load } from "@/lib/arcade/redis"
import { fail } from "@/lib/arcade/session"
import { winter } from "@/lib/arcade/winter"

const ROLE = process.env.DEN_MEMBER_ROLE_ID || process.env.WIKI_MEMBER_ROLE_ID || "1388159784221413472"
const STAFF = ["Admin", "Aspen Only", "Mod", "Helper"]

// The release time is Sydney wall-clock unless it says otherwise
function released(raw?: string) {
  if (!raw) return true
  if (/(Z|[+-]\d\d:?\d\d)$/.test(raw)) return Date.now() >= Date.parse(raw)
  const now = new Intl.DateTimeFormat("sv-SE", { timeZone: "Australia/Sydney", dateStyle: "short", timeStyle: "medium" }).format(new Date())
  return Date.parse(`${now.replace(" ", "T")}Z`) >= Date.parse(`${raw.replace(" ", "T")}Z`)
}

export async function POST(req: Request, { params }: { params: Promise<{ action: string }> }) {
  const { action } = await params
  const body = await req.json().catch(() => ({}))
  const key = `sess:${String(body.session)}`
  const raw: string | null = body.session ? await cmd("GET", key) : null
  const s = raw ? parse(raw) : null
  let uid: string
  if (s) {
    await cmd("EXPIRE", key, 86400)
    uid = String(s.uid)
  } else {
    const user = await getWikiUser()
    if (!user?.guildMember || !(user.roles?.map(String).includes(ROLE) || STAFF.includes(user.permissionLevel)))
      return fail(401, "Sign in required")
    uid = String(user.id)
  }
  const rec = await load<any>("debrief", {})
  if (!rec.pages) return fail(404, "Nothing here yet")
  // demo mode is only ever for Activity testers, never for website users
  const demo = s?.mode === "debug" && !!rec.debug_ids?.includes(uid)
  const out = await winter(action, body, rec, uid, demo)
  if (out instanceof Response) return out
  if (action !== "state") return Response.json(out)
  if (!demo) await cmd("SADD", "ws:members", uid)
  return Response.json({ ...out, open: released(rec.release) })
}
