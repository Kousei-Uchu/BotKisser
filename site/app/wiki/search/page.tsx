import Link from "next/link"
import { field } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"
import { canSee } from "@/lib/wiki-permissions"
import { allPages, pageHref } from "@/lib/wiki-pages"
import { getHeads } from "@/lib/wiki-store"

export default async function Search({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = ((await searchParams).q || "").trim().slice(0, 80)
  const { level } = await getViewer()
  const pages = (await allPages()).filter((p) => canSee(p.access, level))
  const heads = q ? await getHeads(pages.map((p) => p.slug.join("/"))).catch(() => []) : []
  const needle = q.toLowerCase()
  const hits = q ? pages.flatMap((p, i) => {
    const body = heads[i]?.content ?? p.body
    const at = body.toLowerCase().indexOf(needle)
    if (at < 0 && !`${p.title} ${p.summary}`.toLowerCase().includes(needle)) return []
    return [{ p, snippet: at < 0 ? p.summary : body.slice(Math.max(0, at - 60), at + 100).replace(/\s+/g, " ") }]
  }) : []
  return (
    <>
      <h1 className="mb-4 text-2xl font-bold">Search</h1>
      <form action="/wiki/search" className="mb-4"><input name="q" defaultValue={q} aria-label="Search the wiki" placeholder="Search the wiki" className={field} /></form>
      {q && !hits.length ? <p className="text-sm text-muted-foreground">No pages match “{q}”.</p> : null}
      <ul className="space-y-3">
        {hits.map(({ p, snippet }) => (
          <li key={p.slug.join("/")}><Link className="font-medium text-primary hover:underline" href={pageHref(p.slug.join("/"))}>{p.title}</Link><p className="text-sm text-muted-foreground">{snippet}</p></li>
        ))}
      </ul>
    </>
  )
}
