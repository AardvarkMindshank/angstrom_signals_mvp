import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import "./mock.css";
import "./pos.css";
import { applyTheme } from "../src/lib/theme.js";
import Icon from "../src/components/Icon.jsx";
import { QS, POS, ACT, PLAT, PF, FF, QA, SHAPES } from "./data.js";
const Q = new URLSearchParams(location.search);
applyTheme({ ui_mode: Q.get("mode") || "auto" });
const $ = (n) => (n < 0 ? "−$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US"), fp = (v) => "$" + (Number.isInteger(v) ? v : v.toFixed(2));
const STY = { swing: ["Swing", "var(--t-blue)"], long: ["Long-term", "var(--t-teal)"] };
const V = { F: ["For", "check", "f"], A: ["Against", "x", "a"], M: ["Mixed", "minus", "m"], U: ["Unknown", "circle-question-mark", "u"] };
const MODES = [["flotilla", "Flotilla", "ship", "George suggests. You change anything you like, then execute."], ["autopilot", "Autopilot", "bot", "George fills in each change. You accept or reject every one."], ["ffs", "FFS", "ship-wheel", "Fully Fledged Skipper: George makes the change and tells you."]];
const WHY = Object.fromEntries(PF.map((f) => [f.k, f.rows]));
const Ans = ({ v, word }) => <span className={"p-ans " + V[v][2]}><Icon n={V[v][1]} size={13} tone={false} />{word || V[v][0]}</span>;
const count = (x, i) => { const a = Object.values(x.ans).filter(Boolean).map((r) => r[i]); return { F: a.filter((v) => v === "F").length, A: a.filter((v) => v === "A").length, n: a.length }; };
const score = (x, i) => { const v = Object.values(x.sc).map((a) => a[i]); return Math.round((v.reduce((a, b) => a + b, 0) / v.length) * 100); };
const known = (x) => { const a = Object.values(x.ans).filter(Boolean); return `${a.filter((r) => r[1] !== "U").length} of ${a.length} questions answered`; };
const sg = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);
const BANDS = [[50, "Strong case", "var(--good)"], [20, "Fair case", "var(--good)"], [-19, "Split", "var(--warn)"], [-49, "Weak case", "var(--bad)"], [-101, "Case against", "var(--bad)"]], band = (n) => BANDS.find((b) => n >= b[0]);
const Gauge = ({ now, was, small, none }) => <span className={"p-gauge" + (small ? " sm" : "")} role="img" aria-label={`Score ${sg(now)}, ${band(now)[1]}. ${sg(was)} when you bought.`}><i className="z" /><i className="fill" style={{ "--c": band(now)[2], left: Math.min(50, 50 + now / 2) + "%", width: Math.abs(now) / 2 + "%" }} /><i className="was" style={{ left: 50 + was / 2 + "%" }} />{!none && <i className="now" style={{ "--c": band(now)[2], left: 50 + now / 2 + "%" }} />}</span>;
const R = (x) => (x.px - x.entry) / (x.entry - x.orig);
const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);
const Act = ({ k, t }) => <span className="p-act" style={{ "--c": ACT[k][2] }}><Icon n={ACT[k][1]} size={14} tone={false} />{t || ACT[k][0]}</span>;

function Card({ x, open, pick }) {
  return (
    <button type="button" className={"g-card p-card" + (open ? " open" : "")} style={{ "--c": ACT[x.act][2] }} aria-expanded={open} onClick={pick}>
      <span className="g-band" />
      <span className="g-top"><b>{x.name}</b><Act k={x.act} t={x.say} /></span>
      <span className="g-from"><Icon n="funnel" size={14} tone={false} /><span>{x.from}</span><em>{x.at} · {STY[x.style][0]}</em></span>
      <span className="g-big"><span><b>{$(x.usd)}</b><small className={x.px < x.entry ? "bad" : "good"}>{x.px < x.entry ? "−" : "+"}{Math.abs((x.px / x.entry - 1) * 100).toFixed(0)}%</small></span></span>
      <span className="g-why2"><b>{x.head}</b> {x.act === "hold" ? x.warn[0] : x.why}</span>
      <span className="p-sc"><b style={{ "--c": band(score(x, 1))[2] }}>{sg(score(x, 1))}</b><span>{band(score(x, 1))[1]}</span><em className="m">{sg(score(x, 0))} when bought</em></span>
      <Gauge small now={score(x, 1)} was={score(x, 0)} />
      <span className="p-six">{QS.map((q) => { const a = x.ans[q.id]; return <i key={q.id} className={a ? V[a[1]][2] : "none"} title={`${q.name}: ${a ? (a[4] || V[a[1]][0]) : "not asked for this funnel"}`}><Icon n={q.icon} size={15} tone={false} /></i>; })}</span>
    </button>);
}

