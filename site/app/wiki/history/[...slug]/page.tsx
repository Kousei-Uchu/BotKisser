import Link from "next/link"
import { Diff, Gate, Notice, PageTabs, When, Who, button, field } from "@/components/wiki-ui"
import { openPage } from "@/lib/wiki-view"
import { pageHref } from "@/lib/wiki-pages"
import { getHead, getHistory, hash } from "@/lib/wiki-store"
import { hideRevision, managePage, revert } from "@/lib/wiki-actions"

export default async function History({ params, searchParams }: { params: Promise<{ slug: string[] }>; searchParams: Promise<{ error?: string; rev?: string }> }) {
  const v = await openPage((await params).slug)
  const here = pageHref(v.slug, "history")
  if (!v.visible || !v.member) return <Gate title={v.page.title} need={v.visible ? "member" : v.page.access} next={here} />
  const { error, rev } = await searchParams
  const [all, head] = await Promise.all([getHistory(v.slug), getHead(v.slug)])
  const admin = v.level === "admin"
  const i = all.findIndex((r) => r.id === rev)
  const shown = i >= 0 && (admin || !all[i].hidden) ? all[i] : null
  const before = shown ? all.slice(i + 1).find((r) => !r.hidden)?.content ?? v.page.body : ""

  const restore = (id: string) => v.publish ? (
    <form action={revert}><input type="hidden" name="slug" value={v.slug} /><input type="hidden" name="id" value={id} /><button className={button}>Restore</button></form>
  ) : null

  return (
    <>
      <PageTabs slug={v.slug} active="history" canEdit={v.edit} canPublish={v.publish} />
      <h1 className="mb-4 text-2xl font-bold">History: {v.page.title}</h1>
      <Notice error={error} />
      {v.staff && head?.builtinHash && head.builtinHash !== hash(v.page.body)
        ? <Notice>The text in the repository has changed since this page was last edited here. Restore the original version to use the new text.</Notice> : null}
      {shown ? <section className="mb-6"><h2 className="font-semibold">Changes in “{shown.message}”</h2><Diff from={before} to={shown.content} /></section> : null}
      <ol className="space-y-2">
        {all.map((r) => r.hidden && !admin ? <li key={r.id} className="rounded-lg border border-border p-3 text-sm text-muted-foreground">Version hidden by an admin.</li> : (
          <li key={r.id} className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-card/40 p-3 text-sm">
            <div className="min-w-0 flex-1">
              <Link href={`${here}?rev=${r.id}`} className="font-medium text-primary hover:underline">{r.message}</Link>{r.hidden ? " (hidden)" : ""}
              <div className="text-muted-foreground"><Who author={r.author} /> · <When at={r.at} /> · <code>{r.id.slice(0, 8)}</code>{r.approvedBy ? <> · approved by <Who author={r.approvedBy} /></> : null}</div>
            </div>
            {r.id === head?.revisionId || r.hidden ? null : restore(r.id)}
            {admin && r.id !== head?.revisionId ? (
              <form action={hideRevision}><input type="hidden" name="slug" value={v.slug} /><input type="hidden" name="id" value={r.id} /><input type="hidden" name="hidden" value={r.hidden ? "0" : "1"} /><button className={button}>{r.hidden ? "Unhide" : "Hide"}</button></form>
            ) : null}
          </li>
        ))}
        <li className="flex items-center gap-3 rounded-lg border border-border p-3 text-sm"><span className="flex-1 text-muted-foreground">Original version from the repository</span>{head ? restore("repo") : null}</li>
      </ol>
      {v.staff && v.page.custom ? (
        <section className="mt-8 space-y-3">
          <h2 className="font-semibold">Manage page</h2>
          <form action={managePage} className="flex flex-wrap gap-2">
            <input type="hidden" name="slug" value={v.slug} /><input type="hidden" name="what" value="rename" />
            <input name="title" required maxLength={80} defaultValue={v.page.title} aria-label="New title" className={field} />
            <button className={button}>Rename</button>
          </form>
          <form action={managePage} className="flex flex-wrap items-center gap-3 text-sm">
            <input type="hidden" name="slug" value={v.slug} /><input type="hidden" name="what" value="delete" />
            <label className="flex items-center gap-2"><input type="checkbox" required /> Delete this page. Staff can restore it from New page.</label>
            <button className={button}>Delete</button>
          </form>
        </section>
      ) : null}
    </>
  )
}
