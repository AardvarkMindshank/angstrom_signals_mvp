// 🔔 Alert sounds (Angus, 4 Dec 2026): a short sound when an alert arrives while MarketNavi is open in a browser tab,
// a different one per kind of alert (Settings → Alerts → Sounds, kept for the account: settings.alert_sound). The
// sounds are made here with the browser's audio (no files). Browsers only allow sound after the page has been
// clicked or tapped once, so the first click on the page unlocks it.

export const SOUNDS = ["ting", "chime", "drop", "pop", "bell"];
export const DEFAULTS = { on: false, news: "ting", reading: "chime", other: "pop" };

let ctx = null;
function audio() {
  if (ctx) return ctx;
  const A = window.AudioContext || window.webkitAudioContext;
  if (!A) return null;
  try { ctx = new A(); } catch (e) { ctx = null; }
  return ctx;
}
// The first click or key on the page wakes the audio up (the browser's rule).
if (typeof window !== "undefined") {
  const wake = () => { const c = audio(); if (c && c.state === "suspended") c.resume().catch(() => {}); };
  window.addEventListener("pointerdown", wake, { passive: true });
  window.addEventListener("keydown", wake);
}

// One note: a frequency (or a slide from one to another), a shape, a start, a length and a loudness.
function note(c, { f, to, type = "sine", at = 0, len = 0.5, vol = 0.18 }) {
  const o = c.createOscillator(), g = c.createGain(), t0 = c.currentTime + at;
  o.type = type;
  o.frequency.setValueAtTime(f, t0);
  if (to) o.frequency.exponentialRampToValueAtTime(to, t0 + len * 0.8);
  g.gain.setValueAtTime(0.0001, t0);
  g.gain.exponentialRampToValueAtTime(vol, t0 + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + len);
  o.connect(g).connect(c.destination);
  o.start(t0); o.stop(t0 + len + 0.05);
}

const SHAPES = {
  ting: [{ f: 1568, len: 0.7, vol: 0.16 }, { f: 3136, len: 0.35, vol: 0.04 }],
  chime: [{ f: 880, len: 0.45 }, { f: 1319, at: 0.13, len: 0.6 }],
  drop: [{ f: 1100, to: 520, len: 0.35, vol: 0.2 }],
  pop: [{ f: 620, type: "triangle", len: 0.12, vol: 0.25 }, { f: 930, type: "triangle", at: 0.07, len: 0.1, vol: 0.18 }],
  bell: [{ f: 660, len: 1.4, vol: 0.14 }, { f: 1650, len: 0.9, vol: 0.05 }, { f: 2640, len: 0.5, vol: 0.03 }],
};

// Play a sound now; false when the browser won't (not clicked yet, or no audio).
export function play(name) {
  const c = audio(), shape = SHAPES[name];
  if (!c || !shape) return false;
  if (c.state === "suspended") { c.resume().catch(() => {}); if (c.state === "suspended") return false; }
  shape.forEach((n) => note(c, n));
  return true;
}

// Which sound an alert gets: news alerts, reading alerts (a colour border crossed) or anything else.
const READING = ["BULLISH_THRESHOLD", "BEARISH_THRESHOLD", "TREND_UP", "TREND_DOWN", "STRETCH_UP", "STRETCH_DOWN", "FLOW_UP", "FLOW_DOWN"];
export function kindOf(alertType) {
  const k = String(alertType || "");
  return k.startsWith("news_") ? "news" : READING.includes(k) ? "reading" : "other";
}
export function soundFor(prefs, alertType) {
  const p = { ...DEFAULTS, ...(prefs || {}) };
  if (!p.on) return null;
  const s = p[kindOf(alertType)];
  return SOUNDS.includes(s) ? s : null;
}
