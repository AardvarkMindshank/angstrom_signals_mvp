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


// Ripples: mark the story covered by the most outlets in the middle of the pool (not at the faded left edge, not past
// "now"), so a click on it sends out the ripple, fans out its outlets' icons and draws its lines.
async function bigStory(h) {
  return h.page.evaluate(() => {
    const vis = [...document.querySelectorAll("main .rpnode")].map((n) => [n, n.getBoundingClientRect()])
      .filter(([, r]) => r.width >= 14 && r.left > innerWidth * 0.38 && r.right < innerWidth * 0.82 && r.top > 140 && r.bottom < innerHeight - 140);
    const outlets = (n) => +((n.getAttribute("aria-label") || "").match(/(\d+) outlets/) || [0, 1])[1];
    vis.sort((a, b) => outlets(b[0]) - outlets(a[0]) || b[1].width - a[1].width);
    document.querySelectorAll("[data-demo-big]").forEach((n) => n.removeAttribute("data-demo-big"));
    if (!vis.length) return false;
    vis[0][0].setAttribute("data-demo-big", "1");
    return true;
  });
}
// A story circle is small and sits under the pool's glow, which takes the pointer's real click: the pointer goes there
// and presses (its ring shows), and the click itself is given to the circle.
async function clickStory(h) {
  const n = h.page.locator("main .rpnode[data-demo-big]").first();
  const b = await n.boundingBox().catch(() => null);
  if (b) { await h.moveTo(b.x + b.width / 2, b.y + b.height / 2, 400); await h.page.mouse.down(); await h.page.mouse.up(); }
  await n.evaluate((el) => el.click()).catch(() => {});
}
async function poolInView(h, ms = 1600) {
  const top = await h.page.evaluate(() => {
    const s = document.querySelector("main .rpstage");
    return s ? s.getBoundingClientRect().top + window.scrollY : null;
  });
  if (top != null) await h.scroll(Math.max(0, top - 70), ms);
}
const ripplesSetup = async (h) => {
  await warm(h, ["ripples"]);
  await h.page.waitForSelector("main .rpnode", { timeout: 60000 }).catch(() => {});
  await h.settle(2500);
  await h.page.evaluate(() => window.scrollTo(0, 0));
};
const rbtn = (h, words) => h.page.locator("main .rpbar button").filter({ hasText: words }).first();

