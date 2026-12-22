import { execSync } from "node:child_process";
import type { NextConfig } from "next";

// The git commit, for /api/health.
function gitSha(): string {
  try {
    return execSync("git rev-parse HEAD", { encoding: "utf8" }).trim();
  } catch {
    return "dev";
  }
}

const nextConfig: NextConfig = {
  env: { GIT_SHA: gitSha() },
};

export default nextConfig;
