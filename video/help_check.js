// 📖 Help v2 check (10 Dec 2026): every Help topic as a member sees it, desktop and phone (night), full page, with
// each tab shown in turn and "The full guide" opened at the end. Written to <out>/<topic>_<device>_<n>.jpg for review.
const fs = require("fs");
const path = require("path");
const { chromium, devices } = require("playwright");

(async () => {
  const out = process.argv[2] || "out/help_check";
  fs.mkdirSync(out, { recursive: true });
  const topics = JSON.parse(fs.readFileSync("web/public/help/en.json", "utf8")).topics;
  const browser = await chromium.launch();
  for (const device of ["desktop", "phone"]) {
    const opts = device === "phone" ? { ...devices["iPhone 13"] } : { viewport: { width: 1280, height: 860 } };
    const ctx = await browser.newContext({ ...opts, colorScheme: "dark", locale: "en-GB", timezoneId: "Asia/Bangkok" });
    const page = await ctx.newPage();
    await page.goto(process.env.APP_URL || "https://app.marketnavi.ai/", { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
    await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
    await page.locator('form button[type="submit"]').first().click();
    await page.waitForSelector("header", { timeout: 120000 });
    await page.waitForTimeout(3000);
    for (const t of topics) {
      try {
        await page.evaluate((k) => { location.hash = "#help/" + k; }, t.key);
        await page.waitForTimeout(3500);
        const tabs = page.locator("main .hv2tabs button");
        const n = await tabs.count();
        for (let i = 0; i < Math.max(1, n); i++) {
          if (n) { await tabs.nth(i).click(); await page.waitForTimeout(1500); }
          await page.screenshot({ path: path.join(out, `${t.key}_${device}_${i + 1}.jpg`), type: "jpeg", quality: 70, fullPage: true });
        }
        const full = page.locator("main details.hv2full summary");
        if (await full.count()) {
          await full.click(); await page.waitForTimeout(800);
          await page.screenshot({ path: path.join(out, `${t.key}_${device}_full.jpg`), type: "jpeg", quality: 70, fullPage: true });
        }
        console.log(`checked ${t.key} ${device}: ${n} tabs`);
      } catch (e) { console.log(`check failed: ${t.key} ${device}: ${String(e.message).slice(0, 120)}`); }
    }
    await ctx.close();
  }
  await browser.close();
})();
