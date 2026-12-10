// 📖 Help v2 screenshots (10 Dec 2026): one picture per Help tab (web/public/help/shots.json: page and the part to
// show at the top), in day and night, on a desktop (1280 x 800) and a phone (iPhone 13), signed in as the demo
// account. JPEG, written to <out>/<id>_<night|day>_<desktop|phone>.jpg; help_shots.py puts them in storage.
// Nothing in the account changes. ONLY=tides_overview,… takes just those.
const fs = require("fs");
const path = require("path");
const { chromium, devices } = require("playwright");

const HIDE = "header.top{position:static!important} .top .beta,.dvpop,.gstart,.toast{display:none!important} html{scrollbar-width:none} ::-webkit-scrollbar{display:none} header a.bell .badge,header a.bell sup,header a.bell b{display:none!important}";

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
            if (await page.evaluate((k) => location.hash === "#" + k, s.page)) await page.reload();   // clicked before: start fresh
            else await page.evaluate((k) => { location.hash = "#" + k; }, s.page);
            await page.waitForTimeout(3000);
            // wait until the page has drawn: no "Loading…" left in the main area (up to 60 s), then let charts settle
            await page.waitForFunction(() => { const m = document.querySelector("main") || document.body;
              return m.innerText.length > 200 && !/Loading…|Loading\.\.\./.test(m.innerText); }, null, { timeout: 60000 })
              .catch(() => console.log(`still loading: ${s.page}`));
            await page.waitForTimeout(4000);
            last = s.page;
          }
          await page.addStyleTag({ content: HIDE });
          for (const c of s.click || []) {                       // e.g. the chart's Technical or Pro button
            const b = page.locator(c).first();
            if (await b.count()) { await b.click({ timeout: 5000 }).catch(() => {}); await page.waitForTimeout(2500); }
            else console.log(`click missing: ${id} ${c}`);
            last = null;                                          // the page has changed: reload it for the next shot
          }
          await page.evaluate(() => window.scrollTo(0, 0));
          await page.mouse.move(5, 5);
          let clip = null;
          if (s.sel) {
            // the part of the page the tab is about: of everything matching, the smallest visible box (the card itself,
            // not the page around it), photographed on its own
            await page.waitForSelector(s.sel, { timeout: 30000 }).catch(() => {});   // a tab's content can come after the page
            const all = page.locator(s.sel);
            let best = null;
            for (let i = 0; i < Math.min(await all.count(), 30); i++) {
              const el = all.nth(i);
              if (!(await el.isVisible())) continue;
              const b = await el.boundingBox();
              if (b && b.width > 40 && b.height > 20 && (!best || b.width * b.height < best.a)) best = { el, a: b.width * b.height };
            }
            if (best) {
              await best.el.scrollIntoViewIfNeeded().catch(() => {});
              await page.waitForTimeout(1200);
              const b = await best.el.boundingBox();
              b.y += await page.evaluate(() => window.scrollY);        // the clip is on the whole page, not the window
              const vp = page.viewportSize();
              const pad = 12, top = Math.max(0, b.y - pad);
              const maxH = Math.round(vp.height * 1.4);
              clip = { x: Math.max(0, b.x - pad), y: top, width: Math.min(vp.width - Math.max(0, b.x - pad), b.width + 2 * pad),
                       height: Math.min(maxH, b.height + 2 * pad) };
            } else console.log(`sel missing: ${id} ${s.sel}`);
          }
          await page.waitForTimeout(900);
          await page.screenshot({ path: path.join(out, `${id}_${theme}_${device}.jpg`), type: "jpeg", quality: 80,
                                  ...(clip ? { clip, fullPage: true } : {}) });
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
