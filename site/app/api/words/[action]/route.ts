import { getWikiUser } from "@/lib/wiki-auth"
import { big, digits, parse, stringify } from "@/lib/arcade/json"
import { cmd, withLock } from "@/lib/arcade/redis"
import { createSession, fail, homeGuild } from "@/lib/arcade/session"
import { playWords } from "@/lib/arcade/words"

export const maxDuration = 30

export async function POST(req: Request, { params }: { params: Promise<{ action: string }> }) {
  const { action } = await params
  if (action !== "state" && action !== "guess") return fail(404, "Not found")
  const body = await req.json().catch(() => ({}))
  let key = String(body.session)
  let raw: string | null = await cmd("GET", `sess:${key}`)
  if (!raw) {
    // a signed-in website visitor whose session lapsed gets a new one
    const user = await getWikiUser()
    if (!user?.guildMember || body.slug !== "words") return fail(401, "Reopen the Activity")
    key = await createSession({ uid: String(user.id), guild: homeGuild(), channel: "0", slug: "words", mode: "web" })
    raw = await cmd("GET", `sess:${key}`)
  }
  const s = parse(raw!)
  if (s.slug !== "words") return fail(409, "Open the word game again")

  return withLock("words", async () => {
    const { out, finished } = await playWords(s, digits(s.guild), action, body)
    await cmd("SET", `sess:${key}`, stringify(s), "EX", 86400)
    // the bot posts the day's scores; past days are never posted
    if (finished && !s.archive)
      await cmd("RPUSH", "queue", stringify({ guild: big(digits(s.guild)), channel: big(digits(s.channel)), day: s.day, slug: "words" }))
    return Response.json(out)
  })
}
