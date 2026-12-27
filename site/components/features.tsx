import { Card, CardContent } from "@/components/ui/card"
import { Gamepad2, Paintbrush, Mic, Calendar } from "lucide-react"

export function Features() {
  const features = [
    {
      icon: Gamepad2,
      title: "Gaming Nights",
      description: "Game nights whenever we remember (we have lives, crazy right). We play a whole range of games.",
      tags: ["Minecraft", "Among Us", "Webfishing", "VRChat"],
    },
    {
      icon: Paintbrush,
      title: "Art Showcase",
      description: "Dedicated channels for sharing artwork, getting feedback, and advertising commissions.",
      tags: ["Digital Art", "Traditional", "Fursuits", "Commissions"],
    },
    {
      icon: Mic,
      title: "Voice Channels",
      description: "Hang out in VC with other goobers. Be silly, be unhinged, or just chill.",
      tags: ["General VC", "Gaming", "SFW Roleplay", "AFK Lounge"],
    },
    {
      icon: Calendar,
      title: "Events",
      description: "Semi-regular events including big VCs, art streams, game nights, and holiday celebrations.",
      tags: ["Game Nights", "Art Streams", "XL VCs", "Holidays"],
    },
  ]

  return (
    <section id="features" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Features</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">
            Server <span className="gradient-text">things</span>
          </h2>
          <p className="text-lg text-muted-foreground leading-relaxed">
            What you can do in The Den.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          {features.map((feature, index) => (
            <Card key={index} className="bg-card/80 border-border hover:border-primary/20 transition-all duration-200">
              <CardContent className="p-7 space-y-4">
                <div className="flex items-start gap-4">
                  <div className="w-11 h-11 bg-muted border border-border rounded-xl flex items-center justify-center flex-shrink-0">
                    <feature.icon className="w-5 h-5 text-primary" />
                  </div>
                  <div className="flex-1 space-y-3">
                    <h3 className="text-xl font-semibold tracking-[-0.3px]">{feature.title}</h3>
                    <p className="text-muted-foreground leading-relaxed text-sm">{feature.description}</p>
                    <div className="flex flex-wrap gap-2 pt-1">
                      {feature.tags.map((tag, tagIndex) => (
                        <span key={tagIndex} className="px-2.5 py-1 bg-background border border-border text-xs font-medium rounded-md text-muted-foreground">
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
