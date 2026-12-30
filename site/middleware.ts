import { NextRequest, NextResponse } from "next/server"

// Checks the signature, not just that a cookie exists. Web Crypto, because middleware runs on the edge.
async function sessionUser(token: string | undefined) {
  const secret = process.env.WIKI_SESSION_SECRET || process.env.DISCORD_CLIENT_SECRET
  const [body, sig] = (token || "").split(".")
  if (!secret || !body || !sig) return null
  const bytes = (s: string) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0))
  try {
    const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"])
    if (!(await crypto.subtle.verify("HMAC", key, bytes(sig), new TextEncoder().encode(body)))) return null
    const data = JSON.parse(new TextDecoder().decode(bytes(body)))
    return data?.id && Date.now() - Number(data.iat) < 14 * 24 * 60 * 60 * 1000 ? data : null
  } catch {
    return null
  }
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl
  const user = await sessionUser(request.cookies.get("den_wiki_session")?.value)
  // the static ARG archive is for server members; wiki pages check their own access level
  if (user && (!pathname.startsWith("/wiki-archive") || user.guildMember)) return NextResponse.next()
  if (pathname.startsWith("/api/")) return NextResponse.json({ error: "Sign in first" }, { status: 401 })
  const loginUrl = new URL("/wiki-login", request.url)
  loginUrl.searchParams.set("next", pathname)
  return NextResponse.redirect(loginUrl)
}

export const config = {
  matcher: ["/wiki/:path*", "/api/wiki/:path*", "/wiki-archive/:path*"],
}
