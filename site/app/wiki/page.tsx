import { canEdit, canSee, levelFromUser } from "@/lib/wiki-permissions"
import { wikiPages } from "@/content/wiki-data"
import { getWikiUser } from "@/lib/wiki-auth"
import { getWikiPageOverride } from "@/lib/wiki-store"
import { WikiMarkdown } from "@/components/wiki-markdown"
import Link from "next/link"

export default async function WikiHome() {
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const page = wikiPages.find((p) => p.slug.length === 0)
  if (!page || !canSee(page.access, level)) {
    return <div className="text-muted-foreground">Access denied.</div>
  }
  const override = await getWikiPageOverride("").catch(() => null)
  return (
    <article>
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[1.4px] text-muted-foreground uppercase">{page.group}</p>
          <p className="mt-2 text-sm text-muted-foreground">{page.summary}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className="rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">{page.access}</span>
          {canEdit(page, level) && <Link href="/wiki/edit/home" className="inline-flex items-center rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground hover:bg-muted/60">Edit</Link>}
        </div>
      </div>
      <WikiMarkdown body={override?.content || page.body} />
    </article>
  )
}
