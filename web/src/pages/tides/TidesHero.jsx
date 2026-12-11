import React, { useEffect, useRef, useState } from "react";
import { Rock } from "../../components/Rock.jsx";
import Icon, { plain } from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { moment } from "../../lib/format.js";

// 🌊 The Tides header (10 Dec 2026, the approved "Tides header redesign" mock-up, after Drew and Angus found the old
// drawing weak): the daily video's look, a deep navy sea with a faint grid and glowing waves that mix two swells.
// A rougher sea makes taller, faster waves; the water stands high when the Tide is coming in and low when it's going
// out. An arrow tile and a gauge (fully out −1 … fully in +1) show the Tide as a number; winds are glass pills with a
// coloured dot; "Rocks ahead" (a major release within 24 hours) is a beacon pill, pulsing for the major ones.
const ROUGH = { calm: 0.5, moderate: 1.0, rough: 1.4, storm: 1.9 };
const LOOK = {   // sky, corner glow, water, accent
  out: ["linear-gradient(160deg,#0a1630 0%,#101a3a 55%,#2a1030 100%)", "rgba(239,68,68,.28)", "#38bdf8", "#f87171"],
  in: ["linear-gradient(160deg,#0a2240 0%,#0c3a5a 60%,#0d4a4a 100%)", "rgba(250,204,21,.30)", "#2dd4bf", "#4ade80"],
  slack: ["linear-gradient(160deg,#0b1a33 0%,#13284a 60%,#18304f 100%)", "rgba(148,163,184,.22)", "#60a5fa", "#cbd5e1"],
};

function wavePath(t, w, h, amp, len, speed, base, phase, close) {
  let d = close ? `M0 ${h} L0 ${base.toFixed(1)}` : "";
  const step = Math.max(6, Math.round(w / 60));
  for (let x = 0; x <= w + step; x += step) {
    const y = base + amp * Math.sin((x / len) * Math.PI * 2 + t * speed + phase) + amp * 0.35 * Math.sin((x / (len * 0.45)) * Math.PI * 2 - t * speed * 1.3);
    d += `${d ? " L" : "M"}${x} ${y.toFixed(1)}`;
  }
  return close ? `${d} L${w + step} ${h} Z` : d;
}

export default function TidesHero({ h }) {
  const box = useRef(null);
  const [size, setSize] = useState([1000, 250]);
  const [t, setT] = useState(0);
  const value = Number(h.value) || 0;
  const way = value >= 0.15 ? "in" : value <= -0.15 ? "out" : "slack";
  const [sky, glow, water, accent] = LOOK[way];
  const rough = ROUGH[h.state] || 1;

  useEffect(() => {
    if (!box.current || typeof ResizeObserver === "undefined") return undefined;
    const o = new ResizeObserver(() => box.current && setSize([box.current.clientWidth, box.current.clientHeight]));
    o.observe(box.current);
    return () => o.disconnect();
  }, []);
  // The waves move about 20 times a second, only while the header is on screen and the tab is showing; never for
  // people who ask their device for less motion.
  useEffect(() => {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    let seen = true, raf = 0, last = 0;
    const io = typeof IntersectionObserver !== "undefined" ? new IntersectionObserver(([e]) => { seen = e.isIntersecting; }) : null;
    if (io && box.current) io.observe(box.current);
    const tick = (ms) => {
      if (seen && !document.hidden && ms - last > 50) { last = ms; setT(ms / 1000); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); if (io) io.disconnect(); };
  }, []);

  const [w, hh] = size;
  const level = hh - 52 - 36 * Math.max(-1, Math.min(1, value / 0.6));      // high water when the tide is in
  const pos = `${Math.round(((Math.max(-1, Math.min(1, value)) + 1) / 2) * 100)}%`;
  const warn = h.warning;
  const major = warn && !warn.past && (warn.tier === 2 || warn.tier === "flag");
  return (
    <section ref={box} className={"thero2 " + way} style={{ background: sky }}>
      <div className="th2grid" aria-hidden="true" />
      <div className="th2glow" style={{ background: `radial-gradient(circle, ${glow}, transparent 65%)` }} aria-hidden="true" />
      <svg className="th2sea" width={w} height={hh} viewBox={`0 0 ${w} ${hh}`} preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="th2a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#60a5fa" stopOpacity=".42" /><stop offset="1" stopColor="#0b2d72" stopOpacity="0" /></linearGradient>
          <linearGradient id="th2b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={water} stopOpacity=".55" /><stop offset="1" stopColor="#0b2d72" stopOpacity=".05" /></linearGradient>
        </defs>
        <path d={wavePath(t, w, hh, 11 * rough, 520, 1.0 * rough, level - 18, 0.4, true)} fill="url(#th2a)" />
        <path d={wavePath(t, w, hh, 14 * rough, 400, 1.4 * rough, level, 2.1, true)} fill="url(#th2b)" />
        <path d={wavePath(t, w, hh, 14 * rough, 400, 1.4 * rough, level, 2.1, false)} fill="none" stroke={water} strokeOpacity=".9" strokeWidth="2" />
      </svg>
      <div className="th2body">
        <div className="th2main">
          <div className="th2kick">{T("The Tide")}{h.at && <span> · {T("updated {when}", { when: moment(h.at) })}</span>}</div>
          <div className="th2title">
            <span className={"th2arrow " + way} aria-hidden="true"><Icon n="arrow-up" size={22} tone={false} /></span>
            <h2 style={{ backgroundImage: `linear-gradient(90deg,#fff 0%,#dbeafe 60%,${accent} 100%)` }}>{h.name}</h2>
            <span className="th2plain">{h.plain}</span>
          </div>
          <div className="th2held">{h.held}{h.pending ? ` · ${h.pending}` : ""}</div>
          <div className="th2gauge" title={T("Where the Tide sits, from fully out (−1) to fully in (+1).")}>
            <span>{T("Out")}</span>
            <div className="th2bar"><i className="mid" /><i className="dot" style={{ left: pos, boxShadow: `0 0 0 3px ${accent}, 0 0 14px ${accent}` }} /></div>
            <span>{T("In")}</span>
            <b>{value > 0 ? "+" : value < 0 ? "−" : ""}{Math.abs(value).toFixed(2)}</b>
          </div>
        </div>
        <div className="th2pills">
          {h.sea && <span className="th2pill" title={h.sea[1]}><Icon n="waves-horizontal" size={15} tone={false} /> {h.sea[0]}</span>}
          {h.winds.map((x) => <span key={x.name} className="th2pill" title={x.tip}><i className={"th2dot " + x.wind} /> {plain(x.name)}: {x.word}</span>)}
          {warn && (
            <span className={"th2warn" + (major ? " major" : "") + (warn.past ? " past" : "")} title={warn.tip}>
              <Rock size={15} /> {T("Rocks ahead:")} {warn.short} {warn.when}</span>
          )}
        </div>
      </div>
    </section>
  );
}
