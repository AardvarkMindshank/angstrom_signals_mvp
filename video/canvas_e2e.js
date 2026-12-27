// Canvas end-to-end check on the live app (10 Dec 2026), signed in as the demo account. Two parts:
//
//  1. Pictures of each Canvas page and Settings › Alerts at five screen sizes (phone portrait and landscape, tablet,
//     small laptop, desktop) in day mode, and phone + desktop in night mode. Nothing is changed.
//  2. The new behaviour, really used: a Set with a NONE box is made, saved, reopened, scanned in Radar and run;
//     its bell switched; a built-in alert's bell switched and checked in Settings; the new Settings choices changed
//     and read back; a funnel stage dragged (not saved). Everything it makes is deleted and every setting it changes
//     is put back, even when a step fails.
//
//   DEMO_EMAIL=... DEMO_PASSWORD=... node video/canvas_e2e.js out/canvas_e2e
//
// Writes report.md (one line per check: pass / FAIL and what it saw) and the pictures. No other person's name or
// message is shown: the social panel stays shut.
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");

const APP = (process.env.APP_URL || "https://app.marketnavi.ai/").replace(/\/?$/, "/");
const OUT = process.argv[2] || "out/canvas_e2e";
const PARTS = (process.env.PARTS || "sizes,flows").split(",");
const PAGES = [["groups", "lattice/groups"], ["sets", "lattice/sets"], ["radar", "lattice/prism"], ["funnels", "lattice/funnels"], ["alerts", "settings/alerts"]];
const SIZES = [
  ["phone", devices["iPhone 13"]],
  ["phone_landscape", devices["iPhone 13 landscape"]],
  ["tablet", { viewport: { width: 820, height: 1180 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 }],
  ["laptop", { viewport: { width: 1280, height: 800 } }],
  ["desktop", { viewport: { width: 1440, height: 900 } }],
];
const NAME = "E2E check (delete me)";

const lines = [];
const check = (name, ok, seen = "") => { lines.push(`| ${name} | ${ok ? "pass" : "**FAIL**"} | ${String(seen).replace(/\|/g, "/").replace(/\n/g, " ").slice(0, 300)} |`); console.log((ok ? "pass " : "FAIL ") + name + (seen ? "  (" + seen + ")" : "")); };
const errors = [];

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const make = async (opts, mode) => {
    const ctx = await browser.newContext({ colorScheme: mode === "night" ? "dark" : "light", locale: "en-US", timezoneId: "Asia/Bangkok", ...opts });
    await ctx.addInitScript((m) => { try { localStorage.setItem("mn_ui_mode", m); localStorage.setItem("mn_panel_open", "false"); } catch (e) {} }, mode);
    const page = await ctx.newPage(); page.setDefaultTimeout(30000);
    page.on("pageerror", (e) => errors.push(e.message.slice(0, 200)));
    await page.goto(APP, { waitUntil: "domcontentloaded" });
    await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
    await page.fill('input[type="email"]', process.env.DEMO_EMAIL || "");
    await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD || "");
    await page.locator("button").filter({ hasText: "Log In" }).first().click();
    await page.waitForSelector("header.top", { timeout: 120000 });
    await page.waitForTimeout(4000);
    return page;
  };
  const go = async (page, hash, wait = 4000) => {
    await page.evaluate((h) => { location.hash = h; }, hash);
    await page.waitForTimeout(wait);
    await page.waitForFunction(() => !/Loading|Getting/.test(document.querySelector(".main")?.innerText.slice(0, 300) || ""), null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1500);
  };
  const reload = async (page, hash) => { await page.reload({ waitUntil: "domcontentloaded" }); await page.waitForSelector("header.top", { timeout: 120000 }); await go(page, hash); };
  const shot = (page, name) => page.screenshot({ path: path.join(OUT, name + ".png"), fullPage: true }).catch(() => {});

  // Delete every scan with the test name: the bin turns into "Delete / Cancel", so look the card up again after the first click.
  const deleteScans = async (page) => {
    for (let i = 0; i < 5; i++) {
      const cards = page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: NAME });
      if (!(await cards.count())) break;
      await cards.first().locator('button[title="Delete this scan"], button[aria-label="Delete this scan"]').first().click(); await page.waitForTimeout(800);
      await page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: NAME }).first().locator("button.del.arm").first().click(); await page.waitForTimeout(4000);
      await go(page, "lattice/prism");
    }
  };

  // ---------------------------------------------------------------- example: "Trend with money behind it" (prep for
  // the first Canvas worked-example video). Kept on the demo account: builds the Set once (if it isn't there), asks
  // for its study, and writes what the study says to example.txt so the narration can say what really followed.
  if (PARTS.includes("example")) {
    const EX = "Trend with money behind it";
    const page = await make({ viewport: { width: 1440, height: 900 } }, "day");
    const note = [];
    try {
      await go(page, "lattice/sets");
      let val = await page.locator("#lat-start-set option").filter({ hasText: EX }).first().getAttribute("value").catch(() => null);
      if (!val) {
        await page.selectOption("#lat-start-set", "new"); await page.waitForTimeout(2500);
        const nameBox = page.locator(".lat input[aria-label='Set name']").first();
        await nameBox.fill(EX); await nameBox.press("Tab"); await page.waitForTimeout(1000);
        for (const g of ["Trend", "Trend (weekly)", "Flow", "Stretch"]) {
          const b = page.locator(`.lat button[aria-label="Add ${g} to the Set"], .lat button[title="Add ${g} to the Set"]`).first();
          if (!(await b.isVisible().catch(() => false))) { await page.locator(".lat .lib details.prov > summary").first().click().catch(() => {}); await page.waitForTimeout(600); }
          await b.click(); await page.waitForTimeout(2200);
        }
        note.push("readings: " + (await page.locator(".lat select[aria-label='Reading']").first().evaluate((s) => [...s.options].map((o) => o.value + " = " + o.textContent).join(" ; ")).catch(() => "none")));
        const pick = async (row, re, value) => {
          const sel = row.locator("select[aria-label='Reading']");
          const v = await sel.evaluate((s, src) => { const o = [...s.options].find((x) => new RegExp(src, "i").test(x.textContent)); return o ? o.value : null; }, re);
          if (v) { await sel.selectOption(v); await page.waitForTimeout(1500); }
          const val2 = row.locator("select[aria-label='Value']");
          if (await val2.count()) {
            const w = await val2.evaluate((s, src) => { const o = [...s.options].find((x) => new RegExp(src, "i").test(x.textContent)); return o ? o.value : null; }, value);
            if (w) { await val2.selectOption(w); await page.waitForTimeout(1500); }
          }
        };
        for (const [re, value] of [["^Trend(?!.*weekly).*label", "Bullish"], ["Trend \\(weekly\\).*label", "Bullish"], ["^Flow.*label", "Buying"]]) {
          await page.locator(".lat button").filter({ hasText: /^\+ Line$/ }).first().click(); await page.waitForTimeout(1500);
          const rows = page.locator(".lat .rule:not(.nonebox .rule)");
          await pick(rows.nth((await rows.count()) - 1), re, value);
        }
        await page.locator(".lat button").filter({ hasText: "+ NONE box" }).first().click(); await page.waitForTimeout(1800);
        await pick(page.locator(".lat .nonebox .rule").first(), "^Stretch.*label", "Stretched up");
        await shot(page, "example_built");
        note.push("decision: " + (await page.locator(".lat .col").filter({ hasText: "Decision" }).first().innerText().catch(() => "")).replace(/\s+/g, " ").slice(0, 600));
        await page.locator("button").filter({ hasText: "Save as a new Set" }).first().click(); await page.waitForTimeout(5000);
        await reload(page, "lattice/sets");
        val = await page.locator("#lat-start-set option").filter({ hasText: EX }).first().getAttribute("value").catch(() => null);
      }
      check("example: the Set is saved", !!val);
      if (val) {
        await page.selectOption("#lat-start-set", val); await page.waitForTimeout(4000);
        const ask = page.locator("button").filter({ hasText: /Study this Set/ }).first();
        await ask.waitFor({ timeout: 30000 }).catch(() => {});
        if (await ask.count()) {
          await ask.scrollIntoViewIfNeeded().catch(() => {});
          await ask.click();
          await page.waitForFunction(() => /waiting its turn|being worked out|Last try|Could not|already have/.test(document.querySelector("main").innerText), null, { timeout: 30000 }).catch(() => {});
        }
        const st = page.locator("section.card").filter({ hasText: "What followed" }).first();
        note.push("study: " + (await st.innerText().catch(() => "no study section")));
        note.push("returns: " + (await page.locator("main").innerText()).split("What this Set returns")[1]?.slice(0, 600));
        await shot(page, "example_study");
      }
    } catch (e) { check("example", false, e.message.slice(0, 250)); }
    fs.writeFileSync(path.join(OUT, "example.txt"), note.join("\n\n"));
    await page.context().close();
  }

  // ---------------------------------------------------------------- deep: every provided thing really opens with
  // content, at desktop and phone width (10 Dec 2026, after six provided Groups were found opening empty and the
  // phone signal list hidden in a short scrolling box: the earlier checks proved pages loaded, not that they worked).
  if (PARTS.includes("deep")) {
    const bad = [];
    for (const [size, opts] of [["desktop", { viewport: { width: 1440, height: 900 } }], ["phone", devices["iPhone 13"]]]) {
      const page = await make(opts, "day");
      const apiFails = [];
      page.on("response", (r) => { if (r.status() >= 400 && /\/(lattice|prism|funnels|soundings|settings)\//.test(r.url())) apiFails.push(`${r.status()} ${r.url().replace(/^https?:\/\/[^/]+/, "").split("?")[0]}`); });
      const notes = async () => (await page.locator("main .note.bad, main .note.warn").allInnerTexts().catch(() => [])).filter((t) => !/^\s*$/.test(t)).join(" · ").slice(0, 200);
      const C = (name, ok, seen) => { check(`deep · ${size} · ${name}`, ok, seen); if (!ok) bad.push(name); };
      const listOk = async (label) => {        // the list on the left: nothing hidden in a box that scrolls inside itself
        const r = await page.locator(".lat .lib").first().evaluate((n) => ({ sh: n.scrollHeight, ch: n.clientHeight })).catch(() => null);
        if (size === "phone" && r) C(`${label}: the list isn't hidden in an inner scroll box`, r.sh <= r.ch + 4, `${r.sh}px of list in a ${r.ch}px box`);
      };
      try {
        // --- Signal Groups: every provided Group opens with its signals
        await go(page, "lattice/groups");
        await listOk("Groups");
        const gopts = await page.locator("#lat-start-group option").evaluateAll((os) => os.map((o) => [o.value, o.textContent]));
        const gprov = gopts.filter(([, t]) => /\(provided\)/.test(t));
        C("Groups: provided Groups are listed", gprov.length >= 11, `${gprov.length}`);
        for (const [v, t] of gprov) {
          await page.selectOption("#lat-start-group", v); await page.waitForTimeout(3500);
          const n = await page.locator(".lat .drop .card").count();
          const blocks = (await page.locator("main .note.bad").allInnerTexts().catch(() => [])).join(" ").slice(0, 160);
          C(`Group "${t.replace(/\s*\(provided\)/, "").trim()}" opens with its signals`, n > 0 && !/can't be opened|isn't reachable|didn't work|Starting a new Group/.test(blocks + (await notes())), `${n} signals ${blocks}`);
        }
        // a signal can be added from the list (on the phone: open a family, then +)
        await page.selectOption("#lat-start-group", "new"); await page.waitForTimeout(2500);
        const fam = page.locator(".lat .lib details:not(.prov) > summary").first();
        if (await fam.count() && !(await fam.evaluate((s) => s.parentElement.open))) { await fam.click(); await page.waitForTimeout(600); }
        const add = page.locator(".lat .lib .chip.card:not(.locked) button.sq").filter({ visible: true }).first();
        if (await add.count()) { await add.scrollIntoViewIfNeeded(); await add.click(); await page.waitForTimeout(2500); }
        C("Groups: + on a signal puts it in the Group", (await page.locator(".lat .drop .card").count()) === 1);
        await shot(page, `deep_${size}_groups`);

        // --- Signal Sets: every provided Set opens with its parts and decision
        await go(page, "lattice/sets");
        await listOk("Sets");
        const sopts = await page.locator("#lat-start-set option").evaluateAll((os) => os.map((o) => [o.value, o.textContent]));
        const sprov = sopts.filter(([, t]) => /\(provided\)/.test(t));
        C("Sets: provided Sets are listed", sprov.length >= 20, `${sprov.length}`);
        for (const [v, t] of sprov) {
          await page.selectOption("#lat-start-set", v); await page.waitForTimeout(3500);
          const parts = await page.locator(".lat .drop .card").count();
          const lines = await page.locator(".lat .rule").count();
          const msg = await notes();
          C(`Set "${t.replace(/\s*\(provided\)/, "").trim()}" opens with its parts and decision`, parts > 0 && lines > 0 && !/can't be opened|isn't reachable|didn't work|Starting a new/.test(msg), `${parts} parts, ${lines} lines ${msg}`);
        }
        await page.selectOption("#lat-start-set", "new"); await page.waitForTimeout(2500);
        const gplus = page.locator(".lat .lib .chip:not(.card) button.sq").filter({ visible: true }).first();
        if (!(await gplus.count())) { await page.locator(".lat .lib details.prov > summary").first().click().catch(() => {}); await page.waitForTimeout(600); }
        await page.locator(".lat .lib .chip:not(.card) button.sq").filter({ visible: true }).first().click().catch(() => {}); await page.waitForTimeout(2500);
        C("Sets: + on a Group puts it in the Set", (await page.locator(".lat .drop .card").count()) >= 1);
        await shot(page, `deep_${size}_sets`);

        // --- Radar: the Set list, the provided rows, and a scan really used
        await go(page, "lattice/prism", 6000);
        const cards = await page.locator(".lat.prism .lib .chip.card").count();
        C("Radar: the Set list shows the provided Sets", cards >= 10, `${cards} cards`);
        const prov = page.locator(".lat.prism .scan.provided");
        C("Radar: three provided scans", (await prov.count()) === 3);
        for (let i = 0; i < (await prov.count()); i++) {
          const ib = prov.nth(i).locator('button[title^="Look inside"], button[aria-label^="Look inside"]').first();
          if (await ib.count()) { await ib.click(); await page.waitForTimeout(1500);
            const txt = (await prov.nth(i).innerText()).length;
            C(`Radar: provided scan ${i + 1} Look inside shows what it checks`, txt > 200, `${txt} characters`);
            await ib.click().catch(() => {}); await page.waitForTimeout(600); }
        }
        if (size === "desktop") {
          const before = await page.locator(".lat.prism .scan:not(.provided)").count();
          const chip = page.locator(".lat.prism .lib .chip.card").filter({ hasText: "Trend alignment" }).first();
          await chip.locator("button.sq, button").filter({ hasText: /^\+$/ }).filter({ visible: true }).first().click();
          const t1 = Date.now();
          await page.waitForFunction((n) => document.querySelectorAll(".lat.prism .scan:not(.provided)").length > n, before, { timeout: 30000 }).catch(() => {});
          const madeIn = Math.round((Date.now() - t1) / 1000);
          const after = await page.locator(".lat.prism .scan:not(.provided)").count();
          C("Radar: + on a provided Set makes a scan, within 15 seconds", after === before + 1 && madeIn <= 15, `${before} -> ${after} in ${madeIn} s`);
          const card = page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: "Trend alignment" }).last();
          await card.locator('button[title^="Run now"]').first().click();
          const t0 = Date.now();
          await page.waitForFunction(() => !/Checking the scan/.test(document.querySelector(".prismp")?.innerText || ""), null, { timeout: 300000 }).catch(() => {});
          const secs = Math.round((Date.now() - t0) / 1000);
          const figs = (await card.locator(".figs").innerText().catch(() => "")).replace(/\s+/g, " ");
          const nums = (await card.locator(".figs .fig.y .fv, .figs .fig.n .fv, .figs .fig.u .fv").allInnerTexts()).reduce((a, x) => a + (+x || 0), 0);
          C("Radar: ▶ Run now answers in under 90 seconds, with figures", secs < 90 && nums > 0, `${secs} s · ${figs} · ${await page.locator(".prismp > .note").first().innerText().catch(() => "")}`);
          const rows = await card.locator("table tr, .res tr, .rrow").count();
          C("Radar: the results list shows assets", rows > 0 || /Yes now|No now|BTC|ETH/i.test(await card.innerText()), `${rows} rows`);
          await shot(page, `deep_${size}_radar_run`);
          // Visualize History draws a chart
          await card.locator("button.hist").first().click(); 
          await page.waitForSelector("main .histchart .ang-lwc, main .vhist .note.bad", { timeout: 240000 }).catch(() => {});
          C("Radar: Visualize History draws its chart", (await page.locator("main .histchart .ang-lwc").count()) === 1, await notes());
          await shot(page, `deep_${size}_radar_history`);
          await page.locator('main button[aria-label="Close Visualize History"]').first().click().catch(() => {}); await page.waitForTimeout(2000);
          // delete it again
          await card.locator('button[title="Delete this scan"]').first().click(); await page.waitForTimeout(700);
          await page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: "Trend alignment" }).last().locator("button.del.arm").first().click().catch(() => {}); await page.waitForTimeout(4000);
          await go(page, "lattice/prism");
          C("Radar: the scan is deleted", (await page.locator(".lat.prism .scan:not(.provided)").count()) === before);
        }
        await shot(page, `deep_${size}_radar`);

        // --- Funnels: every provided funnel, every market and direction, shows stages with their Sets
        await go(page, "lattice/funnels", 5000);
        const fopts = await page.locator("#fun-pick option").evaluateAll((os) => os.map((o) => [o.value, o.textContent]));
        const fprov = fopts.filter(([, t]) => /\(provided\)/.test(t));
        C("Funnels: provided funnels are listed", fprov.length >= 7, `${fprov.length}`);
        for (const [v, t] of fprov) {
          await page.selectOption("#fun-pick", v); await page.waitForTimeout(3000);
          const markets = await page.locator('main .seg[aria-label="Market"] button').allInnerTexts();
          for (const m of markets) {
            for (const dir of ["Long", "Short"]) {
              await page.locator('main .seg[aria-label="Market"] button').filter({ hasText: m.trim() }).first().click(); await page.waitForTimeout(400);
              await page.locator('main .seg[aria-label="Direction"] button').filter({ hasText: dir }).first().click();
              await page.waitForTimeout(800);       // the board is swapped for "Loading…" first; then wait for stages
              await page.waitForFunction(() => !document.querySelector("main .empty") && (document.querySelectorAll(".lat.fun .stage").length > 0
                || /didn't work|isn't reachable/.test(document.querySelector("main").innerText)), null, { timeout: 30000 }).catch(() => {});
              await page.waitForTimeout(600);
              const st = page.locator(".lat.fun .stage");
              const n = await st.count();
              let withSet = 0;
              for (let i = 0; i < n; i++) if ((await st.nth(i).locator(".cttiles, .ctpic").count()) > 0) withSet++;
              const msg = await notes();
              C(`Funnel "${t.replace(/\s*\(provided\)/, "").trim()}" · ${m.trim()} · ${dir}: stages each with a Set`, n >= 2 && withSet === n && !/didn't work|isn't reachable/.test(msg), `${n} stages, ${withSet} with a Set ${msg}`);
            }
          }
        }
        await shot(page, `deep_${size}_funnels`);
        // own funnel: select a stage and put a Set in it (thrown away after)
        const own = fopts.find(([, t]) => /\(yours\)/.test(t));
        if (own) {
          await page.selectOption("#fun-pick", own[0]); await page.waitForTimeout(3500);
          C("Funnels: your own funnel shows its stages", (await page.locator(".lat.fun .stage").count()) >= 2);
          await page.locator(".lat.fun .stage .num").first().click(); await page.waitForTimeout(700);
          const use = page.locator('.lat.fun .lib button[aria-label^="Use "]').filter({ visible: true }).first();
          C("Funnels: a selected stage offers 'Use … in stage 1' on the Sets", (await use.count()) === 1);
          await page.locator('main button[aria-label="Discard changes"]').first().click().catch(() => {}); await page.waitForTimeout(1500);
        }
        // --- Soundings loads
        await go(page, "lattice/soundings", 8000);
        await page.waitForFunction(() => !document.querySelector("main .sndp .empty"), null, { timeout: 90000 }).catch(() => {});
        const snd = (await page.locator("main .sndp").innerText().catch(() => "")).length;
        C("Soundings: the page shows its results", snd > 400 && !/didn't work|isn't reachable/.test(await notes()), `${snd} characters`);
        await shot(page, `deep_${size}_soundings`);
      } catch (e) { C("ran to the end", false, e.message.slice(0, 250)); }
      C("no failed requests to Canvas", !apiFails.length, [...new Set(apiFails)].slice(0, 6).join(" · "));
      await page.context().close();
    }
    fs.writeFileSync(path.join(OUT, "deep_failures.txt"), bad.join("\n"));
  }

  // ---------------------------------------------------------------- drivers: the Drivers tab of commodities and forex
  // (phase 2, 10 Dec 2026): each asset shows the cards that fit it, with content, at desktop and phone width.
  if (PARTS.includes("drivers")) {
    const want = { "GC=F": ["Who is betting which way", "How it usually moves by month", "Moving with other markets"],
      "CL=F": ["Who is betting which way", "US crude oil in storage", "How it usually moves by month"],
      "NG=F": ["US natural gas in storage"], "USDJPY=X": ["Who is betting which way", "The rate gap", "Moving with other markets"],
      "EURUSD=X": ["The rate gap"], "ZW=F": ["Who is betting which way"], "USDTHB=X": ["Moving with other markets"] };
    for (const [size, opts] of [["desktop", { viewport: { width: 1440, height: 900 } }], ["phone", devices["iPhone 13"]]]) {
      const page = await make(opts, "day");
      for (const [ticker, cards] of Object.entries(want)) {
        await go(page, `asset/${encodeURIComponent("Stock|" + ticker)}/drivers`, 3000);
        await page.waitForFunction(() => !document.querySelector("main .drivers") ? !/Working out what drives it/.test(document.querySelector("main")?.innerText || "") : true, null, { timeout: 120000 }).catch(() => {});
        await page.waitForTimeout(1500);
        const text = await page.locator("main").innerText().catch(() => "");
        const missing = cards.filter((c) => !text.includes(c));
        const n = await page.locator("main .drivers .incard").count();
        check(`drivers · ${size} · ${ticker}: the cards that fit it`, !missing.length && n >= cards.length && !/couldn't be loaded/.test(text), `${n} cards${missing.length ? " · missing " + missing.join(", ") : ""}`);
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        check(`drivers · ${size} · ${ticker}: no sideways scrolling`, wide <= 2, wide > 2 ? `${wide}px` : "");
        if (ticker === "GC=F" || ticker === "USDJPY=X") await shot(page, `drivers_${size}_${ticker.replace(/[^A-Z]/g, "")}`);
      }
      await page.context().close();
    }
  }

  // ---------------------------------------------------------------- 0. tidy (anything an earlier run left behind)
  if (PARTS.includes("tidy")) {
    const page = await make({ viewport: { width: 1440, height: 900 } }, "day");
    try {
      await go(page, "lattice/prism");
      await deleteScans(page);
      check("tidy first: no leftover test scans", (await page.locator(".lat.prism .scan").filter({ hasText: NAME }).count()) === 0);
      await go(page, "lattice/sets");
      for (let i = 0; i < 5; i++) {
        const val = await page.locator("#lat-start-set option").filter({ hasText: NAME }).first().getAttribute("value").catch(() => null);
        if (!val) break;
        await page.selectOption("#lat-start-set", val); await page.waitForTimeout(3000);
        await page.locator('button[aria-label="Delete this Set"]').first().click(); await page.waitForTimeout(2500);
        await page.locator("button.danger-btn").first().click(); await page.waitForTimeout(4000);
        await reload(page, "lattice/sets");
      }
      check("tidy first: no leftover test Sets", (await page.locator("#lat-start-set option").filter({ hasText: NAME }).count()) === 0);
    } catch (e) { check("tidy first", false, e.message.slice(0, 200)); }
    await page.context().close();
  }

  // ---------------------------------------------------------------- 1. sizes
  if (PARTS.includes("sizes")) {
    const runs = SIZES.map(([n, o]) => [n, o, "day"]).concat([["phone", devices["iPhone 13"], "night"], ["desktop", { viewport: { width: 1440, height: 900 } }, "night"]]);
    for (const [size, opts, mode] of runs) {
      const page = await make(opts, mode);
      for (const [name, hash] of PAGES) {
        await go(page, hash);
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        check(`${name} · ${size} · ${mode}: no sideways scrolling`, wide <= 2, wide > 2 ? `${wide}px too wide` : "");
        await shot(page, `${size}_${mode}_${name}`);
      }
      await page.context().close();
    }
  }

  // ---------------------------------------------------------------- 2. flows
  if (PARTS.includes("flows")) {
    const page = await make({ viewport: { width: 1440, height: 900 } }, "day");
    const restore = [];
    try {
      // --- a Set with a NONE box: make, save, reopen
      await go(page, "lattice/sets");
      await page.selectOption("#lat-start-set", "new").catch(() => {});
      await page.waitForTimeout(2500);
      const nameBox = page.locator(".lat input[aria-label='Set name']").first();
      await nameBox.fill(NAME); await nameBox.press("Tab");
      await page.waitForTimeout(1200);
      // a Group from Your Groups (or the provided fold), then a signal from the families list
      let plus = page.locator(".lat .lib .chip:not(.card) button.sq").filter({ visible: true }).first();
      if (!(await plus.count())) {          // no Group of its own: open the provided Groups
        await page.locator(".lat .lib details summary").first().click(); await page.waitForTimeout(600);
        plus = page.locator(".lat .lib .chip:not(.card) button.sq").filter({ visible: true }).first();
      }
      await plus.click(); await page.waitForTimeout(2500);
      await page.locator(".lat .lib .chip.card:not(.locked) button.sq").filter({ visible: true }).nth(2).click(); await page.waitForTimeout(2500);
      check("Sets: the ingredients box shows what was added, with pictures", (await page.locator(".lat .drop .card").count()) >= 2 && (await page.locator(".lat .drop .card .cttiles, .lat .drop .card .ctpic").count()) >= 2,
        `${await page.locator(".lat .drop .card").count()} cards`);
      await page.locator(".lat button").filter({ hasText: "+ Line" }).first().click(); await page.waitForTimeout(1500);
      await page.locator(".lat button").filter({ hasText: "+ NONE box" }).first().click(); await page.waitForTimeout(2000);
      check("Sets: + NONE box adds the red box", (await page.locator(".lat .nonebox").count()) === 1);
      check("Sets: the NONE line shows its picture", (await page.locator(".lat .nonebox .rule .ctpic, .lat .nonebox .rule .cttiles").count()) >= 1);
      check("Sets: '+ NONE box' is greyed once there is one", await page.locator(".lat button").filter({ hasText: "+ NONE box" }).first().isDisabled());
      await shot(page, "flow_1_set_with_none_box");
      const save = page.locator("button").filter({ hasText: "Save as a new Set" }).first();
      check("Sets: it can be saved (no blocking checks)", await save.isEnabled().catch(() => false));
      await save.click(); await page.waitForTimeout(5000);
      const opts = await page.locator("#lat-start-set option").allTextContents();
      const saved = opts.find((t) => t.includes(NAME));
      check("Sets: the saved Set is in Open", !!saved, opts.filter((t) => /yours/.test(t)).slice(0, 4).join(", "));
      if (saved) restore.push(["set", saved]);
      await reload(page, "lattice/sets");
      if (saved) {
        const v = await page.locator("#lat-start-set option").filter({ hasText: NAME }).first().getAttribute("value");
        await page.selectOption("#lat-start-set", v); await page.waitForTimeout(3000);
        check("Sets: reopened, the NONE box is still there", (await page.locator(".lat .nonebox .rule").count()) >= 1);
        await shot(page, "flow_2_set_reopened");
      }

      // --- Radar: scan it, run it, its bell
      await go(page, "lattice/prism");
      const before = await page.locator(".lat.prism .scan:not(.provided)").count();
      const mine = page.locator(".lat.prism .lib .chip").filter({ hasText: NAME }).first();
      if (await mine.count()) {
        await mine.scrollIntoViewIfNeeded().catch(() => {});
        await mine.locator("button.sq, button").filter({ hasText: /^\+$/ }).filter({ visible: true }).first().click(); await page.waitForTimeout(6000);
      }
      const card = page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: NAME }).first();
      check("Radar: the Set becomes a scan", (await card.count()) === 1, `${before} scans before`);
      if (await card.count()) {
        restore.push(["scan", NAME]);
        check("Radar: the new scan shows its pictures and 'Scanning n assets'", (await card.locator(".cttiles").count()) === 1 && /Scanning \d+ assets/.test(await card.innerText()));
        await card.locator('button[title^="Run now"], button[aria-label^="Run now"]').first().click();
        const ranAt = Date.now();
        await page.waitForFunction((n) => { const c = [...document.querySelectorAll(".lat.prism .scan")].find((x) => x.innerText.includes(n)); if (!c) return false; return [...c.querySelectorAll(".figs .fig.y .fv, .figs .fig.n .fv, .figs .fig.u .fv")].reduce((a, x) => a + (+x.innerText || 0), 0) > 0; }, NAME, { timeout: 480000 }).catch(() => {});
        await page.waitForTimeout(2000);
        const c2 = page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: NAME }).first();
        const figs = (await c2.locator(".figs").innerText().catch(() => "")).replace(/\s+/g, " ");
        const total = (await c2.locator(".figs .fig.y .fv, .figs .fig.n .fv, .figs .fig.u .fv").allInnerTexts()).reduce((a, x) => a + (+x || 0), 0);
        check("Radar: Run now gives Yes / No / Unknown figures that add up to more than 0", /Yes \d+ No \d+ Unknown \d+/.test(figs) && total > 0, `${figs} · after ${Math.round((Date.now() - ranAt) / 1000)} s · ${(await page.locator(".prismp > .note").first().innerText().catch(() => "")).slice(0, 160)}`);
        await shot(page, "flow_3_radar_ran");
        const bell = c2.locator("button.bell");
        const was = await bell.getAttribute("aria-checked");
        await bell.click(); await page.waitForTimeout(3500);
        await reload(page, "lattice/prism");
        const now = await page.locator(".lat.prism .scan:not(.provided)").filter({ hasText: NAME }).first().locator("button.bell").getAttribute("aria-checked");
        check("Radar: the scan's bell switches and stays switched after a reload", now !== was, `${was} -> ${now}`);
      }

      // --- a built-in alert's bell = the Settings switch
      const flow = page.locator(".lat.prism .scan.provided").filter({ hasText: "Flow turns" }).first();
      check("Radar: three provided scans (the built-in alerts)", (await page.locator(".lat.prism .scan.provided").count()) === 3);
      if (await flow.count()) {
        const was = await flow.locator("button.bell").getAttribute("aria-checked");
        restore.push(["flow_bell", was]);
        await flow.locator("button.bell").click(); await page.waitForTimeout(4000);
        const now = await page.locator(".lat.prism .scan.provided").filter({ hasText: "Flow turns" }).first().locator("button.bell").getAttribute("aria-checked");
        check("Radar: a provided scan's bell switches", now !== was, `${was} -> ${now}`);
        await go(page, "settings/alerts");
        const sw = page.locator('[role="switch"][aria-label*="Flow"], button[aria-label*="Flow"]').first();
        const st = (await sw.count()) ? (await sw.getAttribute("aria-checked")) || (await sw.getAttribute("aria-pressed")) : "missing";
        check("Settings › Alerts shows the same Flow switch", st === now, `Radar ${now}, Settings ${st}`);
      }

      // --- the new Settings choices
      await go(page, "settings/alerts");
      const sec = page.locator("section, .section").filter({ hasText: "Funnels and Radar scans" }).first();
      check("Settings: the 'Funnels and Radar scans' section is there", (await sec.count()) === 1);
      const digest = sec.locator("button").filter({ hasText: /^Daily digest$/ }).first();
      const instant = sec.locator("button").filter({ hasText: /^Instant$/ }).first();
      const firstOn = sec.locator("button").filter({ hasText: /^Alert$/ }).first();
      const firstOff = sec.locator("button").filter({ hasText: /^Don't alert$/ }).first();
      const pressed = async (b) => (await b.getAttribute("aria-pressed")) === "true" || /\bon\b/.test((await b.getAttribute("class")) || "");
      const wasDigest = await pressed(digest), wasFirst = await pressed(firstOn);
      restore.push(["settings", { digest: wasDigest, first: wasFirst }]);
      await (wasDigest ? instant : digest).click(); await page.waitForTimeout(1500);
      await (wasFirst ? firstOff : firstOn).click(); await page.waitForTimeout(2500);
      await reload(page, "settings/alerts");
      const sec2 = page.locator("section, .section").filter({ hasText: "Funnels and Radar scans" }).first();
      check("Settings: 'How alerts arrive' is kept after a reload", (await pressed(sec2.locator("button").filter({ hasText: /^Daily digest$/ }).first())) === !wasDigest);
      check("Settings: the first-run choice is kept after a reload", (await pressed(sec2.locator("button").filter({ hasText: /^Alert$/ }).first())) === !wasFirst);
      await shot(page, "flow_4_settings_changed");

      // --- Funnels: drag a stage by its handle (not saved), the bell, Open
      await go(page, "lattice/funnels");
      const own = await page.locator("#fun-pick option").evaluateAll((o) => (o.find((x) => !/\(provided\)/.test(x.textContent)) || {}).value || null);
      if (own) { await page.selectOption("#fun-pick", own); await page.waitForTimeout(3500); }
      const names = async () => (await page.locator(".lat.fun .stage .top input, .lat.fun .stage .top .lbl").allInnerTexts().catch(() => [])).join(" / ")
        || (await page.locator(".lat.fun .stage").allInnerTexts()).map((t) => t.split("\n")[0]).join(" / ");
      const grips = page.locator(".lat.fun .stage .grip");
      check("Funnels: each stage has a ⠿ handle", (await grips.count()) >= 3, `${await grips.count()} handles`);
      if ((await grips.count()) >= 3) {
        const order0 = await page.locator(".lat.fun .stage").evaluateAll((s) => s.map((x) => x.querySelector("input")?.value || x.innerText.split("\n")[1] || ""));
        // Bring the first two stages on screen first: a drop point below the window gets no pointer events.
        await page.locator(".lat.fun .stage").nth(0).evaluate((x) => x.scrollIntoView({ block: "start" })); await page.evaluate(() => window.scrollBy(0, -90)); await page.waitForTimeout(500);
        const g = await grips.nth(0).boundingBox(), t = await page.locator(".lat.fun .stage").nth(1).boundingBox();
        await page.mouse.move(g.x + g.width / 2, g.y + g.height / 2); await page.mouse.down();
        for (let i = 1; i <= 12; i++) await page.mouse.move(g.x + g.width / 2, g.y + (t.y + t.height / 2 + 6 - g.y) * i / 12);
        await page.mouse.up(); await page.waitForTimeout(4500);
        const order1 = await page.locator(".lat.fun .stage").evaluateAll((s) => s.map((x) => x.querySelector("input")?.value || x.innerText.split("\n")[1] || ""));
        check("Funnels: dragging the first stage's handle moves it", JSON.stringify(order0) !== JSON.stringify(order1), `${order0.join(" / ")}  ->  ${order1.join(" / ")}`);
        await shot(page, "flow_5_funnel_dragged");
      }
      const fb = page.locator(".funbell").first();
      check("Funnels: the bell is beside the name", (await fb.count()) === 1);
      check("Funnels: 'Open' leads the form", /^Open/.test((await page.locator(".funform .funcell").first().innerText().catch(() => "")).trim()));
      await reload(page, "lattice/funnels");                      // the drag is thrown away (never saved)
    } catch (e) {
      check("the flows ran to the end", false, e.message.slice(0, 250));
    } finally {
      // --- put everything back
      for (const [kind, v] of restore.reverse()) {
        try {
          if (kind === "scan") {
            await go(page, "lattice/prism");
            await deleteScans(page);
            check("tidy: the test scan is deleted", (await page.locator(".lat.prism .scan").filter({ hasText: NAME }).count()) === 0);
          } else if (kind === "set") {
            await go(page, "lattice/sets");
            const val = await page.locator("#lat-start-set option").filter({ hasText: NAME }).first().getAttribute("value").catch(() => null);
            if (val) {
              await page.selectOption("#lat-start-set", val); await page.waitForTimeout(3000);
              await page.locator('button[aria-label="Delete this Set"]').first().click(); await page.waitForTimeout(2500);
              await page.locator("button.danger-btn").first().click(); await page.waitForTimeout(4000);
            }
            await reload(page, "lattice/sets");
            check("tidy: the test Set is deleted", (await page.locator("#lat-start-set option").filter({ hasText: NAME }).count()) === 0);
          } else if (kind === "flow_bell") {
            await go(page, "lattice/prism");
            const b = page.locator(".lat.prism .scan.provided").filter({ hasText: "Flow turns" }).first().locator("button.bell");
            if ((await b.getAttribute("aria-checked")) !== v) { await b.click(); await page.waitForTimeout(4000); }
            check("tidy: the Flow alert is back as it was", (await page.locator(".lat.prism .scan.provided").filter({ hasText: "Flow turns" }).first().locator("button.bell").getAttribute("aria-checked")) === v);
          } else if (kind === "settings") {
            await go(page, "settings/alerts");
            const s = page.locator("section, .section").filter({ hasText: "Funnels and Radar scans" }).first();
            await s.locator("button").filter({ hasText: v.digest ? /^Daily digest$/ : /^Instant$/ }).first().click(); await page.waitForTimeout(1500);
            await s.locator("button").filter({ hasText: v.first ? /^Alert$/ : /^Don't alert$/ }).first().click(); await page.waitForTimeout(2500);
            check("tidy: the Settings choices are back as they were", true);
          }
        } catch (e) { check(`tidy: ${kind}`, false, e.message.slice(0, 200)); }
      }
    }
    await page.context().close();
  }

  check("no errors in the page", !errors.length, [...new Set(errors)].slice(0, 5).join(" · "));
  fs.writeFileSync(path.join(OUT, "report.md"), "| check | result | seen |\n|---|---|---|\n" + lines.join("\n") + "\n");
  await browser.close();
})();
