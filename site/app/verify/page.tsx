"use client"

import { useEffect, useMemo, useState } from "react"
import { Navigation } from "@/components/navigation"

type Question = { id: string; type: string; label: string; required?: boolean; placeholder?: string; maxLength?: number; validation?: string; options?: string[] }
type FormDef = { id: string; name: string; description?: string; questions: Question[] }
type Status = { connected: boolean; user?: { id: string; username: string }; application?: { status: string; submittedAt: string; answers: Record<string, string> } | null }

const FALLBACK_FORM: FormDef = {
  id: "den-application",
  name: "Den Application",
  description: "Main Den application / verification form.",
  questions: [
    { id:"preferredName", type:"text", label:"What's your preferred name?", required:true },
    { id:"pronouns", type:"text", label:"What pronouns do you feel comfortable with?", required:true },
    { id:"redditUsername", type:"text", label:"What is your Reddit username? Include 'u/' (optional)", required:false, placeholder:"u/yourname", validation:"reddit" },
    { id:"pronounsPage", type:"text", label:"Please link your pronouns page (optional)", required:false, placeholder:"https://...", validation:"url" },
    { id:"about", type:"textarea", label:"Tell me about you! (max 1024 chars)", required:true, maxLength:1024 },
    { id:"age", type:"text", label:"How old are you?", required:true, validation:"age" },
    { id:"birthday", type:"text", label:"Birthday? Format DD/MM/YYYY (optional)", required:false, placeholder:"DD/MM/YYYY", validation:"birthday" },
    { id:"favouriteQuote", type:"text", label:"Favourite quote (optional)", required:false },
    { id:"fursonaName", type:"text", label:"Fursona's name?", required:true },
    { id:"fursonaSpecies", type:"text", label:"Fursona species?", required:true },
    { id:"aboutFursona", type:"textarea", label:"About your fursona? (max 1024 chars)", required:true, maxLength:1024 },
    { id:"joinGoals", type:"text", label:"What are you hoping to get out of joining?", required:true },
    { id:"discoverySource", type:"text", label:"Where did you find out about us? (optional)", required:false },
    { id:"timezone", type:"timezone", label:"What timezone are you in? (optional)", required:false },
  ],
}

