// What a training video does on the new app (6 Dec 2026): glide the pointer (eased, like a hand), press, type, open a
// page, spotlight the thing being explained, and zoom the picture in on it. The pointer and the spotlight are drawn on
// the page; the zoom is applied afterwards (app_build.py), from the boxes recorded here, so the page itself never moves.
module.exports = function makeHelpers(page, scale) {
  const h = { page, zooms: [], t0: null };
  page.setDefaultTimeout(15000);
  h.wait = (ms) => page.waitForTimeout(ms);
  // Wait for the k-th "|" part of the step's line to begin (so a movement lands on the words that name it).
  h.part = async (k, lead = 0.2) => {
    const at = (h.parts || [])[k];
    if (at == null) return;
    const left = h.stepT + at - lead - h.now();
    if (left > 0) await page.waitForTimeout(left * 1000);
  };
  // The new page is on screen: start the step's voice now, less a little (the narration leads the picture by
  // `lead` seconds, never by more), instead of when the step began (Angus, 6 Dec 2026: Canvas lagged its words).
  h.arrived = (lead = 1.8) => {
    const t = Math.max(h.stepT, h.now() - lead);
    if (h.stepEntry) h.stepEntry.start = t;
    h.stepT = t;
  };
  h.loc = (sel) => (typeof sel === "string" ? page.locator(sel).first() : sel);
  h.now = () => (h.t0 == null ? 0 : (Date.now() - h.t0) / 1000);
  let at = { x: 640, y: 360 };

  // Wait until the page has drawn: no "Loading…" left in the main area and no route change running.
  h.settle = async (ms = 500) => {
    await page.waitForTimeout(ms);
    await page.waitForFunction(() => !document.querySelector(".navbusy")
      && ![...document.querySelectorAll("main .empty, main .sub, main p")].some((n) => /^Loading…$/.test(n.textContent.trim())),
      null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(300);
  };
  // Move the pointer along an eased path (slow start, slow finish), as a hand does.
  h.moveTo = async (x, y, ms = 650) => {
    // h.moveSteps caps the pointer's steps on heavy pages (Ripples), where each move takes a while to draw
    const steps = Math.min(h.moveSteps || 1e9, Math.max(8, Math.round(ms / 16))), from = { ...at };
    for (let i = 1; i <= steps; i++) {
      const k = i / steps, e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
      await page.mouse.move(from.x + (x - from.x) * e, from.y + (y - from.y) * e);
      await page.waitForTimeout(ms / steps);
    }
    at = { x, y };
  };
  h.box = async (sel) => {
    const l = h.loc(sel);
    await l.scrollIntoViewIfNeeded({ timeout: 8000 }).catch(() => {});
    return l.boundingBox();
  };
  h.glide = async (sel, pause = 300) => {
    const b = await h.box(sel);
    if (b) await h.moveTo(b.x + Math.min(b.width / 2, 60), b.y + b.height / 2);
    await page.waitForTimeout(pause);
    return b;
  };
  h.press = async (sel, settle = true) => {
    await h.glide(sel, 200);
    await h.loc(sel).click({ timeout: 10000 });
    if (settle) await h.settle();
  };
  h.type = async (sel, text) => {
    await h.press(sel, false);
    await h.loc(sel).pressSequentially(text, { delay: 70 });
    await h.settle(400);
  };
  // One of the six pages in the top bar, by its address (#snapshot, #signals, …): clicked, as a member would.
  h.go = async (key) => {
    if (h.zoomed) await h.unzoom();
    await h.press(`header .pages a[href="#${key}"]`);
    await page.evaluate(() => window.scrollTo({ top: 0 }));
    await h.settle(800);
  };
  h.scroll = async (y, ms = 900) => {
    if (h.zoomed) await h.unzoom();              // a zoom box belongs to what was on screen: never carried over a scroll
    // Unhurried, so the eye can follow (Angus, 6 Dec 2026): at least 1.2 s, and about 2.6 ms per pixel travelled.
    const dist = Math.abs(y - (await page.evaluate(() => window.scrollY)));
    ms = Math.max(ms, 1200, Math.min(4200, dist * 2.6));
    await page.evaluate(([y, ms]) => {
      const from = window.scrollY, t0 = performance.now();
      const run = (t) => { const k = Math.min(1, (t - t0) / ms), e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        window.scrollTo(0, from + (y - from) * e); if (k < 1) requestAnimationFrame(run); };
      requestAnimationFrame(run);
    }, [y, ms]);
    await page.waitForTimeout(ms + 150);
  };
  // Scroll so an element sits a little below the top bar.
  h.scrollTo = async (sel, ms = 900) => {
    const y = await h.loc(sel).evaluate((n) => n.getBoundingClientRect().top + window.scrollY - 84).catch(() => null);
    if (y != null) await h.scroll(Math.max(0, y), ms);
  };
  // A soft spotlight: the rest of the page dims a little and a rounded gold outline sits around the thing explained.
  h.spot = async (sel, pad = 8) => {
    const b = await h.box(sel);
    if (!b) return;
    await page.evaluate(([x, y, w, hgt]) => {
      let s = document.getElementById("demo-spot");
      if (!s) {
        s = document.createElement("div"); s.id = "demo-spot";
        Object.assign(s.style, { position: "fixed", zIndex: 2147483600, pointerEvents: "none", borderRadius: "12px",
          border: "2px solid rgba(240,185,60,.95)", boxShadow: "0 0 0 9999px rgba(3,7,18,.38), 0 0 24px rgba(240,185,60,.35)",
          transition: "all .45s cubic-bezier(.4,0,.2,1), opacity .35s", opacity: "0" });
        document.documentElement.appendChild(s);
      }
      if (s.style.opacity !== "1") {             // hidden: jump to the new place, then fade in (no slide across)
        s.style.transition = "none";
        Object.assign(s.style, { left: x + "px", top: y + "px", width: w + "px", height: hgt + "px" });
        void s.offsetWidth;
        s.style.transition = "all .45s cubic-bezier(.4,0,.2,1), opacity .35s";
      } else Object.assign(s.style, { left: x + "px", top: y + "px", width: w + "px", height: hgt + "px" });
      requestAnimationFrame(() => { s.style.opacity = "1"; });
    }, [b.x - pad, b.y - pad, b.width + pad * 2, b.height + pad * 2]);
    await page.waitForTimeout(450);
  };
  // Extra styles for this film only (on the page, never saved to the account).
  h.css = (text) => h.page.addStyleTag({ content: text });
  h.unspot = async () => {
    await page.evaluate(() => { const s = document.getElementById("demo-spot"); if (s) s.style.opacity = "0"; });
    await page.waitForTimeout(350);
  };
  // Zoom the picture in on an element (or a box in page pixels), keeping the frame's 16:9 shape; h.unzoom() goes back.
  // Recorded only: app_build.py eases the zoom in and out over about 0.8 s.
  h.zoom = async (sel, margin = 60, most = 1.8) => {
    let b;
    if (Array.isArray(sel)) {                    // several elements: the box around all of them
      const bs = (await Promise.all(sel.map((s) => h.loc(s).boundingBox().catch(() => null)))).filter(Boolean);
      if (bs.length) { const x = Math.min(...bs.map((q) => q.x)), y = Math.min(...bs.map((q) => q.y));
        b = { x, y, width: Math.max(...bs.map((q) => q.x + q.width)) - x, height: Math.max(...bs.map((q) => q.y + q.height)) - y }; }
    } else b = typeof sel === "object" && sel && "width" in sel ? sel : await h.box(sel);
    if (!b) return;
    const vw = 1280, vh = 720;
    let w = Math.max(b.width + margin * 2, vw / most), hh = Math.max(b.height + margin * 2, vh / most);
    if (w / hh > vw / vh) hh = w * vh / vw; else w = hh * vw / vh;
    w = Math.min(w, vw); hh = Math.min(hh, vh);
    const x = Math.min(Math.max(b.x + b.width / 2 - w / 2, 0), vw - w), y = Math.min(Math.max(b.y + b.height / 2 - hh / 2, 0), vh - hh);
    h.zooms.push({ t: h.now(), box: [x * scale, y * scale, w * scale, hh * scale] });
    h.zoomed = true;
  };
  h.unzoom = async () => { h.zooms.push({ t: h.now(), box: null }); h.zoomed = false; await page.waitForTimeout(250); };
  // A summary box over the page: a kicker, a title and bullet points appearing one by one (Angus liked these in the
  // old videos; 6 Dec 2026: every line now gets the same bullet, and a long line wraps under its own text, never
  // under the bullet). h.uncard() fades it away.
  h.card = async ({ kicker, title, lines = [], foot }) => {
    if (h.zoomed) await h.unzoom();
    // 6 Dec 2026 (Angus: summaries vanished before anyone could read them): a card stays up at least as long as it
    // takes to read. 7 Dec: "now OK, maybe slightly too long", so 2 seconds plus a second for every 3.2 words.
    const words = [kicker, title, ...lines, foot].filter(Boolean).join(" ").split(/\s+/).length;
    h.cardUntil = h.now() + 2 + words / 3.2;
    await page.evaluate(([kicker, title, lines, foot]) => {
      document.getElementById("demo-card")?.remove();
      const dark = document.documentElement.classList.contains("night");
      const veil = document.createElement("div");
      veil.id = "demo-card";
      Object.assign(veil.style, { position: "fixed", inset: "0", zIndex: 2147483600, pointerEvents: "none",
        background: dark ? "rgba(2,6,23,.55)" : "rgba(15,23,42,.38)", display: "flex", alignItems: "center", justifyContent: "center",
        opacity: "0", transition: "opacity .5s" });
      const c = document.createElement("div");
      Object.assign(c.style, { background: dark ? "#111a2e" : "#fff", color: dark ? "#f1f5f9" : "#0b2d6b", borderRadius: "18px",
        padding: "30px 40px 28px", width: "640px", boxShadow: "0 20px 60px rgba(0,0,0,.35)",
        border: dark ? "1px solid rgba(255,255,255,.08)" : "none",
        font: "19px/1.45 Inter, system-ui, sans-serif", transform: "translateY(12px)", transition: "transform .5s" });
      const add = (text, css) => { const n = document.createElement("div"); n.textContent = text; Object.assign(n.style, css); c.appendChild(n); return n; };
      if (kicker) add(kicker, { font: "700 14px Inter, system-ui, sans-serif", letterSpacing: ".08em", textTransform: "uppercase",
        color: "#c9971f", marginBottom: "6px" });
      add(title, { font: "700 30px/1.2 Inter, system-ui, sans-serif", marginBottom: lines.length ? "16px" : "0" });
      const list = document.createElement("ul");
      Object.assign(list.style, { listStyle: "none", margin: "0", padding: "0" });
      lines.forEach((t, i) => {
        const li = document.createElement("li");
        Object.assign(li.style, { display: "grid", gridTemplateColumns: "30px 1fr", alignItems: "start", padding: "6px 0",
          color: dark ? "#cbd5e1" : "#334155", opacity: "0", transform: "translateX(-6px)",
          transition: `opacity .45s ${0.4 + i * 0.45}s, transform .45s ${0.4 + i * 0.45}s` });
        const dot = document.createElement("span");
        Object.assign(dot.style, { width: "20px", height: "20px", marginTop: "3px", borderRadius: "50%", background: "#16a34a",
          color: "#fff", font: "700 12px/20px Inter, system-ui, sans-serif", textAlign: "center" });
        dot.textContent = "✓";
        const txt = document.createElement("span");
        txt.textContent = String(t).replace(/^✓\s*/, "");
        li.appendChild(dot); li.appendChild(txt); list.appendChild(li);
        requestAnimationFrame(() => requestAnimationFrame(() => { li.style.opacity = "1"; li.style.transform = "none"; }));
      });
      c.appendChild(list);
      if (foot) add(foot, { marginTop: "14px", font: "15px/1.4 Inter, system-ui, sans-serif", color: dark ? "#94a3b8" : "#64748b" });
      veil.appendChild(c);
      document.documentElement.appendChild(veil);
      requestAnimationFrame(() => { veil.style.opacity = "1"; c.style.transform = "none"; });
    }, [kicker, title, lines, foot]);
    await page.waitForTimeout(700);
  };
  h.uncard = async () => {
    const left = (h.cardUntil || 0) - h.now();
    if (left > 0) await page.waitForTimeout(left * 1000);
    await page.evaluate(() => { const v = document.getElementById("demo-card"); if (v) { v.style.opacity = "0"; setTimeout(() => v.remove(), 600); } });
    await page.waitForTimeout(650);
  };
  return h;
};
