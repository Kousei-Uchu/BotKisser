import { getWikiUser } from "@/lib/wiki-auth"
import { createSession, fail, GAMES, homeGuild } from "@/lib/arcade/session"

const ROLE = process.env.DEN_MEMBER_ROLE_ID || process.env.WIKI_MEMBER_ROLE_ID || "1388159784221413472"
const STAFF = ["Admin", "Aspen Only", "Mod", "Helper"]

export async function POST(req: Request) {
  const user = await getWikiUser()
  if (!user?.guildMember || !(user.roles?.map(String).includes(ROLE) || STAFF.includes(user.permissionLevel)))
    return fail(401, "Sign in required")
  const slug = String((await req.json().catch(() => ({}))).slug || "").trim()
  if (!GAMES.includes(slug)) return fail(400, "Unknown game")
  const uid = String(user.id)
  const session = await createSession({ uid, guild: homeGuild(), channel: "0", slug, mode: "web" })
  return Response.json({ session, uid, slug })
}
