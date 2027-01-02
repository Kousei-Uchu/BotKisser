const host = process.env.VERCEL_PROJECT_PRODUCTION_URL

/** Where the site lives, for absolute links in previews and the sitemap. */
export const siteUrl = (process.env.SITE_URL || (host ? `https://${host}` : "https://theden.rens.place")).replace(/\/$/, "")
