// 🔍 UI audit (10 Dec 2026, after a player with no visible close button on a phone at night): signs in as the demo
// account and, in night and day, on a desktop and a phone, opens the main pages and the pop-ups (the video player,
// Social, the Navigator, the Feedback form), then lists every icon-only button or link that can't be seen: its icon
// hidden, too small, or too faint against what is behind it (contrast under 2.5:1). Read-only: nothing is changed.
const fs = require("fs");
const path = require("path");
const { chromium, devices } = require("playwright");

async function signIn(page) {
  await page.goto(process.env.APP_URL || "https://app.marketnavi.ai/", { waitUntil: "domcontentloaded" });
  await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
  await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
  await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
  await page.locator('form button[type="submit"]').first().click();
  await page.waitForSelector("header", { timeout: 120000 });
  await page.waitForTimeout(4000);
}

const PAGES = ["snapshot", "signals/crypto", "asset/Crypto%7Cbitcoin", "asset/Crypto%7Cbitcoin/readings", "tides", "ripples", "mood/crypto",
  "canvas/groups", "canvas/sets", "canvas/funnels", "journal/day", "journal/trades", "alerts", "settings", "settings/about", "help/start", "help/videos"];

// In the page: every visible button or link with no words of its own, and whether its icon can be seen.
const SCAN = () => {
  const lum = (c) => { const m = c.match(/[\d.]+/g); if (!m) return null; let [r, g, b, a] = m.map(Number);
    if (/^color\(srgb/.test(c)) { r *= 255; g *= 255; b *= 255; }                  // color-mix() answers in 0…1
    if (a === 0) return null; const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const alpha = (c) => { const m = c.match(/[\d.]+/g); return !m ? 0 : m.length > 3 ? Number(m[3]) : 1; };
  const hasWords = (el) => (el.getAttribute("aria-label") || "").length > 40;   // a story bubble or a row named in full, not an icon button
  const bg = (el) => { for (let e = el; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (alpha(c) > 0.5) return lum(c); } return 1; };
  const out = [];
  for (const el of document.querySelectorAll("button, a[href], [role=button]")) {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight) continue;
    const s = getComputedStyle(el);
    if (s.visibility === "hidden" || s.display === "none" || el.closest("[aria-hidden=true]")) continue;
    if ((el.innerText || "").trim()) continue;                       // has words: readable on its own
    const name = el.getAttribute("aria-label") || el.getAttribute("title") || el.className || el.tagName;
    const svg = el.querySelector("svg, img");
    if (!svg) { if (!hasWords(el) && !el.matches("[role=switch], input, .switch, [aria-checked]")) out.push(["no icon", name]); continue; }
    const b = svg.getBoundingClientRect(), ss = getComputedStyle(svg);
    if (b.width < 6 || b.height < 6 || ss.display === "none" || ss.visibility === "hidden" || Number(ss.opacity) < 0.25) { out.push(["icon hidden", name]); continue; }
    if (svg.tagName === "IMG") continue;
    const fg = lum(ss.color); const back = bg(el);
    if (fg == null) continue;
    const ratio = (Math.max(fg, back) + 0.05) / (Math.min(fg, back) + 0.05);
    if (ratio < 2.5) out.push([`faint (${ratio.toFixed(1)}:1)`, name]);
  }
  return out;
};

(async () => {
  const out = process.argv[2] || "out/ui_audit";
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const found = new Map();
  const note = (where, list) => list.forEach(([why, name]) => { const k = `${why} · ${name}`; if (!found.has(k)) found.set(k, new Set()); found.get(k).add(where); });
  for (const theme of ["night", "day"]) {
    for (const device of ["desktop", "phone"]) {
      const opts = device === "phone" ? { ...devices["iPhone 13"] } : { viewport: { width: 1280, height: 800 } };
      const ctx = await browser.newContext({ ...opts, colorScheme: theme === "night" ? "dark" : "light", locale: "en-GB", timezoneId: "Asia/Bangkok" });
      const page = await ctx.newPage();
      const tag = `${theme} ${device}`;
      try { await signIn(page); } catch (e) { console.log(`sign-in failed (${tag})`); await ctx.close(); continue; }
      for (const p of PAGES) {
        try {
          await page.evaluate((k) => { location.hash = "#" + k; }, p);
          await page.waitForTimeout(6000);
          note(`${tag} #${p}`, await page.evaluate(SCAN));
        } catch (e) { console.log(`page failed: ${tag} ${p}`); }
      }
      const pops = [
        ["video player", async () => { await page.evaluate(() => window.dispatchEvent(new CustomEvent("mn-video", { detail: { slug: "g1-welcome" } }))); await page.waitForTimeout(3000); },
          async () => { await page.keyboard.press("Escape"); }],
        ["Social", async () => { await page.locator('button.panelbtn:has-text("Social")').first().click({ timeout: 5000 }); await page.waitForTimeout(2500); },
          async () => { await page.locator('aside.sidepanel.open button[aria-label="Close"]').first().click({ timeout: 5000 }).catch(() => {}); }],
        ["Navigator", async () => { await page.locator('button.panelbtn:has-text("Navigator")').first().click({ timeout: 5000 }); await page.waitForTimeout(2500); },
          async () => { await page.locator('aside.sidepanel.open button[aria-label="Close"]').first().click({ timeout: 5000 }).catch(() => {}); }],
        ["Feedback", async () => { await page.locator(".fbtab").first().click({ timeout: 5000 }); await page.waitForTimeout(800); await page.locator('.fbpointbar button:has-text("Skip")').click({ timeout: 5000 }); await page.waitForTimeout(6000); },
          async () => { await page.keyboard.press("Escape"); }],
      ];
      await page.evaluate(() => { location.hash = "#tides"; }); await page.waitForTimeout(5000);
      for (const [name, open, close] of pops) {
        if (name === "Feedback" && device === "phone") continue;          // phones open Feedback from Help
        try {
          await open();
          note(`${tag} ${name}`, await page.evaluate(SCAN));
          await page.screenshot({ path: path.join(out, `${theme}_${device}_${name.replace(/\W+/g, "_")}.jpg`), type: "jpeg", quality: 70 });
          await close(); await page.waitForTimeout(800);
        } catch (e) { console.log(`pop-up failed: ${tag} ${name}: ${String(e.message).slice(0, 100)}`); }
      }
      await ctx.close();
    }
  }
  await browser.close();
  const lines = [...found.entries()].map(([k, w]) => `${k}  [${[...w].slice(0, 4).join("; ")}${w.size > 4 ? ` +${w.size - 4}` : ""}]`).sort();
  fs.writeFileSync(path.join(out, "audit.txt"), lines.join("\n") + "\n");
  console.log(`ui audit: ${lines.length} problems`);
  lines.forEach((l) => console.log("audit: " + l));
})();
