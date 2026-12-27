import { NextResponse } from "next/server"

export async function GET() {
  const clientId = process.env.DISCORD_CLIENT_ID
  const redirectUri = encodeURIComponent(
    process.env.DISCORD_REDIRECT_URI || `${process.env.NEXT_PUBLIC_APP_URL}/api/auth/callback`,
  )

  if (!clientId) {
    return NextResponse.json(
      { error: "Discord OAuth not configured. Please add DISCORD_CLIENT_ID to environment variables." },
      { status: 500 },
    )
  }

  const discordAuthUrl = `https://discord.com/api/oauth2/authorize?client_id=${clientId}&redirect_uri=${redirectUri}&response_type=code&scope=identify+guilds`

  return NextResponse.redirect(discordAuthUrl)
}
