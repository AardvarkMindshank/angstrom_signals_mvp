// What each training video does on the new app, step by step (6 Dec 2026). Each step runs while its line is spoken;
// the recorder waits for the voice to finish before the next step. h is app_helpers.js. Steps only look and open
// things: nothing in the demo account is saved or changed, and the Social panel is never opened (other members'
// messages stay out of the films).

// The once-a-day video pop-up, if it opens: closed before filming.
async function closePopups(h) {
  const x = h.page.locator(".dvpop .dvclose").first();
  if (await x.count()) await x.click().catch(() => {});
  await h.wait(300);
}

async function warm(h, keys) {
  for (const k of keys) {
    await h.page.evaluate((k) => { location.hash = "#" + k; }, k);
    await h.settle(1500);
    await closePopups(h);
  }
}

module.exports = {
  "g1-welcome": {
    setup: async (h) => {
      await warm(h, ["signals", "tides", "ripples", "canvas", "journal", "snapshot"]);
      await h.css(".gstart{display:none!important}");         // the Getting started list has its own video
      await h.page.waitForSelector(".tidecard", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await closePopups(h);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    hello: async (h) => {
      await h.moveTo(640, 300, 900);
      await h.wait(1500);
      await h.glide("header .brand", 600);
    },
    snapshot: async (h) => {
      await h.glide('header .pages a[href="#snapshot"]', 500);
      await h.zoom([".snaptop > :first-child", ".snapcol"], 24, 1.6);
      await h.wait(900);
      await h.glide(".snaptop > :first-child", 900);
      await h.glide(".snapcol", 600);
    },
    tidescard: async (h) => {
      await h.unzoom();
      await h.spot(".tidecard");
      await h.glide(".tidecard .topen", 400);
      await h.wait(1500);
      await h.unspot();
    },
    changed: async (h) => {
      await h.scrollTo(".qsnap section.card", 1100);
      await h.wait(1200);
      const g = h.page.locator(".snapgrid").first();
      if (await g.count()) { await h.scrollTo(".snapgrid", 1000); await h.glide(".snapgrid", 400); }
    },
    watchlists: async (h) => {
      await h.go("signals");
      const mine = h.page.locator("button").filter({ hasText: "My Watchlist" }).first();
      if (await mine.count() && (await mine.getAttribute("aria-pressed")) !== "true") await h.press(mine);
      await h.page.waitForSelector("table.sig", { timeout: 60000 }).catch(() => {});
      await h.settle(800);
      await h.scrollTo("table.sig", 900);
      await h.glide("table.sig a.rcell", 500);
      await h.zoom("table.sig thead", 40, 1.6);
      await h.wait(1800);
      await h.unzoom();
    },
    asset: async (h) => {
      const name = h.page.locator('table.sig a[href^="#asset/"]').first();
      await h.press(name);
      await h.page.waitForSelector("main nav.tabs", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.wait(1200);
      const tabs = h.page.locator("main nav.tabs").first();
      if (await tabs.count()) { await h.spot(tabs, 6); await h.glide(tabs, 1600); await h.unspot(); }
    },
    tides: async (h) => {
      await h.go("tides");
      await h.moveTo(700, 380, 900);
    },
    ripples: async (h) => {
      await h.go("ripples");
      await h.moveTo(640, 420, 700);
    },
    canvas: async (h) => {
      await h.go("canvas");
      const chips = h.page.locator("main .chips").first();
      if (await chips.count()) { await h.spot(chips, 6); await h.glide(chips, 1800); await h.unspot(); }
    },
    journal: async (h) => {
      await h.go("journal");
      await h.wait(1200);
      await h.moveTo(640, 360, 800);
    },
    search: async (h) => {
      await h.go("snapshot");
      await h.spot("header .search", 4);
      await h.type("#mn-search", "XRP");
      await h.wait(1200);
      await h.page.locator("#mn-search").fill("").catch(() => {});
      await h.page.keyboard.press("Escape").catch(() => {});
      await h.unspot();
      await h.page.waitForFunction(() => !document.querySelector(".search .sfield.on"), null, { timeout: 3000 }).catch(() => {});
    },
    right: async (h, said) => {
      // One stop per pause in the line: Social, the Navigator, the bell, Help (pointed at, not opened).
      const p = h.page;
      const stops = [p.locator("header .panelbtn").nth(0), p.locator("header .panelbtn").nth(1), p.locator("header a.bell").first(), p.locator('header a[href="#help"]').first()];
      const each = Math.max(1200, (said * 1000) / stops.length - 700);
      await h.zoom("header .right", 40, 1.8);
      for (const s of stops) { await h.spot(s, 5); await h.glide(s, 0); await h.wait(each - 450); }
      await h.unspot();
      await h.unzoom();
    },
  },
};
