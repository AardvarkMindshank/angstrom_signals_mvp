// 🧭 George's page: Trade › Autopilot (design agreed by Angus 29 Dec 2026: docs/design/whole_trade.md, G). First piece,
// 30 Dec 2026: what you own on every connected real account, and the case for each holding: six questions and a score.
// Facts only so far: nothing here suggests, sizes or places a trade. New ideas and the money flow come next.
import React, { useEffect, useMemo, useRef, useState } from "react";
import "./george.css";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { moment } from "../../lib/format.js";
import { call } from "../../lib/service.js";
import { names as platformNames } from "../tradelog/Connections.jsx";
import { currentSettings, saveSettings } from "../../lib/account.js";
import Ideas from "./GeorgeIdeas.jsx";

const QS = () => [["trend", "trending-up", T("Trend"), T("Which way has it gone for months?")], ["stage", "gauge", T("Stage"), T("How far along is the current move?")],
  ["money", "dollar-sign", T("Money"), T("Is the money on your side?")], ["crowd", "users", T("Crowd"), T("Is everyone already in?")],
  ["reason", "newspaper", T("Reason"), T("Is there a reason outside the chart?")], ["context", "globe", T("Context"), T("Is the wider market helping?")]];
const V = () => ({ F: [T("For"), "check", "f"], A: [T("Against"), "x", "a"], M: [T("Mixed"), "minus", "m"], U: [T("Unknown"), "circle-question-mark", "u"] });
const BAND = { "Strong case": "var(--good)", "Fair case": "var(--good)", Split: "var(--warn)", "Weak case": "var(--bad)", "Case against": "var(--bad)" };
// How a holding is held is kept in the member's settings (george_styles), apart from the Journal's purpose
const STYLES = () => [["swing", T("Swing"), T("Days to weeks")], ["long", T("Long-term"), T("Months")], ["hold", T("HODL"), T("Hold for years")]];
const BANDS = () => ({ "Strong case": T("Strong case"), "Fair case": T("Fair case"), Split: T("Split"), "Weak case": T("Weak case"), "Case against": T("Case against") });
const SHAPES = () => ({ "Inverse head and shoulders": T("Inverse head and shoulders"), "Double bottom": T("Double bottom"), "Head and shoulders": T("Head and shoulders"), "Double top": T("Double top") });
export const usd = (v) => (v == null ? "–" : (Math.round(v * 100) < 0 ? "−$" : "$") + Math.abs(v).toLocaleString("en-US", Math.abs(v) < 10 && Math.round(v * 100) ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumFractionDigits: 0 }));
const exact = (v) => Number(v).toLocaleString("en-US", { maximumFractionDigits: 8 });     // the price that was set, uncut
const sg = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);

// ---- the cases: two at a time, each kept for 15 minutes, as the service does
const kept = {}, waiting = [], KEEP = 15 * 60e3; let busy = 0;
const fresh = (k) => (kept[k] && Date.now() - kept[k].t < KEEP ? kept[k].x : null);
function next() {
  while (busy < 2 && waiting.length) {
    const [k, url, done] = waiting.shift(); busy++;
    call(url, { timeout: 120000 }).then((x) => { if (!(x.case && x.case.faults) && x.ok !== false) kept[k] = { x, t: Date.now() }; done(x); }, () => done({ error: true })).finally(() => { busy--; next(); });
  }
}
export function useCall(url, on) {
  const [got, setGot] = useState({ url, x: url ? fresh(url) : null }), [n, again] = useState(0);
  useEffect(() => {
    if (!url || !on) return undefined;
    let live = true;
    const put = (x) => live && setGot((was) => (x.error && was.url === url && was.x && !was.x.error ? was : { url, x })), old = fresh(url);     // a failed re-read keeps the last answer, with its time
    if (old) put(old);
    const job = old ? null : [url, url, put];
    if (job) { waiting.push(job); next(); }
    const t = setTimeout(() => again((v) => v + 1), KEEP + 1000);
    return () => { live = false; clearTimeout(t); const i = waiting.indexOf(job); if (i >= 0) waiting.splice(i, 1); };
  }, [url, on, n]);
  return [got.url === url ? got.x : null, () => { setGot({ url, x: null }); again((v) => v + 1); }];
}
const useCase = (h, on) => useCall(h.key ? `/george/case?key=${encodeURIComponent(h.key)}&side=${h.side}${h.style ? `&style=${h.style}` : ""}` : null, on);
export function useSeen() {                                         // a card asks for its case when it comes near the screen
  const ref = useRef(null), [seen, set] = useState(false);
  useEffect(() => {
    if (!ref.current || seen) return undefined;
    const io = new IntersectionObserver((e) => e.some((x) => x.isIntersecting) && set(true), { rootMargin: "300px" });
    io.observe(ref.current); return () => io.disconnect();
  }, [seen]);
  return [ref, seen];
}

