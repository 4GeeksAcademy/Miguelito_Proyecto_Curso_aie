import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async rewrites() {
    const apiOrigin = process.env.HEALTHCORE_API_ORIGIN ?? "http://localhost:8000";
    return [{ source: "/api/healthcore/:path*", destination: `${apiOrigin}/:path*` }];
  },
};

export default nextConfig;
