// 🧭 One position on George's page: its card, what opens below it, and the confirmation (docs/design/whole_trade.md C and G).
// What to do comes from the position funnels (position_runner.py); nothing is decided here. Real accounts can't be changed from
// MarketNavi yet, so going ahead records the decision, and it counts as done when the platform shows it.
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { dayMonth, moment } from "../../lib/format.js";
import { moves } from "../../lib/george.js";
import { CaseView, Spark } from "./georgeCase.jsx";
import { ACT, CHECK, CaseTable, Dismiss, Modal, REASON, Why, checkInfo, price, reasonWord, units, usd, uuid } from "./georgeKit.jsx";

const STYLES = () => [["swing", T("Swing"), T("Days to weeks")], ["long", T("Long-term"), T("Months")], ["hold", T("HODL"), T("Hold for years")]];
const part = (h) => (h.units > 0 ? h.units : 0);
// What the button does, in a few words
export const todo = (x, h, exit) => { const a = x.amount || {}; const to = exit ?? a.exit;
  const some = { n: units(a.units), m: units(a.of), v: usd(a.usd) }, short = h.side === "short";
  return x.act === "part" || (x.act === "close" && a.share < 0.999) ? (short ? T("Buy back {n} of {m}, about {v}", some) : T("Sell {n} of {m}, about {v}", some)) : x.act === "close" ? (short ? T("Buy back all {n}", { n: units(part(h)) }) : T("Sell all {n}", { n: units(part(h)) }))
    : x.act === "raise" ? onParts(h, a, to) || (a.from ? T("Safety exit from {a} to {b}", { a: price(a.from, h), b: price(to, h) }) : T("Set a safety exit at {p}", { p: price(to, h) })) : exit != null ? onParts(h, a, exit) || T("Safety exit to {p}", { p: price(exit, h) }) : T("Nothing to do"); };

export function Facts({ h, platform, quiet, said = [] }) {
  const short = h.side === "short", risky = h.style !== "hold" || short || h.leverage > 1, out = [], shield = "shield", warn = "triangle-exclamation-point";
  if (h.borrowed) out.push(["warn", warn, T("HODL is for assets you own without borrowing.")]);
  if (h.no_stop > 0 && risky) { if (!said.includes("no_exit")) out.push([h.style ? "warn" : "", shield, h.no_stop === h.parts ? T("You haven't set a safety exit") : T("No safety exit on {n} of {m} parts", { n: h.no_stop, m: h.parts })]); }
  else if (h.stops.length && !h.no_stop) out.push(["", shield, h.stops.length === 1 ? T("Safety exit at {p}", { p: price(h.stops[0], h) }) : T("Safety exits from {a} to {b}", { a: price(h.stops[0], h), b: price(h.stops[h.stops.length - 1], h) })]);
  else if (h.no_stop == null && risky && !quiet) out.push(["", shield, T("Safety exits on {platform} can't be read here", { platform })]);
  if (h.size && !said.includes("too_big") && !(h.size === "big" && said.includes("nearly_big")) && !(h.fund && !(h.leverage > 1))) out.push(["warn", warn, h.size === "too_big" ? (h.share > 22 ? T("Over 22% in one asset: well past the 20% limit") : T("Over 22% in one asset, counting leverage: well past the 20% limit")) : h.share > 20 ? T("Over the 20% limit for one asset") : T("Over the 20% limit for one asset, counting leverage")]);
  return out.length > 0 && <ul className="ge-facts">{out.map(([k, i, t]) => <li key={t} className={k}><Icon n={i} size={15} tone={false} />{t}</li>)}</ul>;
}
function Styles({ now, saving, onPick, onClose }) {
  return <div className="ge-ask"><p><span>{T("How are you holding this?")}</span>{now && <button type="button" className="i-x" aria-label={T("Cancel")} onClick={onClose}><Icon n="x" size={16} tone={false} /></button>}</p>
    <div>{STYLES().map(([k, n, w]) => <button key={k} type="button" className={k === now ? "on" : ""} aria-pressed={k === now} disabled={saving === true} onClick={() => onPick(k)}><b>{n}</b><small>{w}</small></button>)}</div>{saving === "failed" && <p className="ge-warn">{T("That couldn't be saved. Please try again.")}</p>}</div>;
}
export const ripple = (h) => `#ripples/${encodeURIComponent(h.symbol && !/[=^]/.test(h.key || "=") ? h.symbol : h.name)}`;
export const Links = ({ h, name, onGo }) => <><a className="gk-ib" href={`#asset/${encodeURIComponent(h.key)}`} onClick={onGo} aria-label={T("Research {name}", { name })} title={T("{name}'s page: chart, every signal, all the detail", { name })}><Icon n="chart-line" size={18} tone={false} /></a>
  <a className="gk-ib" href={ripple(h)} onClick={onGo} aria-label={T("{name} in the news", { name })} title={T("{name} in the news (Ripples)", { name })}><Icon n="newspaper" size={18} tone={false} /></a></>;

