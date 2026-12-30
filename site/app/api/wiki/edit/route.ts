import { canEdit, levelFromUser } from "@/lib/wiki-permissions"
import { NextRequest, NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"
import { getWikiHistory, getWikiPageOverride, saveWikiRevision } from "@/lib/wiki-store"
import { wikiPages } from "@/content/wiki-data"

function normSlug(s: string) { return s === "home" ? "" : s }

export async function GET(req: NextRequest) {
  const slug = normSlug(req.nextUrl.searchParams.get("slug") || "")
  const page = wikiPages.find((p) => p.slug.join("/") === slug)
  if (!page) return NextResponse.json({ error: "Not found" }, { status: 404 })
  // returns page source and history, so it needs the same permission as saving
  if (!canEdit(page, levelFromUser(await getWikiUser()))) return NextResponse.json({ error: "No permission" }, { status: 403 })
  // Failing here matters: showing the built-in text as current would let a save replace the real page
  let override, history
  try {
    [override, history] = await Promise.all([getWikiPageOverride(slug), getWikiHistory(slug)])
  } catch {
    return NextResponse.json({ error: "Couldn't load the saved page. Try again." }, { status: 503 })
  }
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
  if (content.length > 100_000) return NextResponse.json({ error: "Page is too long" }, { status: 400 })
  let rev
  try {
    const current = (await getWikiPageOverride(slug))?.revisionId || null
    if (current !== (body.baseRevisionId || null)) {
      return NextResponse.json({ error: "Someone saved this page while you were editing. Copy your text, reload, and add it again." }, { status: 409 })
    }
    rev = await saveWikiRevision({
      slug,
      content,
      message,
      author: { id: user!.id, username: user!.username, globalName: user!.globalName || null, avatar: user!.avatar || null },
      parentId: current,
    })
  } catch {
    return NextResponse.json({ error: "Couldn't save the page. Your text is still here, so try again." }, { status: 503 })
  }
  return NextResponse.json({ ok: true, revision: rev })
}
