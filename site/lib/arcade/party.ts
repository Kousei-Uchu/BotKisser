// Shoals, Anchor, Ladder, Echo and Fathom, ported from utils/arcade/party.py. All answers stay on the server.
import { load, save } from "./redis"
import { lists, space, today } from "./words"

export const PARTY = ["shoals", "anchor", "ladder", "echo", "fathom"]
const DAILY_ONLY = ["echo", "fathom"]
// Saved puzzles refer to these by position, so only ever add to the end
const ECHO = "a pizza topping|a zoo animal|a board game|something in a fridge|a superpower|a holiday destination|a fruit|a musical instrument|a reason to be late|a breakfast food|a colour for a car|a school subject|something cold|a pet name|a sport|a movie snack|an ice cream flavour|something you lose often|a job from childhood dreams|a thing at the beach".split("|").map((x) => `Name ${x}`)
const FACTS: [string, number][] = [["Height of Mount Everest in metres", 8849], ["Bones in an adult human", 206], ["Keys on a standard piano", 88],
  ["UN member states", 193], ["Height of the Burj Khalifa in metres", 828], ["Elements on the periodic table", 118],
  ["Speed of light in km per second", 299792], ["Average distance to the Moon in km", 384400], ["Earth’s equator in km", 40075],
  ["A marathon in metres", 42195], ["Cards in a tarot deck", 78], ["Squares on a chessboard", 64], ["Minutes in a week", 10080],
  ["Height of Mount Fuji in metres", 3776], ["Height of Kilimanjaro in metres", 5895], ["Height of K2 in metres", 8611],
  ["Boiling point of water in Fahrenheit", 212], ["Teeth in a full adult set", 32], ["Dots on a six-sided die", 21], ["Pips in a double-six domino set", 168]]

const norm = (s: string) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase()
  .replace(/['’.]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim()
const choice = <T,>(a: T[]) => a[Math.floor(Math.random() * a.length)]
const shuffle = <T,>(a: T[]) => { const c = [...a]; for (let i = c.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [c[i], c[j]] = [c[j], c[i]] } return c }
const near = (a: string, b: string) => a.length === b.length && [...a].filter((x, i) => x !== b[i]).length === 1

async function llm(system: string, user: string, strict = true): Promise<any> {
  const res = await fetch("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", {
    method: "POST", cache: "no-store", signal: AbortSignal.timeout(45_000),
    headers: { Authorization: `Bearer ${process.env.GEMINI_API_KEY}`, "Content-Type": "application/json" },
    body: JSON.stringify({ model: process.env.GEMINI_MODEL || "gemini-2.5-flash",
      messages: [{ role: "system", content: system }, { role: "user", content: user }],
      ...(strict && { response_format: { type: "json_object" } }) }),
  })
  if (res.status === 400 && strict) return llm(system, user, false)
  if (!res.ok) throw new Error(`Model ${res.status}`)
  const text: string = (await res.json()).choices[0].message.content
  return JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1))
}

// A new Echo prompt or Fathom question, once the built-in ones are used up
async function invent(slug: string, old: any[]) {
  const echo = slug === "echo"
  const seen = new Set((echo ? [...ECHO, ...old.map((p) => p.prompt)] : [...FACTS.map((f) => f[0]), ...old.map((p) => p.q)]).filter(Boolean).map(norm))
  const ask = echo
    ? 'Write a party-game prompt starting "Name " with many possible short answers, no full stop. JSON only: {"prompt":"..."}'
    : 'Write a number-guessing trivia question with one settled whole-number answer that never changes over time. State the unit, no question mark. JSON only: {"q":"...","a":123}'
  for (let i = 0; i < 3; i++) {
    const v = await llm(ask, `Do not repeat: ${JSON.stringify([...seen].sort().slice(-200))}`)
    if (echo) {
      const prompt = String(v.prompt || "").replace(/^[ .]+|[ .]+$/g, "")
      if (prompt.startsWith("Name ") && !seen.has(norm(prompt))) return { prompt }
    } else {
      const q = String(v.q || "").replace(/^[ ?.]+|[ ?.]+$/g, ""), a = v.a
      if (q && Number.isInteger(a) && a > 0 && !seen.has(norm(q))) {
        const check = await llm('Answer with a whole number. JSON only: {"a":123}', q) // second opinion
        if (Number.isInteger(check.a) && Math.abs(check.a - a) <= a * 0.01) return { q, a }
      }
    }
  }
  throw new Error("Couldn’t write a new question. Try again.")
}

