import { Hero } from "@/components/hero"
import { About } from "@/components/about"
import { Features } from "@/components/features"
import { Testimonials } from "@/components/testimonials"
import { Rules } from "@/components/rules"
import { Staff } from "@/components/staff"
import { Faq } from "@/components/faq"
import { JoinSection } from "@/components/join-section"
import { Navigation } from "@/components/navigation"
import Link from "next/link"

export default function Home() {
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <Hero />
      <About />
      <Features />
      <Testimonials />
      <Rules />
      <Staff />
      <Faq />
      <JoinSection />
      <footer className="border-t border-border py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-sm text-muted-foreground">
          <div>
            <span className="font-semibold text-foreground">The Den</span>
            <span className="mx-2 text-border">·</span>
            <span>A cozy furry community</span>
          </div>
          <div className="flex items-center gap-4 flex-wrap">
            <Link href="/wiki" className="hover:text-primary transition-colors">Wiki</Link>
            <Link href="/time" className="hover:text-primary transition-colors">Member Times</Link>
            <Link href="/privacy" className="hover:text-primary transition-colors">Privacy</Link>
            <Link href="/terms" className="hover:text-primary transition-colors">Terms</Link>
          </div>
        </div>
      </footer>
    </main>
  )
}
