import { Card, CardContent } from "@/components/ui/card"
import { ShieldCheck, Heart, MessageSquareOff, AlertTriangle, Users, Lock } from "lucide-react"

export function Rules() {
  const rules = [
    {
      icon: Heart,
      title: "Be Respectful",
      description:
        "Treat all members with kindness and respect. No harassment, discrimination, or hate speech of any kind. This includes towards yourself. As a wise person once said, 'Don't hate yourself, that's homophobic'",
      color: "border-chart-2",
    },
    {
      icon: ShieldCheck,
      title: "Keep it SFW",
      description:
        "Keep all content appropriate for all ages over 13. NSFW content must go elsewhere as we have minors here. If you see any shenanigains, even from staff, call it out!",
      color: "border-chart-4",
    },
    {
      icon: MessageSquareOff,
      title: "No Spam",
      description: "Avoid excessive messaging, pinging, or self-promotion. Use appropriate channels for all content. We want to make everyone's experience in The Den enjoyable.",
      color: "border-accent",
    },
    {
      icon: AlertTriangle,
      title: "Listen to Staff",
      description: "Respect moderator decisions and follow their instructions. They're here to keep everyone safe. We have processes for disputes!",
      color: "border-primary",
    },
    {
      icon: Users,
      title: "Be Yourself",
      description: "We encourage authentic expression while maintaining a welcoming environment for all members. That's what the fandom is all about!",
      color: "border-secondary",
    },
    {
      icon: Lock,
      title: "Privacy Matters",
      description: "Don't share personal information about yourself or others. Keep private conversations private.",
      color: "border-destructive",
    },
  ]

  return (
    <section id="rules" className="py-20 bg-muted/30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-16 space-y-4">
          <h2 className="text-4xl md:text-5xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
            <span className="gradient-text">Community Rules</span>
          </h2>
          <div className="w-20 h-1 bg-gradient-to-r from-primary via-secondary to-accent mx-auto rounded-full" />
          <p className="text-xl text-muted-foreground max-w-3xl mx-auto leading-relaxed text-balance">
            To keep The Den a safe and welcoming space, we ask all members to follow these simple rules and use common sense.
          </p>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {rules.map((rule, index) => (
            <Card key={index} className={`border-t-4 ${rule.color} hover:shadow-lg transition-all duration-300`}>
              <CardContent className="p-6 space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-muted rounded-lg flex items-center justify-center flex-shrink-0">
                    <rule.icon className="w-5 h-5 text-foreground" />
                  </div>
                  <h3 className="text-lg font-bold" style={{ fontFamily: "var(--font-display)" }}>
                    {index + 1}. {rule.title}
                  </h3>
                </div>
                <p className="text-muted-foreground leading-relaxed text-sm">{rule.description}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
