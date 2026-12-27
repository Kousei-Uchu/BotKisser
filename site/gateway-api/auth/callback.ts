import { redirect, originOf, sessionCookie, REQUIRED_SERVER_ID } from "../_lib"

export async function GET(request: Request): Promise<Response> {
  const origin = originOf(request)
  const code = new URL(request.url).searchParams.get("code")

  if (!code) return redirect(`${origin}/time?error=auth_failed`)

  try {
    const tokenResponse = await fetch("https://discord.com/api/oauth2/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        client_id: process.env.DISCORD_CLIENT_ID!,
        client_secret: process.env.DISCORD_CLIENT_SECRET!,
        grant_type: "authorization_code",
        code,
        redirect_uri: process.env.DISCORD_REDIRECT_URI || `${process.env.NEXT_PUBLIC_APP_URL || origin}/api/auth/callback`,
      }),
    })
    if (!tokenResponse.ok) throw new Error("Failed to exchange code for token")
    const tokenData = await tokenResponse.json()

    const userResponse = await fetch("https://discord.com/api/users/@me", {
      headers: { Authorization: `Bearer ${tokenData.access_token}` },
    })
    if (!userResponse.ok) throw new Error("Failed to fetch user info")
    const userData = await userResponse.json()

    const guildsResponse = await fetch("https://discord.com/api/users/@me/guilds", {
      headers: { Authorization: `Bearer ${tokenData.access_token}` },
    })
    if (!guildsResponse.ok) throw new Error("Failed to fetch user guilds")
    const guilds = await guildsResponse.json()

    if (!guilds.some((g: any) => g.id === REQUIRED_SERVER_ID)) {
      return redirect(`${origin}/time?error=not_in_server`)
    }

    const avatarUrl = userData.avatar
      ? `https://cdn.discordapp.com/avatars/${userData.id}/${userData.avatar}.png?size=256`
      : `https://cdn.discordapp.com/embed/avatars/${Number(userData.discriminator) % 5}.png`

    const cookie = sessionCookie({
      id: userData.id,
      username: userData.username,
      displayName: userData.global_name || userData.username,
      discriminator: userData.discriminator,
      avatar: userData.avatar,
      avatarUrl,
      accessToken: tokenData.access_token,
    })

    return redirect(`${origin}/time?auth=success`, cookie)
  } catch (error) {
    console.error("Discord OAuth error:", error)
    return redirect(`${origin}/time?error=auth_failed`)
  }
}
