// Who can read, edit and review which wiki page. Pages and server actions both use this so they can't disagree.
import type { WikiUser } from "@/lib/wiki-auth"

export type Level = "public" | "member" | "staff" | "admin"
type PageMeta = { slug: string[]; group: string; access: string }
const ORDER: string[] = ["public", "member", "staff", "admin"]

// Core pages: members' edits wait for staff approval
const CORE = ["", "the-den/about", "the-den/rules", "start/quick-start", "start/verification", "start/ban-appeals",
  "guides/moderator-applications", "botkisser/privacy-policy"]

export function levelFromUser(user: WikiUser | null): Level {
  if (!user || !user.guildMember) return "public"
  if (user.permissionLevel === "Aspen Only" || user.permissionLevel === "Admin") return "admin"
  if (user.permissionLevel === "Mod") return "staff"
  return "member"
}

export function canSee(access: string, level: string) {
  const need = ORDER.indexOf(access)
  return need !== -1 && ORDER.indexOf(level) >= need
}

export const isStaff = (level: string) => level === "staff" || level === "admin"

export function isCore(page: PageMeta) {
  return CORE.includes(page.slug.join("/")) || page.group === "Staff & Admin" || page.group.startsWith("ARG") ||
    page.group.startsWith("Botkisser")
}

/** Anyone signed in and in the server may suggest a change to anything they can read. */
export function canEdit(page: PageMeta | undefined, level: string) {
  return !!page && level !== "public" && canSee(page.access, level)
}

/** Staff publish straight away, and so do members on pages that aren't core. */
export function canPublish(page: PageMeta | undefined, level: string) {
  return canEdit(page, level) && (isStaff(level) || !isCore(page!))
}
