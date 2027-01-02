// The word game, ported from utils/arcade/wordgame.py. Same Redis records, so progress carries over.
import { load, save } from "./redis"

const SRC = "https://raw.githubusercontent.com/harshnative/words-dataset/HEAD/wordsFreq.json"
const BAD = /vulgar|offensive|slur|slang|plural of|surname|given name/i
type Run = { word: string; guesses: string[]; scores: number[]; done: boolean; won: boolean; grid?: string }
let cached: Record<string, string[]> | null = null

export async function lists() {
  if (cached) return cached
  let d = await load<Record<string, string[]> | null>("wordlist", null)
  if (!d) {
    const raw: Record<string, number> = await (await fetch(SRC, { cache: "no-store" })).json()
    d = Object.fromEntries([3, 4, 5, 6, 7, 8].map((n) => [String(n), Object.keys(raw)
      .filter((w) => w.length === n && /^[a-z]+$/.test(w)).sort((a, b) => raw[b] - raw[a]).slice(0, 15000)]))
    await save("wordlist", d)
  }
  return (cached = d!)
}

// "" means no such word; null means the dictionary couldn't say
async function define(word: string): Promise<string | null> {
  try {
    const r = await fetch(`https://api.dictionaryapi.dev/api/v2/entries/en/${word}`, { cache: "no-store", signal: AbortSignal.timeout(4000) })
    if (r.status === 404) return ""
    if (!r.ok) return null
    const m = (await r.json())[0].meanings[0]
    return `(${m.partOfSpeech}) ${m.definitions[0].definition}`
  } catch { return null }
}

async function pick(words: Record<string, string[]>, n: number, half: number, exclude: Set<string>) {
  const short = new Set(words[String(n - 1)] || [])
  const pool = words[String(n)].slice(0, n === 3 ? 600 : 2500)
    .filter((_, i) => i % 2 === half) // keeps daily and solo answers apart
    .filter((w) => !exclude.has(w) && !(w.endsWith("s") && short.has(w.slice(0, -1))))
  for (let i = 0; i < 30 && pool.length; i++) {
    const [w] = pool.splice(Math.floor(Math.random() * pool.length), 1)
    if (i < 6) {
      const d = await define(w)
      if (d === "" || (d && BAD.test(d))) continue
    }
    return w
  }
  throw new Error("No new word found")
}

export function marks(guess: string, word: string) {
  const left = [...word].filter((w, i) => guess[i] !== w)
  return [...guess].map((g, i) => {
    if (g === word[i]) return "g"
    const at = left.indexOf(g)
    if (at < 0) return "x"
    left.splice(at, 1)
    return "y"
  }).join("")
}

export const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: process.env.GAME_TZ || "UTC" }).format(new Date())
export const space = (h: any, guild: string) => (h[guild] ??= { days: {}, solo: {}, used: [], msg: {} })

export function streak(g: any, uid: string) {
  const d = new Date(`${today()}T00:00:00Z`)
  const back = () => d.setUTCDate(d.getUTCDate() - 1)
  const won = () => { const r = g.days[d.toISOString().slice(0, 10)]?.[uid] || {}; return r.won ?? r.done }
  let n = 0
  if (!won()) back()
  while (won()) { n++; back() }
  return n
}

// s is the session; the caller holds lock:words and saves the session afterwards
export async function playWords(s: any, guild: string, action: string, body: any) {
  const words = await lists(), uid: string = s.uid, daily = s.mode !== "solo"
  const n = daily ? 5 : Math.max(3, Math.min(8, Math.trunc(Number(body.length)) || 5))
  let word = "", day = ""
  if (daily) {
    day = today(); s.day = day
    const sets = await load<Record<string, string>>("words.sets", {})
    if (!sets[day]) {
      sets[day] = await pick(words, 5, 0, new Set(Object.values(sets)))
      await save("words.sets", sets)
    }
    word = sets[day]
  }
  const h = await load<any>("words", {})
  const g = space(h, guild)
  const days = s.archive ? (g.archive ??= {}) : g.days // past dailies are kept apart, so they never rank
  const runs: any = daily ? (days[day] ??= {}) : (g.solo[uid] ??= [])
  let r: Run | undefined = daily ? runs[uid] : runs.find((x: Run) => !x.done && x.word.length === n)
  if (!r) {
    word ||= await pick(words, n, 1, new Set(runs.map((x: Run) => x.word)))
    r = { word, guesses: [], scores: [], done: false, won: false }
    if (daily) runs[uid] = r
    else runs.push(r)
  }
  const was = r.done
  const out: Record<string, unknown> = {}
  if (action === "guess" && !was) {
    const guess = String(body.guess ?? "").toLowerCase()
    if (guess.length !== r.word.length || (!words[String(n)].includes(guess) && guess !== r.word)) out.error = "Not in the word list"
    else {
      r.guesses.push(guess)
      const used = r.guesses.length
      r.won = guess === r.word
      r.done = r.won || used >= 6
      if (r.done) {
        const square: Record<string, string> = { g: "🟩", y: "🟨", x: "⬛" }
        const rows = r.guesses.map((x) => [...marks(x, r!.word)].map((m) => square[m]).join("")).join(" ")
        r.scores = [r.won ? 7 - used : 0]
        r.grid = `${r.won ? used : "X"}/6 ${rows}`
      }
    }
  }
  await save("words", h)
  Object.assign(out, { guesses: r.guesses.map((x) => [x, marks(x, r!.word)]), length: r.word.length, done: r.done, won: r.won, mode: daily ? "daily" : "solo" })
  if (r.done) Object.assign(out, { answer: r.word, definition: await define(r.word) })
  const main = h[guild]
  out.streak = streak(main, uid)
  return { out, finished: daily && r.done && !was }
}
