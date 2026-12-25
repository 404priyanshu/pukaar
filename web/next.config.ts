import type { NextConfig } from "next";

const server = process.env.SERVER_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // Builds a small server for the Docker image.
  output: "standalone",
  // Keeps the development badge out of screen recordings.
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${server}/api/:path*` }];
  },
};

export default nextConfig;