// What stands: a decision the member already made, with a way back
export function Stands({ s, on, onUndo }) {
  const [bad, setBad] = useState(false);
  return <span className="gk-stands"><Icon n={s.what === "acted" ? "clock" : s.what === "snoozed" ? "bell-off" : "x"} size={15} tone={false} />
    <span>{bad ? T("That couldn't be undone. Please try again.") : s.what === "acted" ? T("Waiting to see it on {platform}", { platform: on }) : s.what === "snoozed" ? T("Snoozed until {when}", { when: moment(s.until) }) : reasonWord(s.reason) ? T("Dismissed: {why}", { why: reasonWord(s.reason) }) : T("Dismissed")}</span>
    <button type="button" className="linkish ge-again" onClick={() => onUndo(s).then((r) => setBad(!r), () => setBad(true))}>{T("Undo")}</button></span>;
}

export function Card({ h, x, exit, onGo, platform, label, pop, open, onOpen, onStyle, again, onAsk, onUndo, innerRef }) {
  const old = platform && platform.state !== "fresh", [asking, setAsking] = useState(false), [saving, setSaving] = useState(false);
  const c = x && x.case, a = x && x.advice, s = x && x.standing, st = STYLES().find((q) => q[0] === h.style), days = h.opened_at ? Math.max(1, Math.round((Date.now() - new Date(h.opened_at).getTime()) / 864e5)) : null;
  const pick = async (k) => { if (k === h.style) { setAsking(false); return; } setSaving(true); try { await onStyle(h, k); setSaving(false); setAsking(false); } catch (e) { setSaving("failed"); } };
  const about = [label, h.side === "short" ? T("Short") : T("Long"), h.leverage > 1 && (h.parts > 1 ? T("up to ×{n}", { n: h.leverage }) : `×${h.leverage}`), days && (h.parts > 1 ? T("first opened {n} days ago", { n: days }) : days === 1 ? T("1 day") : T("{n} days", { n: days }))].filter(Boolean).join(" · ");
  const pnl = h.pnl == null ? null : Math.round(h.pnl * 100) / 100, judged = c && h.style && !old, act = judged && a ? a.act : null, A = act && ACT(h.side)[act], words = a ? REASON({ ...a, score: c && c.score }, h, label) : {};
  const lead = a && (a.act !== "hold" ? words[a.reasons[0]] : words[a.warnings[0]]), more = a ? (a.act !== "hold" ? a.reasons.length - 1 : 0) + (a.act !== "hold" ? a.warnings.length : Math.max(0, a.warnings.length - 1)) : 0;
  return (
    <article ref={innerRef} data-id={h.id} className={"ge-card gk-card" + (open ? " open" : "") + (s ? " past" : "")} style={A ? { "--c": A[2] } : undefined} aria-label={h.name} onClick={(e) => judged && a && !e.target.closest("button,a,.ge-ask") && onOpen()}>
      <header><h3>{h.name}</h3>{act && <span className="gk-act"><Icon n={A[1]} size={15} tone={false} />{act === "raise" ? (h.side === "short" ? T("Lower safety exit") : T("Raise safety exit")) : A[0]}</span>}<p>{about}</p></header>
      <p className="ge-val"><b>{usd(h.value)}</b>{pnl != null && <em className={pnl < 0 ? "bad" : pnl > 0 ? "good" : ""}>{pnl > 0 ? "+" : ""}{usd(pnl)}{h.pnl_pct != null ? ` (${h.pnl_pct > 0 ? "+" : h.pnl_pct < 0 ? "−" : ""}${Math.abs(h.pnl_pct).toFixed(Math.abs(h.pnl_pct) < 1 && h.pnl_pct ? 1 : 0)}%)` : ""}</em>}</p>
      <p className="ge-share">{h.share == null ? T("Its value isn't known") : T("{n}% of your money is in this asset", { n: h.share < 1 ? "<1" : Math.round(h.share) })}
        {st && h.key && <button type="button" className="ge-style" aria-expanded={asking} title={T("{style}: {what}. Tap to change.", { style: st[1], what: st[2] })} onClick={() => { setSaving(false); setAsking(!asking); }}>{st[1]}<Icon n="chevron-down" size={14} tone={false} /></button>}</p>
      {h.key && <Spark d={x && x.pictures && x.pictures.three_months} days={x && x.pictures && x.pictures.three_months_days} paid={h.entry} short={h.side === "short"} name={h.name} />}
      {asking ? null : <div className="gk-say">{lead ? <p><b>{lead[0]}.</b> {lead[1]}{more > 0 && ` ${more === 1 ? T("1 more point inside.") : T("{n} more points inside.", { n: more })}`}</p> : judged && a ? <p>{T("Nothing to do.")}</p> : null}<Facts h={h} platform={label} quiet={!!(a && a.warnings.includes("exit_unread"))} said={a && a.act !== "hold" ? a.reasons.slice(0, 1) : a ? a.warnings.slice(0, 1) : []} /></div>}
      <div className="ge-mid">
        {!h.key ? <p className="ge-note">{T("George couldn't match this to an asset in MarketNavi, so he can't judge it.")}</p>
          : old ? <p className="ge-warn">{platform.at ? T("Can't check: {platform}'s figures are from {when}.", { platform: label, when: moment(platform.at) }) : T("Not read yet.")}</p>
          : !h.style || asking ? <Styles now={h.style} saving={saving} onPick={pick} onClose={() => setAsking(false)} />
          : !x ? <div className="ge-wait" role="status">{T("George is reading the signals…")}</div>
          : x.error || !c ? <p className="ge-warn">{T("The signals couldn't be read just now.")} <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></p>
          : <CaseView h={h} d={x} pop={pop} again={again} quiet />}
      </div>
      {h.key && <footer className="gk-foot"><p className={s ? "" : "ge-note"}>{s ? <Stands s={s} on={label} onUndo={onUndo} /> : act ? todo(a, h, exit) : ""}</p>
        <div><Links h={h} name={h.name} onGo={onGo} />{judged && a && <button type="button" className="gk-ib" aria-expanded={open} onClick={onOpen} aria-label={open ? T("Close {name}", { name: h.name }) : T("See why: {name}", { name: h.name })} title={T("See why, and every check")}><Icon n={open ? "chevron-up" : "chevron-down"} size={18} tone={false} /></button>}
          {act && act !== "hold" && !s && <><button type="button" className="gk-ib" onClick={() => onAsk("dismiss")} aria-label={T("Dismiss {name}", { name: h.name })} title={T("Dismiss, and say why")}><Icon n="x" size={18} tone={false} /></button><button type="button" className="primary gk-go" onClick={() => onAsk("act")}>{T("Execute")}</button></>}</div></footer>}
    </article>);
}

