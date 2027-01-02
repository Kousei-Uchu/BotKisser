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
  { href: "/music", title: "Den Jukebox", desc: "Listen together with a synced music player for The Den.", tag: "Music" },
  { href: "/winter", title: "Winter Signal", desc: "A seasonal story game set in Hearthwild.", tag: "Story" },
  { href: "/debrief", title: "Den Debrief", desc: "Your personal Den year in review.", tag: "Debrief" },
]

const games = [
  { slug: "anchor", title: "Anchor", colour: "#7fb2ff", desc: "Make words around one letter in 90 seconds." },
  { slug: "deepdive", title: "Deepdive", colour: "#ffcf5c", desc: "Rarer answers take you deeper." },
  { slug: "echo", title: "Echo", colour: "#e69bff", desc: "Answer like the rest of The Den would." },
  { slug: "fathom", title: "Fathom", colour: "#7ff0df", desc: "One guess at a number. Get close." },
  { slug: "ladder", title: "Ladder", colour: "#ff9d66", desc: "Change one letter at a time to reach the goal." },
  { slug: "shoals", title: "Shoals", colour: "#5fe0d0", desc: "Sort sixteen words into four groups." },
  { slug: "words", title: "Words", colour: "#12b886", desc: "Find the hidden word in six tries." },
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
        <h1 className="mt-2 text-4xl font-bold tracking-[-0.5px] md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>Arcade</h1>
        <p className="mt-3 max-w-2xl text-muted-foreground">Games and activities from The Den. Signed in as {user?.globalName || user?.username}.</p>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {featured.map((it) => (
            <Link key={it.href} href={it.href} className="group rounded-xl border border-border bg-card p-5 transition-colors hover:bg-muted/40">
              <h2 className="mt-2 text-lg font-semibold group-hover:text-primary transition-colors">{it.title}</h2>
              <p className="mt-2 text-sm text-muted-foreground">{it.desc}</p>
            </Link>
          ))}
        </div>

        <h2 className="mt-12 text-2xl font-bold tracking-[-0.4px]">Games</h2>
        <p className="mt-2 text-sm text-muted-foreground">Seven games with a new puzzle each day.</p>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {games.map((g) => (
            <Link key={g.slug} href={`/arcade/play?game=${g.slug}`} className="overflow-hidden rounded-2xl border border-border bg-card transition-transform hover:-translate-y-1">
              <h3 className="px-4 py-4 text-2xl font-extrabold text-[#0b1426]" style={{ background: g.colour }}>{g.title}</h3>
              <p className="px-4 py-3 text-sm text-muted-foreground">{g.desc}</p>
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
