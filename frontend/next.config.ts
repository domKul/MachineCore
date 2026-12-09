import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  skipTrailingSlashRedirect: true,
  async rewrites() {
    const apiOrigin = process.env.INTERNAL_API_URL ?? "http://backend:8000";
    return [{ source: "/api/:path*", destination: `${apiOrigin}/api/:path*/` }];
  },
};

export default nextConfig;
