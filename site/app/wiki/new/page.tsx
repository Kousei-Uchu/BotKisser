import { Gate, Notice, button, field } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"
import { isStaff } from "@/lib/wiki-permissions"
import { getCustomPages } from "@/lib/wiki-store"
import { createPage, managePage } from "@/lib/wiki-actions"

export default async function NewPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { level } = await getViewer()
  if (level === "public") return <Gate title="New page" need="member" next="/wiki/new" />
  const deleted = isStaff(level) ? (await getCustomPages().catch(() => [])).filter((p) => p.deleted) : []
  return (
    <>
      <h1 className="mb-2 text-2xl font-bold">New page</h1>
      <p className="mb-4 text-sm text-muted-foreground">New pages go under Community, and every member can read and edit them. Check Search first in case the page already exists.</p>
      <Notice error={(await searchParams).error} />
      <form action={createPage} className="max-w-xl space-y-2">
        <input name="title" required maxLength={80} aria-label="Title" placeholder="Title" className={field} />
        <input name="summary" maxLength={160} aria-label="Summary" placeholder="One-line summary" className={field} />
        <button className={button}>Create and write</button>
      </form>
      {deleted.length ? (
        <section className="mt-8 space-y-2">
          <h2 className="font-semibold">Deleted pages</h2>
          {deleted.map((p) => (
            <form key={p.slug.join("/")} action={managePage} className="flex items-center gap-3 text-sm">
              <input type="hidden" name="slug" value={p.slug.join("/")} /><input type="hidden" name="what" value="restore" />
              <span>{p.title}</span><button className={button}>Restore</button>
            </form>
          ))}
        </section>
      ) : null}
    </>
  )
}
