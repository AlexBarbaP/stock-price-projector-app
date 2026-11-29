import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { configDefaults } from "vitest/config";

// A fixed zone that is not UTC and not Amsterdam, so a date helper that reads the machine zone
// (instead of Europe/Amsterdam) fails here even on a UTC laptop or CI runner.
process.env.TZ = "America/Los_Angeles";

export default defineConfig(({ mode }) => {
  // API_PORT comes from the repo-root .env (same file the backend uses).
  const env = loadEnv(mode, path.resolve(import.meta.dirname, ".."), "");
  const apiPort = process.env.API_PORT ?? env.API_PORT ?? "8000";
  return {
    plugins: [react(), tailwindcss()],
    resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
    server: {
      proxy: { "/api": `http://127.0.0.1:${apiPort}` },
    },
    test: {
      environment: "jsdom",
      globals: true,
      include: ["src/**/*.{test,spec}.{ts,tsx}"],
      exclude: [...configDefaults.exclude, "**/.worktrees/**"],
      setupFiles: ["./src/test/setup.ts"],
    },
  };
});
