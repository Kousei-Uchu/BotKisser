import { Card, CardContent } from "@/components/ui/card"
import { ShieldCheck, Heart, MessageSquareOff, AlertTriangle, Users, Lock } from "lucide-react"

export function Rules() {
  const rules = [
    {
      icon: Heart,
      title: "Be Respectful",
      description: "Treat all members with kindness. No harassment, discrimination, or hate speech of any kind (including toward yourself).",
    },
    {
      icon: ShieldCheck,
      title: "Keep it SFW",
      description: "Keep content appropriate for ages 13+. NSFW content must go elsewhere. If you see something off, report it.",
    },
    {
      icon: MessageSquareOff,
      title: "No Spam",
      description: "Avoid excessive messaging, pinging, or self-promotion. Use the right channels so everyone has a good time.",
    },
    {
      icon: AlertTriangle,
      title: "Listen to Staff",
      description: "Respect moderator decisions and follow their instructions. We have processes for disputes if something feels off.",
    },
    {
      icon: Users,
      title: "Be Yourself",
      description: "Authentic expression is welcome here, while keeping the space safe and comfortable for everyone.",
    },
    {
      icon: Lock,
      title: "Privacy Matters",
      description: "Don't share personal information about yourself or others. Keep private conversations private.",
    },
  ]

  return (
    <section id="rules" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Rules</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">
            Community <span className="gradient-text">rules</span>
          </h2>
          <p className="text-lg text-muted-foreground leading-relaxed">
            A few simple rules to keep The Den safe and welcoming. Use common sense.
          </p>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {rules.map((rule, index) => (
            <Card key={index} className="bg-card/80 border-border hover:border-primary/20 transition-all duration-200">
              <CardContent className="p-6 space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-muted border border-border rounded-lg flex items-center justify-center flex-shrink-0">
                    <rule.icon className="w-5 h-5 text-primary" />
                  </div>
                  <h3 className="text-base font-semibold tracking-[-0.2px]">
                    <span className="text-muted-foreground mr-1">{index + 1}.</span> {rule.title}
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
