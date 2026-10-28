/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import path from "node:path";
import { defineConfig } from "vite";

// Annx reuses LifeAnnx design tokens and UI components read-only through the @lifeannx alias.
// dedupe keeps a single React instance even though those files live next to frontend/node_modules.
const lifeannxSrc = path.resolve(__dirname, "../frontend/src");
const apiTarget = process.env.ANNX_API_URL ?? "http://127.0.0.1:8100";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@lifeannx": lifeannxSrc },
    dedupe: ["react", "react-dom", "react-router-dom"],
  },
  server: {
    port: 5273,
    strictPort: true,
    // /api/v1 is the LifeAnnx life-insurance API, served by the same Annx app since plan U1.
    proxy: { "/api/annx": apiTarget, "/api/v1": apiTarget, "/healthz": apiTarget },
    fs: { allow: [__dirname, lifeannxSrc] },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
