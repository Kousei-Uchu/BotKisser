"use client"

import { useEffect, useState } from "react"

type Rev = { id: string; at: string; message: string; author?: { username?: string; globalName?: string | null; id?: string } }

export function WikiEditor({ slug }: { slug: string }) {
  const [loading, setLoading] = useState(true)
  const [content, setContent] = useState("")
  const [message, setMessage] = useState("")
  const [status, setStatus] = useState("")
  const [history, setHistory] = useState<Rev[]>([])
  const [title, setTitle] = useState("")
  const [base, setBase] = useState<string | null>(null)
  const [loadError, setLoadError] = useState("")

  async function load() {
    setLoading(true)
    const res = await fetch(`/api/wiki/edit?slug=${encodeURIComponent(slug)}`, { cache: "no-store" }).catch(() => null)
    const data = await res?.json().catch(() => null)
    if (!res?.ok || !data) { setLoadError(data?.error || "Couldn't load this page."); setLoading(false); return }
    setBase(data.override?.revisionId || null)
    setTitle(data.page?.title || slug)
    setContent(data.override?.content || data.page?.source || "")
    setHistory(data.history || [])
    setLoading(false)
  }

  useEffect(() => { load() }, [slug])

  async function save() {
    setStatus("Saving...")
    const res = await fetch("/api/wiki/edit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slug, content, message, baseRevisionId: base }),
    }).catch(() => null)
    const data = (await res?.json().catch(() => null)) || {}
    if (!res?.ok) { setStatus(data.error || "Save failed"); return }
    setStatus(`Saved revision ${String(data.revision?.id || "").slice(0, 8)}`)
    setMessage("")
    await load()
  }

  if (loading) return <p className="text-muted-foreground">Loading editor...</p>
  if (loadError) return <p role="alert" className="text-foreground">{loadError}</p>
  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Wiki editor</p>
          <h1 className="mt-2 text-3xl font-bold">Edit: {title}</h1>
          <p className="mt-2 text-sm text-muted-foreground">Markdown editor with Discord-attributed revision history. Core The Den / Botkisser / ARG pages are permission-locked.</p>
        </div>
        <a href={slug === "home" ? "/wiki" : `/wiki/${slug}`} className="shrink-0 inline-flex items-center rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground hover:bg-muted/60">View page</a>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm font-medium">Edit summary</span>
            <input value={message} onChange={(e) => setMessage(e.target.value)} placeholder="What changed?" className="mt-1 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm" />
          </label>
          <label className="block">
            <span className="text-sm font-medium">Markdown content</span>
            <textarea value={content} onChange={(e) => setContent(e.target.value)} className="mt-1 w-full min-h-[420px] rounded-lg border border-border bg-background p-3 font-mono text-sm" />
          </label>
          <div className="flex items-center gap-3">
            <button onClick={save} className="inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground">Save revision</button>
            <span className="text-sm text-muted-foreground">{status}</span>
          </div>
        </div>

        <aside className="border border-border rounded-xl bg-card/40 p-4">
          <h2 className="font-semibold">Revision history</h2>
          <p className="text-xs text-muted-foreground mt-1">Git-style history (newest first).</p>
          <div className="mt-4 space-y-3">
            {history.length ? history.map((rev) => (
              <div key={rev.id} className="border border-border rounded-lg p-3">
                <div className="text-sm font-medium">{rev.author?.globalName || rev.author?.username || "Unknown"}</div>
                <div className="text-xs text-muted-foreground">{new Date(rev.at).toLocaleString()}</div>
                <div className="text-sm mt-1">{rev.message || "Update page"}</div>
                <div className="text-xs text-muted-foreground mt-1 font-mono">{rev.id.slice(0, 8)}</div>
              </div>
            )) : <p className="text-sm text-muted-foreground">No revisions yet.</p>}
          </div>
        </aside>
      </div>
    </div>
  )
}
