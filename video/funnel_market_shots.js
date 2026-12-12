// 📸 Funnel market shots (12 Dec 2026): the funnel editor of the live app, signed in as the demo account, with its
// first own funnel switched to Forex and then to Equities WITHOUT saving (nothing is changed), on a desktop (1440x900)
// and an iPhone 13 portrait and landscape, day and night. Read-only: it never presses Save.
//   DEMO_EMAIL=... DEMO_PASSWORD=... node video/funnel_market_shots.js out/page_shots
const { chromium, devices } = require("playwright");
const fs = require("fs");
const OUT = process.argv[2] || "out/page_shots";
const APP = process.env.APP_URL || "https://app.marketnavi.ai/";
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
      try {
        await page.goto(APP, { waitUntil: "domcontentloaded" });
        await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
        await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
        await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
        await page.locator("button").filter({ hasText: "Log In" }).first().click();
        await page.waitForSelector("header.top nav.pages", { timeout: 120000 });
        await page.evaluate(() => { location.hash = "canvas/funnels"; });
        await page.waitForSelector("#fun-pick", { timeout: 60000 });
        const own = await page.$$eval("#fun-pick option", (os) => os.map((o) => o.value).filter((v) => v && !/^new:|provided/.test(v) && !/demo:/.test(v)));
        if (!own.length) { notes.push(`${theme} ${label}: no own funnel to open`); await ctx.close(); continue; }
        await page.selectOption("#fun-pick", own[0]);
        await page.waitForSelector(".lat.fun .pool .mkt .seg button", { timeout: 60000 });
        await page.waitForTimeout(2000);
        for (const [m, word] of [["forex", "Forex"], ["equity", "Equities"]]) {
          await page.locator(".lat.fun .pool .mkt .seg button", { hasText: word }).first().click({ force: true });
          await page.waitForTimeout(3500);
          const file = `${OUT}/funnel_${m}_${theme}_${label}.jpg`;
          await page.screenshot({ path: file, fullPage: true, type: "jpeg", quality: 85 });
          const wide = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
          const fixes = await page.$$eval(".lat.fun .stage.fix", (x) => x.length);
          const greyed = await page.$$eval(".lat .chip.misfit", (x) => x.length);
          notes.push(`${theme} ${label} ${m}: stages to fix ${fixes}, greyed Sets ${greyed}${wide ? ", scrolls sideways" : ""}`);
        }
      } catch (e) { notes.push(`${theme} ${label}: ${String(e).slice(0, 200)}`); }
      await ctx.close();
    }
  }
  fs.writeFileSync(`${OUT}/notes.txt`, notes.join("\n") + "\n");
  console.log(notes.join("\n"));
  await browser.close();
})();
