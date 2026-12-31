import Link from "next/link"
import { Navigation } from "@/components/navigation"

export default async function WikiLoginPage({ searchParams }: { searchParams: Promise<{ next?: string; auth?: string; reason?: string }> }) {
  const { next, auth, reason } = await searchParams
  const needsDenmate = reason === "denmate"
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Members only</p>
        <h1 className="mt-4 text-4xl md:text-5xl font-bold tracking-[-1px]">
          {needsDenmate ? "Denmate access required" : "Sign in with Discord"}
        </h1>
        <p className="mt-4 text-muted-foreground max-w-2xl">
          {needsDenmate
            ? "This area is for Den members with the Denmate role. If you just joined, make sure you’ve completed verification and been accepted."
            : "Sign in with Discord so we can confirm you’re a Den member with access."}
        </p>
        {auth ? <p role="alert" className="mt-4 text-destructive">Sign-in didn’t finish. Please try again.</p> : null}
        <div className="mt-8 flex flex-wrap gap-3">
          <a href={`/api/auth/discord?next=${encodeURIComponent(next || "/wiki")}`} className="inline-flex items-center justify-center rounded-lg bg-[#5865F2] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#4752C4] transition-colors">
            {needsDenmate ? "Sign in with a different account" : "Sign in with Discord"}
          </a>
          <Link href="/" className="inline-flex items-center justify-center rounded-lg border border-border px-4 py-2.5 text-sm font-semibold hover:border-primary/30 transition-colors">
            Back home
          </Link>
        </div>
        <p className="mt-6 text-sm text-muted-foreground">
          Some pages are public to members, while staff/bot pages may require Mod/Admin permissions.
        </p>
      </div>
    </main>
  )
}
