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
    <section className="py-20 paw-pattern">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-16 space-y-4">
          <h2 className="text-4xl md:text-5xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
            <span className="gradient-text">What Members Say</span>
          </h2>
          <div className="w-20 h-1 bg-gradient-to-r from-primary via-secondary to-accent mx-auto rounded-full" />
        </div>

        <div className="grid md:grid-cols-3 gap-8">
          {testimonials.map((testimonial, index) => (
            <Card key={index} className="hover:shadow-xl transition-all duration-300 hover:-translate-y-2">
              <CardContent className="p-8 space-y-6">
                <div className="flex items-center gap-4">
                  <Avatar className="w-14 h-14 border-2 border-primary/20">
                    <AvatarImage src={testimonial.image || "/placeholder.svg"} alt={testimonial.name} />
                    <AvatarFallback>{testimonial.name[0]}</AvatarFallback>
                  </Avatar>
                  <div>
                    <h4 className="font-bold text-lg">{testimonial.name}</h4>
                    <p className="text-sm text-muted-foreground">Member since {testimonial.memberSince}</p>
                  </div>
                </div>
                <p className="text-muted-foreground italic leading-relaxed">"{testimonial.quote}"</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
