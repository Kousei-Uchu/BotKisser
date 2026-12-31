"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { ChevronLeft } from "lucide-react"
import { LAND } from "@/components/world-land"

type Member = { id: string; username: string; name: string; avatar: string | null; offset: number; lat: number; lon: number; zone: string }

const RAD = Math.PI / 180
const DAY = 86_400_000
const local = (now: number, offset: number) => new Date(now + offset * 60_000) // read with timeZone: "UTC"
// How far to slide the map (in degrees) so the sun is in the middle. A land point at longitude L
// is drawn at x = L + 180 + slide, and the sun (longitude S) must land at x = 180, so slide = -S.
const slide = (now: number) => {
  const dayOfYear = (now - Date.UTC(new Date(now).getUTCFullYear(), 0, 0)) / DAY
  const b = (2 * Math.PI * (dayOfYear - 81)) / 365
  const eot = 9.87 * Math.sin(2 * b) - 7.53 * Math.cos(b) - 1.5 * Math.sin(b) // minutes the sundial runs ahead
  const sun = 180 - ((now % DAY) / DAY) * 360 - eot / 4
  return (((-sun % 360) + 360) % 360)
}
const clock = (now: number, offset: number) => local(now, offset).toLocaleTimeString("en-AU", { timeZone: "UTC", hour: "numeric", minute: "2-digit" })
const day = (now: number, offset: number) => local(now, offset).toLocaleDateString("en-AU", { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" })
const utc = (m: number) => `UTC${m < 0 ? "−" : "+"}${Math.floor(Math.abs(m) / 60)}${m % 60 ? ":" + String(Math.abs(m % 60)).padStart(2, "0") : ""}`

function Avatar({ m, size }: { m: Member; size: number }) {
  const style = { width: size, height: size }
  return m.avatar
    ? <img src={m.avatar} alt="" style={style} className="rounded-full object-cover" />
    : <span style={style} className="flex items-center justify-center rounded-full bg-muted text-sm font-bold">{m.name.slice(0, 1).toUpperCase()}</span>
}

type Focus = { lat: number; lon: number; zoom: number }
const wrap = (x: number) => ((x % 360) + 360) % 360

function Sky({ now, shift, viewBox }: { now: number; shift: number; viewBox: string }) {
  const sunX = wrap(180 + shift - slide(now))
  const d = new Date(now)
  const dayOfYear = (now - Date.UTC(d.getUTCFullYear(), 0, 0)) / DAY
  const dec = -23.44 * Math.cos((2 * Math.PI * (dayOfYear + 10)) / 365)
  const safeDec = Math.abs(dec) < 0.1 ? 0.1 : dec
  const edge = Array.from({ length: 91 }, (_, i) => {
    const x = i * 4
    const lat = Math.atan(-Math.cos((x - sunX) * RAD) / Math.tan(safeDec * RAD)) / RAD
    return `${x} ${(80 - lat).toFixed(1)}`
  }).join("L")
  const far = safeDec > 0 ? 160 : -20
  return (
    <svg viewBox={viewBox} className="block w-full" aria-hidden="true">
      <defs>
        <radialGradient id="sun"><stop offset="0" stopColor="#ffd978" stopOpacity=".75" /><stop offset="1" stopColor="#ffd978" stopOpacity="0" /></radialGradient>
      </defs>
      <rect width="360" height="140" fill="#2b5f7c" />
      {[shift - 360, shift, shift + 360].map((x, i) => <path key={i} d={LAND} transform={`translate(${x} 0)`} fill="#7fae72" />)}
      {[-360, 0, 360].map((o) => <circle key={o} cx={sunX + o} cy={80 - dec} r="80" fill="url(#sun)" />)}
      <path d={`M0 ${far}L${edge}L360 ${far}Z`} fill="#0a0d2a" opacity=".68" />
      <circle cx={sunX} cy={80 - dec} r="4" fill="#ffe39a" />
    </svg>
  )
}

export function MemberTimes({ userId }: { userId: string }) {
  const [now, setNow] = useState<number | null>(null)
  const [data, setData] = useState<{ you: string | null; members: Member[] } | null>(null)
  const [error, setError] = useState("")
  const [picked, setPicked] = useState<string[]>([])
  const [query, setQuery] = useState("")
  const [trail, setTrail] = useState<Focus[]>([]) // one entry per zoom step
  const focus = trail.length ? trail[trail.length - 1] : null

  useEffect(() => {
    let first = true
    const load = async () => {
      try {
        const res = await fetch("/api/timezone/members", { cache: "no-store" })
        const body = await res.json()
        if (!res.ok) return setError(body.error)
        setData(body)
        setError("")
        const wanted = new URLSearchParams(window.location.search).get("username")?.toLowerCase()
        const match = first && wanted && body.members.find((m: Member) => m.username.toLowerCase() === wanted || m.name.toLowerCase() === wanted)
        if (match) setPicked([match.id])
        first = false
      } catch { setError("Couldn't load member times. Check your connection and refresh.") }
    }
    load()
    setNow(Date.now())
    const tick = setInterval(() => setNow(Date.now()), 1000)
    const refresh = setInterval(load, 5 * 60_000) // picks up daylight saving and new members
    return () => { clearInterval(tick); clearInterval(refresh) }
  }, [])

  if (now === null || !data) return <p className="mx-auto max-w-6xl px-4 py-32 text-muted-foreground" role="status">{error || "Loading member times…"}</p>

  const mine = data.members.find((m) => m.id === userId)
  const zone = data.you
  const dst = zone && new Set([0, 6].map((month) => new Intl.DateTimeFormat("en", { timeZone: zone, timeZoneName: "longOffset" }).formatToParts(Date.UTC(new Date(now).getUTCFullYear(), month, 15)).find((p) => p.type === "timeZoneName")?.value)).size > 1

  // World view follows the sun. Zoomed in, the chosen spot stays in the middle instead.
  const zoom = focus?.zoom ?? 1
  const shift = focus ? wrap(-focus.lon) : slide(now)
  const view = { w: 360 / zoom, h: 140 / zoom, x: 180 - 180 / zoom, y: focus ? Math.min(140 - 140 / zoom, Math.max(0, 80 - focus.lat - 70 / zoom)) : 0 }

  // Group by real distance (not screen position), so bubbles don't reshuffle as the map rolls
  const groups: { lat: number; lon: number; members: Member[] }[] = []
  for (const m of [...data.members].sort((a, b) => a.id.localeCompare(b.id))) {
    const near = groups.find((g) => Math.hypot(g.lon - m.lon, g.lat - m.lat) < (focus ? 40 : 20) / zoom)
    if (!near) { groups.push({ lat: m.lat, lon: m.lon, members: [m] }); continue }
    const n = near.members.push(m)
    near.lat += (m.lat - near.lat) / n
    near.lon += (m.lon - near.lon) / n
  }
  const shown = data.members.filter((m) => picked.includes(m.id))

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 pb-16 pt-28 sm:px-6">
      <h1 className="text-4xl font-bold md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>Member times</h1>

      <section className="flex flex-wrap items-center justify-between gap-4 border-y border-border py-5">
        <div>
          <h2 className="text-lg font-semibold">Your time zone</h2>
          {zone && mine ? (
            <>
              <p className="text-3xl font-bold tabular-nums">{clock(now, mine.offset)} <span className="text-base font-normal text-muted-foreground">{day(now, mine.offset)}</span></p>
              <p className="text-sm text-muted-foreground">{zone}, {utc(mine.offset)}. {dst ? "The offset changes during the year (daylight saving)." : "Same offset all year."}</p>
            </>
          ) : <p className="text-muted-foreground">You haven’t set a time zone yet, so you’re not on the map.</p>}
        </div>
        <Link href="/verify#timezone" className="rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground">{zone ? "Change my time zone" : "Set my time zone"}</Link>
      </section>

      <section>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">The Den right now</h2>
          <input list="den-members" value={query} aria-label="Find a member" placeholder="Find a member"
            onChange={(e) => {
              setQuery(e.target.value)
              const m = data.members.find((x) => x.username === e.target.value)
              if (m) setPicked([m.id])
            }}
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm" />
          <datalist id="den-members">{data.members.map((m) => <option key={m.id} value={m.username}>{m.name}</option>)}</datalist>
        </div>
        {error && <p role="alert" className="mb-2 text-sm text-destructive">{error}</p>}

        <div className="relative">
        {focus && (
          <button onClick={() => { setTrail((t) => t.slice(0, -1)); setPicked([]) }} aria-label="Zoom out one step" className="absolute left-2 top-2 z-10 rounded-full border border-border bg-background p-2 shadow">
            <ChevronLeft className="h-5 w-5" />
          </button>
        )}
        <div className="overflow-x-auto rounded-xl border border-border" ref={(el) => { if (el && !el.dataset.centred) { el.scrollLeft = (el.scrollWidth - el.clientWidth) / 2; el.dataset.centred = "1" } }}>
          <div className="min-w-[720px]">
            <div className="relative overflow-hidden">
              <Sky now={now} shift={shift} viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`} />
              {groups.map((g) => {
                const left = ((wrap(g.lon + 180 + shift) - view.x) / view.w) * 100
                const top = ((80 - g.lat - view.y) / view.h) * 100
                if (left < 0 || left > 100 || top < 0 || top > 100) return null
                // World view: two faces and "+N". Zoomed in: everyone, up to 20.
                const max = focus ? 20 : 3
                const faces = g.members.length > max ? g.members.slice(0, max - 1) : g.members
                const open = (ids: string[]) => {
                  const next = focus ? focus.zoom * 3 : 4
                  const spread = g.members.some((m) => Math.hypot(m.lon - g.lon, m.lat - g.lat) > 0.5)
                  if (!focus || (spread && next <= 12)) setTrail([...trail, { lat: g.lat, lon: g.lon, zoom: next }])
                  setPicked(ids)
                }
                const all = g.members.map((m) => m.id)
                return (
                  <div key={g.members[0].id} className={`absolute flex -translate-x-1/2 -translate-y-1/2 justify-center ${focus ? "w-max max-w-40 flex-wrap gap-1" : "-space-x-3"}`}
                    style={{ left: `clamp(44px, ${left}%, calc(100% - 44px))`, top: `clamp(22px, ${top}%, calc(100% - 22px))` }}>
                    {faces.map((m) => (
                      <button key={m.id} onClick={() => open(focus ? [m.id] : all)} title={m.name} aria-label={`${m.name}, ${clock(now, m.offset)}`}
                        className={`rounded-full ring-2 focus-visible:outline-2 focus-visible:outline-white ${picked.includes(m.id) ? "ring-primary" : m.id === userId ? "ring-[#ffe39a]" : "ring-white/70"}`}>
                        <Avatar m={m} size={32} />
                      </button>
                    ))}
                    {faces.length < g.members.length && <button onClick={() => open(all)} aria-label={`Show all ${all.length} members`} className="relative h-8 w-8 rounded-full bg-background text-xs font-bold">+{g.members.length - faces.length}</button>}
                  </div>
                )
              })}
            </div>
            <div className={`${focus ? "hidden" : "grid"} grid-cols-[repeat(8,1fr)] border-t border-border bg-card py-1 text-xs text-muted-foreground`} aria-hidden="true">
              {["Midnight", "3 am", "6 am", "9 am", "Noon", "3 pm", "6 pm", "9 pm"].map((t) => <span key={t} className="border-l border-border pl-1">{t}</span>)}
            </div>
          </div>
        </div>

        </div>
        <p className="mt-2 text-xs text-muted-foreground">The scale shows sun time. Clocks can differ from it, for example during daylight saving.</p>

        <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-live="polite">
          {shown.map((m) => {
            const diff = mine ? (m.offset - mine.offset) / 60 : null
            return (
              <li key={m.id} className="flex items-center gap-3 rounded-xl bg-card p-4">
                <Avatar m={m} size={48} />
                <div>
                  <p className="font-semibold">{m.name} <span className="text-sm font-normal text-muted-foreground">@{m.username}</span></p>
                  <p className="text-2xl font-bold tabular-nums">{clock(now, m.offset)}</p>
                  <p className="text-sm text-muted-foreground">{day(now, m.offset)}</p>
                  <p className="text-sm text-muted-foreground">{m.zone}, {utc(m.offset)}</p>
                  {diff !== null && m.id !== userId && <p className="text-sm text-muted-foreground">{diff === 0 ? "Same time as you" : `${Math.abs(diff)} h ${diff > 0 ? "ahead of" : "behind"} you`}</p>}
                </div>
              </li>
            )
          })}
        </ul>
        {!shown.length && <p className="text-sm text-muted-foreground">{data.members.length ? "Select someone on the map to see their time." : "Nobody has set a time zone yet."}</p>}
      </section>
    </div>
  )
}
