/** @type {import('next').NextConfig} */
const nextConfig = {
  typescript: {
    ignoreBuildErrors: true,
  },
  images: {
    unoptimized: true,
  },
  async rewrites() {
    return [
      { source: "/arg/wiki", destination: "/arg/wiki/index.html" },
    ]
  },
}

export default nextConfig
