import type { NextConfig } from "next";

const API = process.env.EMR_API_URL || "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  async rewrites() {
    if (process.env.NEXT_PUBLIC_EMR_STATIC === "1") return [];
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
