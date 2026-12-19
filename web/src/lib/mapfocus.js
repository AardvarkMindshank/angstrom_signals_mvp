// 🗺️ What Canvas has open, for the map strip along the bottom (Angus, 19 Dec 2026): one shared "selected item" that
// every Canvas section reports to, and the map follows. tests/test_canvas_map.py fails if a section stops reporting.
//   focus: { kind: "group" | "set" | "funnel", id: map id of a provided item ("g:trend", "t:M1", "f:crypto-day") or
//            null for your own, name, up: what it is built from (map ids, or {name} for your own Groups and Sets) }
let current = null;
const subs = new Set();

export function mapId(start) {
  const s = String(start || "");
  if (s.startsWith("starter:")) return "g:" + s.replace(/^(starter:)+/, "");   // the Open menu's key: starter:starter:trend
  if (s.startsWith("pv:")) return "t:" + s.slice(3);
  if (s.startsWith("new:")) return "f:" + s.slice(4);
  return null;
}

export function reportFocus(f) {
  const same = JSON.stringify(f) === JSON.stringify(current);
  current = f;
  if (!same) subs.forEach((fn) => fn(current));
}

export function readFocus() { return current; }

export function onFocus(fn) { subs.add(fn); return () => subs.delete(fn); }

// Opening what is already in the address does nothing, so the map also tells the open section directly
export function openFromMap(id) {
  const h = hrefOf(id);
  if (!h) return;
  if (window.location.hash.slice(1) !== h) { window.location.hash = h; return; }
  const [, section, ...rest] = h.split("/");
  window.dispatchEvent(new CustomEvent("mn-map-open", { detail: { section, key: rest.join("/") } }));
}

// Where Canvas opens a map node: provided Groups, Sets and funnels (signals have no page of their own)
export function hrefOf(id) {
  if (id.startsWith("g:")) return "canvas/groups/starter:starter:" + id.slice(2);
  if (id.startsWith("t:")) return "canvas/sets/pv:" + id.slice(2);
  if (id.startsWith("f:")) return "canvas/funnels/new:" + id.slice(2);
  return null;
}
