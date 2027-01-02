import { Navigation } from "@/components/navigation"
import Link from "next/link"

export const metadata = {
  title: "Privacy Policy for Botkisser and The Den",
  description: "Privacy Policy for Botkisser and The Den services.",
}

export default function PrivacyPage() {
  return (
    <main className="min-h-screen bg-background">
      <Navigation />
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">Legal</p>
        <h1 className="mt-3 text-4xl font-bold tracking-[-1px]">Privacy Policy</h1>
        <p className="mt-3 text-muted-foreground">Last updated: 2 January 2027</p>

        <div className="mt-10 space-y-8 text-muted-foreground leading-relaxed">
          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">1. Who we are</h2>
            <p><strong className="text-foreground">Botkisser</strong> is a Discord bot and related web services built and run by Aspen for <strong className="text-foreground">The Den</strong> Discord community. This policy explains what data Botkisser collects, how it is used, and your choices.</p>
            <p className="mt-3">Related services include the Botkisser Discord bot, The Den website (<code className="px-1.5 py-0.5 rounded bg-muted text-foreground text-sm">theden.rens.place</code>), the Den wiki, Den Arcade/activities, and Den Debrief pages.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">2. Data we collect</h2>
            <p>Botkisser only collects data needed to operate its features. Depending on how you use the service, this may include:</p>
            <ul className="list-disc pl-6 mt-3 space-y-2">
              <li><strong className="text-foreground">Discord account and server identifiers:</strong> user IDs, usernames/display names, avatars, server/guild IDs, channel IDs, role IDs, and message IDs.</li>
              <li><strong className="text-foreground">Server activity and feature data:</strong> the full text of messages (including edits and deletions where Discord provides them), message/activity counts, online status and games Discord shows you playing, leveling/XP progress, command usage needed for features, and game/arcade participation data.</li>
              <li><strong className="text-foreground">Moderation data:</strong> warnings, notes, moderation case history, timeouts/mutes/bans, reasons, and related staff-action records.</li>
              <li><strong className="text-foreground">Support/ticket data:</strong> ticket metadata and messages/content needed to handle support tickets.</li>
              <li><strong className="text-foreground">Debrief data:</strong> data used to generate your personal Den Debrief page/poster.</li>
              <li><strong className="text-foreground">Wiki/site account data:</strong> when you sign in to the wiki with Discord, we receive your Discord ID, username, avatar, and server/role membership information needed to check access.</li>
              <li><strong className="text-foreground">Content you submit:</strong> messages/inputs you provide to commands, wiki edits, reports, and other features you choose to use.</li>
              <li><strong className="text-foreground">Technical data:</strong> basic logs and operational data needed for security, debugging, and reliability.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">3. How we use data</h2>
            <ul className="list-disc pl-6 space-y-2">
              <li>To provide and operate Botkisser features (moderation, leveling, tickets, debriefs, arcade, wiki, site features).</li>
              <li>To authenticate users and enforce permissions/role-based access.</li>
              <li>To keep communities safe and maintain moderation records.</li>
              <li>To prevent abuse, troubleshoot issues, and improve reliability.</li>
              <li>To generate user-requested outputs (such as debrief links/posters or wiki revisions).</li>
            </ul>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">4. Where data is stored</h2>
            <p>Botkisser data is stored in systems used by the service, which may include:</p>
            <ul className="list-disc pl-6 mt-3 space-y-2">
              <li>Self-hosted bot storage (such as SQLite/files on the bot host).</li>
              <li>Redis/Upstash for shared app state (such as arcade/wiki/site data).</li>
              <li>Vercel for hosting the website and web services.</li>
              <li>Google Gemini, which some Arcade games use to judge the answers you type and to write questions. Please don’t put personal details in game answers.</li>
              <li>Discord, when you interact through Discord (subject to Discord’s own policies).</li>
            </ul>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">5. Sharing</h2>
            <p>We do <strong className="text-foreground">not</strong> sell your personal data.</p>
            <p className="mt-3">Data may be shared only as needed to operate the service (for example, with service providers like Discord, Vercel, Upstash, or Google (Gemini)), when required by law, or to protect the safety and integrity of the service/community.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">6. Retention</h2>
            <p>We keep data for as long as needed for the feature it supports, safety/moderation needs, and legitimate operational purposes. The event database that holds message text has no automatic deletion. The bot also keeps daily backups of wiki pages, forms and applications for 14 days. Deleted and edited messages can also be posted to staff log channels. Some data may be kept longer where needed for moderation history, auditability, or backups. Old analytics data may be archived or condensed.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">7. Your choices and requests</h2>
            <p>You can stop using Botkisser at any time by not interacting with the bot/services. You may also request access to or deletion of certain data, where reasonably possible and not in conflict with safety, moderation, or legal obligations.</p>
            <p className="mt-3">To make a privacy request, message Aspen, who runs Botkisser, on Discord. Please include enough detail for us to locate the relevant data (for example, your Discord user ID).</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">8. Children</h2>
            <p>Botkisser is intended for use in accordance with Discord’s rules and age requirements. We do not knowingly collect personal information from children under 13. If you believe such data has been provided, contact us so we can review it.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">9. Security</h2>
            <p>We take reasonable measures to protect data, but no system is 100% secure. Please avoid sharing sensitive personal information through bot commands, tickets, or public channels.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">10. Changes</h2>
            <p>We may update this policy as Botkisser changes. The “Last updated” date at the top of this page will be revised when we do.</p>
          </section>

          <section>
            <h2 className="text-xl font-semibold text-foreground mb-3">11. Contact</h2>
            <p>For privacy questions or requests, message Aspen through the Discord server.</p>
          </section>
        </div>

        <div className="mt-12 pt-6 border-t border-border flex flex-wrap gap-4 text-sm">
          <Link href="/terms" className="text-primary hover:underline">Terms of Service</Link>
          <Link href="/" className="text-muted-foreground hover:text-primary">Home</Link>
        </div>
      </div>
    </main>
  )
}