function Chart({ x, stop, setStop }) {
  const box = useRef(null), [W, setW] = useState(560), [no, setNo] = useState(false), drag = useRef(false);
  useLayoutEffect(() => { const ro = new ResizeObserver(() => box.current && setW(box.current.clientWidth)); ro.observe(box.current); setW(box.current.clientWidth); return () => ro.disconnect(); }, []);
  const H = 280, right = 122, c = []; let r = x.px * 7919 + 13; const rnd = () => { r = (r * 9301 + 49297) % 233280; return r / 233280 - 0.5; };
  x.pts.forEach((p, i) => { c.push(p); const n = x.pts[i + 1]; if (n != null) for (let k = 1; k < 4; k++) { const t = k / 4, v = p + (n - p) * t + rnd() * x.range * 0.35; c.push(Math.max(Math.min(p, n) - x.range * 0.1, Math.min(Math.max(p, n), v))); } });
  const lv = [["You paid", x.entry, "ent"], ...x.lines, ["Stop", stop, "stop"]], all = [...c, ...lv.map((l) => l[1]), x.stop], lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.07;
  const y = (v) => 10 + ((hi + pad - v) / (hi - lo + 2 * pad)) * (H - 20), inv = (py) => hi + pad - ((py - 10) / (H - 20)) * (hi - lo + 2 * pad), px = (i) => 4 + (i / (c.length - 1)) * (W - right - 12);
  const labs = [...lv, ["Now", x.px, "now"]].map(([n, v, k]) => ({ n, v, k, y: y(v) })).sort((a, b) => a.y - b.y); for (let i = 1; i < labs.length; i++) labs[i].y = Math.max(labs[i].y, labs[i - 1].y + 20); for (let i = labs.length - 1; i >= 0; i--) { const max = i === labs.length - 1 ? H - 8 : labs[i + 1].y - 20; labs[i].y = Math.min(labs[i].y, max); }
  const move = (cy) => { const v = inv(cy - box.current.getBoundingClientRect().top), step = x.px < 50 ? 0.1 : 1, w = Math.round(v / step) * step, max = x.px - x.range * 0.5; setNo(w < x.stop - 1e-6); setStop(+Math.min(max, Math.max(x.stop, w)).toFixed(2)); };
  useEffect(() => { const el = box.current, h = (e) => { if (e.target.closest && e.target.closest(".p-grab")) e.preventDefault(); }; el.addEventListener("touchstart", h, { passive: false }); return () => el.removeEventListener("touchstart", h); }, []);
  const can = x.act !== "close", key = (e) => { const d = { ArrowUp: 1, ArrowDown: -1 }[e.key]; if (!d) return; e.preventDefault(); const s = x.px < 50 ? 0.1 : 1, w = stop + d * s; setNo(w < x.stop - 1e-6); setStop(+Math.min(x.px - x.range * 0.5, Math.max(x.stop, w)).toFixed(2)); };
  return (
    <div className="p-chart" ref={box}>
      <svg width={W} height={H} role="img" aria-label={`${x.name} price since before you bought, with your stop at ${fp(stop)}`}>
        <rect x="0" y={y(stop)} width={W - right} height={Math.max(0, H - y(stop))} className="p-below" />
        {lv.map(([n, v, k]) => <line key={n} x1="0" x2={W - right} y1={y(v)} y2={y(v)} className={"p-l " + k} />)}
        {stop !== x.stop && <line x1="0" x2={W - right} y1={y(x.stop)} y2={y(x.stop)} className="p-l was" />}
        <polyline points={c.map((v, i) => `${px(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} className={"p-line " + (x.pts[x.pts.length - 1] >= x.pts[0] ? "up" : "dn")} />
        {x.shape && <><polyline points={c.slice(x.shape.from * 4, x.shape.to * 4 + 1).map((v, i) => `${px(i + x.shape.from * 4).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} className="p-shape" /><text x={px(x.shape.from * 4) - 8} y={y(39.6) + 2} textAnchor="end" className="p-lab shp"><tspan>{W < 480 ? x.shape.name.split(",")[0] : x.shape.name}</tspan></text></>}
        <circle cx={px(c.length - 1)} cy={y(x.px)} r="4.5" className="p-dot" />
        {labs.map((l) => <text key={l.n} x={W - right + 8} y={l.y + 4} className={"p-lab " + l.k}>{l.n} <tspan>{fp(l.v)}</tspan></text>)}
        {can && <g className="p-grab" tabIndex={0} role="slider" aria-label="Your stop" aria-valuemin={x.stop} aria-valuemax={x.px} aria-valuenow={stop} aria-valuetext={fp(stop)} onKeyDown={key}
          onPointerDown={(e) => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); }} onPointerMove={(e) => drag.current && move(e.clientY)} onPointerUp={() => { drag.current = false; setNo(false); }} onPointerCancel={() => { drag.current = false; setNo(false); }}>
          <rect x="0" y={y(stop) - 22} width={W - right} height="44" fill="transparent" /><rect x={(W - right) / 2 - 24} y={y(stop) - 10} width="48" height="20" rx="10" className="p-knob" /><path d={`M${(W - right) / 2 - 8} ${y(stop) - 3}h16M${(W - right) / 2 - 8} ${y(stop) + 3}h16`} className="p-grip" /></g>}
      </svg>
      <p className={"p-hint" + (no ? " bad" : "")} role="status">{no ? <><Icon n="x" size={14} tone={false} /> George never moves a stop further away.</> : can ? "Drag the stop to change it. It can only move closer to the price." : "The stop stays on the platform until the sale is done."}</p>
    </div>);
}

