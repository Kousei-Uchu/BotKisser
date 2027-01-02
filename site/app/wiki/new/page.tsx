import { Gate, Notice, button, field } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"
import { createPage } from "@/lib/wiki-actions"

export default async function NewPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  if ((await getViewer()).level === "public") return <Gate title="New page" need="member" next="/wiki/new" />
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
    </>
  )
}
