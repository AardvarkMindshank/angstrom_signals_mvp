// One question, as a picture: hover or tap an icon. The drawings follow the answer and its strength (invented here).
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon from "../src/components/Icon.jsx";
import { QS } from "./data.js";
export const V = { F: ["For", "check", "f"], A: ["Against", "x", "a"], M: ["Mixed", "minus", "m"], U: ["Unknown", "circle-question-mark", "u"] };
const FULLNAME = { "Two moving averages": "20 and 50 averages" };
const wob = (seed) => { let r = seed * 9301 + 49297; return () => { r = (r * 9301 + 49297) % 233280; return r / 233280 - 0.5; }; };
const path = (p) => p.map(([x, y], i) => (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1)).join("");
const smooth = (p) => p.reduce((d, [x, y], i) => { if (!i) return `M${x} ${y}`; const [a, b] = p[i - 1], m = (a + x) / 2; return d + `C${m} ${b} ${m} ${y} ${x} ${y}`; }, "");

function Trend({ s, seed }) {
  const r = wob(seed), n = 60, pr = [], av = []; let w = 0; for (let i = 0; i < n; i++) { w = w * 0.8 + r() * 14; const t = i / (n - 1), base = 78 - s * 26 * (t - 0.5) * 2; pr.push([10 + t * 300, base - s * 14 * t + w]); av.push([10 + t * 300, 82 - s * 17 * (t - 0.5) * 2 + 4]); }
  return <><path d={path(av)} className="i-soft" /><path d={path(pr)} className="i-main" /><circle cx={310} cy={pr[n - 1][1]} r="5" className="i-dot" /><text x="12" y="146">12 months</text><text x="310" y="146" textAnchor="end">price against its 200-day average</text></>;
}
const STAGES = [["Starting", 0.16], ["Under way", 0.4], ["Stretched", 0.64], ["Failing", 0.87]];
function Stage({ word }) {
  const f = (t) => 116 - 88 * Math.exp(-(((t - 0.62) / 0.24) ** 2)), pts = Array.from({ length: 61 }, (_, i) => [14 + (i / 60) * 292, f(i / 60)]), at = word === "Pausing" ? 0.5 : (STAGES.find((q) => q[0] === word) || STAGES[1])[1], cut = pts.filter((p) => p[0] <= 14 + at * 292);
  return <><path d={path(pts)} className="i-soft" /><path d={path([...cut, [14 + at * 292, f(at)]])} className="i-main" /><circle cx={14 + at * 292} cy={f(at)} r="13" className="i-halo" /><circle cx={14 + at * 292} cy={f(at)} r="6" className="i-dot" />{STAGES.map(([n, t]) => <text key={n} x={14 + t * 292} y="146" textAnchor="middle" className={n === word ? "on" : ""}>{n}</text>)}</>;
}
function Money({ s, seed }) {
  const r = wob(seed), n = 16; return <><line x1="10" x2="310" y1="70" y2="70" className="i-axis" />{Array.from({ length: n }, (_, i) => { const v = s * (0.35 + (i / n) * 0.55) + r() * 0.9, h = Math.max(3, Math.min(54, Math.abs(v) * 54)); return <rect key={i} x={12 + i * 18.8} width="12" rx="4" y={v > 0 ? 70 - h - 2 : 72} height={h} className={v > 0 ? "i-in" : "i-out"} />; })}<text x="12" y="146">Last 16 candles</text><text x="310" y="146" textAnchor="end">buying above, selling below</text></>;
}
function Crowd({ s }) {
  const long = Math.round(5 - s * 4), P = (x, y, c, k) => <g key={k} className={c} transform={`translate(${x} ${y})`}><circle cx="0" cy="-15" r="7" /><path d="M-11 13c0-11 5-16 11-16s11 5 11 16z" /></g>;
  return <>{Array.from({ length: 10 }, (_, i) => P(26 + i * 29.6, 74, i < long ? "i-in2" : "i-off", i))}<text x="160" y="118" textAnchor="middle" className="on">{long} of 10 lean this way already</text><text x="12" y="146">Approximate</text></>;
}
function Reason({ v }) {
  const val = (t) => (!t || [...t].every((c) => c === "U") ? null : [...t].reduce((a, c) => a + (c === "F" ? 1 : c === "A" ? -1 : 0), 0) / Math.max(2, t.length)), rows = [["News", val(v.slice(0, 2)), "newspaper"], ["Facts", v.length > 2 ? val(v.slice(2)) : undefined, "file-text"]].filter((q) => q[1] !== undefined);
  return <>{rows.map(([n, a], i) => { const y = rows.length === 1 ? 70 : 42 + i * 52; return <g key={n}><text x="12" y={y + 5} className="on">{n}</text><line x1="74" x2="306" y1={y} y2={y} className="i-rail" /><line x1="190" x2="190" y1={y - 9} y2={y + 9} className="i-axis" />{a == null ? <text x="190" y={y - 14} textAnchor="middle">nothing recent</text> : <><line x1="190" x2={190 + a * 112} y1={y} y2={y} className={a < 0 ? "i-bar a" : "i-bar f"} /><circle cx={190 + a * 112} cy={y} r="8" className={a < 0 ? "i-dot a" : a > 0 ? "i-dot f" : "i-dot m"} /></>}</g>; })}<text x="74" y="146">against</text><text x="306" y="146" textAnchor="end">for</text></>;
}
function Around({ v }) {
  const up = v[0] === "F" ? 1 : v[0] === "A" ? -1 : 0, wind = v[1] === "F" ? 1 : v[1] === "A" ? -1 : 0, sea = (o) => smooth(Array.from({ length: 11 }, (_, i) => [i * 32, 100 + o + (i % 2 ? 5 : -5)]));
  return <><path d={`M20 ${54 + up * 18} C110 ${54 + up * 18} 180 ${54 - up * 22} 300 ${54 - up * 30}`} className={"i-main " + (up > 0 ? "f" : up < 0 ? "a" : "m")} /><g transform="translate(150 88)" className="i-boat"><path d="M-24 4h48l-9 13h-30z" /><path d="M2 -34v34h-20z" /><path d="M6 -28v28h15z" /></g><path d={sea(4)} className="i-sea" /><path d={sea(13)} className="i-sea two" />{wind !== 0 ? [0, 1, 2].map((i) => <path key={i} d={wind > 0 ? `M${40 + i * 22} 84h14m-5-5 5 5-5 5` : `M${294 - i * 22} 84h-14m5-5-5 5 5 5`} className="i-wind" />) : <text x="50" y="90">no wind</text>}<text x="12" y="146">Its market {up > 0 ? "is rising" : up < 0 ? "is falling" : "is flat"}</text><text x="310" y="146" textAnchor="end">Tide: {wind > 0 ? "tailwind" : wind < 0 ? "headwind" : "neither way"}</text></>;
}
const SAY = {
  trend: { F: "It has been going the right way for months, and most long views agree.", A: "It has been going the wrong way for months.", M: "The long views don't agree on which way it has been going." },
  stage: { Starting: "The move has only just begun.", "Under way": "The move is under way and not yet stretched.", Pausing: "The move has paused. It could go either way from here.", Stretched: "It has run a long way, fast.", Failing: "Momentum has turned against it." },
  money: { F: "More money is coming in than going out.", A: "More money is going out than coming in.", M: "Buying and selling are about even." },
  crowd: { F: "Most traders are betting the other way, so there are buyers left.", A: "Most traders are already in, so there are fewer buyers left.", M: "The crowd isn't leaning hard either way." },
  reason: { F: "Something outside the chart supports it.", A: "What's happening outside the chart is against it.", M: "News and facts point different ways, or say little.", U: "No recent news to judge by." },
  around: { F: "Its market and the Tide are both helping.", A: "Its market and the Tide are both against it.", M: "Only part of the wider market is helping." },
};
export function Picture({ x, q, strength }) {
  const a = x.ans[q], seed = x.name.length * 7 + q.length * 3 + Math.round(strength * 10);
  return <div className={"i-pic " + V[a[1]][2]}><svg viewBox="0 0 320 154" role="img" aria-label={SAY[q][q === "stage" ? a[4] : a[1]]}>{q === "trend" ? <Trend s={strength} seed={seed} /> : q === "stage" ? <Stage word={a[4]} /> : q === "money" ? <Money s={strength} seed={seed} /> : q === "crowd" ? <Crowd s={strength} /> : q === "reason" ? <Reason v={a[2]} /> : <Around v={a[2]} />}</svg></div>;
}
export function Votes({ x, q }) {
  const a = x.ans[q], S = QS.find((k) => k.id === q);
  return <><ul className="i-votes">{[...a[2]].map((v, i) => <li key={i} className={V[v][2]} title={V[v][0]}><i><Icon n={V[v][1]} size={12} tone={false} /></i>{S.sig[i]}</li>)}</ul>{a[5] && <p className="i-extra">{a[5]}.</p>}</>;
}
export function Insight({ x, q, strength }) {
  const a = x.ans[q], S = QS.find((k) => k.id === q), f = [...a[2]].filter((v) => v === "F").length;
  return <><div className="i-head"><div><b>{S.name}</b><span>{S.q}</span></div><strong className={V[a[1]][2]}>{a[4] || V[a[1]][0]}</strong></div>
    <Picture x={x.raw || x} q={q} strength={x.raw && q !== "crowd" ? -strength : strength} /><p className="i-say">{SAY[q][q === "stage" ? a[4] : (q === "money" && x.raw ? x.raw : x).ans[q][1]]}</p>
    <Votes x={x} q={q} /><p className="i-need">{f} of {a[2].length} signals are for it. {{ trend: "It takes 4 for a clear answer.", stage: "It takes 3 for a clear answer.", money: "It takes 3 for a clear answer.", crowd: "It takes 2 for a clear answer.", reason: "News and facts each answer, and neither may be against.", around: "Both must agree for a clear answer." }[q]}</p></>;
}
export function Pop({ pop, setPop, strengthOf, keep, leave }) {
  const ref = useRef(null), [at, setAt] = useState(null), { x, q, rect, pin } = pop, phone = window.innerWidth <= 720;
  useLayoutEffect(() => { if (phone || !ref.current) return; const w = 360, h = ref.current.offsetHeight, l = Math.max(12, Math.min(window.innerWidth - w - 28, rect.left + rect.width / 2 - w / 2)), up = rect.top - h - 12 > 8; setAt({ left: l, top: up ? rect.top - h - 10 : Math.min(window.innerHeight - h - 10, rect.bottom + 10) }); }, [x.id, q, rect, phone]);
  useEffect(() => { const k = (e) => { const L = QS.filter((s) => x.ans[s.id]), i = L.findIndex((s) => s.id === q); if (e.key === "Escape") setPop(null); else if (pin && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); setPop({ ...pop, q: L[(i + (e.key === "ArrowRight" ? 1 : L.length - 1)) % L.length].id }); } }, out = (e) => { if (ref.current && !ref.current.contains(e.target) && !(e.target.closest && e.target.closest(".p-six"))) setPop(null); }, sc = () => !phone && setPop(null);
    window.addEventListener("keydown", k); document.addEventListener("pointerdown", out); window.addEventListener("scroll", sc, { passive: true }); return () => { window.removeEventListener("keydown", k); document.removeEventListener("pointerdown", out); window.removeEventListener("scroll", sc); }; });
  return <div ref={ref} className={"i-pop" + (phone ? " sheet" : "")} style={phone ? undefined : at ? { left: at.left, top: at.top } : { visibility: "hidden", left: 0, top: 0 }} role="dialog" aria-label={`${x.name}: ${q}`} onPointerEnter={keep} onPointerLeave={(e) => e.pointerType === "mouse" && !pin && leave()}>
    <div className="i-tabs"><span>{x.name}</span>{QS.map((s) => { const a = x.ans[s.id]; return <button key={s.id} type="button" disabled={!a} aria-label={s.name} aria-pressed={s.id === q} title={a ? s.name : `${s.name}: not asked here`} className={(a ? V[a[1]][2] : "none") + (s.id === q ? " on" : "")} onClick={() => setPop({ ...pop, q: s.id, pin: true })}><Icon n={s.icon} size={17} tone={false} /></button>; })}<button type="button" className="i-x" aria-label="Close" onClick={() => setPop(null)}><Icon n="x" size={18} tone={false} /></button></div>
    <Insight x={x} q={q} strength={strengthOf(x, q)} /></div>;
}
