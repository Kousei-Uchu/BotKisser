import { NextResponse } from "next/server"
import { getDiscordAuthUrl, safeNext, STATE_COOKIE } from "@/lib/wiki-auth"

export async function GET(request: Request) {
  const url = new URL(request.url)
  const clientId = process.env.DISCORD_CLIENT_ID || process.env.DISCORD_APP_ID
  if (!clientId || !process.env.DISCORD_CLIENT_SECRET) {
    return NextResponse.json({ error: "Discord auth is not configured." }, { status: 500 })
  }
  const state = crypto.randomUUID()
  const res = NextResponse.redirect(getDiscordAuthUrl(url.origin, state))
  const value = `${state}|${safeNext(url.searchParams.get("next"))}`
  res.cookies.set(STATE_COOKIE, value, { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 600 })
  return res
}
