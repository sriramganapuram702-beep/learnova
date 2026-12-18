import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async rewrites() {
    if (process.env.NODE_ENV === "development") {
      return [
        {
          source: "/api/v1/:path*",
          destination: "http://127.0.0.1:8000/api/v1/:path*",
        },
        {
          source: "/health",
          destination: "http://127.0.0.1:8000/health",
        },
      ];
    }
    return [];
  },
};

export default nextConfig;
