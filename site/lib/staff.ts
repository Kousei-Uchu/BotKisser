export type StaffMember = {
  id: string
  name: string
  username: string
  avatar: string | null
  role: string
  roleId: string
  order: number
}

export async function getStaffMembers(): Promise<StaffMember[]> {
  // Baked into generated.json at deploy/sync time (no Discord bot token needed at runtime).
  try {
    const generated = (await import("@/content/generated.json")).default as any
    const staff = generated?.staff
    if (Array.isArray(staff) && staff.length) {
      return staff.map((m: any, i: number) => ({
        id: String(m?.id || ""),
        name: String(m?.name || m?.username || "Unknown"),
        username: String(m?.username || ""),
        avatar: m?.avatar ? String(m.avatar) : null,
        role: String(m?.role || "Staff"),
        roleId: String(m?.roleId || ""),
        order: Number.isFinite(Number(m?.order)) ? Number(m.order) : i,
      }))
    }
  } catch {
    // ignore
  }
  return []
}
