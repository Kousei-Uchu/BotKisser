// Versioned page storage in Redis (Upstash). The text in the repo is each page's first version.
import crypto from "crypto"
import type { Author } from "@/lib/wiki-identity"
import { merge3 } from "@/lib/wiki-diff"

const URL_ = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN
export const storeReady = () => !!(URL_ && TOKEN)

export type Revision = { id: string; slug: string; content: string; message: string; author: Author; at: string; parentId?: string | null; approvedBy?: Author; hidden?: boolean }
export type Head = { content: string; updatedAt: string; author: Author; revisionId: string; builtinHash?: string }
export type Proposal = { id: string; slug: string; content: string; baseId: string | null; baseContent: string; message: string; author: Author; at: string; status: "open" | "approved" | "rejected" | "withdrawn"; reviewer?: Author; note?: string }
export type Comment = { id: string; author: Author; text: string; at: string }
export type Change = { kind: "edit" | "proposal" | "approved" | "rejected"; slug: string; id: string; message: string; author: Author; at: string; hidden?: boolean }
export type Block = { reason: string; until: string | null; by: Author; name: string }
export type CustomPage = { slug: string[]; title: string; group: string; summary: string; access: "member"; deleted?: boolean }

async function redis(cmd: (string | number)[]): Promise<any> {
  if (!storeReady()) throw new Error("The wiki store isn't configured")
  const res = await fetch(URL_!, { method: "POST", headers: { Authorization: `Bearer ${TOKEN}`, "Content-Type": "application/json" }, body: JSON.stringify(cmd), cache: "no-store" })
  if (!res.ok) throw new Error(`Store ${res.status}`)
  return (await res.json()).result
}
const parse = <T,>(raw: unknown): T | null => { try { return raw ? JSON.parse(raw as string) as T : null } catch { return null } }
const list = async <T,>(key: string, max: number): Promise<T[]> =>
  storeReady() ? (((await redis(["LRANGE", key, 0, max - 1])) || []) as string[]).map((r) => parse<T>(r)).filter(Boolean) as T[] : []
const read = async <T,>(key: string) => (storeReady() ? parse<T>(await redis(["GET", key])) : null)
const now = () => new Date().toISOString()
export const hash = (s: string) => crypto.createHash("sha1").update(s).digest("hex").slice(0, 12)

export const getHead = (slug: string) => read<Head>(`wiki:page:${slug}`)
export const getHistory = (slug: string) => list<Revision>(`wiki:revs:${slug}`, 500)
export async function getHeads(slugs: string[]): Promise<(Head | null)[]> {
  if (!storeReady() || !slugs.length) return slugs.map(() => null)
  return ((await redis(["MGET", ...slugs.map((s) => `wiki:page:${s}`)])) as string[]).map((r) => parse<Head>(r))
}

async function locked<T>(slug: string, run: () => Promise<T>): Promise<T> {
  const key = `wiki:lock:${slug}`
  if ((await redis(["SET", key, "1", "NX", "EX", 15])) !== "OK") throw new Error("Someone else is saving this page. Try again in a moment.")
  try { return await run() } finally { await redis(["DEL", key]) }
}

export async function logChange(c: Omit<Change, "at">) {
  const change = { ...c, at: now() }
  await redis(["LPUSH", "wiki:changes", JSON.stringify(change)])
  await redis(["LTRIM", "wiki:changes", 0, 499])
}
export const getChanges = async () => (await list<Change>("wiki:changes", 500)).filter((c) => !c.hidden)

export type Save = { ok: true; revision: Revision; merged: boolean } | { ok: false; current: string; currentId: string | null }

/** Publishes a new version, merging with anything saved since the author started from `baseId`. */
export function publish(input: { slug: string; builtin: string; content: string; baseId: string | null; baseContent: string; message: string; author: Author; approvedBy?: Author }): Promise<Save> {
  const { slug, builtin, baseId, baseContent, author, approvedBy } = input
  return locked(slug, async () => {
    const head = await getHead(slug)
    let content = input.content
    const currentId = head?.revisionId || null
    const current = head?.content ?? builtin
    const moved = currentId !== baseId || current !== baseContent
    if (moved) {
      const merged = merge3(baseContent, current, content)
      if (merged === null) return { ok: false as const, current, currentId }
      content = merged
    }
    const revision: Revision = { id: crypto.randomUUID(), slug, content, message: input.message, author, at: now(), parentId: currentId, ...(approvedBy ? { approvedBy } : {}) }
    await redis(["LPUSH", `wiki:revs:${slug}`, JSON.stringify(revision)])
    await redis(["LTRIM", `wiki:revs:${slug}`, 0, 499])
    const next: Head = { content, updatedAt: revision.at, author, revisionId: revision.id, builtinHash: hash(builtin) }
    await redis(["SET", `wiki:page:${slug}`, JSON.stringify(next)])
    await logChange({ kind: approvedBy ? "approved" : "edit", slug, id: revision.id, message: input.message, author })
    return { ok: true as const, revision, merged: moved }
  })
}

