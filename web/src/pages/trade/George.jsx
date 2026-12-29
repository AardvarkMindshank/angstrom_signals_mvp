// 🧭 George's page: Trade › Autopilot (design agreed by Angus 29 Dec 2026: docs/design/whole_trade.md, G). First piece,
// 30 Dec 2026: what you own on every connected real account, and the case for each holding: six questions and a score.
// Facts only so far: nothing here suggests, sizes or places a trade. New ideas and the money flow come next.
import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import "./george.css";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { price, moment } from "../../lib/format.js";
import { call } from "../../lib/service.js";
import { savePlan, plans } from "../../lib/plans.js";
import { currentSettings, saveSettings } from "../../lib/account.js";

const QS = () => [["trend", "trending-up", T("Trend"), T("Which way has it gone for months?")], ["stage", "gauge", T("Stage"), T("How far along is the current move?")],
  ["money", "dollar-sign", T("Money"), T("Is money coming in now?")], ["crowd", "users", T("Crowd"), T("Is everyone already in?")],
  ["reason", "newspaper", T("Reason"), T("Is there a reason outside the chart?")], ["context", "globe", T("Context"), T("Is the wider market helping?")]];
const V = () => ({ F: [T("For"), "check", "f"], A: [T("Against"), "x", "a"], M: [T("Mixed"), "minus", "m"], U: [T("Unknown"), "circle-question-mark", "u"] });
const BAND = { "Strong case": "var(--good)", "Fair case": "var(--good)", Split: "var(--warn)", "Weak case": "var(--bad)", "Case against": "var(--bad)" };
const PF = { etoro: "eToro", binance: "Binance", coinbase: "Coinbase", kraken: "Kraken" };
// The style is the Journal's own purpose for each position (lib/plans.js), so an answer here shows there too
const STYLES = () => [["swing", T("Swing"), T("Days to weeks")], ["long", T("Long-term"), T("Months")], ["hold", T("HODL"), T("Hold for years")]];
const KIND = { swing: "swing", long: "trend", hold: "hold" };
const BANDS = () => ({ "Strong case": T("Strong case"), "Fair case": T("Fair case"), Split: T("Split"), "Weak case": T("Weak case"), "Case against": T("Case against") });
const SHAPES = () => ({ "Inverse head and shoulders": T("Inverse head and shoulders"), "Double bottom": T("Double bottom"), "Head and shoulders": T("Head and shoulders"), "Double top": T("Double top") });
const usd = (v) => (v == null ? "–" : (v < 0 ? "−$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-US"));
const sg = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);

// ---- the cases: two at a time, each kept for the visit
const kept = {}, waiting = []; let busy = 0;
function next() {
  while (busy < 2 && waiting.length) {
    const [k, url, done] = waiting.shift(); busy++;
    call(url, { timeout: 120000 }).then((x) => { kept[k] = x; done(x); }, () => done({ error: true })).finally(() => { busy--; next(); });
  }
}
function useCase(h, on) {
  const k = h.key ? `${h.key}|${h.side}|${h.style || ""}` : null, [d, setD] = useState(k ? kept[k] : null), [n, again] = useState(0);
  useEffect(() => {
    if (!k || !on) return undefined;
    if (kept[k]) { setD(kept[k]); return undefined; }
    let live = true; setD(undefined);
    const job = [k, `/george/case?key=${encodeURIComponent(h.key)}&side=${h.side}${h.style ? `&style=${h.style}` : ""}`, (x) => live && setD(x)];
    waiting.push(job); next();
    return () => { live = false; const i = waiting.indexOf(job); if (i >= 0) waiting.splice(i, 1); };
  }, [k, on, n]);
  return [d, () => again((v) => v + 1)];
}
function useSeen() {                                         // a card asks for its case when it comes near the screen
  const ref = useRef(null), [seen, set] = useState(false);
  useEffect(() => {
    if (!ref.current || seen) return undefined;
    const io = new IntersectionObserver((e) => e.some((x) => x.isIntersecting) && set(true), { rootMargin: "300px" });
    io.observe(ref.current); return () => io.disconnect();
  }, [seen]);
  return [ref, seen];
}

