import { Card, CardContent } from "@/components/ui/card"
import { Gamepad2, Paintbrush, Mic, Calendar } from "lucide-react"
import { getSiteContent } from "@/lib/site-content"

const ICONS = [Gamepad2, Paintbrush, Mic, Calendar]

export function Features() {
  const { features } = getSiteContent() as any
  const cards = features?.cards || []
  return (
    <section id="features" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{features?.eyebrow}</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{features?.title}</h2>
          <p className="text-lg text-muted-foreground leading-relaxed">{features?.subtitle}</p>
        </div>
        <div className="grid md:grid-cols-2 gap-6">
          {cards.map((feature: any, index: number) => {
            const Icon = ICONS[index % ICONS.length]
            return (
              <Card key={index} className="bg-card/80 border-border hover:border-primary/20 transition-all duration-200">
                <CardContent className="p-7 space-y-4">
                  <div className="flex items-start gap-4">
                    <div className="w-11 h-11 bg-muted border border-border rounded-xl flex items-center justify-center flex-shrink-0">
                      <Icon className="w-5 h-5 text-primary" />
                    </div>
                    <div className="flex-1 space-y-3">
                      <h3 className="text-xl font-semibold tracking-[-0.3px]">{feature.title}</h3>
                      <p className="text-muted-foreground leading-relaxed text-sm">{feature.description}</p>
                      <div className="flex flex-wrap gap-2 pt-1">
                        {(feature.tags || []).map((tag: string, tagIndex: number) => (
                          <span key={tagIndex} className="px-2.5 py-1 bg-background border border-border text-xs font-medium rounded-md text-muted-foreground">{tag}</span>
                        ))}
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      </div>
    </section>
  )
}