function Six({ x }) {
  const [o, setO] = useState(Q.get("q")), a = score(x, 0), b = score(x, 1);
  return (
    <div className="p-six-t"><div className="p-sh"><h4>The case for keeping it</h4><span className="m">{known(x)}</span></div>
      <div className="p-big"><b style={{ "--c": band(b)[2] }}>{sg(b)}</b><span>{band(b)[1]}<small className="m">It was {sg(a)} when you bought</small></span></div>
      <Gauge now={b} was={a} /><div className="p-ends m"><span>−100 against</span><span>0</span><span>+100 for</span></div>
      <p className="p-one m">How strongly our signals agree with this trade. It is not the chance of making money, and it never closes a trade by itself.</p>
      <div className="p-qh"><span>Question</span><span><i className="p-tick" /> when bought</span><span>Now</span></div>
      {QS.map((q) => { const r = x.ans[q.id], on = o === q.id; if (!r) return <div key={q.id} className="p-q off"><Icon n={q.icon} size={17} tone={false} /><span className="p-qn"><b>{q.name}</b><small>Not asked for shares</small></span></div>;
        const f = [...r[2]].filter((v) => v === "F").length, g = [...r[2]].filter((v) => v === "A").length, u = [...r[2]].filter((v) => v === "U").length;
        return <React.Fragment key={q.id}><button type="button" className="p-q" aria-expanded={on} onClick={() => setO(on ? null : q.id)}><Icon n={q.icon} size={17} tone={false} /><span className="p-qn"><b>{q.name}</b><small>{q.q}</small></span><Gauge small none={r[1] === "U"} now={Math.round(x.sc[q.id][1] * 100)} was={Math.round(x.sc[q.id][0] * 100)} /><Ans v={r[1]} word={r[4]} /><Icon n={on ? "chevron-up" : "chevron-down"} size={16} /></button>
          {on && <div className="p-votes"><p>{f} for, {g} against, {r[2].length - f - g - u} neither{u ? `, ${u} unknown` : ""}. Strength {sg(Math.round(x.sc[q.id][1] * 100))}. {QA[q.id].need}</p><ul>{[...r[2]].map((v, i) => <li key={i}><span className={"p-dotv " + V[v][2]}><Icon n={V[v][1]} size={11} tone={false} /></span>{q.sig[i]}<em>{V[v][0]}</em></li>)}</ul>{r[5] && <p>{r[5]}.</p>}</div>}</React.Fragment>; })}
    </div>);
}