// ---- the pictures: every line and bar is the asset's own data, never decoration
const path = (p) => p.map(([x, y], i) => (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1)).join("");
function TrendPic({ year }) {
  const pts = (year || []).filter((r) => r[0] != null);
  if (pts.length < 10) return <text x="160" y="76" textAnchor="middle">{T("Not enough history to draw")}</text>;
  const all = pts.flat().filter((v) => v != null), lo = Math.min(...all), hi = Math.max(...all), y = (v) => 10 + ((hi - v) / (hi - lo || 1)) * 112, x = (i) => 10 + (i / (pts.length - 1)) * 300;
  const avg = pts.map((r, i) => (r[1] == null ? null : [x(i), y(r[1])])).filter(Boolean);
  return <>{avg.length > 1 && <path d={path(avg)} className="i-soft" />}<path d={path(pts.map((r, i) => [x(i), y(r[0])]))} className="i-main" /><circle cx={x(pts.length - 1)} cy={y(pts[pts.length - 1][0])} r="5" className="i-dot" />
    <text x="10" y="146">{T("The last year")}</text><text x="310" y="146" textAnchor="end">{T("grey: 200-day average")}</text></>;
}
const STAGES = () => [["Starting", 0.16, T("Starting")], ["Under way", 0.4, T("Under way")], ["Stretched", 0.64, T("Stretched")], ["Failing", 0.87, T("Failing")]];
function StagePic({ word }) {
  const f = (t) => 116 - 88 * Math.exp(-(((t - 0.62) / 0.24) ** 2)), pts = Array.from({ length: 61 }, (_, i) => [14 + (i / 60) * 292, f(i / 60)]);
  const s = STAGES().find((q) => q[0] === word), at = s ? s[1] : word === "Pausing" ? 0.5 : null;
  return <><path d={path(pts)} className="i-soft" />{at != null && <><path d={path([...pts.filter((p) => p[0] <= 14 + at * 292), [14 + at * 292, f(at)]])} className="i-main" /><circle cx={14 + at * 292} cy={f(at)} r="13" className="i-halo" /><circle cx={14 + at * 292} cy={f(at)} r="6" className="i-dot" /></>}
    {STAGES().map(([k, t, n]) => <text key={k} x={14 + t * 292} y="146" textAnchor="middle" className={k === word ? "on" : ""}>{n}</text>)}</>;
}
function MoneyPic({ flow, weekly }) {
  if (!flow) return <text x="160" y="76" textAnchor="middle">{T("No trading volume to draw")}</text>;
  return <><line x1="10" x2="310" y1="68" y2="68" className="i-axis" />{flow.map((v, i) => { const h = Math.max(2, Math.abs(v) * 54); return <rect key={i} x={12 + i * 18.8} width="12" rx="4" y={v > 0 ? 66 - h : 70} height={h} className={v > 0 ? "i-in" : "i-out"} />; })}
    <text x="10" y="146">{weekly ? T("The last 16 weeks") : T("The last 16 days")}</text><text x="310" y="146" textAnchor="end">{T("buying above, selling below")}</text></>;
}
function Rail({ y, name, s, unknown }) {
  return <g><text x="10" y={y + 4} className="on">{name}</text><line x1="96" x2="304" y1={y} y2={y} className="i-rail" /><line x1="200" x2="200" y1={y - 9} y2={y + 9} className="i-axis" />
    {unknown ? <text x="200" y={y - 14} textAnchor="middle">{T("nothing recent")}</text> : <><line x1="200" x2={200 + s * 100} y1={y} y2={y} className={"i-bar " + (s < 0 ? "a" : "f")} /><circle cx={200 + s * 100} cy={y} r="8" className={"i-dot " + (s < 0 ? "a" : s > 0 ? "f" : "m")} /></>}</g>;
}
const Ends = () => <><text x="96" y="146">{T("against")}</text><text x="304" y="146" textAnchor="end">{T("for")}</text></>;
const one = (v) => (v === "F" ? 1 : v === "A" ? -1 : 0);
function RailsPic({ q, row }) {
  const rows = q === "reason" ? Object.entries(row.parts || {}).map(([k, p]) => [k === "news" ? T("News") : T("Facts"), p.strength, p.answer === "U"])
    : q === "context" ? row.votes.map((v, i) => [i ? T("Tide") : T("Its market"), one(v.vote), v.vote === "U"]) : [[T("The crowd"), row.strength, row.answer === "U"]];
  return <>{rows.map(([n, s, u], i) => <Rail key={n} y={rows.length === 1 ? 70 : 40 + i * 54} name={n} s={s} unknown={u} />)}<Ends /></>;
}
const SAY = () => ({
  trend: { F: T("It has been going your way for months, and most long views agree."), A: T("It has been going against you for months."), M: T("The long views don't agree on which way it has been going.") },
  stage: { Starting: T("The move has only just begun."), "Under way": T("The move is under way and not yet stretched."), Pausing: T("The move has paused. It could go either way from here."), Stretched: T("It has run a long way, fast."), Failing: T("Momentum has turned against you.") },
  money: { F: T("Trading volume is backing your side."), A: T("Trading volume is going against your side."), M: T("Buying and selling are about even.") },
  crowd: { F: T("The crowd is leaning the other way."), A: T("The crowd is already leaning your way, so fewer are left to join."), M: T("The crowd isn't leaning hard either way.") },
  reason: { F: T("Something outside the chart supports it."), A: T("What's happening outside the chart is against it."), M: T("What's outside the chart points no clear way.") },
  context: { F: T("Its market and the Tide are both helping."), A: T("Its market and the Tide are both against you."), M: T("The wider market gives no clear help or harm.") } });
