// 📖 Help v2 screenshots (10 Dec 2026): one picture per Help tab (web/public/help/shots.json: page and the part to
// show at the top), in day and night, on a desktop (1280 x 800) and a phone (iPhone 13), signed in as the demo
// account. JPEG, written to <out>/<id>_<night|day>_<desktop|phone>.jpg; help_shots.py puts them in storage.
// Nothing in the account changes. ONLY=tides_overview,… takes just those.
const fs = require("fs");
const path = require("path");
const { chromium, devices } = require("playwright");

const HIDE = ".top .beta,.dvpop,.gstart,.toast{display:none!important} html{scrollbar-width:none} ::-webkit-scrollbar{display:none} header a.bell .badge,header a.bell sup,header a.bell b{display:none!important}";

async function signIn(page) {
  await page.goto(process.env.APP_URL || "https://app.marketnavi.ai/", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
  await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
  await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
  await page.locator('form button[type="submit"]').first().click();
  await page.waitForSelector("header", { timeout: 120000 });
  await page.waitForTimeout(4000);
}

(async () => {
  const out = process.argv[2] || "out/help_shots";
  fs.mkdirSync(out, { recursive: true });
  const shots = JSON.parse(fs.readFileSync("web/public/help/shots.json", "utf8"));
  const only = (process.env.ONLY || "").split(",").filter(Boolean);
  const ids = Object.keys(shots).filter((k) => !only.length || only.includes(k));
  const browser = await chromium.launch();
  let done = 0, failed = 0;
  for (const theme of ["night", "day"]) {
    for (const device of ["desktop", "phone"]) {
      const opts = device === "phone" ? { ...devices["iPhone 13"] } : { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5 };
      const ctx = await browser.newContext({ ...opts, colorScheme: theme === "night" ? "dark" : "light", locale: "en-GB", timezoneId: "Asia/Bangkok" });
      const page = await ctx.newPage();
      try { await signIn(page); } catch (e) { console.log(`sign-in failed (${theme} ${device}): ${e.message}`); await ctx.close(); failed += ids.length; continue; }
      let last = null;
      for (const id of ids) {
        const s = shots[id];
        try {
          if (s.page !== last) {
            await page.evaluate((k) => { location.hash = "#" + k; }, s.page);
            await page.waitForTimeout(9000);
            last = s.page;
          }
          await page.addStyleTag({ content: HIDE });
          await page.evaluate(() => window.scrollTo(0, 0));
          if (s.sel) {
            const el = page.locator(s.sel).first();
            if (await el.count()) { await el.scrollIntoViewIfNeeded().catch(() => {}); await page.evaluate(() => window.scrollBy(0, -70)); }
          }
          await page.mouse.move(5, 5);
          await page.waitForTimeout(900);
          await page.screenshot({ path: path.join(out, `${id}_${theme}_${device}.jpg`), type: "jpeg", quality: 80 });
          done++;
        } catch (e) {
          failed++;
          console.log(`shot failed: ${id} ${theme} ${device}: ${String(e.message).slice(0, 120)}`);
        }
      }
      await ctx.close();
    }
  }
  await browser.close();
  console.log(`help shots: ${done} taken, ${failed} failed`);
})();
