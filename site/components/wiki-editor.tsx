"use client"

import { useEffect, useState, useTransition } from "react"
import Link from "next/link"
import { saveEdit } from "@/lib/wiki-actions"
import { WikiMarkdown } from "@/components/wiki-markdown"
import { button, field } from "@/components/wiki-styles"

type Props = { slug: string; href: string; initial: string; baseId: string | null; publish: boolean }

export function WikiEditor({ slug, href, initial, baseId, publish }: Props) {
  const [content, setContent] = useState(initial)
  const [message, setMessage] = useState("")
  // the version this edit is based on; it moves forward if someone else saves first
  const [base, setBase] = useState({ id: baseId, content: initial })
  const [preview, setPreview] = useState(false)
  const [status, setStatus] = useState("")
  const [done, setDone] = useState(false)
  const [pending, start] = useTransition()
  const dirty = !done && content !== initial

  // stop a stray tab close from throwing away unsaved writing
  useEffect(() => {
    if (!dirty) return
    const warn = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])

  const save = () => start(async () => {
    const result = await saveEdit({ slug, content, message, baseId: base.id, baseContent: base.content })
    if (result.error) return setStatus(result.error)
    if (result.conflict) {
      setBase({ id: result.conflict.id, content: result.conflict.content })
      return setStatus("Someone changed the same lines while you were writing. Their version is below yours. Bring in what you need, then save again.")
    }
    setDone(true)
    setStatus(result.done === "proposed" ? "Suggestion sent. Staff will review it." : result.done === "merged" ? "Published, combined with another person's changes." : "Published.")
  })

  if (done) return <p role="status">{status} <Link className="text-primary hover:underline" href={href}>Back to the page</Link></p>
  return (
    <div className="space-y-3">
      <button type="button" className={button} aria-pressed={preview} onClick={() => setPreview(!preview)}>{preview ? "Keep editing" : "Preview"}</button>
      {preview ? <div className="rounded-lg border border-border p-4"><WikiMarkdown body={content} /></div>
        : <textarea aria-label="Page text" value={content} onChange={(e) => setContent(e.target.value)} className={`${field} min-h-[420px] font-mono`} />}
      {base.content !== initial ? <details open className="rounded-lg border border-border p-3"><summary className="cursor-pointer text-sm">Newer version</summary><pre className="mt-2 whitespace-pre-wrap text-xs">{base.content}</pre></details> : null}
      <input aria-label="Edit summary" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={200} placeholder="What did you change, and why?" className={field} />
      <button type="button" className={button} disabled={pending || content === base.content} onClick={save}>{pending ? "Saving…" : publish ? "Publish" : "Suggest edit"}</button>
      <p role="status" className="text-sm text-muted-foreground">{status}</p>
    </div>
  )
}
