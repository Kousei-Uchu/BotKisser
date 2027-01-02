// The music panel's actions, ported from utils/arcade/music.py. The panel only writes to Redis;
// the bot (cogs/music.py) does the playing, so key names and item shapes must match the Python.
import crypto from "crypto"
import { big, digits, parse, stringify } from "./json"
import { cmd, withLock } from "./redis"
import { spotifyTracks } from "./spotify"

const QUEUE = "music:queue", NOW = "music:now", STATE = "music:state", PAUSE = "music:pause"
const SKIP = "music:skip", ERROR = "music:error", BACK = "music:back", WAKE = "music:wake"
const LIMIT = 200, REPEAT = ["off", "all", "one"]
const ALLOWED = ["youtube.com", "youtu.be", "open.spotify.com", "soundcloud.com", "bandcamp.com"]
const ART = ["ytimg.com", "ggpht.com", "googleusercontent.com", "scdn.co", "spotifycdn.com", "mzstatic.com", "sndcdn.com", "bcbits.com"]
const UA = { "User-Agent": "Mozilla/5.0" }
type Item = Record<string, any>

const decode = (raw: string | null): Item | null => {
  try { return raw ? parse(raw) : null } catch { return null }
}
const now = async () => decode(await cmd("GET", NOW))
const onHost = (host: string, list: string[]) => list.some((h) => host === h || host.endsWith(`.${h}`))
const locked = <T>(run: () => Promise<T>) => withLock("music", run)

const getState = async (): Promise<Item> => ({ repeat: "off", shuffle: false, ...decode(await cmd("GET", STATE)) })
async function setState(patch: Item) {
  await cmd("SET", STATE, stringify({ ...(await getState()), ...patch, updated_at: Math.floor(Date.now() / 1000) }))
}

const queue = async () => ((await cmd("LRANGE", QUEUE, 0, LIMIT - 1)) as string[] | null ?? []).flatMap((raw) => decode(raw) ?? [])
const room = async () => LIMIT - Number((await cmd("LLEN", QUEUE)) || 0)
const push = async (items: Item[]) => { if (items.length) await cmd("RPUSH", QUEUE, ...items.map(stringify)) }

function shuffled<T>(items: T[]) {
  const out = [...items]
  for (let i = out.length - 1; i > 0; i--) {
    const j = crypto.randomInt(i + 1)
    ;[out[i], out[j]] = [out[j], out[i]]
  }
  return out
}

// Turning shuffle off restores the order the songs were added
async function setShuffle(on: boolean) {
  await locked(async () => {
    let items = await queue()
    const order = (i: Item) => BigInt(digits(i.order ?? 0))
    items = on ? shuffled(items) : items.sort((a, b) => (order(a) < order(b) ? -1 : order(a) > order(b) ? 1 : 0))
    await setState({ shuffle: on })
    if (items.length) {
      await cmd("DEL", QUEUE)
      await push(items)
    }
  })
}

// "order" is nanoseconds, as Python writes it
let added = 0
const item = (source: string, { title = "", artist = "", requested_by = "", thumb = "", duration = 0, kind = "track", ...extra }: Item): Item => ({
  id: crypto.randomBytes(6).toString("hex"), source_url: source, title: title || source.replace(/^ytsearch1:/, ""),
  artist, requested_by, thumb, duration, kind, added_at: Math.floor(Date.now() / 1000),
  order: big(String(BigInt(Date.now()) * BigInt(1_000_000) + BigInt(added++ % 1_000_000))), ...extra,
})

async function enqueue(items: Item[]) {
  const ordered = (await getState()).shuffle ? shuffled(items) : items
  await locked(() => push(ordered))
}

async function spotifyTitle(url: string): Promise<Item> {
  try {
    const res = await fetch(`https://open.spotify.com/oembed?${new URLSearchParams({ url })}`, { headers: UA, signal: AbortSignal.timeout(8000) })
    const d = await res.json()
    return { title: d.title || "", artist: d.author_name || "", thumb: d.thumbnail_url || "" }
  } catch { return {} }
}