// ---- the pictures: every line and bar is the asset's own data; Stage and Crowd are sketches and say so
const path = (p) => p.map(([x, y], i) => (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1)).join("");
const smooth = (p) => p.reduce((d, [x, y], i) => { if (!i) return `M${x} ${y}`; const [a, b] = p[i - 1], m = (a + x) / 2; return d + `C${m} ${b} ${m} ${y} ${x} ${y}`; }, "");
const Svg = ({ children, say }) => <svg viewBox="0 0 320 128" role="img" aria-label={say}>{children}</svg>;
const Cap = ({ a, b }) => <p className="i-cap"><span>{a}</span><span>{b}</span></p>;
const period = (days, full, whole) => (days >= full * 0.9 ? whole : days > 28 ? T("{n} weeks", { n: Math.round(days / 7) }) : T("{n} days", { n: days }));
function TrendPic({ pic, weekly, say }) {
  const pts = (pic.year || []).filter((r) => r[0] != null);
  if (pts.length < 5) return <p className="i-none">{T("Not enough history to draw")}</p>;
  const all = pts.flat().filter((v) => v != null), lo = Math.min(...all), hi = Math.max(...all), y = (v) => 8 + ((hi - v) / (hi - lo || 1)) * 112, x = (i) => 10 + (i / (pts.length - 1)) * 300;
  const avg = pts.map((r, i) => (r[1] == null ? null : [x(i), y(r[1])])).filter(Boolean);
  return <><Svg say={say}>{avg.length > 1 && <path d={path(avg)} className="i-soft" />}<path d={path(pts.map((r, i) => [x(i), y(r[0])]))} className="i-main" /><circle cx={x(pts.length - 1)} cy={y(pts[pts.length - 1][0])} r="5" className="i-dot" /></Svg>
    <Cap a={period(pic.year_days || 0, 365, T("The last year"))} b={avg.length > 1 ? (weekly ? T("grey: 43-week average") : T("grey: 200-day average")) : ""} /></>;
}
const STAGES = () => [["Starting", 0.125, T("Starting")], ["Under way", 0.375, T("Under way")], ["Stretched", 0.625, T("Stretched")], ["Failing", 0.875, T("Failing")]];
function StagePic({ word, say }) {
  const f = (t) => 116 - 88 * Math.exp(-(((t - 0.62) / 0.24) ** 2)), pts = Array.from({ length: 61 }, (_, i) => [(i / 60) * 320, f(i / 60)]), s = STAGES().find((q) => q[0] === word), at = s ? s[1] : null;
  return <><Svg say={say}><path d={path(pts)} className="i-soft" />{at != null && <><path d={path([...pts.filter((p) => p[0] <= at * 320), [at * 320, f(at)]])} className="i-main" /><circle cx={at * 320} cy={f(at)} r="13" className="i-halo" /><circle cx={at * 320} cy={f(at)} r="6" className="i-dot" /></>}</Svg>
    <p className="i-cap four">{STAGES().map(([k, , n]) => <span key={k} className={k === word ? "on" : ""}>{n}</span>)}</p><p className="i-note">{T("A sketch, not the price. Up = your way.")}</p></>;
}
function MoneyPic({ flow, weekly, short, say }) {
  if (!flow) return <p className="i-none">{T("No trading volume to draw")}</p>;
  const w = 300 / flow.length;
  return <><Svg say={say}><line x1="10" x2="310" y1="64" y2="64" className="i-axis" />{flow.map((v, i) => { const h = Math.max(2, Math.abs(v) * 56); return <rect key={i} x={10 + i * w + w * 0.18} width={w * 0.64} rx="4" y={v > 0 ? 62 - h : 66} height={h} className={(v > 0) !== short ? "i-in" : "i-out"} />; })}</Svg>
    <Cap a={weekly ? T("{n} weeks", { n: flow.length }) : T("{n} trading days", { n: flow.length })} b={T("up: buying, down: selling (estimate)")} /><p className="i-note">{T("The bars are one estimate. The signals below decide the answer.")}</p></>;
}
function CrowdPic({ row, say }) {
  const n = row.answer === "U" ? 0 : Math.round(5 - row.strength * 4);
  return <><Svg say={say}>{Array.from({ length: 10 }, (_, i) => <g key={i} className={i < n ? "i-in2" : "i-off"} transform={`translate(${26 + i * 29.8} 72)`}><circle cx="0" cy="-17" r="8" /><path d="M-12 15c0-13 5-18 12-18s12 5 12 18z" /></g>)}</Svg>
    <Cap a={row.answer === "U" ? T("not known") : T("filled: on your side")} b={T("a sketch: half filled = no clear crowd")} /></>;
}
function ReasonPic({ row }) {
  return <div className="i-rails">{Object.entries(row.parts || {}).map(([k, p]) => { const s = p.strength; return <React.Fragment key={k}><b>{k === "news" ? T("News") : T("Facts")}</b>
    {p.answer === "U" ? <span className="m">{k === "news" ? T("nothing recent") : T("not known")}</span> : <span className="rail"><u className={s < 0 ? "a" : "f"} style={s < 0 ? { right: "50%", width: `${-s * 50}%` } : { left: "50%", width: `${s * 50}%` }} /><i className={s < 0 ? "a" : s > 0 ? "f" : "m"} style={{ left: `${50 + s * 50}%` }} /></span>}</React.Fragment>; })}<b /><p className="i-cap"><span>{T("against")}</span><span>{T("for")}</span></p></div>;
}
const one = (v) => (v === "F" ? 1 : v === "A" ? -1 : 0);
function ContextPic({ row, short, market, say }) {
  const [m, t] = row.votes, up = one(m && m.vote) * (short ? -1 : 1), wind = one(t && t.vote), sea = (o) => smooth(Array.from({ length: 11 }, (_, i) => [i * 32, 100 + o + (i % 2 ? 5 : -5)]));
  return <><Svg say={say}><path d={`M20 ${50 + up * 18} C110 ${50 + up * 18} 180 ${50 - up * 22} 300 ${50 - up * 30}`} className={"i-main " + (m && m.vote === "F" ? "f" : m && m.vote === "A" ? "a" : "m")} />
    <g transform="translate(150 88)" className="i-boat"><path d="M-24 4h48l-9 13h-30z" /><path d="M2 -34v34h-20z" /><path d="M6 -28v28h15z" /></g><path d={sea(4)} className="i-sea" /><path d={sea(13)} className="i-sea two" />
    {wind !== 0 && [0, 1, 2].map((i) => <path key={i} d={wind > 0 ? `M${40 + i * 22} 84h14m-5-5 5 5-5 5` : `M${294 - i * 22} 84h-14m5-5-5 5 5 5`} className="i-wind" />)}</Svg>
    <Cap a={`${market}: ${!m || m.vote === "U" ? T("not known") : up > 0 ? T("rising") : up < 0 ? T("falling") : T("no clear direction")}`} b={`${T("Tide")}: ${!t || t.vote === "U" ? T("not known") : wind > 0 ? T("helping you") : wind < 0 ? T("against you") : T("neither way")}`} /></>;
}
// Every sentence is true for a long and a short, on daily and weekly signals (head-trader, 30 Dec 2026)
const SAY = (market) => ({
  trend: { F: T("Most of the trend signals point your way."), A: T("Most of the trend signals point against you."), M: T("The trend signals show no clear direction.") },
  stage: { Starting: T("Momentum has recently turned your way."), "Under way": T("Momentum is with you."), Pausing: T("Short-term signals show no clear direction."), Stretched: T("It has run a long way, fast."), Failing: T("Momentum is against you.") },
  money: { F: T("Most of the money signals are on your side."), A: T("Most of the money signals are against you."), M: T("The money signals show no clear side.") },
  crowd: { F: T("Traders are leaning to the other side more than usual."), A: T("Traders are already leaning your way more than usual, so fewer are left to join."), M: T("There's no clear crowd on either side.") },
  reason: { F: T("Something outside the chart supports it."), A: T("Something outside the chart is against it."), M: T("What's outside the chart points no clear way.") },
  context: { F: T("{market} and the Tide are both helping.", { market }), A: T("{market} and the Tide are both against you.", { market }), M: T("The wider market gives no clear help or harm.") } });