function Detail({ x, mode }) {
  const [stop, setStop] = useState(x.next || x.stop); useEffect(() => setStop(x.next || x.stop), [x.id]);
  const kept = (stop - x.entry) * x.size, half = x.act === "part" ? 55 : x.size, moved = stop !== (x.next || x.stop);
  const applies = (k) => WHY[k].filter(([n, w]) => (w === "All" || w === "All but dips" || (x.style === "swing" ? w === "Swing" : w === "Long-term")));
  const then = { close: x.then, part: `Sell 55 of your 110 at about $38.40, a gain of about $462. Keep 55 with the stop at ${fp(stop)}.`, raise: `Move the stop from $252 to ${fp(stop)}. If it sells there, you keep about ${$(kept)} of profit.`, hold: `The stop ${moved ? "moves up to" : "stays at"} ${fp(stop)}. The next report is in 24 days.` }[x.act];
  const main = { close: "Sell all 35", part: moved ? `Sell 55, stop to ${fp(stop)}` : "Sell 55", raise: `Move the stop to ${fp(stop)}`, hold: moved ? `Move the stop to ${fp(stop)}` : null }[x.act];
  return (
    <div className="g-drop p-drop" style={{ "--c": ACT[x.act][2] }}>
      <div className="p-top"><div><h3>{x.name}</h3><p><b>{x.head}</b> {x.why} {then}</p></div><Act k={x.act} t={x.say} /></div>
      <div className="p-grid">
        <div><Chart x={x} stop={stop} setStop={setStop} />
          <div className="g-figs p-figs"><div><span className="m">You hold</span><b>{x.size} {x.unit}</b></div><div><span className="m">Profit or loss now</span><b className={x.px < x.entry ? "bad" : "good"}>{$((x.px - x.entry) * x.size)}</b></div><div><span className="m">Against the risk taken</span><b>{R(x) < 0 ? "−" : "+"}{Math.abs(R(x)).toFixed(1)} times</b></div><div><span className="m">{x.act === "part" ? "Stop hit, on the 55 kept" : "If the stop is hit"}</span><b className={kept < 0 ? "bad" : "good"}>{$((stop - x.entry) * (x.act === "part" ? 55 : x.size))}</b></div></div>
          <div className="p-do">{mode === "ffs" ? <span className="g-done"><Icon n="ship-wheel" size={16} /> {x.act === "hold" ? "George leaves this alone and watches the news." : x.at === "eToro" ? "George does this at tonight's US open, 21:30." : "George does this at 08:30."}</span> : <>{x.act !== "hold" && <button type="button" className="ghost bordered">{mode === "autopilot" ? "Reject" : "Not now"}</button>}{main ? <button type="button" className="primary">{mode === "autopilot" ? "Accept: " + main.charAt(0).toLowerCase() + main.slice(1) : main}</button> : <button type="button" className="ghost bordered">Read the news</button>}</>}</div>
        </div>
        <Six x={x} />
      </div>
      <div className="p-checks"><h4><Icon n="funnel" size={15} tone={false} /> What the position funnels checked <span className="m">{x.held}</span></h4>
        <div className="p-cols">{["close", "part", "raise"].map((k) => <div key={k}><b className="p-ch" style={{ "--c": ACT[k][2] }}>{ACT[k][0]}</b>{applies(k).map(([n], i) => { const hit = (x.fired[k] || []).includes(n); return <div key={n + i} className={"p-ck" + (hit ? " hit" : "")} style={{ "--c": ACT[k][2] }}>{hit ? <Icon n={ACT[k][1]} size={14} tone={false} /> : <i className="p-o" />}<span>{n}<small>{hit ? "Yes: this is why" : (cap((x.info[k] || {})[n] || "No"))}</small></span></div>; })}</div>)}
          <div><b className="p-ch" style={{ "--c": "var(--warn)" }}>Warnings</b>{x.warn.length ? x.warn.map((w) => <div key={w} className="p-ck hit" style={{ "--c": "var(--warn)" }}><Icon n="triangle-exclamation-point" size={14} tone={false} /><span>{w}</span></div>) : <div className="p-ck"><i className="p-o" /><span>None</span></div>}</div></div></div>
    </div>);
}

