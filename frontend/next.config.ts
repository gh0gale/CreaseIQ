import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A separate output folder lets the browser test build (NEXT_DIST_DIR=.next-e2e) run beside a dev or production build.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  cacheComponents: true,
  partialPrefetching: true,
  // Conservative production headers (M9.2). No Content-Security-Policy: Next.js inline bootstrap scripts would need
  // per-request nonces, which a static prerendered site cannot carry (see docs/deployment_runbook.md).
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
