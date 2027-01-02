import { Gate, Notice, PageTabs } from "@/components/wiki-ui"
import { WikiEditor } from "@/components/wiki-editor"
import { openPage } from "@/lib/wiki-view"
import { pageHref } from "@/lib/wiki-pages"
import { getHead, storeReady } from "@/lib/wiki-store"

export default async function Edit({ params }: { params: Promise<{ slug: string[] }> }) {
  const v = await openPage((await params).slug)
  if (!v.edit) return <Gate title={v.page.title} need={v.visible ? "member" : v.page.access} next={pageHref(v.slug, "edit")} />
  const tabs = <PageTabs slug={v.slug} active="edit" canEdit={v.edit} canPublish={v.publish} />
  if (!storeReady()) return <>{tabs}<Notice>Editing isn’t set up on this server yet.</Notice></>
  const head = await getHead(v.slug)
  return (
    <>
      {tabs}
      <h1 className="mb-4 text-2xl font-bold">{v.publish ? "Edit" : "Suggest an edit to"}: {v.page.title}</h1>
      {v.timedOutUntil ? <Notice>You’re timed out in the server, so you can’t edit until that ends.</Notice>
        : <WikiEditor slug={v.slug} href={pageHref(v.slug)} initial={head?.content ?? v.page.body} baseId={head?.revisionId ?? null} publish={v.publish} />}
    </>
  )
}