function Page() {
  const [mode, setMode] = useState("flotilla"), [f, setF] = useState("all"), [pos, setPos] = useState(Q.get("pos") ?? "sol"), [pf, setPf] = useState({});
  const N = { all: 7, close: 1, part: 1, raise: 1, hold: 4 }, P = POS.filter((x) => f === "all" || x.act === f), po = P.find((x) => x.id === pos);
  return <>
    <div className="trtop"><h1>George</h1><div className="segwrap trmodewrap"><div className="seg trmodes" role="radiogroup" aria-label="How you sail">{MODES.map(([k, n, ic]) => <button key={k} type="button" role="radio" aria-checked={k === mode} className={k === mode ? "on" : ""} onClick={() => setMode(k)}><Icon n={ic} size={15} /> {n}</button>)}</div><div className="reason trmodewhy">{MODES.find((m) => m[0] === mode)[3]}</div></div></div>
    <p className="p-above m">New ideas and How the money moves stay above this, as before.</p>
    <div className="p-sec"><Icon n="briefcase" size={18} /><h2>Your positions</h2><span className="m">Checked Tue 5 Jan, 07:30 Bangkok. Checked again through the day.</span></div>
    <div className="p-pipe"><button type="button" className={"p-pool" + (f === "all" ? " on" : "")} aria-pressed={f === "all"} onClick={() => setF("all")}><b>7</b><span>positions checked<small>2 core holdings left out</small></span></button><Icon n="chevron-right" size={20} className="p-arr" />
      <div className="p-outs">{Object.keys(ACT).map((k) => <button key={k} type="button" className={"p-out" + (f === k ? " on" : "")} style={{ "--c": ACT[k][2] }} aria-pressed={f === k} onClick={() => setF(f === k ? "all" : k)}><Icon n={ACT[k][1]} size={18} tone={false} /><b>{N[k]}</b><span>{ACT[k][0]}{k === "hold" && <small>1 with a warning</small>}</span></button>)}</div></div>
    <div className="g-row p-row">{P.map((x) => <Card key={x.id} x={x} open={pos === x.id} pick={() => setPos(pos === x.id ? null : x.id)} />)}</div>
    {(f === "all" || f === "hold") && <p className="p-more m"><Icon n="check" size={15} tone={false} /> 3 more need nothing: Gold, Ethereum and Chainlink.</p>}
    {po && <Detail x={po} mode={mode} />}
    <div className="g-threads">{PLAT.map(([n, cash, rows]) => { const o = !!pf[n]; return <div key={n}><button type="button" className="p-pl" aria-expanded={o} onClick={() => setPf((q) => ({ ...q, [n]: !o }))}><Icon n={o ? "chevron-down" : "chevron-right"} size={18} /><b>{n}</b><span className="m">{rows.length} position{rows.length > 1 ? "s" : ""}, {$(cash)} cash</span><b>{$(rows.reduce((a, r) => a + r[1], cash))}</b></button>
      {o && <ul className="p-all">{rows.map((r) => { const x = POS.find((p) => p.id === r[3]); return <li key={r[0]}><b>{r[0]}</b><span>{$(r[1])}</span><span className={r[2] < 0 ? "bad" : "good"}>{r[2] < 0 ? "−" : "+"}{Math.abs(r[2])}%</span>{x ? <button type="button" className="linkish" onClick={() => { setF("all"); setPos(x.id); }}>{x.say}</button> : <span className="m">{r[3] === "core" ? "Core: left alone" : "Hold: nothing to do"}</span>}</li>; })}</ul>}</div>; })}</div>
  </>;
}
const Rules = () => <><h1>The position funnels</h1><p className="p-lead">Every open position goes in, except core holdings. Each funnel asks for one action. If none applies, the answer is Hold. Shorts use the same tests in reverse.</p>
  <div className="p-rules">{PF.map((f) => <section key={f.k} style={{ "--c": ACT[f.k][2] }}><header><Act k={f.k} /><span className="m">{f.line}</span></header>{f.rows.map(([n, w, t], i) => <div key={i} className="p-rule"><b>{n}<small>{w}</small></b><p>{t}</p></div>)}</section>)}</div>
  <div className="p-note"><b>Shares dip has its own exit.</b> Sell when two-thirds of the drop is won back, after 20 trading days, or before earnings. Its stop sits two usual daily ranges below what you paid and never moves. The size limit and No stop set still apply.</div>
  <div className="p-note"><b>Adding to a position is a new idea.</b> A find funnel has to find it again. It shows as "you already hold this", and only if the position is in profit and within your size limit, or it is a planned ladder step.</div>
  <div className="p-note"><b>If several apply,</b> you see one card with every reason. No stop set comes first, then Close, Part close and Raise the stop. A day trade is never closed just because the day ended.</div></>;
