import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

// The MarketNavi app: a static site, built and copied to HostGator by .github/workflows/deploy-new-app.yml. Built
// twice: for marketnavi.ai/new/ (base /new/, the default) and for app.marketnavi.ai (VITE_BASE=/). It talks to the same database as the classic app, with the member's own
// sign-in, so the database's row rules apply exactly as they do today.
// Each build's own stamp: baked into the app (__BUILD__) and written beside it as version.json, which the open app
// checks when it comes back to the screen, to offer "A new version is ready" (components/Freshness.jsx).
const BUILD = process.env.GITHUB_SHA ? process.env.GITHUB_SHA.slice(0, 12) : String(Date.now());

// 🏷️ Versions (6 Dec 2026): the build number counts every change made to MarketNavi (git's commit count, so it only
// goes up), and the version is the newest release in releases/releases.json, where release notes are written. A
// release's "build" is the build it first went out at: worked out from git when the file leaves it empty.
const git = (cmd, fallback = "") => { try { return execSync(cmd, { stdio: ["ignore", "pipe", "ignore"] }).toString().trim(); } catch (e) { return fallback; } };
const RELEASES_FILE = fileURLToPath(new URL("../releases/releases.json", import.meta.url));
const NUMBER = Number(git("git rev-list --count HEAD", "0")) || 0;
const COMMIT = (process.env.GITHUB_SHA || git("git rev-parse HEAD")).slice(0, 7);
const BUILT_AT = new Date().toISOString();
function releases() {
  const r = JSON.parse(readFileSync(RELEASES_FILE, "utf8"));
  for (const x of r.releases || []) {
    if (x.build) continue;
    const first = git(`git log --reverse --format=%H -S "\\"version\\": \\"${x.version}\\"" -- ../releases/releases.json`).split("\n")[0];
    x.build = (first && Number(git(`git rev-list --count ${first}`))) || NUMBER;
  }
  for (const x of r.releases || []) delete x.social;   // the socials' posts stay out of the app (release_post.py)
  delete r._about;
  return r;
}
const REL = releases();
const VERSION = (REL.releases && REL.releases[0] && REL.releases[0].version) || "";
const stamp = { name: "build-stamp", generateBundle() {
  this.emitFile({ type: "asset", fileName: "version.json", source: JSON.stringify({ build: BUILD, number: NUMBER, version: VERSION, commit: COMMIT, at: BUILT_AT }) });
  this.emitFile({ type: "asset", fileName: "releases.json", source: JSON.stringify(REL) });
} };

export default defineConfig({
  plugins: [react(), stamp],
  define: { __BUILD__: JSON.stringify(BUILD), __VERSION__: JSON.stringify(VERSION), __BUILD_NO__: JSON.stringify(NUMBER),
    __COMMIT__: JSON.stringify(COMMIT), __BUILT_AT__: JSON.stringify(BUILT_AT) },
  base: process.env.VITE_BASE || "/new/",
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false, chunkSizeWarningLimit: 900 },
});
