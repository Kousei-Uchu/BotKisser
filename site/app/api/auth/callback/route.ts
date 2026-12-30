import { NextRequest, NextResponse } from "next/server"
import { signSession, sessionCookieName, safeNext, STATE_COOKIE } from "@/lib/wiki-auth"

type Level = "Public" | "Helper" | "Mod" | "Admin" | "Aspen Only"

function parseIds(raw: string | undefined) {
  return new Set((raw || "").split(/[,\s]+/).map((s) => s.trim()).filter(Boolean))
}

function resolveLevel(userId: string, roleIds: string[]): Level {
  const aspen = parseIds(process.env.WIKI_ASPEN_IDS)
  const admins = parseIds(process.env.WIKI_ADMIN_IDS)
  const modRoles = parseIds(process.env.WIKI_MOD_ROLE_IDS)
  const helperRoles = parseIds(process.env.WIKI_HELPER_ROLE_IDS)
  if (aspen.has(userId)) return "Aspen Only"
  if (admins.has(userId)) return "Admin"
  if (roleIds.some((r) => modRoles.has(r))) return "Mod"
  if (roleIds.some((r) => helperRoles.has(r))) return "Helper"
  return "Public"
}

export async function GET(request: NextRequest) {
  const url = new URL(request.url)
  const code = url.searchParams.get("code")
  const origin = url.origin
  if (!code) return NextResponse.redirect(`${origin}/wiki-login?auth=missing_code`)
  const [state, next] = (request.cookies.get(STATE_COOKIE)?.value || "").split("|")
  if (!state || url.searchParams.get("state") !== state) return NextResponse.redirect(`${origin}/wiki-login?auth=invalid_state`)

  const clientId = process.env.DISCORD_CLIENT_ID || process.env.DISCORD_APP_ID
  const clientSecret = process.env.DISCORD_CLIENT_SECRET
  const guildId = process.env.DISCORD_GUILD_ID || process.env.DISCORD_GUILD || process.env.ARCADE_SERVER_ID
  if (!clientId || !clientSecret) return NextResponse.redirect(`${origin}/wiki-login?auth=not_configured`)

  const tokenRes = await fetch("https://discord.com/api/oauth2/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: clientId,
      client_secret: clientSecret,
      grant_type: "authorization_code",
      code,
      redirect_uri: `${origin}/api/auth/callback`,
    }),
    cache: "no-store",
  })
  if (!tokenRes.ok) return NextResponse.redirect(`${origin}/wiki-login?auth=token_failed`)
  const token = await tokenRes.json() as any

  const userRes = await fetch("https://discord.com/api/users/@me", {
    headers: { Authorization: `Bearer ${token.access_token}` },
    cache: "no-store",
  })
  if (!userRes.ok) return NextResponse.redirect(`${origin}/wiki-login?auth=user_failed`)
  const user = await userRes.json() as any

  let guildMember = false
  let roleIds: string[] = []
  if (guildId) {
    const memberRes = await fetch(`https://discord.com/api/users/@me/guilds/${guildId}/member`, {
      headers: { Authorization: `Bearer ${token.access_token}` },
      cache: "no-store",
    })
    if (memberRes.ok) {
      const member = await memberRes.json() as any
      guildMember = true
      roleIds = Array.isArray(member.roles) ? member.roles : []
    }
  }

  const permissionLevel = resolveLevel(String(user.id), roleIds)
  const session = signSession({
    id: String(user.id),
    username: String(user.username || ""),
    globalName: user.global_name ?? null,
    avatar: user.avatar ?? null,
    guildMember,
    roles: roleIds,
    permissionLevel,
  })

  const res = NextResponse.redirect(`${origin}${safeNext(next)}`)
  res.cookies.delete(STATE_COOKIE)
  res.cookies.set(sessionCookieName(), session, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 14 * 24 * 60 * 60,
  })
  return res
}
