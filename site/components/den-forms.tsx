"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { Navigation } from "@/components/navigation"

type Question = { id: string; type: string; label: string; required?: boolean; placeholder?: string; maxLength?: number; validation?: string; options?: string[]; description?: string; published?: boolean }
type FormDef = { id: string; name: string; description?: string; questions: Question[] }
type Status = { connected: boolean; entry?: { status: string; submittedAt: string; decidedAt?: string } | null; user?: { id: string; username: string }; application?: { status: string; submittedAt: string; answers: Record<string, string> } | null }

const FALLBACK_FORM: FormDef = {
  id: "den-application",
  name: "Den Application",
  description: "Main Den application / verification form.",
  questions: [
    { id:"preferredName", type:"text", label:"What's your preferred name?", required:true, description:"The name you'd like us to use for you.", published:true },
    { id:"pronouns", type:"text", label:"What pronouns do you feel comfortable with?", required:true, description:"e.g. they/them, she/her, he/him.", published:true },
    { id:"redditUsername", type:"text", label:"What is your Reddit username? Include 'u/' (optional)", required:false, placeholder:"u/yourname", validation:"reddit", description:"Optional. Include u/ if you provide it.", published:true },
    { id:"pronounsPage", type:"text", label:"Please link your pronouns page (optional)", required:false, placeholder:"https://en.pronouns.page/...", validation:"url", description:"Optional link to a pronouns page.", published:true },
    { id:"about", type:"textarea", label:"Tell me about you!", required:true, maxLength:1024, description:"A short intro about you. Max 1024 characters.", published:true },
    { id:"age", type:"text", label:"How old are you?", required:true, validation:"age", description:"Used for age-role placement and safety checks. Not shown publicly.", published:false },
    { id:"birthday", type:"text", label:"Birthday? Format DD/MM/YYYY (optional)", required:false, placeholder:"DD/MM/YYYY", validation:"birthday", description:"Optional. If provided, it must match your age. Not shown publicly.", published:false },
    { id:"favouriteQuote", type:"text", label:"Favourite quote (optional)", required:false, description:"Optional. A quote you like.", published:true },
    { id:"fursonaName", type:"text", label:"Fursona's name?", required:true, description:"Your fursona/character name.", published:true },
    { id:"fursonaSpecies", type:"text", label:"Fursona species?", required:true, description:"Your fursona/character species.", published:true },
    { id:"aboutFursona", type:"textarea", label:"About your fursona?", required:true, maxLength:1024, description:"A short description of your fursona. Max 1024 characters.", published:true },
    { id:"joinGoals", type:"text", label:"What are you hoping to get out of joining?", required:true, description:"Helps staff understand what you're looking for. Not shown publicly.", published:false },
    { id:"discoverySource", type:"text", label:"Where did you find out about us? (optional)", required:false, description:"Optional. Helps us know where people find The Den. Not shown publicly.", published:false },
    { id:"timezone", type:"timezone", label:"What timezone are you in? (optional)", required:false, description:"Optional. Used for debrief/timezone features. Shown on your intro as 'My Timezone' if you provide it.", published:true },
  ],
}

const formPath = (id: string) =>
  id === "den-application" ? "/verify" : id === "ban-appeal" || id === "moderator-application" ? `/${id}` : `/forms/${encodeURIComponent(id)}`

