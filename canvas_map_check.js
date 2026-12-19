// Canvas map strip check (19 Dec 2026): the real MapStrip on a stand-in Canvas page (canvas_map_check.py writes it).
//   python canvas_map_check.py --out DIR && NODE_PATH=$(npm root -g) node canvas_map_check.js DIR
// Checks, at desktop, laptop, iPhone 13 and SE (portrait and landscape): the strip sits at the bottom and follows
// what is open, the chain is right, links are drawn, clicks open the right place, nothing spills sideways; on phones
// no strip, and "Show on map" opens the chain full screen. Writes pictures and report.md into DIR.
const { chromium, devices } = require("playwright");
const fs = require("fs");
const path = require("path");

const DIR = path.resolve(process.argv[2] || "out/canvas_map");
const lines = [];
let failed = 0;
const check = (name, ok, seen = "") => { if (!ok) failed++; lines.push(`| ${name} | ${ok ? "pass" : "**FAIL**"} | ${String(seen).replace(/\|/g, "/").slice(0, 200)} |`); console.log((ok ? "pass " : "FAIL ") + name + (seen !== "" ? "  (" + seen + ")" : "")); };

(async () => {
  const browser = await chromium.launch();
  const url = "file://" + path.join(DIR, "index.html");
  const errors = [];
  const open = async (opts, night) => {
    const ctx = await browser.newContext({ colorScheme: night ? "dark" : "light", ...opts });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await page.goto(url);
    await page.waitForSelector(".mapstrip, .chips");
    return [ctx, page];
  };
  const focus = (page, f) => page.evaluate((x) => window.__focus(x), f);

  // Desktop
  for (const [name, vp] of [["desktop", { width: 1440, height: 900 }], ["laptop", { width: 1024, height: 700 }], ["narrow", { width: 1024, height: 640 }]]) {
    const [ctx, page] = await open({ viewport: vp });
    const bar = await page.$eval(".mapstrip", (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.bottom), Math.round(r.height), innerHeight]; });
    check(`${name}: strip at the bottom of the screen`, Math.abs(bar[0] - bar[2]) <= 1, bar.join(" / "));
    check(`${name}: strip closed by default is one bar`, bar[1] <= 60, bar[1]);
    check(`${name}: nothing open says what to do`, (await page.textContent(".mapbar")).includes("Open a Group, Set or funnel"));
    await focus(page, { kind: "set", id: "t:B2", name: "", up: [] });
    const line = await page.$$eval(".mapline .mapnode", (n) => n.map((x) => [x.textContent, x.className]));
    check(`${name}: closed bar shows the chain`, line.some(([t, c]) => c.includes("on") && t.includes("B2")), line.map((x) => x[0]).join(" · "));
    const spill = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    check(`${name}: no sideways scroll`, spill <= 0, spill);
    await focus(page, { kind: "set", id: "t:M1", name: "", up: [] });
    await page.waitForTimeout(100);
    const m1 = await page.evaluate(() => { const l = document.querySelector(".mapline"), on = document.querySelector(".mapline .mapnode.on");
      return [l.scrollWidth - l.clientWidth, on ? on.scrollWidth - on.clientWidth : -1, on ? getComputedStyle(on).textOverflow : ""]; });
    check(`${name}: long open name (M1) fits the closed bar`, m1[0] <= 1 && m1[1] >= 0 && (m1[1] <= 1 || m1[2] === "ellipsis"), m1.join(" / "));
    await focus(page, { kind: "set", id: "t:B2", name: "", up: [] });
    await page.waitForTimeout(100);
    check(`${name}: closed bar names not cut`, await page.$$eval(".mapline .mapnode", (n) => n.every((x) => x.scrollWidth <= x.clientWidth + 1)));
    await page.screenshot({ path: path.join(DIR, `${name}_closed.png`) });
    await page.click(".mapctl button[aria-expanded]");
    await page.waitForSelector(".mapboard [data-node]");
    const cols = await page.$$eval(".mapcolumn", (c) => c.map((x) => x.querySelectorAll("[data-node], .own").length));
    check(`${name}: open shows four columns`, cols.length === 4, cols.join(","));
    const paths = await page.$$eval(".maplinks path.lit", (p) => p.length);
    check(`${name}: links drawn`, paths > 0, paths);
    const nodeBox = await page.$$eval(".mapboard [data-node]", (n) => n.every((x) => x.getBoundingClientRect().height >= 36));
    check(`${name}: boxes at least 36px tall`, nodeBox);
    check(`${name}: chain line hidden while open (the board shows it)`, !(await page.$(".mapline")));
    const off = await page.$$eval(".mapline .mapnode, .mapctl button", (n) => n.filter((x) => { const r = x.getBoundingClientRect(); return r.right > innerWidth + 1 || r.left < -1; }).length);
    check(`${name}: bar controls on screen`, off === 0, off);
    await page.screenshot({ path: path.join(DIR, `${name}_open.png`) });
    // whole map
    await page.click(".mapctl .mapbtn:not(.icon)");
    const all = await page.$$eval(".mapboard [data-node]", (n) => n.length);
    check(`${name}: Whole map shows every provided item`, all >= 18 + 19 + 11, all);
    const cut = await page.$$eval(".mapboard .mapnode", (n) => n.filter((x) => x.scrollWidth > x.clientWidth + 1).length);
    check(`${name}: no name cut off in the whole map`, cut === 0, cut);
    await page.screenshot({ path: path.join(DIR, `${name}_whole.png`) });
    await page.click(".mapctl .mapbtn:not(.icon)");
    // a click on a Group opens it in Canvas
    await page.click(".mapboard [data-node^='g:']");
    const hash = await page.evaluate(() => location.hash);
    check(`${name}: clicking a Group opens it in Canvas`, hash.startsWith("#canvas/groups/starter:starter:"), hash);
    // a signal shows what uses it, without leaving
    await page.evaluate(() => { location.hash = ""; });
    await page.click(".mapboard [data-node^='s:']");
    const centre = await page.$eval(".mapboard .mapnode.on", (n) => n.dataset.node);
    check(`${name}: clicking a signal centres the map on it`, centre && centre.startsWith("s:"), centre);
    // your own Set: by name, built from a provided Group and your own one
    await focus(page, { kind: "set", id: null, name: "My pullback", up: ["g:trend", { name: "My dip v2" }, "s:rsi.level"] });
    await page.waitForFunction(() => [...document.querySelectorAll(".mapboard .mapnode")].some((x) => x.textContent === "My pullback"), null, { timeout: 3000 }).catch(() => {});
    const own = await page.$$eval(".mapboard .mapnode", (n) => n.map((x) => x.textContent));
    check(`${name}: your own Set shown with what it's built from`, own.includes("My pullback") && own.includes("My dip v2") && own.includes("Trend"), own.slice(0, 8).join(" · "));
    // remembered
    const kept = await page.evaluate(() => localStorage.getItem("mn_canvas_map"));
    check(`${name}: open/closed remembered`, kept && kept.includes('"open":true'), kept);
    // resize by keyboard
    const h0 = await page.$eval(".mapbody", (e) => e.getBoundingClientRect().height);
    await page.focus(".mapgrip"); await page.keyboard.press("ArrowUp");
    const h1 = await page.$eval(".mapbody", (e) => e.getBoundingClientRect().height);
    check(`${name}: taller with the grip (keyboard)`, h1 > h0, `${h0} → ${h1}`);
    await ctx.close();
  }
  // night
  {
    const [ctx, page] = await open({ viewport: { width: 1440, height: 900 } }, true);
    await page.evaluate(() => document.documentElement.classList.add("night"));
    await focus(page, { kind: "funnel", id: "f:crypto-pullback", name: "", up: [] });
    await page.click(".mapctl button[aria-expanded]");
    await page.waitForSelector(".mapboard [data-node]");
    await page.screenshot({ path: path.join(DIR, "desktop_night_open.png") });
    await ctx.close();
  }
  // Phones
  for (const [name, dev] of [["window960", { viewport: { width: 960, height: 700 } }], ["iphone13", devices["iPhone 13"]], ["iphone13_landscape", devices["iPhone 13 landscape"]],
    ["iphoneSE", devices["iPhone SE"]], ["iphoneSE_landscape", devices["iPhone SE landscape"]]]) {
    const [ctx, page] = await open(dev);
    const shown = await page.$eval(".mapstrip", (e) => getComputedStyle(e).display);
    check(`${name}: no strip`, shown === "none", shown);
    check(`${name}: Show on map greyed out before anything is open`, await page.$eval(".mapphone", (e) => e.disabled));
    const chips0 = await page.$$eval(".chips button", (n) => n.map((x) => Math.round(x.getBoundingClientRect().top)).join(","));
    await focus(page, { kind: "set", id: "t:B2", name: "", up: [] });
    const btn = await page.$eval(".mapphone", (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.height), Math.round(r.right), innerWidth]; });
    check(`${name}: Show on map button on screen, 44px`, btn[1] <= btn[2] && btn[0] >= 44, btn.join(" / "));
    const chips1 = await page.$$eval(".chips button", (n) => n.map((x) => Math.round(x.getBoundingClientRect().top)).join(","));
    check(`${name}: section chips don't move`, chips0 === chips1, chips0 + " → " + chips1);
    await page.click(".mapphone");
    await page.waitForSelector(".mapfull .mapnode");
    const full = await page.$eval(".mapfull", (e) => { const r = e.getBoundingClientRect(); return [r.width, document.documentElement.clientWidth, e.scrollWidth - e.clientWidth]; });
    check(`${name}: full screen, no sideways scroll`, Math.abs(full[0] - full[1]) <= 16 && full[2] <= 0, full.join(" / "));
    const tall = await page.$$eval(".mapfull .mapnode, .mapfull .ghost", (n) => n.filter((x) => x.getBoundingClientRect().height < 44).length);
    const ink = await page.$eval(".mapfull .mapnode.on", (e) => { const c = getComputedStyle(e); return [c.color, c.backgroundColor]; });
    check(`${name}: open item's name readable`, ink[0] !== ink[1], ink.join(" on "));
    check(`${name}: tap targets at least 44px`, tall === 0, tall);
    await page.screenshot({ path: path.join(DIR, `${name}_map.png`), fullPage: false });
    await page.click(".mapfullhead .ghost");
    check(`${name}: Back closes it`, !(await page.$(".mapfull .mapnode")));
    await page.screenshot({ path: path.join(DIR, `${name}_button.png`) });
    await ctx.close();
  }
  check("no page errors", errors.length === 0, errors.slice(0, 3).join(" ; "));
  fs.writeFileSync(path.join(DIR, "report.md"), "| Check | Result | Seen |\n|---|---|---|\n" + lines.join("\n") + "\n");
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