const NEED = { trend: 4, stage: 3, money: 3, context: 2 };
const SIG = (weekly, market) => ({ "200-day average": weekly ? T("43-week average") : T("200-day average"), "50 and 200 averages": T("50 and 200 averages"), "20 and 50 averages": T("20 and 50 averages"), "Ichimoku cloud": T("Ichimoku cloud"), "Trend direction": T("Trend direction"), "Several charts agree": T("Several charts agree"),
  "Momentum direction": T("Momentum direction"), "Sonar markers": T("Sonar markers"), "Market structure": T("Market structure"), "Candle pressure": T("Candle pressure"), "On-balance volume": T("On-balance volume"), "Volume-backed candle": T("Volume-backed candle"),
  Crowding: T("Crowding"), "Funding rate": T("Funding rate"), "Long/short accounts": T("Long/short accounts"), "Speculator positioning": T("Speculator positioning"), "News on the asset": T("News on the asset"), "Headline sentiment": T("Headline sentiment"), "Analyst momentum": T("Analyst momentum"),
  "Earnings drift": T("Earnings drift"), "Room to target": T("Room to target"), "Insider buying": T("Insider buying"), "Short interest": T("Short interest"), "Stocks against normal": T("Stocks against normal"), "Rate gap trend": T("Rate gap trend"), "Its market's trend": T("{market} trend", { market }), Tide: T("Tide") });
const stageWord = (w) => ({ Starting: T("Starting"), "Under way": T("Under way"), Pausing: T("Pausing"), Stretched: T("Stretched"), Failing: T("Failing") })[w];

