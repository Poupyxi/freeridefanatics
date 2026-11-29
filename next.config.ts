import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: false,
  images: { unoptimized: true },
  env: { NEXT_PUBLIC_RF_BUILD_ENV: process.env.RF_BUILD_ENV === "preprod" ? "preprod" : "production" },
};

export default nextConfig;
