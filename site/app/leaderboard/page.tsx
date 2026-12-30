"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { Navigation } from "@/components/navigation"

type Row = { rank: number; userId: string; name: string; avatar: string; level: number; xp: number }
type Data = { guildName?: string; updatedAt?: number | null; rows: Row[]; me?: string; error?: string }

export default function LeaderboardPage() {
  const [data, setData] = useState<Data | null>(null)
  const [loading, setLoading] = useState(true)
  const [q, setQ] = useState("")
  const meRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    ;(async () => {
      try {
        const res = await fetch("/api/leaderboard", { cache: "no-store" })
        if (res.status === 401) {
          window.location.href = "/api/auth/discord?next=" + encodeURIComponent("/leaderboard")
          return
        }
        const d = await res.json()
        setData(d)
      } catch {
        setData({ rows: [], error: "Could not load leaderboard." })
      } finally {
        setLoading(false)
      }
    })()
  }, [])

  const rows = useMemo(() => {
    const all = data?.rows || []
    const s = q.trim().toLowerCase()
    if (!s) return all
    return all.filter(r => r.name.toLowerCase().includes(s) || r.userId.includes(s) || String(r.rank) === s)
  }, [data, q])

  const jumpToMe = () => {
    meRef.current?.scrollIntoView({ behavior: "smooth", block: "center" })
  }

  const meIndex = (data?.rows || []).findIndex(r => r.userId === data?.me)

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den</p>
            <h1 className="text-3xl font-bold tracking-[-0.5px]">Leaderboard</h1>
            <p className="text-sm text-muted-foreground mt-1">
              {data?.guildName || "Server"} leveling leaderboard{data?.updatedAt ? ` · updated ${new Date(data.updatedAt * 1000).toLocaleString()}` : ""}.
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={jumpToMe} disabled={meIndex < 0} className="inline-flex items-center rounded-lg border border-border bg-card px-3 py-2 text-sm hover:bg-muted/60 disabled:opacity-50">
              Jump to me
            </button>
          </div>
        </div>

        <div className="mt-6">
          <input
            value={q}
            onChange={e => setQ(e.target.value)}
            placeholder="Search name or rank..."
            className="w-full rounded-xl border border-border bg-card px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-primary/30"
          />
        </div>

        <div className="mt-6 rounded-2xl border border-border bg-card/50 overflow-hidden">
          {loading ? (
            <div className="p-8 text-sm text-muted-foreground">Loading leaderboard…</div>
          ) : data?.error ? (
            <div className="p-8 text-sm text-muted-foreground">{data.error}</div>
          ) : rows.length === 0 ? (
            <div className="p-8 text-sm text-muted-foreground">No leaderboard data yet.</div>
          ) : (
            <div className="divide-y divide-border">
              {rows.map((r) => {
                const isMe = r.userId === data?.me
                return (
                  <div
                    key={r.userId}
                    ref={isMe ? meRef : undefined}
                    className={`flex items-center gap-4 px-4 py-3 ${isMe ? "bg-primary/10" : ""}`}
                  >
                    <div className="w-10 text-sm font-semibold text-muted-foreground tabular-nums">#{r.rank}</div>
                    {r.avatar ? (
                      <img src={r.avatar} alt="" className="h-9 w-9 rounded-full bg-muted object-cover" />
                    ) : (
                      <div className="h-9 w-9 rounded-full bg-muted" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="truncate font-medium">{r.name}</span>
                        {isMe && <span className="rounded-md bg-primary/15 px-2 py-0.5 text-[11px] font-semibold text-primary">You</span>}
                      </div>
                      <div className="text-xs text-muted-foreground">Level {r.level} · {r.xp} XP</div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-semibold tabular-nums">Lv {r.level}</div>
                      <div className="text-xs text-muted-foreground tabular-nums">{r.xp} XP</div>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
        <p className="mt-4 text-xs text-muted-foreground">
          Showing {rows.length} member{rows.length === 1 ? "" : "s"}. Your row is highlighted when you’re signed in.
        </p>
      </div>
    </main>
  )
}