const HIGH = 540, WIDE = 360;
const small = () => window.innerWidth <= 720 || window.innerHeight <= 600;
function place(rect, card) {                                 // above the icon, else below it, else beside the card: never over the icon
  const W = window.innerWidth, H = window.innerHeight, high = Math.min(HIGH, H - 16), left = Math.max(12, Math.min(W - WIDE - 28, rect.left + rect.width / 2 - WIDE / 2));
  if (rect.top - high - 10 >= 8) return { left, top: rect.top - high - 10, height: high };
  if (rect.bottom + 10 + high <= H - 8) return { left, top: rect.bottom + 10, height: high };
  return { left: card.right + 10 + WIDE <= W - 12 ? card.right + 10 : Math.max(12, card.left - WIDE - 10), top: Math.max(8, Math.min(H - high - 8, rect.top - high / 2)), height: high };
}
function Pop({ pop, setPop, stay, leave }) {
  const ref = useRef(null), { h, d, q, el, pin } = pop, sheet = small(), short = h.side === "short", market = d.market || "S&P 500";
  const [at] = useState(() => (sheet ? undefined : place(el.getBoundingClientRect(), el.closest(".ge-card").getBoundingClientRect())));
  const c = d.case, row = c.questions[q], Q = QS(), v = V(), S = Q.find((s) => s[0] === q), asked = Q.filter((s) => c.questions[s[0]]);
  const shut = () => { setPop(null); if (pin && el.isConnected) el.focus({ preventScroll: true }); };
  useEffect(() => { if (pin && ref.current) ref.current.querySelector(".i-tabs .on").focus({ preventScroll: true }); }, [pin]);
  useEffect(() => {
    const key = (e) => { if (e.key === "Escape") shut(); else if (pin && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); const i = asked.findIndex((s) => s[0] === q), to = asked[(i + (e.key === "ArrowRight" ? 1 : asked.length - 1)) % asked.length][0]; setPop({ ...pop, q: to }); const b = ref.current.querySelector(`[data-q="${to}"]`); if (b) b.focus({ preventScroll: true }); } };
    const out = (e) => { if (ref.current && !ref.current.contains(e.target) && !(e.target.closest && e.target.closest(".ge-six"))) setPop(null); }, sc = () => !sheet && setPop(null), turn = () => setPop(null);
    window.addEventListener("keydown", key); document.addEventListener("pointerdown", out); window.addEventListener("scroll", sc, { passive: true }); window.addEventListener("resize", turn);
    return () => { window.removeEventListener("keydown", key); document.removeEventListener("pointerdown", out); window.removeEventListener("scroll", sc); window.removeEventListener("resize", turn); };
  });
  const n = (x) => row.votes.filter((y) => y.vote === x).length, way = row.shape && row.shape.with, words = SAY(market), pic = d.pictures || {};
  const say = row.answer === "U" ? T("Too little is known to answer this one.") : q === "stage" && row.word === "Pausing" && row.shape ? (way ? T("Short-term signals show no clear direction, but a confirmed chart shape points your way.") : T("Short-term signals show no clear direction, and a confirmed chart shape points against you.")) : words[q][q === "stage" ? row.word : row.answer];
  const names = SIG(c.weekly, market), each = { F: v.F[0], A: v.A[0], M: T("Neither way"), U: T("Not known just now") };
  return (
    <div ref={ref} className={"i-pop" + (sheet ? " sheet" : "")} style={at} role="dialog" aria-label={`${h.name}: ${S[2]}`} onPointerEnter={stay} onPointerLeave={(e) => e.pointerType === "mouse" && !pin && leave()}>
      <div className="i-top"><b>{h.name}</b><button type="button" className="i-x" aria-label={T("Close")} onClick={shut}><Icon n="x" size={18} tone={false} /></button></div>
      <div className="i-tabs">{Q.map((s) => { const r = c.questions[s[0]]; return <button key={s[0]} type="button" data-q={s[0]} disabled={!r} aria-label={s[2]} aria-pressed={s[0] === q} title={r ? s[2] : T("{question}: not asked for this asset", { question: s[2] })} className={(r ? v[r.answer][2] : "none") + (s[0] === q ? " on" : "")} onClick={() => setPop({ ...pop, q: s[0], pin: true })}><Icon n={s[1]} size={18} tone={false} /></button>; })}</div>
      <div className="i-body" key={q}>
        <div className="i-head"><div><b>{S[2]}</b><span>{S[3]}</span></div><strong className={v[row.answer][2]}>{(q === "stage" && stageWord(row.word)) || v[row.answer][0]}</strong></div>
        <div className={"i-pic " + v[row.answer][2]}>{q === "trend" ? <TrendPic pic={pic} weekly={c.weekly} say={say} /> : q === "stage" ? <StagePic word={row.word} say={say} /> : q === "money" ? <MoneyPic flow={pic.flow} weekly={c.weekly} short={short} say={say} /> : q === "crowd" ? <CrowdPic row={row} say={say} /> : q === "reason" ? <ReasonPic row={row} /> : <ContextPic row={row} short={short} market={market} say={say} />}</div>
        <p className="i-say">{say}</p>
        <ul className="i-votes">{row.votes.map((x) => <li key={x.name} className={v[x.vote][2]} title={x.why === "Its history is still being checked" ? T("Its history is still being checked") : x.status === "silent" ? T("nothing recent") : each[x.vote]}><i><Icon n={v[x.vote][1]} size={12} tone={false} /></i>{names[x.name] || x.name}</li>)}</ul>
        {row.shape && row.word !== "Pausing" && <p className="i-extra">{way ? T("Chart shape confirmed: {name}. It points your way.", { name: SHAPES()[row.shape.name] || row.shape.name }) : T("Chart shape confirmed: {name}. It points against you.", { name: SHAPES()[row.shape.name] || row.shape.name })}</p>}
        {q === "stage" && row.rsi != null && <p className="i-extra">RSI {row.rsi}. {short ? T("Stretched needs 30 or less, and a price at the bottom of its usual range.") : T("Stretched needs 70 or more, and a price at the top of its usual range.")}</p>}
        {row.relative_volume != null && <p className="i-extra">{c.weekly ? T("Volume in the last full week: {n} times usual.", { n: row.relative_volume }) : T("Volume in the last full day: {n} times usual.", { n: row.relative_volume })}</p>}
        <p className="i-extra">{T("{f} for, {a} against, {m} neither way, {u} unknown.", { f: n("F"), a: n("A"), m: n("M"), u: n("U") })}{NEED[q] ? " " + T("A clear answer takes {n} on one side.", { n: NEED[q] }) : ""}{q === "stage" ? " " + T("Stretched is judged separately.") : ""}</p>
      </div>
    </div>);
}
function usePop() {
  const [pop, setPop] = useState(null), t = useRef(0), stay = () => clearTimeout(t.current), leave = () => { t.current = setTimeout(() => setPop((p) => (p && !p.pin ? null : p)), 180); };
  return [{ pop, setPop, stay, leave,
    over: (h, d, q, el) => { stay(); setPop((p) => (p && p.pin ? p : p && p.h.id === h.id && p.q === q ? p : { h, d, q, el })); },
    pin: (h, d, q, el) => { stay(); setPop((p) => (p && p.pin && p.h.id === h.id && p.q === q ? null : { h, d, q, el, pin: true })); } }];
}

