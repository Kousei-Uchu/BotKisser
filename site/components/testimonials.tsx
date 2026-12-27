import { Card, CardContent } from "@/components/ui/card"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"

export function Testimonials() {
  const testimonials = [
    {
      name: "Imp",
      image: "https://cdn.discordapp.com/avatars/616354877299490838/21aab465b3d73dd983d50dbf69603fbc.webp?size=240",
      memberSince: "Oct 2024",
      quote: "This place has really helped me expand my horizons. Absolutely hoping it'll do the same for you.",
    },
    {
      name: "Tyto",
      image: "https://cdn.discordapp.com/avatars/758392741284937780/baa0a8efdd690b7a11c164610609b4b3.webp?size=240",
      memberSince: "Oct 2024",
      quote:
        "I just love how this server has become such a safespace for young furs. It seems like every furry server is either wayyyy to big or 18+. I like that all the young furs get to hang out here and meet eachother. Thank you kousei <3",
    },
    {
      name: "Synth",
      image: "https://cdn.discordapp.com/avatars/729061691287011412/666ff1ae2d9bf5c8ddb8691645ca8218.webp?size=240",
      memberSince: "Nov 2024",
      quote:
        "This is one of the only few servers I stayed for a long time and be active, the den always felt so welcoming compared to other servers",
    },
  ]

  return (
    <section className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Community</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">
            What members <span className="gradient-text">say</span>
          </h2>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {testimonials.map((testimonial, index) => (
            <Card key={index} className="bg-card/80 border-border">
              <CardContent className="p-7 space-y-5">
                <p className="text-muted-foreground leading-relaxed text-sm">"{testimonial.quote}"</p>
                <div className="flex items-center gap-3 pt-2 border-t border-border">
                  <Avatar className="w-10 h-10 border border-border">
                    <AvatarImage src={testimonial.image || "/placeholder.svg"} alt={testimonial.name} />
                    <AvatarFallback>{testimonial.name[0]}</AvatarFallback>
                  </Avatar>
                  <div>
                    <h4 className="font-semibold text-sm">{testimonial.name}</h4>
                    <p className="text-xs text-muted-foreground">Member since {testimonial.memberSince}</p>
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
