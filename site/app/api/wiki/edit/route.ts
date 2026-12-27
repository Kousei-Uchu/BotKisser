import { NextRequest, NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"
import { getWikiHistory, getWikiPageOverride, saveWikiRevision } from "@/lib/wiki-store"
import { wikiPages } from "@/content/wiki-data"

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

function normSlug(s: string) { return s === "home" ? "" : s }

export async function GET(req: NextRequest) {
  const slug = normSlug(req.nextUrl.searchParams.get("slug") || "")
  const page = wikiPages.find((p) => p.slug.join("/") === slug)
  if (!page) return NextResponse.json({ error: "Not found" }, { status: 404 })
  const [override, history] = await Promise.all([getWikiPageOverride(slug).catch(() => null), getWikiHistory(slug).catch(() => [])])
  return NextResponse.json({ page: { slug: page.slug, title: page.title, access: page.access, group: page.group, source: page.body }, override, history })
}

export async function POST(req: NextRequest) {
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const body = await req.json().catch(() => ({})) as any
  const slug = normSlug(String(body.slug || ""))
  const content = String(body.content || "")
  const message = String(body.message || "Update page").slice(0, 200)
  const page = wikiPages.find((p) => p.slug.join("/") === slug)
  if (!page) return NextResponse.json({ error: "Not found" }, { status: 404 })
  if (!canEdit(page, level)) return NextResponse.json({ error: "No permission" }, { status: 403 })
  if (!content.trim()) return NextResponse.json({ error: "Content required" }, { status: 400 })
  const history = await getWikiHistory(slug, 1).catch(() => [])
  const rev = await saveWikiRevision({
    slug,
    content,
    message,
    author: { id: user!.id, username: user!.username, globalName: user!.globalName || null, avatar: user!.avatar || null },
    parentId: history[0]?.id || null,
  })
  return NextResponse.json({ ok: true, revision: rev })
}
