import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A separate output folder lets the browser test build (NEXT_DIST_DIR=.next-e2e) run beside a dev or production build.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  cacheComponents: true,
  partialPrefetching: true,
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
