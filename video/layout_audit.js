// A layout check of every page of the new app (6 Dec 2026, Angus: "a site-wide audit at mobile phone screen sizes",
// then Drew's iPad mini). Signed in as the demo account, it opens each page at each screen size and theme, scrolls it
// so everything loads, takes a full-page picture and lists anything wider than the screen, text cut off and text
// drawn on top of other text. The sign-in is never pictured and the password is never printed.
//
//   DEMO_EMAIL=... DEMO_PASSWORD=... node video/layout_audit.js out/layout
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const URL = process.env.APP_URL || "https://app.marketnavi.ai/";
const SIZES = [
  ["phone", 375, 812, "light"], ["phone", 375, 812, "dark"], ["phone-land", 812, 375, "light"],
  ["ipadmini", 744, 1133, "light"], ["ipadmini", 744, 1133, "dark"], ["ipadmini-land", 1133, 744, "light"],
];
const ROUTES = (process.env.ROUTES || [
  "snapshot", "signals/crypto", "signals/equity", "tides", "alerts", "mood/crypto", "mood/equity",
  "journal", "journal/day", "journal/trades", "journal/review",
  "asset/Crypto%7Cbitcoin/chart", "asset/Crypto%7Cbitcoin/readings", "asset/Crypto%7Cbitcoin/sets",
  "asset/Crypto%7Cbitcoin/news", "asset/Crypto%7Cbitcoin/derivatives", "asset/Crypto%7Cbitcoin/conditions",
  "asset/Crypto%7Cbitcoin/activity", "asset/Crypto%7Cbitcoin/community", "asset/Stock%7CAAPL/earnings",
  "search/bitcoin", "ripples", "canvas/groups", "canvas/sets", "canvas/radar", "canvas/funnels", "canvas/soundings",
  "help", "settings/account", "settings/display", "settings/markets", "settings/alerts", "settings/logbook",
  "settings/ai", "settings/privacy", "settings/canvas", "settings/ripples",
].join(" ")).split(/\s+/).filter(Boolean);

// In the page: what is wider than the screen, cut off, or drawn on top of other text.
function audit() {
  const W = innerWidth, out = { docW: document.documentElement.scrollWidth, over: [], clip: [], overlap: [] };
  const vis = (el) => { const s = getComputedStyle(el); return s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05; };
  const pinned = (el) => { for (let p = el; p; p = p.parentElement) { const s = getComputedStyle(p); if (s.position === "fixed" || s.position === "sticky") return true; } return false; };
  const scrollsX = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) { const s = getComputedStyle(p); if (/(auto|scroll|hidden|clip)/.test(s.overflowX)) return true; } return false; };
  const desc = (el) => el.tagName.toLowerCase() + (typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).slice(0, 3).join(".") : "")
    + ' "' + (el.innerText || el.getAttribute("aria-label") || "").trim().slice(0, 50).replace(/\s+/g, " ") + '"';
  const all = [...document.querySelectorAll("main *, header *, nav *")].filter((el) => el.getClientRects().length && vis(el));
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width < 2) continue;
    const pr = el.parentElement && el.parentElement.getBoundingClientRect();
    if ((r.right > W + 1 || r.left < -1) && !scrollsX(el) && !(pr && (pr.right > W + 1 || pr.left < -1))) out.over.push(`${desc(el)} [${Math.round(r.left)}..${Math.round(r.right)}] y${Math.round(r.top + scrollY)}`);
    const s = getComputedStyle(el);
    if (el.children.length === 0 && (el.innerText || "").trim() && /(hidden|clip)/.test(s.overflowX + s.overflow) && el.scrollWidth > el.clientWidth + 2 && s.textOverflow !== "ellipsis") out.clip.push(`${desc(el)} y${Math.round(r.top + scrollY)}`);
  }
  const leaves = all.filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) && (el.innerText || "").trim() && !pinned(el))
    .map((el) => { const rg = document.createRange(); rg.selectNodeContents(el); return { el, rs: [...rg.getClientRects()].filter((r) => r.width > 2 && r.height > 2) }; })
    .filter((x) => x.rs.length);
  for (let i = 0; i < leaves.length; i++) for (let j = i + 1; j < leaves.length; j++) {
    const a = leaves[i], b = leaves[j];
    if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
    let hit = null;
    for (const p of a.rs) for (const q of b.rs) {
      const ix = Math.min(p.right, q.right) - Math.max(p.left, q.left), iy = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
      if (ix > 3 && iy > 3 && ix * iy > 0.25 * Math.min(p.width * p.height, q.width * q.height)) hit = p;
    }
    if (hit) out.overlap.push(`${desc(a.el)} ⟷ ${desc(b.el)} y${Math.round(hit.top + scrollY)}`);
  }
  out.over = out.over.slice(0, 15); out.clip = out.clip.slice(0, 15); out.overlap = out.overlap.slice(0, 20);
  return out;
}

(async () => {
  const dir = process.argv[2] || "out/layout";
  fs.mkdirSync(dir, { recursive: true });
  if (!process.env.DEMO_EMAIL || !process.env.DEMO_PASSWORD) throw new Error("DEMO_EMAIL or DEMO_PASSWORD is not set.");
  const browser = await chromium.launch();
  const report = {};
  for (const [name, w, h, scheme] of SIZES) {
    const tag = `${name}-${scheme === "dark" ? "night" : "day"}`;
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, colorScheme: scheme,
      isMobile: w < 1000, hasTouch: true, locale: "en-GB", timezoneId: "Asia/Bangkok" });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));
    await page.goto(URL, { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
    await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
    await page.locator('form button[type="submit"]').first().click();
    await page.waitForSelector("header .pages, header", { timeout: 120000 });
    await page.waitForTimeout(4000);
    fs.mkdirSync(path.join(dir, tag), { recursive: true });
    for (const route of ROUTES) {
      errors.length = 0;
      await page.evaluate((r) => { location.hash = r; }, route);
      await page.waitForTimeout(2000);
      for (let i = 0; i < 30; i++) {
        const busy = await page.evaluate(() => /Loading/.test(document.querySelector("main")?.innerText || ""));
        if (!busy) break;
        await page.waitForTimeout(1000);
      }
      const height = await page.evaluate(() => document.documentElement.scrollHeight);
      for (let y = 0; y < height; y += Math.round(h * 0.8)) { await page.evaluate((y) => window.scrollTo(0, y), y); await page.waitForTimeout(300); }
      await page.waitForTimeout(1500);
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.waitForTimeout(500);
      const found = await page.evaluate(audit).catch((e) => ({ error: String(e).slice(0, 200) }));
      found.errors = errors.slice(0, 5);
      const file = route.replace(/%7C/g, "-").replace(/[^a-z0-9-]+/gi, "_") + ".jpg";
      await page.screenshot({ path: path.join(dir, tag, file), fullPage: true, type: "jpeg", quality: 70 }).catch((e) => { found.shot = String(e).slice(0, 120); });
      (report[tag] = report[tag] || {})[route] = found;
      console.log(`${tag} ${route}: ${found.over ? found.over.length : "?"} wide, ${found.clip ? found.clip.length : "?"} cut, ${found.overlap ? found.overlap.length : "?"} overlaps`);
    }
    await ctx.close();
  }
  fs.writeFileSync(path.join(dir, "report.json"), JSON.stringify(report, null, 1));
  await browser.close();
})();
