import { Card, CardContent } from "@/components/ui/card"
import { Users, Palette, Heart } from "lucide-react"

export function About() {
  const features = [
    {
      icon: Users,
      title: "Community",
      description:
        "A friendly, active community founded in 2024. Daily questions, weekly events, and special activities so there's always something to look forward to.",
      color: "text-primary",
      bgColor: "bg-primary/10 border-primary/20",
    },
    {
      icon: Palette,
      title: "Creativity",
      description:
        "Share art, writing, and fursuits in dedicated channels. We have #art for all mediums, #fursuit-friday, and plenty more.",
      color: "text-accent",
      bgColor: "bg-accent/10 border-accent/20",
    },
    {
      icon: Heart,
      title: "Inclusivity",
      description:
        "Welcoming to furries of all backgrounds, identities, and experience levels. Our mod team works to keep the space safe for everyone.",
      color: "text-chart-3",
      bgColor: "bg-chart-3/10 border-chart-3/20",
    },
  ]

  return (
    <section id="about" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">About</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">
            Built for <span className="gradient-text">good hangs</span>
          </h2>
          <p className="text-lg text-muted-foreground leading-relaxed">
            A welcoming space for furries to express themselves, share what they love, and meet new friends.
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {features.map((feature, index) => (
            <Card key={index} className="bg-card/80 border-border hover:border-primary/25 transition-all duration-200 hover:-translate-y-1">
              <CardContent className="p-7 space-y-4">
                <div className={`w-12 h-12 ${feature.bgColor} border rounded-xl flex items-center justify-center`}>
                  <feature.icon className={`w-6 h-6 ${feature.color}`} />
                </div>
                <h3 className="text-xl font-semibold tracking-[-0.3px]">{feature.title}</h3>
                <p className="text-muted-foreground leading-relaxed text-sm">{feature.description}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
