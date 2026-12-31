import siteJson from "@/content/site.json"
import generatedJson from "@/content/generated.json"

const site: any = (siteJson as any).default ?? siteJson
const generated: any = (generatedJson as any).default ?? generatedJson

export type SiteContent = typeof site
export type GeneratedContent = typeof generated

export function getSiteContent() {
  return site as SiteContent
}

export function getGeneratedContent() {
  return generated as GeneratedContent
}

export function getRules() {
  const g = generated as GeneratedContent
  const s = site as SiteContent
  if (s.rules?.mode === "manual" && Array.isArray(s.rules.items) && s.rules.items.length) {
    return s.rules.items
  }
  return (g.rules || []).map((r: any) => ({ title: r.title, description: r.description }))
}

export function getTestimonials() {
  const g = generated as GeneratedContent
  const s = site as SiteContent
  const items = (g.testimonials && g.testimonials.length ? g.testimonials : s.testimonials?.items) || []
  return items
}

export function getMemberCountDisplay() {
  const g = generated as GeneratedContent
  return g.server?.memberCountDisplay || "75+"
}

export function getServerIconUrl() {
  const g = generated as GeneratedContent
  return g.server?.iconUrl || null
}

export function getTheme() {
  const g = generated as GeneratedContent
  const s = site as SiteContent
  return { ...(s.theme || {}), ...(g.theme || {}) }
}

export function getBakedStaff() {
  const g = generated as any
  return Array.isArray(g.staff) ? g.staff : []
}
