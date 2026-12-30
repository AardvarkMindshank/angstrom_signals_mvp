// 💸 How the money moves (docs/design/whole_trade.md, G): cash and sales on the left, through each platform, into the ideas.
// Pale = planned, solid = the platform already shows it. The sums are lib/george.js's.
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import { STYLE_COLOR, usd } from "./georgeKit.jsx";

export default function Flow({ src, dst, names }) {
  const box = useRef(null), [W, setW] = useState(1100), [tip, setTip] = useState(null), key = [...src, ...dst].map((n) => n.id + n.done + Math.round(n.usd)).join();
  useLayoutEffect(() => { const el = box.current, ro = new ResizeObserver(() => setW(el.clientWidth || 1100)); ro.observe(el); setW(el.clientWidth || 1100); return () => ro.disconnect(); }, []);
  useEffect(() => setTip(null), [key]);
  const wide = W > 700, C = (n) => STYLE_COLOR[n.style], P = [...new Set(src.map((n) => n.at))];
  const gap = wide ? 14 : 12, slot = 38, big = 18, x0 = wide ? 200 : 112, x2 = W - (wide ? 200 : 108), xm = (x0 + x2) / 2, bw = 9, pw = wide ? 96 : 28;
  // a platform's two sides share one block, so a busy platform never drifts away from its own bands
  const place = (k) => { let y = 6; const S = [], D = [], M = []; for (const p of P) { const go = (l, out) => { let q = y; for (const n of l) { const h = n.usd > 0 ? Math.max(3, n.usd * k) : 0, r = Math.max(h, slot); out.push({ ...n, y: q + (r - h) / 2, h }); q += r + gap; } return q; };
    const a = S.length, y1 = go(src.filter((n) => n.at === p), S), y2 = go(dst.filter((n) => n.at === p), D), mine = S.slice(a), h = Math.max(26, mine.reduce((t, n) => t + n.h, 0)), end = Math.max(y1, y2) - gap; M.push({ id: p, y: (y + end) / 2 - h / 2, h, end }); y = end + big; } return { S, D, M, y }; };
  // the whole picture's money is always the same height, so a band's width means the same on every visit
  const { S, D, M, y: H } = place((wide ? 240 : 200) / Math.max(1, src.reduce((a, n) => a + n.usd, 0))), bands = [];
  const band = (xa, ya, ha, xb, yb, hb) => { const m = (xa + xb) / 2; return `M${xa} ${ya} C${m} ${ya} ${m} ${yb} ${xb} ${yb} L${xb} ${yb + hb} C${m} ${yb + hb} ${m} ${ya + ha} ${xa} ${ya + ha}Z`; }, line = (xa, ya, xb, yb) => { const m = (xa + xb) / 2; return `M${xa} ${ya} C${m} ${ya} ${m} ${yb} ${xb} ${yb}`; };
  const name = (n) => (n.cash ? T("Cash") : n.name);
  for (const m of M) {
    const t1 = S.filter((n) => n.at === m.id), t2 = D.filter((n) => n.at === m.id), all = (l) => l.reduce((a, n) => a + n.usd, 0) || 1; let y = m.y;
    for (const n of t1) { const h = (n.usd / all(t1)) * m.h; bands.push({ n, side: "s", d: band(x0, n.y, n.h, xm - pw / 2, y, h), l: line(x0, n.y + n.h / 2, xm - pw / 2, y + h / 2), h: n.h, tip: n.cash ? T("{v} in cash on {platform}", { v: usd(n.usd), platform: names[m.id] }) : n.done ? T("{name}: {v}, done", { name: n.name, v: usd(n.usd) }) : T("{name}: {v}, planned", { name: n.name, v: usd(n.usd) }) }); y += h; }
    y = m.y;
    for (const n of t2) { const h = (n.usd / all(t2)) * m.h; bands.push({ n, side: "d", d: band(xm + pw / 2, y, h, x2, n.y, n.h), l: line(xm + pw / 2, y + h / 2, x2, n.y + n.h / 2), h: n.h, tip: n.cash ? T("{v} stays as cash on {platform}", { v: usd(n.usd), platform: names[m.id] }) : n.done ? T("{name}: {v}, done", { name: n.name, v: usd(n.usd) }) : T("{name}: {v}, planned", { name: n.name, v: usd(n.usd) }) }); y += h; }
  }
  const lab = (n, x, end) => <text key={"t" + n.id} className={"gf-lab" + (n.done ? " done" : "")} textAnchor={end ? "end" : "start"}><tspan x={x} y={n.y + n.h / 2 - 3}>{(() => { const full = n.cash ? (end ? (wide ? T("Cash now") : T("Cash")) : wide ? T("Stays as cash") : T("Cash")) : !end && n.held && wide ? T("Add {name}", { name: n.name }) : end && wide ? (n.part ? T("Sell part of {name}", { name: n.name }) : n.short ? T("Close {name}", { name: n.name }) : T("Sell {name}", { name: n.name })) : n.name, max = wide ? 25 : end ? 11 : 12; return full.length > max ? full.slice(0, max - 1) + "…" : full; })()}</tspan><tspan x={x} dy="16" className="v">{n.done ? "✓ " : ""}{usd(n.usd)}</tspan></text>;
  const short = (t, h) => { const max = wide ? 12 : Math.floor(h / 8); return t.length > max ? t.slice(0, Math.max(1, max - 1)) + "…" : t; };
  return (
    <div ref={box} className="gf"><svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="group" aria-label={T("From your cash and what is sold, through each platform, into the ideas")}>
      <defs>{["s", "d"].flatMap((sd) => Object.entries(STYLE_COLOR).map(([s, c]) => <linearGradient key={sd + s} id={`gf-${sd}-${s}`} x1="0" x2="1" y1="0" y2="0"><stop offset="0" stopColor={sd === "s" ? c : "var(--t-slate)"} /><stop offset="1" stopColor={sd === "s" ? "var(--t-slate)" : c} /></linearGradient>))}</defs>
      {bands.map((b) => { const st = b.n.cash ? "still" : b.n.done ? "done" : "plan"; return b.h > 0 && <g key={b.n.id + b.side} className={"gf-b " + st + (tip && tip.id !== b.n.id ? " dim" : "")} tabIndex={0} role="button" aria-label={b.tip} onPointerEnter={(e) => e.pointerType === "mouse" && setTip({ id: b.n.id, t: b.tip })} onPointerLeave={(e) => e.pointerType === "mouse" && setTip(null)} onFocus={() => setTip({ id: b.n.id, t: b.tip })} onBlur={() => setTip(null)} onClick={() => setTip({ id: b.n.id, t: b.tip })}>
        <path d={b.d} fill={`url(#gf-${b.side}-${b.n.style})`} />{st === "plan" && b.h > 7 && [0, 1].map((i) => <circle key={i} r="2.6" className="gf-dot" fill={C(b.n)}><animateMotion dur="5.5s" begin={i * -2.7 + "s"} repeatCount="indefinite" path={b.l} /></circle>)}</g>; })}
      {S.map((n) => <rect key={n.id} x={x0 - bw} y={n.y} width={bw} height={n.h} rx="3" fill={C(n)} />)}{S.map((n) => lab(n, x0 - bw - 8, true))}
      {D.map((n) => <rect key={n.id} x={x2} y={n.y} width={bw} height={n.h} rx="3" fill={C(n)} />)}{D.map((n) => lab(n, x2 + bw + 8, false))}
      {M.map((m) => <g key={m.id}><title>{names[m.id]}</title><rect x={xm - pw / 2} y={m.y} width={pw} height={m.h} rx="9" className="gf-plat" /><text className="gf-pn" textAnchor="middle" transform={wide ? `translate(${xm} ${m.y + m.h / 2 + 5})` : `translate(${xm + 5} ${m.y + m.h / 2}) rotate(-90)`}>{short(names[m.id], m.h)}</text></g>)}
    </svg><p className={"gf-tip" + (tip ? " told" : "")} role="status">{tip ? tip.t : wide ? T("Point at a band to see what it is.") : T("Tap a band to see what it is.")}</p></div>);
}
