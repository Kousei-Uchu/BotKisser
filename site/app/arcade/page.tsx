import Link from "next/link"
import { Navigation } from "@/components/navigation"

const items = [
  { href: "/music", title: "Den Jukebox", desc: "Listen together — synced music player for The Den.", tag: "Music" },
  { href: "/winter/hearthwild.html", title: "Winter Signal", desc: "A seasonal story game set in Hearthwild.", tag: "Game" },
  { href: "/debrief/teaser.html", title: "Den Debrief", desc: "Your personal Den year in review.", tag: "Debrief" },
]

export default function ArcadePage() {
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="mx-auto max-w-6xl px-4 pb-16 pt-28 sm:px-6">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">The Den</p>
        <h1 className="mt-2 text-4xl font-bold tracking-[-0.5px] md:text-5xl" style={{ fontFamily: "var(--font-display)" }}>Arcade</h1>
        <p className="mt-3 max-w-2xl text-muted-foreground">Games and activities from The Den — now on theden.rens.place.</p>

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((it) => (
            <Link key={it.href} href={it.href} className="group rounded-xl border border-border bg-card p-5 transition-colors hover:bg-muted/40">
              <div className="text-xs font-semibold uppercase tracking-[1.2px] text-muted-foreground">{it.tag}</div>
              <h2 className="mt-2 text-lg font-semibold group-hover:text-primary transition-colors">{it.title}</h2>
              <p className="mt-2 text-sm text-muted-foreground">{it.desc}</p>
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
