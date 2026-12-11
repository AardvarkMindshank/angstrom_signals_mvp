// What each training video does on the new app, step by step (6 Dec 2026). Each step runs while its line is spoken;
// h.part(k) waits for the k-th "|" part of the line, so a movement lands on the words that name it. The recorder
// waits for the voice to finish before the next step. h is app_helpers.js. Steps only look and open things: nothing
// in the demo account is changed (a Navigator question is the one thing sent). Social and the Journal show sample
// data (sample_routes.js), tagged "Sample data" on screen.

// The once-a-day video pop-up, if it opens: closed before filming.
const X1 = "Trend with money behind it";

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
      .filter(([, r]) => r.width >= 10 && r.left > innerWidth * 0.17 && r.right < innerWidth * 0.9 && r.top > 110 && r.bottom < innerHeight - 160);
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
  h.moveSteps = 14;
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
// daily candles over three months: enough candles to draw on, few enough to read
async function proFrame(h) {
  for (const [grp, re] of [["Candle size", /^1D$/i], ["Period", /^3M$/]]) {
    const b = h.page.locator(`main .pro .chips[aria-label="${grp}"] button`).filter({ hasText: re }).first();
    if (await b.count() && (await b.getAttribute("aria-pressed")) !== "true") { await b.click().catch(() => {}); await h.wait(500); }
  }
  await h.page.waitForSelector("main .prochart canvas", { timeout: 40000 }).catch(() => {});
  await h.settle(1200);
}
// A lower pane of the Pro chart, found by its title (Sonar, Volume…): its box on screen, and scrolling to it.
async function paneBox(h, re) {
  return h.page.evaluate((src) => {
    const re = new RegExp(src);
    const lab = [...document.querySelectorAll("main .prochart [data-pane]")].find((n) => re.test(n.textContent.trim()));
    if (!lab) return null;
    const host = lab.closest(".prochart"), hb = host.getBoundingClientRect(), lb = lab.getBoundingClientRect();
    const next = [...document.querySelectorAll("main .prochart [data-pane]")].map((n) => n.getBoundingClientRect().top).filter((t) => t > lb.top + 5).sort((a, b) => a - b)[0];
    const bottom = next || (hb.bottom - 30);
    return { x: hb.left + 10, y: lb.top - 3, w: hb.width - 90, h: Math.max(40, bottom - lb.top) };
  }, re.source).catch(() => null);
}
async function toPane(h, re, above = 280, ms = 1600) {
  const y = await h.page.evaluate((src) => {
    const re = new RegExp(src);
    const lab = [...document.querySelectorAll("main .prochart [data-pane]")].find((n) => re.test(n.textContent.trim()));
    return lab ? lab.getBoundingClientRect().top + window.scrollY : null;
  }, re.source).catch(() => null);
  if (y != null) await h.scroll(Math.max(0, y - above), ms);
}
async function setBuildup(h, on) {
  const more = h.page.locator("main .promorebtn").first();
  if (!(await more.count())) return;
  const open = (await more.getAttribute("aria-expanded")) === "true";
  if (!open) { await more.click().catch(() => {}); await h.wait(300); }
  const box = h.page.locator("main .promore label.ptog").filter({ hasText: "Dot build-up" }).locator("input").first();
  if (await box.count() && (await box.isChecked()) !== on) { await box.click().catch(() => {}); await h.wait(500); }
  if (!open) { await more.click().catch(() => {}); await h.wait(300); }
}
// Points on the Pro chart's price pane that mean something (6 Dec 2026, Angus: "you are just drawing things
// arbitrarily"): the swing lows (or highs, in a downtrend) for a trend line, the period's high for a level, and the
// main move's start and end for Fibonacci and Measure. Screen coordinates, from the chart itself.
async function chartPts(h) {
  return h.page.evaluate(() => {
    const root = document.querySelector("main .ang-lwc"), ch = root && root.__chart;
    if (!ch) return null;
    const pane = ch.panes()[0], all = pane.getSeries();
    const s = all.find((x) => { try { return x.seriesType() === "Candlestick"; } catch (e) { return false; } }) || all[0];
    const data = s.data(), r = ch.timeScale().getVisibleLogicalRange();
    if (!data.length || !r) return null;
    const a = Math.max(0, Math.ceil(r.from) + 1), b = Math.min(data.length - 2, Math.floor(r.to) - 1);
    const box = pane.getHTMLElement().getBoundingClientRect();
    const P = (i, price) => ({ x: box.left + ch.timeScale().logicalToCoordinate(i), y: box.top + s.priceToCoordinate(price) });
    const bars = data.slice(a, b + 1).map((d, k) => ({ i: a + k, high: d.high, low: d.low }));
    if (bars.length < 12) return null;
    const lowest = (arr) => arr.reduce((m, x) => (x.low < m.low ? x : m));
    const highest = (arr) => arr.reduce((m, x) => (x.high > m.high ? x : m));
    const mid = Math.floor(bars.length / 2), late = bars.slice(mid, bars.length - 2);
    const l1 = lowest(bars.slice(0, mid)), l2 = lowest(late), h1 = highest(bars.slice(0, mid)), h2 = highest(late);
    const up = l2.low > l1.low;
    const lo = lowest(bars), hi = highest(bars);
    const from = lo.i < hi.i ? P(lo.i, lo.low) : P(hi.i, hi.high), to = lo.i < hi.i ? P(hi.i, hi.high) : P(lo.i, lo.low);
    return { up, trend: up ? [P(l1.i, l1.low), P(l2.i, l2.low)] : [P(h1.i, h1.high), P(h2.i, h2.high)],
      level: P(Math.round(a + (b - a) * 0.55), hi.high), move: [from, to] };
  }).catch(() => null);
}
async function dragPts(h, p1, p2, ms = 1600) {
  await h.moveTo(p1.x, p1.y, 600);
  await h.page.mouse.down();
  await h.moveTo(p2.x, p2.y, ms);
  await h.page.mouse.up();
  await h.wait(600);
}
async function proBox(h) { return h.page.locator("main .prochart").first().boundingBox().catch(() => null); }
async function chip(h, re) { return h.page.locator("main .pro .chips.ind button").filter({ hasText: re }).first(); }
async function setChip(h, re, on, film = true) {
  const c = await chip(h, re);
  if (!(await c.count())) return;
  const is = (await c.getAttribute("aria-pressed")) === "true";
  if (is !== on) { if (film) await h.press(c, false); else await c.click().catch(() => {}); await h.wait(film ? 900 : 300); }
}
// 6 Dec 2026 (Angus: "we are not doing justice to our charts"): the chart videos film the Equities watchlist's
// clearest uptrend (Trend +25 to +85), not whatever Bitcoin is doing that day; Bitcoin only if there is none.
async function showcase(h) {
  if (h.showcaseKey) return h.showcaseKey;
  await warm(h, ["signals/equity"]);
  await h.page.waitForSelector("table.sig tbody tr", { timeout: 60000 }).catch(() => {});
  await h.settle(1500);
  const href = await h.page.evaluate(() => {
    let best = -1e9, out = null;
    for (const r of document.querySelectorAll("table.sig tbody tr")) {
      const a = r.querySelector('a[href^="#asset/"]'), c = r.querySelector("a.rcell");
      if (!a || !c) continue;
      const v = Number((c.textContent.match(/[−+-]?\d+/) || ["-999"])[0].replace("−", "-"));
      const score = v >= 25 && v <= 85 ? 200 + v : v;
      if (score > best) { best = score; out = a.getAttribute("href"); }
    }
    return best >= 225 ? out : null;
  });
  h.showcaseKey = href ? href.replace(/^#/, "").split("/").slice(0, 2).join("/") + "/chart" : "asset/Crypto%7Cbitcoin/chart";
  return h.showcaseKey;
}
const chartSetup = (style, crypto = false) => async (h) => {
  await warm(h, [crypto ? "asset/Crypto%7Cbitcoin/chart" : await showcase(h)]);
  await h.page.waitForSelector(STYLE, { timeout: 60000 }).catch(() => {});
  await h.settle(1200);
  // Pro is set to day candles over 3 months before anything is filmed, whatever the account last used
  if (style !== 2) { await chartStyle(h, 2); await proFrame(h); }
  await chartStyle(h, style);
  if (style === 2) for (const re of [/^\S*\s*RSI$/, /MACD/, /Liquidation levels/, /Fair value gaps/]) await setChip(h, re, false, false);
  if (style === 2) await proFrame(h);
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
      await warm(h, ["signals/equity", "signals", "tides", "ripples", "canvas", "journal", "snapshot"]);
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
      // 6 Dec 2026 (Angus: the tour's chart looked a mess on a falling coin): open the watchlist asset in the
      // clearest uptrend (Trend between +25 and +85, highest first), so the Pro chart has a proper trend to show.
      // When every coin is falling (as in early Dec 2026), the Equities watchlist is used instead.
      const bestTrend = () => h.page.evaluate(() => Math.max(-999, ...[...document.querySelectorAll("table.sig tbody tr")].map((r) => r.querySelector("a.rcell")).filter(Boolean)
        .map((c) => Number((c.textContent.match(/[−+-]?\d+/) || ["-999"])[0].replace("−", "-")))));
      if ((await bestTrend()) < 15) {
        const eq = h.page.locator('a[role="tab"]').filter({ hasText: /^Equities$/ }).first();
        if (await eq.count()) { await h.press(eq); await h.page.waitForSelector("table.sig tbody tr", { timeout: 60000 }).catch(() => {}); await h.settle(1200); }
      }
      const pick = await h.page.evaluate(() => {
        const rows = [...document.querySelectorAll("table.sig tbody tr")];
        let best = -1, at = 0;
        rows.forEach((r, i) => {
          const cell = r.querySelector("a.rcell"); if (!cell || !r.querySelector('a[href^="#asset/"]')) return;
          const v = Number((cell.textContent.match(/[−+-]?\d+/) || ["0"])[0].replace("−", "-"));
          const score = v >= 25 && v <= 85 ? 200 + v : v;
          if (score > best) { best = score; at = i; }
        });
        return at;
      });
      // not waiting for every card on the page to finish loading (that left 15 still seconds in the tour)
      await h.press(h.page.locator("table.sig tbody tr").nth(pick).locator('a[href^="#asset/"]').first(), false);
      await h.page.waitForSelector("main nav.tabs", { timeout: 60000 }).catch(() => {});
      await h.wait(1800);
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
      // Day candles over 3 months: a full, readable chart edge to edge, whatever the demo account last used
      // (a 7-day view left eight giant candles and an empty right half, 5 Dec 2026).
      for (const [group, label] of [['main .pro .chips[aria-label="Candle size"] button', /^1D$/], ['main .pro .chips[aria-label="Period"] button', /^3M$/]]) {
        const b = h.page.locator(group).filter({ hasText: label }).first();
        if (await b.count() && (await b.getAttribute("aria-pressed")) !== "true") { await h.press(b, false); await h.page.waitForSelector("main .prochart canvas").catch(() => {}); await h.wait(900); }
      }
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
      // in page order (6 Dec 2026: the words spoke of the currents while the screen showed Storm warnings)
      await h.part(1);
      const s = h.page.locator("main h2").filter({ hasText: "Rocks ahead" }).first();       // was "Storm warnings" (renamed 11 Dec 2026)
      if (await s.count()) { await h.scrollTo(s, 1400); await h.glide(s, 300); }
      await h.part(2);
      const c = h.page.locator("main h2").filter({ hasText: "The currents" }).first();
      if (await c.count()) { await h.scrollTo(c, 2200); await h.glide(c, 300); }
      await h.wait(1200);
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
          .filter(([, r]) => r.width >= 10 && r.left > innerWidth * 0.17 && r.right < innerWidth * 0.9 && r.top > 110 && r.bottom < innerHeight - 160);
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
      if (await cols.count()) {
        await h.press(cols, false);
        await h.wait(2600);
        const cancel = h.page.locator("[role=dialog] button, .modal button, dialog button").filter({ hasText: /^Cancel$/ }).first();
        if (await cancel.count()) await h.press(cancel, false); else await h.page.keyboard.press("Escape").catch(() => {});
        await h.wait(500);
      }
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
      const news = h.page.locator("header .search a.srow").filter({ hasText: "News and your Logbook" }).first();
      if (await news.count()) await h.press(news); else await h.page.evaluate(() => { location.hash = "#search/ETF"; });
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
      await h.moveTo(320, 360, 900);
      await h.moveTo(1020, 360, 1200);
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
        if (b) { await h.moveTo(b.x + b.width * 0.6, b.y + b.height / 2, 600); await h.page.mouse.down(); await h.page.mouse.up(); }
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
    course: async (h) => {
      const m = h.page.locator("main").getByText("Morning Outlook and Passage Plan", { exact: false }).first();
      if (await m.count()) { await h.scrollTo(m, 1800); await h.glide(m, 400); }
      await h.part(1);
      await h.wait(600);
      await h.part(2);
      const c = h.page.locator("main h2").filter({ hasText: /Pre-Trading Check-in/ }).first();
      if (await c.count()) { await h.scrollTo(c, 1800); await h.glide(c, 400); }
      const box = h.page.locator("main textarea").first();
      if (await box.count()) await h.glide(box, 600);
    },
    trades: async (h) => {
      const t = h.page.locator("main h2").filter({ hasText: /Your trades this day/ }).first();
      if (await t.count()) { await h.scrollTo(t, 1800); await h.glide(t, 400); }
      await h.moveTo(500, 420, 1000);
    },
    positions: async (h) => {
      const o = h.page.locator("main h2").filter({ hasText: /Open positions/ }).first();
      if (await o.count()) { await h.scrollTo(o, 2000); await h.glide(o, 400); }
      await h.part(1);
      const w = h.page.locator("main h2").filter({ hasText: /^Your watchlist$/ }).first();
      if (await w.count()) { await h.scrollTo(w, 2000); await h.glide(w, 400); }
    },
    after: async (h) => {
      const a = h.page.locator("main h2").filter({ hasText: /Post-Trading Check-in/ }).first();
      if (await a.count()) { await h.scrollTo(a, 2200); await h.glide(a, 400); }
      const sec = a.locator("xpath=ancestor::section[1]");
      const pick = async (w) => { const b = h.page.locator("main button").filter({ hasText: new RegExp("^" + w + "$") }).last(); if (await b.count()) { await h.press(b, false); await h.wait(450); } };
      await h.part(1);
      await h.moveTo(640, 420, 800);
      await h.part(2);
      await pick("Good");                                   // picked for the film; Save is never pressed
      await pick("Patient");
      await h.part(3);
      const note = h.page.locator("main textarea").last();
      if (await note.count()) await h.glide(note, 500);
    },
    missed: async (h) => {
      await h.scroll(0, 1800);
      const days = h.page.locator("main .jweek button, main .jtoprow button");
      if (await days.count() > 4) await h.glide(days.nth(4), 500);
      await h.part(1);
      await h.wait(800);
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
      const tiles = h.page.locator('main section.tiles[aria-label="Futures market"] > *');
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
      if (await slices.count() > 3) {
        await h.glide(slices.nth(3), 400);
        await h.page.mouse.down(); await h.page.mouse.up();
        await slices.nth(3).evaluate((n) => n.dispatchEvent(new MouseEvent("click", { bubbles: true }))).catch(() => {});
        await h.wait(1800);
      }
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
      const m3 = rg.filter({ hasText: /^3M$/ }).first();
      if (await m3.count()) { await h.spot('main .pro .chips[aria-label="Period"]', 5); await h.press(m3, false); await h.page.waitForSelector("main .prochart canvas").catch(() => {}); await h.wait(1000); await h.unspot(); }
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
          await h.page.mouse.down(); await h.moveTo(b.x + b.width / 2, b.y + b.height / 2 + 120, 1400); await h.page.mouse.up();
          await h.wait(600);
        }
      }
      await h.wait(800);
    },
    // its own step, so the button is on screen exactly when it's spoken of (7 Dec 2026)
    popout: async (h) => {
      const bar = h.page.locator("main .prodrag").first();
      await h.scrollTo(STYLE, 900);
      const pop = h.page.locator('main button[title^="Open this chart in its own window"]').first();
      if (await pop.count()) { await h.spot(pop, 6); await h.glide(pop, 300); await h.wait(2200); await h.unspot(); }    // pointed at only
      await h.wait(600);
    },
    recap: async (h) => {
      await h.card({ kicker: "Charts", title: "Three styles, one chart",
        lines: ["Simple: the closing price, quick to read", "Technical: candles, volume and indicators",
                "Pro: every indicator, Sonar and the drawing tools", "Your choice is saved to your account"] });
      // the chart back to its height, behind the card (not spoken of)
      const bar = h.page.locator("main .prodrag").first();
      await h.page.evaluate(() => { const b = document.querySelector("main .prodrag"); if (b) b.scrollIntoView({ block: "center" }); });
      const b2 = await h.box(bar);
      if (b2) { await h.page.mouse.move(b2.x + b2.width / 2, b2.y + b2.height / 2); await h.page.mouse.down(); await h.page.mouse.move(b2.x + b2.width / 2, b2.y + b2.height / 2 - 120, { steps: 8 }); await h.page.mouse.up(); }
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "c2-indicators-sonar": {
    setup: async (h) => { await chartSetup(2)(h); await setBuildup(h, false); },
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
      await h.wait(900);
      await toPane(h, /^RSI/, 320, 1500);                 // the new panel shown, not just spoken of
      const p = await paneBox(h, /^RSI/);
      if (p) await h.moveTo(p.x + p.w * 0.6, p.y + p.h * 0.5, 1200);
      await h.part(1);
      await h.wait(1200);
      await h.scrollTo("main .pro", 1400);
      await setChip(h, /^\S*\s*RSI$/, false);
      await h.wait(800);
    },
    // 6 Dec 2026 (Angus: "you talk about Sonar and never actually show it"): the page scrolls down to the Sonar
    // strip itself, runs along its dots, shows Dot build-up switched on, then the volume underneath.
    sonar: async (h) => {
      await setChip(h, /Sonar\s*$/, true);
      await setChip(h, /Sonar markers/, true);
      await h.page.waitForSelector("main .prochart canvas").catch(() => {});
      await h.wait(800);
      await h.part(1);
      await toPane(h, /^Sonar/, 300, 1800);
      const p = await paneBox(h, /^Sonar/);
      if (p) await h.moveTo(p.x + p.w * 0.15, p.y + p.h * 0.45, 900);
      await h.part(2);
      if (p) await h.moveTo(p.x + p.w * 0.55, p.y + p.h * 0.5, 2200);
      if (p) await h.moveTo(p.x + p.w * 0.9, p.y + p.h * 0.45, 1800);
    },
    buildup: async (h) => {
      const more = h.page.locator("main .promorebtn").first();
      await h.scrollTo(more, 1400);
      if (await more.count() && (await more.getAttribute("aria-expanded")) !== "true") await h.press(more, false);
      await h.wait(500);
      const tog = h.page.locator("main .promore label.ptog").filter({ hasText: "Dot build-up" }).first();
      if (await tog.count()) { await h.spot(tog, 5); await h.glide(tog, 400); await h.part(1); await h.press(tog.locator("input"), false); await h.wait(600); await h.unspot(); }
      if (await more.count()) await h.press(more, false);
      await h.page.waitForSelector("main .prochart canvas").catch(() => {});
      await h.wait(900);
      await toPane(h, /^Sonar/, 300, 1800);
      const p = await paneBox(h, /^Sonar/);
      if (p) await h.moveTo(p.x + p.w * 0.6, p.y + p.h * 0.5, 1200);
      await h.part(2);
      if (p) await h.moveTo(p.x + p.w * 0.92, p.y + p.h * 0.5, 2000);
    },
    volume: async (h) => {
      await toPane(h, /^Volume/, 260, 1600);
      const p = await paneBox(h, /^Volume/);
      if (p) await h.moveTo(p.x + p.w * 0.3, p.y + p.h * 0.6, 900);
      await h.part(1);
      if (p) await h.moveTo(p.x + p.w * 0.85, p.y + p.h * 0.6, 2200);
    },
    markers: async (h) => {
      await h.scrollTo("main .prochart", 1800);
      const b = await proBox(h);
      if (b) await h.moveTo(b.x + b.width * 0.5, Math.min(b.y + 260, 700), 1000);
      await h.part(1);
      if (b) await h.moveTo(b.x + b.width * 0.85, Math.min(b.y + 300, 740), 1400);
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
      h.pts = await chartPts(h);
      const b = await proBox(h);
      if (h.pts) await dragPts(h, h.pts.trend[0], h.pts.trend[1], 2000);
      else if (b) await dragOn(h, b, 0.25, 0.18, 0.7, 0.42, 1800);
      await h.part(1);
      await h.wait(1000);
    },
    level: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Horizontal line"]').first();
      if (await t.count()) await h.press(t, false);
      const p = h.pts && h.pts.level;
      if (p) { await h.moveTo(p.x, p.y, 1000); await h.page.mouse.down(); await h.page.mouse.up(); await h.wait(600); }
      await h.part(1);
      if (p) await h.moveTo(p.x + 160, p.y + 40, 1400);
      await h.wait(800);
    },
    fib: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Fibonacci"]').first();
      if (await t.count()) await h.press(t, false);
      const m = h.pts && h.pts.move;
      if (m) await dragPts(h, m[0], m[1], 2200);
      await h.part(1);
      if (m) await h.moveTo((m[0].x + m[1].x) / 2 + 60, (m[0].y + m[1].y) / 2, 1600);
      await h.wait(1200);
    },
    measure: async (h) => {
      const t = h.page.locator('main .ang-lwc-drawbar button[aria-label^="Measure"]').first();
      if (await t.count()) await h.press(t, false);
      const m = h.pts && h.pts.move;
      await h.part(1);
      if (m) await dragPts(h, m[0], m[1], 2000);
      await h.wait(1600);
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
    shapes: async (h) => {
      const eye = h.page.locator('main .prochart button[title="Hide the drawings"]').first();
      if (await eye.count()) { await eye.click().catch(() => {}); await h.wait(400); }       // a clean chart for the shapes
      const d1 = h.page.locator('main .pro .chips[aria-label="Candle size"] button').filter({ hasText: /^1D$/i }).first();
      if (await d1.count() && (await d1.getAttribute("aria-pressed")) !== "true") { await d1.click().catch(() => {}); await h.page.waitForSelector("main .prochart canvas").catch(() => {}); await h.wait(1200); }
      await h.scrollTo("main .pro", 1400);
      await h.part(1);
      const c = await chip(h, /Chart shapes/);
      if (await c.count()) { await h.spot(c, 5); await h.glide(c, 500); await h.unspot(); }
      await setChip(h, /Chart shapes/, true);
      await h.page.waitForSelector("main .prochart canvas").catch(() => {});
      await h.wait(1500);
      const b = await proBox(h);
      await h.part(2);
      if (b) { await h.moveTo(b.x + b.width * 0.45, b.y + 220, 1600); await h.moveTo(b.x + b.width * 0.8, b.y + 240, 2000); }
      await h.wait(1500);
      await setChip(h, /Chart shapes/, false, false);
    },
    recap: async (h) => {
      await h.card({ kicker: "Charts", title: "The drawing tools",
        lines: ["Lines, levels, shapes, notes and the pen", "Fibonacci, measure, and long or short positions",
                "Saved to your account, on every candle size", "Hide them with the eye for a clean view",
                "Chart shapes: the patterns found and drawn for you"] });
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
    setup: chartSetup(2, true),            // Bitcoin: liquidation levels are for crypto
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
    // 6 Dec 2026 (Angus: "you talk about showing the ladder on the chart and never show it"): the ladder is set up
    // on Fibonacci levels of the last swing (the side the regime suggests), "Show on chart" ticked, and the chart
    // shown with its orders, stop and average price drawn across it.
    ladder: async (h) => {
      const sel = h.page.locator('main select[aria-label="Show a Set on the chart"]').first();
      if (await sel.count()) await sel.selectOption("").catch(() => {});
      const more = h.page.locator("main .promorebtn").first();
      if (await more.count() && (await more.getAttribute("aria-expanded")) === "true") await more.click().catch(() => {});
      const sum = h.page.locator("main details summary").filter({ hasText: "Ladder helper" }).first();
      if (await sum.count()) { await h.scrollTo(sum, 2000); await h.press(sum, false); await h.wait(1200); }
      await h.part(1);
      const lad = h.page.locator("main details.ladder").first();
      const side = lad.locator('.seg[aria-label="Side"]').first();
      if (await side.count()) { await h.spot(side, 5); await h.glide(side, 500); await h.unspot(); }
      const orders = lad.locator('input[type="number"]').first();
      if (await orders.count()) await h.glide(orders, 400);
      const fib = lad.locator('.seg[aria-label="Place the orders"] button').nth(1);
      if (await fib.count()) { await h.press(fib, false); await h.wait(700); }
      await h.part(2);
      const show = lad.locator("label.ptog").filter({ hasText: "Show on chart" }).locator("input").first();
      if (await show.count() && !(await show.isChecked())) { await h.glide(show, 400); await show.click().catch(() => {}); await h.wait(900); }
      // the whole price pane in view, with the plan's lines across it
      await h.scrollTo("main .prochart", 2000);
      await h.wait(800);
      const b = await proBox(h);
      if (b) {
        await h.moveTo(b.x + b.width * 0.86, Math.min(b.y + 200, 560), 1400);
        await h.moveTo(b.x + b.width * 0.86, Math.min(b.y + 360, 700), 2000);
      }
      await h.wait(1500);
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
  // ------------------------------------------------------------------------------------------ The markets series
  "t1-tides": {
    setup: async (h) => {
      await warm(h, ["tides"]);
      await h.page.waitForSelector("main .thero", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    tide: async (h) => {
      await h.spot("main .tbig", 8);
      await h.glide("main .tbig", 400);
      await h.part(1);
      await h.wait(1200);
      await h.part(2);
      const sub = h.page.locator("main .thero .tsub").first();
      await h.spot(sub, 6); await h.glide(sub, 400);
      await h.wait(800);
    },
    sea: async (h) => {
      const sub = h.page.locator("main .thero .tsub").nth(1);
      await h.spot(sub, 6); await h.glide(sub, 400);
      await h.wait(1400);
    },
    wind: async (h) => {
      await h.spot("main .thero .tchips", 6);
      const c = h.page.locator("main .thero .tchip");
      for (let i = 0; i < Math.min(2, await c.count()); i++) await h.glide(c.nth(i), 700);
      await h.wait(800);
      await h.unspot();
    },
    note: async (h) => {
      const n = h.page.locator("main .tnote").first();
      if (await n.count()) { await h.scrollTo(n, 1800); await h.spot(n, 6); await h.glide(n, 400); }
      await h.part(1);
      await h.moveTo(640, 430, 1500);
      await h.wait(1200);
      await h.unspot();
    },
    take: async (h) => {
      const t = h.page.locator("main .ttake").first();
      if (await t.count()) { await h.scrollTo(t, 1600); await h.spot(t, 6); await h.glide(t, 400); }   // nothing is posted
      await h.part(1);
      await h.wait(1200);
      await h.unspot();
    },
    recap: async (h) => {
      await h.scroll(0, 1600);
      await h.card({ kicker: "Tides", title: "The big picture",
        lines: ["The Tide: money moving towards risk, or away", "The sea: how rough the market is",
                "Headwind or tailwind, for crypto and equity longs", "Today's note: the facts behind it"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "t2-calendar-waves": {
    setup: async (h) => {
      await warm(h, ["tides"]);
      await h.page.waitForSelector("main .thero", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    calendar: async (h) => {
      const c = h.page.locator("main section.card").first();
      await h.scrollTo(c, 2000);
      await h.glide(c, 400);
      await h.part(1);
      await h.moveTo(400, 400, 1200);
      await h.moveTo(900, 400, 1500);
    },
    boxes: async (h) => {
      const b = h.page.locator("main .stbox");
      if (await b.count()) { await h.spot(b.nth(1), 6); await h.glide(b.nth(1), 500); }
      await h.part(1);
      const l = h.page.locator("main .stlink").nth(1);
      if (await l.count()) await h.glide(l, 500);
      if (await b.count() > 2) { await h.spot(b.nth(2), 6); await h.glide(b.nth(2), 500); }
      await h.wait(1200);
      await h.unspot();
    },
    waves: async (h) => {
      const w = h.page.locator("main section.card").nth(1);
      await h.scrollTo(w, 2400);
      await h.glide(w, 400);
      await h.part(1);
      await h.moveTo(500, 430, 1400);
      await h.part(2);
      await h.moveTo(900, 430, 1400);
    },
    // 6 Dec 2026 (Angus: the narration spoke of the 1- and 2-year view while the page had scrolled back up to
    // Storm warnings): only the waves card's own range buttons, with the card kept in view.
    range: async (h) => {
      const w = h.page.locator("main section.card").nth(1);
      await h.scrollTo(w, 1200);
      for (const r of ["6M", "1Y", "2Y"]) {
        const b = w.locator("button").filter({ hasText: new RegExp("^" + r + "$") }).first();
        if (await b.count()) { await h.glide(b, 400); await b.click({ noWaitAfter: true }).catch(() => {}); await h.wait(1400); }
      }
      await h.scrollTo(w, 900);
      await h.part(1);
      const bb = await h.box(w);
      if (bb) { await h.moveTo(bb.x + bb.width * 0.35, bb.y + bb.height * 0.5, 1500); await h.moveTo(bb.x + bb.width * 0.75, bb.y + bb.height * 0.5, 1800); }
      await h.wait(800);
    },
    recap: async (h) => {
      await h.card({ kicker: "Tides", title: "Storm warnings and the waves",
        lines: ["The macro calendar, three weeks ahead, in your time zone", "A link to every official schedule",
                "Each current's pull, and the Tide they make", "Past Fed, inflation and jobs days marked"] });
      await h.wait(2500);
      await h.uncard();
    },
  },
  "t3-currents": {
    setup: async (h) => {
      await warm(h, ["tides"]);
      await h.page.waitForSelector("main .thero", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    families: async (h) => {
      const c = h.page.locator("main section.card").nth(2);
      await h.scrollTo(c, 2600);
      const f = h.page.locator("main .tfam");
      for (let i = 0; i < 4; i++) {
        await h.part(i + 1);
        if (await f.count() > i) { await h.scrollTo(f.nth(i), 1400); await h.glide(f.nth(i), 300); }
      }
    },
    one: async (h) => {
      const f0 = h.page.locator("main .tfam").first();
      if (await f0.count()) await h.scrollTo(f0, 2000);
      const tc = h.page.locator("main .tc").first();
      if (await tc.count()) { await h.spot(tc, 6); await h.glide(tc, 400); await h.zoom(tc, 40, 1.8); }
      await h.part(1);
      await h.wait(1500);
      await h.unzoom();
      await h.unspot();
    },
    pull: async (h) => {
      const t = h.page.locator("main .tfam .rowtitle").first();
      if (await t.count()) { await h.spot(t, 6); await h.glide(t, 400); }
      await h.part(1);
      await h.wait(1500);
      await h.unspot();
    },
    recap: async (h) => {
      await h.card({ kicker: "Tides", title: "The currents",
        lines: ["Four families: money and rates, growth and credit, safe havens, rotation", "Each current's value, level and direction",
                "Its pull towards risk, or away", "Weighed together into the Tide"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "t4-market-sentiment": {
    setup: async (h) => {
      await warm(h, ["snapshot"]);
      await h.css(".gstart{display:none!important}");
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    open: async (h) => {
      const m = h.page.locator(".snapgrid .mood").first();
      if (await m.count()) { await h.scrollTo(".snapgrid", 1800); await h.spot(m, 6); await h.glide(m, 400); }
      await h.part(1);
      await h.unspot();
      if (await m.count()) { await h.press(m); }
      h.arrived();
    },
    story: async (h) => {
      const s = h.page.locator("main h2").nth(1);
      await h.scroll(160, 1400);
      if (await s.count()) await h.glide(s, 400);
      await h.wait(1200);
    },
    score: async (h) => {
      const dots = h.page.locator("main button.sdot");
      if (await dots.count()) { await h.scrollTo(dots.first(), 1600); await h.glide(dots.first(), 400); }
      await h.part(1);
      for (let i = 1; i < Math.min(5, await dots.count()); i++) await h.glide(dots.nth(i), 300);
      await h.part(2);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 200, 1600);
    },
    sides: async (h) => {
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 220, 1800);
      await h.moveTo(400, 420, 1000);
      await h.moveTo(900, 420, 1200);
    },
    sources: async (h) => {
      for (const t of ["Global liquidity", "Currency & yield", "Crypto-specific", "General News"]) {
        const x = h.page.locator("main h2").filter({ hasText: t }).first();
        if (await x.count()) { await h.scrollTo(x, 1600); await h.glide(x, 300); await h.wait(400); }
      }
    },
    switch: async (h) => {
      await h.scroll(0, 2400);
      const st = h.page.locator("main a, main button").filter({ hasText: /^Stock market$/ }).first();
      if (await st.count()) { await h.press(st); await h.settle(800); await h.scroll(240, 1800); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Market sentiment", title: "The news for a whole market",
        lines: ["The story of the day, and what it moved", "One score from the readings and the news",
                "Favourable and unfavourable, side by side", "Crypto and stocks, refreshed twice a day"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  // ---------------------------------------------------------------------------------------------- Canvas series
  "v1-canvas": {
    setup: async (h) => { await warm(h, ["canvas"]); await h.settle(1200); await h.page.evaluate(() => window.scrollTo(0, 0)); },
    parts: async (h) => {
      const chips = h.page.locator("main .chips").first();
      if (await chips.count()) await h.spot(chips, 6);
      const names = ["Signal Groups", "Signal Sets", "Radar Scan", "Funnels", "Soundings"];
      for (let i = 0; i < names.length; i++) {
        await h.part(i + 1);
        const b = h.page.locator("main .chips button").filter({ hasText: names[i] }).first();
        if (await b.count()) { await h.unspot(); await h.press(b, false); await h.settle(600); await h.moveTo(640, 420, 700); }
      }
    },
    pictures: async (h) => {
      const b = h.page.locator("main .chips button").filter({ hasText: "Signal Groups" }).first();
      if (await b.count()) { await h.press(b, false); await h.settle(1000); }
      const pic = h.page.locator("main .chip.card .cardpic").first();
      if (await pic.count()) { await h.scrollTo(pic, 1400); await h.spot(pic, 6); await h.glide(pic, 500); }
      await h.part(1);
      await h.unspot();
      const filt = h.page.locator("main .ctfilter").first();
      if (await filt.count()) { await h.spot(filt, 6); await h.glide(filt, 400); }
      await h.part(2);
      const f = h.page.locator("main .ctfilter .ctf").nth(1);
      if (await f.count()) { await h.press(f, false); await h.settle(800); await h.wait(900); await h.press(f, false); await h.settle(600); }
      await h.unspot();
    },
    provided: async (h) => {
      const b = h.page.locator("main .chips button").filter({ hasText: "Signal Sets" }).first();
      if (await b.count()) { await h.press(b, false); await h.settle(800); }
      const sel = h.page.locator("main select").first();
      if (await sel.count()) { await h.spot(sel, 5); await h.glide(sel, 400); }
      await h.part(1);
      if (await sel.count()) {
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /Pullback in an uptrend/.test(x.textContent)); return o ? o.value : null; });
        if (v) { await sel.selectOption(v); await h.settle(800); }
      }
      await h.unspot();
      await h.part(2);
      await h.scroll(300, 2000);
    },
    plans: async (h) => {
      await h.scroll(0, 1600);
      await h.moveTo(640, 360, 1000);
    },
    recap: async (h) => {
      await h.card({ kicker: "Canvas", title: "Your research workspace",
        lines: ["Signal Groups: several signals, one reading", "Signal Sets: a yes or no question", "Radar Scan: ask it of every asset",
                "Funnels: from hundreds to a handful", "Soundings: what came before past moves"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "v2-groups": {
    setup: async (h) => {
      await warm(h, ["canvas"]);
      const b = h.page.locator("main .chips button").filter({ hasText: "Signal Groups" }).first();
      if (await b.count()) await b.click().catch(() => {});
      await h.settle(1200);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    start: async (h) => {
      const sel = h.page.locator("main select").first();
      await h.part(1);
      if (await sel.count()) {
        await h.spot(sel, 5); await h.glide(sel, 400);
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /^Trend \(provided\)/.test(x.textContent.trim())); return o ? o.value : null; });
        if (v) { await sel.selectOption(v); await h.settle(800); }
        await h.unspot();
      }
    },
    signals: async (h) => {
      const fam = h.page.locator("main details.fam").first();
      if (await fam.count()) { await h.scrollTo(fam, 1600); await h.glide(fam, 400); }
      await h.part(1);
      const q = h.page.locator("main details.fam summary").first();
      if (await q.count()) await h.glide(q, 500);
      await h.part(2);
      const filt = h.page.locator("main .ctfilter").first();
      if (await filt.count()) {
        await h.spot(filt, 6); await h.glide(filt, 400);
        const f = filt.locator(".ctf").nth(2);
        if (await f.count()) { await h.press(f, false); await h.settle(700); await h.wait(800); await h.press(f, false); await h.settle(600); }
        await h.unspot();
      }
      const card = h.page.locator("main .chip.card").first();
      if (await card.count()) await h.glide(card, 600);
    },
    drag: async (h) => {
      const sel = h.page.locator("main select").first();
      if (await sel.count()) { const v = await sel.evaluate((n) => n.options[0].value); await sel.selectOption(v).catch(() => {}); await h.settle(600); }
      const plus = h.page.locator("main .chip.card button").filter({ hasText: /^\+$/ }).first();
      if (await plus.count()) { await h.press(plus, false); await h.wait(900); }
      const plus2 = h.page.locator("main .chip.card button").filter({ hasText: /^\+$/ }).nth(1);
      if (await plus2.count()) { await h.press(plus2, false); await h.wait(900); }
      await h.part(1);
      const mem = h.page.locator("main .drop .card").first();
      if (await mem.count()) { await h.spot(mem, 6); await h.glide(mem, 500); await h.wait(900); await h.unspot(); }
    },
    rules: async (h) => {
      const r = h.page.locator("main h3").filter({ hasText: "Rules" }).first();
      if (await r.count()) { await h.scrollTo(r, 1800); await h.glide(r, 400); }
      await h.part(1);
      const c = h.page.locator("main h3").filter({ hasText: "Confirmations" }).first();
      if (await c.count()) { await h.scrollTo(c, 1600); await h.glide(c, 400); }
    },
    checks: async (h) => {
      const c = h.page.locator("main h2").filter({ hasText: "Checks" }).first();
      if (await c.count()) { await h.scrollTo(c, 1800); await h.glide(c, 400); await h.wait(1200); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Canvas", title: "Signal Groups",
        lines: ["Signals sorted into families, with a timeframe each", "One reading, from −100 to +100",
                "Rules give it labels; confirmations and vetoes hold them back", "Checks catch what's missing before you save"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "v3-sets": {
    setup: async (h) => {
      await warm(h, ["canvas"]);
      const b = h.page.locator("main .chips button").filter({ hasText: "Signal Sets" }).first();
      if (await b.count()) await b.click().catch(() => {});
      await h.settle(1200);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    what: async (h) => {
      await h.moveTo(640, 300, 800);
      await h.part(2);
      await h.wait(600);
    },
    library: async (h) => {
      const sel = h.page.locator("main select").first();
      if (await sel.count()) { await h.spot(sel, 5); await h.glide(sel, 400); }
      await h.part(1);
      await h.part(2);
      if (await sel.count()) {
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /Pullback in an uptrend/.test(x.textContent)); return o ? o.value : null; });
        if (v) { await sel.selectOption(v); await h.settle(800); }
      }
      await h.unspot();
    },
    parts: async (h) => {
      const g = h.page.locator("main h3, main h2").filter({ hasText: "Groups and signals" }).first();
      if (await g.count()) { await h.scrollTo(g, 1800); await h.glide(g, 400); }
      await h.part(1);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 220, 1600);
    },
    decision: async (h) => {
      const d = h.page.locator("main h3").filter({ hasText: "Decision" }).first();
      if (await d.count()) { await h.scrollTo(d, 1800); await h.glide(d, 400); }
      await h.part(1);
      await h.moveTo(500, 420, 1000);
      await h.part(2);
      const then = h.page.locator("main button").filter({ hasText: /THEN|Then/ }).first();
      if (await then.count()) await h.glide(then, 500);
      await h.part(3);
      const none = h.page.locator("main .nonebox").first();
      const add = h.page.locator("main button").filter({ hasText: "NONE box" }).first();
      if (await none.count()) { await h.scrollTo(none, 1400); await h.spot(none, 6); await h.glide(none, 500); await h.wait(900); await h.unspot(); }
      else if (await add.count()) { await h.spot(add, 6); await h.glide(add, 500); await h.wait(900); await h.unspot(); }
    },
    returns: async (h) => {
      const r = h.page.locator("main h2").filter({ hasText: "What this Set returns" }).first();
      if (await r.count()) { await h.scrollTo(r, 2000); await h.glide(r, 400); }
    },
    recap: async (h) => {
      await h.card({ kicker: "Canvas", title: "Signal Sets",
        lines: ["One question: Yes, No or Unknown, with the reason", "A library of ready-made Sets for common setups",
                "All, any, or first this then that", "Ready to scan the market with"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "v4-radar": {
    setup: async (h) => {
      await warm(h, ["canvas"]);
      const b = h.page.locator("main .chips button").filter({ hasText: "Radar Scan" }).first();
      if (await b.count()) await b.click().catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    what: async (h) => {
      await h.moveTo(640, 280, 800);
      await h.part(1);
      await h.moveTo(800, 330, 900);
    },
    sets: async (h) => {
      const s = h.page.locator("main h2, main h3").filter({ hasText: "Saved Sets" }).first();
      if (await s.count()) { await h.scrollTo(s, 1600); await h.glide(s, 400); }
      await h.part(1);
      const look = h.page.locator("main .lib details.inside > summary").first();
      if (await look.count()) { await h.press(look, false); await h.wait(1800); await h.press(look, false); await h.wait(400); }
      await h.part(2);
      const plus = h.page.locator("main button").filter({ hasText: /^\+$/ }).first();
      if (await plus.count()) await h.glide(plus, 500);
    },
    scans: async (h) => {
      const r = h.page.locator("main h2, main h3").filter({ hasText: "Radar Scans" }).first();
      if (await r.count()) { await h.scrollTo(r, 2000); await h.glide(r, 400); }
      const mine = h.page.locator("main .scan:not(.provided)").first();
      const figs = mine.locator(".figs");
      if (await figs.count()) { await h.scrollTo(mine, 1400); await h.spot(figs, 6); await h.glide(figs.locator(".fig.y"), 500); await h.glide(figs.locator(".fig.u"), 600); }
      await h.part(1);
      if (await figs.count()) await h.glide(figs.locator(".rdots"), 700);
      await h.part(2);
      await h.unspot();
      const bell = mine.locator("button.bell");
      if (await bell.count()) { await h.spot(bell, 4); await h.glide(bell, 500); await h.wait(700); await h.unspot(); }
    },
    builtin: async (h) => {
      const f = h.page.locator("main details.sfold").first();
      if (await f.count()) { await h.scrollTo(f, 1600); await h.spot(f, 8); await h.glide(f.locator("summary"), 400); }
      await h.part(1);
      const bell = h.page.locator("main .scan.provided button.bell").first();
      if (await bell.count()) await h.glide(bell, 600);
      await h.wait(900);
      await h.unspot();
    },
    recap: async (h) => {
      await h.card({ kicker: "Canvas", title: "Radar Scan",
        lines: ["A Set asked of every asset you watch", "Now, at a past moment, or on a schedule",
                "Which assets said Yes, and why", "Alerts when an answer turns Yes"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "v5-funnels": {
    setup: async (h) => {
      await warm(h, ["canvas"]);
      const b = h.page.locator("main .chips button").filter({ hasText: "Funnels" }).first();
      if (await b.count()) await b.click().catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    what: async (h) => {
      await h.moveTo(640, 280, 800);
      await h.part(1);
      await h.moveTo(500, 330, 800);
      await h.part(2);
      await h.wait(800);
    },
    pick: async (h) => {
      const sel = h.page.locator("main select").first();
      if (await sel.count()) { await h.scrollTo(sel, 1400); await h.spot(sel, 5); await h.glide(sel, 400); }
      await h.part(1);
      if (await sel.count()) {
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /Trend funnel \(provided\)/.test(x.textContent)); return o ? o.value : null; });
        if (v) { await sel.selectOption(v); await h.settle(800); }
        await h.unspot();
      }
      const dir = h.page.locator("main").getByText("Direction", { exact: true }).first();
      if (await dir.count()) await h.glide(dir, 500);
    },
    stages: async (h) => {
      const st = h.page.locator("main h2, main h3").filter({ hasText: /^Stages$/ }).first();
      if (await st.count()) { await h.scrollTo(st, 2000); await h.glide(st, 400); }
      await h.part(1);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 220, 2200);
      await h.part(2);
      await h.scroll(y0 + 440, 2200);
      await h.part(3);
      // a provided funnel can't be changed: show the handles on the demo account's own copy
      const sel = h.page.locator("main select#fun-pick").first();
      if (await sel.count()) {
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => !/\(provided\)/.test(x.textContent)); return o ? o.value : null; });
        if (v) { await h.scroll(0, 1200); await sel.selectOption(v); await h.settle(1500); }
      }
      const grip = h.page.locator("main .stage .grip").first();
      if (await grip.count()) { await h.scrollTo(grip, 1400); await h.spot(grip, 4); await h.glide(grip, 600); await h.wait(900); await h.unspot(); }
    },
    rules: async (h) => {
      await h.scroll(0, 1600);
      const leave = h.page.locator("main").getByText("leaves a stage", { exact: false }).first();
      if (await leave.count()) { await h.scrollTo(leave, 1400); await h.spot(leave.locator("xpath=.."), 6); await h.glide(leave, 400); }
      await h.part(1);
      const al = h.page.locator("main .funbell").first();
      if (await al.count()) { await h.unspot(); await h.spot(al, 4); await h.glide(al, 400); }
      await h.wait(800);
      await h.unspot();
    },
    // 6 Dec 2026 (Angus: funnels are a core workbench tool, covered far too fast): the Dynamic funnel table, then
    // the Funnel view, a stage's charts with their green bands, and Candidates.
    where: async (h) => {
      await h.go("signals");
      h.arrived();
      const cr = h.page.locator('main a[role="tab"]').filter({ hasText: /^Crypto$/ }).first();
      if (await cr.count() && (await cr.getAttribute("aria-selected")) !== "true") { await h.press(cr); await h.settle(1200); }
      const dyn = h.page.locator("main button").filter({ hasText: "Dynamic funnel" }).first();
      if (await dyn.count()) { await h.press(dyn); await h.settle(1200); }
      const tbl = h.page.locator('main button[role="radio"]').filter({ hasText: /Table\s*$/ }).first();
      if (await tbl.count() && (await tbl.getAttribute("aria-checked")) !== "true") { await h.press(tbl); await h.settle(1000); }
      await h.part(1);
      await h.scroll(200, 1800);
      await h.moveTo(900, 520, 1600);
    },
    shape: async (h) => {
      await h.scroll(0, 1200);
      const fv = h.page.locator('main button[role="radio"]').filter({ hasText: /Funnel\s*$/ }).first();    // not "Dynamic funnel"
      if (await fv.count()) { await h.spot(fv, 5); await h.glide(fv, 400); await h.press(fv, false); await h.unspot(); }
      await h.page.waitForSelector("main .fsfunnel", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      const bands = h.page.locator("main .fsfunnel .fsband");
      const n = await bands.count();
      if (n) { await h.scrollTo("main .fsfunnel", 1400); await h.spot("main .fsfunnel", 8); }
      await h.part(1);
      if (n) await h.glide(bands.nth(0), 700);
      await h.part(2);
      for (let i = 1; i < n - 1; i++) await h.glide(bands.nth(i), 900);
      await h.part(3);
      if (n) await h.glide(bands.nth(n - 1), 800);
      await h.wait(1200);
      await h.unspot();
    },
    charts: async (h) => {
      const bands = h.page.locator("main .fsfunnel .fsband:not(.empty)");
      const n = await bands.count();
      if (n > 1) { await h.press(bands.nth(Math.min(2, n - 1)), false); }
      await h.page.waitForSelector("main .fscharts .fscandles, main .fscharts .fsstrip", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      const ch = h.page.locator("main .fscharts").first();
      if (await ch.count()) { await h.scrollTo(ch, 1600); await h.glide(ch.locator(".fstitle"), 500); }
      await h.part(1);
      const yes = h.page.locator("main .fscharts .fsyes").first();
      if (await yes.count()) await h.glide(yes, 900);
      await h.part(2);
      const strip = h.page.locator("main .fscharts .fsstrip");
      if (await strip.count()) await h.glide(strip.first(), 900);
      await h.part(3);
      if (await strip.count()) { await h.press(strip.first(), false); await h.wait(1500); await h.scrollTo(ch, 1400); }
      await h.wait(1500);
    },
    candidates: async (h) => {
      await h.go("snapshot");
      h.arrived();
      const f = h.page.locator("main section.card").filter({ has: h.page.locator(".ftiles") }).first();
      if (await f.count()) { await h.scrollTo(f, 2200); await h.spot(f, 6); await h.glide(f.locator(".ftile").first(), 500); }
      await h.part(1);
      await h.wait(1200);
      await h.part(2);
      await h.wait(1200);
      await h.unspot();
    },
    recap: async (h) => {
      await h.card({ kicker: "Canvas", title: "Funnels",
        lines: ["Stages from the longest timeframe to the hour", "Each stage one Set; add or remove stages",
                "Up to date by itself, with alerts", "Candidates: a match, not a recommendation"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  // 6 Dec 2026 (Angus: "you are trying to cover it like a race horse in about 45 seconds"): twice as long, and it
  // shows everything: the rise triangles, the rows of conditions under the chart (zoomed and dragged through time),
  // Falls, the plain summary, then the result cards and Open as Set.
  "v6-soundings": {
    setup: async (h) => {
      await warm(h, ["canvas"]);
      const b = h.page.locator("main .chips button").filter({ hasText: "Soundings" }).first();
      if (await b.count()) await b.click().catch(() => {});
      await h.settle(2000);
      // the chart opened on Bitcoin beforehand, so it is drawn and ready when the words reach it
      const c = h.page.locator("main .chips button").filter({ hasText: /Chart$/ }).first();
      if (await c.count()) { await c.click().catch(() => {}); await h.settle(1500); }
      const sel = h.page.locator("main .histbar select").first();
      if (await sel.count()) {
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /BTC · Bitcoin/.test(x.textContent)); return o ? o.value : null; });
        if (v) await sel.selectOption(v);
      }
      const rise = h.page.locator('main .histbar .seg[aria-label="Move"] button').first();
      if (await rise.count() && (await rise.getAttribute("aria-checked")) !== "true") await rise.click().catch(() => {});
      await h.page.waitForSelector("main .sndchart canvas", { timeout: 90000 }).catch(() => {});
      await h.settle(2500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    what: async (h) => {
      await h.spot("main .sndp > p.sub", 6);
      await h.moveTo(520, 280, 900);
      await h.part(1);
      await h.moveTo(820, 300, 1400);
      await h.part(2);
      await h.unspot();
    },
    how: async (h) => {
      const det = h.page.locator("main .sndp details.latdet summary").first();
      await h.moveTo(500, 330, 900);
      await h.part(1);
      await h.moveTo(760, 330, 1400);
      await h.part(2);
      if (await det.count()) { await h.glide(det, 500); }
      await h.wait(1200);
    },
    chart: async (h) => {
      const c = h.page.locator("main .chips button").filter({ hasText: /Chart$/ }).first();
      if (await c.count()) { await h.press(c, false); await h.settle(1500); }
      const sel = h.page.locator("main .histbar select").first();
      if (await sel.count()) {
        const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /BTC · Bitcoin/.test(x.textContent)); return o ? o.value : null; });
        await h.spot(sel, 5); await h.glide(sel, 500);
        if (v) { await sel.selectOption(v); }
        await h.unspot();
      }
      await h.page.waitForSelector("main .sndchart canvas", { timeout: 60000 }).catch(() => {});
      await h.settle(2000);
      await h.part(1);
      await h.scrollTo("main .sndchart", 2000);
      const b = await h.box("main .sndchart");
      if (b) await h.moveTo(b.x + b.width * 0.2, b.y + b.height * 0.25, 1200);
      await h.part(2);
      if (b) { await h.moveTo(b.x + b.width * 0.32, b.y + b.height * 0.28, 1400); await h.zoom({ x: b.x, y: b.y, width: b.width, height: b.height * 0.46 }, 30, 1.5); }
      await h.part(3);
      if (b) await h.moveTo(b.x + b.width * 0.55, b.y + b.height * 0.2, 1800);
      await h.part(4);
      await h.wait(1500);
      await h.unzoom();
    },
    rows: async (h) => {
      const b = await h.box("main .sndchart");
      if (b) {
        await h.scroll(await h.page.evaluate(() => document.querySelector("main .sndchart").getBoundingClientRect().top + window.scrollY + 200), 1800);
        const bb = await h.box("main .sndchart");
        await h.moveTo(bb.x + bb.width * 0.5, bb.y + bb.height * 0.62, 1200);
        await h.part(1);
        await h.moveTo(bb.x + bb.width * 0.52, bb.y + bb.height * 0.70, 1400);
        await h.part(2);
        await h.moveTo(bb.x + bb.width * 0.3, bb.y + bb.height * 0.555, 1200);
        await h.part(3);
        await h.moveTo(bb.x + 90, bb.y + bb.height * 0.66, 1200);
        await h.wait(1200);
        await h.moveTo(bb.x + bb.width * 0.47, bb.y + bb.height * 0.66, 1400);
      }
    },
    scroll: async (h) => {
      const bb = await h.box("main .sndchart");
      if (bb) {
        const cx = bb.x + bb.width * 0.5, cy = bb.y + bb.height * 0.3;
        await h.moveTo(cx, cy, 900);
        for (let i = 0; i < 6; i++) { await h.page.mouse.wheel(0, -120); await h.wait(260); }
        await h.part(1);
        await h.page.mouse.down();
        await h.moveTo(cx + 380, cy, 2600);
        await h.page.mouse.up();
        await h.wait(800);
        await h.part(2);
        await h.page.mouse.down();
        await h.moveTo(cx - 420, cy, 3200);
        await h.page.mouse.up();
        await h.moveTo(bb.x + bb.width * 0.5, bb.y + bb.height * 0.68, 1400);
        await h.part(3);
        await h.moveTo(bb.x + bb.width * 0.75, bb.y + bb.height * 0.72, 1800);
        await h.wait(800);
        // back to the whole period: double-click the time axis
        await h.page.mouse.dblclick(bb.x + bb.width * 0.5, bb.y + bb.height - 12).catch(() => {});
        await h.wait(800);
      }
    },
    falls: async (h) => {
      await h.scrollTo("main .histbar", 1600);
      const f = h.page.locator('main .histbar .seg[aria-label="Move"] button').nth(1);
      if (await f.count()) { await h.spot(f, 5); await h.glide(f, 400); await h.press(f, false); await h.unspot(); }
      await h.page.waitForSelector("main .sndchart canvas", { timeout: 60000 }).catch(() => {});
      await h.settle(1800);
      await h.scrollTo("main .sndchart", 1800);
      const bb = await h.box("main .sndchart");
      await h.part(1);
      if (bb) await h.moveTo(bb.x + bb.width * 0.4, bb.y + bb.height * 0.25, 1600);
      await h.part(2);
      if (bb) { await h.scroll(await h.page.evaluate(() => document.querySelector("main .sndchart").getBoundingClientRect().top + window.scrollY + 200), 1600); }
      const b2 = await h.box("main .sndchart");
      if (b2) await h.moveTo(b2.x + b2.width * 0.6, b2.y + b2.height * 0.68, 1600);
      await h.wait(1200);
    },
    summary: async (h) => {
      const list = h.page.locator("main .sndchart").locator("xpath=following-sibling::*").filter({ hasText: /this period/ }).first();
      const target = (await list.count()) ? list : h.page.locator("main .sndp ul").first();
      if (await target.count()) { await h.scrollTo(target, 2000); await h.spot(target, 6); await h.glide(target, 400); }
      await h.part(1);
      await h.wait(800);
      await h.part(2);
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 240, 2600);
      await h.wait(1200);
      await h.unspot();
    },
    results: async (h) => {
      await h.scroll(0, 1800);
      const tab = h.page.locator("main .chips button").filter({ hasText: /Before rises$/ }).first();
      if (await tab.count()) { await h.press(tab, false); await h.settle(1500); }
      const card = h.page.locator("main .sndgroup .sndcard").first();
      if (await card.count()) { await h.scrollTo(card, 1800); await h.spot(card, 6); await h.glide(card, 400); }
      await h.part(1);
      const lines = card.locator(".m");
      if (await lines.count() > 1) { await h.glide(lines.nth(0), 600); await h.wait(600); await h.glide(lines.nth(1), 600); }
      await h.unspot();
      await h.part(2);
      const set = card.locator("button").filter({ hasText: /Open as Set/ }).first();
      if (await set.count()) { await h.spot(set, 5); await h.glide(set, 500); await h.wait(1500); await h.unspot(); }   // pointed at only
      const y0 = await h.page.evaluate(() => window.scrollY);
      await h.scroll(y0 + 320, 2600);
    },
    recap: async (h) => {
      await h.card({ kicker: "Canvas", title: "Soundings",
        lines: ["Starts from past rises and falls, and what came before", "Green or red dots: a move followed; grey: it didn't",
                "Zoom and drag the chart to move through time", "Must hold on later years the search never saw",
                "Open as Set: into a funnel, Radar or alerts"] });
      await h.part(1);
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },
  // ----------------------------------------------------------------------------------------- Around the app
  "u1-social": {
    setup: async (h) => { await warm(h, ["snapshot"]); await h.css(".gstart{display:none!important}"); await h.page.evaluate(() => window.scrollTo(0, 0)); },
    open: async (h) => {
      await h.spot(panelBtn(h, 0), 5);
      await h.glide(panelBtn(h, 0), 400);
      await h.unspot();
      await h.press(panelBtn(h, 0));
      await h.page.waitForSelector(".sidepanel.open", { timeout: 20000 }).catch(() => {});
      await h.part(1);
      const pin = h.page.locator(".sidepanel.open button[aria-pressed]").first();
      if (await pin.count()) await h.glide(pin, 500);
    },
    comments: async (h) => {
      await h.page.waitForSelector(".sidepanel.open .comments", { timeout: 20000 }).catch(() => {});
      await h.glide(".sidepanel.open .comments li:nth-child(1)", 400);
      await h.part(1);
      const seg = h.page.locator(".sidepanel.open .comments").locator("xpath=..").locator("button").filter({ hasText: /Everything|All|Yours|Following/ }).first();
      if (await seg.count()) await h.glide(seg, 400);
      await h.part(2);
      await h.glide(".sidepanel.open .comments li:nth-child(2)", 400);
    },
    vote: async (h) => {
      const up = h.page.locator(".sidepanel.open .comments li:nth-child(1) button").first();
      if (await up.count()) await h.glide(up, 500);
      await h.part(1);
      await h.glide(".sidepanel.open .comments li:nth-child(3)", 500);
    },
    chat: async (h) => {
      const c = h.page.locator(".sidepanel.open .social [role=tab]").filter({ hasText: "Chat" }).first();
      if (await c.count()) { await h.press(c, false); await h.settle(800); }
      await h.part(1);
      await h.moveTo(1050, 400, 1000);
      const cm = h.page.locator(".sidepanel.open .social [role=tab]").filter({ hasText: "Comments" }).first();
      await h.wait(1200);
      if (await cm.count()) await cm.click().catch(() => {});
    },
    recap: async (h) => {
      await h.card({ kicker: "Social", title: "The community alongside",
        lines: ["Comments on every reading, with what price did since", "Thumbs up or down, and members' reputations",
                "A live chat, and communities to join or start", "Beside any page, pinned or sliding over"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
      await h.press(panelBtn(h, 0), false).catch(() => {});
    },
  },
  "u2-navigator": {
    setup: async (h) => { await warm(h, ["tides"]); await h.page.evaluate(() => window.scrollTo(0, 0)); },
    open: async (h) => {
      await h.spot(panelBtn(h, 1), 5);
      await h.glide(panelBtn(h, 1), 400);
      await h.unspot();
      await h.press(panelBtn(h, 1));
      await h.page.waitForSelector(".sidepanel.open .navform textarea", { timeout: 15000 }).catch(() => {});
      await h.part(1);
      await h.moveTo(1050, 300, 900);
    },
    ask: async (h) => {
      await h.part(1);
      await h.type(".sidepanel.open .navform textarea", "Why is the Tide going out?");
      await h.page.locator(".sidepanel.open .navform textarea").press("Enter");
    },
    answer: async (h) => {
      await h.page.waitForFunction(() => {
        const m = [...document.querySelectorAll(".sidepanel.open .navmsg.assistant")].pop();
        return m && !m.classList.contains("m") && !document.querySelector(".sidepanel.open .navmsg.assistant.m");
      }, null, { timeout: 40000 }).catch(() => {});
      await h.page.evaluate(() => { const b = document.querySelector(".sidepanel.open .navbody"); if (b) b.scrollTo({ top: 0 }); });
      await h.glide(".sidepanel.open .navmsg.assistant", 600);
      for (let i = 0; i < 6; i++) {
        await h.page.evaluate(() => { const b = document.querySelector(".sidepanel.open .navbody"); if (b) b.scrollBy({ top: 140, behavior: "smooth" }); });
        await h.wait(1100);
      }
    },
    where: async (h) => {
      await h.press(panelBtn(h, 1), false);
      await h.wait(500);
      await h.part(1);
      await h.spot("header .search", 4);
      await h.type("#mn-search", "Solana staking");
      await h.wait(1200);
      const ask = h.page.locator("header .search a.srow").filter({ hasText: "Ask the AI Navigator" }).first();
      if (await ask.count()) await h.glide(ask, 600);
      await h.wait(1200);
      await h.page.locator("#mn-search").fill("").catch(() => {});
      await h.page.keyboard.press("Escape").catch(() => {});
      await h.unspot();
    },
    recap: async (h) => {
      await h.card({ kicker: "AI Navigator", title: "Ask about anything you see",
        lines: ["The app, a reading, an asset or an idea", "Answers from the app's own readings first",
                "Says which reading each point rests on", "From any page, or straight from search"] });
      await h.part(2);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "u3-settings": {
    setup: async (h) => { await warm(h, ["snapshot"]); await h.page.evaluate(() => window.scrollTo(0, 0)); },
    open: async (h) => {
      const gear = h.page.locator('header a[href="#settings"]').first();
      if (await gear.count()) { await h.spot(gear, 5); await h.glide(gear, 400); await h.unspot(); await h.press(gear); }
      else { await h.page.evaluate(() => { location.hash = "#settings"; }); await h.settle(800); }
      await h.part(1);
      await h.glide("main nav a", 400);
    },
    display: async (h) => { const a = h.page.locator("main nav a").filter({ hasText: "Display" }).first(); if (await a.count()) { await h.press(a, false); await h.settle(600); await h.moveTo(700, 360, 800); await h.scroll(200, 1600); } },
    markets: async (h) => { await h.scroll(0, 1000); const a = h.page.locator("main nav a").filter({ hasText: "Markets & watchlists" }).first(); if (await a.count()) { await h.press(a, false); await h.settle(600); await h.moveTo(700, 360, 800); await h.scroll(200, 1600); } },
    alerts: async (h) => { await h.scroll(0, 1000); const a = h.page.locator("main nav a").filter({ hasText: "Alerts & email" }).first(); if (await a.count()) { await h.press(a, false); await h.settle(600); } await h.part(1); await h.scroll(260, 1800); },
    logbook: async (h) => { await h.scroll(0, 1000); const a = h.page.locator("main nav a").filter({ hasText: "Logbook" }).first(); if (await a.count()) { await h.press(a, false); await h.settle(600); await h.moveTo(700, 360, 800); } },
    rest: async (h) => {
      await h.scroll(0, 1000);
      for (const w of ["AI", "Chat & communities", "Canvas", "Ripples"]) {
        const a = h.page.locator("main nav a").filter({ hasText: new RegExp("^" + w.replace("&", "&") + "$") }).first();
        if (await a.count()) { await h.press(a, false); await h.wait(900); }
      }
    },
    recap: async (h) => {
      await h.card({ kicker: "Settings", title: "Make it yours",
        lines: ["Day or night, and the app's language", "Your markets and what your tables show",
                "Which alerts, and how they reach you", "Your Passage Plan, and how you hear it"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },

  // ------------------------------------------------------------------------------------------ Worked examples
  // x1 (10 Dec 2026, Angus: examples that start from the trader's question, then build it as a Set, test it, put it
  // on Radar and in a funnel, slowly, telling them what you'll tell them, telling them, then what you told them).
  // The Set is built for real on screen; its study was worked out beforehand from an identical Set (a study belongs
  // to what a Set checks, not its name), so What followed is already there when it's saved.
  "n1-george": {
    setup: async (h) => {
      await warm(h, ["trade"]);
      await h.page.waitForSelector("main .trhero", { timeout: 90000 }).catch(() => {});
      await h.page.waitForSelector("main .tropp", { timeout: 60000 }).catch(() => {});
      await h.settle(1500);
      await h.page.evaluate(() => window.scrollTo(0, 0));
    },
    hero: async (h) => {
      await h.spot("main .trhero", 8);
      await h.glide("main .trhero h1", 500);
      await h.part(1);
      await h.glide("main .trhero p", 900);
      await h.part(2);
      await h.glide("main .trhero .lbl", 500);
      await h.unspot();
    },
    markets: async (h) => {
      await h.spot("main .trmarkets", 6);
      const c = h.page.locator("main .trchip");
      for (let i = 0; i < Math.min(4, await c.count()); i++) await h.glide(c.nth(i), 600);
      await h.part(1);
      await h.wait(800);
      await h.part(2);
      await h.unspot();
      const storm = h.page.locator("main .trstorm").first();
      if (await storm.count()) { await h.spot(storm, 6); await h.glide(storm, 500); }
      await h.wait(1200);
      await h.unspot();
    },
    list: async (h) => {
      const list = h.page.locator("main .trlist").first();
      await h.scrollTo(list, 1500);
      await h.spot(list, 6);
      await h.part(1);
      const ready = h.page.locator("main .tropp:not(.almost)").first();
      if (await ready.count()) await h.glide(ready, 600);
      await h.part(2);
      const almost = h.page.locator("main .tropp.almost").first();
      if (await almost.count()) { await h.scrollTo(almost, 1200); await h.glide(almost, 600); }
      await h.part(3);
      const lean = h.page.locator("main .tropp .trlean").first();
      if (await lean.count()) await h.glide(lean, 600);
      await h.unspot();
    },
    why: async (h) => {
      const first = h.page.locator("main .tropp").first();
      await h.scrollTo(first, 1200);
      await h.press(first, false);
      await h.settle(800);
      const d = h.page.locator("main .trdetail").first();
      await h.scrollTo(d, 1400);
      await h.spot(d.locator("p.lbl").first(), 6);
      await h.part(1);
      const ctx = d.locator(".trctx").first();
      if (await ctx.count()) { await h.spot(ctx, 6); await h.glide(ctx, 900); }
      await h.wait(800);
      await h.unspot();
    },
    levels: async (h) => {
      const lad = h.page.locator("main .trladder").first();
      if (await lad.count()) { await h.scrollTo(lad, 1400); await h.spot(lad, 6); await h.glide(lad, 700); }
      await h.part(1);
      await h.wait(600);
      await h.part(2);
      const lv = h.page.locator("main .trlv").first();
      if (await lv.count()) { await h.spot(lv, 6); await h.glide(lv, 900); }
      await h.wait(800);
      await h.unspot();
    },
    chart: async (h) => {
      const b = h.page.locator("main .trdetail a.btn").first();
      if (await b.count()) { await h.scrollTo(b, 1200); await h.spot(b, 4); await h.glide(b, 600); }   // not opened
      await h.part(1);
      await h.wait(1200);
      await h.unspot();
    },
    recap: async (h) => {
      await h.scroll(0, 1600);
      await h.card({ kicker: "George", title: "Your autopilot",
        lines: ["Reads every market every 4 hours", "Runs the funnels that suit each market",
                "Ready now, and almost ready, long and short", "Why, what else agrees, and the levels to watch"] });
      await h.part(1);
      await h.wait(1500);
      await h.uncard();
    },
  },
  "x1-trend-worth-riding": {
    setup: async (h) => {
      const page = h.page;
      // Tidy earlier takes: the example's scans and Sets, and any unsaved funnel change.
      await warm(h, ["lattice/prism"]);
      for (let i = 0; i < 4; i++) {
        const c = page.locator("main .scan:not(.provided)").filter({ hasText: X1 });
        if (!(await c.count())) break;
        await c.first().locator('button[title="Delete this scan"]').first().click().catch(() => {}); await h.wait(700);
        await page.locator("main .scan:not(.provided)").filter({ hasText: X1 }).first().locator("button.del.arm").first().click().catch(() => {});
        await h.settle(3500); await warm(h, ["lattice/prism"]);
      }
      await warm(h, ["lattice/sets"]);
      for (let i = 0; i < 4; i++) {
        const v = await page.locator("#lat-start-set option").filter({ hasText: X1 }).first().getAttribute("value").catch(() => null);
        if (!v) break;
        await page.selectOption("#lat-start-set", v); await h.settle(2500);
        await page.locator('button[aria-label="Delete this Set"]').first().click().catch(() => {}); await h.wait(1500);
        await page.locator("button.danger-btn").first().click().catch(() => {}); await h.settle(3000);
        await page.reload({ waitUntil: "domcontentloaded" }); await page.waitForSelector("header.top", { timeout: 120000 }); await warm(h, ["lattice/sets"]);
      }
      await warm(h, ["lattice/funnels"]);
      const undo = page.locator('main button[aria-label="Discard changes"]').first();
      if (await undo.count() && await undo.isEnabled()) { await undo.click().catch(() => {}); await h.settle(1500); }
      await warm(h, ["snapshot"]);
      await page.evaluate(() => window.scrollTo(0, 0));
    },
    question: async (h) => {
      await h.card({ kicker: "Worked example", title: "Is this trend worth riding?",
        lines: ["A question traders ask every day"] });
      await h.part(3);
      await h.wait(800);
      await h.uncard();
    },
    plan: async (h) => {
      await h.card({ kicker: "In this video", title: "From a question to an alert",
        lines: ["1 · Build the question as a Signal Set", "2 · Test it on years of past prices", "3 · Put it on Radar, on your Watchlist",
                "4 · Use it in a funnel, down to the hour"] });
      await h.part(5);
      await h.wait(900);
      await h.uncard();
    },
    idea: async (h) => {
      await h.card({ kicker: "The idea", title: "A trend worth riding",
        lines: ["The daily trend is up", "The weekly trend agrees", "Money is flowing in", "…and it isn't stretched too far"] });
      await h.part(5);
      await h.wait(900);
      await h.uncard();
    },
    newset: async (h) => {
      await h.go("canvas");
      h.arrived();
      const b = h.page.locator("main .chips button").filter({ hasText: "Signal Sets" }).first();
      if (await b.count()) { await h.press(b, false); await h.settle(1200); }
      await h.part(1);
      const sel = h.page.locator("#lat-start-set");
      await h.spot(sel, 5); await h.glide(sel, 500);
      await sel.selectOption("new"); await h.settle(2000);
      await h.unspot();
      await h.part(2);
      const nm = h.page.locator(".lat input[aria-label='Set name']").first();
      await h.scrollTo(nm, 1200);
      await nm.fill("");
      await h.type(nm, X1);
      await nm.press("Tab"); await h.settle(1000);
    },
    parts: async (h) => {
      const lib = h.page.locator(".lat .lib").first();
      await h.scrollTo(lib, 1400);
      const prov = h.page.locator(".lat .lib details.prov > summary").first();
      if (await prov.count()) { await h.spot(prov, 5); await h.glide(prov, 400); }
      await h.part(1);
      const open = await h.page.locator(".lat .lib details.prov").first().evaluate((d) => d.open).catch(() => true);
      if (!open && await prov.count()) { await h.press(prov, false); await h.settle(800); }
      await h.unspot();
      const add = async (g, k) => {
        const b = h.page.locator(`.lat button[aria-label="Add ${g} to the Set"]`).first();
        await h.part(k);
        const chip = b.locator("xpath=..");
        if (await chip.count()) { await h.scrollTo(lib, 600); await h.spot(chip, 5); await h.glide(chip, 600); }
        await h.press(b, false); await h.settle(2200); await h.unspot();
      };
      await add("Trend", 2);
      await add("Trend (weekly)", 3);
      await add("Flow", 4);
      await add("Stretch", 5);
      const drop = h.page.locator(".lat .drop").first();
      if (await drop.count()) { await h.scrollTo(drop, 1600); await h.spot(drop, 6); await h.wait(1500); await h.unspot(); }
    },
    lines: async (h) => {
      const dec = h.page.locator(".lat h3").filter({ hasText: "Decision" }).first();
      await h.scrollTo(dec, 1800); await h.glide(dec, 400);
      await h.part(1);
      const pick = async (row, re, value) => {
        const sel = row.locator("select[aria-label='Reading']");
        const v = await sel.evaluate((s, src) => { const o = [...s.options].find((x) => new RegExp(src, "i").test(x.textContent)); return o ? o.value : null; }, re);
        await h.glide(sel, 500);
        if (v) { await sel.selectOption(v); await h.settle(1400); }
        const val = row.locator("select[aria-label='Value']");
        if (await val.count()) {
          const w = await val.evaluate((s, src) => { const o = [...s.options].find((x) => new RegExp(src, "i").test(x.textContent)); return o ? o.value : null; }, value);
          await h.glide(val, 500);
          if (w) { await val.selectOption(w); await h.settle(1400); }
        }
      };
      const line = async (re, value, k) => {
        await h.part(k);
        const add = h.page.locator(".lat button").filter({ hasText: /^\+ Line$/ }).first();
        await h.press(add, false); await h.settle(1500);
        const rows = h.page.locator(".lat .rule:not(.nonebox .rule)");
        const row = rows.nth((await rows.count()) - 1);
        await h.spot(row, 5);
        await pick(row, re, value);
        await h.wait(600); await h.unspot();
      };
      await line("^Trend(?!.*weekly).*label", "Bullish", 2);
      await line("Trend \\(weekly\\).*label", "Bullish", 3);
      await line("^Flow.*label", "Buying", 4);
    },
    none: async (h) => {
      const add = h.page.locator(".lat button").filter({ hasText: "+ NONE box" }).first();
      await h.glide(add, 400);
      await h.part(1);
      await h.press(add, false); await h.settle(1800);
      const nb = h.page.locator(".lat .nonebox").first();
      await h.scrollTo(nb, 1200); await h.spot(nb, 6);
      const row = nb.locator(".rule").first();
      const sel = row.locator("select[aria-label='Reading']");
      const v = await sel.evaluate((s) => { const o = [...s.options].find((x) => /^Stretch.*label/i.test(x.textContent)); return o ? o.value : null; });
      await h.glide(sel, 500);
      if (v) { await sel.selectOption(v); await h.settle(1400); }
      const val = row.locator("select[aria-label='Value']");
      if (await val.count()) {
        const w = await val.evaluate((s) => { const o = [...s.options].find((x) => /Stretched up/i.test(x.textContent)); return o ? o.value : null; });
        await h.glide(val, 500);
        if (w) { await val.selectOption(w); await h.settle(1400); }
      }
      await h.part(2);
      await h.unspot();
    },
    save: async (h) => {
      const how = h.page.locator(".lat summary").filter({ hasText: /How the answer is decided/ }).first();
      if (await how.count()) { await h.scrollTo(how, 1200); await h.glide(how, 400); }
      await h.part(1);
      const save = h.page.locator("button").filter({ hasText: "Save as a new Set" }).first();
      await h.scrollTo(save, 1600);
      await h.press(save, false); await h.settle(5000);
      await h.part(2);
    },
    test: async (h) => {
      const st = h.page.locator("main section.card").filter({ hasText: "What followed" }).first();
      await h.page.waitForSelector("main details.latdet", { timeout: 60000 }).catch(() => {});
      await h.settle(1000);
      if (await st.count()) { await h.scrollTo(st, 2000); await h.spot(st.locator("summary").first(), 6); await h.glide(st.locator("summary").first(), 500); }
      await h.part(1);
      await h.unspot();
      const lines = st.locator("ul li");
      if (await lines.count()) { await h.spot(lines.first(), 4); await h.glide(lines.first(), 600); }
      await h.part(2);
      await h.unspot();
      const parts = st.locator(".rowtitle").filter({ hasText: "Coins and equities" }).first();
      if (await parts.count()) { await h.scrollTo(parts, 1400); await h.glide(parts, 500); }
      await h.part(3);
      const per = st.locator(".rowtitle").filter({ hasText: "By period" }).first();
      if (await per.count()) { await h.scrollTo(per, 1400); await h.spot(per.locator("xpath=following-sibling::*[1]"), 6); await h.glide(per, 500); }
      await h.part(4);
      await h.unspot();
      await h.part(5);
    },
    radar: async (h) => {
      await h.scroll(0, 1400);
      const b = h.page.locator("main .chips button").filter({ hasText: "Radar Scan" }).first();
      await h.press(b, false); await h.settle(2000);
      h.arrived();
      await h.part(1);
      const chip = h.page.locator(".lat.prism .lib .chip").filter({ hasText: X1 }).first();
      if (await chip.count()) {
        await h.scrollTo(chip, 1400); await h.spot(chip, 5);
        await h.part(2);
        const plus = chip.locator("button.sq, button").filter({ hasText: /^\+$/ }).filter({ visible: true }).first();
        await h.press(plus, false); await h.settle(6000); await h.unspot();
      }
      const card = h.page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: X1 }).first();
      if (await card.count()) { await h.scrollTo(card, 1600); await h.spot(card, 6); }
      await h.part(3);
      await h.unspot();
      const bell = card.locator("button.bell");
      if (await bell.count()) { await h.spot(bell, 4); await h.glide(bell, 500); }
      await h.part(4);
      await h.unspot();
    },
    history: async (h) => {
      const card = h.page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: X1 }).first();
      const hb = card.locator("button.hist").first();
      if (await hb.count()) { await h.spot(hb, 4); await h.press(hb, false); await h.unspot(); }
      await h.part(1);
      await h.page.waitForSelector("main .histchart .ang-lwc", { timeout: 240000 }).catch(() => {});
      await h.settle(2500);
      // The bands must show (10 Dec 2026: two takes showed SUI with no Yes while the other assets were still being
      // worked out). Wait for a top asset with Yes days; if none comes, try each asset in turn, then the 3 years.
      const yesOnTop = async () => {
        const t = await h.page.locator("main section.vhist").first().innerText().catch(() => "");
        const m = t.match(/Yes (\d+) times/); return m ? Number(m[1]) : 0;
      };
      for (let i = 0; i < 30 && !(await yesOnTop()); i++) await h.wait(2000);
      for (const span of ["", "3Y"]) {
        if (await yesOnTop()) break;
        if (span) { await h.page.locator("main section.vhist button").filter({ hasText: span }).first().click().catch(() => {}); await h.settle(4000); }
        const sel = h.page.locator("main section.vhist select").first();
        const keys = await sel.locator("option").evaluateAll((os) => os.map((o) => o.value)).catch(() => []);
        for (const k of keys.slice(0, 46)) {
          if (await yesOnTop()) break;
          await sel.selectOption(k).catch(() => {}); await h.settle(2500);
        }
      }
      const ch = h.page.locator("main section.vhist").first();
      if (await ch.count()) { await h.scrollTo(ch, 1800); }
      await h.part(2);
      const chart = h.page.locator("main .histchart").first();
      if (await chart.count()) { const b = await chart.boundingBox(); if (b) { await h.moveTo(b.x + b.width * 0.3, b.y + b.height * 0.35, 1400); await h.moveTo(b.x + b.width * 0.75, b.y + b.height * 0.35, 2400); } }
      await h.part(3);
      await h.part(4);
    },
    funnel: async (h) => {
      await h.scroll(0, 1400);
      const b = h.page.locator("main .chips button").filter({ hasText: "Funnels" }).first();
      await h.press(b, false); await h.settle(2000);
      h.arrived();
      const sel = h.page.locator("main select#fun-pick").first();
      const v = await sel.evaluate((n) => { const o = [...n.options].find((x) => /\(yours\)/.test(x.textContent) && /trend/i.test(x.textContent)); return o ? o.value : null; }).catch(() => null);
      if (v) { await h.glide(sel, 400); await sel.selectOption(v); await h.settle(2500); }
      await h.part(1);
      const stage = h.page.locator(".lat.fun .stage").first();
      await h.scrollTo(stage, 1600);
      await h.spot(stage, 6);
      await h.part(2);
      await h.press(stage.locator(".num").first(), false); await h.settle(800);
      await h.unspot();
      const use = h.page.locator(`.lat.fun button[aria-label="Use ${X1} in stage 1"]`).first();
      if (await use.count()) {
        const chip = use.locator("xpath=..");
        await h.scrollTo(chip, 1400); await h.spot(chip, 5);
        await h.part(3);
        await h.press(use, false); await h.settle(3000); await h.unspot();
      } else await h.part(3);
      await h.scrollTo(stage, 1400); await h.spot(h.page.locator(".lat.fun .stage").first(), 6);
      await h.part(4);
      await h.unspot();
      const save = h.page.locator("main button").filter({ hasText: "Save and activate" }).first();
      if (await save.count()) { await h.scroll(0, 1400); await h.spot(save, 5); await h.glide(save, 500); }
      await h.part(5);
      await h.unspot();
      const undo = h.page.locator('main button[aria-label="Discard changes"]').first();   // the film never changes the demo funnel
      if (await undo.count() && await undo.isEnabled()) { await undo.click().catch(() => {}); await h.settle(1500); }
    },
    recap: async (h) => {
      await h.card({ kicker: "In short", title: "Is this trend worth riding?",
        lines: ["One question, built as a Set: trend, weekly trend, money in, not stretched", "Tested on ten years of prices: a filter, not an entry signal",
                "On Radar: your Watchlist checked every day, with alerts", "In a funnel: the entry timed on shorter charts"] });
      await h.part(4);
      await h.wait(900);
      await h.uncard();
      await h.card({ kicker: "Your turn", title: "Try a variation",
        lines: ["Swap the weekly trend for the 12-hour", "Put Flow in the NONE box: Selling", "Then compare what followed"] });
      await h.part(5);
      await h.wait(1200);
      await h.uncard();
    },
  },
};
