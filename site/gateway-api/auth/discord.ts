import { json, redirect, originOf } from "../_lib"

export function GET(request: Request): Response {
  const clientId = process.env.DISCORD_CLIENT_ID
  const redirectUri = encodeURIComponent(
    process.env.DISCORD_REDIRECT_URI || `${process.env.NEXT_PUBLIC_APP_URL || originOf(request)}/api/auth/callback`,
  )

  if (!clientId) {
    return json(
      { error: "Discord OAuth not configured. Please add DISCORD_CLIENT_ID to environment variables." },
      500,
    )
  }

  return redirect(
    `https://discord.com/api/oauth2/authorize?client_id=${clientId}&redirect_uri=${redirectUri}&response_type=code&scope=identify+guilds`,
  )
}
