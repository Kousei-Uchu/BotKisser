import { Hero } from "@/components/hero"
import { About } from "@/components/about"
import { Features } from "@/components/features"
import { Testimonials } from "@/components/testimonials"
import { Rules } from "@/components/rules"
import { JoinSection } from "@/components/join-section"
import { Navigation } from "@/components/navigation"

export default function Home() {
  return (
    <main className="min-h-screen">
      <Navigation />
      <Hero />
      <About />
      <Features />
      <Testimonials />
      <Rules />
      <JoinSection />
    </main>
  )
}
