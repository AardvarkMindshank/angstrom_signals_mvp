// 🖥️ Fresh app screens behind the Morning Outlook video: signs in to the live app (the React app at app.marketnavi.ai;
// the classic app is retired, 12 Dec 2026) as the demo account (DEMO_EMAIL / DEMO_PASSWORD) and photographs the pages
// each section is about, so the numbers behind the video match the ones in front. Read-only: it only opens pages.
// Members' votes and comments are never photographed (hidden on the sentiment pages).
//
//   DEMO_EMAIL=... DEMO_PASSWORD=... node video/daily_screens.js video/daily/screens
//
// Each screen is written only when it was taken; a screen that fails keeps the stored copy already in the folder.
// The whole run is capped (DEADLINE), so it never holds up the video.
const { chromium } = require("playwright");
const path = require("path");

const APP = process.env.APP_URL || "https://app.marketnavi.ai/";
const OUT = process.argv[2] || "video/daily/screens";
const DEADLINE = Date.now() + 6 * 60 * 1000;

// screen name (as video/daily/forecast.html uses it) -> the page (address after #) and what to show
const SCREENS = [
  ["dashboard", "snapshot"],
  ["snapshot", "signals/equity"],
  ["tides", "tides"],
  ["calendar", "tides", "Rocks ahead: the macro calendar"],
  ["stock_card", "mood/stock"],
  ["crypto_card", "mood/crypto"],
  ["btc_chart", "asset/Crypto%7Cbitcoin/chart", null, ".main canvas, .main .chartbox svg"],
];

(async () => {
  let browser;
  const done = [];
  try {
    browser = await chromium.launch().catch(() => chromium.launch({ channel: "chrome" }));
    const ctx = await browser.newContext({ viewport: { width: 1400, height: 1030 }, colorScheme: "dark", locale: "en-US" });
    await ctx.addInitScript(() => { try { localStorage.setItem("mn_ui_mode", "night"); localStorage.setItem("mn_panel_open", "false"); } catch (e) {} });
    const page = await ctx.newPage();
    page.setDefaultTimeout(30000);

    await page.goto(APP, { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 150000 });
    await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
    await page.locator("button").filter({ hasText: "Log In" }).first().click();
    await page.waitForSelector("header.top nav.pages", { timeout: 120000 });
    await page.waitForTimeout(3000);

    for (const [name, where, heading, waitFor] of SCREENS) {
      if (Date.now() > DEADLINE) { console.log(`${name}: out of time, stored copy kept`); continue; }
      try {
        await page.evaluate((h) => { location.hash = h; }, where);
        await page.waitForTimeout(5000);
        await page.waitForFunction(() => !/Loading/.test(document.querySelector(".main")?.innerText.slice(0, 300) || ""), null, { timeout: 60000 }).catch(() => {});
        if (waitFor) await page.waitForSelector(waitFor, { timeout: 60000 });
        // Members' votes and comments are never in a picture (the Tide's "Your take", the news "Do you agree?"), and
        // the demo account's Getting started list is not part of the app's story.
        await page.addStyleTag({ content: "section.ttake, section.gstart{display:none !important}" });
        await page.evaluate(() => {
          for (const p of document.querySelectorAll(".main p.sub")) {
            if (/Do you agree\?/.test(p.textContent || "")) { const box = p.closest("section"); if (box) box.style.visibility = "hidden"; }
          }
        });
        // a page still filling in (a "Loading…" part) gets up to 20 more seconds
        await page.waitForFunction(() => !/Loading/.test(document.querySelector(".main")?.innerText || ""), null, { timeout: 20000 }).catch(() => {});
        if (heading) {
          const h = page.getByText(heading, { exact: false }).last();
          await h.evaluate((n) => { n.scrollIntoView({ block: "start" }); window.scrollBy(0, -70); });
        } else if (waitFor) {
          // the chart fills the picture: the price line above it, the chart below
          await page.locator(waitFor).first().evaluate((n) => { n.scrollIntoView({ block: "start" }); window.scrollBy(0, -260); });
        } else {
          await page.evaluate(() => window.scrollTo(0, 0));
        }
        await page.waitForTimeout(1500);
        // Last of all, once the page has filled in (29 Dec 2026: done earlier, the tile came back): the video tells the sea
        // itself, so nothing behind it may show another, nor the cover of an earlier video.
        await page.evaluate(() => {
          for (const n of document.querySelectorAll(".main *")) {
            const words = (n.textContent || "").trim();
            if (!n.children.length && /^\W*sea$/i.test(words)) { let box = n; while (box.parentElement && box.parentElement.children.length < 2) box = box.parentElement; (box.parentElement || box).style.visibility = "hidden"; }
            else if (/\bsea\b/i.test(words) && (words.length < 60 || (n.children.length <= 2 && words.length < 200))) n.style.visibility = "hidden";
            else if (n.tagName === "VIDEO") n.style.visibility = "hidden";
          }
          const left = [...document.querySelectorAll(".main *")].filter((n) => !n.children.length && /^\W*(calm|moderate|rough|storm|stormy)$/i.test((n.textContent || "").trim()));
          for (const n of left) n.style.visibility = "hidden";
        });
        await page.mouse.move(1390, 1020);
        await page.screenshot({ path: path.join(OUT, name + ".jpg"), type: "jpeg", quality: 82 });
        done.push(name);
      } catch (e) {
        console.log(`${name}: ${String(e).split("\n")[0]} (stored copy kept)`);
      }
    }
  } catch (e) {
    console.log(`App screens: ${String(e).split("\n")[0]} (stored copies kept)`);
  } finally {
    console.log(`App screens taken fresh: ${done.length ? done.join(", ") : "none"}`);
    if (browser) await browser.close().catch(() => {});
  }
})();