const Find = () => <><h1>The find funnels</h1><p className="p-lead">These put new ideas on the list. The six questions then build the case for and against each one. George lists the highest score first, and doesn't put forward anything below +20.</p>
  <div className="p-find">{FF.map(([n, s, m, l, sh, ask]) => <section key={n}><header><h3>{n}</h3><span className="g-sty" style={{ "--c": STY[s][1] }}>{STY[s][0]}</span><span className="m">{m}</span></header><div className="p-ls"><div><b className="good">Long</b><ol>{l.map((t) => <li key={t}>{t}</li>)}</ol></div><div><b className="bad">Short</b>{sh ? <ol>{sh.map((t) => <li key={t}>{t}</li>)}</ol> : <p className="m">None. Sharp rises fade more slowly than sharp falls bounce.</p>}</div></div><div className="p-asks"><span className="m">Then asks</span>{QS.map((q, i) => <span key={q.id} className={ask[i] === "1" ? "" : "off"}><Icon n={q.icon} size={14} tone={false} />{q.name}</span>)}</div></section>)}</div></>;
const Quest = () => <><h1>The six questions</h1><p className="p-lead">Each question looks at something different, and counts once however many signals feed it. The answer is For, Against, Mixed or Unknown. These are the tests for a long; a short reverses them.</p>
  <div className="p-pairs"><span><b>Price</b>Trend, Stage</span><span><b>Trading</b>Money, Crowd</span><span><b>The world outside</b>Reason, Surroundings</span></div>
  <section className="p-qa"><header><h3>How the score works</h3></header><p>Each question gets a strength from −100 to +100: the signals for, less the signals against, as a share of all the signals asked. If 5 of 6 agree and 1 is neither, that is +83. A signal we don't know counts as zero, so missing data makes the answer weaker.</p><p>The score is the plain average of the questions asked. Research on combining opinions finds that equal weights hold up well against cleverer ones.</p>
    <div className="p-bands">{[["+50 or more", "Strong case", "good"], ["+20 to +49", "Fair case", "good"], ["−19 to +19", "Split", "warn"], ["−20 to −49", "Weak case", "bad"], ["−50 or less", "Case against", "bad"]].map(([n, w, c]) => <span key={n} style={{ "--c": `var(--${c})` }}><b>{w}</b>{n}</span>)}</div>
    <p><b>It is used for</b> putting new ideas in order, and for warning you when the case for a position has weakened. <b>It never</b> closes a trade, moves a stop or sets the size. If more than half the questions are Unknown, there is no score.</p></section>
  {QS.map((q) => <section key={q.id} className="p-qa"><header><Icon n={q.icon} size={20} tone={false} /><h3>{q.name}</h3><span>{q.q}</span></header><p>{QA[q.id].need}</p><div className="p-tw"><div className="p-tr h"><span>Signal</span><span>For</span><span>Against</span></div>{QA[q.id].rows.map(([a, b, c]) => <div key={a} className="p-tr"><b>{a}</b><span className="good">{b}</span><span className="bad">{c}</span></div>)}</div>{QA[q.id].note && <p>{QA[q.id].note}</p>}</section>)}
  <div className="p-note"><b>What these can't promise.</b> The cut-offs are judgement and common convention, not tested results. Every answer and score is saved from the first day, so we can see which questions help.</div></>;
