// Spotify track details with anonymous Web Player tokens, ported from utils/music/spotify.py (the bot still uses that).
import crypto from "crypto"

const UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
const HOME = "https://open.spotify.com"
const SECRETS = "https://raw.githubusercontent.com/CycloneAddons/spotify-token-generator/main/secrets/secretsBytes.json"

async function get(url: string, init: RequestInit = {}) {
  const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(20_000), ...init,
    headers: { "User-Agent": UA, ...(init.headers as Record<string, string>) } })
  if (!res.ok) throw new Error(`Spotify ${res.status}`)
  return res
}

function totp(secret: number[]) {
  const key = Buffer.from(secret.map((byte, i) => byte ^ ((i % 33) + 9)).join(""))
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)))
  const digest = crypto.createHmac("sha1", key).update(counter).digest()
  const code = digest.readUInt32BE(digest[digest.length - 1] & 0x0f) & 0x7fffffff
  return String(code % 1_000_000).padStart(6, "0")
}

async function token() {
  const entries: any[] = await (await get(SECRETS)).json()
  const newest = entries.reduce((a, b) => ((b.version ?? 0) > (a.version ?? 0) ? b : a))
  const code = totp(newest.secret)
  const params = new URLSearchParams({ reason: "init", productType: "web-player", totp: code, totpVer: String(newest.version), totpServer: code })
  const data = await (await get(`${HOME}/api/token?${params}`, { headers: { Referer: `${HOME}/`, Accept: "application/json" } })).json()
  return { access: data.accessToken as string, clientId: (data.clientId ?? "") as string }
}

// The Web Player's code, where the query hashes live
async function bundle(html: string) {
  const main = [...html.matchAll(/https?:\/\/[^"' ]+\.js(?:\?[^"' ]*)?/g)].map((m) => m[0])
    .find((s) => s.includes("web-player/web-player") && s.endsWith(".js"))
  if (!main) throw new Error("Could not locate Spotify Web Player JS bundle")
  const js = await (await get(main)).text()
  const maps = js.match(/\{\d+:"[^"]+"(?:,\d+:"[^"]+")*\}/g) ?? []
  if (maps.length < 5) throw new Error("Could not find Spotify chunk mapping tables")
  const table = (s: string) => new Map([...s.matchAll(/(\d+):"([^"]*)"/g)].map((m) => [m[1], m[2]]))
  const names = table(maps[3]!), hashes = table(maps[4]!)
  const chunks = [...hashes].filter(([k]) => names.get(k)).map(([k, hash]) =>
    get(`https://open.spotifycdn.com/cdn/build/web-player/${hash}.${names.get(k)}.js`).then((r) => r.text()).catch(() => ""))
  return [js, ...(await Promise.all(chunks))].join("\n")
}

async function pathfinder(operation: string, variables: object, method = "POST") {
  const { access, clientId } = await token()
  const html = await (await get(HOME, { headers: { Accept: "text/html,*/*" } })).text()
  const config = html.match(/<script id="appServerConfig" type="text\/plain">([^<]+)<\/script>/)
  if (!config) throw new Error("Could not read Spotify Web Player config")
  const version: string = JSON.parse(Buffer.from(config[1], "base64").toString()).clientVersion
  const granted = await (await get("https://clienttoken.spotify.com/v1/clienttoken", {
    method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ client_data: { client_version: version, client_id: clientId, js_sdk_data: {
      device_brand: "unknown", device_model: "unknown", os: "linux", os_version: "unknown",
      device_id: crypto.randomUUID(), device_type: "computer" } } }),
  })).json()
  const js = await bundle(html)
  const hash = js.match(new RegExp(`"${operation}","(?:query|mutation)","([^"]+)"`))?.[1]
  if (!hash) throw new Error(`No persisted query hash for ${operation}`)
  const params = new URLSearchParams({ operationName: operation, variables: JSON.stringify(variables),
    extensions: JSON.stringify({ persistedQuery: { version: 1, sha256Hash: hash } }) })
  const data = await (await get(`https://api-partner.spotify.com/pathfinder/v1/query?${params}`, { method, headers: {
    "Content-Type": "application/json;charset=UTF-8", Accept: "application/json", Authorization: `Bearer ${access}`,
    "Client-Token": granted.granted_token?.token, "Spotify-App-Version": version, "Accept-Language": "en",
    Origin: HOME, Referer: `${HOME}/` } })).json()
  if (data.errors) throw new Error(`Spotify ${operation} failed`)
  return data.data ?? {}
}

function image(v: any): string {
  if (Array.isArray(v?.sources) && v.sources.length) return v.sources.map((s: any) => s?.url).filter(Boolean).pop() ?? ""
  return [v?.large, v?.medium, v?.small].find((x) => typeof x === "string") ?? ""
}

function track(t: any) {
  if (!t?.id || !t?.name) return null
  const artists: any[] = t.artists?.items ?? (Array.isArray(t.artists) ? t.artists
    : [...(t.firstArtist ? [t.firstArtist] : []), ...(t.otherArtists?.items ?? [])])
  const album = t.albumOfTrack ?? t.album ?? {}
  const ms = t.duration?.totalMilliseconds || t.duration_ms || 0
  return {
    source_url: `${HOME}/track/${t.id}`, title: String(t.name),
    artist: artists.map((a) => a.profile?.name || a.name).filter(Boolean).join(", ") || "Unknown Artist",
    thumb: image(t.visualIdentity) || image(album.coverArt) || image({ sources: album.images }),
    duration: Math.trunc(ms / 1000), kind: "track", spotify_id: String(t.id),
    isrc: String((t.externalIds ?? t.external_ids)?.isrc || ""), album: String(album.name || ""),
  }
}

// One page holds more tracks than the queue does, so albums and playlists need no second request
export async function spotifyTracks(type: string, id: string) {
  const uri = `spotify:${type}:${id}`, page = { uri, offset: 0, limit: 343 }
  let found: any[] = []
  if (type === "track") found = [(await pathfinder("getTrack", { uri })).trackUnion]
  else if (type === "album")
    found = ((await pathfinder("getAlbum", { locale: "", ...page })).albumUnion?.tracksV2?.items ?? []).map((i: any) => i.track ?? i.itemV2?.data)
  else if (type === "playlist")
    found = ((await pathfinder("fetchPlaylist", { ...page, enableWatchFeedEntrypoint: false })).playlistV2?.content?.items ?? []).map((i: any) => i.itemV2?.data ?? i.track)
  else {
    const artist = (await pathfinder("queryArtistOverview", { uri, locale: "en" }, "GET")).artistUnion ?? {}
    for (const key of ["topTracks", "topTracksV2", "popularTracks", "topTracksByRegion"]) {
      found = (artist[key]?.items ?? (Array.isArray(artist[key]) ? artist[key] : []))
        .map((i: any) => i.track ?? i.itemV2?.data ?? i.data).filter((t: any) => track(t))
      if (found.length) break
    }
  }
  return found.map(track).filter((t) => t !== null)
}
