import { Card, CardContent } from "@/components/ui/card"
import { ShieldCheck, Heart, MessageSquareOff, AlertTriangle, Users, Lock } from "lucide-react"
import { getSiteContent, getRules } from "@/lib/site-content"

const ICONS = [Heart, ShieldCheck, MessageSquareOff, AlertTriangle, Users, Lock]

export function Rules() {
  const { rules } = getSiteContent() as any
  const items = getRules() as any[]
  return (
    <section id="rules" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{rules?.eyebrow}</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{rules?.title}</h2>
          <p className="text-lg text-muted-foreground leading-relaxed">{rules?.subtitle}</p>
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {items.map((rule: any, index: number) => {
            const Icon = ICONS[index % ICONS.length]
            return (
              <Card key={index} className="bg-card/80 border-border hover:border-primary/20 transition-all duration-200">
                <CardContent className="p-6 space-y-3">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-muted border border-border rounded-lg flex items-center justify-center flex-shrink-0">
                      <Icon className="w-5 h-5 text-primary" />
                    </div>
                    <h3 className="text-base font-semibold tracking-[-0.2px]">
                      <span className="text-muted-foreground mr-1">{index + 1}.</span> {rule.title}
                    </h3>
                  </div>
                  <p className="text-muted-foreground leading-relaxed text-sm">{rule.description}</p>
                </CardContent>
              </Card>
            )
          })}
        </div>
        <p className="mt-8 text-sm text-muted-foreground">
          Need the full details? See the <a href="/wiki/the-den/rules" className="text-primary hover:underline">full server rules</a>.
        </p>
      </div>
    </section>
  )
}
