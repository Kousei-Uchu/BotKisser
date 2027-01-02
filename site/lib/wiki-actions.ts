"use server"
// Every change to the wiki goes through here, and each one checks who is asking.
import { redirect } from "next/navigation"
import { revalidatePath } from "next/cache"
import { getViewer } from "@/lib/wiki-identity"
import { canEdit, canPublish, canSee, isStaff } from "@/lib/wiki-permissions"
import { findPage, pageHref } from "@/lib/wiki-pages"
import { fetchMember, resolveLevel } from "@/lib/discord-member"
import * as store from "@/lib/wiki-store"

const text = (f: FormData, k: string, max: number) => String(f.get(k) || "").trim().slice(0, max)

/** The signed-in member, if they're allowed to write anything at all. */
async function writer() {
  const viewer = await getViewer()
  if (!viewer.author || viewer.level === "public") throw new Error("Sign in as a member of The Den first.")
  if (viewer.timedOutUntil) throw new Error("You're timed out in the server, so you can't post or edit until that ends.")
  // admins can't be blocked, so there is always someone able to undo a block
  const block = viewer.level === "admin" ? undefined : (await store.getBlocks())[viewer.author.id]
  if (block) throw new Error(`Your wiki editing is blocked${block.until ? ` until ${new Date(block.until).toUTCString()}` : ""}: ${block.reason}`)
  return { ...viewer, author: viewer.author }
}

/** Says nothing about restricted pages, since the webhook's channel may be visible to members. */
async function notify(page: { access: string }, line: string) {
  const url = process.env.WIKI_WEBHOOK_URL
  if (url && canSee(page.access, "member")) await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: line.slice(0, 1900), allowed_mentions: { parse: [] } }) }).catch(() => null)
}

export type EditResult = { error?: string; conflict?: { content: string; id: string | null }; done?: "published" | "merged" | "proposed"; proposalId?: string }

export async function saveEdit(input: { slug: string; content: string; message: string; baseId: string | null; baseContent: string }): Promise<EditResult> {
  try {
    const { author, level } = await writer()
    const page = await findPage(input.slug)
    if (!page || !canEdit(page, level)) return { error: "You can't edit this page." }
    const content = String(input.content), message = String(input.message).trim().slice(0, 200) || "Update page"
    if (!content.trim()) return { error: "The page can't be empty." }
    if (content.length > 100_000 || String(input.baseContent).length > 100_000) return { error: "The page is too long." }
    const site = process.env.SITE_URL || "https://theden.rens.place"
    if (!canPublish(page, level)) {
      const p = await store.createProposal({ slug: input.slug, content, message, author, baseId: input.baseId, baseContent: String(input.baseContent) })
      await notify(page, `📝 **${author.globalName || author.username}** suggested a change to **${page.title}**: ${message}\n${site}/wiki/review/${p.id}`)
      return { done: "proposed", proposalId: p.id }
    }
    const saved = await store.publish({ slug: input.slug, builtin: page.body, content, message, author, baseId: input.baseId, baseContent: String(input.baseContent) })
    if (!saved.ok) return { conflict: { content: saved.current, id: saved.currentId } }
    revalidatePath(pageHref(input.slug))
    await notify(page, `✏️ **${author.globalName || author.username}** edited **${page.title}**: ${message}\n${site}${pageHref(input.slug, "history")}`)
    return { done: saved.merged ? "merged" : "published" }
  } catch (e) {
    return { error: e instanceof Error ? e.message : "Couldn't save. Your text is still here, so try again." }
  }
}

/** Runs a form action and shows any problem on the page it came from. */
async function run(back: string, work: () => Promise<string | void>) {
  let to = back
  try { to = (await work()) || back } catch (e) {
    to = `${back}${back.includes("?") ? "&" : "?"}error=${encodeURIComponent(e instanceof Error ? e.message : "Something went wrong")}`
  }
  revalidatePath(back.split("?")[0])
  redirect(to)
}

// the verdict is bound to each button: a submit button's own name and value don't reliably reach a server action
export async function decide(verdict: "approve" | "reject" | "withdraw", form: FormData) {
  const id = text(form, "id", 60)
  await run(`/wiki/review/${id}`, async () => {
    const { author, level } = await writer()
    const proposal = await store.getProposal(id)
    const page = proposal && (await findPage(proposal.slug))
    if (!proposal || !page || !canSee(page.access, level)) throw new Error("That suggestion isn't available.")
    if (proposal.status !== "open") throw new Error(`Already ${proposal.status}.`)
    if (!["approve", "reject", "withdraw"].includes(verdict)) throw new Error("Choose approve, reject or withdraw.")
    const note = text(form, "note", 500)
    if (verdict === "withdraw") {
      if (author.id !== proposal.author.id) throw new Error("Only its author can withdraw it.")
      return void (await store.saveProposal({ ...proposal, status: "withdrawn" }))
    }
    if (!isStaff(level)) throw new Error("Only staff can review suggestions.")
    if (verdict === "approve") {
      const saved = await store.publish({ slug: proposal.slug, builtin: page.body, content: proposal.content, message: proposal.message, author: proposal.author, approvedBy: author, baseId: proposal.baseId, baseContent: proposal.baseContent })
      if (!saved.ok) throw new Error("This clashes with a newer edit. Reject it with a note, or make the change yourself.")
    } else {
      await store.logChange({ kind: "rejected", slug: proposal.slug, id, message: note || proposal.message, author })
    }
    await store.saveProposal({ ...proposal, status: verdict === "approve" ? "approved" : "rejected", reviewer: author, note })
  })
}

