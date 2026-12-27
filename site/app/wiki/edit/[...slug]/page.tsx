import { getWikiUser } from "@/lib/wiki-auth"
import { wikiPages } from "@/content/wiki-data"
import { WikiEditor } from "@/components/wiki-editor"

function levelFromUser(user: any) {
  if (!user || !user.guildMember) return "public"
  if (user.permissionLevel === "Aspen Only" || user.permissionLevel === "Admin") return "admin"
  if (user.permissionLevel === "Mod") return "staff"
  return "member"
}
function canEdit(page: any, level: string) {
  if (!page) return false
  if (level === "admin") return true
  const locked = page.group === "Botkisser" || page.group === "Botkisser Commands" || page.group === "Staff & Admin" || page.group.startsWith("ARG") || page.slug.join("/") === "the-den/rules" || page.slug.join("/") === "the-den/about"
  if (locked) return false
  return level === "staff" || level === "member"
}

export default async function WikiEditPage({ params }: { params: Promise<{ slug: string[] }> }) {
  const { slug } = await params
  const slugStr = slug.join("/") === "home" ? "" : slug.join("/")
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const page = wikiPages.find((p) => p.slug.join("/") === slugStr)
  if (!page) return <div className="text-muted-foreground">Page not found.</div>
  if (!canEdit(page, level)) {
    return (
      <div className="border border-border rounded-xl bg-card/50 p-6">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Restricted</p>
        <h1 className="mt-2 text-2xl font-bold">Edit: {page.title}</h1>
        <p className="mt-3 text-muted-foreground">You don’t have permission to edit this page.</p>
      </div>
    )
  }
  return <WikiEditor slug={slugStr || "home"} />
}
