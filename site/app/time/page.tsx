import { TimezoneLookup } from "@/components/timezone-lookup"
import { Navigation } from "@/components/navigation"
import Link from "next/link"

export default function TimePage() {
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <TimezoneLookup />
      <footer className="border-t border-border py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-sm text-muted-foreground">
          <div><span className="font-semibold text-foreground">The Den</span><span className="mx-2 text-border">·</span><span>Member times</span></div>
          <div className="flex items-center gap-4"><Link href="/" className="hover:text-primary transition-colors">Home</Link><Link href="/wiki" className="hover:text-primary transition-colors">Wiki</Link></div>
        </div>
      </footer>
    </main>
  )
}
