import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The application version shown in the sidebar comes from package.json.
const { version } = JSON.parse(
  readFileSync(new URL("./package.json", import.meta.url), "utf8"),
) as { version: string };

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],

  define: {
    __APP_VERSION__: JSON.stringify(version),
  },

  server: {
    // Listen on IPv4 loopback: "localhost" can resolve to IPv6 (::1) only,
    // and Codespaces port forwarding then finds nothing on 127.0.0.1 (404).
    host: "127.0.0.1",
    // GitHub Codespaces opens the dev server under *.app.github.dev.
    allowedHosts: [".app.github.dev"],
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },

  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.{test,spec}.{ts,tsx}"],
    restoreMocks: true,
    // Slower Windows machines need more than the 5 s default for the largest
    // page tests; CI and fast machines are unaffected.
    testTimeout: 15_000,
  },
});
