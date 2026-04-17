import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone", // required for Docker production build
  reactStrictMode: true,
  
  // Allow images from API domain
  images: {
    remotePatterns: [
      {
        protocol: "http",
        hostname: "localhost",
        port: "8000",
      },
    ],
  },

  // Proxy API calls in dev to avoid CORS
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