// The price since before it was opened, with the safety exit to drag. It can only move closer to the price
export function Chart({ h, x, exit, onExit, still }) {
  const box = useRef(null), svg = useRef(null), [W, setW] = useState(560), [no, setNo] = useState(""), drag = useRef(null);
  useLayoutEffect(() => { const el = box.current, ro = new ResizeObserver(() => setW(el.clientWidth || 560)); ro.observe(el); setW(el.clientWidth || 560); return () => ro.disconnect(); }, []);
  const e = x.advice.extra, up = h.side === "long" ? 1 : -1, k = x.chart.last && h.price && Math.abs(h.price / x.chart.last - 1) > 0.1 ? h.price / x.chart.last : 1, c = x.chart.c.map((v) => v * k), now = h.price ?? c[c.length - 1], t = x.chart.t;
  const H = W < 480 ? 260 : 290, right = W < 480 ? 104 : 132, was = e.exit, show = [now, h.entry, was, exit, e.level].filter((v) => v > 0), all = [...c, ...show], lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.08 || hi * 0.02;
  const scale = drag.current ? drag.current.scale : { lo: lo - pad, hi: hi + pad }, y = (v) => 10 + ((scale.hi - v) / (scale.hi - scale.lo)) * (H - 40), inv = (py) => scale.hi - ((py - 10) / (H - 40)) * (scale.hi - scale.lo), px = (i) => 4 + (i / Math.max(1, c.length - 1)) * (W - right - 12);
  const near = h.platform === "etoro" && (h.key || "").startsWith("Crypto|") ? 0.1 : 0.002, tight = !!was && !h.no_stop && near > 0.05 && up * (now - was) < now * near, can = !still && now > 0 && !!onExit && (exit > 0) && !tight;
  const why = (v) => (up * (now - v) < now * near - 1e-9 ? (near > 0.05 ? T("eToro keeps crypto safety exits at least 10% from the price.") : T("It must stay on the losing side of today's price.")) : was && !h.no_stop && up * (v - was) < -1e-9 ? T("George never moves a safety exit further away.") : "");
  const put = (v) => { const bad = why(v); let w = v; if (bad) { const edge = up * (now - v) < now * near ? now * (1 - up * near) : was; w = edge; } setNo(bad); onExit(Number(w.toPrecision(5))); };
  useEffect(() => { const el = svg.current, hold = (ev) => { if (ev.target.closest && ev.target.closest("[data-drag]") && ev.cancelable) ev.preventDefault(); }; el.addEventListener("touchstart", hold, { passive: false }); return () => el.removeEventListener("touchstart", hold); }, []);
  const at = (ev) => { const r = svg.current.getBoundingClientRect(); return (ev.clientY - r.top) * (H / r.height); };
  const labels = [[T("Now"), now, "now"], [h.side === "short" ? T("You sold at") : T("You paid"), h.entry, "ent"], ...(e.level && x.advice.warnings.includes("breakout_failed") ? [[T("Level it broke"), e.level, "lvl"]] : []), ...(exit > 0 ? [[T("Safety exit"), exit, "stop"]] : [])].filter((l) => l[1] > 0).map(([n, v, kk]) => ({ n, v, k: kk, y: y(v) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < labels.length; i++) labels[i].y = Math.max(labels[i].y, labels[i - 1].y + 31); for (let i = labels.length - 1, m = H - 44; i >= 0; i--, m -= 31) labels[i].y = Math.min(labels[i].y, m);
  const knob = (W - right) / 2, moved = exit > 0 && was && Math.abs(exit / was - 1) > 1e-4, oy = h.opened_at ? t.findIndex((d) => d >= String(h.opened_at).slice(0, 10)) : -1;
  return (
    <div className="gk-chart" ref={box}><svg ref={svg} width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="group" aria-label={T("{name}: the price since before you opened it, and your safety exit", { name: h.name })}
      onPointerMove={(ev) => { if (!drag.current) return; put(inv(at(ev) - drag.current.dy)); }} onPointerUp={() => { drag.current = null; setNo(""); }} onPointerCancel={() => { drag.current = null; setNo(""); }}>
      {exit > 0 && <rect x="0" width={W - right} y={up > 0 ? y(exit) : 0} height={Math.max(0, up > 0 ? H - 30 - y(exit) : y(exit))} className="gk-below" />}
      {h.entry > 0 && <line x1="0" x2={W - right} y1={y(h.entry)} y2={y(h.entry)} className="gk-l" />}{labels.some((l) => l.k === "lvl") && <line x1="0" x2={W - right} y1={y(e.level)} y2={y(e.level)} className="gk-l lvl" />}
      {moved && <line x1="0" x2={W - right} y1={y(was)} y2={y(was)} className="gk-l was" />}{exit > 0 && <line x1="0" x2={W - right} y1={y(exit)} y2={y(exit)} className="gk-l stop" />}
      {oy > 0 && <><line x1={px(oy)} x2={px(oy)} y1="6" y2={H - 30} className="gk-l open" /><text x={px(oy)} y={H - 10} className="gk-lab" textAnchor={px(oy) < 40 ? "start" : "middle"}>{T("opened {day}", { day: dayMonth(String(h.opened_at).slice(0, 10)) })}</text></>}
      <polyline points={c.map((v, i) => `${px(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} className={"gk-line " + (c[c.length - 1] > c[0] * 1.005 ? "up" : c[c.length - 1] < c[0] * 0.995 ? "dn" : "")} /><circle cx={px(c.length - 1)} cy={y(now)} r="4.5" className="gk-dot" />
      {labels.map((l) => <text key={l.k} x={W - right + 8} y={l.y} className={"gk-lab " + l.k}>{l.n}<tspan x={W - right + 8} dy="15">{price(l.v, h)}</tspan></text>)}
      {can && <g data-drag="" className="gk-grab" tabIndex={0} role="slider" aria-label={T("Your safety exit")} aria-valuemin={Math.min(was || 0, now)} aria-valuemax={now} aria-valuenow={exit} aria-valuetext={price(exit, h)} onKeyDown={(ev) => { const d = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[ev.key]; if (!d) return; ev.preventDefault(); put(exit + d * now * 0.005); }}
        onPointerDown={(ev) => { ev.preventDefault(); svg.current.setPointerCapture(ev.pointerId); drag.current = { dy: at(ev) - y(exit), scale }; }}><rect x="0" y={y(exit) - 22} width={W - right} height="44" fill="transparent" /><rect x={knob - 24} y={y(exit) - 11} width="48" height="22" rx="11" className="gk-knob" /><path d={`M${knob - 8} ${y(exit) - 3}h16M${knob - 8} ${y(exit) + 3}h16`} className="gk-grip" /></g>}
    </svg>{tight && onExit && !still && <p className="gk-hint">{T("Your safety exit is already closer than eToro's 10% minimum, so it can't be moved now.")}</p>}{can && <p className={"gk-hint" + (no ? " bad" : "")} role="status">{no ? <><Icon n="x" size={14} tone={false} /> {no}</> : can ? T("Drag the safety exit to change it. It can only move closer to the price.") : ""}</p>}</div>);
}

// The risk left from today's price once the safety exit stands at `exit` (position_runner.at_risk, for a level the member drags)
export function riskAt(h, x, exit) {
  const up = h.side === "long" ? 1 : -1;
  return leftOf(x) * h.rows.reduce((t, p) => t + Math.max(0, up * (h.price - exitOf(h, x, p, exit))) * p.units * perDollar(h), 0);
}
const leftOf = (x) => (x.advice.act === "part" ? 1 - x.advice.amount.share : 1);
// each part keeps its own safety exit when that is the better one; only the parts without one get it when some have none
const exitOf = (h, x, p, exit) => (moves(h.rows, h.side, exit, (x.advice.amount || {}).bare).includes(p) ? exit : p.stop);
// what is made or lost since it was opened if every part leaves at its safety exit; null while a part has none
const ifHit = (h, x, exit) => { const up = h.side === "long" ? 1 : -1; return h.rows.some((p) => !p.entry || !exitOf(h, x, p, exit)) ? null : leftOf(x) * h.rows.reduce((t, p) => t + up * (exitOf(h, x, p, exit) - p.entry) * p.units * perDollar(h), 0); };
const onParts = (h, a, to) => {
  const rows = moves(h.rows, h.side, to, a.bare), n = rows.length, p = price(to, h);
  if (!n) return T("Your safety exit stays where it is");
  const now = [...new Set(rows.map((r) => (r.stop ? price(r.stop, h) : T("no exit"))))].join(", ");
  return n < h.parts ? T("Set the safety exit at {p} on {n} of {m} parts (now {now}). Leave the others as they are", { p, n, m: h.parts, now }) : a.act === "part" ? T("Move the safety exit on the rest to {p}", { p }) : null;
};
const perDollar = (h) => (h.units && h.price && h.controls ? h.controls / (h.units * h.price) : 1);                 // 1 for a price in dollars
const figures = (h, x, exit) => {
  const a = x.advice, f = a.facts, hit = ifHit(h, x, exit);
  return [[T("You hold"), units(h.units)], [T("Profit or loss now"), h.pnl == null ? "–" : (h.pnl > 0 ? "+" : "") + usd(h.pnl), h.pnl], [f.profit_r == null ? T("Against the risk taken") : a.extra.one_r_estimated ? T("Against the risk taken (estimate)") : T("Against the risk taken"), f.profit_r == null ? T("Not known") : T("{n} times", { n: (f.profit_r < 0 ? "−" : "+") + Math.abs(f.profit_r).toFixed(1) })],
    [a.act === "part" ? T("If the exit is hit on the rest") : T("If the safety exit is hit"), h.style === "hold" ? T("Not used for HODL") : h.no_stop == null ? T("We can't see it") : hit == null ? T("No safety exit") : (hit > 0 ? "+" : "") + usd(hit), hit]];
};
const Figs = ({ rows }) => <div className="gk-figs">{rows.map(([n, v, tone]) => <div key={n}><span>{n}</span><b className={tone < 0 ? "bad" : tone > 0 ? "good" : ""}>{v}</b></div>)}</div>;

export function Detail({ h, x, label, exit, setExit, onAsk, onUndo, onGo, innerRef }) {
  const a = x.advice, s = x.standing, A = ACT(h.side)[a.act], w = REASON({ ...a, score: x.case.score }, h, label), shown = a.act === "hold" ? a.extra.exit : a.amount.exit || a.extra.exit, at = exit ?? shown, own = a.act === "hold" && exit != null && Math.abs(exit / shown - 1) > 1e-4;
  const days = a.facts.days_held, snoozes = h.style === "swing" ? [[3, T("3 days")], [7, T("7 days")]] : [[7, T("1 week")], [30, T("1 month")], [91, T("3 months")]];
  const moved = exit != null && Math.abs(exit / (shown || 1) - 1) > 1e-4, then = a.act === "part" && (a.amount.exit || moved) && h.no_stop != null ? `${onParts(h, { act: "part" }, at)}.` : a.act === "close" && a.amount.share > 0.999 ? T("That is about {v}.", { v: usd(a.amount.usd) }) : "";
  return (
    <section className="gk-drop" ref={innerRef} style={{ "--c": A[2] }} aria-label={h.name}>
      <div className="gk-top"><div><h3>{h.name}</h3>{a.reasons.length ? a.reasons.map((r) => <p key={r}><b>{w[r][0]}.</b> {w[r][1]}</p>) : <p>{T("Nothing to do.")}</p>}{(a.act !== "hold" || exit != null) && <p>{todo(a, h, a.act === "hold" ? exit : at)}. {then}</p>}</div><span className="gk-act"><Icon n={A[1]} size={16} tone={false} />{A[0]}</span></div>
      <div className="gk-grid"><div><Chart h={h} x={x} exit={at} onExit={s || h.no_stop == null || h.style === "hold" ? undefined : setExit} still={a.act === "close"} /><Figs rows={figures(h, x, at)} />
        <div className="gk-do"><Links h={h} name={h.name} onGo={onGo} />{s ? <Stands s={s} on={label} onUndo={onUndo} /> : <><span className="gk-snooze"><Icon n="bell-off" size={16} tone={false} /><span>{T("Snooze")}</span>{snoozes.map(([d, n]) => <button key={d} type="button" className="ghost bordered" onClick={() => onAsk("snooze", d)} title={T("George says nothing about it until then, unless something serious happens. Your safety exit stays where it is.")}>{n}</button>)}</span>
          {a.act !== "hold" && <button type="button" className="ghost bordered" onClick={() => onAsk("dismiss")}>{T("Dismiss")}</button>}{(a.act !== "hold" || own) && <button type="button" className="primary" onClick={() => onAsk("act")}>{T("Execute")}</button>}</>}</div></div>
        <CaseTable h={h} d={x} was={x.score_then ?? null} title={T("The case for keeping it")} /></div>
      <div className="gk-checks"><h4><Icon n="funnel" size={15} tone={false} /> {T("What the position funnels checked")}{days != null && <span className="ge-note">{(h.key || "").startsWith("Crypto|") ? T("Day {n}", { n: days }) : T("Trading day {n}", { n: days })}</span>}</h4>
        <div className="gk-cols">{a.funnels.filter((q) => q.key !== "warn").map((q) => { const K = ACT(h.side)[q.key]; return <div key={q.key} style={{ "--c": K[2] }}><b className="gk-ch">{K[0]}</b>{q.rows.length ? q.rows.map((r) => <div key={r.key} className={"gk-ck" + (r.state === "yes" ? " hit" : "")}>{r.state === "yes" ? <Icon n={K[1]} size={14} tone={false} /> : <i />}<span>{CHECK()[r.key]}<small>{r.state === "yes" ? (a.act === q.key ? T("Yes: this is why") : T("Yes")) : checkInfo(r.key, r, a, h)}</small></span></div>) : <p className="ge-note">{T("Not used for how you hold this")}</p>}</div>; })}
          <div style={{ "--c": "var(--warn)" }}><b className="gk-ch">{T("Warnings")}</b>{a.warnings.length ? a.warnings.map((r) => <div key={r} className="gk-ck hit"><Icon n="triangle-exclamation-point" size={14} tone={false} /><span>{w[r][0]}<small>{w[r][1]}</small></span></div>) : <p className="ge-note">{T("None")}</p>}{a.warnings.length > 0 && <p className="ge-note">{T("A warning is not a reason to sell on its own.")}</p>}</div></div></div>
    </section>);
}

// Going ahead: the same chart to drag, what will happen, and whether the member agrees with George
export function Confirm({ h, x, label, exit, setExit, onSave, onClose }) {
  const a = x.advice, own = a.act === "hold", act = own ? "raise" : a.act, w = REASON({ ...a, score: x.case.score }, h, label), to = exit ?? (a.amount || {}).exit ?? a.extra.exit, [agree, setAgree] = useState(null), [why, setWhy] = useState(""), [state, setState] = useState(""), rid = useRef(uuid()), up = h.side === "long" ? 1 : -1;
  const title = act !== "raise" ? (up < 0 ? (act === "part" || a.amount.share < 0.999 ? T("Close part of your {name} short", { name: h.name }) : T("Close your {name} short", { name: h.name })) : act === "part" || a.amount.share < 0.999 ? T("Sell part of your {name}", { name: h.name }) : T("Sell all your {name}", { name: h.name })) : a.extra.exit ? T("Move the safety exit on {name}", { name: h.name }) : T("Set a safety exit on {name}", { name: h.name });
  const keep = act === "raise" ? ifHit(h, x, to) : null;
  const lines = act === "raise" ? [onParts(h, a.amount || {}, to) || (a.extra.exit && !h.no_stop ? T("From {a} to {b}", { a: price(a.extra.exit, h), b: price(to, h) }) : T("At {p}", { p: price(to, h) })), keep != null && (keep >= 0 ? T("If it closes there, you keep about {v} of profit", { v: usd(keep) }) : T("If it closes there, you lose about {v}", { v: usd(-keep) }))]
    : [T("{n} at about {p}, so about {v}", { n: units(a.amount.units), p: price(h.price, h), v: usd(a.amount.usd) }), h.pnl != null && (a.amount.gain >= 0 ? T("A gain of about {v}", { v: usd(a.amount.gain) }) : T("A loss of about {v}", { v: usd(-a.amount.gain) })), act === "part" && (a.amount.exit || exit != null) && h.no_stop != null && onParts(h, { act: "part" }, to), act === "close" && (h.stops.length > 0) && T("Cancel its safety exit if {platform} doesn't do it by itself", { platform: label })];
  const go = async () => { setState("busy"); try { await onSave({ request_id: rid.current, agree, words: why.trim(), exit: act === "close" || (act === "part" && !a.amount.exit && exit == null) ? null : to }); onClose(); } catch (e) { setState(e && /further_away|past_price|nothing_to_do/.test(e.message) ? "changed" : "failed"); } };
  return <Modal label={title} wide busy={state === "busy"} onClose={onClose}><h2>{title}</h2><p className="gk-real"><span>{T("Real money")}</span> {T("on {platform}", { platform: label })}</p>
    <Chart h={h} x={x} exit={to} onExit={act === "close" || h.style === "hold" || h.no_stop == null ? undefined : setExit} still={act === "close"} /><ul>{lines.filter(Boolean).map((l) => <li key={l}>{l}</li>)}</ul>
    <p className="gk-hand"><Icon n="info" size={16} tone={false} /><span>{T("MarketNavi can't change your {platform} account yet, so please do this on {platform}. George ticks it off when {platform} shows it.", { platform: label })}</span></p>
    <div className="tk-sec tk-purpose"><h3><Icon n="notebook-pen" size={16} tone={false} /> {T("For your Journal")} <span className="m">{T("optional")}</span></h3>
      {!own && <><p className="tk-q">{T("George's reason:")} {w[a.reasons[0]][0]}. {T("Do you agree?")}</p><div className="gk-whys three" role="group" aria-label={T("Do you agree?")}>{[["yes", T("Yes")], ["partly", T("Partly")], ["no", T("No, my own reason")]].map(([k, n]) => <button key={k} type="button" aria-pressed={agree === k} className={agree === k ? "on" : ""} onClick={() => setAgree(agree === k ? null : k)}>{n}</button>)}</div></>}<Why id="gk-act-why" value={why} onChange={setWhy} /></div>
    {state === "failed" && <p className="ge-warn" role="alert">{T("That couldn't be saved. Please try again.")}</p>}{state === "changed" && <p className="ge-warn" role="alert">{T("The price or your position has changed since. Close this and look again.")}</p>}
    <div className="gk-btns"><button type="button" className="ghost bordered" disabled={state === "busy"} onClick={onClose}>{T("Back")}</button><button type="button" className="primary" disabled={state === "busy" || (act === "raise" && !moves(h.rows, h.side, to, (a.amount || {}).bare).length)} onClick={go}>{T("I'll do it on {platform}", { platform: label })}</button></div></Modal>;
}
export { Dismiss };
