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
    const arcade = "https://den-arcade.vercel.app"
    return [
      { source: "/music", destination: `${arcade}/music` },
      { source: "/music/:path*", destination: `${arcade}/music/:path*` },
      { source: "/api/music/:path*", destination: `${arcade}/api/music/:path*` },
      { source: "/winter/:path*", destination: `${arcade}/winter/:path*` },
      { source: "/api/winter/:path*", destination: `${arcade}/api/winter/:path*` },
      { source: "/debrief/:path*", destination: `${arcade}/debrief/:path*` },
      { source: "/api/debrief/:path*", destination: `${arcade}/api/debrief/:path*` },
      { source: "/api/debrief", destination: `${arcade}/api/debrief` },
      { source: "/api/countdown", destination: `${arcade}/api/countdown` },
      { source: "/api/login", destination: `${arcade}/api/login` },
      { source: "/games/:path*", destination: `${arcade}/games/:path*` },
    ]
  },
}

export default nextConfig