const NEED = { trend: 4, stage: 3, money: 3, context: 2 };
const SIG = () => ({ "200-day average": T("200-day average"), "50 and 200 averages": T("50 and 200 averages"), "20 and 50 averages": T("20 and 50 averages"), "Ichimoku cloud": T("Ichimoku cloud"), "Trend direction": T("Trend direction"), "Several charts agree": T("Several charts agree"),
  "Momentum direction": T("Momentum direction"), "Sonar markers": T("Sonar markers"), "Market structure": T("Market structure"), "Candle pressure": T("Candle pressure"), "On-balance volume": T("On-balance volume"), "Volume-backed candle": T("Volume-backed candle"),
  Crowding: T("Crowding"), "Funding rate": T("Funding rate"), "Long/short accounts": T("Long/short accounts"), "Speculator positioning": T("Speculator positioning"), "News on the asset": T("News on the asset"), "Headline sentiment": T("Headline sentiment"), "Analyst momentum": T("Analyst momentum"),
  "Earnings drift": T("Earnings drift"), "Room to target": T("Room to target"), "Insider buying": T("Insider buying"), "Short interest": T("Short interest"), "Stocks against normal": T("Stocks against normal"), "Rate gap trend": T("Rate gap trend"), "Its market's trend": T("Its market's trend"), Tide: T("Tide") });
const stageWord = (w) => ({ Starting: T("Starting"), "Under way": T("Under way"), Pausing: T("Pausing"), Stretched: T("Stretched"), Failing: T("Failing") })[w];