async function make(slug: string) {
  const old: any[] = Object.values(await load(`${slug}.sets`, {}))
  if (DAILY_ONLY.includes(slug)) {
    const used = new Set(old.map((p) => p.i))
    const fresh = (slug === "echo" ? ECHO : FACTS).map((_, i) => i).filter((i) => !used.has(i))
    return fresh.length ? { i: choice(fresh) } : invent(slug, old)
  }
  if (slug === "shoals") {
    const themes = JSON.stringify(old.slice(-100).flatMap((p) => p.groups.map((g: any) => g.name)))
    for (let i = 0; i < 3; i++) {
      const v = await llm("Make a Connections-style word-grouping puzzle: four groups of four, 16 different single words. Each group has a specific rule that can be stated in a few words, not a vague theme. Every word fits exactly one group: avoid words with several common meanings, plurals mixed with singulars, and proper nouns. Make one group easy, one medium and two harder. " +
        'JSON only: {"groups":[{"name":"...","words":["a","b","c","d"]}]}', `Do not reuse these themes: ${themes}`)
      const groups = v.groups.map((g: any) => ({ name: g.name, words: g.words.map((w: string) => w.toUpperCase()) }))
      const tiles: string[] = groups.flatMap((g: any) => g.words)
      if (groups.length === 4 && groups.every((g: any) => g.words.length === 4) && new Set(tiles).size === 16)
        return { groups, tiles: shuffle(tiles) }
    }
    throw new Error("Puzzle generation failed. Try again.")
  }
  const words = await lists()
  if (slug === "ladder") {
    const common = new Set(words["4"].slice(0, 1500)), used = new Set(old.map((p) => p.start))
    for (const start of shuffle([...common].filter((w) => !used.has(w))).slice(0, 200)) {
      let front = [start]
      const seen = new Set(front)
      for (let par = 1; par <= 5; par++) {
        front = [...common].filter((w) => !seen.has(w) && front.some((f) => near(w, f)))
        front.forEach((w) => seen.add(w))
        if (par >= 4 && front.length) return { start, goal: choice(front), par }
      }
    }
    throw new Error("Couldn’t build a ladder")
  }
  const bases = new Set(old.map((p) => p.base))
  const base = choice(words["7"].slice(0, 3000).filter((w) => !bases.has(w)))
  return { base, anchor: choice([...base]), letters: shuffle([...base]).join("") }
}

