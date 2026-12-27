import crypto from "crypto"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

type Revision = {
  id: string
  slug: string
  content: string
  message: string
  author: { id: string; username: string; globalName?: string | null; avatar?: string | null }
  at: string
  parentId?: string | null
}

async function upstash(cmd: any[]) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) throw new Error("Upstash not configured")
  const res = await fetch(UPSTASH_URL, {
    method: "POST",
    headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(cmd),
    cache: "no-store",
  })
  if (!res.ok) throw new Error(`Upstash ${res.status}`)
  const data = await res.json() as any
  return data.result
}

function key(slug: string) { return `wiki:page:${slug}` }
function revKey(slug: string) { return `wiki:revs:${slug}` }

export async function getWikiPageOverride(slug: string) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return null
  const raw = await upstash(["GET", key(slug)])
  if (!raw) return null
  try { return JSON.parse(raw) as { content: string; updatedAt: string; author: Revision["author"]; revisionId: string } } catch { return null }
}

export async function getWikiHistory(slug: string, limit = 20): Promise<Revision[]> {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return []
  const raw = await upstash(["LRANGE", revKey(slug), 0, limit - 1])
  if (!Array.isArray(raw)) return []
  return raw.map((x: string) => { try { return JSON.parse(x) } catch { return null } }).filter(Boolean)
}

export async function saveWikiRevision(input: { slug: string; content: string; message: string; author: Revision["author"]; parentId?: string | null }) {
  const rev: Revision = {
    id: crypto.randomUUID(),
    slug: input.slug,
    content: input.content,
    message: input.message || "Update page",
    author: input.author,
    at: new Date().toISOString(),
    parentId: input.parentId || null,
  }
  await upstash(["SET", key(input.slug), JSON.stringify({ content: rev.content, updatedAt: rev.at, author: rev.author, revisionId: rev.id })])
  await upstash(["LPUSH", revKey(input.slug), JSON.stringify(rev)])
  await upstash(["LTRIM", revKey(input.slug), 0, 99])
  return rev
}
