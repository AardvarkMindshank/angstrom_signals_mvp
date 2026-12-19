// 🗺️ What Canvas has open, for the map strip along the bottom (Angus, 19 Dec 2026): one shared "selected item" that
// every Canvas section reports to, and the map follows. tests/test_canvas_map.py fails if a section stops reporting.
//   focus: { kind: "group" | "set" | "funnel", id: map id of a provided item ("g:trend", "t:M1", "f:crypto-day") or
//            null for your own, name, up: what it is built from (map ids, or {name} for your own Groups and Sets) }
let current = null;
const subs = new Set();

export function mapId(start) {
  const s = String(start || "");
  if (s.startsWith("starter:")) return "g:" + s.slice(8);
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

// Where Canvas opens a map node: provided Groups, Sets and funnels (signals have no page of their own)
export function hrefOf(id) {
  if (id.startsWith("g:")) return "canvas/groups/starter:" + id.slice(2);
  if (id.startsWith("t:")) return "canvas/sets/pv:" + id.slice(2);
  if (id.startsWith("f:")) return "canvas/funnels/new:" + id.slice(2);
  return null;
}
