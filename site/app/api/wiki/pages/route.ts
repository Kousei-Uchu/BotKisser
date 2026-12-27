import { NextResponse } from "next/server"
import { getWikiConfig } from "@/lib/wiki-access"

export async function GET() {
  const config = getWikiConfig()
  // Public-safe metadata only. Actual gated content should be served by a protected route.
  return NextResponse.json({
    version: config.version,
    defaultAccess: config.defaultAccess,
    roles: config.roles,
    pages: config.pages.map((p) => ({
      slug: p.slug,
      title: p.title,
      path: p.path,
      access: p.access,
    })),
    auth: {
      mode: config.auth?.mode || "discord",
      provider: config.auth?.provider || "discord-oauth",
      note: "Foundation only: no session enforcement yet.",
    },
  })
}
