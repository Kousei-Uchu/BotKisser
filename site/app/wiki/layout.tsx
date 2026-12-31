import { levelFromUser, canSee } from "@/lib/wiki-permissions"
import Link from "next/link"
import { Navigation } from "@/components/navigation"
import { getWikiUser } from "@/lib/wiki-auth"
import { wikiGroups, wikiPages } from "@/content/wiki-data"

type NavPage = (typeof wikiPages)[number]

function PageLink({ p }: { p: NavPage }) {
  const href = p.slug.length ? `/wiki/${p.slug.join("/")}` : "/wiki"
  return (
    <Link href={href} className="block rounded-md px-2 py-1.5 text-sm text-muted-foreground hover:text-foreground hover:bg-muted/60">
      {p.title}
    </Link>
  )
}

function SubGroup({ name, pages, defaultOpen }: { name: string; pages: NavPage[]; defaultOpen: boolean }) {
  return (
    <details open={defaultOpen} className="group/sub">
      <summary className="cursor-pointer list-none flex items-center justify-between rounded-md px-2 py-1.5 text-[13px] font-medium text-foreground/85 hover:bg-muted/40">
        <span className="min-w-0 truncate">{name}</span>
        <span className="ml-2 shrink-0 text-[10px] text-muted-foreground/60">{pages.length}</span>
      </summary>
      <div className="mt-1 ml-2 border-l border-border/70 pl-2 space-y-0.5">
        {pages.map((p) => <PageLink key={p.slug.join("/") || "home"} p={p} />)}
      </div>
    </details>
  )
}

export default async function WikiLayout({ children }: { children: React.ReactNode }) {
  const user = await getWikiUser()
  const level = levelFromUser(user)
  const visible = wikiPages.filter((p) => canSee(p.access, level))

  const grouped = wikiGroups
    .map((g) => {
      const pages = visible.filter((p) => p.group === g)
      const subgroupNames: string[] = []
      for (const p of pages) {
        const sg = p.subgroup || ""
        if (!subgroupNames.includes(sg)) subgroupNames.push(sg)
      }
      const subgroups = subgroupNames.map((name) => ({
        name,
        pages: pages.filter((p) => (p.subgroup || "") === name),
      }))
      return { name: g, pages, subgroups }
    })
    .filter((g) => g.pages.length)

  const pageList = (
    <div className="space-y-4">
      {grouped.map((group) => {
        const hasSubgroups = group.subgroups.some((s) => s.name)
        const defaultOpen = group.name !== "Botkisser Commands"
        return (
          <details key={group.name} open={defaultOpen} className="group">
            <summary className="cursor-pointer list-none flex items-center justify-between text-[11px] font-semibold tracking-[1.2px] text-muted-foreground uppercase mb-2">
              <span>{group.name}</span>
              <span className="text-muted-foreground/60 text-[10px]">{group.pages.length}</span>
            </summary>
            <div className="space-y-1 mt-1">
              {hasSubgroups ? (
                group.subgroups.map((sg) => {
                  if (!sg.name) {
                    return (
                      <div key="__root" className="space-y-0.5">
                        {sg.pages.map((p) => <PageLink key={p.slug.join("/") || "home"} p={p} />)}
                      </div>
                    )
                  }
                  const sgOpen = defaultOpen && group.name !== "Botkisser Commands"
                  return <SubGroup key={sg.name} name={sg.name} pages={sg.pages} defaultOpen={sgOpen} />
                })
              ) : (
                group.pages.map((p) => <PageLink key={p.slug.join("/") || "home"} p={p} />)
              )}
            </div>
          </details>
        )
      })}
    </div>
  )

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="border-b border-border bg-card/30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den Wiki</p>
            <h1 className="text-2xl font-bold tracking-[-0.5px]">Knowledge base</h1>
          </div>
          <div className="flex items-center gap-3 text-sm">
            {user ? (
              <>
                <span className="text-muted-foreground hidden sm:inline">{user.globalName || user.username} · {user.guildMember ? user.permissionLevel : "No server member access"}</span>
                <form action="/api/auth/logout" method="post"><button className="text-muted-foreground hover:text-primary">Sign out</button></form>
              </>
            ) : <a href="/api/auth/discord" className="text-primary hover:underline">Sign in</a>}
          </div>
        </div>
      </div>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 grid gap-8 lg:grid-cols-[290px_minmax(0,1fr)]">
        <aside className="hidden lg:block lg:sticky lg:top-20 self-start border border-border rounded-xl bg-card/50 p-4 max-h-[calc(100vh-7rem)] overflow-auto">
          {pageList}
        </aside>
        <details className="lg:hidden border border-border rounded-xl bg-card/50 p-4">
          <summary className="cursor-pointer font-semibold">All wiki pages</summary>
          <div className="mt-4">{pageList}</div>
        </details>
        <div className="min-w-0">{children}</div>
      </div>
    </main>
  )
}
