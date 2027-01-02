import { notFound } from "next/navigation"
import { Diff, Gate, Notice, Thread, When, Who, button, field } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"
import { canSee, isStaff } from "@/lib/wiki-permissions"
import { findPage } from "@/lib/wiki-pages"
import { getComments, getProposal } from "@/lib/wiki-store"
import { decide } from "@/lib/wiki-actions"

export default async function Proposal({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ error?: string }> }) {
  const { id } = await params
  const here = `/wiki/review/${id}`
  const { level, user, timedOutUntil } = await getViewer()
  if (level === "public") return <Gate title="Suggestion" need="member" next={here} />
  const p = await getProposal(id)
  const page = p && (await findPage(p.slug))
  if (!p || !page || !canSee(page.access, level)) notFound()
  const thread = `proposal:${id}`
  return (
    <>
      <h1 className="text-2xl font-bold">{p.message}</h1>
      <p className="mb-4 text-sm text-muted-foreground">{page.title} · {p.status} · <Who author={p.author} /> · <When at={p.at} />{p.reviewer ? <> · reviewed by <Who author={p.reviewer} /></> : null}</p>
      <Notice error={(await searchParams).error} />
      {p.note ? <Notice>{p.note}</Notice> : null}
      <Diff from={p.baseContent} to={p.content} />
      {p.status === "open" && (isStaff(level) || user?.id === p.author.id) ? (
        <form className="my-4 flex flex-wrap gap-2">
          <input type="hidden" name="id" value={id} />
          {isStaff(level) ? <>
            <input name="note" maxLength={500} aria-label="Note" placeholder="Note to the author (optional)" className={field} />
            <button formAction={decide.bind(null, "approve")} className={button}>Approve and publish</button>
            <button formAction={decide.bind(null, "reject")} className={button}>Reject</button>
          </> : null}
          {user?.id === p.author.id ? <button formAction={decide.bind(null, "withdraw")} className={button}>Withdraw</button> : null}
        </form>
      ) : null}
      <h2 className="mt-6 mb-3 font-semibold">Discussion</h2>
      <Thread thread={thread} comments={await getComments(thread)} back={here} viewerId={user?.id} staff={isStaff(level)} canPost={!timedOutUntil} />
    </>
  )
}
