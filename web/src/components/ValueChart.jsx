import React from "react";

// 💼 The portfolio's value as a shaded line (7 Dec 2026, mock-up "Portfolio value"): the value at each close, with
// what was paid for the positions held as a dashed line, shaded green where they were worth more than was paid and
// red where less (a new buy moves both lines, so it isn't mistaken for a gain). pts: [{ x, v, p, dot, dotted }] in
// the chart's own units (0..width); the last point may be dotted (today, still moving).
export default function ValueChart({ pts, width = 1000, height = 200, pad = 8, label, onPick, hover, setHover }) {
  if (!pts || pts.length < 2) return null;
  const all = pts.flatMap((q) => [q.v, q.p]).filter((x) => x != null);
  let lo = Math.min(...all), hi = Math.max(...all);
  if (hi - lo < hi * 0.02) { lo -= hi * 0.01; hi += hi * 0.01; }
  const Y = (v) => pad + ((hi - v) / (hi - lo || 1)) * (height - 2 * pad);
  const pieces = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i], b = pts[i + 1];
    const da = a.v - a.p, db = b.v - b.p;
    const quad = (x1, v1, p1, x2, v2, p2, up) => pieces.push(
      <path key={`${i}-${x1}`} d={`M${x1},${Y(v1)} L${x2},${Y(v2)} L${x2},${Y(p2)} L${x1},${Y(p1)} Z`} className={up ? "vcup" : "vcdown"} />);
    if (da * db >= 0) quad(a.x, a.v, a.p, b.x, b.v, b.p, da + db >= 0);
    else {
      const t = da / (da - db), x = a.x + t * (b.x - a.x), y = a.v + t * (b.v - a.v);
      quad(a.x, a.v, a.p, x, y, y, da > 0);
      quad(x, y, y, b.x, b.v, b.p, db > 0);
    }
  }
  const line = (key, from, to) => pts.slice(from, to).map((q, i) => `${i ? "L" : "M"}${q.x},${Y(q[key])}`).join(" ");
  const n = pts.length, dotted = pts[n - 1].dotted;
  const solidEnd = dotted ? n - 1 : n;
  const pick = (e) => {
    if (!setHover && !onPick) return null;
    const box = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * width;
    let best = 0;
    pts.forEach((q, i) => { if (Math.abs(q.x - x) < Math.abs(pts[best].x - x)) best = i; });
    return best;
  };
  return (
    <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" className="vchart" role="img" aria-label={label}
      onMouseMove={setHover ? (e) => setHover(pick(e)) : undefined} onMouseLeave={setHover ? () => setHover(null) : undefined}
      onClick={onPick ? (e) => { const i = pick(e); if (i != null) onPick(i); } : undefined}>
      {pieces}
      <path d={line("p", 0, n)} className="vcpaid" />
      <path d={line("v", 0, solidEnd)} className="vcline" />
      {dotted && <path d={`M${pts[n - 2].x},${Y(pts[n - 2].v)} L${pts[n - 1].x},${Y(pts[n - 1].v)}`} className="vcline vcdotted" />}
      {hover != null && pts[hover] && <line x1={pts[hover].x} x2={pts[hover].x} y1={0} y2={height} className="vchover" />}
      {/* a zero-length round-capped stroke: stays a round dot however the chart is stretched */}
      {pts.map((q, i) => (q.dot || i === hover) && <path key={i} d={`M${q.x},${Y(q.v)} L${q.x},${Y(q.v)}`} className="vcdot" />)}
    </svg>
  );
}
