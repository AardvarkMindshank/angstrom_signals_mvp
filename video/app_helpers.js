// What a training video does on the new app (6 Dec 2026): glide the pointer (eased, like a hand), press, type, open a
// page, spotlight the thing being explained, and zoom the picture in on it. The pointer and the spotlight are drawn on
// the page; the zoom is applied afterwards (app_build.py), from the boxes recorded here, so the page itself never moves.
module.exports = function makeHelpers(page, scale) {
  const h = { page, zooms: [], t0: null };
  page.setDefaultTimeout(15000);
  h.wait = (ms) => page.waitForTimeout(ms);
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
    const steps = Math.max(8, Math.round(ms / 16)), from = { ...at };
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
      Object.assign(s.style, { left: x + "px", top: y + "px", width: w + "px", height: hgt + "px" });
      requestAnimationFrame(() => { s.style.opacity = "1"; });
    }, [b.x - pad, b.y - pad, b.width + pad * 2, b.height + pad * 2]);
    await page.waitForTimeout(450);
  };
  h.unspot = async () => {
    await page.evaluate(() => { const s = document.getElementById("demo-spot"); if (s) s.style.opacity = "0"; });
    await page.waitForTimeout(350);
  };
  // Zoom the picture in on an element (or a box in page pixels), keeping the frame's 16:9 shape; h.unzoom() goes back.
  // Recorded only: app_build.py eases the zoom in and out over about 0.8 s.
  h.zoom = async (sel, margin = 60, most = 1.8) => {
    const b = typeof sel === "object" && sel && "width" in sel ? sel : await h.box(sel);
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
  return h;
};
