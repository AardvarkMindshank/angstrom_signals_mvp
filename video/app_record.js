// Records one training video on the new app (6 Dec 2026), signed in as the demo account, step by step and paced by
// the narration. The page is filmed as sharp JPEG frames (1920 x 1080: a 1280 x 720 page at 1.5x), not a screen
// video, so text stays crisp; app_build.py turns the frames into the video, with the zooms, voice and captions.
//
//   SCRIPT=video/training/g1-welcome.json DEMO_EMAIL=... DEMO_PASSWORD=... node video/app_record.js out/video/g1-welcome
//
// Reads <dir>/durations.json (narrate.py). Writes <dir>/frames/*.jpg with frames.json (when each was drawn),
// timeline.json (when each step starts, the zooms) and a picture of the end of every step (step_<id>.png), for
// checking without watching. The sign-in is never filmed and the password is never printed.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");
const makeHelpers = require("./app_helpers.js");
const ACTIONS = require("./app_actions.js");

const URL = process.env.APP_URL || "https://app.marketnavi.ai/";
const W = 1280, H = 720, SCALE = 1.5;
// Day (light) by default (Angus, 5 Dec 2026); a script can ask for "theme": "night" (the Ripples videos). The demo
// account's Day/night setting is left on Automatic, so the browser's colour scheme decides.
const THEME = (process.env.THEME || JSON.parse(fs.readFileSync(process.env.SCRIPT)).theme) === "night" ? "night" : "day";

