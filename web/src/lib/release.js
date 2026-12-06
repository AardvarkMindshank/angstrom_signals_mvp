import { lang } from "./i18n.js";

// 🏷️ Versions and release notes (6 Dec 2026). VERSION is the newest named release (releases/releases.json), BUILD_NO
// counts every change made to MarketNavi, and both are baked in when the app is built (web/vite.config.js). The
// release notes themselves are fetched fresh (releases.json, published beside the app), so the update bar can show
// what a newer build brings before it's loaded.
export const VERSION = typeof __VERSION__ === "string" ? __VERSION__ : "";
export const BUILD_NO = typeof __BUILD_NO__ === "number" ? __BUILD_NO__ : 0;
export const COMMIT = typeof __COMMIT__ === "string" ? __COMMIT__ : "";
export const BUILT_AT = typeof __BUILT_AT__ === "string" ? __BUILT_AT__ : "";

// "2026.12.1 (build 445)": what a member copies for support, and what a feedback note carries.
export const versionLine = () => (VERSION ? `MarketNavi ${VERSION} (build ${BUILD_NO})` : `MarketNavi build ${BUILD_NO}`);

// A release note's text in the member's language (English when there's no translation).
export const txt = (v) => (v == null ? "" : typeof v === "string" ? v : v[lang] || v.en || "");

let memo = null;
export function releases(fresh = false) {
  if (memo && !fresh) return memo;
  memo = fetch(`${import.meta.env.BASE_URL}releases.json?t=${Date.now()}`, { cache: "no-store" })
    .then((r) => (r.ok ? r.json() : { releases: [] })).catch(() => ({ releases: [] }));
  return memo;
}

// The newest version published beside the app (version.json): {build, number, version, commit, at}.
export async function published() {
  try {
    const r = await fetch(`${import.meta.env.BASE_URL}version.json?t=${Date.now()}`, { cache: "no-store" });
    return r.ok ? await r.json() : null;
  } catch (e) { return null; }
}