function FormTabs({ current, forms }: { current: string; forms: FormDef[] }) {
  return (
    <nav className="flex flex-wrap gap-2 text-sm" aria-label="Forms">
      {forms.map(({ id, name }) => (
        <a key={id} href={formPath(id)} aria-current={current === id ? "page" : undefined} className={`px-3 py-1.5 rounded-lg border ${current === id ? "border-primary text-foreground bg-primary/10" : "border-border text-muted-foreground"}`}>{name}</a>
      ))}
    </nav>
  )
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

export function DenForms({ formId }: { formId: string }) {
  const [status, setStatus] = useState<Status | null>(null)
  const [msg, setMsg] = useState("")
  const [form, setForm] = useState<Record<string, string>>({})
  const [formDef, setFormDef] = useState<FormDef>(FALLBACK_FORM)
  const [saving, setSaving] = useState(false)
  const [prefilled, setPrefilled] = useState(false)
  const [rulesAgreed, setRulesAgreed] = useState(false)
  const [forms, setForms] = useState<FormDef[]>([])
  const [missing, setMissing] = useState(false)
  const [assisted, setAssisted] = useState(false)
  const [assistedTargetId, setAssistedTargetId] = useState("")
  const [assistedTargetName, setAssistedTargetName] = useState("")

  // The form loads after the page does, so jump to #timezone once it exists
  const jumped = useRef(false)
  useEffect(() => {
    const el = window.location.hash === "#timezone" && !jumped.current && document.getElementById("timezone")
    if (el) { el.scrollIntoView(); jumped.current = true }
  })

  async function load() {
    const [sr, fr] = await Promise.all([
      fetch(`/api/linked-roles/status?form=${encodeURIComponent(formId)}`, { cache: "no-store" }),
      fetch("/api/forms", { cache: "no-store" }).catch(() => null),
    ])
    const s = await sr.json()
    setStatus(s)
    const data = fr && fr.ok ? await fr.json().catch(() => null) : null
    const open: FormDef[] = (data?.forms || []).filter((x: any) => x.enabled !== false)
    setForms(open)
    const f = open.find((x) => x.id === formId)
    if (f && Array.isArray(f.questions)) setFormDef(f)
    // never show a different form in place of the one asked for
    else if (data || formId !== "den-application") setMissing(true)
    // Prefill from existing application if present
    if (formId === "den-application" && s?.application?.answers && !(new URLSearchParams(window.location.search).get('assisted'))) {
      setForm(prev => ({ ...s.application.answers, ...prev }))
    }
  }
  useEffect(() => { load() }, [])

  useEffect(() => {
    if (formId !== "den-application" || !status?.connected || prefilled) return
    ;(async () => {
      try {
        const r = await fetch("/api/linked-roles/prefill", { cache: "no-store" })
        const d = await r.json()
        if (d?.ok && d.answers) {
          setForm(prev => {
            const next = { ...prev }
            // Don't overwrite values already loaded from application
            for (const [k, v] of Object.entries(d.answers as Record<string, string>)) {
              if (!next[k] && typeof v === "string") next[k] = v
            }
            return next
          })
          if (!status?.application) setMsg("Loaded your previous intro answers — you can review and update them.")
        }
      } catch {}
      setPrefilled(true)
    })()
  }, [status?.connected, prefilled])

  function validateBeforeSubmit(): string | null {
    const looksLikeDefault = "preferredName" in form || "aboutFursona" in form
    if (looksLikeDefault) {
      if (form.birthday && form.age) {
        const m = form.birthday.match(/^(\d{2})\/(\d{2})\/(\d{4})$/)
        const ageNum = parseInt(form.age, 10)
        if (m && !Number.isNaN(ageNum)) {
          const dd = parseInt(m[1],10), mm = parseInt(m[2],10)-1, yy = parseInt(m[3],10)
          const dob = new Date(Date.UTC(yy, mm, dd))
          if (!Number.isNaN(dob.getTime())) {
            const now = new Date()
            let calc = now.getUTCFullYear() - dob.getUTCFullYear()
            const before = (now.getUTCMonth() < dob.getUTCMonth()) || (now.getUTCMonth() === dob.getUTCMonth() && now.getUTCDate() < dob.getUTCDate())
            if (before) calc -= 1
            if (calc !== ageNum) return `Birthday and age don't match (birthday implies age ${calc}). Please check both.`
          }
        }
      }
    }
    return null
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setMsg("")
    const err = validateBeforeSubmit()
    if (err) { setMsg(err); return }
    if (isDenApp && !assisted && !isAccepted && !isPending && !rulesAgreed) { setMsg("Please read and agree to the rules before applying."); return }
    if (assisted && !assistedTargetId.trim()) { setMsg("Enter the member's Discord user ID."); return }
    setSaving(true)
    const payload: any = Object.fromEntries(formDef.questions.filter(q => form[q.id]).map(q => [q.id, form[q.id]]))
    payload.__formId = formId
    if (assisted) { payload.__assistedTargetId = assistedTargetId; payload.__assistedTargetName = assistedTargetName }
    const r = await fetch("/api/linked-roles/submit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }).catch(() => null)
    if (!r) { setMsg("Couldn't reach the server. Your answers are still here, so try again."); setSaving(false); return }
    const d = await r.json().catch(() => ({}))
    if (!r.ok) { setMsg(d.error || "Failed to submit"); setSaving(false); return }
    setMsg(d.edited ? "Saved. Your intro will be updated shortly (no staff review needed for edits)." : (formId === 'ban-appeal' ? "Ban appeal submitted. Staff will review it." : assisted ? "Submitted for that member." : "Submitted. Staff will review your application."))
    await load()
    setSaving(false)
  }

  const connected = !!status?.connected
  const app = status?.application
  const isDenApp = formId === "den-application"
  const isAccepted = isDenApp && app?.status === "accepted"
  const isPending = isDenApp && (app?.status === "submitted" || app?.status === "interview")
  const set = (k: string) => (v: string) => setForm(prev => ({ ...prev, [k]: v }))

  const formTitle = isAccepted ? "Edit your intro" : (formDef.name || "Application")
  const submitLabel = isAccepted ? "Save changes" : (isPending ? "Update application" : (formId === "ban-appeal" ? "Submit appeal" : "Submit application"))

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den</p>
        <h1 className="mt-3 text-4xl font-bold tracking-[-1px]">The Den Forms</h1>
        
        {!connected ? (
          <div className="mt-8 space-y-6">
            <div className="border border-border rounded-xl bg-card/40 p-6">
              <h2 className="text-xl font-semibold">Connect Discord</h2>
              <p className="mt-2 text-muted-foreground">We use Discord to confirm who you are. Then you can apply, edit your intro, apply to moderate or appeal a ban.</p>
              <a href={`/api/linked-roles?next=${encodeURIComponent(formPath(formId))}`} className="mt-4 inline-flex items-center justify-center rounded-lg bg-[#5865F2] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#4752C4] transition-colors">Connect Discord</a>
            </div>
          </div>
        ) : (
          <div className="mt-8 space-y-6">
            <p className="text-sm text-muted-foreground">Signed in as <span className="text-foreground font-medium">{status?.user?.username}</span></p>
            <FormTabs current={formId} forms={forms} />

            {missing && <p role="alert" className="text-muted-foreground">This form isn't available right now.</p>}

            {isDenApp && !assisted && app && (
              <div className="border border-border rounded-xl bg-card/40 p-6">
                <h2 className="text-xl font-semibold">Application status</h2>
                <p className="mt-2 text-muted-foreground">Status: <span className="text-foreground font-medium capitalize">{app.status}</span></p>
                <p className="text-sm text-muted-foreground mt-1">Submitted {new Date(app.submittedAt).toLocaleString()}{(app as any).editedAt ? ` · Last edited ${new Date((app as any).editedAt).toLocaleString()}` : ""}</p>
                {isAccepted && <p className="text-sm text-muted-foreground mt-2">You can edit your intro below. Edits update your existing intro message and do not notify staff.</p>}
                {isPending && <p className="text-sm text-muted-foreground mt-2">You can update your application below while it is pending.</p>}
              </div>
            )}

            {!isDenApp && !assisted && status?.entry && (
              <div className="border border-border rounded-xl bg-card/40 p-6">
                <h2 className="text-xl font-semibold">Your last submission</h2>
                <p className="mt-2 text-muted-foreground">Status: <span className="text-foreground font-medium capitalize">{status.entry.status}</span></p>
                <p className="text-sm text-muted-foreground mt-1">Submitted {new Date(status.entry.submittedAt).toLocaleString()}{status.entry.decidedAt ? ` · Decided ${new Date(status.entry.decidedAt).toLocaleString()}` : ""}</p>
                <p className="text-sm text-muted-foreground mt-2">Sending the form again replaces it.</p>
              </div>
            )}

            {!missing && formDef.id === formId && ( !isDenApp || assisted || !app || app.status === "denied" || isAccepted || isPending) && (
              <form onSubmit={submit} className="border border-border rounded-xl bg-card/40 p-6 space-y-4">
                <h2 className="text-xl font-semibold">{formTitle}</h2>
                {formDef.description ? <p className="text-sm text-muted-foreground -mt-2">{formDef.description}</p> : null}
                <p className="text-xs text-muted-foreground">Fields marked <span className="text-foreground">*</span> are required. Fields marked <span className="text-foreground">Public</span> may appear on your intro in The Den. Fields marked <span className="text-foreground">Private</span> are for staff/review only.</p>

                {isDenApp && !assisted && !isAccepted && !isPending && (
                  <div className="rounded-lg border border-border bg-background/60 p-4 space-y-3">
                    <h3 className="font-medium text-foreground">Rules</h3>
                    <p className="text-sm text-muted-foreground">Please read the <a href="/#rules" className="underline text-foreground" target="_blank" rel="noreferrer">Den Rules</a> before applying. By applying, you agree to follow them.</p>
                    <label className="flex items-start gap-2 text-sm text-muted-foreground">
                      <input type="checkbox" checked={rulesAgreed} onChange={e => setRulesAgreed(e.target.checked)} className="mt-1" />
                      <span>I have read and agree to the Den Rules.</span>
                    </label>
                  </div>
                )}

                {formDef.questions.map((q) => {
                  const published = q.published === true;
                  const priv = q.published === false;
                  const badge = published ? <span className="ml-2 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded border border-emerald-500/40 text-emerald-400">Public</span> : priv ? <span className="ml-2 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded border border-amber-500/40 text-amber-400">Private</span> : null;
                  const label = <span className="text-sm font-medium text-foreground">{q.label}{q.required ? " *" : ""}{badge}</span>;
                  const desc = q.description ? <p className="mt-1 text-xs text-muted-foreground">{q.description}</p> : null;
                  return (
                    <div key={q.id}>
                      {q.type === "textarea" ? (
                        <label className="block">
                          {label}
                          {desc}
                          <textarea value={form[q.id] || ""} onChange={e => set(q.id)(e.target.value)} maxLength={q.maxLength || undefined} placeholder={q.placeholder} required={!!q.required} className="mt-1 w-full min-h-[120px] rounded-lg border border-border bg-background px-3 py-2 text-sm" />
                        </label>
                      ) : q.type === "timezone" ? (
                        <div id={q.id === "timezone" ? "timezone" : undefined} className="block scroll-mt-24">
                          {label}
                          {desc}
                          <div className="mt-2"><TimezonePicker value={form[q.id] || ""} onChange={set(q.id)} /></div>
                          {q.required ? <input tabIndex={-1} autoComplete="off" style={{opacity:0,height:0,position:"absolute"}} value={form[q.id] || ""} onChange={()=>{}} required /> : null}
                        </div>
                      ) : q.type === "checkbox" ? (
                        <label className="flex items-start gap-2">
                          <input type="checkbox" checked={form[q.id] === "Yes"} onChange={e => set(q.id)(e.target.checked ? "Yes" : "")} required={!!q.required} className="mt-1" />
                          <span>{label}{desc}</span>
                        </label>
                      ) : q.type === "select" ? (
                        <label className="block">
                          {label}
                          {desc}
                          <select value={form[q.id] || ""} onChange={e => set(q.id)(e.target.value)} required={!!q.required} className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm">
                            <option value="">Select...</option>
                            {(q.options || []).map(o => <option key={o} value={o}>{o}</option>)}
                          </select>
                        </label>
                      ) : (
                        <label className="block">
                          {label}
                          {desc}
                          <input
                            type={q.validation === 'age' || q.type === 'number' ? 'number' : (q.validation === 'url' ? 'url' : 'text')}
                            inputMode={q.validation === 'age' ? 'numeric' : undefined}
                            min={(q as any).min ?? (q.validation === 'age' ? 13 : undefined)}
                            max={(q as any).max ?? (q.validation === 'age' ? 120 : undefined)}
                            pattern={q.validation === 'birthday' ? '\\d{2}/\\d{2}/\\d{4}' : (q.validation === 'reddit' ? '.*u/.*' : undefined)}
                            value={form[q.id] || ""}
                            onChange={e => set(q.id)(e.target.value)}
                            placeholder={q.placeholder || (q.validation === 'birthday' ? 'DD/MM/YYYY' : q.validation === 'reddit' ? 'u/username' : undefined)}
                            maxLength={q.maxLength || undefined}
                            required={!!q.required}
                            className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
                          />
                          {q.validation === 'birthday' && <span className="mt-1 block text-xs text-muted-foreground">Format: DD/MM/YYYY</span>}
                          {q.validation === 'reddit' && <span className="mt-1 block text-xs text-muted-foreground">Must include <code>u/</code></span>}
                          {q.validation === 'url' && <span className="mt-1 block text-xs text-muted-foreground">Must be a https:// link</span>}
                        </label>
                      )}
                    </div>
                  )
                })}
                <details open={assisted} className="text-sm text-muted-foreground">
                  <summary className="cursor-pointer">Filling this in for someone else? (staff)</summary>
                  <div className="mt-3">
                <div className="rounded-lg border border-border bg-background/60 p-4 space-y-3">
                  <label className="flex items-start gap-2 text-sm text-muted-foreground">
                    <input type="checkbox" checked={assisted} onChange={e => { setAssisted(e.target.checked); setForm(e.target.checked ? {} : (app?.answers || {})) }} className="mt-1" />
                    <span><span className="text-foreground font-medium">Staff assisted mode (Admin+)</span>: fill this out for someone else.</span>
                  </label>
                  {assisted && (
                    <div className="grid sm:grid-cols-2 gap-3">
                      <label className="block">
                        <span className="text-sm font-medium text-foreground">Target Discord User ID *</span>
                        <input value={assistedTargetId} onChange={e=>setAssistedTargetId(e.target.value)} placeholder="e.g. 123456789012345678" className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
                      </label>
                      <label className="block">
                        <span className="text-sm font-medium text-foreground">Target name (optional)</span>
                        <input value={assistedTargetName} onChange={e=>setAssistedTargetName(e.target.value)} placeholder="Display name / username" className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
                      </label>
                      <p className="text-xs text-muted-foreground sm:col-span-2">Only Admin+ users can submit in assisted mode. The submission will be recorded for the target user.</p>
                    </div>
                  )}
                </div>
                  </div>
                </details>
                <div className="flex flex-wrap items-center gap-3">
                  <button disabled={saving} className="inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-50">{saving ? "Saving..." : submitLabel}</button>
                  <span role="status" className="text-sm text-foreground">{msg}</span>
                </div>
              </form>
            )}
          </div>
        )}
      </div>
    </main>
  )
}
