// 📸 Feedback (10 Dec 2026, the approved "Feedback tab" mock-up): a picture of what's on screen, drawn by the app
// itself (html-to-image, loaded only when needed), with a red dot where the member pointed. A browser can't take a
// real screen capture without its own permission prompt, so charts and videos may come out simplified. Elements
// marked data-fbskip (the pointing overlay, the tab) are left out.

// Where the member was before they opened Help (phones open Feedback from Help, so "here" would be Help itself).
let lastPage = "";
const note = () => { const h = window.location.hash.replace(/^#/, ""); if (h && !h.startsWith("help")) lastPage = h; };
if (typeof window !== "undefined") { note(); window.addEventListener("hashchange", note); }
export const pageBefore = () => lastPage || "snapshot";
export const pageNow = () => window.location.hash.replace(/^#/, "") || "snapshot";
export const theme = () => (document.documentElement.classList.contains("night") ? "night" : "day");

const BLANK = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=";

export async function pagePicture(x, y) {
  const { toCanvas } = await import("html-to-image");
  const w = window.innerWidth, h = window.innerHeight, sx = window.scrollX, sy = window.scrollY;
  const opts = {
    width: w, height: h, pixelRatio: Math.min(2, window.devicePixelRatio || 1),
    style: { transform: `translate(${-sx}px, ${-sy}px)`, transformOrigin: "0 0", margin: "0" },
    backgroundColor: getComputedStyle(document.body).backgroundColor || "#0d1117",
    filter: (n) => !(n && n.dataset && n.dataset.fbskip !== undefined),
    imagePlaceholder: BLANK,
  };
  const run = (o) => Promise.race([toCanvas(document.body, o), new Promise((_, no) => setTimeout(() => no(new Error("slow")), 12000))]);
  let c;
  try { c = await run(opts); } catch (e) { c = await run({ ...opts, skipFonts: true }); }   // web fonts can fail: try plainer
  if (x != null && y != null) {
    const k = c.width / w, g = c.getContext("2d");
    const cx = x * k, cy = y * k, r = 9 * k;
    g.fillStyle = "rgba(239, 68, 68, 0.28)"; g.beginPath(); g.arc(cx, cy, r * 2.2, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#ef4444"; g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "#ffffff"; g.lineWidth = 2 * k; g.stroke();
  }
  return new Promise((ok, no) => c.toBlob((b) => (b ? ok(b) : no(new Error("no picture"))), "image/jpeg", 0.85));
}
