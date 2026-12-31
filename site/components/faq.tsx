import { getSiteContent } from "@/lib/site-content"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"

export function Faq() {
  const { faq } = getSiteContent() as any
  const items = (faq?.items || []) as { question: string; answer: string }[]
  if (!items.length) return null

  return (
    <section id="faq" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)] lg:gap-16 items-start">
          <div className="space-y-4">
            <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{faq?.eyebrow || "FAQ"}</p>
            <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{faq?.title || "Frequently asked questions"}</h2>
            {faq?.subtitle ? <p className="text-lg text-muted-foreground leading-relaxed">{faq.subtitle}</p> : null}
          </div>

          <Accordion type="single" collapsible className="space-y-3">
            {items.map((item, index) => (
              <AccordionItem
                key={index}
                value={`faq-${index}`}
                className="bg-card/60 border border-border rounded-xl px-5 sm:px-6 border-b-0 data-[state=open]:border-primary/25 data-[state=open]:bg-card"
              >
                <AccordionTrigger className="text-left text-[15px] sm:text-base font-semibold hover:no-underline py-5 gap-4">
                  {item.question}
                </AccordionTrigger>
                <AccordionContent className="text-muted-foreground leading-relaxed pb-5 pr-8">
                  {item.answer}
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </div>
      </div>
    </section>
  )
}
