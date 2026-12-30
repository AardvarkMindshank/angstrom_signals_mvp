// 🧭 The case for one asset on George's page: the six icons, the picture and votes behind each, and the score. The answers are
// trade_case.py's; every line and bar is the asset's own data. Split from George.jsx on 30 Dec 2026.
import React, { useEffect, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { clock, moment } from "../../lib/format.js";
import { call, whyFailed } from "../../lib/service.js";

export const QS = () => [["trend", "trending-up", T("Trend"), T("Which way has it gone for months?")], ["stage", "gauge", T("Stage"), T("How far along is the current move?")],
  ["money", "dollar-sign", T("Money"), T("Is the money on your side?")], ["crowd", "users", T("Crowd"), T("Is everyone already in?")],
  ["reason", "newspaper", T("Reason"), T("Is there a reason outside the chart?")], ["context", "globe", T("Context"), T("Is the wider market helping?")]];
export const V = () => ({ F: [T("For"), "check", "f"], A: [T("Against"), "x", "a"], M: [T("Mixed"), "minus", "m"], U: [T("Unknown"), "circle-question-mark", "u"] });
export const BAND = { "Strong case": "var(--good)", "Fair case": "var(--good)", Split: "var(--warn)", "Weak case": "var(--bad)", "Case against": "var(--bad)" };
export const BANDS = () => ({ "Strong case": T("Strong case"), "Fair case": T("Fair case"), Split: T("Split"), "Weak case": T("Weak case"), "Case against": T("Case against") });
const SHAPES = () => ({ "Inverse head and shoulders": T("Inverse head and shoulders"), "Double bottom": T("Double bottom"), "Head and shoulders": T("Head and shoulders"), "Double top": T("Double top") });
export const usd = (v) => (v == null ? "–" : (Math.round(v * 100) < 0 ? "−$" : "$") + Math.abs(v).toLocaleString("en-US", Math.abs(v) < 10 && Math.round(v * 100) ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumFractionDigits: 0 }));
export const exact = (v) => Number(v).toLocaleString("en-US", { maximumFractionDigits: 8 });     // the price that was set, uncut
export const sg = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);

// What went wrong, when, and a short code for whoever looks into it; then the way to try again
export function Failed({ what, why, again }) {
  const w = why && why.kind ? why : { kind: "failed" };
  const said = { offline: T("Your device is offline."), signin: T("The service couldn't confirm your sign-in. Reload the page, or sign in again."), refused: T("The service refused it: this account isn't allowed to see it."), owner: T("The service couldn't check your account just then."),
    slow: T("The service is running but took too long to answer."), restarted: T("The service restarted at {when}.", { when: clock(w.since) }), down: T("The service isn't answering. It may be restarting."), dropped: T("The connection dropped before the answer came."), failed: T("The service is running, but this read failed.") }[w.kind];
  return <p className="ge-warn" role="alert">{what} {said} <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button>{w.at && <small className="ge-code">{T("At {when}. Code: {code}", { when: moment(w.at), code: w.code })}</small>}</p>;
}

