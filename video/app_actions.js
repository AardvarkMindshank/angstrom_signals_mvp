// What each training video does on the new app, step by step (6 Dec 2026). Each step runs while its line is spoken;
// h.part(k) waits for the k-th "|" part of the line, so a movement lands on the words that name it. The recorder
// waits for the voice to finish before the next step. h is app_helpers.js. Steps only look and open things: nothing
// in the demo account is changed (a Navigator question is the one thing sent). Social and the Journal show sample
// data (sample_routes.js), tagged "Sample data" on screen.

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

const tab = (h, words) => h.page.locator("main nav.tabs a").filter({ hasText: words }).first();
const panelBtn = (h, n) => h.page.locator("header .panelbtn").nth(n);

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
    snapshot: async (h) => {
      await h.glide('header .pages a[href="#snapshot"]', 300);
      await h.zoom([".snaptop > :first-child", ".snapcol"], 24, 1.6);
      await h.part(1);
      await h.glide(".snaptop > :first-child", 600);
      await h.glide(".snapcol", 400);
    },
    tidescard: async (h) => {
      await h.unzoom();
      await h.spot(".tidecard");
      await h.glide(".tidecard .topen", 400);
      await h.wait(1800);
      await h.unspot();
    },
    changed: async (h) => {
      await h.scrollTo(".qsnap section.card", 1200);
      await h.part(1);
      if (await h.page.locator(".snapgrid").count()) { await h.scrollTo(".snapgrid", 1100); await h.glide(".snapgrid", 300); }
    },
    markets: async (h) => {
      const f = h.page.locator(".qsnap h2").filter({ hasText: "Your funnels" }).first();
      if (await f.count()) { await h.scrollTo(f, 1100); await h.glide(f, 300); }
      await h.part(1);
      if (await h.page.locator(".mkt").count()) { await h.scrollTo(".mkt", 1100); await h.glide(".mkt", 300); }
    },
    watchlists: async (h) => {
      await h.go("signals");
      const mine = h.page.locator("button").filter({ hasText: "My Watchlist" }).first();
      if (await mine.count() && (await mine.getAttribute("aria-pressed")) !== "true") await h.press(mine);
      await h.page.waitForSelector("table.sig", { timeout: 60000 }).catch(() => {});
      await h.settle(600);
      h.arrived();
      await h.scrollTo("table.sig", 900);
      await h.glide("table.sig a.rcell", 300);
      await h.zoom("table.sig thead", 40, 1.6);
      await h.part(1);
      await h.wait(1200);
      await h.unzoom();
      await h.part(2);
      await h.glide("table.sig tbody tr:nth-child(3) a.rcell", 300);
    },
    asset: async (h) => {
      await h.press(h.page.locator('table.sig a[href^="#asset/"]').first());
      await h.page.waitForSelector("main nav.tabs", { timeout: 60000 }).catch(() => {});
      await h.settle(1200);
      await h.moveTo(400, 240, 700);
    },
    // The Pro chart (Angus, 6 Dec 2026: show it, or people will think there is only the simple chart): switched on,
    // left to load, then a slow look down it. The chart style the account had is put back afterwards.
    prochart: async (h) => {
      await h.spot("main nav.tabs", 6);
      await h.glide(tab(h, "Chart"), 200);
      await h.unspot();
      const styles = h.page.locator('main .seg[aria-label="Chart style"] button');
      await h.scrollTo('main .seg[aria-label="Chart style"]', 1200);
      await h.glide(styles.nth(0), 400);
      await h.part(1);
      h.chartStyle = 0;
      for (let i = 0; i < 3; i++) if ((await styles.nth(i).getAttribute("aria-pressed").catch(() => null)) === "true") h.chartStyle = i;
      if (h.chartStyle !== 2) await h.press(styles.nth(2), false);
      await h.page.waitForSelector("main .prochart canvas", { timeout: 30000 }).catch(() => {});
      await h.settle(1500);
      await h.part(2);
      await h.glide('main .pro .chips[aria-label="Candle size"]', 700);
      await h.glide("main .pro .chips.ind", 700);
      await h.part(3);
      const down = async (by) => { const y0 = await h.page.evaluate(() => window.scrollY); await h.scroll(y0 + by); };
      await down(360);
      await h.moveTo(640, 430, 900);
      await h.part(4);
      const bar = h.page.locator("main .ang-lwc-drawbar");
      if (await bar.count() && await bar.isVisible().catch(() => false)) { await h.scrollTo(bar, 1600); await h.glide(bar, 700); }
      else await down(260);
      await h.part(5);
      await h.scrollTo('main .seg[aria-label="Chart style"]', 1600);
    },
    assettabs: async (h) => {
      const styles = h.page.locator('main .seg[aria-label="Chart style"] button');
      if (h.chartStyle != null && h.chartStyle !== 2) await h.press(styles.nth(h.chartStyle), false);   // as it was
      await h.scroll(0, 600);
      await h.press(tab(h, "Readings"));
      await h.scroll(260, 1000);
      await h.part(1);
      await h.scroll(0, 500);
      await h.press(tab(h, "News"));
      await h.scroll(260, 1000);
      await h.part(2);
      await h.scroll(0, 500);
      await h.press(tab(h, "Community"));
      await h.scroll(240, 900);
    },
    tides: async (h) => {
      await h.go("tides");
      h.arrived();
      await h.moveTo(700, 360, 700);
      await h.part(1);
      const c = h.page.locator("main h2").filter({ hasText: "The currents" }).first();
      if (await c.count()) { await h.scrollTo(c, 1400); await h.glide(c, 300); }
      await h.part(2);
      const s = h.page.locator("main h2").filter({ hasText: "Storm warnings" }).first();
      if (await s.count()) { await h.scrollTo(s, 1400); await h.glide(s, 300); }
    },
    ripples: async (h) => {
      // The pool of stories, a big story picked so its lines run to the assets it touches, then the articles below
      // (Angus, 6 Dec 2026: much more interesting than the pool alone).
      await h.go("ripples");
      h.arrived();
      await h.moveTo(560, 420, 900);
      await h.part(1);
      // down just far enough that the whole pool of story circles fills the screen (not on to the articles yet)
      const poolTop = await h.page.evaluate(() => {
        const tops = [...document.querySelectorAll("main .rpnode")].map((n) => n.getBoundingClientRect().top + window.scrollY);
        return tops.length ? Math.min(...tops) : null;
      });
      if (poolTop != null) await h.scroll(Math.max(0, poolTop - 150), 1200);
      await h.moveTo(900, 470, 900);
      await h.part(2);
      // the story with the most outlets in the middle of the pool (not at the faded left edge, not past "now"):
      // picking it sends out the ripple, the outlets' icons fan out around it and lines run to its assets
      const big = await h.page.evaluate(() => {
        const vis = [...document.querySelectorAll("main .rpnode")].map((n) => [n, n.getBoundingClientRect()])
          .filter(([, r]) => r.width > 0 && r.left > innerWidth * 0.38 && r.right < innerWidth * 0.82 && r.top > 140 && r.bottom < innerHeight - 140);
        const outlets = (n) => +((n.getAttribute("aria-label") || "").match(/(\d+) outlets/) || [0, 1])[1];
        vis.sort((a, b) => outlets(b[0]) - outlets(a[0]) || b[1].width - a[1].width);
        if (!vis.length) return false;
        document.querySelectorAll("[data-demo-big]").forEach((n) => n.removeAttribute("data-demo-big"));
        vis[0][0].setAttribute("data-demo-big", "1");
        return true;
      });
      if (big) {
        await h.glide("main .rpnode[data-demo-big]", 500);
        await h.page.locator("main .rpnode[data-demo-big]").click().catch(() => {});
        await h.wait(3500);                                        // let the ripple, the icons and the lines play out
      }
      await h.part(3);
      const arts = h.page.locator("main .rprow2.rpart").first();
      if (await arts.count()) { await h.scrollTo(arts, 1400); await h.glide(arts, 500); await h.glide(h.page.locator("main .rprow2.rpart").nth(2), 400); }
    },
    canvas: async (h) => {
      await h.go("canvas");
      h.arrived();
      const chips = h.page.locator("main .chips").first();
      if (await chips.count()) { await h.spot(chips, 6); await h.glide(chips, 300); }
      await h.part(1);
      await h.unspot();
      await h.press(h.page.locator("main .chips button").filter({ hasText: "Radar Scan" }).first());
      await h.part(2);
      await h.press(h.page.locator("main .chips button").filter({ hasText: "Funnels" }).first());
      await h.scroll(200, 900);
    },
    journal: async (h) => {
      await h.go("journal");
      h.arrived();
      // the quarter, not the month: early in a month there would be only a few days to show
      const q = h.page.locator("main a.segl").filter({ hasText: /^Quarter$/ }).first();
      if (await q.count()) await h.press(q);
      await h.moveTo(640, 300, 600);
      await h.part(1);
      const w = h.page.locator("main h2").filter({ hasText: "Week by week" }).first();
      if (await w.count()) { await h.scrollTo(w, 1400); await h.glide(w, 300); }
      await h.part(2);
      const m = h.page.locator("main h2").filter({ hasText: "Mood and activity" }).first();
      if (await m.count()) { await h.scrollTo(m, 1400); await h.glide(m, 300); }
      const t = h.page.locator("main h2").filter({ hasText: "Your trades over time" }).first();
      if (await t.count()) { await h.scrollTo(t, 1400); }
    },
    social: async (h) => {
      // the panel opens over the page you are on: no trip back to Snapshot first
      await h.press(panelBtn(h, 0));
      await h.page.waitForSelector(".sidepanel.open .comments", { timeout: 20000 }).catch(() => {});
      await h.settle(500);
      await h.glide(".sidepanel.open .comments li:nth-child(1)", 300);
      await h.part(1);
      await h.glide(".sidepanel.open .comments li:nth-child(3)", 300);
    },
    navigator: async (h) => {
      await h.press(panelBtn(h, 1));                                // ✨ in the top bar: the same panel, on the Navigator
      await h.page.waitForSelector(".sidepanel.open .navform textarea", { timeout: 15000 }).catch(() => {});
      await h.type(".sidepanel.open .navform textarea", "Is the Tide helping or hindering crypto right now?");
      await h.page.locator(".sidepanel.open .navform textarea").press("Enter");
    },
    answer: async (h) => {
      // let the answer stream in (up to half a minute), then scroll through it
      await h.page.waitForFunction(() => {
        const m = [...document.querySelectorAll(".sidepanel.open .navmsg.assistant")].pop();
        return m && !m.classList.contains("m") && !document.querySelector(".sidepanel.open .navmsg.assistant.m");
      }, null, { timeout: 30000 }).catch(() => {});
      await h.page.evaluate(() => { const b = document.querySelector(".sidepanel.open .navbody"); if (b) b.scrollTo({ top: 0 }); });
      await h.glide(".sidepanel.open .navmsg.assistant", 600);
      for (let i = 0; i < 6; i++) {
        await h.page.evaluate(() => { const b = document.querySelector(".sidepanel.open .navbody"); if (b) b.scrollBy({ top: 150, behavior: "smooth" }); });
        await h.wait(900);
      }
      await h.press(panelBtn(h, 1), false);                      // close the panel
      await h.wait(400);
    },
    search: async (h) => {
      await h.spot("header .search", 4);
      await h.type("#mn-search", "XRP");
      await h.wait(1000);
      await h.page.locator("#mn-search").fill("").catch(() => {});
      await h.page.keyboard.press("Escape").catch(() => {});
      await h.unspot();
      await h.page.waitForFunction(() => !document.querySelector(".search .sfield.on"), null, { timeout: 3000 }).catch(() => {});
      await h.part(1);
      await h.zoom("header .right", 40, 1.8);
      await h.spot("header a.bell", 5); await h.glide("header a.bell", 0);
      await h.part(2);
      await h.spot('header a[href="#help"]', 5); await h.glide('header a[href="#help"]', 0);
      await h.wait(1500);
      await h.unspot();
      await h.unzoom();
    },
  },
};
