import type { MetadataRoute } from "next"
import { siteUrl } from "@/lib/site-url"

// public pages only
export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/wiki", "/verify", "/ban-appeal", "/moderator-application", "/privacy", "/terms"].map((path) => ({ url: `${siteUrl}${path}` }))
}