// A link or search text. A thrown Refusal is a message fit to show the person.
class Refusal extends Error {}
async function addText(text: string, uid: string) {
  const query = text.trim().slice(0, 500)
  if (!query) throw new Refusal("Type a song name or paste a link.")
  const who = { requested_by: uid, requested_by_name: "" }
  const space = await room()
  if (space <= 0) throw new Refusal("The queue is full.")
  const sp = query.match(/https?:\/\/open\.spotify\.com\/(?:intl-[a-z]+\/)?(track|album|playlist|artist)\/([A-Za-z0-9]+)/)
  let items: Item[]
  if (sp) {
    const [, type, id] = sp, url = `https://open.spotify.com/${type}/${id}`
    const tracks = await spotifyTracks(type, id).catch((e) => { console.error("Spotify lookup failed:", e); return [] })
    if (tracks.length) items = tracks.slice(0, space).map((t) => item(t.source_url, { ...t, ...who }))
    else if (type === "track") items = [item(url, { ...who, ...(await spotifyTitle(url)) })]
    else throw new Refusal(`Couldn't read that Spotify ${type}. Try again, or add the songs one at a time.`)
  } else if (/^https?:\/\//i.test(query)) {
    // yt-dlp will fetch almost any address, including ones on the Pi's own network, so only these are accepted
    let host = ""
    try { host = new URL(query).hostname.toLowerCase() } catch {}
    if (!onHost(host, ALLOWED) || query.includes("\\")) throw new Refusal("Only YouTube, Spotify, SoundCloud and Bandcamp links work.")
    items = [item(query, { ...who, kind: "url" })]
  } else items = [item(`ytsearch1:${query}`, { ...who, title: query, kind: "search" })]
  await enqueue(items)
  return items
}

// A search result comes back from the browser, so the address to play is built here
async function addResult(result: Item, uid: string) {
  const [title, artist, album, thumb] = ["title", "artist", "album", "thumb"].map((k) => String(result[k] || "").slice(0, 200))
  if (!title.trim()) throw new Refusal("That search result can't be added.")
  if ((await room()) <= 0) throw new Refusal("The queue is full.")
  const d = result.duration
  const duration = typeof d === "number" && d > 0 && d < 86400 ? Math.trunc(d) : 0
  const items = [item(`ytsearch1:${artist} - ${title} audio`, { title, artist, album, thumb, duration, requested_by: uid })]
  await enqueue(items)
  return items
}

// Apple's public song search: no key or token, and quick
async function search(term: string) {
  const params = new URLSearchParams({ term, entity: "song", limit: "8", country: "AU" })
  const res = await fetch(`https://itunes.apple.com/search?${params}`, { headers: UA, cache: "no-store", signal: AbortSignal.timeout(6000) })
  if (!res.ok) throw new Error(`Search ${res.status}`)
  return ((await res.json()).results ?? []).filter((t: Item) => t.trackName).map((t: Item) => ({
    title: t.trackName, artist: t.artistName ?? "", album: t.collectionName ?? "",
    duration: Math.trunc((t.trackTimeMillis ?? 0) / 1000), thumb: (t.artworkUrl100 ?? "").replace("100x100", "600x600"),
  }))
}

// The current cover as a data: URL, because the Activity can't load images from other sites
async function coverArt(url: string) {
  const allowed = (u: string) => {
    try { const p = new URL(u); return p.protocol === "https:" && onHost(p.hostname, ART) } catch { return false }
  }
  try {
    if (!allowed(url)) return ""
    const res = await fetch(url, { headers: UA, cache: "no-store", signal: AbortSignal.timeout(6000) })
    const kind = (res.headers.get("content-type") ?? "").split(";")[0].trim()
    if (!res.ok || !allowed(res.url) || !["image/jpeg", "image/png", "image/webp"].includes(kind)) return ""
    if (Number(res.headers.get("content-length")) > 1_500_000) return ""
    const data = Buffer.from(await res.arrayBuffer())
    return data.length > 1_500_000 ? "" : `data:${kind};base64,${data.toString("base64")}`
  } catch { return "" }
}

