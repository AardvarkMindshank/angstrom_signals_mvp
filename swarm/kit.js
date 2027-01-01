// What a tester's script uses. Orders, posts, votes, feedback, invites, keys and members' data are always blocked. In "read"
// mode nothing is saved at all: the app is told the save worked. In "write" mode the demo account's own settings, alerts,
// journal, watchlists and Canvas items are saved, and its settings and watchlists are put back at the end.
const { chromium, devices } = require("playwright");
const fs = require("fs"), path = require("path");
const APP = "https://app.marketnavi.ai/", OUT = "/tmp/out", WRITE = process.env.MODE === "write";
fs.mkdirSync(OUT, { recursive: true });
const RPC_READ = new Set(["account_barred", "app_setting_get", "chat_feed", "chat_feed_page", "email_is_barred", "is_admin", "market_mood_crowd",
  "member_card", "my_groups", "my_profile", "sentiment_comments", "sentiment_crowd", "sentiment_replies", "shared_trades", "signup_is_open", "tides_crowd",
  "unread_asset", "unread_marks"]);
const RPC_WRITE = new Set(["settings_put", "watchlist_set", "analysis_archive_config", "analysis_rename_config", "analysis_restore_config"]);
const TABLE_WRITE = new Set(["user_preferences", "price_alerts", "alert_preferences", "journal_days", "chart_drawings", "trade_plans", "user_notifications"]);
const POST_READ = [/^\/sonar$/, /^\/chart$/, /^\/prism\/(board|history\/\w+)$/, /^\/lattice\/(group|set)\/(open|screen|try|search|study|delete-check)$/,
  /^\/funnels\/(open|screen|apply|provided)$/, /^\/navigator(\/stream)?$/];
const POST_WRITE = [/^\/lattice\/(group|set)\/save$/, /^\/funnels\/(save|delete)$/, /^\/prism\/action$/];
const cors = (r) => ({ "access-control-allow-origin": r.request().headers().origin || "*", "access-control-allow-headers": "*", "access-control-allow-credentials": "true", "access-control-expose-headers": "*" });
const log = { errors: [], blocked: [], failed: [], notes: [] };
let auth = null, browser = null;
// useTrade(): shows the Trade menu and ticket in this browser only (they are kept for the owner while in testing). The service still treats the demo account
// as an ordinary member: no orders, no owner data, no Admin pages.
let stay = []; const keepNew = (...k) => { stay = k; };      // settings changed on purpose, not put back
let trade = false; const useTrade = () => { trade = true; };
// an email address, a private feed link or a long token is never written down
const clean = (s) => String(s).replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, "[email]").replace(/(briefings\/)[\w-]{16,}/g, "$1[private]").replace(/\b[\w-]{32,}\b/g, "[long code]");
const say = (...a) => { const s = clean(a.map((x) => typeof x === "string" ? x : JSON.stringify(x)).join(" ")); log.notes.push(s); console.log(s.slice(0, 1500)); };

const VIEWS = { desktop: { viewport: { width: 1440, height: 900 } }, laptop: { viewport: { width: 1280, height: 720 } }, phone: devices["iPhone 13"], sideways: devices["iPhone 13 landscape"],
  small: devices["iPhone SE"], small_sideways: devices["iPhone SE landscape"], big: devices["iPhone 14 Pro Max"], ipad: devices["iPad Mini"] };

async function guard(route) {
  const q = route.request(), m = q.method(), u = new URL(q.url());
  if (m === "GET" || m === "HEAD" || m === "OPTIONS") return route.fallback();
  const no = (body = null, status = 200) => { log.blocked.push(`${m} ${u.pathname}`); return route.fulfill({ status, headers: cors(route), contentType: "application/json", body: JSON.stringify(body) }); };
  if (/supabase\.co$/.test(u.hostname)) {
    if (u.pathname.startsWith("/auth/v1/token") && /refresh_token/.test(u.search)) return route.fallback();
    if (u.pathname.startsWith("/auth/v1/")) return no({}, 200);                       // never sign out, change a password or an email
    let g = u.pathname.match(/^\/rest\/v1\/rpc\/(\w+)/);
    if (g && g[1] === "is_admin" && trade) return no(true);
    if (g && g[1] === "settings_put" && !WRITE) return no(JSON.parse(q.postData() || "{}").p_set || {});
    if (g) return RPC_READ.has(g[1]) || (WRITE && RPC_WRITE.has(g[1])) ? route.fallback() : no(null);
    g = u.pathname.match(/^\/rest\/v1\/(\w+)/);
    if (g && WRITE && TABLE_WRITE.has(g[1])) return route.fallback();
    let body = []; try { const b = JSON.parse(q.postData() || "[]"); body = Array.isArray(b) ? b : [b]; } catch (e) { /* none */ }
    return no(/pgrst\.object/.test(q.headers().accept || "") ? body[0] || {} : body, m === "POST" ? 201 : 200);
  }
  if (/onrender\.com$/.test(u.hostname)) {
    if (POST_READ.some((r) => r.test(u.pathname)) || (WRITE && POST_WRITE.some((r) => r.test(u.pathname)))) return route.fallback();
    return no({ ok: true, blocked_by_test: true });
  }
  return no({});
}

