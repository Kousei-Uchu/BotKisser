import { getWikiUser } from "@/lib/wiki-auth"
import { wikiPages } from "@/content/wiki-data"

function levelFromUser(user: any) {
  if (!user || !user.guildMember) return "public"
  if (user.permissionLevel === "Aspen Only" || user.permissionLevel === "Admin") return "admin"
  if (user.permissionLevel === "Mod") return "staff"
  return "member"
}

export default async function WikiEditPage({ params }: { params: Promise<{ slug: string[] }> }) {
  const { slug } = await params
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const page = wikiPages.find((p) => p.slug.join("/") === slug.join("/"))
  if (!page) return <div className="text-muted-foreground">Page not found.</div>
  const canEdit = (page.group === "Botkisser" || page.group === "Botkisser Commands" || page.group === "Staff & Admin" || page.group.startsWith("ARG")) ? level === "admin" : (level === "admin" || level === "staff")
  if (!canEdit) return <div className="text-muted-foreground">You don’t have permission to edit this page.</div>
  return (
    <div>
      <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Wiki editor (foundation)</p>
      <h1 className="mt-2 text-3xl font-bold">Edit: {page.title}</h1>
      <p className="mt-3 text-muted-foreground">Editing platform foundation is in place. Next step: MD editor + revision history stored in Botkisser/DB, attributed to Discord users, with git-style blame/history.</p>
      <div className="mt-6 border border-border rounded-xl bg-card/50 p-4">
        <p className="text-sm text-muted-foreground mb-2">Current page source (read-only for now)</p>
        <textarea readOnly className="w-full min-h-[320px] bg-background border border-border rounded-lg p-3 font-mono text-sm" value={page.body} />
      </div>
    </div>
  )
}
