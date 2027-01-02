import { Navigation } from "@/components/navigation"
import Link from "next/link"

export const metadata = {
  title: "Terms of Service for Botkisser and The Den",
  description: "Terms of Service for Botkisser and The Den services.",
}

export default function TermsPage() {
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Legal</p>
        <h1 className="mt-3 text-4xl font-bold tracking-[-1px]">Terms of Service</h1>
        <p className="mt-3 text-muted-foreground">Last updated: 29 December 2026</p>

        <div className="mt-10 space-y-8 text-muted-foreground leading-relaxed">
          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">1. Acceptance</h2>
            <p>By using <strong className="text-foreground">Botkisser</strong>, The Den website, Den wiki, Den Arcade, Den Debrief, or related services (the “Service”), you agree to these Terms. If you do not agree, do not use the Service.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">2. What the Service is</h2>
            <p>Botkisser is a Discord bot and companion web service for The Den community. Features may include moderation tools, leveling, tickets, reports, games/arcade activities, debriefs, wiki access, and other community features. Features may change, be added, or be removed at any time.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">3. Eligibility and Discord rules</h2>
            <p>You must follow Discord’s Terms of Service, Community Guidelines, and any other rules that apply to your use of Discord. You are also responsible for following The Den’s server rules when using Botkisser in The Den.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">4. Acceptable use</h2>
            <p>You agree not to:</p>
            <ul className="list-disc pl-6 mt-3 space-y-2">
              <li>Use the Service to break laws, Discord rules, or server rules.</li>
              <li>Harass, abuse, threaten, or harm others.</li>
              <li>Attempt to exploit, spam, overload, disrupt, or reverse-engineer the Service.</li>
              <li>Use bots, scripts, or automation to abuse commands, games, leveling, or other systems except where explicitly allowed.</li>
              <li>Attempt to bypass permissions, access controls, or moderation actions.</li>
              <li>Use the Service to distribute malware, scams, phishing links, or illegal content.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">5. Moderation and enforcement</h2>
            <p>Aspen, who runs Botkisser, and The Den staff may restrict, remove, or limit access to Botkisser features, wiki pages, or community services at their discretion for safety, moderation, or operational reasons. Botkisser may also apply automated or staff-triggered moderation actions where configured.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">6. User content</h2>
            <p>You are responsible for content you submit through the Service (such as commands, reports, tickets, wiki edits, or messages). You grant us permission to store and use that content as needed to operate the Service (for example, displaying a wiki edit, processing a ticket, or generating a debrief).</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">7. Availability</h2>
            <p>The Service is provided on an “as is” and “as available” basis. We do not guarantee uptime, availability, accuracy, or that the Service will be error-free. Features may be changed or discontinued at any time.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">8. Disclaimers and limitation of liability</h2>
            <p>To the fullest extent permitted by law, the Service is provided without warranties of any kind. The Den admins/operators are not liable for indirect, incidental, special, consequential, or punitive damages, or for any loss of data, access, or goodwill arising from your use of the Service.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">9. Termination</h2>
            <p>We may suspend or terminate access to the Service at any time for any reason, including violations of these Terms or community safety concerns. You may stop using the Service at any time.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">10. Changes to these Terms</h2>
            <p>We may update these Terms from time to time. The “Last updated” date at the top of this page will be revised when we do. Continued use of the Service after changes means you accept the updated Terms.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">11. Contact</h2>
            <p>For questions about these Terms, message Aspen through the Discord server.</p>
          </section>
        </div>

        <div className="mt-12 pt-6 border-t border-border flex flex-wrap gap-4 text-sm">
          <Link href="/privacy" className="text-primary hover:underline">Privacy Policy</Link>
          <Link href="/" className="text-muted-foreground hover:text-primary">Home</Link>
        </div>
      </div>
    </main>
  )
}
