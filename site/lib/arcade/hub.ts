// The lobby, leaderboards, sharing and past days, ported from Arcade.hub in cogs/arcade.py.
import { big, digits, parse, stringify } from "./json"
import { cmd, load, save, withLock } from "./redis"
import { fail, GAMES } from "./session"
import { space, streak, today } from "./words"

const PARTY = ["shoals", "anchor", "ladder", "echo", "fathom"], DAILY_ONLY = ["echo", "fathom"]
type Days = Record<string, Record<string, any>>
const total = (r: any): number => r.scores.reduce((a: number, b: number) => a + b, 0)
const step = (day: string, n: number) => new Date(Date.parse(`${day}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10)
const game = async (slug: string, guild: string) => space(await load<any>(slug, {}), guild)
const order = (x: Record<string, any>) => Object.entries(x).sort((a, b) => b[1] - a[1])

// (user, points, wins). Each game each day: one point, plus one per player beaten.
function standings(all: any[], days: string[] | null) {
  const points: Record<string, number> = {}, wins: Record<string, number> = {}
  for (const g of all)
    for (const d of days ?? Object.keys(g.days)) {
      const scores = Object.entries(g.days[d] ?? {}).filter(([, r]: any) => r.done).map(([u, r]) => [u, total(r)] as const)
      const top = Math.max(...scores.map(([, v]) => v))
      for (const [u, v] of scores) {
        points[u] = (points[u] || 0) + 1 + scores.filter(([, x]) => x < v).length
        wins[u] = (wins[u] || 0) + (v === top && scores.length > 1 ? 1 : 0)
      }
    }
  return Object.keys(points).map((u) => [u, points[u], wins[u]] as const).sort((a, b) => b[1] - a[1] || b[2] - a[2])
}

// Days in a row on which anyone finished this game's daily
function serverStreak(days: Days) {
  const played = (d: string) => Object.values(days[d] ?? {}).some((r) => r.done)
  let d = today(), n = 0
  if (!played(d)) d = step(d, -1)
  while (played(d)) { n++; d = step(d, -1) }
  return n
}

// The last 14 days that had a puzzle this player never finished
async function pastDays(slug: string, g: any, uid: string) {
  if (slug === "echo") return [] // scored against other players, so no replays
  const sets = await load<Record<string, unknown>>(`${slug}.sets`, {})
  const key = (d: string) => (slug === "words" ? d : PARTY.includes(slug) ? `day:${d}` : `daily:${d}`)
  return Array.from({ length: 14 }, (_, i) => step(today(), -i - 1))
    .filter((d) => key(d) in sets && !g.days[d]?.[uid]?.done && !g.archive?.[d]?.[uid]?.done)
}

async function run(action: string, s: any, body: any): Promise<unknown> {
  const uid: string = s.uid, guild = digits(s.guild), day = today()
  if (action === "lobby") {
    const names = await load<any>("names", {}), avatars = await load<any>("avatars", {})
    const games = await Promise.all(GAMES.map(async (slug) => {
      const g = await game(slug, guild)
      return { slug, played: !!g.days[day]?.[uid]?.done, streak: streak(g, uid), dailyOnly: DAILY_ONLY.includes(slug),
        server: serverStreak(g.days), archive: slug !== "echo",
        who: Object.entries<any>(g.days[day] ?? {}).filter(([, x]) => x.done)
          .map(([u]) => ({ name: names[u] ?? "Player", avatar: avatars[u] ? `${u}/${avatars[u]}` : "" })) }
    }))
    return { games }
  }
  if (action === "open") {
    const slug = String(body.slug)
    if (!GAMES.includes(slug)) return fail(404, "That game isn't installed")
    for (const k of Object.keys(s)) if (!["uid", "guild", "channel"].includes(k)) delete s[k]
    Object.assign(s, { slug, mode: body.mode === "solo" && !DAILY_ONLY.includes(slug) ? "solo" : "daily" })
    if (body.day) {
      if (!(await pastDays(slug, await game(slug, guild), uid)).includes(body.day)) return fail(404, "That day isn't available")
      Object.assign(s, { mode: "daily", day: body.day, archive: true })
    }
    return {}
  }
  const names = await load<any>("names", {})
  const ranked = (rows: (readonly [string, unknown])[]) =>
    rows.length ? rows.slice(0, 10).map(([u, v], i) => `${i + 1}. ${names[u] ?? "Player"}: ${v}`) : ["No results yet."]
  if (action === "champions") {
    const all = await Promise.all(GAMES.map((slug) => game(slug, guild)))
    const monday = step(day, -((new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7))
    const line = (rows: ReturnType<typeof standings>) => ranked(rows.map(([u, p, w]) => [u, `${p} pts, ${w} wins`] as const))
    const best: Record<string, number> = {}
    for (const g of all)
      for (const u of new Set(Object.values<any>(g.days).flatMap((runs) => Object.keys(runs))))
        best[u] = Math.max(best[u] ?? 0, streak(g, u))
    return { sections: [
      ["This week", line(standings(all, Array.from({ length: 7 }, (_, i) => step(monday, i))))],
      ["All time", line(standings(all, null))],
      ["Longest streaks now", ranked(order(best).filter(([, n]) => n).map(([u, n]) => [u, `${n} days`] as const))],
    ] }
  }
  if (!s.slug) return fail(409, "Open a game first")
  const g = await game(s.slug, guild)
  if (action === "archive") return { days: await pastDays(s.slug, g, uid) }
  if (action === "share") {
    if (!g.days[day]?.[uid]?.done) return { message: "Finish today’s game first." }
    return withLock("shared", async () => {
      const key = `${guild}:${s.slug}:${uid}`, sent = await load<any>("shared", {})
      if (sent[key] === day) return { message: "You already shared this one today." }
      sent[key] = day
      await save("shared", sent)
      await cmd("RPUSH", "queue", stringify({ kind: "share", uid, day, slug: s.slug, guild: big(guild), channel: big(digits(s.channel)) }))
      return { message: "Shared! It will appear in chat within a minute." }
    })
  }
  // board
  const totals: Record<string, number> = {}, mine: Record<string, number> = {}, now: Record<string, number> = {}
  for (const [d, runs] of Object.entries<any>(g.days))
    for (const [u, r] of Object.entries<any>(runs)) {
      if (!r.done) continue
      totals[u] = (totals[u] || 0) + total(r)
      if (u === uid) mine[d] = total(r)
      if (d === day) now[u] = total(r)
    }
  let best = 0, length = 0, last = ""
  for (const d of Object.keys(mine).sort()) {
    length = last && step(last, 1) === d ? length + 1 : 1
    best = Math.max(best, length)
    last = d
  }
  const scores = Object.values(mine)
  const you = [`Played: ${scores.length}`, `Best score: ${Math.max(0, ...scores)}`,
    `Average: ${scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) : 0}`,
    `Streak: ${streak(g, uid)}`, `Longest run of days played: ${best}`]
  return { sections: [["Your stats", you], ["Today", ranked(order(now))], ["All time points", ranked(order(totals))]] }
}

export const hubRoute = (action: string) => async (req: Request) => {
  const body = await req.json().catch(() => ({}))
  const key = `sess:${String(body.session)}`
  const raw: string | null = await cmd("GET", key)
  if (!raw) return fail(401, "Reopen the Activity")
  const s = parse(raw)
  const out = await run(action, s, body)
  if (out instanceof Response) return out
  await cmd("SET", key, stringify(s), "EX", 86400)
  return Response.json(out)
}
