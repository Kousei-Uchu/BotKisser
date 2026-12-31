import Link from "next/link"
import { redirect } from "next/navigation"
import { Navigation } from "@/components/navigation"
import { getWikiUser } from "@/lib/wiki-auth"

const DENMATE_ROLE_ID = process.env.DEN_MEMBER_ROLE_ID || process.env.WIKI_MEMBER_ROLE_ID || "1388159784221413472"

function hasDenmateAccess(user: any) {
  if (!user?.guildMember) return false
  const roles = Array.isArray(user.roles) ? user.roles.map(String) : []
  if (roles.includes(String(DENMATE_ROLE_ID))) return true
  const level = String(user.permissionLevel || "")
  return level === "Admin" || level === "Aspen Only" || level === "Mod" || level === "Helper"
}

const featured = [
  { href: "/music", title: "Den Jukebox", desc: "Listen together — synced music player for The Den.", tag: "Music" },
  { href: "/winter/hearthwild.html", title: "Winter Signal", desc: "A seasonal story game set in Hearthwild.", tag: "Story" },
  { href: "/debrief", title: "Den Debrief", desc: "Your personal Den year in review.", tag: "Debrief" },
]

const games = [
  { slug: "anchor", title: "Anchor" },
  { slug: "deepdive", title: "Deepdive" },
  { slug: "echo", title: "Echo" },
  { slug: "fathom", title: "Fathom" },
  { slug: "ladder", title: "Ladder" },
  { slug: "shoals", title: "Shoals" },
  { slug: "words", title: "Words" },
]

export default async function ArcadePage() {
  const user = await getWikiUser()
  if (!hasDenmateAccess(user)) {
    redirect(`/wiki-login?next=${encodeURIComponent("/arcade")}&reason=${user ? "denmate" : "login"}`)
  }

  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="mx-auto max-w-6xl px-4 pb-16 pt-28 sm:px-6">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den</p>
        <h1 className="mt-2 text-4xl font-bold tracking-[-0.5px] md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>Arcade</h1>
        <p className="mt-3 max-w-2xl text-muted-foreground">Games and activities from The Den. Signed in as {user?.globalName || user?.username}.</p>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {featured.map((it) => (
            <Link key={it.href} href={it.href} className="group rounded-xl border border-border bg-card p-5 transition-colors hover:bg-muted/40">
              <div className="text-xs font-semibold uppercase tracking-[1.2px] text-muted-foreground">{it.tag}</div>
              <h2 className="mt-2 text-lg font-semibold group-hover:text-primary transition-colors">{it.title}</h2>
              <p className="mt-2 text-sm text-muted-foreground">{it.desc}</p>
            </Link>
          ))}
        </div>

        <h2 className="mt-12 text-2xl font-bold tracking-[-0.4px]">Games</h2>
        <p className="mt-2 text-sm text-muted-foreground">Play the arcade games right here.</p>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {games.map((g) => (
            <Link key={g.slug} href={`/arcade/play.html?game=${g.slug}`} className="group rounded-xl border border-border bg-card p-5 transition-colors hover:bg-muted/40">
              <div className="text-xs font-semibold uppercase tracking-[1.2px] text-muted-foreground">Game</div>
              <h2 className="mt-2 text-lg font-semibold group-hover:text-primary transition-colors">{g.title}</h2>
            </Link>
          ))}
        </div>

        <p className="mt-8 text-sm text-muted-foreground">
          Looking for the full arcade activity in Discord? Use <span className="font-medium text-foreground">/arcade</span> in The Den.
        </p>
      </div>
    </main>
  )
}
