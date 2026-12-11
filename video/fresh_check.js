// 🔎 Freshness check (11 Dec 2026): uses the live app as a member would, signed in as the demo account, on a phone
// and a desktop, and checks the freshness work of 11 Dec: crypto changes over 24 hours, intraday lines on the
// watchlist, Bitcoin's price against Binance's own ticker, and the page refreshing itself every 5 minutes.
// Reads only; nothing is saved to the account. Writes screenshots and report.json (counts and prices, no names).
//
//   DEMO_EMAIL=... DEMO_PASSWORD=... node video/fresh_check.js out/fresh_check
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");

const APP = (process.env.APP_URL || "https://app.marketnavi.ai/").replace(/\/?$/, "/");
const OUT = process.argv[2] || "out/fresh_check";
const WAIT_MIN = Number(process.env.WAIT_MIN || 6);
const report = { at: new Date().toISOString(), checks: [] };
const check = (name, ok, detail) => { report.checks.push({ name, ok, detail }); console.log(`${ok ? "PASS" : "FAIL"}  ${name}  ${detail}`); };

async function binanceBTC() {
  const r = await fetch("https://data-api.binance.vision/api/v3/ticker/24hr?symbol=BTCUSDT");
  const j = await r.json();
  return { price: Number(j.lastPrice), change: Number(j.priceChangePercent) };
}
const num = (s) => Number(String(s).replace(/[^0-9.\-]/g, ""));

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const make = async (opts, label) => {
    const ctx = await browser.newContext({ colorScheme: "light", locale: "en-US", timezoneId: "Asia/Bangkok", ...opts });
    await ctx.addInitScript(() => { try { localStorage.setItem("mn_ui_mode", "day"); localStorage.setItem("mn_panel_open", "false"); } catch (e) {} });
    const page = await ctx.newPage(); page.setDefaultTimeout(30000);
    page.on("pageerror", (e) => check(`${label}: no page errors`, false, String(e).slice(0, 160)));
    await page.goto(APP, { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
    await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
    await page.locator("button").filter({ hasText: "Log In" }).first().click();
    await page.waitForSelector("header.top nav.pages", { timeout: 120000 });
    await page.waitForTimeout(4000);
    return page;
  };
  const go = async (page, hash, wait = 6000) => {
    await page.evaluate((h) => { location.hash = h; }, hash);
    await page.waitForTimeout(wait);
    await page.waitForFunction(() => !/Loading|Drawing the chart|Getting/.test(document.querySelector(".main")?.innerText.slice(0, 400) || ""), null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1500);
  };
  const sparkTitles = (page) => page.evaluate(() => [...document.querySelectorAll(".main span[title] > svg.spark")].map((s) => s.parentElement.getAttribute("title")));
  // The watchlist as a table (the demo account may have the Dynamic funnel or Funnel view open).
  const tableView = async (page) => {
    for (const label of ["My Watchlist", "Table"]) {
      const b = page.locator(".main button", { hasText: label }).first();
      if (await b.count()) { await b.click().catch(() => {}); await page.waitForTimeout(2500); }
    }
    await page.waitForTimeout(3000);
  };
  const btcRow = async (page) => {
    const row = page.locator(".main tr", { hasText: /Bitcoin|BTC/ }).first();
    return (await row.count()) ? (await row.innerText()).replace(/\s+/g, " ") : "";
  };

  for (const [label, opts] of [["desktop", { viewport: { width: 1440, height: 900 } }], ["phone", { ...devices["iPhone 13"] }]]) {
    try {
      const page = await make(opts, label);
      const bx = await binanceBTC();

      await go(page, "snapshot");
      await page.screenshot({ path: path.join(OUT, `${label}_snapshot.png`), fullPage: true });
      const snapText = await page.locator(".main").innerText();
      check(`${label}: Snapshot loads`, snapText.length > 200, `${snapText.length} characters on the page`);
      check(`${label}: Snapshot says 24h for crypto`, /24h/i.test(snapText), "looked for the 24h label (Markets: Bitcoin, Ether)");
      const mk = snapText.match(/Bitcoin\s*\$?([0-9,]+(?:\.[0-9]+)?)[\s▲▼]*([+\-−]?[0-9.]+)%/);
      if (mk) { const c = num(mk[2].replace("−", "-")); check(`${label}: Snapshot Bitcoin change matches Binance 24h`, Math.abs(Math.abs(c) - Math.abs(bx.change)) < 0.6, `Snapshot ${mk[2]}%, Binance ${bx.change.toFixed(2)}%`); }

      await go(page, "signals/crypto", 8000);
      await tableView(page);
      await page.screenshot({ path: path.join(OUT, `${label}_signals_crypto.png`), fullPage: false });
      const ct = await sparkTitles(page);
      const c24 = ct.filter((t) => /last 24 hours/.test(t)).length;
      check(`${label}: crypto watchlist lines are the last 24 hours`, ct.length > 0 && c24 / ct.length >= 0.8, `${c24} of ${ct.length} lines`);
      const row = await btcRow(page);
      const m = row.match(/\$?\s?([0-9]{2,3},[0-9]{3}(?:\.[0-9]+)?)/), ch = row.match(/([+\-−]?\d+\.\d+)\s*%/);
      if (m) {
        const p = num(m[1]), gap = Math.abs(p - bx.price) / bx.price * 100;
        check(`${label}: Bitcoin price matches Binance`, gap < 0.5, `app ${p}, Binance ${bx.price.toFixed(2)}, gap ${gap.toFixed(2)}%`);
      } else check(`${label}: Bitcoin price matches Binance`, false, "Bitcoin row or price not found: " + row.slice(0, 80));
      if (ch) {
        const c = num(ch[1].replace("−", "-")), d = Math.abs(c - bx.change);
        check(`${label}: Bitcoin 24h change matches Binance`, d < 0.5, `app ${c}%, Binance ${bx.change.toFixed(2)}%`);
      } else check(`${label}: Bitcoin 24h change matches Binance`, false, "change not found");

      await go(page, "signals/stocks", 8000);
      await tableView(page);
      await page.screenshot({ path: path.join(OUT, `${label}_signals_stocks.png`), fullPage: false });
      const st = await sparkTitles(page);
      const sSess = st.filter((t) => /latest session/.test(t)).length;
      check(`${label}: share watchlist lines are the latest session`, st.length > 0 && sSess / st.length >= 0.8, `${sSess} of ${st.length} lines`);

      await go(page, "asset/Crypto%7Cbitcoin/chart", 8000);
      await page.screenshot({ path: path.join(OUT, `${label}_asset_btc.png`), fullPage: false });
      const head = (await page.locator(".main").innerText()).slice(0, 600);
      check(`${label}: Bitcoin page shows the 24h change`, /24h/.test(head), "looked for 24h near the price");

      const wide = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
      check(`${label}: no sideways scrolling on the Bitcoin page`, !wide, wide ? "page is wider than the screen" : "fits");

      if (label === "desktop") {
        // Live refresh: stay on the crypto watchlist, count data requests made after it settled.
        await go(page, "signals/crypto", 8000);
        await tableView(page);
        const before = await btcRow(page);
        const seen = [];
        page.on("request", (r) => { const u = r.url(); if (!/\.(js|css|png|svg|woff2?)(\?|$)/.test(u) && !/fonts\./.test(u)) seen.push(new URL(u).pathname); });
        await page.waitForTimeout(WAIT_MIN * 60000);
        const after = await btcRow(page);
        await page.screenshot({ path: path.join(OUT, `${label}_signals_crypto_after_${WAIT_MIN}min.png`), fullPage: false });
        const kinds = [...new Set(seen)].slice(0, 12);
        check("desktop: watchlist refreshes itself within 6 minutes", seen.length > 0, `${seen.length} data requests: ${kinds.join(", ")}`);
        check("desktop: Bitcoin row changed after the wait", before !== after, before === after ? "row text identical (price may simply not have moved)" : "row updated");
      }
      await page.context().close();
    } catch (e) { check(`${label}: run`, false, String(e).split("\n")[0]); }
  }
  fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify(report, null, 1));
  await browser.close();
  const fails = report.checks.filter((c) => !c.ok).length;
  console.log(`${report.checks.length - fails} passed, ${fails} failed`);
})();
