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
      { source: "/arg/wiki", destination: "/wiki/arg/musical-memories", permanent: false },
      { source: "/arg/wiki/", destination: "/wiki/arg/musical-memories", permanent: false },
    ]
  },
}

export default nextConfig