export function setHidden(slug: string, id: string, hidden: boolean) {
  return locked(slug, async () => {
    const raw: string[] = (await redis(["LRANGE", `wiki:revs:${slug}`, 0, 499])) || []
    const i = raw.findIndex((r) => parse<Revision>(r)?.id === id)
    if (i >= 0) await redis(["LSET", `wiki:revs:${slug}`, i, JSON.stringify({ ...parse<Revision>(raw[i])!, hidden })])
    // its summary goes from Recent changes too
    const changes: string[] = (await redis(["LRANGE", "wiki:changes", 0, 499])) || []
    const j = changes.findIndex((c) => parse<Change>(c)?.id === id)
    if (j >= 0) await redis(["LSET", "wiki:changes", j, JSON.stringify({ ...parse<Change>(changes[j])!, hidden })])
  })
}

export async function createProposal(p: Omit<Proposal, "id" | "at" | "status">) {
  const proposal: Proposal = { ...p, id: crypto.randomUUID(), at: now(), status: "open" }
  await redis(["SET", `wiki:proposal:${proposal.id}`, JSON.stringify(proposal)])
  await redis(["LPUSH", "wiki:proposals", proposal.id])
  await redis(["LTRIM", "wiki:proposals", 0, 499])
  await logChange({ kind: "proposal", slug: p.slug, id: proposal.id, message: p.message, author: p.author })
  return proposal
}
export const getProposal = (id: string) => read<Proposal>(`wiki:proposal:${id}`)
export const saveProposal = (p: Proposal) => redis(["SET", `wiki:proposal:${p.id}`, JSON.stringify(p)])
export async function getProposals() {
  if (!storeReady()) return []
  const ids: string[] = (await redis(["LRANGE", "wiki:proposals", 0, 199])) || []
  return (await Promise.all(ids.map(getProposal))).filter(Boolean) as Proposal[]
}

export const getComments = async (thread: string) => (await list<Comment>(`wiki:talk:${thread}`, 200)).reverse()
export async function addComment(thread: string, author: Author, text: string) {
  await redis(["LPUSH", `wiki:talk:${thread}`, JSON.stringify({ id: crypto.randomUUID(), author, text, at: now() })])
  await redis(["LTRIM", `wiki:talk:${thread}`, 0, 199])
}
export async function removeComment(thread: string, id: string, allowed: (c: Comment) => boolean) {
  const raw: string[] = (await redis(["LRANGE", `wiki:talk:${thread}`, 0, 199])) || []
  const hit = raw.find((r) => parse<Comment>(r)?.id === id)
  if (hit && allowed(parse<Comment>(hit)!)) await redis(["LREM", `wiki:talk:${thread}`, 1, hit])
}

export async function getBlocks(): Promise<Record<string, Block>> {
  const all = (await read<Record<string, Block>>("wiki:blocks")) || {}
  return Object.fromEntries(Object.entries(all).filter(([, b]) => !b.until || new Date(b.until).getTime() > Date.now()))
}
export async function setBlock(userId: string, block: Block | null) {
  const all = await getBlocks()
  if (block) all[userId] = block
  else delete all[userId]
  await redis(["SET", "wiki:blocks", JSON.stringify(all)])
}

export const getCustomPages = async () => (await read<CustomPage[]>("wiki:custom-pages")) || []
export function addCustomPage(page: CustomPage) {
  return locked("__pages", async () => {
    const pages = await getCustomPages()
    const twin = pages.find((p) => p.slug.join("/") === page.slug.join("/"))
    if (twin) throw new Error(twin.deleted ? "A deleted page has that name. Ask staff to restore it." : "A page with that name already exists")
    await redis(["SET", "wiki:custom-pages", JSON.stringify([...pages, page])])
  })
}

/** Deleting only marks the page, so staff can restore it with its history. */
export function updateCustomPage(slug: string, patch: Partial<Pick<CustomPage, "title" | "deleted">>) {
  return locked("__pages", async () => {
    const pages = await getCustomPages()
    if (!pages.some((p) => p.slug.join("/") === slug)) throw new Error("Only pages members created can be renamed or deleted.")
    await redis(["SET", "wiki:custom-pages", JSON.stringify(pages.map((p) => (p.slug.join("/") === slug ? { ...p, ...patch } : p)))])
  })
}

export async function countWithin(name: string, seconds: number): Promise<number> {
  const key = `wiki:rate:${name}`
  const count = await redis(["INCR", key])
  if (count === 1) await redis(["EXPIRE", key, seconds])
  return count
}
