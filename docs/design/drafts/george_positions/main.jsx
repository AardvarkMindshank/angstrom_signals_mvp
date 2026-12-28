import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import "./mock.css";
import "./pos.css";
import { applyTheme } from "../src/lib/theme.js";
import Icon from "../src/components/Icon.jsx";
import { QS, POS, ACT, PLAT, PF, FF, QA, SHAPES, M3, IDEAS, FIND, TOTAL, RISK0, WHY_NOT } from "./data.js";
import { PurposeBox } from "../src/pages/trade/TradeTicket.jsx";
import { $, STY, CTX, START, planOf, pf, Ladder, Flow } from "./top.jsx";
import Own from "./own.jsx";
import Mic from "../src/components/Mic.jsx";
import { V, Insight, Pop } from "./insight.jsx";
const Q = new URLSearchParams(location.search);
applyTheme({ ui_mode: Q.get("mode") || "auto" });
const fp = (v) => "$" + (Number.isInteger(v) ? v : v.toFixed(2));
const MODES = [["bareboat", "Bareboat", "sailboat", "On your own: you type every number. Nothing is suggested."], ["flotilla", "Flotilla", "ship", "Your ideas, with George advising at the side."], ["autopilot", "Autopilot", "bot", "George steers. You decide on every trade."], ["ffs", "FFS", "ship-wheel", "Fully Fledged Skipper: George makes the change and tells you."]];
const Bare = () => <div className="p-own"><h2>Place your own trade</h2><p className="m">The trade ticket opens empty, and you fill in every number. George says nothing here.</p><p className="m">This tab stays as it is in the app now, so it isn’t drawn.</p></div>;
const WHY = Object.fromEntries(PF.map((f) => [f.k, f.rows]));
const Ans = ({ v, word }) => <span className={"p-ans " + V[v][2]}><Icon n={V[v][1]} size={13} tone={false} />{word || V[v][0]}</span>;
const count = (x, i) => { const a = Object.values(x.ans).filter(Boolean).map((r) => r[i]); return { F: a.filter((v) => v === "F").length, A: a.filter((v) => v === "A").length, n: a.length }; };
const score = (x, i) => { const v = Object.values(x.sc).map((a) => a[i]); return Math.round((v.reduce((a, b) => a + b, 0) / v.length) * 100); };
const SUM = (v) => [...v].reduce((a, c) => a + (c === "F" ? 1 : c === "A" ? -1 : 0), 0) / Math.max(2, v.length), all = (v) => [...v].every((c) => c === "U");
const strong = (q, v) => { if (q !== "reason") return SUM(v); const parts = [v.slice(0, 2), v.slice(2)].filter((p) => p && !all(p)); return parts.length ? parts.reduce((a, p) => a + SUM(p), 0) / parts.length : 0; };
const NEED = { trend: 4, stage: 3, money: 3, crowd: 2, around: 2 };
const say = (q, v) => { const f = [...v].filter((c) => c === "F").length, a = [...v].filter((c) => c === "A").length; if (all(v)) return "U"; if (q === "reason") { const p = [[v.slice(0, 2), 1], [v.slice(2), 2]].filter(([t]) => t && !all(t)).map(([t, n]) => { const F = [...t].filter((c) => c === "F").length, A = [...t].filter((c) => c === "A").length; return n === 1 ? (F && !A ? "F" : A && !F ? "A" : "M") : F >= 2 && A < 2 ? "F" : A >= 2 && F < 2 ? "A" : "M"; }); return p.includes("F") && !p.includes("A") ? "F" : p.includes("A") && !p.includes("F") ? "A" : "M"; } return f >= NEED[q] ? "F" : a >= NEED[q] ? "A" : "M"; };
const FULL = IDEAS.map((x) => ({ ...x, ans: Object.fromEntries(Object.entries(x.votes).map(([q, v]) => [q, v && [null, say(q, v), v, "", q === "stage" ? x.stage : "", x.extra[q]]])), sc: Object.fromEntries(Object.entries(x.votes).filter(([, v]) => v).map(([q, v]) => [q, [null, strong(q, v)]])) }));
const FROM = Object.fromEntries(FIND.map((f) => [f.k, f]));
const known = (x) => { const a = Object.values(x.ans).filter(Boolean); return `${a.filter((r) => r[1] !== "U").length} of ${a.length} questions answered`; };
const sg = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);
const BANDS = [[50, "Strong case", "var(--good)"], [20, "Fair case", "var(--good)"], [-19, "Split", "var(--warn)"], [-49, "Weak case", "var(--bad)"], [-101, "Case against", "var(--bad)"]], band = (n) => BANDS.find((b) => n >= b[0]);
const Gauge = ({ now, was, small, none }) => <span className={"p-gauge" + (small ? " sm" : "")} role="img" aria-label={`Score ${sg(now)}, ${band(now)[1]}.${was == null ? "" : ` ${sg(was)} when you bought.`}`}><i className="z" /><i className="fill" style={{ "--c": band(now)[2], left: Math.min(50, 50 + now / 2) + "%", width: Math.abs(now) / 2 + "%" }} />{was != null && <i className="was" style={{ left: 50 + was / 2 + "%" }} />}{!none && <i className="now" style={{ "--c": band(now)[2], left: 50 + now / 2 + "%" }} />}</span>;
const R = (x) => (x.px - x.entry) / (x.entry - x.orig);
const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);
const Act = ({ k, t }) => <span className="p-act" style={{ "--c": ACT[k][2] }}><Icon n={ACT[k][1]} size={15} tone={false} />{t || ACT[k][0]}</span>;

