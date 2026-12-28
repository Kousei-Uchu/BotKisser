import Link from "next/link"
import { Navigation } from "@/components/navigation"

export default function NotFound() {
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-24 text-center">
        <p className="text-xs font-semibold tracking-[1.6px] text-primary uppercase">404</p>
        <h1 className="mt-4 text-5xl md:text-6xl font-bold tracking-[-1.5px]">Lost in The Den</h1>
        <p className="mt-5 text-lg text-muted-foreground max-w-xl mx-auto">
          This page wandered off into the woods. It either never existed, moved, or got eaten by Botkisser.
        </p>
        <div className="mt-8 flex items-center justify-center gap-3 flex-wrap">
          <Link href="/" className="inline-flex items-center justify-center rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:opacity-90 transition-opacity">
            Go home
          </Link>
          <Link href="/wiki" className="inline-flex items-center justify-center rounded-lg border border-border px-4 py-2.5 text-sm font-semibold text-foreground hover:bg-muted/60 transition-colors">
            Open wiki
          </Link>
        </div>
        <p className="mt-10 text-xs text-muted-foreground">Error code: 404 · nothing to see here (for shits and giggles)</p>
      </div>
    </main>
  )
}
