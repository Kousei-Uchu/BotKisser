// Moves for the games that run on TypeScript. Everything else under /api still goes to Python.
import { getWikiUser } from "@/lib/wiki-auth"
import { big, digits, parse, stringify } from "@/lib/arcade/json"
import { cmd, withLock } from "@/lib/arcade/redis"
import { createSession, fail, homeGuild } from "@/lib/arcade/session"
import { playDeepdive, prepare } from "@/lib/arcade/deepdive"
import { PARTY, playParty } from "@/lib/arcade/party"
import { playWords } from "@/lib/arcade/words"

export const maxDuration = 60 // making a new puzzle can mean waiting on the model
const ported = (slug: string) => slug === "words" || slug === "deepdive" || PARTY.includes(slug)

export async function POST(req: Request, { params }: { params: Promise<{ action: string }> }) {
  const arrived = Date.now() / 1000
  const { action } = await params
  if (!["state", "guess", "next", "move", "answer"].includes(action)) return fail(404, "Not found")
  const body = await req.json().catch(() => ({}))
  let key = String(body.session)
  let raw: string | null = await cmd("GET", `sess:${key}`)
  if (!raw) {
    // a signed-in website visitor whose session lapsed gets a new one
    const user = await getWikiUser(), slug = String(body.slug)
    if (!user?.guildMember || !ported(slug)) return fail(401, "Reopen the Activity")
    key = await createSession({ uid: String(user.id), guild: homeGuild(), channel: "0", slug, mode: "web" })
    raw = await cmd("GET", `sess:${key}`)
  }
  const s = parse(raw!)
  const slug: string = s.slug
  if (!ported(slug)) return fail(409, "Open the game again")

  try {
    const ruling = slug === "deepdive" && action === "answer" ? await prepare(s, body) : null
    return await withLock(slug, async () => {
      const guild = digits(s.guild)
      const { out, finished } = slug === "words" ? await playWords(s, guild, action, body)
        : slug === "deepdive" ? await playDeepdive(s, guild, action, body, arrived, ruling)
        : await playParty(slug, s, guild, action, body)
      await cmd("SET", `sess:${key}`, stringify(s), "EX", 86400)
      // the bot posts the day's scores; past days are never posted
      if (finished && !s.archive)
        await cmd("RPUSH", "queue", stringify({ guild: big(digits(s.guild)), channel: big(digits(s.channel)), day: s.day, slug }))
      return Response.json(out)
    })
  } catch (e) {
    console.error(slug, "failed:", e)
    return fail(500, e instanceof Error ? e.message : "Something went wrong")
  }
}
