"use client"

import { useEffect, useRef, useState } from "react"
import { midnightIn, targetYear } from "@/lib/new-year"
import { createFireworks } from "./nye-fireworks"
import "./nye.css"

type Member = { id: string; name: string; avatar: string | null; zone: string }

function countdown(ms: number) {
  const s = Math.ceil(ms / 1000)
  const pad = (n: number) => String(n).padStart(2, "0")
  return `${s >= 86400 ? `${Math.floor(s / 86400)}d ` : ""}${pad(Math.floor(s / 3600) % 24)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`
}

export function NyeTracker({ userId }: { userId: string }) {
  const [members, setMembers] = useState<Member[] | null>(null)
  const [error, setError] = useState("")
  const [now, setNow] = useState(0)

  const canvas = useRef<HTMLCanvasElement>(null)
  const show = useRef<ReturnType<typeof createFireworks> | null>(null)
  const openedAt = useRef(0)
  const celebrated = useRef(new Set<string>())
  const preview = useRef<Map<string, number> | null>(null)
  const [mine, setMine] = useState<"off" | "show" | "message">("off")
  const ready = !!members && !!now

  // ?preview fakes a few midnights just after the page opens, on your screen only
  if (members && !preview.current && typeof window !== "undefined" && new URLSearchParams(window.location.search).has("preview")) {
    const t = Date.now()
    preview.current = new Map(members.filter((m) => m.id !== userId).slice(0, 2).map((m, i) => [m.id, t + 5000 + i * 7000]))
    preview.current.set(userId, t + 20000)
  }
  const atFor = (m: Member, year: number) => preview.current?.get(m.id) ?? midnightIn(m.zone, year)

  useEffect(() => {
    if (!ready || !canvas.current || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
    const fx = (show.current = createFireworks(canvas.current))
    fx.volley(3, 0.8)
    const ambient = setInterval(() => fx.volley(1, 0.6), 7000)
    return () => { clearInterval(ambient); fx.destroy(); show.current = null }
  }, [ready])

  // Set off fireworks for every midnight that passes while the page is open
  useEffect(() => {
      if (!members || !now) return
    const year = targetYear(now)
    for (const m of members) {
      const at = atFor(m, year), key = `${m.id}:${year}`
      if (at > now || celebrated.current.has(key)) continue
      // Other people's past midnights stay quiet. Yours plays on your first visit after it, once per browser.
      if (m.id !== userId && at <= openedAt.current) continue
      if (m.id === userId && !preview.current) {
        try {
          if (localStorage.getItem(`nye-show:${key}`)) continue
          localStorage.setItem(`nye-show:${key}`, "1")
        } catch {} // storage blocked: still play it
      }
      celebrated.current.add(key)
      if (m.id === userId) {
        setMine("show")
        if (show.current) show.current.finale(60, () => setMine("message"))
        else setMine("message")
      } else show.current?.volley(8)
    }
  }, [members, now, userId])

  useEffect(() => {
    openedAt.current = Date.now()
    const load = async () => {
      try {
        const res = await fetch("/api/timezone/members", { cache: "no-store" })
        const body = await res.json()
        if (!res.ok) throw new Error(body.error)
        setMembers(body.members)
        setError("")
      } catch (e) {
        setError(e instanceof Error && e.message ? e.message : "Couldn't load members")
      }
    }
    load()
    setNow(Date.now())
    const tick = setInterval(() => setNow(Date.now()), 1000)
    const reload = setInterval(load, 10 * 60_000)
    return () => { clearInterval(tick); clearInterval(reload) }
  }, [])

  if (!members || !now) return <p className="px-4 py-32 text-center text-muted-foreground" role="status">{error || "Loading the countdown…"}</p>

  const year = targetYear(now)
  const all = members.map((m) => ({ ...m, at: atFor(m, year) }))
  const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name)
  const fresh = all.filter((m) => m.at <= now && now - m.at < 5 * 60_000).sort((a, b) => b.at - a.at || byName(a, b))
  const waiting = all.filter((m) => m.at > now).sort((a, b) => a.at - b.at || byName(a, b))
  const arrived = all.filter((m) => now - m.at >= 5 * 60_000).sort((a, b) => b.at - a.at || byName(a, b))

  const cards = (people: typeof all, isFresh = false) => (
    <ul className="flex flex-wrap justify-center gap-4">
      {people.map((m) => (
        <li key={m.id} className={`nye-card ${isFresh ? "nye-fresh" : ""} ${m.id === userId ? "nye-you" : ""}`}>
          {isFresh && [["8%", "18%", "0s"], ["88%", "30%", ".6s"], ["75%", "82%", "1.2s"]].map(([left, top, animationDelay]) => <span key={left} aria-hidden className="nye-pop" style={{ left, top, animationDelay }} />)}
          {m.avatar ? <img src={m.avatar} alt="" /> : <span className="nye-face" aria-hidden>🐾</span>}
          <p className="mt-2 w-full truncate font-semibold">{m.name}{m.id === userId ? " (you)" : ""}</p>
          <p className="text-xs opacity-70">{new Date(now).toLocaleTimeString([], { timeZone: m.zone, hour: "numeric", minute: "2-digit" })} in {m.zone.split("/").pop()!.replace(/_/g, " ")}</p>
          <p className="mt-1 font-bold tabular-nums text-[#ffd77a]">{m.at > now ? countdown(m.at - now) : isFresh ? "Happy New Year!" : "🥂"}</p>
        </li>
      ))}
    </ul>
  )

  return (
    <div className="nye">
      <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Limelight&display=swap" />
      <div className="nye-stars" aria-hidden />
      <div className="nye-lights" aria-hidden>
        {Array.from({ length: 18 }, (_, i) => <i key={i} style={{ color: ["#ffd77a", "#ff9ec4", "#bcf28b", "#c1a8ff"][i % 4], animationDelay: `${(i % 5) * 0.3}s`, marginTop: i % 3 === 1 ? 10 : 2 }} />)}
      </div>
      <div className="mx-auto max-w-5xl space-y-14 px-4 pb-20 pt-12">
        <h1 className="nye-title"><span className="text-2xl">The Den rings in</span><span className="nye-year">{year}</span></h1>
        {error && <p role="alert" className="text-center text-sm text-destructive">{error}</p>}
        <div aria-live="polite">{fresh.length > 0 && <section><h2>Just arrived in {year}</h2>{cards(fresh, true)}</section>}</div>
        {waiting.length > 0
          ? <section><h2>Waiting for midnight</h2>{cards(waiting)}</section>
          : <h2>The whole Den has made it to {year}</h2>}
        {arrived.length > 0 && <section><h2>Already celebrating</h2>{cards(arrived)}</section>}
      </div>
      {mine !== "off" && (
        <>
          <div className="nye-night" />
          <div className="nye-message" role="status" style={mine === "show" ? { placeContent: "end center", paddingBottom: "3rem" } : undefined}>
            {mine === "message" && <p>Happy New Year from The Den!</p>}
            <button onClick={() => { show.current?.stop(); setMine("off") }}>{mine === "message" ? "Back to the party" : "Skip the show"}</button>
          </div>
        </>
      )}
      <canvas ref={canvas} className="nye-canvas" aria-hidden />
    </div>
  )
}