// open("phone", { night: true, hash: "tides", lang: "th", settle: 4000 }) gives a signed-in page
async function open(view = "desktop", { night = false, hash = "snapshot", settle = 4000, storage = {}, options = {} } = {}) {
  browser = browser || await chromium.launch();
  const ctx = await browser.newContext({ storageState: "/tmp/mn_state.json", colorScheme: night ? "dark" : "light", locale: "en-US", timezoneId: "Asia/Bangkok", ...VIEWS[view], defaultBrowserType: undefined, ...options });
  await ctx.addInitScript(([mode, more]) => { try { localStorage.setItem("mn_ui_mode", mode); if (localStorage.getItem("mn_panel_open") == null) localStorage.setItem("mn_panel_open", "false"); for (const k in more) localStorage.setItem(k, more[k]); } catch (e) { /* none */ } }, [night ? "night" : "day", storage]);
  await ctx.route("**/*", guard);
  const page = await ctx.newPage(); page.setDefaultTimeout(20000);
  page.on("pageerror", (e) => log.errors.push(`${view} ${new URL(page.url()).hash}: ${String(e).slice(0, 300)}`));
  page.on("request", (r) => { const h = r.headers(); if (!auth && /supabase\.co\/rest/.test(r.url()) && h.apikey && h.authorization) auth = { base: new URL(r.url()).origin, apikey: h.apikey, authorization: h.authorization }; });
  page.on("response", (r) => { if (r.status() >= 400) { const u = new URL(r.url()); log.failed.push(`${r.status()} ${r.request().method()} ${u.hostname.split(".")[0]}${u.pathname} on ${new URL(page.url()).hash}`); } });
  await page.goto(APP + "#" + hash, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("header.top nav.pages", { timeout: 120000 });
  await loaded(page, settle);
  return page;
}
async function loaded(page, settle = 3000) {
  await page.waitForTimeout(settle);
  await page.waitForFunction(() => !/Loading…|Drawing the chart/.test(document.querySelector(".main,main")?.innerText.slice(0, 600) || ""), null, { timeout: 60000 }).catch(() => log.notes.push("still loading after 60 s: " + page.url().split("#")[1]));
  await page.waitForTimeout(700);
}
async function go(page, hash, settle = 4000) { if (/^admin/.test(hash)) throw new Error("no Admin pages"); await page.evaluate((h) => { location.hash = h; }, hash); await loaded(page, settle); }
// other members' words and names are blurred in every picture: these files can be seen by anyone
async function shot(page, name, { full = false, clip } = {}) {
  await page.addStyleTag({ content: ".comments .cbody,.comments .chead,.comments .cav,.wlhits,.membercard{filter:blur(9px)!important}" }).catch(() => {});
  await page.evaluate(() => { const bad = /[\w.+-]+@[\w-]+\.[\w.]+|briefings\/[\w-]{16,}/; document.querySelectorAll("input,textarea").forEach((e) => { if (bad.test(e.value) || bad.test(e.placeholder)) e.style.filter = "blur(9px)"; });
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (w.nextNode()) if (bad.test(w.currentNode.data)) w.currentNode.parentElement.style.filter = "blur(9px)"; }).catch(() => {});
  await page.screenshot({ path: path.join(OUT, name.replace(/[^\w-]+/g, "_") + ".jpg"), type: "jpeg", quality: 80, fullPage: full, clip });
}
async function text(page, sel = ".main,main") { return (await page.locator(sel).first().innerText().catch(() => "")).trim(); }
// buttons and links that can be seen: name, size and place
async function controls(page, sel = "a,button,input,select,summary,[role=button],[role=tab],[role=switch]") {
  return page.evaluate((s) => [...document.querySelectorAll(s)].map((e) => { const r = e.getBoundingClientRect(); return r.width && r.height ? { tag: e.tagName.toLowerCase(), text: (e.innerText || e.getAttribute("aria-label") || e.title || e.placeholder || "").trim().slice(0, 60), href: e.getAttribute("href"), w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), y: Math.round(r.y), off: e.disabled || undefined } : null; }).filter(Boolean), sel);
}
const rest = (p, o = {}) => fetch(auth.base + "/rest/v1/" + p, { ...o, headers: { apikey: auth.apikey, authorization: auth.authorization, "content-type": "application/json", ...(o.headers || {}) } });
async function run(test) {
  let kept = null, bad = null;
  try {
    if (WRITE) { const p = await open("desktop"); if (auth) kept = (await (await rest("user_preferences?select=*")).json())[0] || null; await p.context().close(); if (!kept) throw new Error("settings not read first, so nothing was changed"); }
    await test();
  } catch (e) { bad = e; say("SCRIPT STOPPED:", String(e && e.stack || e).slice(0, 900)); }
  if (kept) {
    const p = await open("desktop"); await p.context().close();
    const back = {}; for (const k of ["settings", "crypto_watchlist", "stock_watchlist"]) if (k in kept) back[k] = kept[k];
    if (stay.length) { const now = (await (await rest("user_preferences?select=settings")).json())[0]; for (const k of stay) back.settings[k] = now.settings[k]; }
    const r = await rest(`user_preferences?user_id=eq.${kept.user_id}`, { method: "PATCH", body: JSON.stringify(back) }).catch(() => ({ status: "none" }));
    say("settings and watchlists put back:", r.status);
  }
  for (const k of ["errors", "blocked", "failed"]) { const n = {}; log[k].forEach((x) => { n[x] = (n[x] || 0) + 1; }); log[k] = n; }
  fs.writeFileSync(path.join(OUT, "log.json"), clean(JSON.stringify(log, null, 1)));
  console.log("page errors:", clean(JSON.stringify(log.errors)).slice(0, 1500)); console.log("failed calls:", clean(JSON.stringify(log.failed)).slice(0, 1500));
  if (browser) await browser.close(); process.exit(0);
}
module.exports = { keepNew, useTrade, open, go, loaded, shot, text, controls, say, run, log, devices, VIEWS, OUT, WRITE };
