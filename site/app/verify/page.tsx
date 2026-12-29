"use client"

import { useEffect, useState } from "react"
import { Navigation } from "@/components/navigation"

type Status = { connected: boolean; user?: { id: string; username: string }; application?: { status: string; submittedAt: string; answers: Record<string, string> } | null }

export default function VerifyPage() {
  const [status, setStatus] = useState<Status | null>(null)
  const [msg, setMsg] = useState("")
  const [form, setForm] = useState({ preferredName: "", pronouns: "", age: "", about: "", goals: "", source: "" })
  const [saving, setSaving] = useState(false)

  async function load() {
    const r = await fetch("/api/linked-roles/status", { cache: "no-store" })
    setStatus(await r.json())
  }
  useEffect(() => { load() }, [])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setSaving(true); setMsg("")
    const r = await fetch("/api/linked-roles/submit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) })
    const d = await r.json().catch(() => ({}))
    if (!r.ok) { setMsg(d.error || "Failed to submit"); setSaving(false); return }
    setMsg("Application submitted. You can close this page.")
    await load()
    setSaving(false)
  }

  const connected = !!status?.connected
  const app = status?.application

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den</p>
        <h1 className="mt-3 text-4xl font-bold tracking-[-1px]">Connect Botkisser</h1>
        <p className="mt-3 text-muted-foreground">
          Connect your Discord account to Botkisser. This verifies your account and can give you the Botkisser Verified linked role.
        </p>
        <p className="mt-2 text-sm text-muted-foreground">
          Existing members can connect too. Connecting is separate from the Denmate role.
        </p>

        {!connected ? (
          <div className="mt-8 border border-border rounded-xl bg-card/40 p-6">
            <h2 className="text-xl font-semibold">Connect Discord</h2>
            <p className="mt-2 text-muted-foreground">We use Discord to confirm who you are and link your account to Botkisser.</p>
            <a href="/api/linked-roles" className="mt-4 inline-flex items-center justify-center rounded-lg bg-[#5865F2] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#4752C4] transition-colors">
              Connect Discord
            </a>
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
                {app.status === "submitted" && <p className="text-sm text-muted-foreground mt-3">Your application is waiting for staff review.</p>}
                {app.status === "accepted" && <p className="text-sm text-muted-foreground mt-3">Your application was accepted. (Denmate/role access is handled by the normal server process.)</p>}
                {app.status === "denied" && <p className="text-sm text-muted-foreground mt-3">Your application was not accepted this time. You can submit a new one if you want.</p>}
              </div>
            ) : (
              <form onSubmit={submit} className="border border-border rounded-xl bg-card/40 p-6 space-y-4">
                <h2 className="text-xl font-semibold">Application (optional)</h2>
                <p className="text-sm text-muted-foreground -mt-2">If you’re applying to join The Den, you can also submit this form. Denmate access is still handled by staff/the normal process.</p>
                <Field label="Preferred name *" value={form.preferredName} onChange={v => setForm({ ...form, preferredName: v })} />
                <Field label="Pronouns *" value={form.pronouns} onChange={v => setForm({ ...form, pronouns: v })} />
                <Field label="Age *" value={form.age} onChange={v => setForm({ ...form, age: v })} />
                <Area label="Tell us about yourself *" value={form.about} onChange={v => setForm({ ...form, about: v })} />
                <Area label="What are you hoping to get out of joining? *" value={form.goals} onChange={v => setForm({ ...form, goals: v })} />
                <Field label="Where did you find us? (optional)" value={form.source} onChange={v => setForm({ ...form, source: v })} />
                <div className="flex items-center gap-3">
                  <button disabled={saving} className="inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-50">{saving ? "Submitting..." : "Submit application"}</button>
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

function Field({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-foreground">{label}</span>
      <input value={value} onChange={e => onChange(e.target.value)} className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
    </label>
  )
}
function Area({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-foreground">{label}</span>
      <textarea value={value} onChange={e => onChange(e.target.value)} className="mt-1 w-full min-h-[120px] rounded-lg border border-border bg-background px-3 py-2 text-sm" />
    </label>
  )
}