export function Spark({ d, days, paid, short, name, bare }) {
  if (!d || d.length < 2) return <div className={"ge-spark" + (bare ? " bare" : "")} />;
  const lo = Math.min(...d, paid ?? d[0]), hi = Math.max(...d, paid ?? d[0]), far = paid != null && (paid > Math.max(...d) * 1.6 || paid < Math.min(...d) / 1.6);     // what you paid, unless it would flatten the line
  const a = far ? Math.min(...d) : lo, b = far ? Math.max(...d) : hi, y = (v) => 4 + ((b - v) / (b - a || 1)) * 64, ch = d[d.length - 1] / d[0] - 1, p = d.map((v, i) => `${((i / (d.length - 1)) * 300).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const span = period(days || 0, 90, T("3 months"));
  const id = "ge" + name.replace(/\W/g, "") + d.length;
  return <div className={"ge-spark " + (ch > 0.005 ? "up" : ch < -0.005 ? "dn" : "flat") + (bare ? " bare" : "")}><svg viewBox="0 0 300 72" preserveAspectRatio="none" role="img" aria-label={T("{name}, {period}: {n}%", { name, period: span, n: sg(Math.round(ch * 100)) })}>
    <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--k)" stopOpacity=".28" /><stop offset="1" stopColor="var(--k)" stopOpacity="0" /></linearGradient></defs>
    <polygon points={`0,72 ${p} 300,72`} style={{ fill: `url(#${id})` }} />{paid != null && !far && <line x1="0" x2="300" y1={y(paid)} y2={y(paid)} />}<polyline points={p} /></svg>
    {!bare && <small>{span} {sg(Math.round(ch * 100))}%{paid != null && !far ? ` · ${short ? T("dashed: your entry price") : T("dashed: what you paid")}` : ""}</small>}</div>;
}

export function CaseView({ h, d, pop, again }) {
  const c = d.case, v = V();
  return <>
    <p className="ge-sc">{c.score == null ? <span>{T("Not enough known to score")}</span> : <><b style={{ "--c": BAND[c.band] }}>{sg(c.score)}</b><span>{BANDS()[c.band]}</span></>}<small>{T("{k} of {n} answered", { k: c.known, n: c.asked })}</small></p>
    <div className="ge-six" role="group" aria-label={T("Six questions about {name}", { name: h.name })}>{QS().map(([q, icon, n]) => { const r = c.questions[q]; return <button key={q} type="button" disabled={!r} className={(r ? v[r.answer][2] : "none") + (pop.pop && pop.pop.h.id === h.id && pop.pop.q === q ? " on" : "")} aria-label={`${n}: ${r ? (q === "stage" && stageWord(r.word)) || v[r.answer][0] : T("not asked")}`} title={r ? undefined : T("{question}: not asked for this asset", { question: n })}
      onPointerEnter={(e) => r && e.pointerType === "mouse" && !small() && pop.over(h, d, q, e.currentTarget)} onPointerLeave={(e) => e.pointerType === "mouse" && pop.leave()} onClick={(e) => pop.pin(h, d, q, e.currentTarget)}><Icon n={icon} size={18} tone={false} /></button>; })}</div>
    <p className="ge-at">{c.faults ? <>{T("Signals read {when}. Some couldn't be read.", { when: moment(d.at) })}{again && <> <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></>}</> : T("Signals read {when}", { when: moment(d.at) })}</p>
  </>;
}
// A section that folds to what matters; open or shut is remembered. First visit: only the first is open
export function Fold({ name, icon, title, note, summary, first, children }) {
  const saved = (currentSettings().george_open || {})[name], [open, setOpen] = useState(saved === undefined ? !!first : !!saved);
  const flip = () => { setOpen(!open); saveSettings({ george_open: { ...(currentSettings().george_open || {}), [name]: !open } }).catch(() => {}); };
  return <section className={"ge-fold" + (open ? "" : " shut")}><button type="button" className="ge-fh" aria-expanded={open} onClick={flip}><Icon n={icon} size={18} /><h2>{title}</h2><span className="ge-note">{note}</span><span className="ge-tog"><span>{open ? T("Close") : T("Open")}</span><Icon n={open ? "chevron-up" : "chevron-down"} size={18} tone={false} /></span></button>{open ? children : summary}</section>;
}
function Mini({ h, old }) {
  const [ref, seen] = useSeen(), [d] = useCase(h, seen && !old), c = h.style && d && d.case;
  return <span ref={ref} className="gi-mini"><span><b>{h.name}</b><small>{usd(h.value)}{h.pnl_pct != null && <em className={h.pnl_pct < 0 ? "bad" : h.pnl_pct > 0 ? "good" : ""}> {h.pnl_pct > 0 ? "+" : h.pnl_pct < 0 ? "−" : ""}{Math.abs(h.pnl_pct).toFixed(0)}%</em>}</small></span><Spark d={d && d.pictures && d.pictures.three_months} days={90} name={h.name + "m"} bare /><strong style={{ "--c": c && c.score != null ? BAND[c.band] : undefined }}>{c && c.score != null ? sg(c.score) : "–"}</strong></span>;
}
const MIX = () => [["long", T("Long-term"), "var(--t-teal)"], ["swing", T("Swing"), "var(--t-blue)"], ["hold", T("HODL"), "var(--t-gold)"], ["none", T("Not said yet"), "color-mix(in srgb, var(--ang-muted) 38%, transparent)"], ["copied", T("Copied"), "var(--t-purple)"], ["cash", T("Cash"), "var(--t-slate)"]];
function Mix({ d }) {                                        // the money by how it is held
  const w = { cash: d.money.cash, copied: d.money.copied };
  for (const h of d.holdings) { const k = h.style || "none"; w[k] = (w[k] || 0) + (h.value || 0); }
  const all = Object.values(w).reduce((a, v) => a + Math.max(0, v), 0), rows = MIX().filter(([k]) => w[k] > 0);
  if (!(all > 0)) return null;
  return <div className="ge-mix"><div className="ge-bar" aria-hidden="true">{rows.map(([k, , c]) => <i key={k} style={{ width: `${(w[k] / all) * 100}%`, background: c }} />)}</div><ul>{rows.map(([k, n, c]) => <li key={k}><i style={{ background: c }} />{n} {w[k] / all < 0.01 ? "<1" : Math.round((w[k] / all) * 100)}%</li>)}</ul></div>;
}
function Styles({ now, saving, onPick, onClose }) {
  return <div className="ge-ask"><p><span>{T("How are you holding this?")}</span>{now && <button type="button" className="i-x" aria-label={T("Cancel")} onClick={onClose}><Icon n="x" size={16} tone={false} /></button>}</p>
    <div>{STYLES().map(([k, n, w]) => <button key={k} type="button" className={k === now ? "on" : ""} aria-pressed={k === now} disabled={saving === true} onClick={() => onPick(k)}><b>{n}</b><small>{w}</small></button>)}</div>{saving === "failed" && <p className="ge-warn">{T("That couldn't be saved. Please try again.")}</p>}</div>;
}
function Facts({ h, platform }) {
  const short = h.side === "short", risky = h.style !== "hold" || short || h.leverage > 1, out = [], shield = "shield", warn = "triangle-exclamation-point";
  if (h.no_stop > 0 && risky) out.push([h.style ? "warn" : "", shield, h.no_stop === h.parts ? T("You haven't set a safety exit") : T("No safety exit on {n} of {m} parts", { n: h.no_stop, m: h.parts })]);
  else if (h.stops.length && !h.no_stop) out.push(["", shield, h.stops.length === 1 ? T("Safety exit at {p}", { p: exact(h.stops[0]) }) : T("Safety exits from {a} to {b}", { a: exact(h.stops[0]), b: exact(h.stops[h.stops.length - 1]) })]);
  else if (h.no_stop == null && risky) out.push(["", shield, T("Safety exits on {platform} can't be read here", { platform })]);
  if (h.size && !(h.fund && h.style === "hold" && !(h.leverage > 1))) out.push(["warn", warn, h.size === "too_big" ? (h.share > 22 ? T("Over 22% in one asset: well past the 20% limit") : T("Over 22% in one asset, counting leverage: well past the 20% limit")) : h.share > 20 ? T("Over the 20% limit for one asset") : T("Over the 20% limit for one asset, counting leverage")]);
  return <ul className="ge-facts">{out.map(([k, i, t]) => <li key={t} className={k}><Icon n={i} size={15} tone={false} />{t}</li>)}</ul>;
}
function Holding({ h, platform, label, pop, onStyle }) {
  const [ref, seen] = useSeen(), old = platform && platform.state !== "fresh", [d, again] = useCase(h, seen && !old), [asking, setAsking] = useState(false), [saving, setSaving] = useState(false);
  const c = d && d.case, v = V(), days = h.opened_at ? Math.max(1, Math.round((Date.now() - new Date(h.opened_at).getTime()) / 864e5)) : null, st = STYLES().find((s) => s[0] === h.style);
  const pick = async (k) => { if (k === h.style) { setAsking(false); return; } setSaving(true); try { await onStyle(h, k); setSaving(false); setAsking(false); } catch (e) { setSaving("failed"); } };
  const about = [label, h.side === "short" ? T("Short") : T("Long"), h.leverage > 1 && (h.parts > 1 ? T("up to ×{n}", { n: h.leverage }) : `×${h.leverage}`), days && (h.parts > 1 ? T("first opened {n} days ago", { n: days }) : days === 1 ? T("1 day") : T("{n} days", { n: days }))].filter(Boolean).join(" · ");
  const topic = h.symbol && !/[=^]/.test(h.key || "=") ? h.symbol : h.name, pnl = h.pnl == null ? null : Math.round(h.pnl * 100) / 100;
  return (
    <article ref={ref} className="ge-card" aria-label={h.name}>
      <header><div><h3>{h.name}</h3><p>{about}</p></div>
        {st && h.key && <button type="button" className="ge-style" aria-expanded={asking} title={T("{style}: {what}. Tap to change.", { style: st[1], what: st[2] })} onClick={() => { setSaving(false); setAsking(!asking); }}>{st[1]}<Icon n="chevron-down" size={14} tone={false} /></button>}</header>
      <p className="ge-val"><b>{usd(h.value)}</b>{pnl != null && <em className={pnl < 0 ? "bad" : pnl > 0 ? "good" : ""}>{pnl > 0 ? "+" : ""}{usd(pnl)}{h.pnl_pct != null ? ` (${h.pnl_pct > 0 ? "+" : h.pnl_pct < 0 ? "−" : ""}${Math.abs(h.pnl_pct).toFixed(Math.abs(h.pnl_pct) < 1 && h.pnl_pct ? 1 : 0)}%)` : ""}</em>}</p>
      <p className="ge-share">{h.share == null ? T("Its value isn't known") : T("{n}% of your money is in this asset", { n: h.share < 1 ? "<1" : Math.round(h.share) })}</p>
      {h.key && <Spark d={d && d.pictures && d.pictures.three_months} days={d && d.pictures && d.pictures.three_months_days} paid={h.entry} short={h.side === "short"} name={h.name} />}
      <div className="ge-mid">
        {!h.key ? <p className="ge-note">{T("George couldn't match this to an asset in MarketNavi, so he can't judge it.")}</p>
          : old ? <p className="ge-warn">{platform.at ? T("Can't check: {platform}'s figures are from {when}.", { platform: label, when: moment(platform.at) }) : T("Not read yet.")}</p>
          : !h.style || asking ? <Styles now={h.style} saving={saving} onPick={pick} onClose={() => setAsking(false)} />
          : !d ? <div className="ge-wait" role="status">{T("George is reading the signals…")}</div>
          : d.error || !c ? <p className="ge-warn">{T("The signals couldn't be read just now.")} <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></p>
          : <>
            <CaseView h={h} d={d} pop={pop} again={again} />
          </>}
      </div>
      <Facts h={h} platform={label} />
      {h.key && <footer><a href={`#asset/${encodeURIComponent(h.key)}`}><Icon n="chart-line" size={16} tone={false} /> {T("Research")}</a><a href={`#ripples/${encodeURIComponent(topic)}`}><Icon n="newspaper" size={16} tone={false} /> {T("In the news")}</a></footer>}
    </article>);
}

export default function George() {
  const [d, setD] = useState(undefined), [at, setAt] = useState(currentSettings().george_platform || "all"), [pop] = usePop();
  const load = () => call("/george/positions", { timeout: 60000 }).then(setD, () => setD((x) => x || null));
  useEffect(() => { load(); const t = setInterval(() => document.visibilityState === "visible" && load(), 300000); return () => clearInterval(t); }, []);
  const byId = useMemo(() => Object.fromEntries(((d && d.platforms) || []).map((p) => [p.id, p])), [d]);
  if (d === undefined) return <p className="sub">{T("Loading…")}</p>;
  if (!d) return <p className="sub">{T("Your positions couldn't be read just now.")} <button type="button" className="linkish" onClick={() => { setD(undefined); load(); }}>{T("Try again")}</button></p>;
  if (!d.platforms.length) return <p className="sub">{T("Connect a platform in the Trade Log to see what you hold here.")} <a className="linkish trlink" href="#journal/trades">{T("Open the Trade Log")} ›</a></p>;
  const style = async (h, k) => {
    const was = currentSettings().george_styles || {}, all = Object.fromEntries(Object.entries({ ...was, [h.id]: { s: k, p: h.positions } }).slice(-300));
    try { await saveSettings({ george_styles: all }); } catch (e) { Object.assign(currentSettings(), { george_styles: was }); throw e; }
    setD((x) => ({ ...x, holdings: x.holdings.map((y) => (y.id === h.id ? { ...y, style: k } : y)) }));
  };
  const label = platformNames(d.platforms);
  const tabs = [["all", T("All")], ...d.platforms.map((p) => [p.id, label[p.id]])], on = tabs.some((t) => t[0] === at) ? at : "all";
  const show = d.holdings.filter((h) => on === "all" || h.connection === on), m = d.money;
  return (
    <div className="ge">
      <section className="ge-top" aria-label={T("Your money")}>
        <div><small>{T("Your money")}</small><b>{usd(m.total)}</b></div><div><small>{T("In positions")}</small><b>{usd(m.invested)}</b></div><div><small>{T("Cash")}</small><b>{usd(m.cash)}</b></div>
        <Mix d={d} />
        <p>{d.platforms.map((p) => <span key={p.id} className={p.state === "fresh" ? "" : "ge-warn"}>{label[p.id]}: {p.at ? T("read {when}", { when: moment(p.at) }) : T("not read yet")}</span>)}{d.updating && <span>{T("Updating now…")}</span>}{m.partial && <span className="ge-warn">{T("Some values aren't known, so these totals are too low.")}</span>}</p>
      </section>
      <Ideas holdings={d.holdings} pop={pop} />
      <Fold name="positions" icon="briefcase" title={T("Your positions")} note={d.holdings.length === 1 ? T("1 holding") : T("{n} holdings", { n: d.holdings.length })} summary={d.holdings.length > 0 && <div className="gi-sum">{d.holdings.slice(0, 4).map((h) => <Mini key={h.id} h={h} old={(byId[h.connection] || {}).state !== "fresh"} />)}{d.holdings.length > 4 && <span className="gi-mini gi-more">{T("{n} more", { n: d.holdings.length - 4 })}</span>}</div>}>
      {tabs.length > 2 && <nav className="tabs" aria-label={T("Platforms")}>{tabs.map(([k, n]) => <button key={k} type="button" className={on === k ? "on" : ""} aria-current={on === k ? "page" : undefined} onClick={() => { setAt(k); saveSettings({ george_platform: k }).catch(() => {}); }}>{n}</button>)}</nav>}
      {show.length ? <div className="ge-grid">{show.map((h) => <Holding key={h.id} h={h} platform={byId[h.connection]} label={label[h.connection]} pop={pop} onStyle={style} />)}</div> : <p className="sub">{d.platforms.some((p) => (on === "all" || p.id === on) && p.state !== "never") ? T("Nothing open here.") : T("Not read yet.")}</p>}
      {m.copied_n > 0 && <p className="ge-note">{T("Copied trades, {v} in {n} positions, are counted in your money but not judged: they are the copied trader's to manage.", { v: usd(m.copied), n: m.copied_n })}</p>}
      </Fold>
      <p className="ge-note ge-foot">{T("The score says how far the signals agree. It isn't a chance of winning. A low score on its own is not a reason to sell. This isn't financial advice.")}</p>
      {pop.pop && <Pop key={pop.pop.h.id + (pop.pop.pin ? "" : pop.pop.q)} pop={pop.pop} setPop={pop.setPop} stay={pop.stay} leave={pop.leave} />}
    </div>);
}