function tzOffsetMinutes(zone: string, date = new Date()) {
  try {
    const dtf = new Intl.DateTimeFormat("en-US", { timeZone: zone, timeZoneName: "shortOffset", hour: "2-digit" })
    const part = dtf.formatToParts(date).find(p => p.type === "timeZoneName")?.value || "GMT"
    const m = part.match(/GMT([+-])(\d{1,2})(?::?(\d{2}))?/)
    if (!m) return 0
    const sign = m[1] === "-" ? -1 : 1
    return sign * (parseInt(m[2], 10) * 60 + parseInt(m[3] || "0", 10))
  } catch { return 0 }
}
function fmtOffset(mins: number) {
  const sign = mins < 0 ? "-" : "+"
  const a = Math.abs(mins)
  return `UTC${sign}${String(Math.floor(a / 60)).padStart(2, "0")}:${String(a % 60).padStart(2, "0")}`
}
function tzInfo(zone: string) {
  const now = new Date()
  const jan = new Date(Date.UTC(now.getUTCFullYear(), 0, 15, 12, 0, 0))
  const jul = new Date(Date.UTC(now.getUTCFullYear(), 6, 15, 12, 0, 0))
  const offNow = tzOffsetMinutes(zone, now)
  const offJan = tzOffsetMinutes(zone, jan)
  const offJul = tzOffsetMinutes(zone, jul)
  const dst = offJan !== offJul
  const time = new Intl.DateTimeFormat("en-GB", { timeZone: zone, hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).format(now)
  const date = new Intl.DateTimeFormat("en-CA", { timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit" }).format(now)
  return { zone, time, date, offset: fmtOffset(offNow), offsetMinutes: offNow, dst }
}

const TZ_GROUPS: Record<string, string[]> = {
  "Australia": ["Australia/Sydney", "Australia/Melbourne", "Australia/Brisbane", "Australia/Perth", "Australia/Adelaide", "Australia/Darwin", "Australia/Hobart"],
  "New Zealand / Pacific": ["Pacific/Auckland", "Pacific/Fiji", "Pacific/Guam", "Pacific/Honolulu"],
  "Asia": ["Asia/Tokyo", "Asia/Seoul", "Asia/Shanghai", "Asia/Hong_Kong", "Asia/Singapore", "Asia/Bangkok", "Asia/Jakarta", "Asia/Kolkata", "Asia/Dubai"],
  "Europe": ["Europe/London", "Europe/Dublin", "Europe/Paris", "Europe/Berlin", "Europe/Madrid", "Europe/Rome", "Europe/Amsterdam", "Europe/Stockholm", "Europe/Athens", "Europe/Helsinki", "Europe/Moscow"],
  "North America": ["America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Phoenix", "America/Anchorage", "America/Toronto", "America/Vancouver", "America/Mexico_City"],
  "South America": ["America/Sao_Paulo", "America/Argentina/Buenos_Aires", "America/Santiago", "America/Bogota", "America/Lima"],
  "Africa / Middle East": ["Africa/Johannesburg", "Africa/Cairo", "Africa/Lagos", "Africa/Nairobi", "Asia/Jerusalem", "Asia/Riyadh"],
}

function TimezonePicker({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [mode, setMode] = useState<"iana" | "region" | "privacy">("iana")
  const [query, setQuery] = useState("")
  const [nowTick, setNowTick] = useState(0)
  const zones = useMemo(() => {
    try { return (Intl as any).supportedValuesOf ? (Intl as any).supportedValuesOf("timeZone") as string[] : Object.values(TZ_GROUPS).flat() } catch { return Object.values(TZ_GROUPS).flat() }
  }, [])
  useEffect(() => { const t = setInterval(() => setNowTick(x => x + 1), 1000); return () => clearInterval(t) }, [])
  useEffect(() => {
    if (!value) {
      try { onChange(Intl.DateTimeFormat().resolvedOptions().timeZone) } catch {}
    }
  }, []) // eslint-disable-line

  const info = useMemo(() => { try { return value ? tzInfo(value) : null } catch { return null } }, [value, nowTick])
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    const list = zones
    return (q ? list.filter(z => z.toLowerCase().includes(q)) : list).slice(0, 200)
  }, [zones, query])

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        {(["iana","region","privacy"] as const).map(m => (
          <button key={m} type="button" onClick={() => setMode(m)} className={`px-3 py-1.5 rounded-lg text-sm border ${mode===m ? "border-primary text-foreground bg-primary/10" : "border-border text-muted-foreground"}`}>
            {m === "iana" ? "IANA timezone" : m === "region" ? "Country/region" : "Privacy mode"}
          </button>
        ))}
        <button type="button" onClick={() => { try { onChange(Intl.DateTimeFormat().resolvedOptions().timeZone) } catch {} }} className="px-3 py-1.5 rounded-lg text-sm border border-border text-muted-foreground">Auto-detect</button>
      </div>

      {info && (
        <div className="rounded-lg border border-border bg-background/60 p-3 text-sm">
          <div className="font-medium text-foreground">{info.zone}</div>
          <div className="text-muted-foreground mt-1">Current time: <span className="text-foreground">{info.date} {info.time}</span></div>
          <div className="text-muted-foreground">UTC offset: <span className="text-foreground">{info.offset}</span></div>
          <div className="text-muted-foreground">DST / time shift: <span className="text-foreground">{info.dst ? "Yes (offset changes during the year)" : "No (fixed offset year-round)"}</span></div>
        </div>
      )}

      {mode === "iana" && (
        <div className="space-y-2">
          <input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search timezone (e.g. Sydney, America/New_York)" className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
          <select value={value} onChange={e => onChange(e.target.value)} className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm">
            <option value="">Select timezone...</option>
            {filtered.map(z => <option key={z} value={z}>{z}</option>)}
          </select>
        </div>
      )}

      {mode === "region" && (
        <div className="space-y-2">
          {Object.entries(TZ_GROUPS).map(([group, list]) => (
            <details key={group} className="rounded-lg border border-border bg-background/40 p-2">
              <summary className="cursor-pointer text-sm text-foreground">{group}</summary>
              <div className="mt-2 flex flex-wrap gap-2">
                {list.map(z => (
                  <button key={z} type="button" onClick={() => onChange(z)} className={`px-2 py-1 rounded border text-xs ${value===z?"border-primary text-foreground":"border-border text-muted-foreground"}`}>{z.split("/").slice(-1)[0].replace(/_/g," ")}</button>
                ))}
              </div>
            </details>
          ))}
        </div>
      )}

      {mode === "privacy" && (
        <PrivacyTimezonePicker onPick={onChange} />
      )}

      <input type="hidden" value={value} readOnly />
    </div>
  )
}

function PrivacyTimezonePicker({ onPick }: { onPick: (z: string) => void }) {
  const [hour, setHour] = useState("")
  const [dst, setDst] = useState("any")
  const zones = useMemo(() => {
    try { return (Intl as any).supportedValuesOf ? (Intl as any).supportedValuesOf("timeZone") as string[] : Object.values(TZ_GROUPS).flat() } catch { return Object.values(TZ_GROUPS).flat() }
  }, [])
  const matches = useMemo(() => {
    if (hour === "") return []
    const targetHour = parseInt(hour, 10)
    if (Number.isNaN(targetHour)) return []
    return zones.filter(z => {
      try {
        const info = tzInfo(z)
        const h = parseInt(info.time.slice(0,2),10)
        const hourMatch = h === targetHour
        const dstMatch = dst === "any" ? true : dst === "yes" ? info.dst : !info.dst
        return hourMatch && dstMatch
      } catch { return false }
    }).slice(0, 80)
  }, [zones, hour, dst])

  return (
    <div className="space-y-2 rounded-lg border border-border p-3">
      <p className="text-sm text-muted-foreground">Privacy mode: pick by your current local time and whether your timezone uses DST/time shifts. No location needed.</p>
      <div className="grid sm:grid-cols-2 gap-2">
        <label className="block">
          <span className="text-xs text-muted-foreground">Your current hour (0-23)</span>
          <input value={hour} onChange={e=>setHour(e.target.value)} placeholder="e.g. 14" className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
        </label>
        <label className="block">
          <span className="text-xs text-muted-foreground">DST / time shift?</span>
          <select value={dst} onChange={e=>setDst(e.target.value)} className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm">
            <option value="any">Not sure / either</option>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
        </label>
      </div>
      {hour !== "" && (
        <div className="max-h-48 overflow-auto space-y-1">
          {matches.length ? matches.map(z => <button key={z} type="button" onClick={()=>onPick(z)} className="block w-full text-left px-2 py-1.5 rounded hover:bg-muted/60 text-sm text-muted-foreground">{z}</button>) : <p className="text-sm text-muted-foreground">No matches. Try a different hour.</p>}
        </div>
      )}
    </div>
  )
}

export default function VerifyPage() {
  const [status, setStatus] = useState<Status | null>(null)
  const [msg, setMsg] = useState("")
  const [form, setForm] = useState<Record<string, string>>({})
  const [formDef, setFormDef] = useState<FormDef>(FALLBACK_FORM)
  const [saving, setSaving] = useState(false)
  const [prefilled, setPrefilled] = useState(false)

  async function load() {
    const [sr, fr] = await Promise.all([
      fetch("/api/linked-roles/status", { cache: "no-store" }),
      fetch("/api/forms", { cache: "no-store" }).catch(() => null),
    ])
    setStatus(await sr.json())
    if (fr && fr.ok) {
      const data = await fr.json().catch(() => null)
      const f = data?.forms?.find((x: any) => x.id === "den-application" && x.enabled !== false) || data?.forms?.[0]
      if (f && Array.isArray(f.questions)) setFormDef(f)
    }
  }
  useEffect(() => { load() }, [])

  useEffect(() => {
    if (!status?.connected || prefilled) return
    ;(async () => {
      try {
        const r = await fetch("/api/linked-roles/prefill", { cache: "no-store" })
        const d = await r.json()
        if (d?.ok && d.answers) {
          setForm(prev => {
            const next = { ...prev }
            for (const [k, v] of Object.entries(d.answers as Record<string, string>)) {
              if (!next[k] && typeof v === "string") next[k] = v
            }
            return next
          })
          setMsg("Loaded your previous intro answers — you can review and update them.")
        }
      } catch {}
      setPrefilled(true)
    })()
  }, [status?.connected, prefilled])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setSaving(true); setMsg("")
    const r = await fetch("/api/linked-roles/submit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) })
    const d = await r.json().catch(() => ({}))
    if (!r.ok) { setMsg(d.error || "Failed to submit"); setSaving(false); return }
    setMsg("Submitted. You can close this page.")
    await load()
    setSaving(false)
  }

  const connected = !!status?.connected
  const app = status?.application
  const set = (k: string) => (v: string) => setForm(prev => ({ ...prev, [k]: v }))

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den</p>
        <h1 className="mt-3 text-4xl font-bold tracking-[-1px]">Connect Botkisser</h1>
        <p className="mt-3 text-muted-foreground">Connect your Discord account to Botkisser. This verifies your account and can give you the Botkisser Verified linked role.</p>
        <p className="mt-2 text-sm text-muted-foreground">Existing members can connect too. Connecting is separate from the Denmate role.</p>

        {!connected ? (
          <div className="mt-8 border border-border rounded-xl bg-card/40 p-6">
            <h2 className="text-xl font-semibold">Connect Discord</h2>
            <p className="mt-2 text-muted-foreground">We use Discord to confirm who you are and link your account to Botkisser.</p>
            <a href="/api/linked-roles" className="mt-4 inline-flex items-center justify-center rounded-lg bg-[#5865F2] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#4752C4] transition-colors">Connect Discord</a>
          </div>
        ) : (
          <div className="mt-8 space-y-6">
            <div className="border border-border rounded-xl bg-card/40 p-6">
              <h2 className="text-xl font-semibold">Connected</h2>
              <p className="mt-2 text-muted-foreground">Signed in as <span className="text-foreground font-medium">{status?.user?.username}</span> ({status?.user?.id}).</p>
              <p className="mt-2 text-sm text-muted-foreground">Your account is connected. If the Botkisser Verified linked role is configured, it should be available in Discord.</p>
            </div>

            {app && app.status !== "denied" ? (
              <div className="border border-border rounded-xl bg-card/40 p-6">
                <h2 className="text-xl font-semibold">Application status</h2>
                <p className="mt-2 text-muted-foreground">Status: <span className="text-foreground font-medium capitalize">{app.status}</span></p>
                <p className="text-sm text-muted-foreground mt-1">Submitted {new Date(app.submittedAt).toLocaleString()}</p>
              </div>
            ) : (
              <form onSubmit={submit} className="border border-border rounded-xl bg-card/40 p-6 space-y-4">
                <h2 className="text-xl font-semibold">{formDef.name || "Application"}</h2>
                {formDef.description ? <p className="text-sm text-muted-foreground -mt-2">{formDef.description}</p> : null}
                {formDef.questions.map((q) => (
                  <div key={q.id}>
                    {q.type === "textarea" ? (
                      <Area label={q.label + (q.required ? " *" : "")} value={form[q.id] || ""} onChange={set(q.id)} maxLength={q.maxLength} placeholder={q.placeholder} required={!!q.required} />
                    ) : q.type === "timezone" ? (
                      <div className="block">
                        <span className="text-sm font-medium text-foreground">{q.label}{q.required ? " *" : ""}</span>
                        <div className="mt-2"><TimezonePicker value={form[q.id] || ""} onChange={set(q.id)} /></div>
                        {q.required ? <input tabIndex={-1} autoComplete="off" style={{opacity:0,height:0,position:"absolute"}} value={form[q.id] || ""} onChange={()=>{}} required /> : null}
                      </div>
                    ) : q.type === "select" ? (
                      <label className="block">
                        <span className="text-sm font-medium text-foreground">{q.label}{q.required ? " *" : ""}</span>
                        <select value={form[q.id] || ""} onChange={e => set(q.id)(e.target.value)} required={!!q.required} className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm">
                          <option value="">Select...</option>
                          {(q.options || []).map(o => <option key={o} value={o}>{o}</option>)}
                        </select>
                      </label>
                    ) : (
                      <Field label={q.label + (q.required ? " *" : "")} value={form[q.id] || ""} onChange={set(q.id)} placeholder={q.placeholder} maxLength={q.maxLength} required={!!q.required} />
                    )}
                  </div>
                ))}
                <div className="flex items-center gap-3">
                  <button disabled={saving} className="inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-50">{saving ? "Submitting..." : "Submit"}</button>
                  <span className="text-sm text-muted-foreground">{msg}</span>
                </div>
              </form>
            )}
          </div>
        )}
      </div>
    </main>
  )
}

function Field({ label, value, onChange, placeholder, maxLength, required }: { label: string; value: string; onChange: (v: string) => void; placeholder?: string; maxLength?: number; required?: boolean }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-foreground">{label}</span>
      <input value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder} maxLength={maxLength} required={required} className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
    </label>
  )
}
function Area({ label, value, onChange, maxLength, placeholder, required }: { label: string; value: string; onChange: (v: string) => void; maxLength?: number; placeholder?: string; required?: boolean }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-foreground">{label}</span>
      <textarea value={value} onChange={e => onChange(e.target.value)} maxLength={maxLength} placeholder={placeholder} required={required} className="mt-1 w-full min-h-[120px] rounded-lg border border-border bg-background px-3 py-2 text-sm" />
    </label>
  )
}
