import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import Link from "next/link"
import { getSiteContent } from "@/lib/site-content"

export function JoinSection() {
  const { join, server } = getSiteContent() as any
  const invite = server?.inviteUrl || "#"
  return (
    <section id="join" className="py-20">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
        <Card className="relative border border-primary/20 bg-card/80 overflow-hidden">
          <div className="absolute inset-0 paw-pattern opacity-60 pointer-events-none" />
          <CardContent className="relative p-10 md:p-14 space-y-6">
            <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{join?.eyebrow}</p>
            <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px] max-w-2xl">{join?.title}</h2>
            <p className="text-lg text-muted-foreground max-w-2xl leading-relaxed">{join?.subtitle}</p>
            <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3 pt-2">
              <Button asChild size="lg" className="rounded-lg bg-[#5865F2] hover:bg-[#4752C4] text-white">
                <a href={invite} target="_blank" rel="noopener noreferrer">
                  <svg className="w-5 h-5 mr-2" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                    <path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515a.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0a12.64 12.64 0 0 0-.617-1.25a.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057a19.9 19.9 0 0 0 5.993 3.03a.078.078 0 0 0 .084-.028a14.09 14.09 0 0 0 1.226-1.994a.076.076 0 0 0-.041-.106a13.107 13.107 0 0 1-1.872-.892a.077.077 0 0 1-.008-.128a10.2 10.2 0 0 0 .372-.292a.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127a12.299 12.299 0 0 1-1.873.892a.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028a19.839 19.839 0 0 0 6.002-3.03a.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419c0-1.333.956-2.419 2.157-2.419c1.21 0 2.176 1.096 2.157 2.42c0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419c0-1.333.955-2.419 2.157-2.419c1.21 0 2.176 1.096 2.157 2.42c0 1.333-.946 2.418-2.157 2.418z" />
                  </svg>
                  {join?.buttonLabel || "Join Our Discord"}
                </a>
              </Button>
              <Button asChild size="lg" variant="secondary" className="rounded-lg border border-border">
                <Link href={join?.secondaryHref || "/time"}>{join?.secondaryLabel || "Check Member Times"}</Link>
              </Button>
            </div>
            <p className="text-sm text-muted-foreground pt-2">{join?.note}</p>
          </CardContent>
        </Card>
      </div>
    </section>
  )
}
