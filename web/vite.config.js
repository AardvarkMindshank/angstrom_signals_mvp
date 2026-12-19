import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { execSync } from "node:child_process";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join } from "node:path";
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

// 🛡️ Content-Security-Policy (security review, 19 Dec 2026): scripts only from this site, plus the page's own inline
// scripts by their exact hash (worked out from the built page, so a change to them can't be forgotten); no plugins, no
// framing by other sites, no <base> tricks. Data, images and styles stay open (many hosts: the database, the data
// service, coin logos, fonts). Appended to the built .htaccess; tests/test_csp.py checks it.
let outDir = "dist";
const csp = { name: "csp-header", configResolved(c) { outDir = c.build.outDir; }, closeBundle() {
  // every built page's inline scripts (index.html, tiktok-callback.html and any other page the folder serves)
  const pages = readdirSync(outDir).filter((f) => f.endsWith(".html"));
  const hashes = [...new Set(pages.flatMap((f) => [...readFileSync(join(outDir, f), "utf8")
    .matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
    .map((m) => `'sha256-${createHash("sha256").update(m[1], "utf8").digest("base64")}'`)))];
  const policy = ["script-src 'self' " + hashes.join(" "), "object-src 'none'", "base-uri 'self'", "frame-ancestors 'self'",
    "form-action 'self'"].join("; ");
  const file = join(outDir, ".htaccess");
  const was = readFileSync(file, "utf8");
  writeFileSync(file, was + `\n<IfModule mod_headers.c>\n  Header always set Content-Security-Policy "${policy}"\n  Header always set X-Content-Type-Options "nosniff"\n  Header always set Referrer-Policy "strict-origin-when-cross-origin"\n</IfModule>\n`);
} };

export default defineConfig({
  plugins: [react(), stamp, csp],
  define: { __BUILD__: JSON.stringify(BUILD), __VERSION__: JSON.stringify(VERSION), __BUILD_NO__: JSON.stringify(NUMBER),
    __COMMIT__: JSON.stringify(COMMIT), __BUILT_AT__: JSON.stringify(BUILT_AT) },
  base: process.env.VITE_BASE || "/new/",
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false, chunkSizeWarningLimit: 900 },
});
