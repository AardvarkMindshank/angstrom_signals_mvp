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
  // ------------------------------------------------------------------------------------- Getting started 2: Snapshot
  "g2-snapshot": {
    setup: async (h) => {
      await warm(h, ["tides", "snapshot"]);
      await h.css(".gstart{display:none!important}");
      await h.page.waitForSelector(".tidecard", { timeout: 60000 }).catch(() => {});
      await h.settle(1200);
      await closePopups(h);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    top: async (h) => {
      await h.moveTo(640, 300, 700);
      await h.part(1);
      await h.spot(".snaptop > :first-child", 8);
      await h.glide(".snaptop > :first-child", 300);
      await h.part(2);
      await h.spot(".snapcol > :nth-child(1)", 8);
      await h.glide(".snapcol > :nth-child(1)", 300);
      await h.part(3);
      await h.spot(".snapcol > :nth-child(2)", 8);
      await h.glide(".snapcol > :nth-child(2)", 300);
      await h.part(4);
      await h.wait(1500);
      await h.unspot();
    },
    readit: async (h) => {
      const r = h.page.locator(".snapcol > :nth-child(1) button.linkish").first();
      await h.part(1);
      if (await r.count()) {
        await h.press(r, false);
        await h.wait(900);
        const y0 = await h.page.evaluate(() => window.scrollY);
        await h.scroll(y0 + 260);
        await h.wait(1600);
        await h.scroll(0);
        await h.press(r, false);
      }
    },
    tides: async (h) => {
      await h.spot(".tidecard", 6);
      await h.glide(".tidecard", 300);
      await h.part(1);
      await h.zoom(".tidecard", 30, 1.7);
      await h.part(2);
      await h.wait(900);
      await h.part(3);
      await h.wait(800);
      await h.unzoom();
      await h.unspot();
    },
    changed: async (h) => {
      await h.scrollTo(".qsnap section.card", 1400);
      await h.glide(".qsnap section.card", 300);
      await h.part(1);
      const m = h.page.locator(".snapgrid .mood").first();
      if (await m.count()) { await h.scrollTo(".snapgrid", 1400); await h.spot(m, 6); await h.glide(m, 300); }
      await h.part(2);
      const m2 = h.page.locator(".snapgrid .mood").nth(1);
      if (await m2.count()) { await h.spot(m2, 6); await h.glide(m2, 300); }
      await h.wait(1200);
      await h.unspot();
    },
    extremes: async (h) => {
      const c = h.page.locator(".snapgrid > .card:not(.mood)").first();
      if (await c.count()) { await h.scrollTo(c, 1400); await h.spot(c, 6); await h.glide(c, 300); }
      const c2 = h.page.locator(".snapgrid > .card:not(.mood)").nth(1);
      if (await c2.count()) { await h.spot(c2, 6); await h.glide(c2, 300); }
      await h.part(1);
      await h.unspot();
      const a = h.page.locator(".snapgrid > .card:not(.mood) a").first();
      if (await a.count()) await h.glide(a, 300);
    },
    funnels: async (h) => {
      const f = h.page.locator(".qsnap h2").filter({ hasText: "Your funnels" }).first();
      if (await f.count()) { await h.scrollTo(f, 1600); await h.glide(f, 400); }
      await h.part(1);
      const card = h.page.locator(".qsnap section.card").filter({ has: h.page.locator("h2", { hasText: "Your funnels" }) }).first();
      if (await card.count()) await h.zoom(card, 30, 1.5);
      await h.wait(2400);
      await h.unzoom();
    },
    markets: async (h) => {
      if (await h.page.locator(".mkt").count()) { await h.scrollTo(".mkt", 1800); await h.glide(".mkt", 300); }
      await h.part(1);
      const cards = h.page.locator(".mkt [title]");
      for (let i = 0; i < Math.min(3, await cards.count()); i++) { await h.glide(cards.nth(i * 4), 900); }
    },
    recap: async (h) => {
      await h.scroll(0, 1600);
      await h.card({ kicker: "Snapshot", title: "Your day at a glance",
        lines: ["The daily video, the Morning Outlook and your Passage Plan", "The Tides card: the big picture",
                "What changed, and today's news sentiment", "Your funnels and the main markets"] });
      await h.part(3);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // ---------------------------------------------------------------------------- Getting started 3: Watchlists
  "g3-watchlists": {
    setup: async (h) => {
      await warm(h, ["signals"]);
      const mine = h.page.locator("button").filter({ hasText: "My Watchlist" }).first();
      if (await mine.count() && (await mine.getAttribute("aria-pressed")) !== "true") await mine.click().catch(() => {});
      await h.page.waitForSelector("table.sig", { timeout: 60000 }).catch(() => {});
      await h.settle(1200);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    page: async (h) => {
      await h.moveTo(400, 120, 700);
      await h.part(1);
      const seg = h.page.locator("main button").filter({ hasText: /^Equities$/ }).first();
      if (await seg.count()) await h.glide(seg, 400);
    },
    readings: async (h) => {
      await h.scrollTo("table.sig", 1600);
      await h.zoom("table.sig thead", 40, 1.6);
      await h.part(1);
      await h.glide("table.sig thead th:nth-child(4)", 300);
      await h.part(2);
      await h.glide("table.sig thead th:nth-child(5)", 300);
      await h.part(3);
      await h.glide("table.sig thead th:nth-child(6)", 300);
      await h.wait(800);
      await h.unzoom();
    },
    scale: async (h) => {
      await h.glide("table.sig tbody tr:nth-child(1) a.rcell", 400);
      await h.part(1);
      await h.glide("table.sig tbody tr:nth-child(4) a.rcell", 400);
      await h.part(2);
      await h.spot("main p.sub", 6);
      await h.wait(2200);
      await h.unspot();
    },
    hover: async (h) => {
      const cell = h.page.locator("table.sig tbody tr:nth-child(2) a.rcell").first();
      await h.glide(cell, 300);
      // the reading's own explanation, shown as a tooltip would be (the browser's own tooltip isn't filmed)
      const tip = await cell.getAttribute("title").catch(() => null);
      const b = await h.box(cell);
      if (tip && b) {
        await h.page.evaluate(([t, x, y]) => {
          const n = document.createElement("div"); n.id = "demo-tip"; n.textContent = t;
          Object.assign(n.style, { position: "fixed", left: x + "px", top: y + "px", maxWidth: "340px", zIndex: 2147483600,
            background: "#0f172a", color: "#f8fafc", font: "14px/1.4 Inter, system-ui, sans-serif", padding: "8px 12px",
            borderRadius: "8px", boxShadow: "0 8px 24px rgba(0,0,0,.3)", pointerEvents: "none" });
          document.documentElement.appendChild(n);
        }, [tip, b.x, b.y + b.height + 8]);
      }
      await h.part(1);
      await h.page.evaluate(() => document.getElementById("demo-tip")?.remove());
      await h.press(cell);
      await h.page.waitForSelector("main nav.tabs", { timeout: 30000 }).catch(() => {});
      await h.settle(800);
      await h.scroll(260, 1600);
      await h.wait(1500);
    },
    sort: async (h) => {
      await h.go("signals");
      h.arrived();
      await h.page.waitForSelector("table.sig", { timeout: 60000 }).catch(() => {});
      await h.scrollTo("table.sig", 1400);
      await h.press("table.sig thead th:nth-child(5) button", false);
      await h.wait(1200);
      await h.part(1);
      await h.scroll(0, 1400);
      const f = h.page.locator("main input[placeholder^='Filter']").first();
      if (await f.count()) { await h.type(f, "sol"); await h.wait(1500); await f.fill(""); await h.wait(500); }
      await h.part(2);
      const chip = h.page.locator("main button").filter({ hasText: /^Uptrend$/ }).first();
      if (await chip.count()) { await h.press(chip, false); await h.wait(2200); await h.press(chip, false); }
    },
    sets: async (h) => {
      await h.scrollTo("table.sig", 1400);
      const th = h.page.locator("table.sig thead th.c").first();
      if (await th.count()) { await h.spot(th, 6); await h.glide(th, 300); }
      await h.part(1);
      await h.unspot();
      await h.scroll(0, 1400);
      const cols = h.page.locator("main button").filter({ hasText: "Columns" }).first();
      if (await cols.count()) { await h.press(cols, false); await h.wait(2400); await h.page.keyboard.press("Escape").catch(() => {}); await h.press(cols, false).catch(() => {}); }
    },
    markets: async (h) => {
      const eq = h.page.locator("main button").filter({ hasText: /^Equities$/ }).first();
      if (await eq.count()) { await h.press(eq); await h.page.waitForSelector("table.sig", { timeout: 60000 }).catch(() => {}); await h.settle(800); }
      await h.part(1);
      const dyn = h.page.locator("main button").filter({ hasText: "Dynamic funnel" }).first();
      if (await dyn.count()) { await h.spot(dyn, 6); await h.glide(dyn, 300); await h.wait(1500); await h.unspot(); }
      const cr = h.page.locator("main button").filter({ hasText: /^Crypto$/ }).first();
      if (await cr.count()) await h.press(cr);
    },
    recap: async (h) => {
      await h.card({ kicker: "Watchlists", title: "Your assets, three readings each",
        lines: ["Trend, Stretch and Flow, from −100 to +100", "They describe the market now: not forecasts",
                "Sort, filter and add your own Sets as columns", "Click any reading for the breakdown"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // --------------------------------------------------------------------- Getting started 4: search, alerts, help
  "g4-search-alerts-help": {
    setup: async (h) => {
      await warm(h, ["alerts", "help", "snapshot"]);
      await h.css(".gstart{display:none!important}");
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    search: async (h) => {
      await h.spot("header .search", 4);
      await h.part(1);
      await h.type("#mn-search", "Solana");
      await h.wait(1200);
      await h.unspot();
      await h.part(2);
      const opt = h.page.locator("header .search a.stop").first();
      if (await opt.count()) await h.press(opt);
      else await h.page.locator("#mn-search").press("Enter");
      await h.page.waitForSelector("main nav.tabs", { timeout: 30000 }).catch(() => {});
      await h.settle(800);
      await h.moveTo(640, 360, 800);
    },
    topic: async (h) => {
      await h.type("#mn-search", "ETF");
      await h.wait(1200);
      await h.part(1);
      await h.page.locator("#mn-search").press("Enter");
      await h.settle(1500);
      await h.page.locator("#mn-search").fill("").catch(() => {});
      await h.moveTo(500, 300, 700);
      await h.part(2);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 320);
      await h.wait(1200);
      await h.scroll(0);
    },
    bell: async (h) => {
      await h.spot("header a.bell", 5);
      await h.glide("header a.bell", 300);
      await h.unspot();
      await h.press("header a.bell");
      h.arrived();
      await h.part(1);
      await h.glide("main", 300).catch(() => {});
      await h.scroll(220, 1600);
      await h.wait(1200);
    },
    settings: async (h) => {
      const link = h.page.locator("main a").filter({ hasText: "Settings" }).first();
      if (await link.count()) { await h.spot(link, 5); await h.glide(link, 300); await h.unspot(); }
      await h.part(1);
      if (await link.count()) { await h.press(link); await h.settle(800); }
      const al = h.page.locator("main nav a").filter({ hasText: "Alerts & email" }).first();
      if (await al.count()) { await h.press(al, false); await h.settle(800); await h.moveTo(700, 360, 700); await h.scroll(300, 1800); await h.wait(1000); }
    },
    help: async (h) => {
      await h.scroll(0, 900);
      await h.spot('header a[href="#help"]', 5);
      await h.glide('header a[href="#help"]', 300);
      await h.unspot();
      await h.press('header a[href="#help"]');
      h.arrived();
      await h.part(1);
      const tabs = h.page.locator("main nav a, main .tabs a, main [role=tab]");
      for (const name of ["Watchlists", "Tides", "Journal"]) {
        const t = tabs.filter({ hasText: name }).first();
        if (await t.count()) { await h.press(t, false); await h.wait(900); }
      }
      await h.part(2);
      const tv = tabs.filter({ hasText: "Training videos" }).first();
      if (await tv.count()) { await h.press(tv, false); await h.settle(800); await h.scroll(240, 1600); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Getting around", title: "Search, alerts and help",
        lines: ["Search: assets, and topics in the news", "The bell: alerts on what you chose",
                "Settings: which alerts, in the app or by email", "Help: a guide for every page, and every video"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
};
