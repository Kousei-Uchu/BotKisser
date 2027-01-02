// Shared pieces of the wiki: identities, page tabs, diffs, discussion threads and gates.
import Link from "next/link"
import { button, field } from "@/components/wiki-styles"
import type { Author } from "@/lib/wiki-identity"
import type { Comment } from "@/lib/wiki-store"
import { diffText } from "@/lib/wiki-diff"
import { pageHref } from "@/lib/wiki-pages"
import { comment, deleteComment } from "@/lib/wiki-actions"

export { button, field }

export const When = ({ at }: { at: string }) => <time dateTime={at}>{at.slice(0, 16).replace("T", " ")} UTC</time>

export function Who({ author }: { author: Author }) {
  return (
    <span className="inline-flex items-center gap-1.5 align-middle" title={`@${author.username} · ${author.id}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={author.avatarUrl || "https://cdn.discordapp.com/embed/avatars/0.png"} alt="" width={20} height={20} className="h-5 w-5 rounded-full" />
      <span className="font-medium text-foreground" style={author.color ? { color: author.color } : undefined}>{author.globalName || author.username}</span>
      {author.level && author.level !== "member" ? <span className="rounded border border-border px-1 text-[10px] uppercase text-muted-foreground">{author.level}</span> : null}
    </span>
  )
}

export function Notice({ error, children }: { error?: string; children?: React.ReactNode }) {
  if (!error && !children) return null
  return <p role="alert" className="mb-4 rounded-lg border border-primary/40 bg-card/60 p-3 text-sm text-foreground">{error || children}</p>
}

export function Gate({ title, need, next }: { title: string; need: string; next: string }) {
  return (
    <div className="rounded-xl border border-border bg-card/50 p-6">
      <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Restricted</p>
      <h1 className="mt-2 text-2xl font-bold">{title}</h1>
      <p className="mt-3 text-muted-foreground">{need === "member" ? "This page is for members of The Den." : `This page is for ${need}.`}</p>
      <a href={`/api/auth/discord?next=${encodeURIComponent(next)}`} className="mt-4 inline-flex text-primary hover:underline">Sign in with Discord</a>
    </div>
  )
}

export function PageTabs({ slug, active, canEdit, canPublish }: { slug: string; active: "read" | "talk" | "edit" | "history" | "blame"; canEdit: boolean; canPublish: boolean }) {
  const tabs = [
    ["read", "Article", pageHref(slug)],
    ["talk", "Discussion", pageHref(slug, "talk")],
    ...(canEdit ? [["edit", canPublish ? "Edit" : "Suggest edit", pageHref(slug, "edit")]] : []),
    ["history", "History", pageHref(slug, "history")],
    ["blame", "Blame", pageHref(slug, "blame")],
  ]
  return (
    <nav aria-label="Page" className="mb-5 flex gap-1 overflow-x-auto border-b border-border">
      {tabs.map(([id, label, href]) => (
        <Link key={id} href={href} aria-current={id === active ? "page" : undefined}
          className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm ${id === active ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground"}`}>{label}</Link>
      ))}
    </nav>
  )
}

export function Diff({ from, to }: { from: string; to: string }) {
  const lines = diffText(from, to)
  const near = lines.map((_, i) => lines.slice(Math.max(0, i - 3), i + 4).some((l) => l.op !== "same"))
  if (!near.some(Boolean)) return <p className="text-sm text-muted-foreground">No differences.</p>
  return (
    <pre className="my-3 overflow-x-auto rounded-lg border border-border bg-card/40 p-3 text-xs leading-5">
      {lines.map((l, i) => near[i]
        ? <div key={i} className={`whitespace-pre-wrap ${l.op === "add" ? "bg-emerald-500/15" : l.op === "del" ? "bg-red-500/15" : "text-muted-foreground"}`}>{l.op === "add" ? "+ " : l.op === "del" ? "- " : "  "}{l.text}</div>
        : near[i - 1] ? <div key={i} className="text-muted-foreground">⋯</div> : null)}
    </pre>
  )
}

export function Thread({ thread, comments, back, viewerId, staff, canPost }: { thread: string; comments: Comment[]; back: string; viewerId?: string; staff: boolean; canPost: boolean }) {
  return (
    <section className="space-y-3">
      {comments.length ? null : <p className="text-sm text-muted-foreground">No messages yet.</p>}
      {comments.map((c) => (
        <div key={c.id} className="rounded-lg border border-border bg-card/40 p-3 text-sm">
          <div className="flex flex-wrap items-center gap-2 text-muted-foreground"><Who author={c.author} /><span className="text-xs"><When at={c.at} /></span>
            {canPost && (staff || viewerId === c.author.id) ? (
              <form action={deleteComment} className="ml-auto">
                <input type="hidden" name="thread" value={thread} /><input type="hidden" name="back" value={back} /><input type="hidden" name="id" value={c.id} />
                <button className="text-xs hover:text-primary">Delete</button>
              </form>
            ) : null}
          </div>
          <p className="mt-2 whitespace-pre-wrap break-words text-foreground/90">{c.text}</p>
        </div>
      ))}
      {canPost ? (
        <form action={comment} className="space-y-2">
          <input type="hidden" name="thread" value={thread} /><input type="hidden" name="back" value={back} />
          <textarea name="text" required maxLength={2000} aria-label="Message" placeholder="Write a message" className={`${field} min-h-24`} />
          <button className={button}>Post message</button>
        </form>
      ) : null}
    </section>
  )
}
