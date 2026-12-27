import { NextResponse } from "next/server"
import { getDiscordAuthUrl } from "@/lib/wiki-auth"

export async function GET(request: Request) {
  const origin = new URL(request.url).origin
  const clientId = process.env.DISCORD_CLIENT_ID || process.env.DISCORD_APP_ID
  if (!clientId || !process.env.DISCORD_CLIENT_SECRET) {
    return NextResponse.json({ error: "Discord auth is not configured." }, { status: 500 })
  }
  return NextResponse.redirect(getDiscordAuthUrl(origin))
}
