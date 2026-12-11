// 📸 Page shots (11 Dec 2026): screenshots of chosen pages of the live app, signed in as the demo account, on a desktop
// (1440x900), an iPhone 13 portrait and an iPhone 13 in landscape, light and dark, so a change can be checked against its
// mock-up the way a member sees it. Read-only.
//   DEMO_EMAIL=... DEMO_PASSWORD=... PAGES="tides snapshot" node video/page_shots.js out/page_shots
const { chromium, devices } = require("playwright");
const fs = require("fs");
const OUT = process.argv[2] || "out/page_shots";
const APP = process.env.APP_URL || "https://app.marketnavi.ai/";
const PAGES = (process.env.PAGES || "tides").split(/\s+/).filter(Boolean);
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const sizes = [["desktop", { viewport: { width: 1440, height: 900 } }], ["phone", devices["iPhone 13"]],
                 ["phone-landscape", devices["iPhone 13 landscape"]]];
  const notes = [];
  for (const theme of ["day", "night"]) {
    for (const [label, opts] of sizes) {
      const ctx = await browser.newContext({ colorScheme: theme === "day" ? "light" : "dark", locale: "en-US", timezoneId: "Asia/Bangkok", ...opts });
      await ctx.addInitScript((m) => { try { localStorage.setItem("mn_ui_mode", m); localStorage.setItem("mn_panel_open", "false"); } catch (e) {} }, theme);
      const page = await ctx.newPage(); page.setDefaultTimeout(30000);
      page.on("pageerror", (e) => notes.push(`${theme} ${label}: page error ${String(e).slice(0, 160)}`));
      await page.goto(APP, { waitUntil: "domcontentloaded" });
      await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
      await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
      await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
      await page.locator("button").filter({ hasText: "Log In" }).first().click();
      await page.waitForSelector("header.top nav.pages", { timeout: 120000 });
      await page.waitForTimeout(3000);
      for (const p of PAGES) {
        await page.evaluate((h) => { location.hash = h; }, p);
        await page.waitForTimeout(7000);
        await page.waitForFunction(() => !/Loading/.test(document.querySelector(".main")?.innerText.slice(0, 300) || ""), null, { timeout: 60000 }).catch(() => {});
        await page.waitForTimeout(1500);
        const file = `${OUT}/${p.replace(/[^a-z0-9]+/gi, "_")}_${theme}_${label}.jpg`;
        await page.screenshot({ path: file, fullPage: true, type: "jpeg", quality: 85 });
        const wide = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
        if (wide) notes.push(`${theme} ${label} ${p}: scrolls sideways`);
        const text = await page.evaluate(() => document.querySelector(".main")?.innerText || "");
        if (/Storm warning/i.test(text)) notes.push(`${theme} ${label} ${p}: still says "Storm warning"`);
        notes.push(`${theme} ${label} ${p}: shot`);
      }
      await ctx.close();
    }
  }
  fs.writeFileSync(`${OUT}/notes.txt`, notes.join("\n") + "\n");
  console.log(notes.join("\n"));
  await browser.close();
})();
