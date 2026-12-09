// Screenshots of the new app for the website (29 Nov 2026), in day mode, signed in as the demo account.
// Sharp (2x) desktop pictures at 1440 x 900 and a few phone ones. Real market data everywhere, except the Trade Log,
// which shows the made-up sample account in video/sample_tradelog.json (each Trade Log picture says "Sample account").
//
//   DEMO_EMAIL=... DEMO_PASSWORD=... node video/app_shots.js out/app_shots
//
// Nothing is saved or changed in the account: it opens pages and tabs only. The social panel is never opened, so no
// other person's name or message appears. ONLY=snapshot,tradelog_perf limits it to some pictures.
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");

const APP = (process.env.APP_URL || "https://app.marketnavi.ai/").replace(/\/?$/, "/");
const OUT = process.argv[2] || "out/app_shots";
const SAMPLE = JSON.parse(fs.readFileSync(path.join(__dirname, "sample_tradelog.json"), "utf8"));
const ONLY = (process.env.ONLY || "").split(",").map((x) => x.trim()).filter(Boolean);

const json = (route, body) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
const param = (u, k) => (new URL(u).searchParams.get(k) || "").replace(/^(eq|gte|in)\./, "");

// The demo account's own Trade Log is replaced by the sample account, table by table.
async function sampleTradeLog(ctx) {
  await ctx.route(/\/rest\/v1\/trade_connections/, (r) => json(r, SAMPLE.conns));
  await ctx.route(/\/rest\/v1\/trade_insights/, (r) => {
    const d = SAMPLE.docs[`${param(r.request().url(), "whose")}|${param(r.request().url(), "period")}`];
    return json(r, d ? [{ data: d, computed_at: SAMPLE.computed_at }] : []);
  });
  await ctx.route(/\/rest\/v1\/trade_round_trips/, (r) => {
    const u = new URL(r.request().url());
    let rows = SAMPLE.trips.slice().sort((a, b) => (a.closed_at < b.closed_at ? 1 : -1));
    const copied = u.searchParams.get("copied"); if (copied) rows = rows.filter((x) => "eq." + x.copied === copied);
    const cls = u.searchParams.get("asset_class"); if (cls) rows = rows.filter((x) => "eq." + x.asset_class === cls);
    const since = u.searchParams.get("closed_at"); if (since) rows = rows.filter((x) => x.closed_at >= since.replace(/^gte\./, ""));
    const range = (r.request().headers()["range"] || "0-49").split("-").map(Number);
    return json(r, rows.slice(range[0], range[1] + 1));
  });
  await ctx.route(/\/rest\/v1\/trade_snapshots/, (r) => {
    const ids = param(r.request().url(), "round_trip_id").replace(/[()]/g, "").split(",").map(Number);
    return json(r, SAMPLE.snaps.filter((s) => ids.includes(s.round_trip_id)));
  });
  await ctx.route(/\/rest\/v1\/(trade_notes|trade_reviews|trade_open_positions)/, (r) => json(r, []));
}

// Chart settings for the Pro chart pictures, set before each one (the page reads them when it loads).
const CHART = { now: null };