async function setPaused(paused: boolean) {
  await cmd("SET", PAUSE, paused ? "1" : "0")
  // keep the panel's progress bar honest: paused time doesn't count
  const track = await now()
  if (!track) return
  if (paused && !track.paused_at) track.paused_at = Date.now() / 1000
  else if (!paused && track.paused_at) {
    track.started_at = (track.started_at ?? 0) + Date.now() / 1000 - track.paused_at
    delete track.paused_at
  } else return
  await cmd("SET", NOW, stringify(track))
}

async function skip(how: "skip" | "back") {
  await setPaused(false)
  await cmd("SET", SKIP, how, "EX", 30) // expires, so a skip with nothing playing can't hit a later track
}

async function publicState() {
  const [track, paused, error] = await cmd("MGET", NOW, PAUSE, ERROR)
  const st = await getState()
  return { ok: true, now: decode(track), queue: await queue(),
    state: { paused: paused === "1", repeat: st.repeat, shuffle: !!st.shuffle },
    can_back: !!(await cmd("LLEN", BACK)), error: error || "", server_time: Date.now() / 1000 }
}

export async function music(action: string, body: any, uid: string): Promise<object> {
  if (action === "search") {
    const q = String(body.q || "").trim().slice(0, 100)
    try { return { ok: true, results: q.length > 1 ? await search(q) : [] } } catch (e) {
      console.error("Song search failed:", e)
      return { ok: false, error: "Search isn't answering. Paste a link instead." }
    }
  }
  if (action === "add") {
    try {
      const items = body.item && typeof body.item === "object" ? await addResult(body.item, uid) : await addText(String(body.url || ""), uid)
      await cmd("PUBLISH", WAKE, "1")
      return { ok: true, added: items.length, title: items[0].title, state: await publicState() }
    } catch (e) {
      if (e instanceof Refusal) return { ok: false, error: e.message }
      throw e
    }
  }
  if (action === "art" || action === "levels") { // only ever about the track that's playing
    const track = (await now()) ?? {}
    const value = action === "art" ? await coverArt(String(track.thumb || "")) : (await cmd("GET", `music:levels2:${track.id}`)) || ""
    return { ok: true, id: track.id ?? null, [action]: value }
  }
  if (action === "skip") await skip("skip")
  else if (action === "prev") {
    if (await now()) await skip("back")
    else { // the queue has run out: play the last track again
      const previous = decode(await cmd("LPOP", BACK))
      if (previous) await locked(() => cmd("LPUSH", QUEUE, stringify(previous)))
    }
  } else if (action === "pause" || action === "resume") await setPaused(action === "pause")
  else if (action === "clear") await locked(() => cmd("DEL", QUEUE))
  else if (action === "remove") await locked(async () => {
    // by id, so a track finishing in the meantime can't shift which one is removed
    const raw = ((await cmd("LRANGE", QUEUE, 0, LIMIT - 1)) as string[] | null ?? []).find((r) => decode(r)?.id === String(body.id || ""))
    if (raw) await cmd("LREM", QUEUE, 1, raw)
  })
  else if (action === "shuffle" || action === "unshuffle") await setShuffle(action === "shuffle")
  else if (action === "repeat") {
    let mode = String(body.mode || "").trim().toLowerCase()
    if (!REPEAT.includes(mode)) { // no mode given: move on to the next one
      const at = REPEAT.indexOf((await getState()).repeat)
      mode = at < 0 ? "off" : REPEAT[(at + 1) % 3]
    }
    await setState({ repeat: mode })
  } else if (action !== "state") return { ok: false, error: "Unknown action" }
  if (action !== "state") await cmd("PUBLISH", WAKE, "1")
  return publicState()
}
