import { Card, CardContent } from "@/components/ui/card"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { getSiteContent, getTestimonials } from "@/lib/site-content"

export function Testimonials() {
  const { testimonials } = getSiteContent() as any
  const items = getTestimonials() as any[]
  return (
    <section className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{testimonials?.eyebrow}</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{testimonials?.title}</h2>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {items.map((testimonial: any, index: number) => (
            <Card key={index} className="bg-card/80 border-border">
              <CardContent className="p-7 space-y-5">
                <p className="text-muted-foreground leading-relaxed text-sm">"{testimonial.quote}"</p>
                <div className="flex items-center gap-3 pt-2 border-t border-border">
                  <Avatar className="w-10 h-10 border border-border">
                    <AvatarImage src={testimonial.image || "/placeholder.svg"} alt={testimonial.name} />
                    <AvatarFallback>{(testimonial.name || "?")[0]}</AvatarFallback>
                  </Avatar>
                  <div>
                    <h4 className="font-semibold text-sm">{testimonial.name}</h4>
                    <p className="text-xs text-muted-foreground">{testimonial.memberSince ? `Member since ${testimonial.memberSince}` : "Community member"}</p>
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
