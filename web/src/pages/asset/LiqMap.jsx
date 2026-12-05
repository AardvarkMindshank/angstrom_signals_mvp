import React from "react";
import { T } from "../../lib/i18n.js";
import { usd, compact, pct } from "../../lib/format.js";

// 🔥 The liquidation map (5 Dec 2026, from Drew's CoinGlass screens): where leveraged positions would be force-closed,
// by price and by leverage, from MarketNavi's own estimate (liquidation_levels.py: open interest built up over the
// last week, split by the long/short ratio and a common leverage mix). Longs below the price, shorts above; the two
// lines add them up away from the price.
const COLOURS = { 100: "#f97316", 50: "#facc15", 25: "#818cf8", 10: "#38bdf8", 5: "#2dd4bf" };
const VW = 1100, VH = 360, L = 58, R = 74, TOP = 16, BOT = 34, BINS = 110;

export default function LiqMap({ map, price, updated }) {
  const rows = (map && map.rows) || [];
  const levs = (map && map.leverage) || [];
  if (!price || rows.length < 3) return null;
  const lo = price * 0.85, hi = price * 1.15, w = (hi - lo) / BINS, pw = VW - L - R, ph = VH - TOP - BOT;
  const bins = [...Array(BINS)].map(() => levs.map(() => 0));
  const side = [...Array(BINS)].map(() => "");
  rows.forEach(([p, s, ...v]) => {
    const b = Math.floor((p - lo) / w);
    if (b < 0 || b >= BINS) return;
    v.forEach((x, j) => { bins[b][j] += x || 0; });
    side[b] = s;
  });
  const tot = bins.map((b) => b.reduce((a, x) => a + x, 0));
  const most = Math.max(1, ...tot);
  const pb = Math.floor((price - lo) / w);
  const down = [], up = [];
  let acc = 0;
  for (let b = pb; b >= 0; b--) { acc += side[b] === "l" ? tot[b] : 0; down.push([b, acc]); }
  const downTotal = acc;
  acc = 0;
  for (let b = pb + 1; b < BINS; b++) { acc += side[b] === "s" ? tot[b] : 0; up.push([b, acc]); }
  const upTotal = acc;
  const cm = Math.max(1, downTotal, upTotal);
  const bw = pw / BINS, X = (b) => L + (b + 0.5) * bw, Y = (v) => TOP + ph - (v / most) * ph, YC = (v) => TOP + ph - (v / cm) * ph;
  const path = (pts) => pts.map(([b, v], i) => `${i ? "L" : "M"}${X(b).toFixed(1)},${YC(v).toFixed(1)}`).join(" ");
  const area = (pts) => `${path(pts)} L${X(pts[pts.length - 1][0]).toFixed(1)},${TOP + ph} L${X(pts[0][0]).toFixed(1)},${TOP + ph} Z`;
  const px = L + ((price - lo) / (hi - lo)) * pw;
  const order = [...levs].sort((a, b) => b - a);           // stacked from 100x at the bottom up to 10x
  const ticks = [-0.15, -0.1, -0.05, 0, 0.05, 0.1, 0.15];
  return (
    <div className="liqmap">
      <svg viewBox={`0 0 ${VW} ${VH}`} role="img" aria-label={T("Estimated liquidations by price and leverage")}>
        {[0, 0.25, 0.5, 0.75, 1].map((f) => <g key={f}><line x1={L} x2={L + pw} y1={TOP + ph * f} y2={TOP + ph * f} className="grid" />
          <text x={L - 8} y={TOP + ph * f + 4} textAnchor="end" className="tick">{compact(most * (1 - f))}</text>
          <text x={L + pw + 8} y={TOP + ph * f + 4} className="tick">{compact(cm * (1 - f))}</text></g>)}
        {down.length > 1 && <path d={area(down)} className="cum down" />}
        {up.length > 1 && <path d={area(up)} className="cum up" />}
        {bins.map((b, i) => {
          if (!tot[i]) return null;
          let y = TOP + ph;
          return (
            <g key={i}><title>{side[i] === "l" ? T("{p}: {v} of longs would be closed", { p: usd(lo + (i + 0.5) * w), v: compact(tot[i]) }) : T("{p}: {v} of shorts would be closed", { p: usd(lo + (i + 0.5) * w), v: compact(tot[i]) })}</title>
              {order.map((lev) => {
                const v = b[levs.indexOf(lev)], hgt = (v / most) * ph;
                if (hgt <= 0.2) return null;
                y -= hgt;
                return <rect key={lev} x={L + i * bw + 0.5} y={y} width={Math.max(0.5, bw - 1)} height={hgt} fill={COLOURS[lev]} />;
              })}
            </g>
          );
        })}
        {down.length > 1 && <path d={path(down)} className="line down" />}
        {up.length > 1 && <path d={path(up)} className="line up" />}
        <line x1={px} x2={px} y1={TOP} y2={TOP + ph} className="now" />
        <text x={px + 6} y={TOP + 12} className="nowlab">{T("Price {p}", { p: usd(price) })}</text>
        {ticks.map((f) => <text key={f} x={L + ((price * (1 + f) - lo) / (hi - lo)) * pw} y={VH - 12} textAnchor="middle" className="tick">{usd(price * (1 + f))}</text>)}
      </svg>
      <div className="gexkey m">
        {order.map((lev) => <span key={lev}><i style={{ background: COLOURS[lev] }} />{lev}x</span>)}
        <span><i className="mpp" />{T("longs closed if the price falls, added up: {v} by {p}", { v: compact(downTotal), p: pct(-15, 0) })}</span>
        <span><i className="mpc" />{T("shorts closed if it rises, added up: {v} by {p}", { v: compact(upTotal), p: pct(15, 0) })}</span>
      </div>
      <p className="sub">{T("Estimated from the last week of open interest on the main futures exchanges, split by the long/short ratio and a typical leverage mix, the way public liquidation maps are built: a rough guide, not part of any reading.")}{updated ? " " + updated : ""}</p>
    </div>
  );
}