// Charts: the chart style buttons, and setting a style before filming (not filmed).
const STYLE = 'main .seg[aria-label="Chart style"] button';
async function chartStyle(h, i) {
  const b = h.page.locator(STYLE).nth(i);
  if (await b.count() && (await b.getAttribute("aria-pressed")) !== "true") { await b.click().catch(() => {}); await h.wait(600); }
  if (i === 2) { await h.page.waitForSelector("main .prochart canvas", { timeout: 40000 }).catch(() => {}); await h.settle(1500); }
}
async function proBox(h) { return h.page.locator("main .prochart").first().boundingBox().catch(() => null); }
async function chip(h, re) { return h.page.locator("main .pro .chips.ind button").filter({ hasText: re }).first(); }
async function setChip(h, re, on, film = true) {
  const c = await chip(h, re);
  if (!(await c.count())) return;
  const is = (await c.getAttribute("aria-pressed")) === "true";
  if (is !== on) { if (film) await h.press(c, false); else await c.click().catch(() => {}); await h.wait(film ? 900 : 300); }
}
const chartSetup = (style) => async (h) => {
  await warm(h, ["asset/Crypto%7Cbitcoin/chart"]);
  await h.page.waitForSelector(STYLE, { timeout: 60000 }).catch(() => {});
  await h.settle(1200);
  await chartStyle(h, style);
  if (style === 2) for (const re of [/^\S*\s*RSI$/, /MACD/, /Liquidation levels/, /Fair value gaps/]) await setChip(h, re, false, false);
  await h.page.evaluate(() => window.scrollTo(0, 0));
};
// a drag on the chart, in fractions of the chart's box
async function dragOn(h, b, x1, y1, x2, y2, ms = 1400) {
  await h.moveTo(b.x + b.width * x1, b.y + b.height * y1, 500);
  await h.page.mouse.down();
  await h.moveTo(b.x + b.width * x2, b.y + b.height * y2, ms);
  await h.page.mouse.up();
  await h.wait(500);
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
      // Sonar and its markers switched on if this account has them off (they stay on: the demo account is for films)
      for (const name of [/Sonar\s*$/, /Sonar markers/]) {
        const chip = h.page.locator("main .pro .chips.ind button").filter({ hasText: name }).first();
        if (await chip.count() && (await chip.getAttribute("aria-pressed")) !== "true") { await h.press(chip, false); await h.wait(500); }
      }
      await h.page.waitForFunction(() => !document.querySelector("main .pro .busy, main .pro [aria-busy=true]"), null, { timeout: 15000 }).catch(() => {});
      await h.wait(800);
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
          .filter(([, r]) => r.width >= 14 && r.left > innerWidth * 0.38 && r.right < innerWidth * 0.82 && r.top > 140 && r.bottom < innerHeight - 140);
        const outlets = (n) => +((n.getAttribute("aria-label") || "").match(/(\d+) outlets/) || [0, 1])[1];
        vis.sort((a, b) => outlets(b[0]) - outlets(a[0]) || b[1].width - a[1].width);
        if (!vis.length) return false;
        document.querySelectorAll("[data-demo-big]").forEach((n) => n.removeAttribute("data-demo-big"));
        vis[0][0].setAttribute("data-demo-big", "1");
        return true;
      });
      if (big) {
        await h.glide("main .rpnode[data-demo-big]", 500);
        await clickStory(h);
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
      await h.part(3);
      await h.scroll(0, 1200);
      const fb = tabs.filter({ hasText: "Feedback" }).first();
      if (await fb.count()) { await h.press(fb, false); await h.settle(600); await h.moveTo(640, 400, 800); }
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
  // --------------------------------------------------------------------------------------------- Ripples 1: the pool
  "r1-ripples": {
    setup: ripplesSetup,
    pool: async (h) => {
      await h.moveTo(640, 200, 800);
      await poolInView(h, 1800);
      await h.part(1);
      await h.moveTo(320, 360, 1400);
      await h.moveTo(1020, 360, 2200);
      await h.part(2);
      const lbl = h.page.locator("main .rpraillbl");
      for (let i = 0; i < Math.min(3, await lbl.count()); i++) await h.glide(lbl.nth(i), 700);
    },
    size: async (h) => {
      if (await bigStory(h)) await h.glide("main .rpnode[data-demo-big]", 600);
      await h.part(1);
      await h.moveTo(820, 300, 1200);
      await h.part(2);
      const heat = rbtn(h, "Heat");
      if (await heat.count()) {
        await h.scroll(0, 1400);
        await h.spot(heat, 5); await h.glide(heat, 300); await h.unspot();
        if ((await heat.getAttribute("aria-pressed")) === "true") { await h.press(heat, false); await h.wait(1200); }
        await h.press(heat, false);
        await poolInView(h, 1600);
        await h.wait(1200);
      }
    },
    pick: async (h) => {
      if (await bigStory(h)) {
        await h.glide("main .rpnode[data-demo-big]", 500);
        await clickStory(h);
      }
      await h.part(1);
      await h.wait(1200);
      await h.part(2);
      await h.wait(2500);
    },
    read: async (h) => {
      const r = h.page.locator("main .rpright h2").first();
      if (await r.count()) { await h.scrollTo(r, 2200); await h.glide(r, 400); }
      await h.part(1);
      const tags = h.page.locator("main .rpright .rptags").first();
      if (await tags.count()) await h.glide(tags, 500);
      await h.part(2);
      const src = h.page.locator("main .rpright a.rpsrc").first();
      if (await src.count()) { await h.scrollTo(src, 1600); await h.glide(src, 600); await h.glide(h.page.locator("main .rpright .rpread").first(), 600); }
    },
    chips: async (h) => {
      const chip = h.page.locator("main .rpchip").first();
      if (await chip.count()) { await h.scrollTo(chip, 2000); }
      await h.moveTo(500, 500, 900);
      await h.part(1);
      const chips = h.page.locator("main .rpchip");
      for (let i = 0; i < Math.min(3, await chips.count()); i++) await h.glide(chips.nth(i), 600);
      await h.part(2);
      // the chip with the most stories (the label ends "×190")
      const best = await h.page.evaluate(() => {
        const cs = [...document.querySelectorAll("main .rpchip:not(.topic)")];
        cs.forEach((c) => c.removeAttribute("data-demo-chip"));
        const n = (c) => +((c.textContent.match(/×(\d+)/) || [0, 0])[1]);
        cs.sort((a, b) => n(b) - n(a));
        if (cs[0]) cs[0].setAttribute("data-demo-chip", "1");
        return !!cs[0];
      });
      if (best) { await h.press("main .rpchip[data-demo-chip]", false); await h.wait(600); await poolInView(h, 1800); await h.wait(2000); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Ripples", title: "Reading the pool",
        lines: ["Each circle is a story, placed by when it landed", "Bigger: more outlets carry it",
                "Green upbeat, red downbeat, grey mixed", "Pick a story or an asset to see what it touches"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // ------------------------------------------------------------------------------------- Ripples 2: your assets
  "r2-your-assets": {
    setup: ripplesSetup,
    rail: async (h) => {
      await poolInView(h, 1800);
      const yi = h.page.locator("main .rpyi");
      if (await yi.count()) { await h.spot(h.page.locator("main .rpyou").first(), 6); await h.glide(yi.first(), 500); }
      await h.part(1);
      if (await yi.count() > 1) await h.glide(yi.nth(1), 600);
      await h.part(3);
      if (await yi.count() > 2) await h.glide(yi.nth(2), 600);
      await h.wait(800);
      await h.unspot();
    },
    pickasset: async (h) => {
      const yi = h.page.locator("main .rpyi.news");
      const one = (await yi.count()) ? yi.first() : h.page.locator("main .rpyi").first();
      if (await one.count()) { await h.press(one, false); }
      await h.part(1);
      await h.wait(2200);
      await h.part(2);
      const r = h.page.locator("main .rpright h2").first();
      if (await r.count()) { await h.scrollTo(r, 2200); await h.glide(r, 400); }
    },
    foryou: async (h) => {
      const fy = h.page.locator("main .rpfyhead").first();
      if (await fy.count()) {
        if ((await fy.getAttribute("aria-expanded")) !== "true") await h.press(fy, false);
        await h.scrollTo(fy, 2400); await h.glide(fy, 400);
      }
      await h.part(1);
      const p1 = h.page.locator("main .rpfyhead ~ * p").first();
      if (await p1.count()) await h.glide(p1, 600);
      await h.part(2);
      const p2 = h.page.locator("main .rpfyhead ~ * p").nth(1);
      if (await p2.count()) await h.glide(p2, 600);
    },
    insights: async (h) => {
      const ins = h.page.locator("main .rpin");
      if (await ins.count()) { await h.scrollTo(ins.first(), 1800); }
      for (let i = 0; i < Math.min(4, await ins.count()); i++) { await h.part(i + 1); await h.glide(ins.nth(i), 500); }
    },
    tone: async (h) => {
      const t = h.page.locator("main .rptonehead").first();
      if (await t.count()) { await h.scrollTo(t, 2000); await h.glide(t, 400); }
      await h.part(1);
      const rows = h.page.locator("main .rptone");
      for (let i = 0; i < Math.min(3, await rows.count()); i++) await h.glide(rows.nth(i), 600);
    },
    recap: async (h) => {
      await h.card({ kicker: "Ripples", title: "Your assets in the news",
        lines: ["Your watchlist and positions, with their story counts", "Pick one to light up its stories",
                "For you: what the news means for what you hold", "The tone of the news for each of your assets"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // ---------------------------------------------------------------------------------- Ripples 3: finding stories
  "r3-finding-stories": {
    setup: ripplesSetup,
    filters: async (h) => {
      const bar = h.page.locator("main .rpbar .chips").first();
      if (await bar.count()) { await h.spot(bar, 6); await h.glide(bar, 300); }
      await h.part(1);
      await h.unspot();
      for (const w of ["Crypto", "Stocks", "Markets & policy"]) {
        const b = h.page.locator("main .rpbar .chips button").filter({ hasText: new RegExp("^" + w.replace("&", "&") + "$") }).first();
        if (await b.count()) { await h.press(b, false); await h.wait(1300); }
      }
      const all = h.page.locator("main .rpbar .chips button").filter({ hasText: /^All$/ }).first();
      if (await all.count()) await h.press(all, false);
    },
    mine: async (h) => {
      const w = h.page.locator("main .rpbar .rpmine").filter({ hasText: "Watchlist" }).first();
      if (await w.count()) { await h.press(w, false); await h.wait(600); await poolInView(h, 1600); await h.wait(1800); await h.scroll(0, 1400); await h.press(w, false); }
    },
    search: async (h) => {
      const box = h.page.locator("main .rpsbox input").first();
      if (await box.count()) { await h.spot(h.page.locator("main .rpsbox").first(), 5); await h.press(box, false); await h.unspot(); }
      await h.part(1);
      if (await box.count()) { await box.pressSequentially("Bitc", { delay: 90 }); await h.wait(1400); }
      await h.part(2);
      const opt = h.page.locator("main .rpsugg button, main [role=listbox] button").first();
      if (await opt.count()) { await h.press(opt, false); await h.wait(800); }
      else if (await box.count()) { await box.press("Enter").catch(() => {}); }
      await poolInView(h, 1600);
      await h.wait(1500);
    },
    alert: async (h) => {
      await h.scroll(0, 1400);
      const bell = h.page.locator("main .rpqbell").first();
      if (await bell.count()) { await h.spot(bell, 6); await h.glide(bell, 300); }
      await h.part(2);
      await h.wait(1200);
      await h.unspot();
      const clear = h.page.locator("main .rpqclear:not(.rpqbell)").first();
      if (await clear.count()) await h.press(clear, false);
    },
    list: async (h) => {
      const head = h.page.locator("main .rplisthead").first();
      if (await head.count()) { await h.scrollTo(head, 3000); await h.glide(head, 400); }
      await h.part(1);
      const row = h.page.locator("main .rprow2.rpart").nth(1);
      if (await row.count()) { await h.press(row, false); await h.wait(700); await poolInView(h, 2400); await h.wait(2200); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Ripples", title: "Finding the stories that matter",
        lines: ["Show one market, or only your own assets", "Search by asset, outlet, topic or word",
                "Turn a search into an alert", "Pick any story in the list to see its ripple"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // --------------------------------------------------------------------------------------- Ripples 4: replay
  "r4-replay": {
    setup: ripplesSetup,
    live: async (h) => {
      const seg = h.page.locator('main .seg[aria-label="Live or replay"]').first();
      if (await seg.count()) { await h.spot(seg, 6); await h.glide(seg, 300); }
      await h.wait(1500);
      await h.unspot();
      await poolInView(h, 1600);
      await h.moveTo(1000, 340, 1200);
    },
    replay: async (h) => {
      await h.scroll(0, 1400);
      const rep = h.page.locator('main .seg[aria-label="Live or replay"] button').filter({ hasText: "Replay" }).first();
      await h.part(1);
      if (await rep.count()) await h.press(rep, false);
      await h.page.waitForSelector("main .rpreplay", { timeout: 10000 }).catch(() => {});
      await h.part(2);
      await poolInView(h, 1600);
      await h.wait(3500);
    },
    controls: async (h) => {
      const bar = h.page.locator("main .rpreplay").first();
      if (await bar.count()) { await h.scrollTo(bar, 1400); await h.spot(bar, 6); }
      const sel = h.page.locator("main .rpreplay select");
      if (await sel.count()) await h.glide(sel.nth(0), 500);
      await h.part(1);
      if (await sel.count() > 1) await h.glide(sel.nth(1), 500);
      await h.part(2);
      await h.unspot();
      const scrub = h.page.locator("main .rpscrub").first();
      if (await scrub.count()) {
        const b = await h.box(scrub);
        if (b) {
          await h.moveTo(b.x + b.width * 0.3, b.y + b.height / 2, 600);
          await h.page.mouse.down();
          await h.moveTo(b.x + b.width * 0.6, b.y + b.height / 2, 1600);
          await h.page.mouse.up();
        }
      }
      await poolInView(h, 1600);
      await h.wait(1500);
    },
    back: async (h) => {
      await h.scroll(0, 1400);
      const live = h.page.locator('main .seg[aria-label="Live or replay"] button').filter({ hasText: "Live" }).first();
      if (await live.count()) await h.press(live, false);
      await h.wait(800);
    },
    popout: async (h) => {
      const pop = h.page.locator('main .rpbar button[title="Open in its own window, for another screen"]').first();
      if (await pop.count()) { await h.spot(pop, 6); await h.glide(pop, 300); }    // pointed at, not opened
      await h.part(1);
      await h.wait(1500);
      await h.unspot();
    },
    recap: async (h) => {
      await h.card({ kicker: "Ripples", title: "Live, or replayed",
        lines: ["Live: new stories land as they happen", "Replay any of the last seven days, at your speed",
                "Drag the slider to any moment", "Its own window, for a second screen"],
        foot: "We're adding to Ripples all the time: tell us what you'd like next, with Feedback in Help." });
      await h.part(2);
      await h.wait(2000);
      await h.uncard();
    },
  },
  // ------------------------------------------------------------------------------------------ Journal 1: overview
  "j1-journal": {
    setup: async (h) => {
      await warm(h, ["journal"]);
      await h.page.waitForSelector("main h2", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    tabs: async (h) => {
      const tabs = h.page.locator("main nav a");
      if (await tabs.count()) { await h.spot(h.page.locator("main nav").first(), 6); await h.glide(tabs.nth(0), 400); }
      await h.part(1);
      for (let i = 1; i < 3; i++) await h.glide(tabs.nth(i), 500);
      await h.part(2);
      await h.glide(tabs.nth(3), 500);
      await h.wait(800);
      await h.unspot();
    },
    month: async (h) => {
      const head = h.page.locator("main h2").first();
      await h.scrollTo(head, 1600);
      await h.glide(head, 400);
      await h.part(1);
      await h.moveTo(300, 330, 900);
      await h.moveTo(640, 330, 1200);
      await h.part(2);
      await h.moveTo(980, 330, 1200);
      await h.part(3);
      await h.moveTo(640, 420, 900);
    },
    period: async (h) => {
      await h.scroll(0, 1400);
      const q = h.page.locator("main a.segl").filter({ hasText: /^Quarter$/ }).first();
      const w = h.page.locator("main a.segl").filter({ hasText: /^Week$/ }).first();
      if (await w.count()) { await h.press(w); await h.wait(1200); }
      if (await q.count()) { await h.press(q); await h.wait(800); }
    },
    weeks: async (h) => {
      const w = h.page.locator("main h2").filter({ hasText: "Week by week" }).first();
      if (await w.count()) { await h.scrollTo(w, 2000); await h.glide(w, 400); }
      await h.part(1);
      await h.moveTo(400, 420, 1200);
      await h.moveTo(900, 420, 1400);
    },
    calendar: async (h) => {
      const m = h.page.locator("main h2").filter({ hasText: "Your month" }).first();
      if (await m.count()) { await h.scrollTo(m, 2200); await h.glide(m, 400); }
      await h.part(1);
      await h.moveTo(360, 430, 1200);
      await h.moveTo(560, 470, 1200);
    },
    trades: async (h) => {
      const m = h.page.locator("main h2").filter({ hasText: "Mood and activity" }).first();
      if (await m.count()) { await h.scrollTo(m, 2000); await h.glide(m, 400); }
      await h.part(1);
      const t = h.page.locator("main h2").filter({ hasText: "Your trades over time" }).first();
      if (await t.count()) { await h.scrollTo(t, 2200); await h.glide(t, 400); }
      await h.part(2);
      await h.moveTo(700, 480, 1500);
    },
    recap: async (h) => {
      await h.card({ kicker: "Journal", title: "The Overview",
        lines: ["How often you journal your trading days", "Whether you keep the course you chart",
                "Your mood beside your activity", "Every trade over time, asset by asset"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // ----------------------------------------------------------------------------------------- Journal 2: Daily log
  "j2-daily-log": {
    setup: async (h) => {
      await warm(h, ["journal/day"]);
      await h.page.waitForSelector("main h2", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    days: async (h) => {
      const today = h.page.locator("main button").filter({ hasText: /^Today$/ }).first();
      const days = h.page.locator("main .jweek button, main .jtoprow button");
      await h.moveTo(640, 150, 800);
      await h.part(1);
      if (await days.count() > 2) { await h.glide(days.nth(2), 500); await h.glide(days.nth(4), 500); }
      if (await today.count()) await h.glide(today, 500);
    },
    week: async (h) => {
      const w = h.page.locator("main").getByText("This week's trading days", { exact: false }).first();
      if (await w.count()) { await h.spot(w.locator("xpath=.."), 8); await h.glide(w, 400); await h.wait(2600); await h.unspot(); }
    },
    checkin: async (h) => {
      const c = h.page.locator("main h2").filter({ hasText: /^Check in on/ }).first();
      if (await c.count()) { await h.scrollTo(c, 1800); await h.glide(c, 400); }
      await h.part(1);
      const tr = h.page.locator("main .jtrades, main .jtraded").first();
      if (await tr.count()) await h.glide(tr, 500);
      await h.part(2);
      // a mood and two words, picked for the film (nothing is saved: Save is never pressed)
      for (const w of ["Good"]) { const b = h.page.locator("main button").filter({ hasText: new RegExp("^" + w + "$") }).first(); if (await b.count()) { await h.press(b, false); await h.wait(500); } }
      await h.part(3);
      for (const w of ["Patient", "With the signals"]) { const b = h.page.locator("main button").filter({ hasText: new RegExp("^" + w + "$") }).first(); if (await b.count()) { await h.press(b, false); await h.wait(500); } }
      await h.part(4);
      const note = h.page.locator("main textarea").first();
      if (await note.count()) await h.glide(note, 500);
    },
    course: async (h) => {
      const c = h.page.locator("main h2").filter({ hasText: /Pre-Trading Check-in/ }).first();
      const m = h.page.locator("main").getByText("Morning Outlook and Passage Plan", { exact: false }).first();
      if (await m.count()) { await h.scrollTo(m, 2000); await h.glide(m, 400); }
      await h.part(1);
      await h.wait(800);
      await h.part(2);
      if (await c.count()) { await h.scrollTo(c, 2000); await h.glide(c, 400); }
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 240, 1800);
    },
    positions: async (h) => {
      const o = h.page.locator("main h2").filter({ hasText: /Open positions/ }).first();
      if (await o.count()) { await h.scrollTo(o, 2200); await h.glide(o, 400); }
      await h.part(1);
      const w = h.page.locator("main h2").filter({ hasText: /^Your watchlist$/ }).first();
      if (await w.count()) { await h.scrollTo(w, 2200); await h.glide(w, 400); }
    },
    after: async (h) => {
      const a = h.page.locator("main h2").filter({ hasText: /Post-Trading Check-in/ }).first();
      if (await a.count()) { await h.scrollTo(a, 2400); await h.glide(a, 400); }
      await h.part(1);
      await h.moveTo(600, 460, 1200);
    },
    recap: async (h) => {
      await h.card({ kicker: "Journal", title: "Your Daily log",
        lines: ["Check in on your last trading day: mood and a few words", "Watch, listen to or read the day's plan",
                "Chart today's course, and the limits you'll keep", "Check in again at the end of the day"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // ------------------------------------------------------------------------------------------ Journal 3: Trade log
  "j3-trade-log": {
    setup: async (h) => {
      await warm(h, ["journal/trades"]);
      await h.page.waitForSelector("main h2, main .card", { timeout: 60000 }).catch(() => {});
      await h.settle(2000);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    intro: async (h) => {
      await h.moveTo(640, 300, 800);
      await h.part(1);
      await h.moveTo(400, 420, 1000);
      await h.part(2);
      const y = h.page.locator("main button").filter({ hasText: /^Yours$/ }).first();
      if (await y.count()) { await h.spot(y.locator("xpath=.."), 6); await h.glide(y, 400); await h.wait(1200); await h.unspot(); }
    },
    platforms: async (h) => {
      const m = h.page.locator('main a[href="#journal/trades/manage"]').first();
      if (await m.count()) { await h.spot(m, 5); await h.glide(m, 400); await h.unspot(); await h.press(m); }
      h.arrived();
      const c = h.page.locator("main").getByText("Connect a platform", { exact: false }).first();
      if (await c.count()) { await h.scrollTo(c, 2200); await h.glide(c, 400); }
      await h.part(1);
      for (const w of ["eToro", "Binance", "Coinbase"]) {
        const b = c.locator("xpath=..").locator("button").filter({ hasText: new RegExp("^" + w + "$") }).first();
        if (await b.count()) { await h.press(b, false); await h.wait(700); }
      }
      await h.part(2);
      await h.wait(600);
    },
    readonly: async (h) => {
      const b = h.page.locator("main button").filter({ hasText: /^Binance$/ }).last();
      if (await b.count()) await h.press(b, false);
      const steps = h.page.locator("main ol li, main .jstep");
      await h.part(1);
      if (await steps.count()) { await h.glide(steps.first(), 600); }
      await h.part(2);
      if (await steps.count() > 1) await h.glide(steps.nth(1), 600);
      await h.part(3);
      if (await steps.count() > 2) await h.glide(steps.nth(2), 600);
    },
    performance: async (h) => {
      await h.scroll(0, 1400);
      const all = h.page.locator("main .tabs a, main nav a, main button").filter({ hasText: /^(All platforms|eToro)$/ }).first();
      if (await all.count()) { await h.press(all); }
      const perf = h.page.locator("main button, main a").filter({ hasText: /^Performance$/ }).first();
      if (await perf.count()) await h.press(perf);
      await h.part(1);
      await h.moveTo(400, 420, 900);
      await h.moveTo(800, 420, 1200);
      await h.part(2);
      for (const r of ["3Y", "All"]) { const b = h.page.locator("main button").filter({ hasText: new RegExp("^" + r + "$") }).last(); if (await b.count()) { await h.press(b); await h.wait(700); } }
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 300, 2000);
    },
    tabs: async (h) => {
      for (const [k, name] of [[0, "Edge"], [1, "Risk & exits"], [2, "Behaviour"]]) {
        if (k) await h.part(k);
        await h.scroll(0, 1200);
        const b = h.page.locator("main button, main a").filter({ hasText: new RegExp("^" + name.replace("&", "&") + "$") }).first();
        if (await b.count()) { await h.press(b); await h.wait(600); await h.scroll(260, 1800); }
      }
    },
    open: async (h) => {
      await h.scroll(0, 1200);
      const o = h.page.locator("main button, main a").filter({ hasText: /^Open now$/ }).first();
      if (await o.count()) { await h.press(o); await h.scroll(220, 1600); }
      await h.part(1);
      await h.scroll(0, 1200);
      const t = h.page.locator("main button, main a").filter({ hasText: /^Trades$/ }).first();
      if (await t.count()) { await h.press(t); await h.scroll(240, 1800); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Journal", title: "The Trade log",
        lines: ["eToro, Binance and Coinbase today, with more on the way", "Read-only keys, stored encrypted: it can never trade",
                "Performance, edge, risk and behaviour", "Every trade, with the readings at entry and exit"],
        foot: "Want another platform? Ask with Feedback in Help." });
      await h.part(2);
      await h.wait(2000);
      await h.uncard();
    },
  },
  // ------------------------------------------------------------------------------------------- One asset series
  "a1-asset-page": {
    setup: async (h) => {
      await warm(h, ["snapshot"]);
      await h.css(".gstart{display:none!important}");
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    open: async (h) => {
      await h.spot("header .search", 4);
      await h.type("#mn-search", "Bitcoin");
      await h.wait(900);
      await h.unspot();
      await h.part(1);
      const opt = h.page.locator("header .search a.stop").first();
      if (await opt.count()) await h.press(opt); else await h.page.locator("#mn-search").press("Enter");
      await h.page.waitForSelector("main nav.tabs", { timeout: 30000 }).catch(() => {});
      await h.settle(1000);
      await h.moveTo(640, 360, 700);
    },
    header: async (h) => {
      await h.spot("main .ahead", 6);
      await h.part(1);
      await h.unspot();
      const tiles = h.page.locator("main section.tiles.hero > *");
      await h.spot(tiles.nth(0), 6); await h.glide(tiles.nth(0), 300);
      await h.part(2);
      await h.spot(h.page.locator("main section.tiles.hero").first(), 6);
      for (let i = 1; i < 4; i++) await h.glide(tiles.nth(i), 350);
      await h.part(3);
      if (await tiles.count() > 4) await h.glide(tiles.nth(4), 400);
      await h.part(4);
      if (await tiles.count() > 5) await h.glide(tiles.nth(5), 400);
      await h.wait(800);
      await h.unspot();
    },
    words: async (h) => {
      await h.spot("main p.lede", 6);
      await h.glide("main p.lede", 400);
      await h.zoom("main p.lede", 60, 1.6);
      await h.wait(2400);
      await h.unzoom();
      await h.unspot();
    },
    tabs: async (h) => {
      await h.spot("main nav.tabs", 6);
      const tabs = h.page.locator("main nav.tabs a");
      const n = await tabs.count();
      for (let i = 0; i < n; i++) { await h.part(i + 1); await h.glide(tabs.nth(i), 200); }
      await h.wait(600);
      await h.unspot();
    },
    watch: async (h) => {
      const w = h.page.locator("main button.watch").first();
      if (await w.count()) { await h.spot(w, 6); await h.glide(w, 300); }          // pointed at, not pressed
      await h.part(1);
      await h.wait(1200);
      await h.unspot();
    },
    recap: async (h) => {
      await h.card({ kicker: "One asset", title: "Everything in one place",
        lines: ["The price, the three readings and the news score", "The Tide: headwind or tailwind",
                "Chart, readings, news and derivatives, a tab each", "Your Sets, your trades and the community's view"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "a2-readings": {
    setup: async (h) => {
      await warm(h, ["asset/Crypto%7Cbitcoin/readings"]);
      await h.page.waitForSelector("main nav.tabs", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    stand: async (h) => {
      const s = h.page.locator("main h2").filter({ hasText: "Where the readings stand" }).first();
      if (await s.count()) { await h.scrollTo(s, 1600); await h.glide(s, 400); }
      await h.part(1);
      await h.moveTo(400, 420, 900);
      await h.part(2);
      await h.moveTo(900, 420, 1400);
    },
    state: async (h) => {
      const m = h.page.locator("main").getByText("Market state", { exact: false }).first();
      if (await m.count()) { await h.spot(m.locator("xpath=.."), 6); await h.glide(m, 400); await h.wait(2000); await h.unspot(); }
    },
    behind: async (h) => {
      const b = h.page.locator("main h2").filter({ hasText: "What's behind the Trend" }).first();
      if (await b.count()) { await h.scrollTo(b, 2000); await h.glide(b, 400); }
      await h.part(1);
      await h.moveTo(500, 430, 1000);
      await h.part(2);
      await h.moveTo(800, 470, 1200);
    },
    stretchflow: async (h) => {
      for (const t of ["What's behind the Stretch", "What's behind the Flow"]) {
        const b = h.page.locator("main h2").filter({ hasText: t }).first();
        if (await b.count()) { await h.scrollTo(b, 2000); await h.glide(b, 400); await h.wait(500); }
      }
    },
    context: async (h) => {
      const b = h.page.locator("main h2").filter({ hasText: "Market context" }).first();
      if (await b.count()) { await h.scrollTo(b, 2200); await h.glide(b, 400); }
    },
    views: async (h) => {
      await h.scroll(0, 2000);
      const pick = (w) => h.page.locator("main a, main button").filter({ hasText: new RegExp("^" + w + "$") }).first();
      const now = pick("Now");
      if (await now.count()) { await h.spot(now.locator("xpath=.."), 6); await h.glide(now, 300); }
      await h.part(1);
      await h.unspot();
      const d30 = pick("Last 30 days");
      if (await d30.count()) { await h.press(d30); await h.scroll(240, 1800); }
      await h.part(2);
      await h.scroll(0, 1400);
      const ev = pick("Evidence");
      if (await ev.count()) { await h.press(ev); await h.scroll(240, 1800); }
      await h.part(3);
      await h.moveTo(640, 420, 1200);
    },
    recap: async (h) => {
      await h.scroll(0, 1400);
      const now = h.page.locator("main a, main button").filter({ hasText: /^Now$/ }).first();
      if (await now.count()) await h.press(now);
      await h.card({ kicker: "The readings", title: "Trend, Stretch and Flow",
        lines: ["Where each one stands, with a word for it", "The parts behind each reading",
                "The last 30 days, and the evidence", "A description of the market now: not a forecast"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "a3-news-community": {
    setup: async (h) => {
      await warm(h, ["asset/Crypto%7Cbitcoin/news"]);
      await h.page.waitForSelector("main nav.tabs", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    score: async (h) => {
      await h.scroll(220, 1600);
      const dots = h.page.locator("main button.sdot");
      if (await dots.count()) await h.glide(dots.first(), 400);
      await h.part(1);
      await h.wait(600);
      await h.part(2);
      for (let i = 1; i < Math.min(4, await dots.count()); i++) await h.glide(dots.nth(i), 350);
      const lede = h.page.locator("main p").filter({ hasText: /Headlines/ }).first();
      if (await lede.count()) await h.glide(lede, 400);
    },
    time: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: "Sentiment over time" }).first();
      if (await t.count()) { await h.scrollTo(t, 2000); await h.glide(t, 400); }
      for (const r of ["1M", "All", "3M"]) { const b = h.page.locator("main button").filter({ hasText: new RegExp("^" + r + "$") }).first(); if (await b.count()) { await h.press(b, false); await h.wait(700); } }
    },
    stories: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: "The stories" }).first();
      if (await t.count()) { await h.scrollTo(t, 2200); await h.glide(t, 400); }
      await h.part(1);
      const a = h.page.locator("main h2:has-text('The stories') ~ * a").first();
      if (await a.count()) await h.glide(a, 500);
    },
    community: async (h) => {
      await h.scroll(0, 1600);
      await h.press(tab(h, "Community"));
      h.arrived();
      await h.part(1);
      const ag = h.page.locator("main button").filter({ hasText: /^Agree/ }).first();
      if (await ag.count()) { await h.spot(ag.locator("xpath=.."), 6); await h.glide(ag, 400); }      // pointed at only
      await h.part(2);
      await h.wait(1500);
      await h.unspot();
    },
    comments: async (h) => {
      const c = h.page.locator("main h2").filter({ hasText: "Comments" }).first();
      if (await c.count()) { await h.scrollTo(c, 2000); await h.glide(c, 400); }
      await h.part(1);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 240, 1800);
      await h.part(2);
      await h.moveTo(640, 480, 1000);
    },
    recap: async (h) => {
      await h.card({ kicker: "News and community", title: "What's being said",
        lines: ["The news, scored from −100 to +100, and summed up", "How the tone has moved over time",
                "Agree, disagree, or give your own score", "Members' comments on each reading"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "a4-derivatives": {
    setup: async (h) => {
      await warm(h, ["asset/Crypto%7Cbitcoin/derivatives"]);
      await h.page.waitForSelector("main .liqmap, main .mpstack", { timeout: 60000 }).catch(() => {});
      await h.settle(2500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    tiles: async (h) => {
      await h.scroll(200, 1600);
      const t = h.page.locator("main .otiles, main .tiles").nth(1);
      const tiles = h.page.locator("main .otile");
      await h.part(1);
      for (let i = 0; i < Math.min(4, await tiles.count()); i++) { if (i) await h.part(i + 1); await h.glide(tiles.nth(i), 400); }
    },
    liq: async (h) => {
      const l = h.page.locator("main .liqmap").first();
      if (await l.count()) { await h.scrollTo(h.page.locator("main h2").filter({ hasText: "Liquidation map" }).first(), 2200); await h.glide(l, 400); }
      await h.part(1);
      await h.moveTo(420, 470, 1400);
      await h.part(2);
      await h.moveTo(900, 470, 1600);
    },
    heat: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: "Order-book heatmap" }).first();
      if (await t.count()) { await h.scrollTo(t, 2400); await h.glide(t, 400); }
      await h.moveTo(700, 420, 1400);
      await h.part(1);
      await h.moveTo(1000, 380, 1200);
      await h.part(2);
      const lv = h.page.locator("main .oblevels").first();
      if (await lv.count()) { await h.scrollTo(lv, 1800); await h.spot(lv, 6); await h.glide(lv, 400); await h.wait(1800); await h.unspot(); }
    },
    pain: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: "Max pain" }).first();
      if (await t.count()) { await h.scrollTo(t, 2400); await h.glide(t, 400); }
      await h.part(1);
      const st = h.page.locator("main .mpstack").first();
      if (await st.count()) await h.scrollTo(st, 1600);
      const slices = h.page.locator("main .mpslice");
      if (await slices.count() > 3) await h.glide(slices.nth(0), 500);
      await h.part(2);
      if (await slices.count() > 3) { await h.press(slices.nth(3), false); await h.wait(1800); }
      const plot = h.page.locator("main .mpplot").first();
      if (await plot.count()) { await h.scrollTo(plot, 1800); await h.glide(plot, 500); }
    },
    stocks: async (h) => {
      await h.scroll(0, 1800);
      await h.type("#mn-search", "Nvidia");
      await h.wait(900);
      const opt = h.page.locator("header .search a.stop").first();
      if (await opt.count()) await h.press(opt); else await h.page.locator("#mn-search").press("Enter");
      await h.page.waitForSelector("main nav.tabs", { timeout: 30000 }).catch(() => {});
      const eo = h.page.locator("main nav.tabs a").filter({ hasText: "Earnings" }).first();
      if (await eo.count()) { await h.press(eo); h.arrived(); await h.scroll(240, 1800); }
      await h.part(1);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 400, 2200);
    },
    recap: async (h) => {
      await h.card({ kicker: "Derivatives", title: "Where the money sits",
        lines: ["The liquidation map: where leverage would be squeezed", "The order-book heatmap: where big orders wait",
                "Max pain, for every expiry", "Earnings and options for stocks"],
        foot: "New features: tell us what you'd like to see, with Feedback in Help." });
      await h.part(3);
      await h.wait(1800);
      await h.uncard();
    },
  },
  "a5-conditions-activity": {
    setup: async (h) => {
      await warm(h, ["asset/Crypto%7Cbitcoin/conditions"]);
      await h.page.waitForSelector("main nav.tabs", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    conditions: async (h) => {
      const t = h.page.locator("main h2").first();
      await h.scroll(200, 1600);
      if (await t.count()) await h.glide(t, 400);
      await h.part(1);
      await h.moveTo(500, 400, 1000);
    },
    pushing: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: "What is pushing it" }).first();
      if (await t.count()) { await h.scrollTo(t, 2000); await h.glide(t, 400); }
      await h.part(1);
      await h.moveTo(400, 450, 1200);
      await h.moveTo(400, 600, 1200);
    },
    events: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: "Events ahead" }).first();
      if (await t.count()) { await h.scrollTo(t, 2200); await h.glide(t, 400); }
    },
    sets: async (h) => {
      await h.scroll(0, 1600);
      await h.press(tab(h, "Sets"));
      h.arrived();
      await h.part(1);
      const f = h.page.locator("main h2").filter({ hasText: "Your funnels" }).first();
      if (await f.count()) { await h.scrollTo(f, 1800); await h.glide(f, 400); }
      await h.part(2);
      const s = h.page.locator("main h2").filter({ hasText: "Your Sets" }).first();
      if (await s.count()) { await h.scrollTo(s, 2200); await h.glide(s, 400); }
    },
    activity: async (h) => {
      await h.scroll(0, 1600);
      await h.press(tab(h, "Your activity"));
      h.arrived();
      await h.scroll(220, 1800);
      const a = h.page.locator("main h2").filter({ hasText: "Your alerts" }).first();
      if (await a.count()) { await h.scrollTo(a, 2200); await h.glide(a, 400); }
    },
    recap: async (h) => {
      await h.card({ kicker: "One asset", title: "The bigger picture, and yours",
        lines: ["The Tide, and what's pushing it", "The events ahead", "Your funnels and Sets on this asset",
                "Your own trades and alerts"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },
  // --------------------------------------------------------------------------------------------- Charts series
  "c1-charts": {
    setup: chartSetup(0),
    simple: async (h) => {
      await h.scrollTo(STYLE, 1400);
      await h.spot('main .seg[aria-label="Chart style"]', 6);
      await h.glide(h.page.locator(STYLE).nth(0), 400);
      await h.part(1);
      await h.unspot();
      await h.moveTo(640, 430, 1200);
      await h.part(2);
      for (const r of ["1Y", "1M", "3M"]) { const b = h.page.locator("main button").filter({ hasText: new RegExp("^" + r + "$") }).first(); if (await b.count()) { await h.press(b, false); await h.wait(800); } }
    },
    technical: async (h) => {
      await h.press(h.page.locator(STYLE).nth(1), false);
      await h.settle(1500);
      await h.part(1);
      await h.moveTo(1050, 330, 1000);
    },
    pro: async (h) => {
      await h.press(h.page.locator(STYLE).nth(2), false);
      await h.page.waitForSelector("main .prochart canvas", { timeout: 40000 }).catch(() => {});
      await h.settle(1500);
      await h.part(1);
      await h.glide("main .pro .chips.ind", 600);
      const pen = h.page.locator('main .prochart button[title^="Drawing tools"]').first();
      if (await pen.count()) await h.glide(pen, 500);
    },
    sizes: async (h) => {
      const sz = h.page.locator('main .pro .chips[aria-label="Candle size"] button');
      if (await sz.count()) { await h.spot('main .pro .chips[aria-label="Candle size"]', 5); await h.glide(sz.first(), 300); }
      for (const k of [/^4h$/i, /^1D$/i]) { const b = sz.filter({ hasText: k }).first(); if (await b.count()) { await h.press(b, false); await h.page.waitForSelector("main .prochart canvas"); await h.wait(1200); } }
      await h.unspot();
      await h.part(1);
      const rg = h.page.locator('main .pro .chips[aria-label="Period"] button');
      if (await rg.count()) { await h.spot('main .pro .chips[aria-label="Period"]', 5); await h.glide(rg.nth(1), 400); await h.wait(800); await h.unspot(); }
    },
    move: async (h) => {
      const b = await proBox(h);
      if (b) {
        await h.scrollTo("main .prochart", 1400);
        const bb = await proBox(h);
        await h.moveTo(bb.x + bb.width * 0.6, bb.y + bb.height * 0.3, 600);
        for (let i = 0; i < 4; i++) { await h.page.mouse.wheel(0, -120); await h.wait(250); }
        await dragOn(h, bb, 0.6, 0.3, 0.8, 0.32, 1400);
        await h.part(1);
        await h.moveTo(bb.x + bb.width * 0.5, bb.y + bb.height * 0.25, 1200);
        await h.wait(1500);
        for (let i = 0; i < 4; i++) { await h.page.mouse.wheel(0, 120); await h.wait(250); }
      }
    },
    resize: async (h) => {
      const bar = h.page.locator("main .prodrag").first();
      if (await bar.count()) {
        await h.scrollTo(bar, 1400);
        const b = await h.box(bar);
        if (b) {
          await h.moveTo(b.x + b.width / 2, b.y + b.height / 2, 600);
          await h.page.mouse.down(); await h.moveTo(b.x + b.width / 2, b.y + b.height / 2 - 90, 1200); await h.page.mouse.up();
          await h.wait(1200);
          const b2 = await h.box(bar);
          if (b2) { await h.moveTo(b2.x + b2.width / 2, b2.y + b2.height / 2, 500); await h.page.mouse.down(); await h.moveTo(b2.x + b2.width / 2, b2.y + b2.height / 2 + 90, 1000); await h.page.mouse.up(); }
        }
      }
      await h.part(1);
      await h.scrollTo(STYLE, 1400);
      const pop = h.page.locator('main button[title^="Open this chart in its own window"]').first();
      if (await pop.count()) { await h.spot(pop, 6); await h.glide(pop, 300); await h.wait(1500); await h.unspot(); }    // pointed at only
    },
    recap: async (h) => {
      await h.card({ kicker: "Charts", title: "Three styles, one chart",
        lines: ["Simple: the closing price, quick to read", "Technical: candles, volume and indicators",
                "Pro: every indicator, Sonar and the drawing tools", "Your choice is saved to your account"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "c2-indicators-sonar": {
    setup: chartSetup(2),
    chips: async (h) => {
      await h.scrollTo("main .pro", 1400);
      await h.spot("main .pro .chips.ind", 6);
      await h.glide("main .pro .chips.ind", 400);
      await h.part(1);
      for (const re of [/200/, /Ichimoku/]) { const c = await chip(h, re); if (await c.count()) await h.glide(c, 400); }
      await h.part(2);
      for (const re of [/RSI$/, /MACD/, /Stochastic$/]) { const c = await chip(h, re); if (await c.count()) await h.glide(c, 400); }
      await h.unspot();
    },
    on: async (h) => {
      await setChip(h, /^\S*\s*RSI$/, true);
      await h.page.waitForSelector("main .prochart canvas");
      await h.wait(1200);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.5, b.y + b.height * 0.85, 1200);
      await h.part(1);
      await setChip(h, /^\S*\s*RSI$/, false);
      await h.wait(800);
    },
    sonar: async (h) => {
      await setChip(h, /Sonar\s*$/, true);
      await setChip(h, /Sonar markers/, true);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.3, b.y + b.height * 0.85, 1000);
      await h.part(1);
      if (b) await h.moveTo(b.x + b.width * 0.8, b.y + b.height * 0.85, 1800);
    },
    markers: async (h) => {
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.5, b.y + b.height * 0.35, 1000);
      await h.part(1);
      if (b) await h.moveTo(b.x + b.width * 0.85, b.y + b.height * 0.3, 1400);
      await h.part(2);
      const more = h.page.locator("main .promorebtn").first();
      if (await more.count()) { if ((await more.getAttribute("aria-expanded")) !== "true") await h.press(more, false); await h.wait(600); }
      const mk = h.page.locator("main .promore .psub").first();
      if (await mk.count()) { await h.spot(mk, 6); await h.glide(mk, 400); await h.wait(1600); await h.unspot(); }
    },
    more: async (h) => {
      const tg = h.page.locator("main .promore label.ptog");
      if (await tg.count()) { await h.spot(tg.first(), 4); await h.glide(tg.first(), 400); }
      await h.part(1);
      if (await tg.count() > 1) { await h.spot(tg.nth(1), 4); await h.glide(tg.nth(1), 400); }
      await h.wait(1200);
      await h.unspot();
      const more = h.page.locator("main .promorebtn").first();
      if (await more.count()) await h.press(more, false);
    },
    recap: async (h) => {
      await h.card({ kicker: "Charts", title: "Indicators and Sonar",
        lines: ["Every indicator, one click each", "Lines on the price, panels underneath",
                "Sonar: a momentum strip, with markers on the candles", "More options: overlays and the big data days"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "c3-drawing": {
    setup: chartSetup(2),
    open: async (h) => {
      await h.scrollTo("main .pro", 1400);
      const pen = h.page.locator('main .prochart button[title^="Drawing tools"]').first();
      if (await pen.count()) { await h.spot(pen, 5); await h.glide(pen, 400); await h.unspot(); if ((await pen.getAttribute("aria-pressed")) !== "true") await h.press(pen, false); }
      await h.wait(600);
      await h.part(1);
      const bar = h.page.locator("main .ang-lwc-drawbar").first();
      if (await bar.count()) { await h.spot(bar, 5); await h.moveTo(300, 260, 600); }
      const tools = h.page.locator("main .ang-lwc-drawbar button");
      for (const i of [1, 2, 4, 9, 14]) if (await tools.count() > i) await h.glide(tools.nth(i), 350);
      await h.unspot();
    },
    trend: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Trend line"]').first();
      if (await t.count()) await h.press(t, false);
      const b = await proBox(h);
      if (b) await dragOn(h, b, 0.25, 0.18, 0.7, 0.42, 1800);
    },
    level: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Horizontal line"]').first();
      if (await t.count()) await h.press(t, false);
      const b = await proBox(h);
      if (b) { await h.moveTo(b.x + b.width * 0.55, b.y + b.height * 0.33, 800); await h.page.mouse.down(); await h.page.mouse.up(); await h.wait(600); }
    },
    fib: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Fibonacci"]').first();
      if (await t.count()) await h.press(t, false);
      const b = await proBox(h);
      await h.part(1);
      if (b) await dragOn(h, b, 0.62, 0.12, 0.85, 0.45, 1800);
    },
    measure: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Measure"]').first();
      if (await t.count()) await h.press(t, false);
      const b = await proBox(h);
      if (b) await dragOn(h, b, 0.4, 0.25, 0.6, 0.4, 1600);
    },
    keep: async (h) => {
      const pan = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Move the chart"]').first();
      if (await pan.count()) await h.press(pan, false);
      const sz = h.page.locator('main .pro .chips[aria-label="Candle size"] button').filter({ hasText: /^4h$/i }).first();
      await h.part(1);
      if (await sz.count()) { await h.press(sz, false); await h.page.waitForSelector("main .prochart canvas"); await h.wait(1500); }
      await h.part(2);
      const eye = h.page.locator('main .prochart button[title="Hide the drawings"]').first();
      if (await eye.count()) { await h.press(eye, false); await h.wait(1200); }
      const eye2 = h.page.locator('main .prochart button[title^="Drawings are hidden"]').first();
      if (await eye2.count()) { await h.press(eye2, false); await h.wait(600); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Charts", title: "The drawing tools",
        lines: ["Lines, levels, shapes, notes and the pen", "Fibonacci, measure, and long or short positions",
                "Saved to your account, on every candle size", "Hide them with the eye for a clean view"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
      // tidy up (the demo account keeps no drawings): remove them all, then close the tools
      const clear = h.page.locator('main .ang-lwc-drawbar button[aria-label="Remove every drawing on this asset"]').first();
      if (await clear.count()) { await clear.click().catch(() => {}); await h.wait(300); await h.page.locator('main .ang-lwc-drawbar button[aria-label^="Press again"]').first().click().catch(() => {}); }
      const d1 = h.page.locator('main .ang-lwc-drawbar button[aria-label^="1D"], main .pro .chips[aria-label="Candle size"] button').filter({ hasText: /^1D$/i }).first();
      if (await d1.count()) await d1.click().catch(() => {});
    },
  },
  "c4-levels-ladders": {
    setup: chartSetup(2),
    liq: async (h) => {
      await h.scrollTo("main .pro", 1400);
      await setChip(h, /Liquidation levels/, true);
      await h.page.waitForSelector("main .prochart canvas");
      await h.wait(1200);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.85, b.y + b.height * 0.3, 1400);
      await h.part(1);
      await h.wait(1000);
    },
    fvg: async (h) => {
      await setChip(h, /Liquidation levels/, false);
      await setChip(h, /Fair value gaps/, true);
      await h.wait(1200);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.6, b.y + b.height * 0.3, 1400);
      await h.part(1);
      await h.wait(800);
      await setChip(h, /Fair value gaps/, false);
    },
    sets: async (h) => {
      const more = h.page.locator("main .promorebtn").first();
      if (await more.count() && (await more.getAttribute("aria-expanded")) !== "true") await h.press(more, false);
      const sel = h.page.locator('main select[aria-label="Show a Set on the chart"]').first();
      if (await sel.count()) {
        await h.spot(sel, 5); await h.glide(sel, 400);
        const v = await sel.evaluate((n) => (n.options[1] || {}).value).catch(() => null);
        if (v) { await sel.selectOption(v); }
        await h.unspot();
      }
      await h.part(1);
      await h.page.waitForSelector("main .prochart canvas");
      await h.wait(1500);
      await h.scrollTo("main .prochart", 1400);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.5, b.y + b.height * 0.35, 1400);
      await h.part(2);
      if (b) await h.moveTo(b.x + b.width * 0.85, b.y + b.height * 0.35, 1400);
    },
    ladder: async (h) => {
      const sel = h.page.locator('main select[aria-label="Show a Set on the chart"]').first();
      if (await sel.count()) await sel.selectOption("").catch(() => {});
      const sum = h.page.locator("main details summary").filter({ hasText: "Ladder helper" }).first();
      if (await sum.count()) { await h.scrollTo(sum, 2000); await h.press(sum, false); await h.wait(900); }
      await h.part(1);
      const box = sum.locator("xpath=..");
      if (await box.count()) await h.glide(box, 400);
      await h.part(2);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 200, 1600);
      await h.part(3);
      await h.scrollTo("main .prochart", 2000);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.85, b.y + b.height * 0.4, 1400);
    },
    recap: async (h) => {
      await h.card({ kicker: "Charts", title: "Plan on the chart",
        lines: ["Liquidation levels and fair value gaps", "Your Set's answers shaded behind the candles",
                "The ladder helper: limit orders and a stop", "More planning tools on the way"] });
      await h.part(2);
      await h.wait(1800);
      await h.uncard();
      const sum = h.page.locator("main details[open] summary").filter({ hasText: "Ladder helper" }).first();
      if (await sum.count()) await sum.click().catch(() => {});
    },
  },
};
