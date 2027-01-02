import { Gate, Notice, PageTabs, Thread } from "@/components/wiki-ui"
import { openPage } from "@/lib/wiki-view"
import { pageHref } from "@/lib/wiki-pages"
import { getComments } from "@/lib/wiki-store"

export default async function Talk({ params, searchParams }: { params: Promise<{ slug: string[] }>; searchParams: Promise<{ error?: string }> }) {
  const v = await openPage((await params).slug)
  const back = pageHref(v.slug, "talk")
  if (!v.visible || !v.member) return <Gate title={v.page.title} need={v.visible ? "member" : v.page.access} next={back} />
  return (
    <>
      <PageTabs slug={v.slug} active="talk" canEdit={v.edit} canPublish={v.publish} />
      <h1 className="mb-4 text-2xl font-bold">Discussion: {v.page.title}</h1>
      <Notice error={(await searchParams).error} />
      <Thread thread={v.slug} comments={await getComments(v.slug)} back={back} viewerId={v.user?.id} staff={v.staff} canPost={!v.timedOutUntil} />
    </>
  )
}
