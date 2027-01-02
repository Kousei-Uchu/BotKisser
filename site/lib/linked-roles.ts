import crypto from "crypto"
import defaults from "@/content/forms.default.json"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN
const CLIENT_ID = process.env.DISCORD_CLIENT_ID || process.env.DISCORD_APP_ID
const CLIENT_SECRET = process.env.DISCORD_CLIENT_SECRET
const BOT_TOKEN = process.env.DISCORD_TOKEN || process.env.BOT_TOKEN

export type LinkedRoleSession = { discordId: string; username: string; discordUsername?: string; avatar?: string | null; accessToken: string; refreshToken?: string; expiresAt: number }
export type ApplicationData = { discordId: string; username: string; answers: Record<string, string>; submittedAt: string; status: "submitted" | "interview" | "accepted" | "denied"; editedAt?: string; introNeedsUpdate?: boolean }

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

function b64url(input: Buffer | string) {
  const buf = Buffer.isBuffer(input) ? input : Buffer.from(input)
  return buf.toString("base64").replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_")
}
function fromB64url(input: string) {
  input = input.replace(/-/g, "+").replace(/_/g, "/")
  while (input.length % 4) input += "="
  return Buffer.from(input, "base64")
}
function secret() { return process.env.WIKI_SESSION_SECRET || process.env.LINKED_ROLES_SECRET || "" }

export function signState(payload: Record<string, any>) {
  const body = b64url(JSON.stringify({ ...payload, iat: Date.now() }))
  const sig = b64url(crypto.createHmac("sha256", secret()).update(body).digest())
  return `${body}.${sig}`
}
export function verifyState(token: string) {
  if (!secret()) return null
  const [body, sig] = token.split(".")
  if (!body || !sig) return null
  const expected = b64url(crypto.createHmac("sha256", secret()).update(body).digest())
  if (sig.length !== expected.length) return null
  if (!crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected))) return null
  try {
    const data = JSON.parse(fromB64url(body).toString("utf8"))
    // matches the 30 day cookie
    if (!data?.iat || Date.now() - Number(data.iat) > 30 * 24 * 60 * 60 * 1000) return null
    return data
  } catch { return null }
}

export function getOAuthUrl(origin: string, state: string) {
  const u = new URL("https://discord.com/oauth2/authorize")
  u.searchParams.set("client_id", CLIENT_ID || "")
  u.searchParams.set("redirect_uri", `${origin}/api/linked-roles/callback`)
  u.searchParams.set("response_type", "code")
  u.searchParams.set("scope", "identify")
  u.searchParams.set("state", state)
  u.searchParams.set("prompt", "consent")
  return u.toString()
}

export async function exchangeCode(origin: string, code: string) {
  const res = await fetch("https://discord.com/api/oauth2/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: CLIENT_ID || "",
      client_secret: CLIENT_SECRET || "",
      grant_type: "authorization_code",
      code,
      redirect_uri: `${origin}/api/linked-roles/callback`,
    }),
    cache: "no-store",
  })
  if (!res.ok) throw new Error(`token exchange failed ${res.status}`)
  return await res.json() as any
}

export async function getDiscordUser(accessToken: string) {
  const res = await fetch("https://discord.com/api/users/@me", { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" })
  if (!res.ok) throw new Error("user fetch failed")
  return await res.json() as any
}

export async function pushRoleConnection(accessToken: string, body: any) {
  if (!CLIENT_ID) throw new Error("Missing client id")
  const res = await fetch(`https://discord.com/api/v10/users/@me/applications/${CLIENT_ID}/role-connection`, {
    method: "PUT",
    headers: { Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  })
  if (!res.ok) {
    const t = await res.text().catch(() => "")
    throw new Error(`role connection push failed ${res.status} ${t}`)
  }
  return await res.json().catch(() => ({}))
}

export async function saveLinkedSession(session: LinkedRoleSession) {
  await upstash(["SET", `lr:session:${session.discordId}`, JSON.stringify(session), "EX", 60 * 60 * 24 * 30])
}
export async function getLinkedSession(discordId: string): Promise<LinkedRoleSession | null> {
  const raw = await upstash(["GET", `lr:session:${discordId}`]).catch(() => null)
  if (!raw) return null
  try { return JSON.parse(raw) } catch { return null }
}
export async function saveApplication(app: ApplicationData) {
  await upstash(["SET", `lr:app:${app.discordId}`, JSON.stringify(app)])
  // one entry per person, newest first, so edits can't push other people off the list
  await upstash(["LREM", "lr:apps", 0, app.discordId])
  await upstash(["LPUSH", "lr:apps", app.discordId])
  await upstash(["LTRIM", "lr:apps", 0, 499])
}
export async function getApplication(discordId: string): Promise<ApplicationData | null> {
  const raw = await upstash(["GET", `lr:app:${discordId}`]).catch(() => null)
  if (!raw) return null
  try { return JSON.parse(raw) } catch { return null }
}
export async function saveFormEntry(formId: string, discordId: string, entry: Record<string, unknown>) {
  await upstash(["SET", `lr:form:${formId}:${discordId}`, JSON.stringify(entry)])
  await upstash(["LREM", `lr:forms:${formId}`, 0, discordId])
  await upstash(["LPUSH", `lr:forms:${formId}`, discordId])
  await upstash(["LTRIM", `lr:forms:${formId}`, 0, 499])
}
/** Where someone's submission to a form stands. Answers are left out. */
export async function getFormStatus(formId: string, discordId: string) {
  const raw = await upstash(["GET", `lr:form:${formId}:${discordId}`]).catch(() => null)
  if (!raw) return null
  try {
    const { status, submittedAt, decidedAt } = JSON.parse(raw)
    return { status: String(status), submittedAt: String(submittedAt), decidedAt: decidedAt as string | undefined }
  } catch { return null }
}
/** The built-in or dashboard-made form, if it is switched on. */
export async function getOpenForm(formId: string): Promise<any | null> {
  const raw = await upstash(["GET", "site:forms"])
  let saved: any = {}
  try { saved = JSON.parse(raw || "{}") } catch {}
  const form = (saved.forms || []).find((f: any) => f.id === formId)
    || ((saved.removed || []).includes(formId) ? null : defaults.forms.find((f) => f.id === formId))
  return form && form.enabled !== false ? form : null
}
/** For writes: a store error must not look like "no application yet". */
export async function readApplication(discordId: string): Promise<ApplicationData | null> {
  const raw = await upstash(["GET", `lr:app:${discordId}`])
  return raw ? JSON.parse(raw) : null
}
export async function clearReviewMarker(discordId: string) {
  await upstash(["DEL", `lr:review:${discordId}`]).catch(() => null)
}