(async () => {
  const dir = process.argv[2] || "out/video";
  const script = JSON.parse(fs.readFileSync(process.env.SCRIPT));
  const durations = JSON.parse(fs.readFileSync(path.join(dir, "durations.json")));
  const actions = ACTIONS[script.slug];
  if (!actions) throw new Error(`No actions for ${script.slug} in video/app_actions.js`);
  if (!process.env.DEMO_EMAIL || !process.env.DEMO_PASSWORD) throw new Error("DEMO_EMAIL or DEMO_PASSWORD is not set.");
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: SCALE, colorScheme: THEME === "night" ? "dark" : "light",
    locale: "en-GB", timezoneId: "Europe/London" });
  // The films are meant to outlast the beta: no Beta badge, no scroll bars; a visible pointer with a ripple on clicks.
  await ctx.addInitScript(() => {
    const ready = () => {
      if (!document.head || document.getElementById("demo-css")) return;
      const css = document.createElement("style");
      css.id = "demo-css";
      css.textContent = ".top .beta{display:none!important} html{scrollbar-width:none} ::-webkit-scrollbar{display:none}";
      document.head.appendChild(css);
      const p = document.createElement("div");
      p.id = "demo-pointer";
      p.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24"><path d="M3 2l7 19 2.6-7.4L20 11z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>';
      Object.assign(p.style, { position: "fixed", left: "-60px", top: "-60px", zIndex: 2147483647, pointerEvents: "none",
        transition: "transform .1s", filter: "drop-shadow(0 2px 4px rgba(0,0,0,.5))" });
      document.documentElement.appendChild(p);
      document.addEventListener("mousemove", (e) => { p.style.left = e.clientX - 4 + "px"; p.style.top = e.clientY - 3 + "px"; }, true);
      document.addEventListener("mousedown", (e) => {
        p.style.transform = "scale(.85)";
        const r = document.createElement("div");
        Object.assign(r.style, { position: "fixed", left: e.clientX - 20 + "px", top: e.clientY - 20 + "px", width: "40px",
          height: "40px", borderRadius: "50%", border: "3px solid #f0b93c", background: "rgba(240,185,60,.22)",
          zIndex: 2147483646, pointerEvents: "none", transition: "transform .5s ease-out, opacity .5s ease-out" });
        document.documentElement.appendChild(r);
        requestAnimationFrame(() => { r.style.transform = "scale(2)"; r.style.opacity = "0"; });
        setTimeout(() => r.remove(), 600);
      }, true);
      document.addEventListener("mouseup", () => { p.style.transform = ""; }, true);
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready); else ready();
    new MutationObserver(ready).observe(document, { childList: true, subtree: true });
  });
  // Sample data (sample_routes.js) for the Journal, the Trade log and the Social panel, with a "Sample data" tag in
  // the corner whenever one of them is on screen, so nobody takes it for a real member's account.
  if (script.sample) {
    await require("./sample_routes.js")(ctx, process.env.SAMPLE || "out/sample.json");
    await ctx.addInitScript(() => {
      const tag = () => {
        if (!document.body) return;
        let t = document.getElementById("demo-sample");
        if (!t) {
          t = document.createElement("div"); t.id = "demo-sample"; t.textContent = "Sample data";
          Object.assign(t.style, { position: "fixed", right: "16px", bottom: "16px", zIndex: 2147483640, pointerEvents: "none",
            font: "600 12px/1 system-ui, sans-serif", letterSpacing: ".04em", textTransform: "uppercase", color: "#7a5a12",
            background: "rgba(240,185,60,.22)", border: "1px solid rgba(240,185,60,.7)", borderRadius: "999px", padding: "6px 10px",
            transition: "opacity .3s", opacity: "0" });
          document.body.appendChild(t);
        }
        const on = /^#journal/.test(location.hash) || !!document.querySelector(".sidepanel.open [aria-selected='true']:not(.nav)");
        t.style.opacity = on ? "1" : "0";
      };
      setInterval(tag, 250);
    });
  }
  const page = await ctx.newPage();
  page.on("pageerror", (e) => console.log(`page error: ${String(e).slice(0, 300)}`));
  const h = makeHelpers(page, SCALE);

  // Sign in (not filmed).
  await page.goto(URL, { waitUntil: "domcontentloaded" });
  await page.waitForSelector('input[autocomplete="current-password"]', { timeout: 120000 });
  await page.fill('input[autocomplete="email"]', process.env.DEMO_EMAIL);
  await page.fill('input[autocomplete="current-password"]', process.env.DEMO_PASSWORD);
  await page.locator('form button[type="submit"]').first().click();
  await page.waitForSelector("header .pages", { timeout: 120000 });
  await h.settle(2500);
  const night = await page.evaluate(() => document.documentElement.classList.contains("night"));
  if (night !== (THEME === "night")) console.log(`::warning::wanted ${THEME}, but the demo account's Day/night setting is fixed: set it to Automatic`);
  if (actions.setup) await actions.setup(h);          // warm the pages, open where the film starts (not filmed)
  await page.mouse.move(640, 360);

  // Film: every frame the page draws, as a JPEG, with the moment it was drawn.
  const frames = [];
  fs.mkdirSync(path.join(dir, "frames"), { recursive: true });
  const cdp = await ctx.newCDPSession(page);
  cdp.on("Page.screencastFrame", async (f) => {
    const name = `${String(frames.length).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(dir, "frames", name), Buffer.from(f.data, "base64"));
    frames.push([f.metadata.timestamp, name]);
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: W * SCALE, maxHeight: H * SCALE, everyNthFrame: 1 });
  // Nudge one frame out at once (the screencast only sends a frame when something changes).
  await page.mouse.move(641, 360); await page.mouse.move(640, 360);
  await page.waitForTimeout(600);
  const start = Date.now() / 1000;
  h.t0 = start * 1000;
  const timeline = [];
  for (const step of script.steps) {
    const entry = { id: step.id, start: h.now(), say: step.say };
    timeline.push(entry);
    h.stepEntry = entry;
    const fn = actions[step.id];
    if (!fn) console.log(`step ${step.id}: no action (the screen stays as it is)`);
    h.stepT = entry.start;
    // when each "|" part of the line starts, from the step's start (narrate.py leaves 0.35 s between parts)
    h.parts = []; (durations[`${step.id}#parts`] || []).reduce((s, len) => { h.parts.push(s); return s + len + 0.35; }, 0);
    try { if (fn) await fn(h, durations[step.id]); } catch (e) { console.log(`step ${step.id}: ${String(e).split("\n")[0]}`); }
    const t = entry.start;                              // h.arrived() may have moved it on
    const wanted = t + durations[step.id] + 0.8;
    if (h.now() < wanted) await page.waitForTimeout((wanted - h.now()) * 1000);
    else console.log(`step ${step.id}: the actions took ${(h.now() - t - durations[step.id]).toFixed(1)} s longer than the voice`);
    await page.screenshot({ path: path.join(dir, `step_${step.id}.png`) }).catch(() => {});
  }
  if (h.zoomed) await h.unzoom();
  await page.waitForTimeout(1200);
  const end = h.now();
  await cdp.send("Page.stopScreencast").catch(() => {});
  await page.waitForTimeout(300);
  fs.writeFileSync(path.join(dir, "frames.json"), JSON.stringify(frames.map(([ts, name]) => [ts - start, name])));
  fs.writeFileSync(path.join(dir, "timeline.json"), JSON.stringify({ steps: timeline, zooms: h.zooms, end, size: [W * SCALE, H * SCALE] }, null, 1));
  await browser.close();
  console.log(`${frames.length} frames; ` + JSON.stringify(timeline.map((s) => [s.id, s.start.toFixed(1)])));
})();
