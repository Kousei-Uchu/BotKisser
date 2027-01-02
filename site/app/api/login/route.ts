// Sign-in for the Discord Activity: swaps Discord's one-time code for a game session.
import { cmd, load, save, withLock } from "@/lib/arcade/redis"
import { createSession, fail } from "@/lib/arcade/session"

const API = "https://discord.com/api"

export async function POST(req: Request) {
  const body = await req.json().catch(() => ({}))
  const channel = String(body.channel ?? "")
  if (!body.code || !/^\d+$/.test(channel)) return fail(400, "Missing sign-in details")

  const exchange = await fetch(`${API}/oauth2/token`, {
    method: "POST", cache: "no-store",
    body: new URLSearchParams({
      client_id: process.env.DISCORD_APP_ID || "", client_secret: process.env.DISCORD_CLIENT_SECRET || "",
      grant_type: "authorization_code", code: String(body.code),
    }),
  })
  const token: string | undefined = (await exchange.json()).access_token
  const get = (path: string) => fetch(`${API}${path}`, { cache: "no-store", headers: { Authorization: `Bearer ${token}` } })

  const meRes = await get("/users/@me")
  if (meRes.status !== 200) return fail(401, "Discord sign-in failed")
  const me = await meRes.json()
  const guildRes = await get("/users/@me/guilds")
  const guilds: string[] = guildRes.status === 200 ? (await guildRes.json()).map((g: { id: string }) => g.id) : []
  const home = process.env.ARCADE_SERVER_ID || ""
  if (body.guild !== home) return fail(403, `Opened in server ${body.guild}, but ARCADE_SERVER_ID is '${home}'`)
  if (!guilds.includes(home)) return fail(403, "Server ID matches, but Discord did not share your server list")

  const uid: string = me.id
  await withLock("names", async () => {
    await save("names", { ...(await load("names", {})), [uid]: me.global_name || me.username })
    await save("avatars", { ...(await load("avatars", {})), [uid]: me.avatar || "" })
  })
  const pending = await cmd("GET", `pending:${uid}`)
  const [slug, mode] = pending ? JSON.parse(pending) : ["", "daily"]
  await cmd("DEL", `pending:${uid}`) // so the App Launcher opens the lobby next time
  const session = await createSession({ uid, guild: home, channel, slug, mode })
  return Response.json({ session, access_token: token, game: slug, mode, reload: await load("debrief_reload", "") })
}
