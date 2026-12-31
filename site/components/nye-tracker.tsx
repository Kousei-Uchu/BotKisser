"use client"

import { useEffect, useRef, useState } from "react"
import { midnightIn, targetYear } from "@/lib/new-year"
import { createFireworks, STAGES } from "./nye-fireworks"
import { createSound } from "./nye-audio"
import { NyeSky } from "./nye-sky-canvas"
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
  const [mine, setMine] = useState<"off" | "gate" | "show" | "message">("off")
  const [muted, setMuted] = useState(false)
  const sound = useRef<ReturnType<typeof createSound> | null>(null)
  const bar = useRef<HTMLDivElement>(null)
  const stage = useRef<HTMLSpanElement>(null)
  const showKey = useRef("")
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
    const audio = (sound.current = createSound())
    const fx = (show.current = createFireworks(canvas.current, audio))
    fx.volley(3, 0.8)
    const ambient = setInterval(() => { if (!document.hidden) fx.volley(1, 0.6, false) }, 7000)
    return () => { clearInterval(ambient); fx.destroy(); audio.close(); show.current = null; sound.current = null }
  }, [ready])

  // Your own show waits for a tap so the browser allows sound
  function playShow() {
    if (!preview.current) try { localStorage.setItem(showKey.current, "1") } catch {}
    sound.current?.unlock()
    sound.current?.party()
    setMine("show")
    if (show.current) show.current.finale(
      (p, name) => { if (bar.current) bar.current.style.width = `${p * 100}%`; if (stage.current) stage.current.textContent = name; sound.current?.stage(STAGES.findIndex((s) => s.name === name)) },
      () => { sound.current?.cheer(); setMine("message") },
    )
    else setMine("message")
  }
  useEffect(() => {
    if (mine !== "show") return
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { show.current?.stop(); setMine("off") } }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [mine])

  // Set off fireworks for every midnight that passes while the page is open
  useEffect(() => {
      if (!members || !now) return
    const year = targetYear(now)
    for (const m of members) {
      const at = atFor(m, year), key = `${m.id}:${year}`
      if (at > now || celebrated.current.has(key)) continue
      // Other people's past midnights stay quiet. Yours plays on your first visit after it, once per browser.
      if (m.id !== userId && at <= openedAt.current) continue
      const storageKey = `nye-show:${key}`
      if (m.id === userId && !preview.current) {
        try { if (localStorage.getItem(storageKey)) continue } catch {}
      }
      celebrated.current.add(key)
      if (m.id === userId) {
        showKey.current = storageKey
        setMine("gate")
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
  const name = members.find((m) => m.id === userId)?.name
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
      {mine === "off" && <NyeSky />}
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
          <div className="nye-night"><NyeSky /></div>
          <div className="nye-message" role="status" data-show={mine === "show" || undefined} style={mine === "show" ? { placeContent: "space-between", padding: "1.25rem 1.25rem 2.5rem" } : undefined}>
            {mine === "gate" && (
              <div className="nye-words">
                <p className="nye-kicker">12:00 · where you are</p>
                <p className="nye-head">A whole year,<br />behind you.</p>
                <p className="nye-line">Every late night, every bad day, every laugh that went on too long. You carried all of it here.</p>
                <p className="nye-line">Take a breath{name ? `, ${name}` : ""}. Look up.</p>
                <button onClick={playShow}>Light up {year}</button>
              </div>
            )}
            {mine === "show" && (
              <>
                <div className="nye-hud nye-controls">
                  <button className="nye-sound" aria-pressed={muted} aria-label={muted ? "Unmute" : "Mute"} onClick={() => { sound.current?.mute(!muted); setMuted(!muted) }}>{muted ? "🔇" : "🔊"}</button>
                  <div className="nye-progress" role="progressbar" aria-label="Show progress"><div ref={bar} /></div>
                  <span ref={stage} className="nye-stage">{STAGES[0].name}</span>
                </div>
                <button className="nye-controls" onClick={() => { show.current?.stop(); setMine("off") }}>Skip the show</button>
              </>
            )}
            {mine === "message" && (
              <div className="nye-words">
                <p className="nye-kicker">{year}</p>
                <p className="nye-head">Happy New Year{name ? <>,<br />{name}</> : ""}.</p>
                <p className="nye-line">However {year - 1} treated you, you made it to the other side.</p>
                <p className="nye-line">Thank you for spending some of it with us. The Den is better with you in it.</p>
                <p className="nye-sign">With love, from The Den</p>
                <button onClick={() => { show.current?.stop(); setMine("off") }}>Back to the party</button>
              </div>
            )}
          </div>
        </>
      )}
      <canvas ref={canvas} className={`nye-canvas ${mine !== "off" ? "nye-canvas-show" : ""}`} aria-hidden />
    </div>
  )
}
