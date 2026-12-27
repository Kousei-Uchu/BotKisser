import { Card, CardContent } from "@/components/ui/card"
import { Gamepad2, Paintbrush, Mic, Calendar } from "lucide-react"

export function Features() {
  const features = [
    {
      icon: Gamepad2,
      title: "Gaming Nights",
      description:
        "We host game nights whenever we remember, cause we have lives (crazy right) and we forget sometimes. We play a whole range of games!",
      tags: ["Minecraft", "Among Us", "Webfishing", "VR Chat"],
      color: "border-primary",
    },
    {
      icon: Paintbrush,
      title: "Art Showcase",
      description:
        "Dedicated channels for sharing your artwork, getting constructive feedback, and advertising commissions.",
      tags: ["Digital Art", "Traditional", "Fursuits", "Commissions"],
      color: "border-secondary",
    },
    {
      icon: Mic,
      title: "Voice Channels",
      description: "Hang out in our voice channels with other goobers. Be silly, be unhinged, or be a goooood boy >:3",
      tags: ["General VC", "Gaming", "SFW Roleplay", "AFK Lounge"],
      color: "border-accent",
    },
    {
      icon: Calendar,
      title: "Events",
      description:
        "Semi-regular events including large VCs, art streams, game nights, and special holiday celebrations.",
      tags: ["Game Nights", "Art Streams", "XL VCs", "Holidays"],
      color: "border-chart-4",
    },
  ]

  return (
    <section id="features" className="py-20">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-16 space-y-4">
          <h2 className="text-4xl md:text-5xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
            <span className="gradient-text">Server Things</span>
          </h2>
          <div className="w-20 h-1 bg-gradient-to-r from-primary via-secondary to-accent mx-auto rounded-full" />
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto leading-relaxed text-balance">
            Discover what you can do in The Den with our cool stuff.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-8">
          {features.map((feature, index) => (
            <Card
              key={index}
              className={`border-l-4 ${feature.color} hover:shadow-xl transition-all duration-300 hover:-translate-y-1`}
            >
              <CardContent className="p-8 space-y-4">
                <div className="flex items-start gap-4">
                  <div className="w-12 h-12 bg-muted rounded-xl flex items-center justify-center flex-shrink-0">
                    <feature.icon className="w-6 h-6 text-foreground" />
                  </div>
                  <div className="flex-1 space-y-3">
                    <h3 className="text-2xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
                      {feature.title}
                    </h3>
                    <p className="text-muted-foreground leading-relaxed">{feature.description}</p>
                    <div className="flex flex-wrap gap-2 pt-2">
                      {feature.tags.map((tag, tagIndex) => (
                        <span key={tagIndex} className="px-3 py-1 bg-muted text-sm font-medium rounded-full">
                          {tag}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
