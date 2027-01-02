// The debrief gate, countdown and reading progress, with release times in Sydney wall-clock time.
import crypto from "crypto"
import { parse } from "./json"
import { cmd, load } from "./redis"
import { fail, touchSession } from "./session"

// Epoch ms when the debrief unlocks, or null if it is open. A time without a zone is Sydney wall-clock time.
// It is compared with the server's clock, so changing a phone's clock gets nobody in early.
export function releaseMs(raw?: string): number | null {
  if (!raw) return null
  let iso = raw.replace(" ", "T")
  if (!iso.includes("T")) iso += "T00:00:00"
  if (/(Z|[+-]\d\d:?\d\d)$/.test(iso)) return Date.parse(iso)
  const wall = Date.parse(`${iso}Z`)
  const offset = (t: number) => {
    const local = new Intl.DateTimeFormat("sv-SE", { timeZone: "Australia/Sydney", dateStyle: "short", timeStyle: "medium" }).format(t)
    return Date.parse(`${local.replace(" ", "T")}Z`) - Math.floor(t / 1000) * 1000
  }
  return wall - offset(wall - offset(wall))
}

async function record() {
  const rec = await load<any>("debrief", {})
  if (rec.pages == null) return null
  const release = releaseMs(rec.release), now = Date.now()
  // only an "open" reply ever names this folder
  return { rec, base: rec.base ? `/debrief/${rec.base}` : "/debrief", now, release, open: release === null || now >= release }
}
const missing = () => fail(404, "Nothing here yet")
const gateOn = (rec: any) => rec.winter !== false

// Where the Activity should go next
export async function gate(body: any) {
  const key = String(body.session)
  const raw: string | null = await cmd("GET", `sess:${key}`)
  if (!raw) return fail(401, "Reopen the Activity")
  await touchSession(key) // the countdown asks every minute: keep this sign-in from expiring under it
  const r = await record()
  if (!r) return missing()
  const { rec, base, now, release, open } = r
  const s = parse(raw), uid = String(s.uid), mode = String(s.mode || "")
  const tester = !!rec.debug_ids?.includes(uid)
  const view = mode.match(/^view:(\d+)$/)?.[1] // /debrief member:
  if (view && !tester) return fail(403, "Viewing another member's debrief is for testers: add your ID to debrief.debug_user_ids, then run python -m utils.arcade.publish --release")
  const debug = (mode === "debug" || !!view) && tester
  const skips = debug && (body.go === "debrief" || !!view) // viewing a member skips the Hearthwild gate
  const teaser = { teaser: true, url: "/debrief/teaser", release, now }
  if (gateOn(rec) && !skips) {
    const done = debug || !!parse((await cmd("GET", `ws:p:${uid}`)) || "{}").done
    if (body.go !== "countdown" || !done) return Response.json({ winter: true, url: "/winter", now })
    if (!open) return Response.json(teaser)
  }
  if (!(open || debug)) return Response.json(teaser) // the countdown page, and nothing about what is behind it
  const page = rec.pages[view || uid] // no personal page: never show the server-only debrief
  if (!page) return Response.json({ url: "/debrief/no-debrief", now })
  return Response.json({ url: `${base}/u/${page}?guided${debug ? "&preview" : ""}`, now })
}

// No sign-in: for the countdown page opened in an ordinary browser. ?debug=<key> skips the wait.
// It only ever leads to the personal debrief resolver (never the server-only debrief).
export async function countdown(body: any) {
  const r = await record()
  if (!r) return missing()
  const { rec, now, release, open } = r
  const hash = (v: unknown) => crypto.createHash("sha256").update(String(v || "")).digest()
  const go = () => Response.json({ url: "/debrief", now })
  if (rec.debug_key && crypto.timingSafeEqual(hash(body.debug), hash(rec.debug_key))) return go()
  if (gateOn(rec)) return fail(403, "Open this from the Den Activity")
  return open ? go() : Response.json({ release, now })
}

const SAVE = `
local raw = redis.call('GET', KEYS[1])
local record = raw and cjson.decode(raw) or {}
local current = record[ARGV[1]] or {}
local slide = tonumber(ARGV[2])
local total = tonumber(ARGV[3])
local old_slide = tonumber(current.slide) or 0
if tonumber(current.total) ~= total then old_slide = current.completed and total or 0 end
if old_slide > slide then slide = old_slide end
if slide > total then slide = total end
local updated_at = tonumber(ARGV[4])
record[ARGV[1]] = {slide=slide, total=total, completed=(slide >= total), updated_at=updated_at}
record.updated_at = updated_at
redis.call('SET', KEYS[1], cjson.encode(record))
redis.call('SADD', KEYS[2], ARGV[5])
redis.call('SADD', KEYS[3], ARGV[6])
return slide
`

export async function saveProgress(body: any) {
  const r = await record()
  if (!r) return missing()
  // each member's page name is already secret and theirs alone, so it says who is reading
  const uid = Object.entries(r.rec.pages).find(([, page]) => page === body.page)?.[0]
  if (!uid) return fail(401, "Unknown debrief page")
  const bounds = { year: [2020, 2100], slide: [1, 1000], total: [1, 1000] } as const
  const n = { year: 0, slide: 0, total: 0 }
  for (const label of ["year", "slide", "total"] as const) {
    const text = String(body[label]), value = Number(text), [low, high] = bounds[label]
    if (!/^\d+$/.test(text) || value < low || value > high) return fail(400, `Debrief progress ${label} is invalid`)
    n[label] = value
  }
  if (n.slide > n.total) return fail(400, "Debrief progress slide exceeds the page length")
  if (body.view !== "server" && body.view !== "personal") return fail(400, "Debrief progress view is invalid")
  await cmd("EVAL", SAVE, 3, `debrief:p:${n.year}:${uid}`, `debrief:members:${n.year}`, "debrief:years",
    body.view, n.slide, n.total, Math.floor(Date.now() / 1000), uid, n.year)
  return Response.json({ ok: true })
}
