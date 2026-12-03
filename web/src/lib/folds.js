// 📂 Canvas remembers what you folded (Angus, 3 Dec 2026): the signal families in Signal Groups and Signal Sets, the
// "Provided by MarketNavi" examples, the Saved Sets families and the scans opened in Radar Scan. The classic editors
// keep these on window.__… objects for the session; this saves them on the device and puts them back on the next visit.
const KEY = "mn_canvas_folds";
// [the editor's window object, the part of it that is the folding (null: the whole object)]
const PARTS = [["__latFam", "shut"], ["__latSetFam", "shut"], ["__latProvOpen", null], ["__prismLib", "ideaShut"],
  ["__prismOpen", null], ["__prismInside", null]];

let loaded = false;

export function loadFolds() {
  if (loaded || typeof window === "undefined") return;
  loaded = true;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { saved = {}; }
  PARTS.forEach(([g, part]) => {
    const v = saved[g];
    if (v === undefined) return;
    if (!part) { if (window[g] === undefined) window[g] = v; return; }
    const o = window[g] || (window[g] = g === "__prismLib" ? { q: window.__prismQS || "" } : {});
    if (o[part] === undefined) o[part] = v;
  });
}

let timer = null;
export function saveFolds() {
  if (typeof window === "undefined") return;
  clearTimeout(timer);
  timer = setTimeout(() => {         // after the editor has recorded the change
    const out = {};
    PARTS.forEach(([g, part]) => {
      const o = window[g];
      const v = part ? o && o[part] : o;
      if (v !== undefined) out[g] = v;
    });
    try { localStorage.setItem(KEY, JSON.stringify(out)); } catch (e) { /* private window or full storage */ }
  }, 50);
}

// The panels the app draws itself (Try it on one asset, the built-in alerts in Radar Scan): open or not, by name.
const PANELS = "mn_canvas_panels";
export function panelOpen(name, fallback = false) {
  try { const v = (JSON.parse(localStorage.getItem(PANELS) || "{}") || {})[name]; return v === undefined ? fallback : !!v; }
  catch (e) { return fallback; }
}
export function rememberPanel(name) {
  return (e) => {
    try {
      const all = JSON.parse(localStorage.getItem(PANELS) || "{}") || {};
      all[name] = e.currentTarget.open;
      localStorage.setItem(PANELS, JSON.stringify(all));
    } catch (err) { /* private window */ }
  };
}