export async function revert(form: FormData) {
  const slug = text(form, "slug", 200), id = text(form, "id", 60)
  await run(pageHref(slug, "history"), async () => {
    const { author, level } = await writer()
    const page = await findPage(slug)
    if (!page || !canPublish(page, level)) throw new Error("You can't restore versions of this page. Suggest an edit instead.")
    const old = id === "repo" ? null : (await store.getHistory(slug)).find((r) => r.id === id)
    if (id !== "repo" && (!old || old.hidden)) throw new Error("That version isn't available.")
    const head = await store.getHead(slug)
    await store.publish({ slug, builtin: page.body, content: old ? old.content : page.body, author, baseId: head?.revisionId || null, baseContent: head?.content ?? page.body,
      message: old ? `Restore version by ${old.author.globalName || old.author.username} from ${old.at.slice(0, 10)}` : "Restore the original version" })
  })
}

export async function hideRevision(form: FormData) {
  const slug = text(form, "slug", 200)
  await run(pageHref(slug, "history"), async () => {
    const { level } = await writer()
    if (level !== "admin") throw new Error("Only admins can hide versions.")
    await store.setHidden(slug, text(form, "id", 60), text(form, "hidden", 1) === "1")
  })
}

async function thread(name: string, level: string) {
  const slug = name.startsWith("proposal:") ? (await store.getProposal(name.slice(9)))?.slug : name
  const page = slug === undefined ? undefined : await findPage(slug)
  if (!page || !canSee(page.access, level)) throw new Error("That discussion isn't available.")
  return name.startsWith("proposal:") ? `/wiki/review/${name.slice(9)}` : pageHref(name, "talk")
}

export async function comment(form: FormData) {
  const name = text(form, "thread", 200), back = text(form, "back", 300)
  await run(/^\/wiki\//.test(back) ? back : "/wiki", async () => {
    const { author, level } = await writer()
    const to = await thread(name, level)
    const body = text(form, "text", 2000)
    if (body) await store.addComment(name, author, body)
    return to
  })
}

export async function deleteComment(form: FormData) {
  const name = text(form, "thread", 200), back = text(form, "back", 300)
  await run(/^\/wiki\//.test(back) ? back : "/wiki", async () => {
    const { author, level } = await writer()
    const to = await thread(name, level)
    await store.removeComment(name, text(form, "id", 60), (c) => c.author.id === author.id || isStaff(level))
    return to
  })
}

export async function block(form: FormData) {
  await run("/wiki/review", async () => {
    const { author, level } = await writer()
    if (!isStaff(level)) throw new Error("Only staff can block editing.")
    const id = text(form, "userId", 25)
    if (!/^\d{15,22}$/.test(id)) throw new Error("Enter a Discord user ID.")
    if (form.get("unblock")) return void (await store.setBlock(id, null))
    if (id === author.id) throw new Error("You can't block yourself.")
    const member = await fetchMember(id)
    if (member === undefined && level !== "admin") throw new Error("Discord couldn't be reached to check who that is. Try again shortly.")
    const target = member ? resolveLevel(id, member.roles || []) : "Public"
    if (target === "Admin" || target === "Aspen Only") throw new Error("Admins can't be blocked.")
    if (target === "Mod" && level !== "admin") throw new Error("Only admins can block staff.")
    const days = Number(text(form, "days", 4))
    await store.setBlock(id, { name: text(form, "name", 60) || id, reason: text(form, "reason", 200) || "No reason given", by: author, until: days > 0 ? new Date(Date.now() + days * 86_400_000).toISOString() : null })
  })
}

export async function createPage(form: FormData) {
  await run("/wiki/new", async () => {
    const { author, level } = await writer()
    const title = text(form, "title", 80)
    const name = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "")
    if (!name) throw new Error("Give the page a title with some letters or numbers.")
    if (!isStaff(level) && (await store.countWithin(`new-page:${author.id}`, 3600)) > 5) throw new Error("You can create up to 5 pages an hour. Try again later.")
    await store.addCustomPage({ slug: ["community", name], title, group: "Community", summary: text(form, "summary", 160), access: "member" })
    return pageHref(`community/${name}`, "edit")
  })
}

export async function managePage(form: FormData) {
  const slug = text(form, "slug", 200), what = text(form, "what", 10)
  await run(what === "rename" ? pageHref(slug, "history") : "/wiki/new", async () => {
    const { level } = await writer()
    if (!isStaff(level)) throw new Error("Only staff can rename, delete or restore pages.")
    const title = text(form, "title", 80)
    if (what === "rename" && !title) throw new Error("Enter a title.")
    await store.updateCustomPage(slug, what === "rename" ? { title } : { deleted: what === "delete" })
  })
}
