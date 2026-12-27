export const REQUIRED_SERVER_ID = "1071601574616498248"

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })
}

export function originOf(request: Request): string {
  const host = request.headers.get("x-forwarded-host") || request.headers.get("host") || ""
  const proto = request.headers.get("x-forwarded-proto") || "https"
  return `${proto}://${host}`
}

export function redirect(location: string, setCookie?: string): Response {
  const headers = new Headers({ Location: location })
  if (setCookie) headers.append("Set-Cookie", setCookie)
  return new Response(null, { status: 307, headers })
}

export function readSession(request: Request): any | null {
  const header = request.headers.get("cookie") || ""
  for (const part of header.split(";")) {
    const i = part.indexOf("=")
    if (i < 0) continue
    if (part.slice(0, i).trim() !== "user_session") continue
    try {
      return JSON.parse(decodeURIComponent(part.slice(i + 1).trim()))
    } catch {
      return null
    }
  }
  return null
}

export function sessionCookie(user: object): string {
  return `user_session=${encodeURIComponent(JSON.stringify(user))}; Max-Age=${60 * 60 * 24 * 7}; Path=/; HttpOnly; Secure; SameSite=Lax`
}

export async function isInRequiredServer(accessToken: string): Promise<boolean | null> {
  const res = await fetch("https://discord.com/api/users/@me/guilds", {
    headers: { Authorization: `Bearer ${accessToken}` },
  })
  if (!res.ok) return null
  const guilds = await res.json()
  return guilds.some((g: any) => g.id === REQUIRED_SERVER_ID)
}
