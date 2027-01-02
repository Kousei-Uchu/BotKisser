import Link from "next/link"
import { Gate, When, Who } from "@/components/wiki-ui"
import { getViewer } from "@/lib/wiki-identity"
import { canSee } from "@/lib/wiki-permissions"
import { allPages, pageHref } from "@/lib/wiki-pages"
import { getChanges } from "@/lib/wiki-store"

const label = { edit: "edited", proposal: "suggested a change to", approved: "published a suggestion on", rejected: "rejected a suggestion on" }

export default async function Changes() {
  const { level } = await getViewer()
  if (level === "public") return <Gate title="Recent changes" need="member" next="/wiki/changes" />
  const pages = new Map((await allPages()).filter((p) => canSee(p.access, level)).map((p) => [p.slug.join("/"), p]))
  const changes = (await getChanges()).filter((c) => pages.has(c.slug)).slice(0, 100)
  return (
    <>
      <h1 className="mb-4 text-2xl font-bold">Recent changes</h1>
      {changes.length ? null : <p className="text-sm text-muted-foreground">Nothing has been edited yet.</p>}
      <ul className="space-y-2">
        {changes.map((c) => (
          <li key={`${c.kind}-${c.id}`} className="rounded-lg border border-border bg-card/40 p-3 text-sm">
            <Who author={c.author} /> {label[c.kind]}{" "}
            <Link className="text-primary hover:underline" href={c.kind === "proposal" || c.kind === "rejected" ? `/wiki/review/${c.id}` : `${pageHref(c.slug, "history")}?rev=${c.id}`}>{pages.get(c.slug)!.title}</Link>
            <div className="text-muted-foreground">{c.message} · <When at={c.at} /></div>
          </li>
        ))}
      </ul>
    </>
  )
}
