import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The MarketNavi app: a static site, built and copied to HostGator by .github/workflows/deploy-new-app.yml. Built
// twice: for marketnavi.ai/new/ (base /new/, the default) and for app.marketnavi.ai (VITE_BASE=/). It talks to the same database as the classic app, with the member's own
// sign-in, so the database's row rules apply exactly as they do today.
// Each build's own stamp: baked into the app (__BUILD__) and written beside it as version.json, which the open app
// checks when it comes back to the screen, to offer "A new version is ready" (components/Freshness.jsx).
const BUILD = process.env.GITHUB_SHA ? process.env.GITHUB_SHA.slice(0, 12) : String(Date.now());
const stamp = { name: "build-stamp", generateBundle() { this.emitFile({ type: "asset", fileName: "version.json", source: JSON.stringify({ build: BUILD }) }); } };

export default defineConfig({
  plugins: [react(), stamp],
  define: { __BUILD__: JSON.stringify(BUILD) },
  base: process.env.VITE_BASE || "/new/",
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false, chunkSizeWarningLimit: 900 },
});
