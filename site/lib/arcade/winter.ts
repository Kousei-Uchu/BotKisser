// Winter Signal's server rules, ported from utils/arcade/winter.py. Answers and story text stay in Redis.
import { cmd, load } from "./redis"
import { fail } from "./session"

const COUNT = 12, DEFAULT_START = "2026-12-13", DEMO_TTL = 6 * 60 * 60
type Progress = { lit: number[]; met: boolean; done: boolean; hint_order: Record<string, number[]> }
type Content = { puzzles: { answer: string; alt?: string[]; memory: unknown }[]; letter: unknown; farewell?: unknown[] }

const key = (uid: string, demo: boolean) => `ws:${demo ? "d" : "p"}:${uid}`
const lantern = (n: unknown) => { const x = Math.trunc(Number(n)); return x >= 1 && x <= COUNT ? x : null }
const normalize = (t: unknown) => String(t).normalize("NFD").toUpperCase().replace(/[^A-Z0-9]/g, "")
const sydneyDate = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Australia/Sydney" }).format(new Date())
const day = (rec: any) => {
  const days = (Date.parse(sydneyDate()) - Date.parse(rec.winter_start || DEFAULT_START)) / 86_400_000
  return Math.max(1, Math.min(COUNT, days + 1))
}

async function content() {
  const c = await load<Content | null>("winter", null)
  return c ?? null
}

async function progress(uid: string, demo: boolean): Promise<Progress> {
  const r = JSON.parse((await cmd("GET", key(uid, demo))) || "{}")
  const lit = [...new Set<number>((r.lit ?? []).map(lantern).filter(Boolean))].sort((a, b) => a - b)
  const order = r.hint_order && typeof r.hint_order === "object" && !Array.isArray(r.hint_order) ? r.hint_order : {}
  return { lit, met: !!r.met, done: !!r.done, hint_order: order }
}
const keep = (uid: string, demo: boolean, p: Progress) =>
  cmd("SET", key(uid, demo), JSON.stringify(p), ...(demo ? ["EX", DEMO_TTL] : []))

const rewards = (c: Content, lit: number[]) => ({
  memos: Object.fromEntries(lit.map((n) => [String(n), c.puzzles[n - 1].memory])),
  ...(lit.length === COUNT && { letter: c.letter }),
})

// Has this member reached the end of their debrief? With no personal page, the server story counts.
async function debriefFinished(uid: string, rec: any) {
  const hasPage = !!rec.pages?.[uid]
  for (const year of (await cmd("SMEMBERS", "debrief:years")) || []) {
    let stored: any
    try { stored = JSON.parse((await cmd("GET", `debrief:p:${year}:${uid}`)) || "{}") } catch { continue }
    if (stored.personal?.completed || (!hasPage && stored.server?.completed)) return true
  }
  return false
}

async function tree() {
  const rows: string[] = (await cmd("LRANGE", "ws:tree", 0, 149)) || []
  return rows.flatMap((raw) => {
    try { const o = JSON.parse(raw); return [{ u: Number(o.u), v: Number(o.v), c: Number(o.c) }] } catch { return [] }
  })
}

async function state(c: Content, rec: any, uid: string, demo: boolean) {
  const p = await progress(uid, demo)
  const farewell = (demo || (await debriefFinished(uid, rec))) && c.farewell?.length ? { farewell: c.farewell } : {}
  return { day: demo ? COUNT : day(rec), start: rec.winter_start || DEFAULT_START, demo, lit: p.lit, met: p.met, done: p.done,
    orn: await tree(), ...rewards(c, p.lit), ...farewell }
}

// Checks one game action and returns only what is safe for the browser
export async function winter(action: string, body: any, rec: any, uid: string, demo: boolean): Promise<object | Response> {
  if (action === "tree") return { orn: await tree() }
  if (action === "orn") {
    const u = Number(body.u ?? NaN), v = Number(body.v ?? NaN), c = Math.trunc(Number(body.c ?? NaN))
    if (![u, v, c].every(Number.isFinite)) return fail(400, "Bad ornament")
    if (!(await cmd("SET", `ws:orn:${uid}`, 1, "NX", "EX", 1))) return { ok: false }
    await cmd("LPUSH", "ws:tree", JSON.stringify({ u: Math.max(-1, Math.min(1, u)), v: Math.max(0.05, Math.min(1, v)), c: ((c % 6) + 6) % 6 }))
    await cmd("LTRIM", "ws:tree", 0, 149)
    return { ok: true }
  }
  if (!["state", "merge", "met", "solve", "hint", "finish"].includes(action)) return fail(404, "Not found")
  const p = await progress(uid, demo)
  if (action === "met") {
    await keep(uid, demo, { ...p, met: true })
    return { ok: true }
  }
  if (action === "finish") {
    if (p.lit.length < COUNT) return fail(403, "Not every lantern is lit")
    if (!p.done) await keep(uid, demo, { ...p, done: true })
    return { ok: true }
  }
  const c = await content()
  if (!c) return fail(404, "Hearthwild has not been published yet")
  if (action === "state") return state(c, rec, uid, demo)
  if (action === "merge") {
    const extra = (Array.isArray(body.lit) ? body.lit : []).map(lantern).filter(Boolean) as number[]
    p.lit = [...new Set([...p.lit, ...extra])].sort((a, b) => a - b)
    p.met ||= !!body.met
    p.done ||= !!body.done && p.lit.length >= COUNT
    await keep(uid, demo, p)
    return { ok: true, ...(await state(c, rec, uid, demo)) }
  }
  const n = lantern(body.n)
  if (!n) return fail(400, "Bad lantern")
  if (n > (demo ? COUNT : day(rec))) return fail(403, "This lantern is still asleep")
  const puzzle = c.puzzles[n - 1]
  if (action === "hint") {
    const answer = puzzle.answer, visible = Math.max(1, Math.min(Math.trunc(Number(body.h)) || 1, answer.length - 1))
    let order = p.hint_order[n]
    if (!Array.isArray(order) || order.length !== answer.length || !order.every((_, i) => order.includes(i))) {
      order = [...answer].map((_, i) => i)
      for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]] }
      p.hint_order[n] = order
      await keep(uid, demo, p)
    }
    const shown = new Set(order.slice(0, visible))
    return { text: `${answer.length} letters:  ${[...answer].map((l, i) => (shown.has(i) ? l : "_")).join(" ")}` }
  }
  const guess = normalize(body.answer ?? "")
  if (!guess || ![puzzle.answer, ...(puzzle.alt ?? [])].map(normalize).includes(guess)) return { ok: false }
  if (!p.lit.includes(n)) {
    p.lit = [...p.lit, n].sort((a, b) => a - b)
    await keep(uid, demo, p)
  }
  return { ok: true, lit: p.lit, memory: puzzle.memory, ...rewards(c, p.lit) }
}
