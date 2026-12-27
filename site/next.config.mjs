/** @type {import('next').NextConfig} */
const nextConfig = {
  typescript: {
    ignoreBuildErrors: true,
  },
  images: {
    unoptimized: true,
  },
  async redirects() {
    return [
      { source: "/arg/wiki", destination: "/wiki", permanent: true },
      { source: "/arg/wiki/", destination: "/wiki", permanent: true },
    ]
  },
  async rewrites() {
    return [
      { source: "/wiki", destination: "/wiki/index.html" },
    ]
  },
}

export default nextConfig