function Spark({ d, paid, name, v, gain }) {
  const lo = Math.min(...d, paid ?? d[0]), hi = Math.max(...d, paid ?? d[0]), y = (v) => 4 + ((hi - v) / (hi - lo || 1)) * 38, ch = d[d.length - 1] / d[0] - 1, up = ch > 0.005 ? "up" : ch < -0.005 ? "dn" : "flat", p = d.map((v, i) => `${((i / (d.length - 1)) * 200).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const id = "sp" + name.replace(/\W/g, "") + d.length + (v ? "c" : "");
  return <span className={"p-spark " + up}>{v && <span className="p-val"><b>{v}</b>{gain != null && <em className={gain < 0 ? "bad" : "good"}>{gain < 0 ? "−" : "+"}{Math.abs(gain).toFixed(0)}%</em>}<small className="m">3 months {ch < 0 ? "−" : "+"}{Math.abs(ch * 100).toFixed(0)}%</small></span>}<svg viewBox="0 0 200 46" preserveAspectRatio="none" role="img" aria-label={`${name}, last 3 months: ${ch < 0 ? "down" : "up"} ${Math.abs(ch * 100).toFixed(0)}%`}><defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--k)" stopOpacity=".28" /><stop offset="1" stopColor="var(--k)" stopOpacity="0" /></linearGradient></defs><polygon points={`0,46 ${p} 200,46`} style={{ fill: `url(#${id})`, opacity: 1 }} />{paid != null && <line x1="0" x2="200" y1={y(paid)} y2={y(paid)} />}<polyline points={p} /></svg></span>;
}
const last3 = (x) => CTX[x.id].chart.c.slice(-63).filter((v, i, a) => i % 4 === (a.length - 1) % 4);
const Six6 = ({ x, pop }) => <div className="p-six" role="group" aria-label={`Six questions about ${x.name}`}>{QS.map((q) => { const a = x.ans[q.id]; return <button key={q.id} type="button" disabled={!a} className={(a ? V[a[1]][2] : "none") + (pop.is(x, q.id) ? " on" : "")} aria-label={`${q.name}: ${a ? a[4] || V[a[1]][0] : "not asked here"}`} title={a ? undefined : `${q.name}: not asked for equities`}
  onPointerEnter={(e) => a && e.pointerType === "mouse" && pop.over(x, q.id, e.currentTarget)} onPointerLeave={(e) => e.pointerType === "mouse" && pop.leave()} onClick={(e) => pop.pin(x, q.id, e.currentTarget)}><Icon n={q.icon} size={18} tone={false} /></button>; })}</div>;
const Case = ({ x, was, pop }) => <div className="p-case"><div className="p-sc"><b style={{ "--c": band(score(x, 1))[2] }}>{sg(score(x, 1))}</b><span>{band(score(x, 1))[1]}</span>{was && <em className="m">was {sg(score(x, 0))}</em>}</div><Six6 x={x} pop={pop} /></div>;
const GO = { flotilla: "Execute", autopilot: "Execute" };
const say2 = (t) => window.dispatchEvent(new CustomEvent("asset", { detail: t }));
const Links = ({ x, wide }) => <><button type="button" className={wide ? "ghost bordered" : "p-ib"} onClick={() => say2(`${x.name}'s own page`)} aria-label={`Research ${x.name}`} title={`${x.name}'s page: chart, every signal, all the detail`}><Icon n="chart-line" size={18} tone={false} />{wide && ` Research ${x.name}`}</button>
  <button type="button" className={wide ? "ghost bordered" : "p-ib"} onClick={() => say2(`Ripples on ${x.name}: the stories and what they touch`)} aria-label={`${x.name} in the news`} title={`${x.name} in the news (Ripples)`}><Icon n="newspaper" size={18} tone={false} />{wide && ` ${x.name} in the news`}</button></>;
const Foot = ({ x, done, text, no, go, mode, none, out, drop, undo }) => <div className="p-ex"><p className={no && !done && !out ? "p-no" : done ? "p-ok" : "m"}>{done ? <><Icon n="circle-check" size={16} /> {done}</> : out ? `Dismissed: ${out}` : none || no || text}</p>
  <div className="p-btn"><Links x={x} />{out ? <button type="button" className="ghost bordered p-go" onClick={undo}>Undo</button> : done || none ? null : <><button type="button" className="p-ib" onClick={drop} aria-label={`Dismiss ${x.name}`} title="Dismiss, and say why"><Icon n="x" size={18} tone={false} /></button><button type="button" className="primary p-go" disabled={!!no} onClick={go}>{GO[mode]}</button></>}</div></div>;

function Card({ x, open, pick, mode, done, out, drop, undo, go, stop, pop }) {
  const moved = x.act === "hold" && stop !== x.stop;
  return (
    <div className={"g-card p-card" + (open ? " open" : "") + (done || out ? " past" : "")} style={{ "--c": ACT[x.act][2] }}>
      <button type="button" className="p-in" aria-expanded={open} aria-label={`${x.name}: ${x.say}. See why`} onClick={pick}>
        <span className="g-top"><b>{x.name}</b><Act k={x.act} t={x.say} /></span><span className="p-sub">{x.from} · {x.at}</span>
        <Spark d={M3[x.id]} paid={x.id === "jpm" ? null : x.entry} name={x.name} v={$(x.usd)} gain={(x.px / x.entry - 1) * 100} />
        <span className="g-why2"><b>{x.head}</b> {x.act === "hold" ? x.warn[0] : x.why}</span></button>
      <Case x={x} was pop={pop} />
      <Foot x={x} mode={mode} done={done} go={go} out={out} drop={drop} undo={undo} none={x.act === "hold" && !moved ? "Nothing to do" : null} text={{ close: `Sell all ${x.size}`, part: "Sell 55 of 110", raise: `Safety exit from $252 to ${fp(stop)}`, hold: `Safety exit from ${fp(x.stop)} to ${fp(stop)}` }[x.act]} />
    </div>);
}
function IdeaCard({ x, open, pick, mode, done, no, go, on, out, drop, undo, pop }) {
  return (
    <div className={"g-card p-card" + (open ? " open" : "") + (done || out ? " past" : "")} style={{ "--c": STY[x.style][1] }}>
      <button type="button" className="p-in" aria-expanded={open} aria-label={`${x.name}: see the plan and the case`} onClick={pick}>
        <span className="g-top"><b>{x.name}</b><span className="p-act" style={{ "--c": STY[x.style][1] }}><i />{x.held ? "Add" : "Buy"}, {STY[x.style][0].toLowerCase()}</span></span><span className="p-sub">{FROM[x.fun].name} · {x.at}</span>
        <Spark d={last3(x)} name={x.name} v={$(x.plan.total)} />
        <span className="g-why2">{x.held ? <><b>You already hold {$(x.held)}.</b> New high, {x.rank}.</> : <>New high, {x.rank}. You'd lose {$(x.plan.loss)} if the safety exit is hit.</>}</span></button>
      <Case x={x} pop={pop} />
      <Foot x={x} mode={mode} done={done} no={no} go={go} out={out} drop={drop} undo={undo} text={on ? "Counted in the money flow" : "Not counted in the money flow"} />
    </div>);
}
// The app's own "Why?" box, word for word as on the Trade ticket: type it, or say it
const Why = ({ id, v, set, max = 1000 }) => <div className="tk-purpose p-whybox"><p className="tk-q" id={id}>Why? <span className="m">Type it, or press the microphone and say it.</span></p><div className="tk-why"><textarea rows={2} maxLength={max} aria-labelledby={id} value={v} onChange={(e) => set(e.target.value)} /><Mic value={v} onChange={set} max={max} size={20} /></div></div>;
function Dismiss({ c, close }) {
  const [why, setWhy] = useState(""), [t, setT] = useState(""), ref = useRef(null), say = why || (t.trim() ? "Other" : "");
  useEffect(() => { const was = document.activeElement; ref.current && ref.current.focus(); const k = (e) => e.key === "Escape" && close(); window.addEventListener("keydown", k); return () => { window.removeEventListener("keydown", k); was && was.focus && was.focus({ preventScroll: true }); }; }, []);
  return <div className="tk-dim" role="dialog" aria-modal="true" aria-label={"Dismiss " + c.name} onClick={(e) => e.target === e.currentTarget && close()}><div className="tk-modal g-conf p-conf"><h2>Dismiss {c.name}</h2>
    <div className="p-whys" role="radiogroup" aria-label="Reason">{WHY_NOT[c.kind].map((w, i) => <button key={w} ref={i ? null : ref} type="button" role="radio" aria-checked={why === w} className={why === w ? "on" : ""} onClick={() => setWhy(why === w ? "" : w)}>{w}</button>)}</div>
    <Why id="why-text" v={t} set={setT} />
    <p className="m">{c.kind === "idea" ? "It comes back only if it breaks out again." : "It comes back only if a new reason appears. The checks and your safety exit carry on."}</p>
    <div className="g-btns"><button type="button" className="ghost bordered" onClick={close}>Back</button><button type="button" className="primary" disabled={!say} onClick={() => { c.go(say, t.trim()); close(); }}>Dismiss</button></div></div></div>;
}
const AGREE = ["Yes", "Partly", "No, my own reason"];
function Confirm({ c, close }) {
  const ref = useRef(null), [v, setV] = useState({});
  useEffect(() => { const was = document.activeElement; ref.current && ref.current.focus(); const k = (e) => e.key === "Escape" && close(); window.addEventListener("keydown", k); return () => { window.removeEventListener("keydown", k); was && was.focus && was.focus({ preventScroll: true }); }; }, []);
  return <div className="tk-dim" role="dialog" aria-modal="true" aria-label={"Confirm: " + c.title} onClick={(e) => e.target === e.currentTarget && close()}><div className={"tk-modal g-conf p-conf" + (c.pic ? " wide" : "")}><h2>{c.title}</h2><p className="p-real"><span className="gk-money real">Real money</span> on {c.at}</p>{c.pic}{c.lines && <ul>{c.lines.map((l) => <li key={l}>{l}</li>)}</ul>}<p className="m">{c.note}</p>
    {c.buy ? <PurposeBox ctx={CTX[c.buy.id]} side="long" style={c.buy.style} value={v} onChange={setV} />
      : <div className="tk-sec tk-purpose"><h3><Icon n="notebook-pen" size={16} tone={false} /> For your Journal <span className="m">optional</span></h3><p className="tk-q">George's reason: {c.why} Do you agree?</p><div className="p-whys three" role="radiogroup" aria-label="Do you agree?">{AGREE.map((w) => <button key={w} type="button" role="radio" aria-checked={v.agree === w} className={v.agree === w ? "on" : ""} onClick={() => setV({ ...v, agree: v.agree === w ? null : w })}>{w}</button>)}</div><Why id="c-text" v={v.why || ""} set={(x) => setV((o) => ({ ...o, why: x }))} /></div>}
    <div className="g-btns"><button type="button" ref={ref} className="ghost bordered" onClick={close}>Back</button>{c.no && <span className="g-why">{c.no}</span>}<button type="button" className="primary" disabled={!!c.no} onClick={() => { c.go(v); close(); }}>{c.yes}</button></div></div></div>;
}

function Chart({ x, stop, setStop }) {
  const box = useRef(null), [W, setW] = useState(560), [no, setNo] = useState(false), drag = useRef(false);
  useLayoutEffect(() => { const ro = new ResizeObserver(() => box.current && setW(box.current.clientWidth)); ro.observe(box.current); setW(box.current.clientWidth); return () => ro.disconnect(); }, []);
  const H = 280, right = 122, c = []; let r = x.px * 7919 + 13; const rnd = () => { r = (r * 9301 + 49297) % 233280; return r / 233280 - 0.5; };
  x.pts.forEach((p, i) => { c.push(p); const n = x.pts[i + 1]; if (n != null) for (let k = 1; k < 4; k++) { const t = k / 4, v = p + (n - p) * t + rnd() * x.range * 0.35; c.push(Math.max(Math.min(p, n) - x.range * 0.1, Math.min(Math.max(p, n), v))); } });
  const lv = [["You paid", x.entry, "ent"], ...x.lines, ["Safety exit", stop, "stop"]], all = [...c, ...lv.map((l) => l[1]), x.stop], lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.07;
  const y = (v) => 10 + ((hi + pad - v) / (hi - lo + 2 * pad)) * (H - 20), inv = (py) => hi + pad - ((py - 10) / (H - 20)) * (hi - lo + 2 * pad), px = (i) => 4 + (i / (c.length - 1)) * (W - right - 12);
  const labs = [...lv, ["Now", x.px, "now"]].map(([n, v, k]) => ({ n, v, k, y: y(v) })).sort((a, b) => a.y - b.y); for (let i = 1; i < labs.length; i++) labs[i].y = Math.max(labs[i].y, labs[i - 1].y + 20); for (let i = labs.length - 1; i >= 0; i--) { const max = i === labs.length - 1 ? H - 8 : labs[i + 1].y - 20; labs[i].y = Math.min(labs[i].y, max); }
  const move = (cy) => { const v = inv(cy - box.current.getBoundingClientRect().top), step = x.px < 50 ? 0.1 : 1, w = Math.round(v / step) * step, max = x.px - x.range * 0.5; setNo(w < x.stop - 1e-6); setStop(+Math.min(max, Math.max(x.stop, w)).toFixed(2)); };
  useEffect(() => { const el = box.current, h = (e) => { if (e.target.closest && e.target.closest(".p-grab")) e.preventDefault(); }; el.addEventListener("touchstart", h, { passive: false }); return () => el.removeEventListener("touchstart", h); }, []);
  const can = x.act !== "close", key = (e) => { const d = { ArrowUp: 1, ArrowDown: -1 }[e.key]; if (!d) return; e.preventDefault(); const s = x.px < 50 ? 0.1 : 1, w = stop + d * s; setNo(w < x.stop - 1e-6); setStop(+Math.min(x.px - x.range * 0.5, Math.max(x.stop, w)).toFixed(2)); };
  return (
    <div className="p-chart" ref={box}>
      <svg width={W} height={H} role="img" aria-label={`${x.name} price since before you bought, with your safety exit at ${fp(stop)}`}>
        <rect x="0" y={y(stop)} width={W - right} height={Math.max(0, H - y(stop))} className="p-below" />
        {lv.map(([n, v, k]) => <line key={n} x1="0" x2={W - right} y1={y(v)} y2={y(v)} className={"p-l " + k} />)}
        {stop !== x.stop && <line x1="0" x2={W - right} y1={y(x.stop)} y2={y(x.stop)} className="p-l was" />}
        <polyline points={c.map((v, i) => `${px(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} className={"p-line " + (x.pts[x.pts.length - 1] >= x.pts[0] ? "up" : "dn")} />
        {x.shape && <><polyline points={c.slice(x.shape.from * 4, x.shape.to * 4 + 1).map((v, i) => `${px(i + x.shape.from * 4).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} className="p-shape" /><text x={px(x.shape.from * 4) - 8} y={y(39.6) + 2} textAnchor="end" className="p-lab shp"><tspan>{W < 480 ? x.shape.name.split(",")[0] : x.shape.name}</tspan></text></>}
        <circle cx={px(c.length - 1)} cy={y(x.px)} r="4.5" className="p-dot" />
        {labs.map((l) => <text key={l.n} x={W - right + 8} y={l.y + 4} className={"p-lab " + l.k}>{l.n} <tspan>{fp(l.v)}</tspan></text>)}
        {can && <g className="p-grab" tabIndex={0} role="slider" aria-label="Your safety exit" aria-valuemin={x.stop} aria-valuemax={x.px} aria-valuenow={stop} aria-valuetext={fp(stop)} onKeyDown={key}
          onPointerDown={(e) => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); }} onPointerMove={(e) => drag.current && move(e.clientY)} onPointerUp={() => { drag.current = false; setNo(false); }} onPointerCancel={() => { drag.current = false; setNo(false); }}>
          <rect x="0" y={y(stop) - 22} width={W - right} height="44" fill="transparent" /><rect x={(W - right) / 2 - 24} y={y(stop) - 10} width="48" height="20" rx="10" className="p-knob" /><path d={`M${(W - right) / 2 - 8} ${y(stop) - 3}h16M${(W - right) / 2 - 8} ${y(stop) + 3}h16`} className="p-grip" /></g>}
      </svg>
      <p className={"p-hint" + (no ? " bad" : "")} role="status">{no ? <><Icon n="x" size={14} tone={false} /> George never moves a safety exit further away.</> : can ? "Drag the safety exit to change it. It can only move closer to the price." : "The safety exit stays on the platform until the sale is done."}</p>
    </div>);
}

function Six({ x, idea }) {
  const [o, setO] = useState(Q.get("q")), a = idea ? null : score(x, 0), b = score(x, 1);
  return (
    <div className="p-six-t"><div className="p-sh"><h4>{idea ? "The case for buying it" : "The case for keeping it"}</h4><span className="m">{known(x)}</span></div>
      <div className="p-big"><b style={{ "--c": band(b)[2] }}>{sg(b)}</b><span>{band(b)[1]}{!idea && <small className="m">It was {sg(a)} when you bought</small>}</span></div>
      <Gauge now={b} was={a} /><div className="p-ends m"><span>−100 against</span><span>0</span><span>+100 for</span></div>
      <p className="p-one m">How strongly our signals agree with this trade. It is not the chance of making money, {idea ? "and it doesn't set the size." : "and it never closes a trade by itself."}</p>
      <div className="p-qh"><span>Question</span><span>{idea ? "Strength" : <><i className="p-tick" /> when bought</>}</span><span>Now</span></div>
      {QS.map((q) => { const r = x.ans[q.id], on = o === q.id; if (!r) return <div key={q.id} className="p-q off"><Icon n={q.icon} size={17} tone={false} /><span className="p-qn"><b>{q.name}</b><small>Not asked for equities</small></span></div>;
        const f = [...r[2]].filter((v) => v === "F").length, g = [...r[2]].filter((v) => v === "A").length, u = [...r[2]].filter((v) => v === "U").length;
        return <React.Fragment key={q.id}><button type="button" className="p-q" aria-expanded={on} onClick={() => setO(on ? null : q.id)}><Icon n={q.icon} size={17} tone={false} /><span className="p-qn"><b>{q.name}</b><small>{q.q}</small></span><Gauge small none={r[1] === "U"} now={Math.round(x.sc[q.id][1] * 100)} was={idea ? null : Math.round(x.sc[q.id][0] * 100)} /><Ans v={r[1]} word={r[4]} /><Icon n={on ? "chevron-up" : "chevron-down"} size={16} /></button>
          {on && <div className="p-insight"><Insight x={x} q={q.id} strength={x.sc[q.id][1]} /></div>}</React.Fragment>; })}
    </div>);
}

function Detail({ x, mode, stop, setStop, done, out, drop, undo, go }) {
  const kept = (stop - x.entry) * x.size, half = x.act === "part" ? 55 : x.size, moved = stop !== (x.next || x.stop);
  const applies = (k) => WHY[k].filter(([n, w]) => (w === "All" || w === "All but dips" || (x.style === "swing" ? w === "Swing" : w === "Long-term")));
  const then = { close: x.then, part: `Sell 55 of your 110 at about $38.40, a gain of about $462. Keep 55 with the safety exit at ${fp(stop)}.`, raise: `Move the safety exit from $252 to ${fp(stop)}. If it sells there, you keep about ${$(kept)} of profit.`, hold: `The safety exit ${moved ? "moves up to" : "stays at"} ${fp(stop)}. The next report is in 24 days.` }[x.act];
  const main = { close: "Sell all 35", part: moved ? `Sell 55, safety exit to ${fp(stop)}` : "Sell 55", raise: `Move the safety exit to ${fp(stop)}`, hold: moved ? `Move the safety exit to ${fp(stop)}` : null }[x.act];
  return (
    <div className="g-drop p-drop" style={{ "--c": ACT[x.act][2] }}>
      <div className="p-top"><div><h3>{x.name}</h3><p><b>{x.head}</b> {x.why} {then}</p></div><Act k={x.act} t={x.say} /></div>
      <div className="p-grid">
        <div><Chart x={x} stop={stop} setStop={setStop} />
          <div className="g-figs p-figs"><div><span className="m">You hold</span><b>{x.size} {x.unit}</b></div><div><span className="m">Profit or loss now</span><b className={x.px < x.entry ? "bad" : "good"}>{$((x.px - x.entry) * x.size)}</b></div><div><span className="m">Against the risk taken</span><b>{R(x) < 0 ? "−" : "+"}{Math.abs(R(x)).toFixed(1)} times</b></div><div><span className="m">{x.act === "part" ? "Safety exit hit, on the 55 kept" : "If the safety exit is hit"}</span><b className={kept < 0 ? "bad" : "good"}>{$((stop - x.entry) * (x.act === "part" ? 55 : x.size))}</b></div></div>
          <div className="p-do"><Links x={x} wide />{done ? <span className="p-ok"><Icon n="circle-check" size={18} /> {done}</span> : out ? <><span className="m">Dismissed: {out}</span><button type="button" className="ghost bordered" onClick={undo}>Undo</button></> : <>{x.act !== "hold" && <button type="button" className="ghost bordered" onClick={drop}>Dismiss</button>}{main && <button type="button" className="primary" onClick={go}>{GO[mode]}: {main.charAt(0).toLowerCase() + main.slice(1)}</button>}</>}</div>
        </div>
        <Six x={x} />
      </div>
      <div className="p-checks"><h4><Icon n="funnel" size={15} tone={false} /> What the position funnels checked <span className="m">{x.held}</span></h4>
        <div className="p-cols">{["close", "part", "raise"].map((k) => <div key={k}><b className="p-ch" style={{ "--c": ACT[k][2] }}>{ACT[k][0]}</b>{applies(k).map(([n], i) => { const hit = (x.fired[k] || []).includes(n); return <div key={n + i} className={"p-ck" + (hit ? " hit" : "")} style={{ "--c": ACT[k][2] }}>{hit ? <Icon n={ACT[k][1]} size={14} tone={false} /> : <i className="p-o" />}<span>{n}<small>{hit ? "Yes: this is why" : (cap((x.info[k] || {})[n] || "No"))}</small></span></div>; })}</div>)}
          <div><b className="p-ch" style={{ "--c": "var(--warn)" }}>Warnings</b>{x.warn.length ? x.warn.map((w) => <div key={w} className="p-ck hit" style={{ "--c": "var(--warn)" }}><Icon n="triangle-exclamation-point" size={14} tone={false} /><span>{w}</span></div>) : <div className="p-ck"><i className="p-o" /><span>None</span></div>}</div></div></div>
    </div>);
}

function IdeaDetail({ x, mode, ch, set, on, flip, done, no, go, out, drop, undo }) {
  const f = FROM[x.fun], edited = ch.prices.length || ch.stop || ch.orders !== 3 || ch.place !== "moves" || ch.risk !== "cautious", max = f.steps[0][1];
  return (
    <div className="g-drop p-drop" style={{ "--c": STY[x.style][1] }}>
      <div className="p-top"><div><h3>{x.name}</h3><p>{x.held ? `You already hold ${$(x.held)} and it is in profit. With this you would hold ${$(x.held + x.plan.total)}, ${(((x.held + x.plan.total) / TOTAL) * 100).toFixed(0)}% of your money. Your limit is 20%.` : `It closed at a new high and is ${x.rank}. This is George's plan: drag any level to change it.`}</p></div>
        <label className={"g-inc" + (done ? " no" : "")}><input type="checkbox" checked={on} disabled={!!done || !!out} onChange={flip} /> Count it in the money flow</label></div>
      <div className="p-grid"><div><Ladder x={x} ch={ch} set={set} done={done} />
        <div className="p-do"><Links x={x} wide />{done ? <span className="p-ok"><Icon n="circle-check" size={18} /> {done}</span> : out ? <><span className="m">Dismissed: {out}</span><button type="button" className="ghost bordered" onClick={undo}>Undo</button></> : <>{no && <span className="g-why">{no}</span>}{!!edited && <button type="button" className="ghost bordered" onClick={() => set(START[x.id])}>Back to George's plan</button>}<button type="button" className="ghost bordered" onClick={() => say2("the full ticket, filled in with this plan")}>Full ticket</button><button type="button" className="ghost bordered" onClick={drop}>Dismiss</button><button type="button" className="primary" disabled={!!no} onClick={go}>{GO[mode]}: buy {$(x.plan.total)}</button></>}</div></div>
        <Six x={x} idea /></div>
      <div className="p-checks"><h4><Icon n="funnel" size={15} tone={false} /> How it got here: {f.name}</h4><div className="p-path">{f.steps.map(([n, v]) => <div key={n}><b>{v}</b><span>{n}</span><i style={{ width: Math.max(3, (v / max) * 100) + "%" }} /></div>)}</div></div>
    </div>);
}

const CASH = { eToro: 7100, Binance: 2816 }, SELL = { sol: 4550, avax: 2112 }, OTHER = [["gold", "Gold", "eToro"], ["eth", "Ethereum", "Binance"], ["link", "Chainlink", "Coinbase"]];
// George's starting ticks (Angus, 29 Dec 01:36): highest score first, each idea that still fits the cash (planned sales included) and the 5% risk limit
const START_ON = (() => { const room = { eToro: CASH.eToro, Binance: CASH.Binance + SELL.sol + SELL.avax }, on = {}; let risk = RISK0 - 490;
  for (const x of [...FULL].sort((a, b) => score(b, 1) - score(a, 1))) { const p = planOf(x, START[x.id]); if (score(x, 1) >= 20 && p.total <= room[x.at] + 1 && risk + p.loss <= TOTAL * 0.05) { on[x.id] = true; room[x.at] -= p.total; risk += p.loss; } } return on; })();
function Page() {
  const [mode, setMode] = useState("autopilot"), [f, setF] = useState("all"), [ff, setFf] = useState("all"), [pos, setPos] = useState(Q.get("pos")), [idea, setIdea] = useState(Q.get("idea")), [open, setOpen] = useState(() => { const d = { a: true, b: false, c: !!Q.get("pos"), d: false }; try { return { ...d, ...JSON.parse(localStorage.getItem("george-open") || "{}"), ...(Q.get("pos") ? { c: true } : {}) }; } catch { return d; } }), [hot, setHot] = useState(null), [ask, setAsk] = useState(null);
  const [on, setOn] = useState(START_ON), [chs, setChs] = useState(START), [done, setDone] = useState({}), [skip, setSkip] = useState({}), [out, setOut] = useState({}), [prev, setPrev] = useState({}), [log, setLog] = useState([]), [toast, setToast] = useState(""), [stops, setStops] = useState(Object.fromEntries(POS.map((x) => [x.id, x.next || x.stop])));
  const live = FULL.map((x) => ({ ...x, plan: planOf(x, chs[x.id]) })).sort((a, b) => score(b, 1) - score(a, 1)), usd = (x) => x.plan.total;
  const plats = Object.keys(CASH), sells = POS.filter((x) => SELL[x.id] && !skip[x.id]), inn = live.filter((x) => on[x.id]);
  const have = (p) => CASH[p] + sells.filter((x) => x.at === p).reduce((a, x) => a + SELL[x.id], 0), used = (p) => inn.filter((x) => x.at === p).reduce((a, x) => a + usd(x), 0);
  const free = (p) => CASH[p] + sells.filter((x) => x.at === p && done[x.id]).reduce((a, x) => a + SELL[x.id], 0) - live.filter((x) => x.at === p && done[x.id]).reduce((a, x) => a + usd(x), 0);
  const risk = RISK0 - (skip.sol ? 0 : 490) + inn.reduce((a, x) => a + x.plan.loss, 0), LIM = TOTAL * 0.05;
  const why = (x) => {          // why this idea can't be executed now, or ""
    if (done[x.id] || out[x.id]) return ""; const room = have(x.at) - used(x.at) - (on[x.id] ? 0 : usd(x)), wait = sells.filter((s) => s.at === x.at && !done[s.id]);
    if (room < -1) { const s = POS.find((q) => SELL[q.id] && q.at === x.at && skip[q.id]); return `Needs ${$(-room)} more on ${x.at}. ${s ? `Keep the ${s.name} sale.` : "Leave another idea out."}`; } if (risk + (on[x.id] ? 0 : x.plan.loss) > LIM) return "Over your 5% risk limit. Leave another idea out.";
    if (usd(x) > free(x.at) + 1) { const one = wait.filter((s) => free(x.at) + SELL[s.id] >= usd(x)); return wait.length ? `First sell ${one.length ? one.map((s) => s.name).join(" or ") : wait.map((s) => s.name).join(" and ")}: ${$(free(x.at))} free now.` : `Only ${$(free(x.at))} free on ${x.at} now.`; } return ""; };
  const blocked = (x) => !on[x.id] && (have(x.at) - used(x.at) - usd(x) < -1 || risk + x.plan.loss > LIM), flip = (x) => !done[x.id] && !blocked(x) && setOn((o) => ({ ...o, [x.id]: !o[x.id] }));
  const [popped, setPop] = useState(null), tm = useRef(0), box = (e) => { const b = e.getBoundingClientRect(); return { left: b.left, top: b.top, bottom: b.bottom, width: b.width }; };
  const pop = { is: (x, q) => popped && popped.x.id === x.id && popped.q === q, over: (x, q, e) => { clearTimeout(tm.current); if (popped && popped.pin) return; const b = box(e); tm.current = setTimeout(() => setPop({ x, q, rect: b, pin: false }), popped ? 0 : 160); }, leave: () => { clearTimeout(tm.current); if (popped && popped.pin) return; tm.current = setTimeout(() => setPop((p) => (p && p.pin ? p : null)), 260); }, pin: (x, q, e) => { clearTimeout(tm.current); setPop(pop.is(x, q) && popped.pin ? null : { x, q, rect: box(e), pin: true }); } };
  const refit = (sk) => {          // a sale left the plan: unsent buys that no longer fit leave with it
    const h = (p) => CASH[p] + POS.filter((x) => SELL[x.id] && !sk[x.id] && x.at === p).reduce((a, x) => a + SELL[x.id], 0), next = { ...on }, gone = [];
    for (const p of plats) { const l = live.filter((x) => x.at === p && next[x.id]); let u = l.reduce((a, x) => a + usd(x), 0); for (const x of [...l].reverse()) if (u > h(p) + 1 && !done[x.id]) { next[x.id] = false; u -= usd(x); gone.push(x.name); } }
    if (gone.length) { setOn(next); setToast(`${gone.join(" and ")} ${gone.length > 1 ? "are" : "is"} no longer counted: the money came from that sale.`); setTimeout(() => setToast(""), 4500); } };
  const setSale = (id, v) => { const sk = { ...skip, [id]: v }; setSkip(sk); if (v) refit(sk); };
  const all9 = [...POS, ...live], note = (id, what, why, text) => { const x = all9.find((q) => q.id === id); setLog((l) => [{ id, name: x.name, what, why, text, score: score(x, 1), px: x.px }, ...l]); };
  const mark = (id, t, what, why, text) => { setDone((d) => ({ ...d, [id]: t })); note(id, what, why, text); };
  const drop = (x, kind) => setAsk({ drop: true, kind, name: x.name, go: (w, t) => { setOut((o) => ({ ...o, [x.id]: w })); setPrev((o) => ({ ...o, [x.id]: kind === "idea" ? !!on[x.id] : !!skip[x.id] })); kind === "idea" ? setOn((o) => ({ ...o, [x.id]: false })) : setSale(x.id, true); note(x.id, "Dismissed", w, t); } });
  const undo = (x) => { setOut((o) => ({ ...o, [x.id]: undefined })); if (x.act) setSkip((o) => ({ ...o, [x.id]: prev[x.id] })); else setOn((o) => ({ ...o, [x.id]: prev[x.id] && have(x.at) - used(x.at) - usd(x) > -1 })); setLog((l) => l.filter((q) => !(q.id === x.id && q.what === "Dismissed"))); };
  useEffect(() => { let id; const h = (e) => { setToast(`In the app this opens ${e.detail}. Going back brings you to the same place here.`); clearTimeout(id); id = setTimeout(() => setToast(""), 4000); }; window.addEventListener("asset", h); return () => { window.removeEventListener("asset", h); clearTimeout(id); }; }, []);
  const PN = { trend: "Follow a trend", dip: "Buy a dip", swing: "Short swing", hold: "Long-term hold", hedge: "Hedge", punt: "A punt" };
  const buy = (x) => setAsk({ buy: x.id }), act = (x) => setAsk({ act: x.id });      // the dialog is drawn from the live plan, so a dragged level counts at once
  const buyC = (x) => ({ buy: x, no: why(x), title: `${x.held ? "Add to" : "Buy"} ${x.name}`, at: x.at, yes: `Confirm: buy ${$(x.plan.total)}`, pic: <Ladder x={x} ch={chs[x.id]} set={(c) => setChs((o) => ({ ...o, [x.id]: c }))} lite />, note: "The same safety exit is on every order. A price gap can make the loss bigger.", go: (v) => { mark(x.id, `Sent 07:41: ${x.plan.rows.length} orders waiting`, `${x.plan.rows.length} buy orders sent, ${$(x.plan.total)}, average ${pf(x.plan.avg)}`, [v.kind && PN[v.kind], v.sure && `${v.sure} of 5 sure`].filter(Boolean).join(", "), v.why); setOn((o) => ({ ...o, [x.id]: true })); } });
  const actC = (x) => { const st = fp(stops[x.id]), moved = stops[x.id] !== (x.next || x.stop); return { at: x.at, yes: "Confirm", pic: <Chart x={x} stop={stops[x.id]} setStop={(v) => setStops((o) => ({ ...o, [x.id]: v }))} />, why: x.act === "hold" ? "nothing to do; this is your own change." : x.head.charAt(0).toLowerCase() + x.head.slice(1), ...({
    close: { title: "Sell all your Solana", lines: ["35 coins at about $130, so about $4,550", "A loss of about $350"], note: "The safety exit at $126 is cancelled at the same moment. The final price can differ a little." },
    part: { title: "Sell half your Avalanche", lines: ["55 of 110 coins at about $38.40, so about $2,112", "A gain of about $462", `The safety exit on the other 55 ${moved ? "moves to" : "stays at"} ${st}`], note: "The final price can differ a little." },
    raise: { title: "Raise the safety exit on JPMorgan", lines: [`From $252 to ${st}`, `If it sells there, you keep about ${$((stops.jpm - 240) * 16)} of profit`], note: "Nothing is sold now." }, hold: { title: `Raise the safety exit on ${x.name}`, lines: [`From ${fp(x.stop)} to ${st}`], note: "Nothing is sold now." } }[x.act]), go: (v) => mark(x.id, { close: "Sold 07:41: $4,550 is now cash", part: "Sold 55 at 07:41: $2,112 is now cash", raise: `Safety exit moved to ${st} at 07:41`, hold: `Safety exit moved to ${st} at 07:41` }[x.act], { close: "Sold all 35", part: `Sold 55 of 110, safety exit on the rest at ${st}`, raise: `Safety exit moved from $252 to ${st}`, hold: `Safety exit moved from ${fp(x.stop)} to ${st}` }[x.act], v.agree && `George's reason: ${v.agree === AGREE[2] ? "no, my own" : v.agree.toLowerCase()}`, v.why) }; };
  const src = plats.flatMap((p) => [{ id: "c-" + p, at: p, name: `Cash on ${p}`, short: "Cash", usd: CASH[p], style: "cash" }, ...sells.filter((x) => x.at === p).map((x) => ({ id: x.id, at: p, name: x.act === "close" ? `Sell ${x.name}` : `Sell half of ${x.name}`, short: x.name, usd: SELL[x.id], style: x.style, done: !!done[x.id] }))]);
  const dst = plats.flatMap((p) => [...inn.filter((x) => x.at === p).map((x) => ({ id: x.id, at: p, name: (x.held ? "Add " : "") + x.name, short: x.name, usd: usd(x), style: x.style, done: !!done[x.id] })), { id: "s-" + p, at: p, name: "Stays as cash", short: "Cash", usd: Math.max(0, have(p) - used(p)), style: "cash" }]);
  const left = { all: 0, close: 1, part: 1, raise: 1, hold: 4 }; for (const x of POS) if (x.act !== "hold" && (done[x.id] || out[x.id])) left[x.act]--;
  const P = POS.filter((x) => f === "all" || x.act === f), po = P.find((x) => x.id === pos), I = live.filter((x) => ff === "all" || x.fun === ff), io = I.find((x) => x.id === idea), todo = POS.filter((x) => x.act !== "hold" && !done[x.id] && !out[x.id]).length, news = inn.filter((x) => !done[x.id]).length;
  const sum = (l) => l.reduce((a, n) => a + n.usd, 0), selling = sum(src.filter((n) => n.style !== "cash")), outD = sum(src.filter((n) => n.done)), into = sum(dst.filter((n) => n.style !== "cash")), intoD = sum(dst.filter((n) => n.done)), hid = (k) => open[k] === false, tog = (k) => () => setOpen((o) => ({ ...o, [k]: hid(k) }));
  useEffect(() => { try { localStorage.setItem("george-open", JSON.stringify(open)); } catch { /* private window */ } }, [open]);
  // Collapsed, a section still says what matters; tapping an asset there opens the section on that asset
  const show = (k, id) => { setOpen((o) => ({ ...o, [k]: true })); if (k === "a") { setFf("all"); setIdea(id); } else { setF("all"); setPos(id); } };
  const SUM_ = {
    a: () => <div className="p-sum">{live.map((x) => { const st = done[x.id] ? "done" : out[x.id] ? "out" : why(x) ? "wait" : on[x.id] ? "in" : ""; return <button key={x.id} type="button" className={"p-mini " + st} onClick={() => show("a", x.id)} title={done[x.id] || (out[x.id] ? "Dismissed" : why(x)) || (on[x.id] ? "Counted in the money flow" : "Not counted in the money flow")}><span><b>{x.name}</b><small>{{ done: "Orders sent", out: "Dismissed", wait: "Needs cash first", in: "Counted" }[st] || "Not counted"}</small></span><span className="p-mv"><b>{$(usd(x))}</b><small>to {x.held ? "add" : "buy"}</small></span><Spark d={last3(x)} name={x.name} /><strong style={{ "--c": band(score(x, 1))[2] }}>{sg(score(x, 1))}</strong></button>; })}</div>,
    b: () => <div className="p-sumf"><div><small className="m">Selling</small><b>{$(selling)}</b></div><Icon n="arrow-right" size={18} tone={false} /><div><small className="m">Buying</small><b>{$(into)}</b></div><div><small className="m">Cash left</small><b>{$(sum(dst.filter((n) => n.style === "cash")))}</b></div><div className="p-prog"><small className="m">{$(outD + intoD)} of {$(selling + into)} done</small><i><u style={{ width: (selling + into ? ((outD + intoD) / (selling + into)) * 100 : 0) + "%" }} /></i></div></div>,
    c: () => <div className="p-sum">{POS.map((x) => <button key={x.id} type="button" className={"p-mini " + (done[x.id] ? "done" : out[x.id] ? "out" : "in")} onClick={() => show("c", x.id)}><span><b>{x.name}</b><small className="act" style={{ "--c": ACT[x.act][2] }}>{done[x.id] ? "Done" : out[x.id] ? "Dismissed" : x.say}</small></span><span className="p-mv"><b>{$(done.sol && x.id === "sol" ? 0 : done.avax && x.id === "avax" ? 2112 : x.usd)}</b><small className={x.px < x.entry ? "bad" : "good"}>{x.px < x.entry ? "−" : "+"}{Math.abs((x.px / x.entry - 1) * 100).toFixed(0)}%</small></span><Spark d={M3[x.id]} name={x.name} /><strong style={{ "--c": band(score(x, 1))[2] }}>{sg(score(x, 1))}</strong></button>)}<span className="p-moresum m">3 more need nothing<b>$10,000</b></span></div>,
    d: () => null };
  const Sec = (k, icon, t, sub) => <div className={"p-secw" + (hid(k) ? " shut" : "")}><button type="button" className="p-sec" aria-expanded={!hid(k)} onClick={tog(k)}><Icon n={icon} size={18} /><h2>{t}</h2><span className="m">{sub}</span><span className="p-tog">{hid(k) ? "Open" : "Close"}<Icon n={hid(k) ? "chevron-down" : "chevron-up"} size={18} /></span></button>{hid(k) && SUM_[k]()}</div>;
  const w = { long: 25210 + live.filter((x) => done[x.id] && x.style === "long").reduce((a, x) => a + usd(x), 0), swing: 13774 - outD + live.filter((x) => done[x.id] && x.style === "swing").reduce((a, x) => a + usd(x), 0) }; w.cash = TOTAL - w.long - w.swing;
  return <>
    <div className="trtop"><h1>Trade</h1><div className="segwrap trmodewrap"><div className="seg trmodes" role="radiogroup" aria-label="How you sail">{MODES.map(([k, n, ic]) => <button key={k} type="button" role="radio" aria-checked={k === mode} disabled={k === "ffs"} title={k === "ffs" ? "Later: George executes by himself, inside your limits" : undefined} className={k === mode ? "on" : ""} onClick={() => setMode(k)}><Icon n={ic} size={15} /> {n}{k === "ffs" && <small>later</small>}</button>)}</div><div className="reason trmodewhy">{MODES.find((m) => m[0] === mode)[3]}</div></div></div>
    {mode === "bareboat" ? <Bare /> : mode === "flotilla" ? <Own pop={pop} kit={{ say, strong, score, band, Case, Links }} /> : <>
    <div className="p-hero"><p><b>{todo ? `${todo} position${todo > 1 ? "s" : ""} to act on` : "Every position is dealt with"}{news ? `${todo ? " and" : "."} ${news} new idea${news > 1 ? "s" : ""} that fit${news > 1 ? "" : "s"} your money.` : "."}</b> <span className="m">Checked Tue 5 Jan, 07:30 Bangkok. Checked again through the day.</span></p><div className="gk-rocks"><Icon n="triangle-exclamation-point" size={16} tone={false} /><span><b>Rocks ahead:</b> US jobs report, Fri 8 Jan, 20:30</span></div></div>
    <div className="g-money"><div><span className="m">Your money</span><b>{$(TOTAL)}</b></div>
      <div className="g-mix"><div className="g-bar">{["long", "swing", "cash"].map((k) => <i key={k} style={{ width: (w[k] / TOTAL) * 100 + "%", background: STY[k][1] }} />)}</div><div className="g-key">{["long", "swing", "cash"].map((k) => <span key={k}><i style={{ background: STY[k][1] }} />{STY[k][0]} {Math.round((w[k] / TOTAL) * 100)}%</span>)}</div></div>
      <div className="g-mix"><div className="g-bar r"><i style={{ width: Math.min(100, (risk / LIM) * 100) + "%", background: "var(--gold)" }} /></div><div className="g-key"><span>With this plan, if every safety exit is hit: <b>{$(-risk)}</b>, {((risk / TOTAL) * 100).toFixed(1)}%. Your limit is 5%.</span></div></div></div>

    {Sec("a", "lightbulb", "New ideas", `${live.length} from your funnels, ${inn.length} counted in the money flow`)}
    {!hid("a") && <section><div className="p-pipe three"><button type="button" className={"p-pool" + (ff === "all" ? " on" : "")} aria-pressed={ff === "all"} onClick={() => setFf("all")}><b>600</b><span>equities and coins checked<small>500 equities, 100 coins</small></span></button><Icon n="chevron-right" size={20} className="p-arr" />
      <div className="p-outs">{FIND.map((q) => q.k === "paper" ? <div key={q.k} className="p-out paper"><Icon n="notebook" size={18} tone={false} /><span>{q.name}<small>{q.sub}</small></span></div> : <button key={q.k} type="button" className={"p-out" + (ff === q.k ? " on" : "")} style={{ "--c": q.k === "sb" ? STY.long[1] : STY.swing[1] }} aria-pressed={ff === q.k} onClick={() => setFf(ff === q.k ? "all" : q.k)}><Icon n="funnel" size={18} tone={false} /><b>{q.n}</b><span>{q.name}</span></button>)}</div></div>
      <div className="g-row p-row">{I.map((x) => <IdeaCard key={x.id} x={x} open={idea === x.id} pick={() => setIdea(idea === x.id ? null : x.id)} mode={mode} done={done[x.id]} no={why(x)} go={() => buy(x)} on={!!on[x.id]} out={out[x.id]} drop={() => drop(x, "idea")} undo={() => undo(x)} pop={pop} />)}</div>
      {io && <IdeaDetail key={io.id} x={io} mode={mode} ch={chs[io.id]} set={(c) => setChs((o) => ({ ...o, [io.id]: c }))} on={!!on[io.id]} flip={() => flip(io)} done={done[io.id]} no={why(io)} go={() => buy(io)} out={out[io.id]} drop={() => drop(io, "idea")} undo={() => undo(io)} />}</section>}

    {Sec("b", "arrow-left-right", "How the money moves", hid("b") ? "" : `${$(outD + intoD)} done of ${$(selling + into)} planned`)}
    {!hid("b") && <section className="g-flow"><div className="p-chips"><div><span className="m">Selling</span>{POS.filter((x) => SELL[x.id]).map((x) => <button key={x.id} type="button" className={"g-chip" + (!skip[x.id] ? " on" : "")} style={{ "--c": STY[x.style][1] }} aria-pressed={!skip[x.id]} disabled={!!done[x.id] || !!out[x.id]} onClick={() => setSale(x.id, !skip[x.id])}><i>{!skip[x.id] && <Icon n="check" size={12} tone={false} />}</i>{x.name}</button>)}</div><div><span className="m">Buying</span>{live.map((x) => <button key={x.id} type="button" className={"g-chip" + (on[x.id] ? " on" : "")} style={{ "--c": STY[x.style][1] }} aria-pressed={!!on[x.id]} disabled={!!done[x.id] || !!out[x.id] || blocked(x)} title={blocked(x) ? why(x) : ""} onClick={() => flip(x)}><i>{on[x.id] && <Icon n="check" size={12} tone={false} />}</i>{x.name}</button>)}</div></div>
      <Flow src={src} dst={dst} hot={hot} setHot={setHot} />
      <div className="p-leg m"><span><i className="pl" />Planned</span><span><i />Done</span><span>{$(TOTAL - selling - src.filter((n) => n.style === "cash").reduce((a, n) => a + n.usd, 0))} isn't touched</span></div></section>}

    {Sec("c", "briefcase", "Your positions", `${done.sol ? 8 : 9} on 3 platforms, ${todo} to act on`)}
    {!hid("c") && <section><div className="p-pipe"><button type="button" className={"p-pool" + (f === "all" ? " on" : "")} aria-pressed={f === "all"} onClick={() => setF("all")}><b>7</b><span>positions checked<small>2 core holdings left out</small></span></button><Icon n="chevron-right" size={20} className="p-arr" />
      <div className="p-outs">{Object.keys(ACT).map((k) => <button key={k} type="button" className={"p-out" + (f === k ? " on" : "")} style={{ "--c": ACT[k][2] }} aria-pressed={f === k} onClick={() => setF(f === k ? "all" : k)}><Icon n={ACT[k][1]} size={18} tone={false} /><b>{left[k]}</b><span>{ACT[k][0]}<small>{k === "hold" ? "1 with a warning" : left[k] ? "to do" : "done"}</small></span></button>)}</div></div>
    <div className="g-row p-row">{P.map((x) => <Card key={x.id} x={x} open={pos === x.id} pick={() => setPos(pos === x.id ? null : x.id)} mode={mode} done={done[x.id]} out={out[x.id]} drop={() => drop(x, "pos")} undo={() => undo(x)} go={() => act(x)} stop={stops[x.id]} pop={pop} />)}</div>
    {(f === "all" || f === "hold") && <div className="p-rest"><span className="m">3 more need nothing</span>{OTHER.map(([k, n, at]) => <div key={k}><span><b>{n}</b><small className="m">{at}</small></span><Spark d={M3[k]} name={n} /></div>)}</div>}
    {po && <Detail key={po.id} x={po} mode={mode} stop={stops[po.id]} setStop={(v) => !done[po.id] && setStops((o) => ({ ...o, [po.id]: v }))} done={done[po.id]} out={out[po.id]} drop={() => drop(po, "pos")} undo={() => undo(po)} go={() => act(po)} />}
    {live.some((x) => done[x.id]) && <div className="p-wait"><b>Orders waiting</b>{live.filter((x) => done[x.id]).map((x) => <span key={x.id}>{x.name}: {x.plan.rows.length} buy orders on {x.at}, {$(usd(x))}</span>)}</div>}
    <div className="g-threads">{PLAT.map(([n, cash0, rows]) => { const o = !!open["pl" + n], cash = CASH[n] == null ? cash0 : free(n), now = rows.map((r) => (done.sol && r[3] === "sol" ? null : done.avax && r[3] === "avax" ? [r[0], 2112, r[2], r[3]] : r)).filter(Boolean); return <div key={n}><button type="button" className="p-pl" aria-expanded={o} onClick={() => setOpen((q) => ({ ...q, ["pl" + n]: !o }))}><Icon n={o ? "chevron-down" : "chevron-right"} size={18} /><b>{n}</b><span className="m">{now.length} position{now.length > 1 ? "s" : ""}, {$(cash)} free{live.some((q) => done[q.id] && q.at === n) ? `, ${$(live.filter((q) => done[q.id] && q.at === n).reduce((a, q) => a + usd(q), 0))} in waiting orders` : ""}</span><b>{$(PLAT.find((q) => q[0] === n)[2].reduce((a, r) => a + r[1], cash0))}</b></button>
      {o && <ul className="p-all">{now.map((r) => { const x = POS.find((p) => p.id === r[3]); return <li key={r[0]}><b>{r[0]}</b><Spark d={M3[r[4] || r[3]]} name={r[0]} /><span>{$(r[1])}</span><span className={r[2] < 0 ? "bad" : "good"}>{r[2] < 0 ? "−" : "+"}{Math.abs(r[2])}%</span>{x ? <button type="button" className="linkish" onClick={() => { setF("all"); setPos(x.id); }}>{done[x.id] ? "Done" : x.say}</button> : <span className="m">{r[3] === "core" ? "Core: left alone" : "Hold: nothing to do"}</span>}</li>; })}</ul>}</div>; })}</div></section>}
    {Sec("d", "notebook-pen", "Into your Journal", log.length ? `${log.length} today` : "Nothing yet today")}
    {!hid("d") && <section className="p-log">{log.length ? <ul>{log.map((l) => <li key={l.id}><b>{l.name}</b><span>{l.what}{l.why && `. ${l.why}`}{l.text && <em>“{l.text}”</em>}</span><span className="m">07:41, price {pf(l.px)}, score {sg(l.score)}</span></li>)}</ul> : null}<p className="m">Whatever you execute goes into the Journal by itself, with the plan, the score, the six answers and what you said. Ideas you dismiss are kept there too, as trades not taken. Later the Journal can compare the two.</p><button type="button" className="ghost bordered" onClick={() => window.dispatchEvent(new CustomEvent("asset", { detail: "the Journal" }))}>Open the Journal</button></section>}</>}
    {popped && <Pop pop={popped} setPop={setPop} strengthOf={(x, q) => x.sc[q][1]} keep={() => clearTimeout(tm.current)} leave={pop.leave} />}
    {toast && <div className="p-toast" role="status">{toast}</div>}
    {ask && ask.drop && <Dismiss c={ask} close={() => setAsk(null)} />}
    {ask && !ask.drop && <Confirm key={ask.buy || ask.act} c={ask.buy ? buyC(live.find((x) => x.id === ask.buy)) : actC(POS.find((x) => x.id === ask.act))} close={() => setAsk(null)} />}
  </>;
}
const Rules = () => <><h1>The position funnels</h1><p className="p-lead">Every open position goes in, except core holdings. Each funnel asks for one action. If none applies, the answer is Hold. Shorts use the same tests in reverse.</p>
  <div className="p-rules">{PF.map((f) => <section key={f.k} style={{ "--c": ACT[f.k][2] }}><header><Act k={f.k} /><span className="m">{f.line}</span></header>{f.rows.map(([n, w, t], i) => <div key={i} className="p-rule"><b>{n}<small>{w}</small></b><p>{t}</p></div>)}</section>)}</div>
  <div className="p-note"><b>Equity dip has its own exit.</b> Sell when two-thirds of the drop is won back, after 20 trading days, or before earnings. Its safety exit sits two usual daily ranges below what you paid and never moves. The size limit and No safety exit set still apply.</div>
  <div className="p-note"><b>Adding to a position is a new idea.</b> A find funnel has to find it again. It shows as "you already hold this", and only if the position is in profit and within your size limit, or it is a planned ladder step.</div>
  <div className="p-note"><b>If several apply,</b> you see one card with every reason. No safety exit set comes first, then Close, Part close and Raise the safety exit. A day trade is never closed just because the day ended.</div></>;
const Find = () => <><h1>The find funnels</h1><p className="p-lead">These put new ideas on the list. The six questions then build the case for and against each one. George lists the highest score first, and doesn't put forward anything below +20.</p>
  <div className="p-find">{FF.map(([n, s, m, l, sh, ask]) => <section key={n}><header><h3>{n}</h3><span className="g-sty" style={{ "--c": STY[s][1] }}>{STY[s][0]}</span><span className="m">{m}</span></header><div className="p-ls"><div><b className="good">Long</b><ol>{l.map((t) => <li key={t}>{t}</li>)}</ol></div><div><b className="bad">Short</b>{sh ? <ol>{sh.map((t) => <li key={t}>{t}</li>)}</ol> : <p className="m">None. Sharp rises fade more slowly than sharp falls bounce.</p>}</div></div><div className="p-asks"><span className="m">Then asks</span>{QS.map((q, i) => <span key={q.id} className={ask[i] === "1" ? "" : "off"}><Icon n={q.icon} size={14} tone={false} />{q.name}</span>)}</div></section>)}</div></>;
const Quest = () => <><h1>The six questions</h1><p className="p-lead">Each question looks at something different, and counts once however many signals feed it. The answer is For, Against, Mixed or Unknown. These are the tests for a long; a short reverses them.</p>
  <div className="p-pairs"><span><b>Price</b>Trend, Stage</span><span><b>Trading</b>Money, Crowd</span><span><b>The world outside</b>Reason, Surroundings</span></div>
  <section className="p-qa"><header><h3>How the score works</h3></header><p>Each question gets a strength from −100 to +100: the signals for, less the signals against, as a share of all the signals asked. If 5 of 6 agree and 1 is neither, that is +83. A signal we don't know counts as zero, so missing data makes the answer weaker.</p><p>The score is the plain average of the questions asked. Research on combining opinions finds that equal weights hold up well against cleverer ones.</p>
    <div className="p-bands">{[["+50 or more", "Strong case", "good"], ["+20 to +49", "Fair case", "good"], ["−19 to +19", "Split", "warn"], ["−20 to −49", "Weak case", "bad"], ["−50 or less", "Case against", "bad"]].map(([n, w, c]) => <span key={n} style={{ "--c": `var(--${c})` }}><b>{w}</b>{n}</span>)}</div>
    <p><b>It is used for</b> putting new ideas in order, and for warning you when the case for a position has weakened. <b>It never</b> closes a trade, moves a safety exit or sets the size. If more than half the questions are Unknown, there is no score.</p></section>
  {QS.map((q) => <section key={q.id} className="p-qa"><header><Icon n={q.icon} size={20} tone={false} /><h3>{q.name}</h3><span>{q.q}</span></header><p>{QA[q.id].need}</p><div className="p-tw"><div className="p-tr h"><span>Signal</span><span>For</span><span>Against</span></div>{QA[q.id].rows.map(([a, b, c]) => <div key={a} className="p-tr"><b>{a}</b><span className="good">{b}</span><span className="bad">{c}</span></div>)}</div>{QA[q.id].note && <p>{QA[q.id].note}</p>}</section>)}
  <div className="p-note"><b>What these can't promise.</b> The cut-offs are judgement and common convention, not tested results. Every answer and score is saved from the first day, so we can see which questions help.</div></>;
const Shape = ({ s: [n, dir, live, t, pts, neck, low] }) => <section className={"p-shp " + dir}><svg viewBox="0 0 100 60" role="img" aria-label={n}>{[neck, low].filter(Boolean).map((l, i) => <line key={i} x1={l[0][0]} y1={l[0][1]} x2={l[1][0]} y2={l[1][1]} />)}<polyline points={pts.map((p) => p.join(",")).join(" ")} /></svg><h3>{n}</h3><p>{t}</p></section>;
const Shapes = () => <><h1>Chart shapes</h1><p className="p-lead">These are the inferences traders commonly draw. Research finds that shapes add some information, but don't make money on their own, so a shape is one voice in the case and never decides alone.</p>
  <h2 className="p-h2">The app finds these now</h2><div className="p-shapes">{SHAPES.filter((s) => s[2]).map((s) => <Shape key={s[0]} s={s} />)}</div>
  <h2 className="p-h2">To build next, in this order</h2><div className="p-shapes">{SHAPES.filter((s) => !s[2]).map((s) => <Shape key={s[0]} s={s} />)}</div>
  <h2 className="p-h2">Where a shape is used</h2><div className="p-uses">{[["In the case", "gauge", "A confirmed shape moves the Stage answer one step, for or against. One still forming changes nothing, but you see it."], ["In the plan", "target", "Buy after a close through the line that confirms it, no more than one usual daily range past it. The safety exit goes just beyond the shape's last low. The distance it points to is marked on the chart; it is not an order."], ["On a position", "briefcase", "Forming or confirmed against you: a warning. Confirmed after a stretched run: part close. If you bought because of a shape and it fails: close."], ["In finding", "funnel", "Not a funnel yet. Every shape is recorded from the first day, and we decide on 30 June."]].map(([a, i, b]) => <section key={a}><h3><Icon n={i} size={18} tone={false} /> {a}</h3><p>{b}</p></section>)}</div></>;
const TABS = [["page", "Trade page", Page], ["rules", "Position funnels", Rules], ["find", "Find funnels", Find], ["six", "Six questions", Quest], ["shapes", "Chart shapes", Shapes]];
function App() {
  const [t, setT] = useState(() => (TABS.some((x) => x[0] === location.hash.slice(1)) ? location.hash.slice(1) : "page")), C = TABS.find((x) => x[0] === t)[2];
  return <><nav className="p-tabs" aria-label="Parts of this drawing">{TABS.map(([k, n]) => <button key={k} type="button" aria-current={k === t ? "page" : undefined} className={k === t ? "on" : ""} onClick={() => { setT(k); try { history.replaceState(null, "", "#" + k); } catch {} window.scrollTo(0, 0); }}>{n}</button>)}</nav>
    <div className="page trade gk p-page"><p className="gk-eg">Mock-up. The rules are the proposed ones; the positions, prices and answers are invented. Nothing is sent.</p><C /></div></>;
}
createRoot(document.getElementById("root")).render(<App />);
