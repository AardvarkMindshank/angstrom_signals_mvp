import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import { usd, dayMonth, num } from "../../lib/format.js";
import { useNight } from "../../components/SentimentChart.jsx";

// 🎯 Max pain across expiries as a wavetable (6 Dec 2026, Angus picked mock-up "H4"). Every expiry is a shaded ridge
// of open interest by strike, the nearest in front, with a tiny amount of perspective; blended ridges between the
// real expiries make it dense like a synth wavetable. Colour shows size (blue little → magenta → yellow most), so the
// big strikes stand out even in the back rows. The picked expiry opens up: calls above its line, puts below, with its
// max pain marked. The white line joins every expiry's max pain. Moving the slider glides between expiries.
// Heights use a square-root scale so a small daily expiry stays visible beside a big monthly one.
const VW = 1010, VH = 450;
const CX = 440, W = 780, DX = 155, YF = 398, YB = 112, H = 112, K = 0.12, SUB = 3;
const SB = 1 / (1 + K);
const proj = (xf, t, z) => {
  const s = 1 / (1 + K * t);
  return [CX + t * DX + (xf - 0.5) * W * s, YF - (YF - YB) * (1 - s) / (1 - SB) - z * H * s];
};

const RAMPS = {
  night: { size: ["#1e3a8a", "#2563eb", "#06b6d4", "#a855f7", "#ec4899", "#f59e0b", "#fde047"],
    calls: ["#0c4a6e", "#0891b2", "#22d3ee", "#a7f3d0"], puts: ["#4c0519", "#be123c", "#fb7185", "#fed7aa"],
    bg: "#05060a", ink: "#ffffff", path: "#ffffff", fill: 0.36, faint: 0.15, glow: true },
  day: { size: ["#93c5fd", "#3b82f6", "#0891b2", "#7c3aed", "#db2777", "#ea580c", "#d97706"],
    calls: ["#cffafe", "#22d3ee", "#0891b2", "#155e75"], puts: ["#ffe4e6", "#fb7185", "#e11d48", "#881337"],
    bg: "#f4f6fb", ink: "#0b1220", path: "#1e293b", fill: 0.42, faint: 0.18, glow: false },
};
const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const ramp = (stops) => {
  const rgb = stops.map(hex);
  return (v) => {
    const f = Math.max(0, Math.min(1, v)) * (rgb.length - 1), i = Math.min(rgb.length - 2, Math.floor(f)), a = f - i;
    return `rgb(${rgb[i].map((c, j) => Math.round(c + (rgb[i + 1][j] - c) * a)).join(",")})`;
  };
};
// a smooth line through the points (Catmull-Rom as cubic Béziers)
const smooth = (P) => {
  let d = `M${P[0][0].toFixed(1)},${P[0][1].toFixed(1)}`;
  for (let i = 0; i < P.length - 1; i++) {
    const p0 = P[i - 1] || P[i], p1 = P[i], p2 = P[i + 1], p3 = P[i + 2] || p2;
    d += `C${(p1[0] + (p2[0] - p0[0]) / 6).toFixed(1)},${(p1[1] + (p2[1] - p0[1]) / 6).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) / 6).toFixed(1)},${(p2[1] - (p3[1] - p1[1]) / 6).toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
  }
  return d;
};
const soften = (a) => a.map((v, i) => 0.2 * (a[i - 1] ?? v) + 0.6 * v + 0.2 * (a[i + 1] ?? v));
const lerp = (a, b, f) => a.map((v, i) => v + (b[i] - v) * f);

export default function MaxPainStack({ data, selected, onPick }) {
  const night = useNight();
  const pal = RAMPS[night ? "night" : "day"];
  const uid = useRef("mp" + Math.random().toString(36).slice(2, 7)).current;
  const box = useRef(null);
  const [px, setPx] = useState(VW);                                  // drawn width in screen pixels
  useLayoutEffect(() => {
    const el = box.current; if (!el) return undefined;
    const ro = new ResizeObserver(() => setPx(el.clientWidth || VW)); ro.observe(el); setPx(el.clientWidth || VW);
    return () => ro.disconnect();
  }, []);
  const slices = (data && data.slices) || [];
  const n = slices.length;
  const want = Math.max(0, slices.findIndex((x) => x.expiry === selected));
  // the picked expiry glides to its place (a float between expiries while it moves)
  const [pos, setPos] = useState(want);
  const posRef = useRef(want);
  useEffect(() => { posRef.current = want; setPos(want); }, [data]);   // a new stock starts at its own pick
  useEffect(() => {
    const from = posRef.current, to = want, t0 = performance.now(), dur = 380;
    if (from === to) return undefined;
    let raf;
    const step = (now) => {
      const f = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - f, 3);
      posRef.current = from + (to - from) * e; setPos(posRef.current);
      if (f < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [want]);

  const model = useMemo(() => {
    if (n < 2) return null;
    const bins = data.bins || slices[0].calls.length;
    const tot = slices.map((s) => soften(s.calls.map((c, b) => c + (s.puts[b] || 0))));
    const cs = slices.map((s) => soften(s.calls)), ps = slices.map((s) => soften(s.puts));
    const most = Math.max(1e-9, ...tot.flat()), side = Math.max(1e-9, ...cs.flat(), ...ps.flat());
    const norm = (a, m) => a.map((v) => Math.sqrt(Math.max(0, v) / m));
    const T_ = tot.map((a) => norm(a, most)), C = cs.map((a) => norm(a, side)), P = ps.map((a) => norm(a, side));
    const xs = [0, ...Array.from({ length: bins }, (_, b) => (b + 0.5) / bins), 1];
    const ends = (a) => [a[0], ...a, a[a.length - 1]];
    const frames = [];
    for (let i = 0; i < n; i++) {
      for (let j = 0; j <= (i < n - 1 ? SUB : 0); j++) {
        const f = j / (SUB + 1);
        frames.push({ t: (i + f) / (n - 1), v: ends(j ? lerp(T_[i], T_[i + 1], f) : T_[i]), real: j ? null : i });
      }
    }
    return { xs, frames, T_: T_.map(ends), C: C.map(ends), P: P.map(ends) };
  }, [data]);
  if (!model) return null;
  const { lo, hi } = data;
  const { xs, frames } = model;
  const size = ramp(pal.size), cool = ramp(pal.calls), warm = ramp(pal.puts);
  const xf = (k) => (k - lo) / (hi - lo);
  const valAt = (arr, k) => {                                         // a curve's height at a price
    const f = xf(k);
    for (let i = 0; i < xs.length - 1; i++) if (f <= xs[i + 1]) { const a = (f - xs[i]) / ((xs[i + 1] - xs[i]) || 1); return arr[i] + (arr[i + 1] - arr[i]) * Math.max(0, a); }
    return arr[arr.length - 1];
  };
  const tp = Math.min(n - 1, Math.max(0, pos)) / (n - 1);
  const narrow = px < 620;
  const u = VW / Math.max(280, px);                                  // view units per screen pixel
  const fs = (p) => p * Math.max(1, u * 0.95);                        // a text size that stays readable on a phone
  const line = (vals, t, sign = 1, mul = 1) => xs.map((x, i) => proj(x, t, sign * vals[i] * mul));
  const area = (P, t) => { const [x0, y0] = proj(0, t, 0), [x1, y1] = proj(1, t, 0); return `${smooth(P)}L${x1.toFixed(1)},${y1.toFixed(1)}L${x0.toFixed(1)},${y0.toFixed(1)}Z`; };
  const grad = (id, vals, fn) => (
    <linearGradient id={id} key={id} x1="0" x2="1" y1="0" y2="0">
      {xs.map((x, i) => <stop key={i} offset={x} stopColor={fn(vals[i])} />)}
    </linearGradient>
  );
  // the picked expiry, between two expiries while it glides
  // 6 Dec 2026: the chart stays mounted when you move to another stock, so the glide position can belong to a stock
  // with more expiries than this one (Coca-Cola after Tesla crashed the page): kept within this stock's expiries.
  const at = Math.min(n - 1, Math.max(0, Number.isFinite(pos) ? pos : 0));
  const i0 = Math.floor(at), i1 = Math.min(n - 1, i0 + 1), fr = at - i0;
  const cSel = lerp(model.C[i0], model.C[i1], fr), pSel = lerp(model.P[i0], model.P[i1], fr);
  const showLab = () => !narrow;                                     // on a phone the slider names the dates
  const ticks = (() => {                                              // round prices along the front
    const raw = (hi - lo) / (narrow ? 3 : 5), mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((x) => x >= raw) || raw;
    const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
    return out.filter((v) => xf(v) > 0.03 && xf(v) < 0.97);
  })();
  const mpPts = slices.map((sl, i) => (sl.max_pain == null ? null
    : i === want ? [...proj(xf(sl.max_pain), i / (n - 1), 0), i] : [...proj(xf(sl.max_pain), i / (n - 1), valAt(model.T_[i], sl.max_pain)), i])).filter(Boolean);
  const spot = data.spot;
  const spotPts = spot && spot > lo && spot < hi ? slices.map((_, i) => proj(xf(spot), i / (n - 1), 0)) : [];
  const sel = slices[want];
  const selMp = sel && sel.max_pain != null ? proj(xf(sel.max_pain), want / (n - 1), 0) : null;
  const [bx0, by0] = proj(0, tp, 0), [bx1, by1] = proj(1, tp, 0);
  return (
    <div className={"mpstack" + (night ? " night" : " day")} ref={box}>
      <svg viewBox={`0 0 ${VW} ${VH}`} role="img" style={{ background: pal.bg }}
        aria-label={T("Open interest by strike for each of the next expiries, with each one's max pain")}>
        <defs>
          {frames.map((f, k) => grad(`${uid}g${k}`, f.v, size))}
          {grad(`${uid}c`, cSel, cool)}{grad(`${uid}p`, pSel, warm)}
        </defs>
        {frames.map((f, k) => ({ f, k })).reverse().map(({ f, k }) => {
          if (f.real === want && fr === 0) return null;                // the picked one is drawn on top, opened up
          const near = Math.abs(f.t - tp) < 0.13, a = near ? 0.45 : 1, real = f.real != null;
          const P = line(f.v, f.t), d = smooth(P), g = `url(#${uid}g${k})`;
          const body = (
            <>
              <path d={area(P, f.t)} fill={pal.bg} />
              <path d={area(P, f.t)} fill={g} fillOpacity={(real ? pal.fill : pal.faint) * a} />
              {real && pal.glow && !near && <path d={d} fill="none" stroke={g} strokeWidth={8} strokeOpacity={0.1} />}
              {real && pal.glow && !near && <path d={d} fill="none" stroke={g} strokeWidth={4} strokeOpacity={0.22} />}
              <path d={d} fill="none" stroke={g} strokeWidth={real ? 2.1 : 0.8} strokeOpacity={(real ? 1 : night ? 0.5 : 0.6) * a} />
            </>
          );
          if (!real) return <g key={k} className="mpblend">{body}</g>;
          const sl = slices[f.real], [lx, ly] = proj(1, f.t, 0);
          return (
            <g key={k} className="mpslice" onClick={() => onPick(sl.expiry)} role="button" tabIndex={0}
              onKeyDown={(e) => { if (e.key === "Enter") onPick(sl.expiry); }}>
              <title>{T("{d}: max pain {p} · {n} open · click to open it below", { d: dayMonth(sl.expiry), p: usd(sl.max_pain), n: num(Math.round(sl.total)) })}</title>
              {body}
              {showLab(f.real) && f.real !== want && <text x={lx + 10} y={ly + 4} className="mplab" fontSize={fs(11)}>{dayMonth(sl.expiry)}</text>}
            </g>
          );
        })}
        {/* the picked expiry: calls above its line, puts below */}
        {(() => {
          const Cp = line(cSel, tp, 1, 1.15), Pp = line(pSel, tp, -1, 1.15);
          const mask = `${smooth(Cp)}L${Pp[Pp.length - 1][0].toFixed(1)},${Pp[Pp.length - 1][1].toFixed(1)}${smooth([...Pp].reverse()).replace(/^M[^C]*/, "")}Z`;
          return (
            <g className="mppicked" pointerEvents="none">
              <path d={mask} fill={pal.bg} fillOpacity={0.85} />
              <path d={area(Cp, tp)} fill={`url(#${uid}c)`} fillOpacity={night ? 0.6 : 0.55} />
              <path d={area(Pp, tp)} fill={`url(#${uid}p)`} fillOpacity={night ? 0.6 : 0.55} />
              {pal.glow && <path d={smooth(Cp)} fill="none" stroke={`url(#${uid}c)`} strokeWidth={8} strokeOpacity={0.12} />}
              {pal.glow && <path d={smooth(Pp)} fill="none" stroke={`url(#${uid}p)`} strokeWidth={8} strokeOpacity={0.12} />}
              <path d={smooth(Cp)} fill="none" stroke={`url(#${uid}c)`} strokeWidth={3.2} />
              <path d={smooth(Pp)} fill="none" stroke={`url(#${uid}p)`} strokeWidth={3.2} />
              <line x1={bx0} y1={by0} x2={bx1} y2={by1} stroke={pal.ink} strokeWidth={1.2} strokeOpacity={0.8} />
              {sel && (narrow ? <text x={bx1 - 4} y={by1 - 8} className="mplab on" textAnchor="end" fontSize={fs(13)}>{dayMonth(sel.expiry)}</text>
                : <text x={bx1 + 10} y={by1 + 5} className="mplab on" fontSize={fs(14)}>{dayMonth(sel.expiry)}</text>)}
            </g>
          );
        })()}
        {spotPts.length > 1 && <polyline points={spotPts.map((p) => p.join(",")).join(" ")} className="mpspot" />}
        {mpPts.length > 1 && <polyline points={mpPts.map((p) => p[0] + "," + p[1]).join(" ")} fill="none" stroke={pal.path} strokeWidth={1.4} strokeOpacity={0.9} pointerEvents="none" />}
        {mpPts.map(([x, y, i]) => <circle key={i} cx={x} cy={y} r={i === want ? 6.5 : 3.4} fill={i === want ? "#a855f7" : pal.path} stroke={i === want ? "#fff" : "none"} strokeWidth={1.6} pointerEvents="none" />)}
        {selMp && fr === 0 && <text x={selMp[0] + 12} y={selMp[1] + fs(14) + 2} className="mpmp" fontSize={fs(12)}>{T("Max pain")} {usd(sel.max_pain)}</text>}
        {ticks.map((v) => { const [x, y] = proj(xf(v), 0, 0); return <text key={v} x={x} y={y + fs(11) + 8} className="mptick" textAnchor="middle" fontSize={fs(10.5)}>{usd(v)}</text>; })}
      </svg>
      <div className="mpkey">
        <span className="k">{T("Picked expiry:")}</span><span className="kc">▲ {T("Calls")}</span><span className="kp">▼ {T("Puts")}</span>
        <span className="kd">● {T("Max pain")}</span>{spotPts.length > 1 && <span className="ks">┄ {T("Price")}</span>}
      </div>
      <div className="mpslider">
        <span className="m">{dayMonth(slices[0].expiry)}</span>
        <input type="range" min={0} max={n - 1} step={1} value={want}
          onChange={(e) => onPick(slices[Number(e.target.value)].expiry)} aria-label={T("Expiry")}
          aria-valuetext={selected ? dayMonth(selected) : ""} />
        <span className="m">{dayMonth(slices[n - 1].expiry)}</span>
        <b className="mpsel">{selected ? dayMonth(selected) : ""}</b>
      </div>
      <p className="sub">{T("Each ridge is one expiry, the nearest in front: open interest by strike, coloured by size (blue a little, yellow the most). The picked expiry opens up, calls above its line and puts below. The line through the dots joins each expiry's max pain. Slide or click a ridge to pick an expiry.")}</p>
    </div>
  );
}
