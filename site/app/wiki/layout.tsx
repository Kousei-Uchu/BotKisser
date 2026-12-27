import Link from "next/link"
import { Navigation } from "@/components/navigation"
import { getWikiUser } from "@/lib/wiki-auth"
import { wikiGroups, wikiPages } from "@/content/wiki-data"

function canSee(access: string, level: string) {
  const order = ["public", "member", "staff", "admin"]
  const need = order.indexOf(access)
  const have = order.indexOf(level === "Aspen Only" ? "admin" : level === "Mod" ? "staff" : level === "Helper" ? "member" : level === "Admin" ? "admin" : "member")
  return have >= need
}

export default async function WikiLayout({ children }: { children: React.ReactNode }) {
  const user = await getWikiUser()
  const level = !user ? "public" : (!user.guildMember ? "public" : (user.permissionLevel === "Aspen Only" ? "admin" : user.permissionLevel === "Admin" ? "admin" : user.permissionLevel === "Mod" ? "staff" : "member"))
  const visible = wikiPages.filter((p) => canSee(p.access, level))
  const grouped = wikiGroups.map((g) => ({ name: g, pages: visible.filter((p) => p.group === g) })).filter((g) => g.pages.length)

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
                <span className="text-muted-foreground">{user.globalName || user.username} · {user.guildMember ? user.permissionLevel : "No server member access"}</span>
                <form action="/api/auth/logout" method="post"><button className="text-muted-foreground hover:text-primary">Sign out</button></form>
              </>
            ) : <a href="/api/auth/discord" className="text-primary">Sign in</a>}
          </div>
        </div>
      </div>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 grid gap-8 lg:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="lg:sticky lg:top-20 self-start border border-border rounded-xl bg-card/50 p-4">
          <div className="space-y-5">
            {grouped.map((group) => (
              <div key={group.name}>
                <p className="text-[11px] font-semibold tracking-[1.2px] text-muted-foreground uppercase mb-2">{group.name}</p>
                <div className="space-y-1">
                  {group.pages.map((p) => {
                    const href = p.slug.length ? `/wiki/${p.slug.join("/")}` : "/wiki"
                    return <Link key={href} href={href} className="block rounded-md px-2 py-1.5 text-sm text-muted-foreground hover:text-foreground hover:bg-muted/60">{p.title}</Link>
                  })}
                </div>
              </div>
            ))}
          </div>
        </aside>
        <div className="min-w-0">{children}</div>
      </div>
    </main>
  )
}
