import wiki from "@/content/wiki.json"

export type WikiRole = keyof typeof wiki.roles
export type WikiPage = (typeof wiki.pages)[number]

export function getWikiConfig() {
  return wiki
}

export function getWikiPage(slug: string) {
  return wiki.pages.find((p) => p.slug === slug) || null
}

export function canAccessWikiPage(
  page: WikiPage | null,
  user: { loggedIn: boolean; isGuildMember?: boolean; commandPermissionLevel?: string } | null,
) {
  if (!page) return false
  const roleKey = (page.access || wiki.defaultAccess || "public") as WikiRole
  const role = (wiki.roles as any)[roleKey]
  if (!role) return roleKey === "public"
  if (!role.requiresLogin) return true
  if (!user?.loggedIn) return false
  if (role.requiresGuildMember && !user.isGuildMember) return false
  if (role.commandPermissionLevel) {
    const order = ["Public", "Helper", "Mod", "Admin", "Aspen Only"]
    const need = order.indexOf(role.commandPermissionLevel)
    const have = order.indexOf(user.commandPermissionLevel || "Public")
    return have >= need && need !== -1
  }
  return true
}
