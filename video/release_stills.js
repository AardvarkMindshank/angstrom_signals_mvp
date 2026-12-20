// Phone-size stills of the new app for a release's Instagram carousel (8 Dec 2026), signed in as the demo account.
// iPhone size (390 x 844 at 3x), night. Unlike app_still.js the unread lamps and counts stay on: they are often the
// point. Nothing in the account changes: Social is opened and scrolled, never written to.
//   SHOTS=snapshot,watchlists,social,mentions DEMO_EMAIL=... DEMO_PASSWORD=... node video/release_stills.js out/video/phone
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

(async () => {
  const out = process.argv[2] || "out/video/phone";
  fs.mkdirSync(out, { recursive: true });
  const night = (process.env.THEME || "night") === "night";
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
    colorScheme: night ? "dark" : "light", locale: "en-GB", timezoneId: "Asia/Bangkok" });
  const page = await ctx.newPage();
  await page.goto(process.env.APP_URL || "https://app.marketnavi.ai/", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
  await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
  await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
  await page.locator('form button[type="submit"]').first().click();
  await page.waitForSelector("header .pages", { timeout: 120000 });
  await page.waitForTimeout(3000);
  const tidy = () => page.addStyleTag({ content: ".top .beta,.dvpop,.gstart{display:none!important} html{scrollbar-width:none} ::-webkit-scrollbar{display:none}" });
  const snap = async (name) => { await tidy(); await page.waitForTimeout(800); await page.screenshot({ path: path.join(out, `${name}.png`) }); console.log("still: " + name); };
  const social = async (tab) => {
    const open = await page.locator("aside.sidepanel.open").count();
    if (!open) await page.locator("button.panelbtn").first().click().catch(() => {});   // Social (icon only on a phone)
    await page.waitForTimeout(4000);
    if (tab) await page.locator('aside.sidepanel [role="tab"]', { hasText: tab }).first().click().catch(() => {});
    await page.waitForTimeout(6000);
  };
  for (const key of (process.env.SHOTS || "snapshot,watchlists,social,mentions").split(",")) {
    try {
      if (key === "social" || key === "chat") {
        await social("Chat");
        await snap(key);
      } else if (key === "crew") {
        await social("Comments");
        await page.locator("aside.sidepanel button", { hasText: /^Crew$/ }).first().click().catch(() => {});
        await page.waitForTimeout(5000);
        await snap("crew");
      } else if (key === "card") {                   // a crew member's card (AI characters: no real member is shown)
        await social("Chat");
        const crew = page.locator('aside.sidepanel button.cavbtn[aria-label="About The Captain"]');
        await (await crew.count() ? crew : page.locator('aside.sidepanel button.cavbtn[aria-label^="About The "]')).first().click();
        await page.waitForSelector(".mcard", { timeout: 20000 });
        await page.waitForTimeout(4000);
        await snap("card");
        await page.keyboard.press("Escape").catch(() => {});
        await page.locator(".mcard-back").first().click({ position: { x: 5, y: 5 } }).catch(() => {});
      } else if (key === "commodities" || key === "forex") {   // the market's table, its first rows at the top
        if (await page.locator("aside.sidepanel.open").count()) await page.locator('aside.sidepanel button[aria-label="Close"]').first().click().catch(() => {});
        await page.evaluate((k) => { location.hash = "#signals/" + k; }, key === "forex" ? "forex" : "commodity");
        await page.waitForSelector("main table tbody tr", { timeout: 60000 });
        await page.waitForTimeout(10000);
        await page.evaluate(() => { const t = document.querySelector("main table"); window.scrollBy(0, t.getBoundingClientRect().top - 70); });
        await page.mouse.move(2, 2);                  // no row lit up as if hovered
        await snap(key);
      } else if (key === "funnel_cf") {              // the provided trend funnel, Commodities chosen
        if (await page.locator("aside.sidepanel.open").count()) await page.locator('aside.sidepanel button[aria-label="Close"]').first().click().catch(() => {});
        await page.evaluate(() => { location.hash = "#canvas/funnels"; });
        await page.waitForTimeout(6000);
        await page.locator("main select").first().selectOption("new:trend").catch(() => {});   // the provided one, not an own funnel
        await page.waitForTimeout(5000);
        await page.locator('[role="radio"]', { hasText: "Commodities" }).first().click();
        await page.waitForTimeout(6000);
        await page.evaluate(() => { const t = document.querySelector(".funrow"); window.scrollBy(0, t.getBoundingClientRect().top - 60); });
        await snap("funnel_cf");
      } else if (key.startsWith("map")) {           // "map:B2": a Set's page, then the phone's full-screen map of its chain
        if (await page.locator("aside.sidepanel.open").count()) await page.locator('aside.sidepanel button[aria-label="Close"]').first().click().catch(() => {});
        await page.evaluate((k) => { location.hash = "#canvas/sets/pv:" + k; }, key.split(":")[1] || "B2");
        await page.waitForTimeout(8000);
        await page.locator("button", { hasText: "Show on map" }).first().click();
        await page.waitForSelector(".mapfullboard", { timeout: 30000 });
        await page.waitForTimeout(4000);
        await snap("map");
        await page.locator("button", { hasText: /^\s*Back\s*$/ }).first().click().catch(() => {});   // close it again
        await page.waitForTimeout(1500);
      } else if (key === "markets") {               // Snapshot's market cards, their heading at the top
        if (await page.locator("aside.sidepanel.open").count()) await page.locator('aside.sidepanel button[aria-label="Close"]').first().click().catch(() => {});
        await page.evaluate(() => { location.hash = "#snapshot"; });
        await page.waitForSelector(".mktcards .mktc", { timeout: 60000 });
        await page.waitForTimeout(8000);
        await page.evaluate(() => { const t = document.querySelector(".mkt").closest("section"); window.scrollBy(0, t.getBoundingClientRect().top - 60); });
        await page.mouse.move(2, 2);
        await snap("markets");
      } else if (key === "mentions") {
        await social("Chat");
        const m = page.locator("aside.sidepanel a.mention").last();
        if (await m.count()) await m.evaluate((el) => el.scrollIntoView({ block: "center" }));
        await snap("mentions");
      } else {
        if (await page.locator("aside.sidepanel.open").count()) await page.locator('aside.sidepanel button[aria-label="Close"]').first().click().catch(() => {});
        const [where, down] = key.split("@");        // "canvas/radar@600": that page, scrolled down 600 points
        await page.evaluate((k) => { location.hash = "#" + k; window.scrollTo(0, 0); }, where);
        await page.waitForTimeout(8000);
        await page.waitForSelector("main table tbody tr, main .card, main section", { timeout: 40000 }).catch(() => {});
        await page.waitForTimeout(key === "watchlists" ? 12000 : 2000);
        if (down) { await page.evaluate((y) => window.scrollTo(0, y), +down); await page.mouse.move(2, 2); await page.waitForTimeout(1500); }
        await snap(key.replace(/\W+/g, "_"));
      }
    } catch (e) {
      console.log(`still: ${key} failed (${String(e).slice(0, 160)})`);
    }
  }
  await browser.close();
})();
