import Link from "next/link"
import { Gate, Notice, When, Who, button, field } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"
import { canSee, isStaff } from "@/lib/wiki-permissions"
import { allPages } from "@/lib/wiki-pages"
import { getBlocks, getProposals, storeReady } from "@/lib/wiki-store"
import { block } from "@/lib/wiki-actions"

export default async function Suggestions({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { level } = await getViewer()
  if (level === "public") return <Gate title="Suggestions" need="member" next="/wiki/review" />
  // only list suggestions for pages this viewer can read
  const pages = new Map((await allPages()).filter((p) => canSee(p.access, level)).map((p) => [p.slug.join("/"), p]))
  const proposals = (await getProposals()).filter((p) => pages.has(p.slug))
  const open = proposals.filter((p) => p.status === "open")
  const closed = proposals.filter((p) => p.status !== "open").slice(0, 30)
  const blocks = isStaff(level) && storeReady() ? Object.entries(await getBlocks()) : []

  const list = (items: typeof proposals) => (
    <ul className="space-y-2">
      {items.map((p) => (
        <li key={p.id} className="rounded-lg border border-border bg-card/40 p-3 text-sm">
          <Link className="font-medium text-primary hover:underline" href={`/wiki/review/${p.id}`}>{p.message}</Link>
          <div className="text-muted-foreground">{pages.get(p.slug)!.title} · {p.status} · <Who author={p.author} /> · <When at={p.at} /></div>
        </li>
      ))}
    </ul>
  )

  return (
    <>
      <h1 className="mb-4 text-2xl font-bold">Suggestions</h1>
      <Notice error={(await searchParams).error} />
      {open.length ? list(open) : <p className="text-sm text-muted-foreground">Nothing is waiting for review.</p>}
      {closed.length ? <><h2 className="mt-6 mb-3 font-semibold">Closed</h2>{list(closed)}</> : null}
      {isStaff(level) ? (
        <section className="mt-8 space-y-3">
          <h2 className="font-semibold">Blocked from editing</h2>
          {blocks.map(([id, b]) => (
            <form key={id} action={block} className="flex flex-wrap items-center gap-3 text-sm">
              <input type="hidden" name="userId" value={id} /><input type="hidden" name="unblock" value="1" />
              <span className="flex-1">{b.name}: {b.reason}{b.until ? <> (until <When at={b.until} />)</> : null}</span>
              <button className={button}>Unblock</button>
            </form>
          ))}
          <form action={block} className="space-y-2">
            <input name="userId" required inputMode="numeric" aria-label="Discord user ID" placeholder="Discord user ID" className={field} />
            <input name="name" maxLength={60} aria-label="Name" placeholder="Name" className={field} />
            <input name="reason" maxLength={200} aria-label="Reason" placeholder="Reason" className={field} />
            <input name="days" type="number" min={0} aria-label="Days" placeholder="Days (blank for no end date)" className={field} />
            <button className={button}>Block editing</button>
          </form>
        </section>
      ) : null}
    </>
  )
}
