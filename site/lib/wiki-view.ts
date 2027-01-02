// Shared loading for the page screens: finds the page and says what this viewer may do with it.
import { notFound } from "next/navigation"
import { getViewer } from "@/lib/wiki-identity"
import { canEdit, canPublish, canSee, isStaff } from "@/lib/wiki-permissions"
import { findPage, slugOf } from "@/lib/wiki-pages"

export async function openPage(parts: string[]) {
  const slug = slugOf(parts)
  const page = await findPage(slug)
  if (!page) notFound()
  const viewer = await getViewer()
  return {
    ...viewer, slug, page,
    visible: canSee(page.access, viewer.level), staff: isStaff(viewer.level),
    edit: canEdit(page, viewer.level), publish: canPublish(page, viewer.level),
    member: viewer.level !== "public",
  }
}