const Shape = ({ s: [n, dir, live, t, pts, neck, low] }) => <section className={"p-shp " + dir}><svg viewBox="0 0 100 60" role="img" aria-label={n}>{[neck, low].filter(Boolean).map((l, i) => <line key={i} x1={l[0][0]} y1={l[0][1]} x2={l[1][0]} y2={l[1][1]} />)}<polyline points={pts.map((p) => p.join(",")).join(" ")} /></svg><h3>{n}</h3><p>{t}</p></section>;
const Shapes = () => <><h1>Chart shapes</h1><p className="p-lead">These are the inferences traders commonly draw. Research finds that shapes add some information, but don't make money on their own, so a shape is one voice in the case and never decides alone.</p>
  <h2 className="p-h2">The app finds these now</h2><div className="p-shapes">{SHAPES.filter((s) => s[2]).map((s) => <Shape key={s[0]} s={s} />)}</div>
  <h2 className="p-h2">To build next, in this order</h2><div className="p-shapes">{SHAPES.filter((s) => !s[2]).map((s) => <Shape key={s[0]} s={s} />)}</div>
  <h2 className="p-h2">Where a shape is used</h2><div className="p-uses">{[["In the case", "gauge", "A confirmed shape moves the Stage answer one step, for or against. One still forming changes nothing, but you see it."], ["In the plan", "target", "Buy after a close through the line that confirms it, no more than one usual daily range past it. The stop goes just beyond the shape's last low. The distance it points to is marked on the chart; it is not an order."], ["On a position", "briefcase", "Forming or confirmed against you: a warning. Confirmed after a stretched run: part close. If you bought because of a shape and it fails: close."], ["In finding", "funnel", "Not a funnel yet. Every shape is recorded from the first day, and we decide on 30 June."]].map(([a, i, b]) => <section key={a}><h3><Icon n={i} size={18} tone={false} /> {a}</h3><p>{b}</p></section>)}</div></>;
const TABS = [["page", "George's page", Page], ["rules", "Position funnels", Rules], ["find", "Find funnels", Find], ["six", "Six questions", Quest], ["shapes", "Chart shapes", Shapes]];
function App() {
  const [t, setT] = useState(() => (TABS.some((x) => x[0] === location.hash.slice(1)) ? location.hash.slice(1) : "page")), C = TABS.find((x) => x[0] === t)[2];
  return <><nav className="p-tabs" aria-label="Parts of this drawing">{TABS.map(([k, n]) => <button key={k} type="button" aria-current={k === t ? "page" : undefined} className={k === t ? "on" : ""} onClick={() => { setT(k); try { history.replaceState(null, "", "#" + k); } catch {} window.scrollTo(0, 0); }}>{n}</button>)}</nav>
    <div className="page trade gk p-page"><p className="gk-eg">Mock-up. The rules are the proposed ones; the positions, prices and answers are invented. Nothing is sent.</p><C /></div></>;
}
createRoot(document.getElementById("root")).render(<App />);
