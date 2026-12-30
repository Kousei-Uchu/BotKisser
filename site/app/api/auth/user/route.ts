import { NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"

export async function GET() {
  const user = await getWikiUser()
  if (!user) return NextResponse.json({ error: "Not authenticated" }, { status: 401 })
  return NextResponse.json({
    id: user.id,
    username: user.username,
    displayName: user.globalName || undefined,
    avatarUrl: user.avatar ? `https://cdn.discordapp.com/avatars/${user.id}/${user.avatar}.png?size=128` : undefined,
  })
}
