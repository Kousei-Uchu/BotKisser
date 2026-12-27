import { wikiPages } from "@/content/wiki-data"
import { getWikiUser } from "@/lib/wiki-auth"
import { WikiMarkdown } from "@/components/wiki-markdown"
import Link from "next/link"

function levelFromUser(user: any) {
  if (!user || !user.guildMember) return "public"
  if (user.permissionLevel === "Aspen Only" || user.permissionLevel === "Admin") return "admin"
  if (user.permissionLevel === "Mod") return "staff"
  return "member"
}
function canSee(access: string, level: string) {
  const order = ["public", "member", "staff", "admin"]
  return order.indexOf(level) >= order.indexOf(access)
}

export default async function WikiHome() {
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const page = wikiPages.find((p) => p.slug.length === 0)
  if (!page || !canSee(page.access, level)) {
    return <div className="text-muted-foreground">Access denied.</div>
  }
  return (
    <article>
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[1.4px] text-muted-foreground uppercase">{page.group}</p>
          <p className="mt-2 text-sm text-muted-foreground">{page.summary}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className="rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">{page.access}</span>
          <Link href="/wiki/edit/home" className="inline-flex items-center rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground hover:bg-muted/60">Edit</Link>
        </div>
      </div>
      <WikiMarkdown body={page.body} />
    </article>
  )
}
