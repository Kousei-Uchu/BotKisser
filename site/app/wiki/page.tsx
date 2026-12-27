import { wikiPages } from "@/content/wiki-data"
import { getWikiUser } from "@/lib/wiki-auth"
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

export default async function WikiHome() {
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const page = wikiPages.find((p) => p.slug.length === 0)
  if (!page || !canSee(page.access, level)) {
    return <div className="text-muted-foreground">Access denied.</div>
  }
  return <WikiMarkdown body={page.body} />
}
