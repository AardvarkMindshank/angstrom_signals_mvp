// 🔎 Review screenshots of the live app (23 Dec 2026, Angus: "why can't it use the browser and actually check the site?").
// Signed in as the demo account (its password stays a GitHub secret), each step is opened on iPhone SE and iPhone 13
// (portrait and landscape) and a 1440 x 900 desktop, in night or day mode, and screenshotted after each of its clicks.
// For the UI reviewer, run by .github/workflows/review-shots.yml; nothing is saved to the account.
//
//   DEMO_EMAIL=... DEMO_PASSWORD=... STEPS='[...]' MODE=night node video/review_shots.js out/review_shots
//
// STEPS: [{"name": "trade", "hash": "trade/ticket/Crypto%7Cethereum", "clicks": ["tr.tkposrow >> nth=0", ...],
//          "sample": "positions"}] — clicks are Playwright selectors, each followed by a screenshot.
// sample "positions": made-up real and demo positions are added to the Trade ticket's data (labelled on the picture).
// The Trade pages are for admins; the demo account is shown them here (the server's own checks are unchanged: it
// sends nothing and the demo account has no keys).
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");

const APP = (process.env.APP_URL || "https://app.marketnavi.ai/").replace(/\/?$/, "/");
const OUT = process.argv[2] || "out/review_shots";
const STEPS = JSON.parse(process.env.STEPS || "[]");
const MODE = process.env.MODE === "day" ? "day" : "night";
const json = (route, body) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });

const SAMPLE_HOLD = [
  { platform: "etoro", position_id: "s1", direction: "long", entry: null, value: 10.75, invested: 18.5, units: 0.0075, offset: 80, stop: null, target: null },
  { platform: "etoro", position_id: "s2", direction: "long", entry: null, value: 2.74, invested: 5.0, units: 0.0018, offset: 150, stop: null, target: null },
];

async function samplePositions(ctx) {
  await ctx.route(/\/trade\/context/, async (r) => {
    const res = await r.fetch(); let body = await res.text();
    try {
      const c = JSON.parse(body);
      if (c && c.ok && c.chart && c.chart.c && c.chart.c.length) {
        const n = c.chart.c.length, hold = SAMPLE_HOLD.map((h, i) => {
          const k = Math.max(0, n - 1 - Math.min(h.offset, n - 1));
          return { ...h, entry: c.chart.c[k] * 1.05, opened_at: c.chart.t[k] + "T09:00:00Z", current: c.price };
        });
        c.account = { ...(c.account || {}), holding: hold, platforms: { ...((c.account || {}).platforms || {}), etoro: { connection: "sample" } }, at: new Date().toISOString() };
        c.held_chart = { ...c.chart, first: hold[1].opened_at.slice(0, 10) };
        body = JSON.stringify(c);
      }
    } catch (e) { /* leave it */ }
    return r.fulfill({ response: res, body });
  });
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const sizes = [["se", devices["iPhone SE"]], ["13", devices["iPhone 13"]], ["se-land", devices["iPhone SE landscape"]],
    ["13-land", devices["iPhone 13 landscape"]], ["desk", { viewport: { width: 1440, height: 900 } }]];
  const report = [];
  for (const [size, dev] of sizes) {
    const ctx = await browser.newContext({ ...dev, colorScheme: MODE === "night" ? "dark" : "light", locale: "en-US", timezoneId: "Asia/Bangkok" });
    await ctx.addInitScript((m) => { try { localStorage.setItem("mn_ui_mode", m); localStorage.setItem("mn_panel_open", "false"); } catch (e) {} }, MODE);
    await ctx.route(/\/rest\/v1\/rpc\/is_admin/, (r) => json(r, true));                           // show the Trade pages
    await ctx.route(/\/rest\/v1\/user_preferences/, (r) => (r.request().method() === "GET" ? r.continue() : json(r, [])));   // save nothing
    if (STEPS.some((s) => s.sample === "positions")) await samplePositions(ctx);
    const page = await ctx.newPage(); page.setDefaultTimeout(30000);
    const errs = []; page.on("pageerror", (e) => errs.push(e.message));
    await page.goto(APP, { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
    await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
    await page.locator("button").filter({ hasText: "Log In" }).first().click();
    await page.waitForSelector("header.top", { timeout: 120000 });
    await page.waitForTimeout(3000);
    for (const st of STEPS) {
      const base = `${st.name}_${size}_${MODE}`;
      try {
        await page.evaluate((h) => { location.hash = h; }, st.hash);
        await page.waitForTimeout(st.wait || 4000);
        await page.waitForFunction(() => !/Loading|Reading |Drawing the chart|Checking /.test(document.querySelector("main, .main")?.innerText.slice(0, 300) || ""), null, { timeout: 60000 }).catch(() => {});
        await page.waitForTimeout(1200);
        const shot = async (n) => {
          const p = path.join(OUT, `${base}_${n}.png`);
          await page.screenshot({ path: p, fullPage: true });
          const m = await page.evaluate(() => ({ sideways: document.documentElement.scrollWidth - innerWidth }));
          report.push({ file: path.basename(p), sideways_px: m.sideways });
        };
        if (st.sample === "positions") await page.evaluate(() => { if (!document.getElementById("rs-sample")) { const d = document.createElement("div"); d.id = "rs-sample"; d.textContent = "Review shot: made-up positions"; d.style.cssText = "position:fixed;right:6px;bottom:6px;z-index:99999;font:11px system-ui;background:#c026d3;color:#fff;padding:2px 6px;border-radius:4px;pointer-events:none"; document.body.appendChild(d); } });
        await shot("0");
        for (const [i, sel] of (st.clicks || []).entries()) {
          await page.locator(sel).first().click({ force: true, timeout: 10000 }).catch((e) => errs.push(`click ${sel}: ${String(e).split("\n")[0]}`));
          await page.waitForTimeout(900);
          await shot(String(i + 1));
        }
      } catch (e) { errs.push(`${base}: ${String(e).split("\n")[0]}`); }
    }
    report.push({ size, errors: errs.slice(0, 10) });
    await ctx.close();
  }
  fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify(report, null, 1));
  console.log(JSON.stringify(report.filter((x) => x.errors), null, 1));
  await browser.close();
})();
