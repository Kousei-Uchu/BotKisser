"use client"

import { useEffect, useState } from "react"
import { midnightIn, targetYear } from "@/lib/new-year"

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

  useEffect(() => {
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
  const all = members.map((m) => ({ ...m, at: midnightIn(m.zone, year) }))
  const waiting = all.filter((m) => m.at > now).sort((a, b) => a.at - b.at || a.name.localeCompare(b.name))
  const arrived = all.filter((m) => m.at <= now).sort((a, b) => b.at - a.at || a.name.localeCompare(b.name))

  const list = (title: string, people: typeof all, empty: string) => (
    <section>
      <h2 className="mb-3 text-lg font-semibold">{title} ({people.length})</h2>
      {people.length === 0 && <p className="text-muted-foreground">{empty}</p>}
      <ul className="grid gap-2 sm:grid-cols-2">
        {people.map((m) => (
          <li key={m.id} className={`flex items-center gap-3 rounded-xl border p-3 ${m.id === userId ? "border-primary" : "border-border"}`}>
            {m.avatar && <img src={m.avatar} alt="" className="h-10 w-10 rounded-full object-cover" />}
            <div className="min-w-0 flex-1">
              <p className="truncate font-semibold">{m.name}{m.id === userId ? " (you)" : ""}</p>
              <p className="truncate text-sm text-muted-foreground">{new Date(now).toLocaleTimeString([], { timeZone: m.zone, hour: "numeric", minute: "2-digit" })} · {m.zone}</p>
            </div>
            <span className="font-bold tabular-nums">{m.at > now ? countdown(m.at - now) : "🎆"}</span>
          </li>
        ))}
      </ul>
    </section>
  )

  return (
    <div className="mx-auto max-w-4xl space-y-8 px-4 pb-16 pt-28 sm:px-6">
      <h1 className="text-4xl font-bold md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>New Year {year}</h1>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {list("Still counting down", waiting, "Everyone is in the new year!")}
      {list(`Already in ${year}`, arrived, "Nobody yet.")}
    </div>
  )
}
