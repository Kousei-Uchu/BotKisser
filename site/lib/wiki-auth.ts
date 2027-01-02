import crypto from "crypto"
import { cookies } from "next/headers"

export type WikiUser = {
  id: string
  username: string
  globalName?: string | null
  avatar?: string | null
  guildMember: boolean
  roles: string[]
  permissionLevel: "Public" | "Helper" | "Mod" | "Admin" | "Aspen Only"
}

const COOKIE = "den_wiki_session"
export const STATE_COOKIE = "den_wiki_state"

/** Only paths on this site, so sign-in can't be used to bounce someone elsewhere. */
export function safeNext(next: string | null | undefined) {
  return next && /^\/(?![\/\\])[\w\-./@?=&%]*$/.test(next) ? next : "/wiki"
}

function secret() {
  return process.env.WIKI_SESSION_SECRET || process.env.DISCORD_CLIENT_SECRET || ""
}

function b64url(input: Buffer | string) {
  const buf = Buffer.isBuffer(input) ? input : Buffer.from(input)
  return buf.toString("base64url")
}
function unb64url(input: string) {
  return Buffer.from(input, "base64url").toString("utf8")
}

export function signSession(payload: WikiUser) {
  const body = b64url(JSON.stringify({ ...payload, iat: Date.now() }))
  const sig = b64url(crypto.createHmac("sha256", secret()).update(body).digest())
  return `${body}.${sig}`
}

export function verifySession(token: string | undefined | null): WikiUser | null {
  if (!token || !secret()) return null
  const [body, sig] = token.split(".")
  if (!body || !sig) return null
  const expected = b64url(crypto.createHmac("sha256", secret()).update(body).digest())
  const a = Buffer.from(sig)
  const b = Buffer.from(expected)
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null
  try {
    const data = JSON.parse(unb64url(body))
    // 14 day session
    if (!data?.id || !data?.iat || Date.now() - Number(data.iat) > 14 * 24 * 60 * 60 * 1000) return null
    return data as WikiUser
  } catch {
    return null
  }
}

export async function getWikiUser(): Promise<WikiUser | null> {
  const store = await cookies()
  return verifySession(store.get(COOKIE)?.value)
}

export function sessionCookieName() {
  return COOKIE
}

const ids = (raw: string | undefined) => new Set((raw || "").split(/[,\s]+/).filter(Boolean))

export function resolveLevel(userId: string, roleIds: string[]): WikiUser["permissionLevel"] {
  const has = (set: Set<string>) => roleIds.some((r) => set.has(r))
  if (ids(process.env.WIKI_ASPEN_IDS).has(userId)) return "Aspen Only"
  if (ids(process.env.WIKI_ADMIN_IDS).has(userId) || has(ids(process.env.WIKI_ADMIN_ROLE_IDS))) return "Admin"
  if (has(ids(process.env.WIKI_MOD_ROLE_IDS))) return "Mod"
  if (has(ids(process.env.WIKI_HELPER_ROLE_IDS))) return "Helper"
  return "Public"
}

export function getDiscordAuthUrl(origin: string, state: string) {
  const clientId = process.env.DISCORD_CLIENT_ID || process.env.DISCORD_APP_ID || ""
  const redirect = `${origin}/api/auth/callback`
  const params = new URLSearchParams({
    client_id: clientId,
    redirect_uri: redirect,
    response_type: "code",
    scope: "identify guilds guilds.members.read",
    prompt: "consent",
    state,
  })
  return `https://discord.com/api/oauth2/authorize?${params.toString()}`
}
