// A sharp still of one page of the new app (6 Dec 2026), signed in as the demo account, for marketing pictures (e.g.
// fitted onto a monitor in a photo). 1280 x 800 at 2x, PNG. Night or day; the Beta badge, scroll bars and the bell's
// count are hidden. Nothing in the account changes.
//   PAGE=tides THEME=night DEMO_EMAIL=... DEMO_PASSWORD=... node video/app_still.js out/video/still
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

(async () => {
  const out = process.argv[2] || "out/video/still";
  fs.mkdirSync(out, { recursive: true });
  const night = (process.env.THEME || "night") === "night";
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2,
    colorScheme: night ? "dark" : "light", locale: "en-GB", timezoneId: "Europe/London" });
  const page = await ctx.newPage();
  await page.goto(process.env.APP_URL || "https://app.marketnavi.ai/", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
  await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
  await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
  await page.locator('form button[type="submit"]').first().click();
  await page.waitForSelector("header .pages", { timeout: 120000 });
  await page.waitForTimeout(3000);
  for (const key of (process.env.PAGE || "tides").split(",")) {
    await page.evaluate((k) => { location.hash = "#" + k; }, key);
    await page.waitForTimeout(8000);
    await page.addStyleTag({ content: ".top .beta,.dvpop{display:none!important} html{scrollbar-width:none} ::-webkit-scrollbar{display:none} header a.bell .badge,header a.bell sup,header a.bell b{display:none!important}" });
    await page.mouse.move(1279, 799);
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(out, `${key.replace(/\W+/g, "_")}_${night ? "night" : "day"}.png`) });
    console.log("still: " + key);
  }
  await browser.close();
})();
