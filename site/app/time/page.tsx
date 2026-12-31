import Link from "next/link"
import { Navigation } from "@/components/navigation"
import { MemberTimes } from "@/components/member-times"
import { getWikiUser } from "@/lib/wiki-auth"

export default async function TimePage({ searchParams }: { searchParams: Promise<{ username?: string }> }) {
  const { username } = await searchParams
  const user = await getWikiUser()
  const next = username ? `/time?username=${encodeURIComponent(username)}` : "/time"
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      {user?.guildMember ? <MemberTimes userId={user.id} /> : (
        <div className="mx-auto max-w-md space-y-4 px-4 py-32 text-center">
          <h1 className="text-3xl font-bold" style={{ fontFamily: "var(--font-display)" }}>Member times</h1>
          <p className="text-muted-foreground">{user ? "This page is for members of The Den. Join the server, then sign in again." : "Sign in with Discord to see what time it is for everyone in The Den."}</p>
          <a href={`/api/auth/discord?next=${encodeURIComponent(next)}`} className="inline-block rounded-lg bg-[#5865F2] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#4752C4]">{user ? "Sign in again" : "Sign in with Discord"}</a>
        </div>
      )}
      <footer className="border-t border-border py-8">
        <div className="mx-auto flex max-w-6xl gap-4 px-4 text-sm text-muted-foreground sm:px-6"><Link href="/" className="hover:text-primary">Home</Link><Link href="/wiki" className="hover:text-primary">Wiki</Link></div>
      </footer>
    </main>
  )
}