// s is the session; the caller holds lock:<slug> and saves the session afterwards
export async function playParty(slug: string, s: any, guild: string, action: string, body: any) {
  if (DAILY_ONLY.includes(slug)) s.mode = "daily"
  const daily = s.mode === "daily", uid: string = s.uid, day: string = (s.day ??= today())
  const words = slug === "anchor" || slug === "ladder" ? await lists() : null
  const h = await load<any>(slug, {})
  const g = space(h, guild)
  const runs: any = daily ? ((s.archive ? (g.archive ??= {}) : g.days)[day] ??= {}) : (g.solo[uid] ??= [])
  let r: any = daily ? runs[uid] : runs[runs.length - 1]
  if (r && !daily && r.done && body.fresh) r = undefined
  const key: string = r ? r.key : daily ? `day:${day}` : `solo:${runs.length}`
  const sets = await load<any>(`${slug}.sets`, {})
  if (!(key in sets)) {
    sets[key] = await make(slug)
    await save(`${slug}.sets`, sets)
  }
  const p = sets[key]
  if (!r) {
    r = { key, scores: [], done: false, moves: [], start: Date.now() / 1000, bad: 0 }
    if (daily) runs[uid] = r
    else runs.push(r)
  }
  const was = r.done, v = String(body.value ?? "").slice(0, 80).trim()
  const move = action === "move" && !was && v !== ""
  const out: any = { input: true, log: [] }
  const end = (score: number, grid: string) => Object.assign(r, { done: true, scores: [score], grid })

  if (slug === "shoals") {
    const left = () => p.groups.filter((x: any) => !r.moves.includes(x.name))
    if (move) {
      const chosen = new Set(v.split("|"))
      const shared = (x: any) => x.words.filter((w: string) => chosen.has(w)).length
      const hit = chosen.size === 4 && left().find((x: any) => shared(x) === 4)
      if (hit) r.moves.push(hit.name)
      else if (chosen.size === 4 && [...chosen].every((w) => p.tiles.includes(w))) {
        r.bad++
        out.error = left().some((x: any) => shared(x) === 3) ? "One away" : "Not a shoal"
      }
      const n = r.moves.length
      if (n === 4 || r.bad >= 4) end(n + (n === 4 ? 4 - r.bad : 0), "🟩".repeat(n) + "⬛".repeat(4 - n))
    }
    const got = p.groups.filter((x: any) => r.moves.includes(x.name)), found = got.flatMap((x: any) => x.words)
    Object.assign(out, { title: "Shoals", text: `Pick four that belong together. Mistakes left: ${4 - r.bad}`, input: false,
      chips: r.done ? [] : p.tiles.filter((w: string) => !found.includes(w)), pick: 4,
      log: (r.done ? p.groups : got).map((x: any) => `${x.name}: ${x.words.join(", ")}`) })
  } else if (slug === "anchor") {
    const remain = r.start + 90 - Date.now() / 1000
    if (!was && remain <= 0) end(r.moves.reduce((n: number, w: string) => n + w.length - 2, 0), `${r.moves.length} words`)
    else if (move) {
      const w = v.toLowerCase(), pool = [...p.base]
      const fits = [...w].every((c) => { const i = pool.indexOf(c); if (i >= 0) pool.splice(i, 1); return i >= 0 })
      if (w.length >= 3 && w.length <= 7 && w.includes(p.anchor) && fits && words![String(w.length)].includes(w) && !r.moves.includes(w)) r.moves.push(w)
      else out.error = "Not allowed, or already found"
    }
    Object.assign(out, { title: "Anchor", text: `Use ${p.anchor.toUpperCase()} in every word, three letters or more.`,
      chips: [...p.letters.toUpperCase()], log: [...r.moves].reverse(), left: Math.max(0, remain) })
  } else if (slug === "ladder") {
    let last: string = r.moves.at(-1) ?? p.start
    if (move) {
      const w = v.toLowerCase()
      if (w === "give up") end(0, "gave up")
      else if (near(last, w) && words!["4"].slice(0, 8000).includes(w)) {
        r.moves.push(w)
        if (w === p.goal) end(Math.max(1, 20 - 2 * Math.max(0, r.moves.length - p.par)), `${r.moves.length} steps`)
      } else out.error = "Change exactly one letter to make a word"
    }
    Object.assign(out, { title: "Pressure Ladder", text: `${p.start.toUpperCase()} to ${p.goal.toUpperCase()}, one letter at a time. Par ${p.par}.`,
      log: [p.start, ...r.moves] })
  } else if (slug === "echo") {
    if (move && norm(v)) {
      Object.assign(r, { moves: [norm(v)], done: true, grid: "🔊" })
      const done: any[] = Object.values(runs).filter((x: any) => x.done)
      for (const x of done) x.scores = [done.filter((y) => y.moves[0] === x.moves[0]).length - 1]
    }
    Object.assign(out, { title: "Echo", text: `${p.prompt || ECHO[p.i]}. Score a point for each player who says the same.`,
      log: r.done ? [`You said ${r.moves[0]}. Matches so far: ${r.scores[0]}`] : [] })
  } else {
    const [question, answer] = "q" in p ? [p.q, p.a] : FACTS[p.i]
    if (move) {
      const guess = Number(v.replace(/,/g, ""))
      if (Number.isFinite(guess)) {
        const score = Math.round(100 * Math.max(0, 1 - Math.abs(guess - answer) / answer))
        r.moves = [v]
        end(score, `${score}%`)
      } else out.error = "Type a number"
    }
    Object.assign(out, { title: "Fathom", text: `${question}?`,
      log: r.done ? [`You said ${r.moves[0]}. The answer is ${answer.toLocaleString("en-US")}.`] : [] })
  }
  await save(slug, h)
  Object.assign(out, { done: r.done, score: r.scores.reduce((a: number, b: number) => a + b, 0), mode: s.mode })
  return { out, finished: daily && r.done && !was }
}
