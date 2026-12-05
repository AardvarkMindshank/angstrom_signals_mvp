import React, { useState } from "react";
import { T } from "../../lib/i18n.js";
import { usd, dayMonth, num } from "../../lib/format.js";

// 🎯 Max pain across expiries (5 Dec 2026, Angus's idea: slices in time). Each expiry is a translucent slice of open
// interest by strike (calls green, puts red), the nearest in front and each later one a step back and a little
// smaller (perspective); the max pain of every slice is joined in violet and the price runs through them in gold.
// Hover a slice to bring it forward; click it to open that expiry in the chart below. Heights use a square-root
// scale so a small daily expiry stays visible beside a big monthly one.
const VW = 1100, VH = 430, X0 = 34, Y0 = 392, SW = 860, DX = 40, DY = -31, HMAX = 122, K = 0.035;
const scaleAt = (i) => 1 / (1 + K * i);

export default function MaxPainStack({ data, selected, onPick }) {
  const [hover, setHover] = useState(null);
  const slices = (data && data.slices) || [];
  if (slices.length < 2) return null;
  const { lo, hi, bins } = data;
  const most = Math.max(1, ...slices.flatMap((s) => [...s.calls, ...s.puts]));
  const h = (v) => Math.sqrt(v / most) * HMAX;
  const x = (k) => ((k - lo) / (hi - lo)) * SW;
  const place = (i) => ({ s: scaleAt(i), bx: X0 + i * DX, by: Y0 + i * DY });
  const order = slices.map((_, i) => i).reverse();                  // drawn back to front
  const pts = slices.map((sl, i) => { const { s, bx, by } = place(i); return sl.max_pain == null ? null : [bx + x(sl.max_pain) * s, by, i]; }).filter(Boolean);
  const spot = data.spot;
  const spots = spot ? slices.map((_, i) => { const { s, bx, by } = place(i); return [bx + x(spot) * s, by]; }) : [];
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => lo + (hi - lo) * f);
  return (
    <div className="mpstack">
      <svg viewBox={`0 0 ${VW} ${VH}`} role="img" aria-label={T("Open interest by strike for each of the next expiries, with each one's max pain")}>
        {order.map((i) => {
          const sl = slices[i], { s, bx, by } = place(i), sw = SW * s, bw = sw / bins;
          // the picked slice stands out: solid bars and a brighter pane; the rest fade back (Angus, 6 Dec 2026)
          const on = sl.expiry === selected, lit = hover === i;
          const op = on ? 1 : lit ? 0.75 : selected ? 0.28 : 0.5;
          return (
            <g key={sl.expiry} className={"mpslice" + (on ? " on" : "") + (lit ? " lit" : "")} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
              onClick={() => onPick(sl.expiry)} role="button" tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") onPick(sl.expiry); }}>
              <title>{T("{d}: max pain {p} · {n} open · click to open it below", { d: dayMonth(sl.expiry), p: usd(sl.max_pain), n: num(Math.round(sl.total)) })}</title>
              <path d={`M${bx},${by} L${bx + sw},${by} L${bx + sw},${by - (HMAX + 12) * s} L${bx},${by - (HMAX + 12) * s} Z`} className="mpglass" />
              {sl.calls.map((v, b) => {
                const hc = h(v) * s, hp = h(sl.puts[b]) * s, x0 = bx + b * bw;
                return (
                  <React.Fragment key={b}>
                    {hc > 0.4 && <rect x={x0 + bw * 0.06} y={by - hc} width={bw * 0.42} height={hc} className="c" fillOpacity={op} />}
                    {hp > 0.4 && <rect x={x0 + bw * 0.52} y={by - hp} width={bw * 0.42} height={hp} className="p" fillOpacity={op} />}
                  </React.Fragment>
                );
              })}
              <line x1={bx} y1={by} x2={bx + sw} y2={by} className="mpbase" />
              <text x={bx + sw + 8} y={by + 4} className="mplab" fontSize={11 * s + 2}>{dayMonth(sl.expiry)}</text>
            </g>
          );
        })}
        {spots.length > 1 && <polyline points={spots.map((p) => p.join(",")).join(" ")} className="mpspot" />}
        {pts.length > 1 && <polyline points={pts.map((p) => p[0] + "," + p[1]).join(" ")} className="mppath" />}
        {pts.map(([px, py, i]) => <circle key={i} cx={px} cy={py} r={slices[i].expiry === selected ? 6 : 4.2} className="mpdot" />)}
        {ticks.map((v) => <text key={v} x={X0 + x(v)} y={Y0 + 20} className="mptick" textAnchor="middle">{usd(v)}</text>)}
      </svg>
      <div className="mpslider">
        <span className="m">{dayMonth(slices[0].expiry)}</span>
        <input type="range" min={0} max={slices.length - 1} step={1} value={Math.max(0, slices.findIndex((x) => x.expiry === selected))}
          onChange={(e) => onPick(slices[Number(e.target.value)].expiry)} aria-label={T("Expiry")}
          aria-valuetext={selected ? dayMonth(selected) : ""} />
        <span className="m">{dayMonth(slices[slices.length - 1].expiry)}</span>
        <b className="mpsel">{selected ? dayMonth(selected) : ""}</b>
      </div>
      <p className="sub">{T("Each slice is one expiry, the nearest in front: open contracts by strike, calls green and puts red. The violet line joins each expiry's max pain, the gold line is the price. Click a slice to open it below.")}</p>
    </div>
  );
}
