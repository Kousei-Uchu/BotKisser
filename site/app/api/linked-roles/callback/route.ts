import { NextRequest, NextResponse } from "next/server"
import { exchangeCode, getDiscordUser, saveLinkedSession, signState, verifyState, pushRoleConnection, getApplication } from "@/lib/linked-roles"

export async function GET(request: NextRequest) {
  const url = new URL(request.url)
  const origin = url.origin
  const code = url.searchParams.get("code")
  const state = url.searchParams.get("state") || ""
  const parsed = verifyState(state)
  if (!code || !parsed) return NextResponse.redirect(`${origin}/verify?error=invalid_state`)

  try {
    const token = await exchangeCode(origin, code)
    const user = await getDiscordUser(token.access_token)
    const session = {
      discordId: String(user.id),
      username: String(user.global_name || user.username || ""),
      discordUsername: String(user.username || ""),
      avatar: user.avatar ?? null,
      accessToken: token.access_token,
      refreshToken: token.refresh_token,
      expiresAt: Date.now() + (Number(token.expires_in || 3600) * 1000),
    }
    await saveLinkedSession(session)

    // Push baseline metadata so Discord sees the connection.
    const existing = await getApplication(session.discordId)
    await pushRoleConnection(session.accessToken, {
      platform_name: "The Den",
      platform_username: session.username,
      metadata: {
        verified: 1,
        is_member: existing?.status === "accepted" ? 1 : 0,
        application_submitted: existing ? 1 : 0,
      },
    }).catch(() => null)

    const cookie = signState({ uid: session.discordId, u: session.username })
    const res = NextResponse.redirect(`${origin}/verify?connected=1`)
    res.cookies.set("den_lr_session", cookie, { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 30 * 24 * 60 * 60 })
    return res
  } catch (e: any) {
    return NextResponse.redirect(`${origin}/verify?error=oauth_failed`)
  }
}
