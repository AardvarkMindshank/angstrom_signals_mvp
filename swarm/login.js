// Signs the demo account in once and keeps the session on this machine only (never uploaded). The tester's script runs in a
// later step that has no secrets.
const { chromium } = require("playwright");
(async () => {
  const b = await chromium.launch(), c = await b.newContext({ locale: "en-US", timezoneId: "Asia/Bangkok" }), p = await c.newPage();
  await p.goto("https://app.marketnavi.ai/", { waitUntil: "domcontentloaded" });
  await p.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
  await p.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
  await p.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
  await p.locator("button").filter({ hasText: "Log In" }).first().click();
  await p.waitForSelector("header.top nav.pages", { timeout: 120000 });
  await c.storageState({ path: "/tmp/mn_state.json" });
  await b.close(); console.log("signed in");
})().catch(() => { console.log("sign-in failed"); process.exit(1); });