// ---- the cases: two at a time, each kept for 15 minutes, as the service does
const kept = {}, waiting = [], KEEP = 15 * 60e3; let busy = 0;
const fresh = (k) => (kept[k] && Date.now() - kept[k].t < KEEP ? kept[k].x : null);
function next() {
  while (busy < 2 && waiting.length) {
    const [k, url, done] = waiting.shift(); busy++;
    call(url, { timeout: 120000 }).then((x) => { if (!(x.case && x.case.faults) && x.ok !== false && !/decisions/.test(k)) kept[k] = { x, t: Date.now() }; done(x); }, async (e) => done({ error: await whyFailed(e) })).finally(() => { busy--; next(); });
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
// Many at once, in the order given: {url: answer}
export function useMany(urls) {
  const key = urls.join("\n"), [got, set] = useState(() => Object.fromEntries(urls.map((u) => [u, fresh(u)]).filter((x) => x[1]))), [n, turn] = useState(0);
  useEffect(() => {
    let live = true; const jobs = [];
    set((was) => Object.fromEntries(urls.map((u) => [u, fresh(u) || was[u]]).filter((x) => x[1])));
    for (const u of urls) if (!fresh(u)) { const job = [u, u, (x) => live && set((was) => (x.error && was[u] && !was[u].error ? was : { ...was, [u]: x }))]; jobs.push(job); waiting.push(job); }
    next();
    const t = setInterval(() => document.visibilityState === "visible" && urls.some((u) => !fresh(u)) && turn((v) => v + 1), 60000);
    return () => { live = false; clearInterval(t); for (const j of jobs) { const i = waiting.indexOf(j); if (i >= 0) waiting.splice(i, 1); } };
  }, [key, n]);
  return [got, (u) => { for (const x of u ? [u] : urls) delete kept[x]; turn((v) => v + 1); }];
}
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
export const stageWord = (w) => ({ Starting: T("Starting"), "Under way": T("Under way"), Pausing: T("Pausing"), Stretched: T("Stretched"), Failing: T("Failing") })[w];

const HIGH = 540, WIDE = 360;
export const small = () => window.innerWidth <= 720 || window.innerHeight <= 600;
function place(rect, card) {                                 // above the icon, else below it, else beside the card: never over the icon
  const W = window.innerWidth, H = window.innerHeight, high = Math.min(HIGH, H - 16), left = Math.max(12, Math.min(W - WIDE - 28, rect.left + rect.width / 2 - WIDE / 2));
  if (rect.top - high - 10 >= 8) return { left, top: rect.top - high - 10, height: high };
  if (rect.bottom + 10 + high <= H - 8) return { left, top: rect.bottom + 10, height: high };
  return { left: card.right + 10 + WIDE <= W - 12 ? card.right + 10 : Math.max(12, card.left - WIDE - 10), top: Math.max(8, Math.min(H - high - 8, rect.top - high / 2)), height: high };
}
// One question's answer: its picture, a sentence, and every signal's vote. In the pop-up, and opened inside an idea or a position
export function Answer({ h, d, q, bare }) {
  const short = h.side === "short", market = d.market || "S&P 500", c = d.case, row = c.questions[q], v = V(), S = QS().find((s) => s[0] === q);
  const n = (x) => row.votes.filter((y) => y.vote === x).length, way = row.shape && row.shape.with, words = SAY(market), pic = d.pictures || {};
  const say = row.answer === "U" ? T("Too little is known to answer this one.") : q === "stage" && row.word === "Pausing" && row.shape ? (way ? T("Short-term signals show no clear direction, but a confirmed chart shape points your way.") : T("Short-term signals show no clear direction, and a confirmed chart shape points against you.")) : words[q][q === "stage" ? row.word : row.answer];
  const names = SIG(c.weekly, market), each = { F: v.F[0], A: v.A[0], M: T("Neither way"), U: T("Not known just now") };
  return <>
        {!bare && <div className="i-head"><div><b>{S[2]}</b><span>{S[3]}</span></div><strong className={v[row.answer][2]}>{(q === "stage" && stageWord(row.word)) || v[row.answer][0]}</strong></div>}
        <div className={"i-pic " + v[row.answer][2]}>{q === "trend" ? <TrendPic pic={pic} weekly={c.weekly} say={say} /> : q === "stage" ? <StagePic word={row.word} say={say} /> : q === "money" ? <MoneyPic flow={pic.flow} weekly={c.weekly} short={short} say={say} /> : q === "crowd" ? <CrowdPic row={row} say={say} /> : q === "reason" ? <ReasonPic row={row} /> : <ContextPic row={row} short={short} market={market} say={say} />}</div>
        <p className="i-say">{say}</p>
        <ul className="i-votes">{row.votes.map((x) => <li key={x.name} className={v[x.vote][2]} title={x.why === "Its history is still being checked" ? T("Its history is still being checked") : x.status === "silent" ? T("nothing recent") : each[x.vote]}><i><Icon n={v[x.vote][1]} size={12} tone={false} /></i>{names[x.name] || x.name}</li>)}</ul>
        {row.shape && row.word !== "Pausing" && <p className="i-extra">{way ? T("Chart shape confirmed: {name}. It points your way.", { name: SHAPES()[row.shape.name] || row.shape.name }) : T("Chart shape confirmed: {name}. It points against you.", { name: SHAPES()[row.shape.name] || row.shape.name })}</p>}
        {q === "stage" && row.rsi != null && <p className="i-extra">RSI {row.rsi}. {short ? T("Stretched needs 30 or less, and a price at the bottom of its usual range.") : T("Stretched needs 70 or more, and a price at the top of its usual range.")}</p>}
        {row.relative_volume != null && <p className="i-extra">{c.weekly ? T("Volume in the last full week: {n} times usual.", { n: row.relative_volume }) : T("Volume in the last full day: {n} times usual.", { n: row.relative_volume })}</p>}
        <p className="i-extra">{T("{f} for, {a} against, {m} neither way, {u} unknown.", { f: n("F"), a: n("A"), m: n("M"), u: n("U") })}{NEED[q] ? " " + T("A clear answer takes {n} on one side.", { n: NEED[q] }) : ""}{q === "stage" ? " " + T("Stretched is judged separately.") : ""}</p>
      </>;
}
export function Pop({ pop, setPop, stay, leave }) {
  const ref = useRef(null), { h, d, q, el, pin } = pop, sheet = small();
  const [at] = useState(() => (sheet ? undefined : place(el.getBoundingClientRect(), el.closest(".ge-card, .gv").getBoundingClientRect())));
  const c = d.case, Q = QS(), v = V(), S = Q.find((s) => s[0] === q), asked = Q.filter((s) => c.questions[s[0]]);
  const shut = () => { setPop(null); if (pin && el.isConnected) el.focus({ preventScroll: true }); };
  useEffect(() => { if (pin && ref.current) ref.current.querySelector(".i-tabs .on").focus({ preventScroll: true }); }, [pin]);
  useEffect(() => {
    const key = (e) => { if (e.key === "Escape") shut(); else if (pin && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); const i = asked.findIndex((s) => s[0] === q), to = asked[(i + (e.key === "ArrowRight" ? 1 : asked.length - 1)) % asked.length][0]; setPop({ ...pop, q: to }); const b = ref.current.querySelector(`[data-q="${to}"]`); if (b) b.focus({ preventScroll: true }); } };
    const out = (e) => { if (ref.current && !ref.current.contains(e.target) && !(e.target.closest && e.target.closest(".ge-six"))) setPop(null); }, sc = () => !sheet && setPop(null), turn = () => setPop(null);
    window.addEventListener("keydown", key); document.addEventListener("pointerdown", out); window.addEventListener("scroll", sc, { passive: true }); window.addEventListener("resize", turn);
    return () => { window.removeEventListener("keydown", key); document.removeEventListener("pointerdown", out); window.removeEventListener("scroll", sc); window.removeEventListener("resize", turn); };
  });
  return (
    <div ref={ref} className={"i-pop" + (sheet ? " sheet" : "")} style={at} role="dialog" aria-label={`${h.name}: ${S[2]}`} onPointerEnter={stay} onPointerLeave={(e) => e.pointerType === "mouse" && !pin && leave()}>
      <div className="i-top"><b>{h.name}</b><button type="button" className="i-x" aria-label={T("Close")} onClick={shut}><Icon n="x" size={18} tone={false} /></button></div>
      <div className="i-tabs">{Q.map((s) => { const r = c.questions[s[0]]; return <button key={s[0]} type="button" data-q={s[0]} disabled={!r} aria-label={s[2]} aria-pressed={s[0] === q} title={r ? s[2] : T("{question}: not asked for this asset", { question: s[2] })} className={(r ? v[r.answer][2] : "none") + (s[0] === q ? " on" : "")} onClick={() => setPop({ ...pop, q: s[0], pin: true })}><Icon n={s[1]} size={18} tone={false} /></button>; })}</div>
      <div className="i-body" key={q}><Answer h={h} d={d} q={q} /></div>
    </div>);
}
export function usePop() {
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

export function CaseView({ h, d, pop, again, quiet }) {
  const c = d.case, v = V();
  return <>
    <p className="ge-sc">{c.score == null ? <span>{T("Not enough known to score")}</span> : <><b style={{ "--c": BAND[c.band] }}>{sg(c.score)}</b><span>{BANDS()[c.band]}</span></>}<small>{quiet && d.score_then != null ? T("was {n}", { n: sg(d.score_then) }) : T("{k} of {n} answered", { k: c.known, n: c.asked })}</small></p>
    <div className="ge-six" role="group" aria-label={T("Six questions about {name}", { name: h.name })}>{QS().map(([q, icon, n]) => { const r = c.questions[q]; return <button key={q} type="button" disabled={!r} className={(r ? v[r.answer][2] : "none") + (pop.pop && pop.pop.h.id === h.id && pop.pop.q === q ? " on" : "")} aria-label={`${n}: ${r ? (q === "stage" && stageWord(r.word)) || v[r.answer][0] : T("not asked")}`} title={r ? undefined : T("{question}: not asked for this asset", { question: n })}
      onPointerEnter={(e) => r && e.pointerType === "mouse" && !small() && pop.over(h, d, q, e.currentTarget)} onPointerLeave={(e) => e.pointerType === "mouse" && pop.leave()} onClick={(e) => pop.pin(h, d, q, e.currentTarget)}><Icon n={icon} size={18} tone={false} /></button>; })}</div>
    {(!quiet || c.faults > 0) && <p className="ge-at">{c.faults ? <>{T("Signals read {when}. Some couldn't be read.", { when: moment(d.at) })}{again && <> <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></>}</> : T("Signals read {when}", { when: moment(d.at) })}</p>}
  </>;
}