"use client"

import { useMemo, useState } from "react"

const BASE = 75
const STEP = 100
const MIN_XP = 10
const MAX_XP = 20
const AVG_XP = 15
const MILESTONES = [1, 5, 10, 25, 50, 100, 250]

// matches calculate_xp_needed in cogs/leveling.py: going from `level` to the next one
function cost(level: number) { return BASE + STEP * (level - 1) }
function total(x: number, y: number) {
  const n = y - x
  return BASE * n + (STEP / 2) * ((y - 1) * (y - 2) - (x - 1) * (x - 2))
}
function fmt(n: number) { return Math.round(n).toLocaleString() }

export function LevelCalculator() {
  const [from, setFrom] = useState("14")
  const [mode, setMode] = useState<"next" | "custom">("next")
  const [to, setTo] = useState("30")
  const [have, setHave] = useState("0")

  const calc = useMemo<{ error: string; x: number; y: number; xp: number; levels: number }>(() => {
    const x = parseInt(from, 10)
    const h = parseInt(have, 10) || 0
    const y = mode === "custom" ? parseInt(to, 10) : x + 1
    if (Number.isNaN(x) || x < 1) return { error: "Enter a current level of 1 or higher.", x: 0, y: 0, xp: 0, levels: 0 }
    if (Number.isNaN(y) || y <= x) return { error: "The target level must be higher than the current level.", x: 0, y: 0, xp: 0, levels: 0 }
    const xp = Math.max(0, total(x, y) - Math.max(0, h))
    const levels = y - x
    return { error: "", x, y, xp, levels }
  }, [from, mode, to, have])

  const max = cost(MILESTONES[MILESTONES.length - 1])

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-border bg-card p-5">
        <h2 className="text-base font-semibold">Calculate</h2>
        <p className="mt-1 text-sm text-muted-foreground">Each message gives 10 to 20 XP.</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-[0.04em] text-muted-foreground" htmlFor="from">Current level</label>
            <input id="from" type="number" min={1} step={1} value={from} onChange={e => setFrom(e.target.value)}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary" />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-[0.04em] text-muted-foreground" htmlFor="mode">Target</label>
            <select id="mode" value={mode} onChange={e => setMode(e.target.value as "next" | "custom")}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary">
              <option value="next">Next level</option>
              <option value="custom">Specific level</option>
            </select>
          </div>
          {mode === "custom" && (
            <div className="sm:col-span-2">
              <label className="mb-1.5 block text-xs font-bold uppercase tracking-[0.04em] text-muted-foreground" htmlFor="to">Target level</label>
              <input id="to" type="number" min={2} step={1} value={to} onChange={e => setTo(e.target.value)}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary" />
            </div>
          )}
          <div className="sm:col-span-2">
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-[0.04em] text-muted-foreground" htmlFor="have">XP already earned toward next level (optional)</label>
            <input id="have" type="number" min={0} step={1} value={have} onChange={e => setHave(e.target.value)}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary" />
          </div>
        </div>

        {calc.error ? (
          <p className="mt-3 text-sm text-red-500">{calc.error}</p>
        ) : (
          <div className="mt-4 space-y-3">
            <div className="rounded-lg bg-primary px-4 py-3 text-primary-foreground">
              <div className="text-sm opacity-90">XP needed for level {calc.x} to {calc.y}</div>
              <div className="text-2xl font-bold">{fmt(calc.xp)} XP</div>
            </div>
            <div className="grid gap-2 sm:grid-cols-3">
              <Stat value={fmt(Math.ceil(calc.xp / MAX_XP))} label="Fewest messages (20 XP each)" />
              <Stat value={fmt(Math.ceil(calc.xp / AVG_XP))} label="Average messages (15 XP each)" />
              <Stat value={fmt(Math.ceil(calc.xp / MIN_XP))} label="Most messages (10 XP each)" />
            </div>
            {calc.levels > 1 && (
              <p className="text-sm text-muted-foreground">Across {fmt(calc.levels)} levels, averaging {fmt(calc.xp / calc.levels)} XP per level.</p>
            )}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-border bg-card p-5">
        <h2 className="text-base font-semibold">How fast it climbs</h2>
        <p className="mt-1 text-sm text-muted-foreground">Each bar is the XP cost of a single level-up at that point. Bars share one scale.</p>
        <div className="mt-4 space-y-3">
          {MILESTONES.map((l) => {
            const c = cost(l)
            const w = (c / max * 100).toFixed(1)
            const mult = c / cost(MILESTONES[0])
            const multText = l === MILESTONES[0] ? "baseline" : mult.toFixed(1).replace(/\.0$/, "") + "x level " + MILESTONES[0]
            return (
              <div key={l}>
                <div className="mb-1 flex justify-between gap-3 text-sm">
                  <span>Level {l} to {l + 1}</span>
                  <span className="text-muted-foreground text-right">{fmt(c)} XP, about {fmt(Math.ceil(c / AVG_XP))} messages, {multText}</span>
                </div>
                <div className="h-3.5 overflow-hidden rounded bg-muted">
                  <div className="h-full rounded bg-primary" style={{ width: `${w}%` }} />
                </div>
              </div>
            )
          })}
        </div>
      </section>
    </div>
  )
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-lg bg-muted/50 border border-border px-3 py-2.5">
      <div className="text-lg font-semibold">{value}</div>
      <div className="text-xs text-muted-foreground">{label}</div>
    </div>
  )
}
