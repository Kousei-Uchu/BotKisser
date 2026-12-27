import { Button } from "@/components/ui/button"
import { Sparkles, Users } from "lucide-react"
import Link from "next/link"

export function Hero() {
  return (
    <section className="relative overflow-hidden paw-pattern">
      <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-secondary/5 to-accent/5" />

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 md:py-32">
        <div className="text-center space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-1000">
          <div className="inline-block">
            <div className="flex items-center gap-2 px-4 py-2 bg-primary/10 rounded-full border border-primary/20 mb-6">
              <Sparkles className="w-4 h-4 text-primary" />
              <span className="text-sm font-medium text-primary">Founded in 2024</span>
            </div>
          </div>

          <h1 className="text-5xl md:text-7xl font-bold leading-tight" style={{ fontFamily: "var(--font-display)" }}>
            <span className="text-balance">Welcome to </span>
            <br />
            <span className="gradient-text text-balance">The Den</span>
          </h1>

          <p className="text-xl md:text-2xl text-muted-foreground max-w-3xl mx-auto text-balance leading-relaxed">
            A cozy community for furs to chat, chill, and make friends. We'd love to have you join us! 🌟
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-4">
            <Button
              asChild
              size="lg"
              className="rounded-full shadow-lg hover:shadow-xl transition-all hover:scale-105 group"
            >
              <Link href="#join" className="flex items-center gap-2">
                <Users className="w-5 h-5" />
                <span>Join The Chaos</span>
              </Link>
            </Button>
            <Button
              asChild
              size="lg"
              variant="secondary"
              className="rounded-full shadow-lg hover:shadow-xl transition-all hover:scale-105"
            >
              <Link href="#about">Learn More</Link>
            </Button>
          </div>

          <div className="flex items-center justify-center gap-12 pt-8 text-sm text-muted-foreground">
            <div className="text-center">
              <div className="text-2xl font-bold text-foreground">75+</div>
              <div>Members</div>
            </div>
            <div className="h-8 w-px bg-border" />
            <div className="text-center">
              <div className="text-2xl font-bold text-foreground">24/7</div>
              <div>Active</div>
            </div>
            <div className="h-8 w-px bg-border" />
            <div className="text-center">
              <div className="text-2xl font-bold text-foreground">100%</div>
              <div>SFW</div>
            </div>
          </div>
        </div>

        {/* Decorative blobs */}
        <div className="absolute -top-40 -right-40 w-80 h-80 bg-primary/20 rounded-full blur-3xl animate-pulse" />
        <div className="absolute -bottom-40 -left-40 w-80 h-80 bg-accent/20 rounded-full blur-3xl animate-pulse delay-1000" />
      </div>
    </section>
  )
}