function Pop({ pop, setPop, stay, leave }) {
  const ref = useRef(null), [at, setAt] = useState(null), { h, d, q, rect, pin } = pop, phone = window.innerWidth <= 720;
  const c = d.case, row = c.questions[q], Q = QS(), v = V(), S = Q.find((s) => s[0] === q), asked = Q.filter((s) => c.questions[s[0]]);
  useLayoutEffect(() => { if (phone || !ref.current) return; const w = 360, high = ref.current.offsetHeight, up = rect.top - high - 12 > 8;
    setAt({ left: Math.max(12, Math.min(window.innerWidth - w - 28, rect.left + rect.width / 2 - w / 2)), top: up ? rect.top - high - 10 : Math.max(8, Math.min(window.innerHeight - high - 10, rect.bottom + 10)) }); }, [h.id, q, rect, phone]);
  useEffect(() => {
    const key = (e) => { const i = asked.findIndex((s) => s[0] === q); if (e.key === "Escape") setPop(null); else if (pin && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); setPop({ ...pop, q: asked[(i + (e.key === "ArrowRight" ? 1 : asked.length - 1)) % asked.length][0] }); } };
    const out = (e) => { if (ref.current && !ref.current.contains(e.target) && !(e.target.closest && e.target.closest(".ge-six"))) setPop(null); }, sc = () => !phone && setPop(null);
    window.addEventListener("keydown", key); document.addEventListener("pointerdown", out); window.addEventListener("scroll", sc, { passive: true });
    return () => { window.removeEventListener("keydown", key); document.removeEventListener("pointerdown", out); window.removeEventListener("scroll", sc); };
  });
  const f = row.votes.filter((x) => x.vote === "F").length, known = row.votes.filter((x) => x.vote !== "U").length, say = row.answer === "U" ? T("Too little is known to answer this one.") : SAY()[q][q === "stage" ? row.word : row.answer];
  const names = SIG(), pic = d.pictures || {};
  return (
    <div ref={ref} className={"i-pop" + (phone ? " sheet" : "")} style={phone ? undefined : at ? { left: at.left, top: at.top } : { visibility: "hidden", left: 0, top: 0 }} role="dialog" aria-label={`${h.name}: ${S[2]}`} onPointerEnter={stay} onPointerLeave={(e) => e.pointerType === "mouse" && !pin && leave()}>
      <div className="i-tabs"><span>{h.name}</span>{Q.map((s) => { const r = c.questions[s[0]]; return <button key={s[0]} type="button" disabled={!r} aria-label={s[2]} aria-pressed={s[0] === q} title={r ? s[2] : T("{question}: not asked for this asset", { question: s[2] })} className={(r ? v[r.answer][2] : "none") + (s[0] === q ? " on" : "")} onClick={() => setPop({ ...pop, q: s[0], pin: true })}><Icon n={s[1]} size={17} tone={false} /></button>; })}<button type="button" className="i-x" aria-label={T("Close")} onClick={() => setPop(null)}><Icon n="x" size={18} tone={false} /></button></div>
      <div className="i-head"><div><b>{S[2]}</b><span>{S[3]}</span></div><strong className={v[row.answer][2]}>{(q === "stage" && stageWord(row.word)) || v[row.answer][0]}</strong></div>
      <div className={"i-pic " + v[row.answer][2]}><svg viewBox="0 0 320 154" role="img" aria-label={say}>{q === "trend" ? <TrendPic year={pic.year} /> : q === "stage" ? <StagePic word={row.word} /> : q === "money" ? <MoneyPic flow={pic.flow} weekly={c.weekly} /> : <RailsPic q={q} row={row} />}</svg></div>
      <p className="i-say">{say}</p>
      <ul className="i-votes">{row.votes.map((x) => <li key={x.name} className={v[x.vote][2]} title={x.vote === "U" && x.status !== "held" && x.status !== "silent" ? T("Not known just now") : x.why === "Its history is still being checked" ? T("Its history is still being checked") : v[x.vote][0]}><i><Icon n={v[x.vote][1]} size={12} tone={false} /></i>{names[x.name] || x.name}</li>)}</ul>
      {row.shape && <p className="i-extra">{T("Chart shape confirmed: {name}. It moves this answer one step.", { name: SHAPES()[row.shape.name] || row.shape.name })}</p>}
      {q === "stage" && row.rsi != null && <p className="i-extra">RSI {row.rsi}</p>}
      {row.relative_volume != null && <p className="i-extra">{T("Volume now: {n} times usual.", { n: row.relative_volume })}</p>}
      <p className="i-need">{T("{f} of {n} signals are for it; {k} are known.", { f, n: row.votes.length, k: known })}{NEED[q] ? " " + T("It takes {n} for a clear answer.", { n: NEED[q] }) : ""}</p>
    </div>);
}
function usePop() {
  const [pop, setPop] = useState(null), t = useRef(0), stay = () => clearTimeout(t.current), leave = () => { t.current = setTimeout(() => setPop((p) => (p && !p.pin ? null : p)), 180); };
  return [{ pop, setPop, stay, leave,
    over: (h, d, q, el) => { stay(); setPop((p) => (p && p.pin ? p : { h, d, q, rect: el.getBoundingClientRect() })); },
    pin: (h, d, q, el) => { stay(); setPop((p) => (p && p.pin && p.h.id === h.id && p.q === q ? null : { h, d, q, rect: el.getBoundingClientRect(), pin: true })); } }];
}

