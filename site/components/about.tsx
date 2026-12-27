import { Card, CardContent } from "@/components/ui/card"
import { Users, Palette, Heart } from "lucide-react"

export function About() {
  const features = [
    {
      icon: Users,
      title: "Community",
      description:
        "Join our friendly, active community. Founded in 2024, we're a safe space for everyfur. We have daily questions, weekly events, and special activities to make sure there's always something to look forward to!",
      color: "text-primary",
      bgColor: "bg-primary/10",
    },
    {
      icon: Palette,
      title: "Creativity",
      description:
        "Showcase your art, writing, or fursuits in our dedicated channels. We have #art for all forms and mediums of art, #fursuit-friday for suiters, and so much more!",
      color: "text-secondary",
      bgColor: "bg-secondary/10",
    },
    {
      icon: Heart,
      title: "Inclusivity",
      description:
        "We welcome furries of all backgrounds, diagnoses, identities, and experience levels. Our mod team ensures a safe and welcoming space for everyone.",
      color: "text-accent",
      bgColor: "bg-accent/10",
    },
  ]

  return (
    <section id="about" className="py-20 bg-muted/30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-16 space-y-4">
          <h2 className="text-4xl md:text-5xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
            <span className="gradient-text">About The Den</span>
          </h2>
          <div className="w-20 h-1 bg-gradient-to-r from-primary via-secondary to-accent mx-auto rounded-full" />
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto leading-relaxed text-balance">
            A welcoming space for furries of all walks of life to express themselves, share their passions, and connect
            with potential new friends.
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-8">
          {features.map((feature, index) => (
            <Card
              key={index}
              className="border-2 hover:shadow-xl transition-all duration-300 hover:-translate-y-2 group"
            >
              <CardContent className="p-8 space-y-4">
                <div
                  className={`w-16 h-16 ${feature.bgColor} rounded-2xl flex items-center justify-center group-hover:scale-110 transition-transform`}
                >
                  <feature.icon className={`w-8 h-8 ${feature.color}`} />
                </div>
                <h3 className="text-2xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
                  {feature.title}
                </h3>
                <p className="text-muted-foreground leading-relaxed">{feature.description}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
