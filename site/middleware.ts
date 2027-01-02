import { NextRequest, NextResponse } from "next/server"
import { liveUser } from "@/lib/discord-member"

const COOKIE = "den_wiki_session"
const DENMATE_ROLE_ID = process.env.DEN_MEMBER_ROLE_ID || process.env.WIKI_MEMBER_ROLE_ID || "1388159784221413472"

function b64urlToBytes(s: string) {
  const pad = "=".repeat((4 - (s.length % 4)) % 4)
  const b64 = (s + pad).replace(/-/g, "+").replace(/_/g, "/")
  const bin = atob(b64)
  return Uint8Array.from(bin, (c) => c.charCodeAt(0))
}

async function verify(token: string | undefined | null) {
  const secret = process.env.WIKI_SESSION_SECRET || process.env.DISCORD_CLIENT_SECRET || ""
  if (!token || !secret) return null
  const [body, sig] = token.split(".")
  if (!body || !sig) return null
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"])
  const ok = await crypto.subtle.verify("HMAC", key, b64urlToBytes(sig), new TextEncoder().encode(body))
  if (!ok) return null
  try {
    const data = JSON.parse(new TextDecoder().decode(b64urlToBytes(body)))
    if (!data?.id || !data?.iat || Date.now() - Number(data.iat) > 14 * 24 * 60 * 60 * 1000) return null
    return data as any
  } catch {
    return null
  }
}

function hasDenmateAccess(user: any) {
  if (!user?.guildMember) return false
  const roles = Array.isArray(user.roles) ? user.roles.map(String) : []
  if (roles.includes(String(DENMATE_ROLE_ID))) return true
  // Staff/admin also allowed
  const level = String(user.permissionLevel || "")
  return level === "Admin" || level === "Aspen Only" || level === "Mod" || level === "Helper"
}

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl

  // Discord Activity loads the configured root URL; serve arcade shell when launched as an Activity.
  if (pathname === '/') {
    if (request.nextUrl.searchParams.has('frame_id') || request.nextUrl.searchParams.has('instance_id')) {
      return NextResponse.rewrite(new URL('/activity', request.url))
    }
    return NextResponse.next()
  }

  const session = await verify(request.cookies.get(COOKIE)?.value)
  const user = session && (await liveUser(session))
  if (hasDenmateAccess(user)) {
    // Never show server-only debrief pages.
    if (pathname.startsWith('/debrief/') && /\/index(\.html)?$/i.test(pathname) && !pathname.includes('/u/')) {
      return NextResponse.redirect(new URL('/debrief', request.url))
    }
    return NextResponse.next()
  }

  const next = `${pathname}${search || ""}`
  const login = new URL("/wiki-login", request.url)
  login.searchParams.set("next", next)
  login.searchParams.set("reason", user ? "denmate" : "login")
  return NextResponse.redirect(login)
}

export const config = {
  matcher: ["/", "/arcade/:path*", "/arcade", "/music/:path*", "/music", "/games/:path*", "/winter/:path*", "/debrief/:path*"],
}
