// Who can read and edit which wiki page. Used by the pages and the API so they can't disagree.
import type { WikiUser } from "@/lib/wiki-auth"

export type Level = "public" | "member" | "staff" | "admin"
const ORDER: string[] = ["public", "member", "staff", "admin"]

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

export function canEdit(page: { slug: string[]; group: string; access: string } | undefined, level: string) {
  if (!page || level === "public" || !canSee(page.access, level)) return false
  if (level === "admin") return true
  const locked = page.group === "Botkisser" || page.group === "Botkisser Commands" || page.group === "Staff & Admin" ||
    page.group.startsWith("ARG") || ["the-den/rules", "the-den/about"].includes(page.slug.join("/"))
  return !locked
}