// Day mode, whatever the demo account has saved; and nothing written back to the account's settings.
async function dayMode(ctx) {
  await ctx.addInitScript(() => { try { localStorage.setItem("mn_ui_mode", "day"); localStorage.setItem("mn_panel_open", "false"); } catch (e) {} });
  await ctx.route(/\/rest\/v1\/user_preferences/, async (r) => {
    if (r.request().method() !== "GET") return json(r, []);
    const res = await r.fetch(); let body = await res.text();
    try { const rows = JSON.parse(body); (Array.isArray(rows) ? rows : [rows]).forEach((x) => { if (x && x.settings) { x.settings.ui_mode = "day"; x.settings.onboarding = { ...(x.settings.onboarding || {}), hidden: true }; if (CHART.now) Object.assign(x.settings, CHART.now); } }); body = JSON.stringify(rows); } catch (e) {}
    return r.fulfill({ response: res, body });
  });
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const make = async (opts) => {
    const ctx = await browser.newContext({ colorScheme: "light", locale: "en-US", timezoneId: "UTC", ...opts });
    await dayMode(ctx); await sampleTradeLog(ctx);
    const page = await ctx.newPage(); page.setDefaultTimeout(30000);
    await page.goto(APP, { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
    await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
    await page.locator("button").filter({ hasText: "Log In" }).first().click();
    await page.waitForSelector("header.top nav.pages", { timeout: 120000 });
    await page.waitForTimeout(4000);
    return page;
  };
  const go = async (page, hash, wait = 5000) => {
    await page.evaluate((h) => { location.hash = h; }, hash);
    await page.waitForTimeout(wait);
    await page.waitForFunction(() => !/Loading|Drawing the chart|Getting/.test(document.querySelector(".main")?.innerText.slice(0, 400) || ""), null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1500);
    await page.evaluate(() => window.scrollTo(0, 0));
  };
  // A small "Sample account" tag on the Trade Log pictures, so nobody takes them for real results.
  const tag = (page) => page.evaluate(() => {
    if (document.getElementById("sampletag")) return;
    const t = document.createElement("div"); t.id = "sampletag"; t.textContent = "Sample account · made-up trades";
    Object.assign(t.style, { position: "fixed", right: "18px", bottom: innerWidth < 700 ? "92px" : "18px", zIndex: 99, background: "#0b1220", color: "#fff",
      font: "600 13px Manrope, system-ui, sans-serif", padding: "7px 12px", borderRadius: "999px", opacity: ".88" });
    document.body.appendChild(t);
  });
  const untag = (page) => page.evaluate(() => document.getElementById("sampletag")?.remove());
  const shot = async (page, name, opts = {}) => {
    if (ONLY.length && !ONLY.includes(name)) return;
    try {
      if (opts.hash) await go(page, opts.hash, opts.wait);
      if (opts.before) await opts.before(page);
      if (opts.sample) await tag(page); else await untag(page);
      await page.mouse.move(2, 600);
      await page.screenshot({ path: path.join(OUT, name + ".png"), fullPage: !!opts.full });
      console.log("saved " + name);
    } catch (e) { console.log(`${name}: ${String(e).split("\n")[0]}`); }
  };
  const click = (text) => async (page) => { await page.locator("button, a").filter({ hasText: text, visible: true }).first().click(); await page.waitForTimeout(2500); };

  // Layout check: where each page's content sits and whether the scroll bar takes room (numbers only).
  if (ONLY.includes("widths")) {
    const routes = ["snapshot", "signals/crypto", "tides", "lattice/groups", "lattice/sets", "lattice/prism", "lattice/funnels", "lattice/soundings",
      "logbook", "tradelog", "tradelog/manage", "alerts", "mood/crypto", "asset/Crypto%7Cbitcoin/chart", "asset/Crypto%7Cbitcoin/news", "search/xrp", "settings", "help"];
    for (const w of [1920, 1440, 1280]) {
      const p = await make({ viewport: { width: w, height: 900 } });
      for (const r of routes) {
        await go(p, r, 3500);
        const m = await p.evaluate(() => { const e = document.querySelector(".main").getBoundingClientRect(); const n = document.querySelector(".pages a");
          return `left ${Math.round(e.left)} width ${Math.round(e.width)} menu ${n ? Math.round(n.getBoundingClientRect().left) : "-"} page-scroll ${document.documentElement.scrollHeight > innerHeight} wide-content ${document.documentElement.scrollWidth > document.documentElement.clientWidth}`; });
        console.log(`width ${w} ${r.padEnd(30)} ${m}`);
      }
      await p.context().close();
    }
  }
  const desk = await make({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  await shot(desk, "snapshot", { hash: "snapshot" });
  await shot(desk, "signals_crypto", { hash: "signals/crypto", wait: 7000 });
  await shot(desk, "signals_stocks", { hash: "signals/stocks", wait: 7000 });
  await shot(desk, "tides", { hash: "tides", wait: 6000 });
  // Checks of the storm-warnings timeline (only when named in ONLY), scrolled to it, on desktop and (below) a phone.
  const toStorm = (p) => p.evaluate(() => { const e = document.querySelector(".stl"); if (e) window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 160); });
  if (ONLY.includes("dbg_tides_storm")) await shot(desk, "dbg_tides_storm", { hash: "tides", wait: 7000, before: toStorm });
  await shot(desk, "chart", { hash: "asset/Crypto%7Cbitcoin/chart", wait: 8000 });
  await shot(desk, "readings", { hash: "asset/Crypto%7Cbitcoin/readings", wait: 6000 });
  await shot(desk, "news", { hash: "asset/Crypto%7Cbitcoin/news", wait: 6000 });
  await shot(desk, "lattice_sets", { hash: "lattice/sets", wait: 8000 });
  await shot(desk, "lattice_prism", { hash: "lattice/prism", wait: 8000 });
  await shot(desk, "lattice_funnels", { hash: "lattice/funnels", wait: 8000, before: (p) => p.evaluate(() => { const e = document.querySelector(".lat.fun .stages"); if (e) window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 140); }) });
  await shot(desk, "lattice_soundings", { hash: "lattice/soundings", wait: 8000 });
  await shot(desk, "logbook", { hash: "logbook", wait: 6000 });
  await shot(desk, "tradelog_perf", { hash: "tradelog", wait: 5000, sample: true });
  for (const [name, label] of [["tradelog_edge", "Edge"], ["tradelog_risk", "Risk & exits"], ["tradelog_behaviour", "Behaviour"], ["tradelog_open", "Open now"], ["tradelog_trades", "Trades"]]) {
    await shot(desk, name, { sample: true, before: async (p) => {
      await click(label)(p);
      await p.evaluate(() => { const n = document.querySelector('nav[aria-label="Trade Log sections"]'); if (n) window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 90); });
      await p.waitForTimeout(800);
    } });
  }
  await shot(desk, "alerts", { hash: "alerts", wait: 4000 });

  // Pro charts with their overlays. Each one sets the chart's saved choices, reloads, and scrolls to the chart.
  const PRO = [
    ["pro_btc_levels", "Crypto%7Cbitcoin", { chart_interval: "1D", chart_range: "3M", chart_indicators: ["sma200", "ichimoku", "shapes"], chart_fvg: true, chart_liq: true, chart_events: true, chart_price_px: 560 }],
    ["pro_btc_sonar", "Crypto%7Cbitcoin", { chart_interval: "4h", chart_range: "1M", chart_indicators: ["cipher", "sonar_marks", "stochrsi"], chart_fvg: false, chart_liq: false, chart_price_px: 460 }],
    ["pro_eth_shapes", "Crypto%7Cethereum", { chart_interval: "1D", chart_range: "1Y", chart_indicators: ["sma200", "shapes", "rsi", "macd"], chart_fvg: false, chart_liq: false, chart_events: true, chart_price_px: 460 }],
    ["pro_aapl", "Stock%7CAAPL", { chart_interval: "1D", chart_range: "1Y", chart_indicators: ["sma200", "ichimoku", "cipher", "sonar_marks"], chart_earnings: true, chart_events: true, chart_price_px: 460 }],
    // Checks, not for the website (only when named in ONLY): short candles over short ranges (2 Dec 2026)
    ...[["4h", "7D"], ["1h", "7D"], ["15m", "7D"], ["4h", "1M"], ["12h", "1M"], ["1D", "1M"]].map(([iv, rg]) =>
      [`dbg_pkg_${iv}_${rg}`, "Stock%7CPKG", { chart_interval: iv, chart_range: rg, chart_indicators: ["cipher", "sonar_marks", "shapes", "rsi", "stochrsi"], chart_fvg: true, chart_single_prints: true, chart_events: true, chart_price_px: 460 }]),
    ["dbg_btc_4h_7D", "Crypto%7Cbitcoin", { chart_interval: "4h", chart_range: "7D", chart_indicators: ["cipher", "sonar_marks", "shapes", "rsi", "stochrsi"], chart_fvg: true, chart_single_prints: true, chart_liq: false, chart_price_px: 460 }],
  ];
  for (const [name, key, settings] of PRO) {
    if (ONLY.length ? !ONLY.includes(name) : name.startsWith("dbg_")) continue;
    CHART.now = settings;
    await desk.evaluate(() => { try { localStorage.setItem("mn_chart_mode", "pro"); } catch (e) {} });
    await desk.evaluate((k) => { location.hash = "asset/" + k + "/chart"; }, key);
    await desk.reload({ waitUntil: "domcontentloaded" });
    await desk.waitForSelector("header.top nav.pages", { timeout: 120000 });
    await desk.waitForTimeout(12000);
    await shot(desk, name, { before: (p) => p.evaluate(() => { const c = document.querySelector('[role="group"][aria-label="Candle size"]'); if (c) window.scrollTo(0, c.getBoundingClientRect().top + window.scrollY - 70); }) });
  }
  CHART.now = null;

  // Today's Canvas pages, whole and with every fold as the account left it: the "before" pictures for the
  // layout-first redesign boards. Only when asked for by name (ONLY=today_canvas).
  const TODAY = [["groups", "lattice/groups"], ["sets", "lattice/sets"], ["radar", "lattice/prism"], ["funnels", "lattice/funnels"], ["alerts", "settings/alerts"]];
  if (ONLY.includes("today_canvas")) {
    ONLY.push(...TODAY.map(([n]) => "today_" + n), ...TODAY.map(([n]) => "today_phone_" + n));
    for (const [n, h] of TODAY) await shot(desk, "today_" + n, { hash: h, wait: 8000, full: true });
  }
  const phone = await make({ ...devices["iPhone 13"] });
  await shot(phone, "phone_snapshot", { hash: "snapshot" });
  await shot(phone, "phone_chart", { hash: "asset/Crypto%7Cbitcoin/chart", wait: 8000 });
  await shot(phone, "phone_tradelog", { hash: "tradelog", wait: 5000, sample: true });
  if (ONLY.includes("dbg_phone_waves")) await shot(phone, "dbg_phone_waves", { hash: "tides", wait: 7000, before: (p) => p.evaluate(() => { const e = document.querySelector(".wvp"); if (e) window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 120); }) });
  if (ONLY.includes("today_canvas")) for (const [n, h] of TODAY) await shot(phone, "today_phone_" + n, { hash: h, wait: 8000, full: true });
  if (ONLY.includes("dbg_phone_storm")) await shot(phone, "dbg_phone_storm", { hash: "tides", wait: 7000, before: toStorm, full: true });
  await browser.close();
})();
