import Link from "next/link"
import { Gate, PageTabs } from "@/components/wiki-ui"
import { openPage } from "@/lib/wiki-view"
import { pageHref } from "@/lib/wiki-pages"
import { getHistory, type Revision } from "@/lib/wiki-store"
import { blame } from "@/lib/wiki-diff"

export default async function Blame({ params }: { params: Promise<{ slug: string[] }> }) {
  const v = await openPage((await params).slug)
  if (!v.visible || !v.member) return <Gate title={v.page.title} need={v.visible ? "member" : v.page.access} next={pageHref(v.slug, "blame")} />
  // hidden versions still take part, so their lines aren't credited to whoever edited next
  const history = (await getHistory(v.slug)).reverse()
  const lines = blame<Revision | null>([{ content: v.page.body, meta: null }, ...history.map((r) => ({ content: r.content, meta: r }))])
  return (
    <>
      <PageTabs slug={v.slug} active="blame" canEdit={v.edit} canPublish={v.publish} />
      <h1 className="mb-4 text-2xl font-bold">Blame: {v.page.title}</h1>
      <div className="overflow-x-auto rounded-lg border border-border text-xs">
        <table className="w-full">
          <tbody>
            {lines.map((l, i) => (
              <tr key={i} className={lines[i - 1]?.meta?.id !== l.meta?.id ? "border-t border-border" : ""}>
                <td className="w-40 max-w-40 truncate px-2 py-0.5 align-top text-muted-foreground">
                  {lines[i - 1] && lines[i - 1].meta?.id === l.meta?.id ? null : l.meta?.hidden && v.level !== "admin" ? "Hidden version" : l.meta
                    ? <Link className="hover:text-primary" title={`${l.meta.message} (${l.meta.at.slice(0, 10)})`} href={`${pageHref(v.slug, "history")}?rev=${l.meta.id}`}>{l.meta.author.globalName || l.meta.author.username}</Link>
                    : "Original"}
                </td>
                <td className="whitespace-pre-wrap px-2 py-0.5 font-mono text-foreground/90">{l.text}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
