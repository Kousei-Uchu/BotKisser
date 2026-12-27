import { notFound } from "next/navigation"
import Link from "next/link"
import { wikiPages } from "@/content/wiki-data"
import { getWikiUser } from "@/lib/wiki-auth"
import { getWikiPageOverride } from "@/lib/wiki-store"
import { WikiMarkdown } from "@/components/wiki-markdown"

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

export default async function WikiPage({ params }: { params: Promise<{ slug: string[] }> }) {
  const { slug } = await params
  const page = wikiPages.find((p) => p.slug.join("/") === slug.join("/"))
  if (!page) notFound()
  const user = await getWikiUser()
  const level = levelFromUser(user)
  if (!canSee(page.access, level)) {
    return (
      <div className="border border-border rounded-xl bg-card/50 p-6">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Restricted</p>
        <h1 className="mt-2 text-2xl font-bold">{page.title}</h1>
        <p className="mt-3 text-muted-foreground">You don’t have access to this page. Required access: <span className="text-foreground">{page.access}</span>.</p>
        {page.accessNote ? <p className="mt-2 text-sm text-muted-foreground">{page.accessNote}</p> : null}
        <a href="/api/auth/discord" className="mt-4 inline-flex text-primary hover:underline">Sign in with Discord</a>
      </div>
    )
  }
  const override = await getWikiPageOverride(slug.join("/")).catch(() => null)
  const body = override?.content || page.body
  return (
    <article>
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-[1.4px] text-muted-foreground uppercase">{page.group}</p>
          <h1 className="mt-1 text-2xl font-bold tracking-[-0.3px] text-foreground">{page.title}</h1>
          <p className="mt-2 text-sm text-muted-foreground">{page.summary}</p>
          {override?.updatedAt ? <p className="mt-1 text-xs text-muted-foreground">Last edited {new Date(override.updatedAt).toLocaleString()} by {override.author?.globalName || override.author?.username || "unknown"}</p> : null}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className="rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">{page.access}</span>
          <Link href={`/wiki/edit/${slug.join("/")}`} className="inline-flex items-center rounded-lg border border-border bg-card px-3 py-1.5 text-sm text-foreground hover:bg-muted/60">Edit</Link>
        </div>
      </div>
      <WikiMarkdown body={body} />
    </article>
  )
}