function Spark({ d, paid, name }) {
  if (!d || d.length < 2) return <div className="ge-spark" />;
  const lo = Math.min(...d, paid ?? d[0]), hi = Math.max(...d, paid ?? d[0]), far = paid != null && (paid > Math.max(...d) * 1.6 || paid < Math.min(...d) / 1.6);     // what you paid, unless it would flatten the line
  const a = far ? Math.min(...d) : lo, b = far ? Math.max(...d) : hi, y = (v) => 4 + ((b - v) / (b - a || 1)) * 64, ch = d[d.length - 1] / d[0] - 1, p = d.map((v, i) => `${((i / (d.length - 1)) * 300).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const id = "ge" + name.replace(/\W/g, "") + d.length;
  return <div className={"ge-spark " + (ch > 0.005 ? "up" : ch < -0.005 ? "dn" : "flat")}><svg viewBox="0 0 300 72" preserveAspectRatio="none" role="img" aria-label={T("{name}, last 3 months: {n}%", { name, n: sg(Math.round(ch * 100)) })}>
    <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--k)" stopOpacity=".28" /><stop offset="1" stopColor="var(--k)" stopOpacity="0" /></linearGradient></defs>
    <polygon points={`0,72 ${p} 300,72`} style={{ fill: `url(#${id})` }} />{paid != null && !far && <line x1="0" x2="300" y1={y(paid)} y2={y(paid)} />}<polyline points={p} /></svg>
    <small>{T("3 months")} {sg(Math.round(ch * 100))}%{paid != null && !far ? ` · ${T("dashed: what you paid")}` : ""}</small></div>;
}

function Holding({ h, platform, pop, onStyle }) {
  const [ref, seen] = useSeen(), old = platform && platform.state !== "fresh", [d, again] = useCase(h, seen && !old), [saving, setSaving] = useState(null);
  const c = d && d.case, v = V(), days = h.opened_at ? Math.max(1, Math.round((Date.now() - new Date(h.opened_at).getTime()) / 864e5)) : null, st = STYLES().find((s) => s[0] === h.style);
  const pick = async (k) => { setSaving(k); try { await onStyle(h, k); setSaving(null); } catch (e) { setSaving("failed"); } };
  return (
    <article ref={ref} className="ge-card" aria-label={h.name}>
      <header><div><h3>{h.name}</h3><p>{PF[h.platform] || h.platform} · {h.side === "short" ? T("Short") : T("Long")}{h.leverage > 1 ? ` · ×${h.leverage}` : ""}{days ? ` · ${days === 1 ? T("1 day") : T("{n} days", { n: days })}` : ""}</p></div>
        {st && <button type="button" className="ge-style" title={T("{style}: {what}. Tap to change.", { style: st[1], what: st[2] })} onClick={() => onStyle(h, null)}>{st[1]}</button>}</header>
      <p className="ge-val"><b>{usd(h.value)}</b>{h.pnl != null && <em className={h.pnl < 0 ? "bad" : "good"}>{h.pnl < 0 ? "−" : "+"}{usd(Math.abs(h.pnl))}{h.pnl_pct != null ? ` (${h.pnl_pct < 0 ? "−" : "+"}${Math.abs(h.pnl_pct).toFixed(0)}%)` : ""}</em>}{h.share != null && <small>{T("{n}% of your money", { n: h.share < 1 ? "<1" : Math.round(h.share) })}</small>}</p>
      {h.key && <Spark d={d && d.pictures && d.pictures.three_months} paid={h.entry} name={h.name} />}
      <div className="ge-mid">
        {!h.key ? <p className="m">{T("MarketNavi doesn't follow this one, so George can't judge it.")}</p>
          : old ? <p className="ge-warn">{T("Can't check: {platform}'s figures are from {when}.", { platform: PF[h.platform] || h.platform, when: platform.at ? moment(platform.at) : "–" })}</p>
          : !h.style ? <div className="ge-ask"><p>{T("How are you holding this?")}</p><div>{STYLES().map(([k, n, w]) => <button key={k} type="button" disabled={!!saving && saving !== "failed"} onClick={() => pick(k)}><b>{n}</b><small>{w}</small></button>)}</div>{saving === "failed" && <p className="ge-warn">{T("That couldn't be saved. Please try again.")}</p>}</div>
          : d === undefined || (d === null && seen) || !seen ? <div className="ge-wait" role="status">{T("George is reading the signals…")}</div>
          : d && d.error ? <p className="ge-warn">{T("The signals couldn't be read just now.")} <button type="button" className="linkish" onClick={again}>{T("Try again")}</button></p>
          : c && <>
            <p className="ge-sc">{c.score == null ? <span>{T("Not enough known to score")}</span> : <><b style={{ "--c": BAND[c.band] }}>{sg(c.score)}</b><span>{BANDS()[c.band]}</span></>}<small>{T("{k} of {n} answered", { k: c.known, n: c.asked })}</small></p>
            <div className="ge-six" role="group" aria-label={T("Six questions about {name}", { name: h.name })}>{QS().map(([q, icon, n]) => { const r = c.questions[q]; return <button key={q} type="button" disabled={!r} className={(r ? v[r.answer][2] : "none") + (pop.pop && pop.pop.h.id === h.id && pop.pop.q === q ? " on" : "")} aria-label={`${n}: ${r ? (q === "stage" && stageWord(r.word)) || v[r.answer][0] : T("not asked")}`} title={r ? undefined : T("{question}: not asked for this asset", { question: n })}
              onPointerEnter={(e) => r && e.pointerType === "mouse" && pop.over(h, d, q, e.currentTarget)} onPointerLeave={(e) => e.pointerType === "mouse" && pop.leave()} onClick={(e) => pop.pin(h, d, q, e.currentTarget)}><Icon n={icon} size={18} tone={false} /></button>; })}</div>
          </>}
      </div>
      <ul className="ge-facts">
        {h.no_stop > 0 && h.style !== "hold" && <li className="warn"><Icon n="shield" size={15} tone={false} />{h.no_stop === h.parts ? T("No safety exit set") : T("No safety exit on {n} of {m} parts", { n: h.no_stop, m: h.parts })}</li>}
        {h.stops.length > 0 && h.no_stop === 0 && <li><Icon n="shield" size={15} tone={false} />{h.stops.length === 1 ? T("Safety exit at {p}", { p: price(h.stops[0]) }) : T("Safety exits from {a} to {b}", { a: price(h.stops[0]), b: price(h.stops[h.stops.length - 1]) })}</li>}
        {h.size && <li className={h.size === "too_big" ? "warn" : ""}><Icon n="triangle-exclamation-point" size={15} tone={false} />{h.size === "too_big" ? T("Over 22% of your money in one asset") : T("Nearly at the 22% limit for one asset")}</li>}
      </ul>
      {h.key && <footer><a href={`#asset/${encodeURIComponent(h.key)}`}><Icon n="chart-line" size={16} tone={false} /> {T("Research")}</a><a href={`#ripples/${encodeURIComponent(h.name)}`}><Icon n="newspaper" size={16} tone={false} /> {T("In the news")}</a></footer>}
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
    const put = (s) => setD((x) => ({ ...x, holdings: x.holdings.map((y) => (y.id === h.id ? { ...y, style: s } : y)) }));
    if (k) { const had = await plans(true); for (const p of h.positions) { const was = had[`${h.connection}|${p}`] || {}; await savePlan({ connection_id: h.connection, position_id: p }, { ...was, kind: KIND[k] }); } }
    put(k);
  };
  const tabs = [["all", T("All")], ...d.platforms.map((p) => [p.id, p.label || PF[p.platform] || p.platform])], on = tabs.some((t) => t[0] === at) ? at : "all";
  const show = d.holdings.filter((h) => on === "all" || h.connection === on), m = d.money;
  return (
    <div className="ge">
      <section className="ge-top" aria-label={T("Your money")}>
        <div><small>{T("Your money")}</small><b>{usd(m.total)}</b></div><div><small>{T("Invested")}</small><b>{usd(m.invested)}</b></div><div><small>{T("Cash")}</small><b>{usd(m.cash)}</b></div>
        <p>{d.platforms.map((p) => <span key={p.id} className={p.state === "fresh" ? "" : "ge-warn"}>{p.label || PF[p.platform] || p.platform}: {p.at ? T("read {when}", { when: moment(p.at) }) : T("not read yet")}</span>)}</p>
      </section>
      <div className="ge-h"><h2>{T("Your positions")}</h2><span className="m">{T("{n} holdings", { n: d.holdings.length })}</span></div>
      {tabs.length > 2 && <nav className="tabs" aria-label={T("Platforms")}>{tabs.map(([k, n]) => <button key={k} type="button" className={on === k ? "on" : ""} aria-current={on === k ? "page" : undefined} onClick={() => { setAt(k); saveSettings({ george_platform: k }).catch(() => {}); }}>{n}</button>)}</nav>}
      {show.length ? <div className="ge-grid">{show.map((h) => <Holding key={h.id} h={h} platform={byId[h.connection]} pop={pop} onStyle={style} />)}</div> : <p className="sub">{T("Nothing open here.")}</p>}
      {m.copied_n > 0 && <p className="m">{T("Copied trades, {v} in {n} positions, are counted in your money but not judged: they are the copied trader's to manage.", { v: usd(m.copied), n: m.copied_n })}</p>}
      <p className="m ge-foot">{T("The score says how far the signals agree. It isn't a chance of winning, and it isn't financial advice.")}</p>
      {pop.pop && <Pop pop={pop.pop} setPop={pop.setPop} stay={pop.stay} leave={pop.leave} />}
    </div>);
}
