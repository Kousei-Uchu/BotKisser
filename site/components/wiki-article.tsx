import { WikiMarkdown } from "@/components/wiki-markdown"
import { Gate, PageTabs, Who, When } from "@/components/wiki-ui"
import { openPage } from "@/lib/wiki-view"
import { expand, pageHref } from "@/lib/wiki-pages"
import { getHead } from "@/lib/wiki-store"

export async function Article({ parts }: { parts: string[] }) {
  const v = await openPage(parts)
  if (!v.visible) return <Gate title={v.page.title} need={v.page.access} next={pageHref(v.slug)} />
  const head = await getHead(v.slug).catch(() => null)
  return (
    <article>
      {v.member ? <PageTabs slug={v.slug} active="read" canEdit={v.edit} canPublish={v.publish} /> : null}
      <h1 className="text-2xl font-bold tracking-[-0.3px]">{v.page.title}</h1>
      <p className="mt-1 text-sm text-muted-foreground">{v.page.summary}</p>
      {head && v.member ? <p className="mt-1 text-xs text-muted-foreground">Last edited <When at={head.updatedAt} /> by <Who author={head.author} /></p> : null}
      <div className="mt-6"><WikiMarkdown body={expand((head?.content ?? v.page.body).replace(/^\s*# .*\n+/, ""))} /></div>
    </article>
  )
}
