// Built-in and member-made pages, plus the live blocks that pages can include.
import { cache } from "react"
import { wikiPages, type WikiPage } from "@/content/wiki-data"
import live from "@/content/wiki-live.json"
import generated from "@/content/generated.json"
import { getCustomPages } from "@/lib/wiki-store"

export type Page = WikiPage & { custom?: boolean }

export const allPages = cache(async (): Promise<Page[]> => {
  const custom = await getCustomPages().catch(() => [])
  return [...wikiPages, ...custom.filter((p) => !p.deleted).map((p) => ({ ...p, custom: true, body: `# ${p.title}\n\nThis page is empty. Edit it to add something.\n` }))]
})

export const slugOf = (parts: string[]) => (parts.join("/") === "home" ? "" : parts.join("/"))
export const findPage = async (slug: string) => (await allPages()).find((p) => p.slug.join("/") === slug)
export const pageHref = (slug: string, view = "") => {
  if (!view) return slug ? `/wiki/${slug}` : "/wiki"
  return `/wiki/${view}/${slug || "home"}`
}

const cell = (s: unknown) => String(s ?? "").replace(/\|/g, "/").replace(/\s+/g, " ").trim()
const table = (head: string[], rows: unknown[][]) =>
  [`| ${head.join(" | ")} |`, `| ${head.map(() => "---").join(" | ")} |`, ...rows.map((r) => `| ${r.map(cell).join(" | ")} |`)].join("\n")

const action = (a: any) => {
  const type = String(a?.type || "none")
  if (type === "none") return "No action"
  const minutes = Number(a?.duration_minutes || 0)
  const length = !minutes ? "" : minutes % 1440 === 0 ? ` (${minutes / 1440}d)` : minutes % 60 === 0 ? ` (${minutes / 60}h)` : ` (${minutes} min)`
  return type[0].toUpperCase() + type.slice(1) + length
}

const waiting = "_Not synced yet. This fills in the next time Botkisser syncs and deploys the site._"

const blocks: Record<string, (g: any) => string> = {
  rules: (g) => (g.rules?.length ? g.rules.map((r: any, i: number) => `${i + 1}. **${cell(r.title)}**: ${cell(r.description)}`).join("\n") : waiting),
  "rule-tiers": (g) => {
    if (!g.ruleEnforcement?.length) return waiting
    return g.ruleEnforcement.map((r: any, i: number) => {
      const rows = r.mode === "severity"
        ? ["mild", "moderate", "high"].map((s) => [s[0].toUpperCase() + s.slice(1), action(r[s])])
        : [["Any", action(r.action)]]
      return `### ${i + 1}. ${cell(r.title)}\n\n${cell(r.description)}\n\n${table(["Tier", "What happens"], rows)}`
    }).join("\n\n")
  },
  "command-permissions": (g) => {
    const rows = Object.entries(g.commandPermissions || {}).sort(([a], [b]) => a.localeCompare(b))
    return rows.length ? table(["Command", "Permission"], rows.map(([k, v]) => [`\`${k}\``, v])) : "_No server-specific overrides are synced. The defaults on each command page apply._"
  },
  channels: (g) => {
    if (!g.channels?.length) return waiting
    return g.channels.map((c: any) => `### ${cell(c.category)}\n\n${table(["Channel", "What it's for"], c.channels.map((ch: any) => [`${ch.voice ? "🔊 " : "#"}${ch.name}`, ch.topic || ""]))}`).join("\n\n")
  },
}

export const expand = (body: string) => body.replace(/^\{\{([\w-]+)\}\}$/gm, (all, name) => blocks[name]?.({ ...generated, ...live }) ?? all)
