import { Button } from "@/components/ui/button"
import { ArrowRight, Clock, Users } from "lucide-react"
import Link from "next/link"

export function Hero() {
  return (
    <section className="relative overflow-hidden border-b border-border">
      <div className="absolute inset-0 paw-pattern" />
      <div className="absolute inset-0 bg-gradient-to-b from-primary/[0.06] via-transparent to-transparent" />

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 md:py-28">
        <div className="max-w-4xl space-y-8">
          <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-primary/10 rounded-lg border border-primary/20">
            <span className="w-1.5 h-1.5 rounded-full bg-primary shadow-[0_0_12px_rgba(188,242,139,0.55)]" />
            <span className="text-xs font-semibold tracking-[0.8px] text-primary uppercase">The Den community</span>
          </div>

          <div className="space-y-5">
            <p className="text-sm font-semibold tracking-[1.4px] text-muted-foreground uppercase">
              A cozy furry community <span className="text-primary/70 px-1">/</span> est. 2024
            </p>
            <h1 className="text-5xl md:text-7xl font-bold leading-[1.02] tracking-[-1.5px]">
              <span className="text-balance">Welcome to </span>
              <span className="gradient-text text-balance">The Den</span>
            </h1>
            <p className="text-lg md:text-xl text-muted-foreground max-w-2xl leading-relaxed">
              A welcoming space for furs to chat, chill, and make friends. SFW, friendly, and actually active.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3 pt-2">
            <Button asChild size="lg" className="rounded-lg shadow-[0_4px_16px_rgba(188,242,139,0.10)]">
              <Link href="#join" className="flex items-center gap-2">
                <Users className="w-4 h-4" />
                <span>Join The Den</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </Button>
            <Button asChild size="lg" variant="secondary" className="rounded-lg border border-border">
              <Link href="/wiki">Open the Wiki</Link>
            </Button>
          </div>

          <div className="flex flex-wrap items-center gap-x-10 gap-y-4 pt-6 text-sm text-muted-foreground">
            <div>
              <div className="text-2xl font-bold text-foreground tracking-tight">75+</div>
              <div>Members</div>
            </div>
            <div className="hidden sm:block h-8 w-px bg-border" />
            <div>
              <div className="text-2xl font-bold text-foreground tracking-tight">24/7</div>
              <div>Active chat</div>
            </div>
            <div className="hidden sm:block h-8 w-px bg-border" />
            <div>
              <div className="text-2xl font-bold text-foreground tracking-tight">100%</div>
              <div>SFW</div>
            </div>
            <div className="hidden sm:block h-8 w-px bg-border" />
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-primary" />
              <Link href="/time" className="hover:text-primary transition-colors">Check member times</Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
