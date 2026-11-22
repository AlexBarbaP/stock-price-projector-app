import { defineConfig } from "@hey-api/openapi-ts";

export default defineConfig({
  input: "../openapi.json",
  output: { path: "src/api/generated" },
  plugins: [
    // Empty baseUrl: the SPA calls same-origin /api/... (Vite proxies it in dev).
    { name: "@hey-api/client-fetch", baseUrl: "" },
    "@hey-api/typescript",
    "@hey-api/sdk",
    "@tanstack/react-query",
  ],
});
