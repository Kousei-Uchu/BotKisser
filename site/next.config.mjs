/** @type {import('next').NextConfig} */
const nextConfig = {
  typescript: {
    ignoreBuildErrors: true,
  },
  images: {
    unoptimized: true,
  },
  async redirects() {
    const old = (form, destination) => ({ source: "/verify", has: [{ type: "query", key: "form", value: form }], destination, permanent: false })
    return [
      { source: "/time/@:username", destination: "/time?username=:username", permanent: false },
      old("ban-appeal", "/ban-appeal"),
      old("moderator-application", "/moderator-application"),
      { source: "/arg/wiki", destination: "/wiki/arg/musical-memories", permanent: false },
      { source: "/arg/wiki/", destination: "/wiki/arg/musical-memories", permanent: false },
    ]
  },
  async rewrites() {
    return [
      { source: "/music", destination: "/music/player.html" },
    ]
  },
}

export default nextConfig
