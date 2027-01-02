/** @type {import('next').NextConfig} */
const nextConfig = {
  typescript: {
    ignoreBuildErrors: true,
  },
  images: {
    unoptimized: true,
  },
  // files the Activity's pages are built from, read when the page is asked for
  outputFileTracingIncludes: {
    "/activity": ["./activity/**", "./games/**"],
    "/game/*": ["./games/**"],
  },
  async redirects() {
    const old = (form, destination) => ({ source: "/verify", has: [{ type: "query", key: "form", value: form }], destination, permanent: false })
    return [
      { source: "/time/@:username", destination: "/time?username=:username", permanent: false },
      old("ban-appeal", "/ban-appeal"),
      old("moderator-application", "/moderator-application"),
      // Old .html addresses (already sent out in links) move to the clean ones. Query strings carry over.
      { source: "/winter/hearthwild.html", destination: "/winter", permanent: false },
      { source: "/music/player.html", destination: "/music", permanent: false },
      { source: "/:area(arcade|games|debrief|wiki-archive)/:path*/:page([^/]+).html", destination: "/:area/:path*/:page", permanent: false },
      { source: "/arg/wiki", destination: "/wiki/arg/musical-memories", permanent: false },
      { source: "/arg/wiki/", destination: "/wiki/arg/musical-memories", permanent: false },
    ]
  },
  async rewrites() {
    return [
      { source: "/music", destination: "/music/player.html" },
      { source: "/winter", destination: "/winter/hearthwild.html" },
      // Real files and app pages win over these, so assets are unaffected
      { source: "/:area(arcade|games|debrief|wiki-archive)/:path*/:page([^./]+)", destination: "/:area/:path*/:page.html" },
    ]
  },
}

export default nextConfig
