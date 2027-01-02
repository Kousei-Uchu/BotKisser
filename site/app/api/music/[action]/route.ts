import crypto from "crypto"
import { getWikiUser } from "@/lib/wiki-auth"
import { parse, stringify } from "@/lib/arcade/json"
import { music } from "@/lib/arcade/music"
import { cmd } from "@/lib/arcade/redis"

export const maxDuration = 30

const ROLE = process.env.DEN_MEMBER_ROLE_ID || process.env.WIKI_MEMBER_ROLE_ID || "1388159784221413472"
const STAFF = ["Admin", "Aspen Only", "Mod", "Helper"]

// a browser link or token for one listener, good for 7 days
async function issue(uid: string) {
  const token = crypto.randomBytes(24).toString("base64url")
  await cmd("SET", `music:token:${token}`, uid, "EX", 60 * 60 * 24 * 7)
  return token
}
const send = (data: object) => new Response(stringify(data), { headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } })

export async function POST(req: Request, { params }: { params: Promise<{ action: string }> }) {
  const { action } = await params
  const body = await req.json().catch(() => ({}))
  const key = `sess:${String(body.session)}`
  const raw: string | null = body.session ? await cmd("GET", key) : null
  if (raw) { // opened in the Discord Activity
    await cmd("EXPIRE", key, 86400)
    const uid = String(parse(raw).uid)
    if (action !== "link") return send(await music(action, body, uid))
    const host = process.env.ARCADE_HOST || process.env.VERCEL_PROJECT_PRODUCTION_URL
    if (!host) return send({ ok: false, error: "Run /music in The Den for the player link." })
    return send({ ok: true, url: `https://${host}/music#token=${await issue(uid)}` })
  }
  const token = String(body.token || body.key || "")
  let uid: string | null = token ? await cmd("GET", `music:token:${token}`) : null
  if (!uid) {
    const user = await getWikiUser()
    if (user?.guildMember && (user.roles?.map(String).includes(ROLE) || STAFF.includes(user.permissionLevel))) {
      uid = String(user.id)
      if (action === "bootstrap" || action === "link") return send({ ok: true, token: await issue(uid), uid })
    }
  }
  if (!uid) return Response.json({ ok: false, error: "This link has expired. Run /music in The Den and sign in." }, { status: 401 })
  return send(await music(action, body, uid))
}
