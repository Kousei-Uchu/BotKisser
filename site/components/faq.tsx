import { getSiteContent } from "@/lib/site-content"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"

export function Faq() {
  const { faq } = getSiteContent() as any
  const items = (faq?.items || []) as { question: string; answer: string }[]
  if (!items.length) return null

  return (
    <section id="faq" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{faq?.eyebrow || "FAQ"}</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{faq?.title || "Frequently asked questions"}</h2>
          {faq?.subtitle ? <p className="text-lg text-muted-foreground leading-relaxed">{faq.subtitle}</p> : null}
        </div>

        <div className="max-w-3xl">
          <Accordion type="single" collapsible className="space-y-3">
            {items.map((item, index) => (
              <AccordionItem
                key={index}
                value={`faq-${index}`}
                className="bg-card/80 border border-border rounded-xl px-6 border-b-0 data-[state=open]:border-primary/25"
              >
                <AccordionTrigger className="text-base font-semibold hover:no-underline py-5">
                  {item.question}
                </AccordionTrigger>
                <AccordionContent className="text-muted-foreground leading-relaxed pb-5">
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
