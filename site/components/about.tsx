import { Card, CardContent } from "@/components/ui/card"
import { Users, Palette, Heart } from "lucide-react"
import { getSiteContent } from "@/lib/site-content"

const ICONS = [Users, Palette, Heart]
const ICON_STYLES = [
  "text-primary bg-primary/10 border-primary/20",
  "text-accent bg-accent/10 border-accent/20",
  "text-chart-3 bg-chart-3/10 border-chart-3/20",
]

export function About() {
  const { about } = getSiteContent() as any
  const cards = about?.cards || []
  return (
    <section id="about" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{about?.eyebrow}</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{about?.title}</h2>
          <p className="text-lg text-muted-foreground leading-relaxed">{about?.subtitle}</p>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {cards.map((feature: any, index: number) => {
            const Icon = ICONS[index % ICONS.length]
            const style = ICON_STYLES[index % ICON_STYLES.length]
            return (
              <Card key={index} className="bg-card/80 border-border hover:border-primary/25 transition-all duration-200 hover:-translate-y-1">
                <CardContent className="p-7 space-y-4">
                  <div className={`w-12 h-12 ${style} border rounded-xl flex items-center justify-center`}>
                    <Icon className={`w-6 h-6 ${style.split(" ")[0]}`} />
                  </div>
                  <h3 className="text-xl font-semibold tracking-[-0.3px]">{feature.title}</h3>
                  <p className="text-muted-foreground leading-relaxed text-sm">{feature.description}</p>
                </CardContent>
              </Card>
            )
          })}
        </div>
      </div>
    </section>
  )
}
