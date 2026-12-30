// 🧭 George's new ideas (docs/design/whole_trade.md, "The ideas row"): what the provided breakout funnels let through at the last daily
// close (george_ideas.py), best score first, each with the plan the trade ticket makes (lib/ticket.js). Nothing is sent from here.
import React, { useEffect, useMemo, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { dayMonth, moment, usd as px } from "../../lib/format.js";
import { plan as makePlan } from "../../lib/ticket.js";
import { currentSettings, saveSettings } from "../../lib/account.js";
import { call } from "../../lib/service.js";
import { CaseView, Spark } from "./georgeCase.jsx";
import { CaseTable, Fold, Modal, STYLE_COLOR, uuid, usd } from "./georgeKit.jsx";
import { placeOf, rateOf, startOf } from "../../lib/george.js";
import { Links, Stands } from "./GeorgePosition.jsx";
import { PurposeBox, TicketChart, purposeOf, why as refusal } from "./TradeTicket.jsx";

const MOST = 6;
const NAME = () => ({ "Equity breakout": T("Equity breakout"), "Crypto breakout": T("Crypto breakout") });
export const ctxUrl = (key) => `/trade/context?${new URLSearchParams({ key, lang, fast: "1" })}`;
// The set-up an idea starts with, from George's settings: how much it may lose, where, and how it is bought and sold (lib/george.js)
export const choice = (x, ctx, use) => ({ side: "long", style: x.style, ...startOf(use.s, ctx.regime), deepest: null, prices: [], stop: null, tp1: null, per: use.n.per, risk: levelOf(use.n.per), smaller: false, trails: x.style !== "swing" || use.s.ladder.trail,
  half: x.style === "swing" && use.s.releases === "half" && !!use.near, notp: x.style === "swing" && !use.s.ladder.tp, capital: ctx.settings.capital || null, platform: placeOf(use.s, use.on, x.market, ctx.settings.platform) });
const LEVELS = { cautious: 0.5, balanced: 1, bold: 2 }, levelOf = (per) => (Object.entries(LEVELS).find(([, v]) => v === per) || ["custom"])[0];

// What the member already holds decides whether an idea is a buy, an add, or left out with its reason
export function held(x, holdings) {
  const mine = holdings.filter((h) => h.key === x.key);
  if (!mine.length) return null;
  const add = (k) => (mine.some((h) => h[k] == null) ? null : mine.reduce((a, h) => a + h[k], 0)), pnl = add("pnl");
  const out = mine.some((h) => h.side === "short") ? T("you hold it short") : pnl == null ? T("what you paid isn't known") : pnl < 0 ? T("you hold it at a loss") : mine[0].share >= 20 ? T("it is already 20% of your money") : null;
  return { value: add("value"), out };
}
// The provided Sets an idea has passed, by the names Canvas shows
const SETS = () => ({ "Outperforming its market": T("Outperforming its market"), "Fresh breakout": T("Fresh breakout"), "No earnings due": T("No earnings due"), "Volatility not in its top fifth": T("Volatility not in its top fifth") });

export const place = { all: false, x: 0, back: false, ch: {}, pos: { back: false } };                      // where the row was left, and the plans changed, for this visit: Back returns to them
// A row that appears again after a visit elsewhere returns to where it was
function land(el, seen, at) {
  if (!el || seen.current === el) return;
  seen.current = el; el.scrollLeft = at.x;
  if (!at.back) return;
  at.back = false; const bar = document.querySelector(".top");
  el.style.scrollMarginTop = `${bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0}px`;
  el.scrollIntoView({ block: el.offsetHeight > window.innerHeight * 0.8 ? "start" : "center" });
}
// An idea with its live price, its plan and where it would go. ch: the member's own changes to the plan
// use: George's settings in force {s, n: its numbers, near: a big release, on: the ticked platforms, B}
export function dress(x, was, ch, connections, use) {
  const more = { release: x.style === "swing" && use.s.releases === "pause" && use.near ? use.near : null };
  if (!(was && was.ok && was.price > 0)) return { ...x, ...more, ctx: was, rate: "high" };
  const own = [ch && ch.per, use.n.per].find((v) => v > 0 && levelOf(v) === "custom"), ctx = { ...was, risk_levels: { ...LEVELS, ...(own ? { custom: own } : {}) }, limits: { ...was.limits, total_risk: use.n.total, cluster_risk: use.n.total * use.B.crypto_of_total } };
  let start = choice(x, ctx, use);
  if (start.place === "fib" && !makePlan(ctx, start).ok) start = { ...start, place: "moves" };                  // no clear swing to measure from: a daily move apart instead
  return finish({ ...x, ...more, rate: rateOf((ctx.atr / ctx.price) * 100, x.market, use.B) }, ctx, start, ch, connections);                       // a plan the member edited keeps everything it had
}
function finish(x, ctx, start, ch, connections) {
  const use = ch || start, p = makePlan(ctx, use), pf = (ctx.platforms || []).find((q) => q.code === use.platform) || {};
  const conn = pf.connected ? pf.connection || (connections.find((c) => c.platform === pf.code) || {}).id : null;
  return { ...x, ctx, start, ch: use, plan: p, pf, conn, total: p.ok && !p.refused && !p.badStop && !p.badTp ? p.total || 0 : 0, loss: p.loss || 0, crypto: x.market === "crypto" };
}
const sameKind = (a, b) => ["orders", "place", "risk", "stop", "tp1"].every((k) => a[k] === b[k]) && !b.prices.length;

// Why this one can't go ahead now, or ""
export function whyNot(x, book) {
  const w = book.why[x.key], on = x.pf && x.pf.name;
  if (!x.ctx) return T("Working out the plan…");
  if (!x.ctx.ok || !(x.ctx.price > 0)) return T("We can't get a current price, so the ticket is off.");
  if (x.plan && x.plan.unknownHeld) return T("No plan: we don't know the value of what you already hold.");
  if (x.ch && !x.ch.platform) return x.market === "crypto" ? T("No platform is ticked for crypto in George's settings.") : T("No platform is ticked for equities in George's settings.");
  if (!x.pf || !x.pf.connected || !x.conn) return T("Connect a platform that trades this in the Trade Log first.");
  if (!(x.total > 0)) return x.plan && (x.plan.refused || x.plan.badStop || x.plan.badTp) ? T("A price in this plan can't work. Go back to George's plan.") : T("No plan: your money or your limits leave no room for it.");
  if (!w) return "";
  if (w.code === "cash") return T("We don't know your cash on {platform}.", { platform: on });
  if (w.code === "money") return T("Needs {n} more on {platform}.", { n: usd(w.need), platform: on });
  const m = book.most, n = (v) => `${v}%`;
  if (w.code === "risk") return book.full ? T("Your open trades already risk more than your {n} limit. Set or raise their safety exits first.", { n: n(m.total) }) : T("Over your {n} risk limit. Leave another idea out.", { n: n(m.total) });
  if (w.code === "crypto") return book.fullCrypto ? T("Your open crypto trades already risk more than your {n} limit. Set or raise their safety exits first.", { n: n(m.crypto) }) : T("Over your {n} crypto risk limit. Leave another idea out.", { n: n(m.crypto) });
  if (w.code === "release") return T("Paused around {name}, {when}.", { name: x.release.name, when: moment(x.release.at) });
  if (w.code === "brake") return T("Paused: you're down {n}% this month, past your {m} limit.", { n: Math.abs(m.month).toFixed(1), m: n(m.brake) });
  if (w.code === "open") return T("Over your limit of open ideas at once: {n}.", { n: m.open });
  if (w.code === "unread") return T("What you decided or made this month can't be read just now, so George can't check your limits.");
  if (w.code === "reading") return T("Still checking the risk of what you hold.");
  if (w.code === "day") return m.day === 1 ? T("Over your 1 new idea a day.") : T("Over your {n} new ideas a day.", { n: m.day });
  if (w.code === "market") return x.market === "crypto" ? T("Over your {n} limit for crypto.", { n: n(m.market) }) : T("Over your {n} limit for equities.", { n: n(m.market) });
  if (w.code === "med") return T("Over your {n} limit for medium-risk ideas.", { n: n(m.med) });
  if (w.code === "high") return m.high === 0 ? T("High risk: your risk appetite takes none.") : T("Over your {n} limit for high-risk ideas.", { n: n(m.high) });
  if (w.code === "style") return x.style === "long" ? T("Long-term is full: up to {n} of your trading money.", { n: n(m.long) }) : T("Swing is full: up to {n} of your trading money.", { n: n(m.swing) });
  if (w.code === "spare") return T("It would leave less than the {n} cash your styles keep.", { n: n(m.cash) });
  if (w.first.length && w.short) return T("First close {list}: {v} free now.", { list: w.first.join(` ${w.any ? T("or") : T("and")} `), v: usd(w.free) });
  return w.first.length ? (w.any ? T("First sell {list}: {v} free now.", { list: w.first.join(` ${T("or")} `), v: usd(w.free) }) : T("First sell {list}: {v} free now.", { list: w.first.join(` ${T("and")} `), v: usd(w.free) })) : T("Only {v} free on {platform} now.", { v: usd(w.free), platform: on });
}

function Idea({ x, day, no, on, open, pop, onOpen, onAsk, onUndo, again }) {
  const p = x.plan, ready = x.total > 0, h = { id: "idea" + x.key, name: x.name, side: "long", key: x.key, symbol: x.symbol }, s = x.standing, mine = x.mine;
  return (
    <article className={"ge-card gi-card gk-card" + (open ? " open" : "") + (s ? " past" : "")} data-key={x.key} style={{ "--c": STYLE_COLOR[x.style] }} aria-label={x.name} onClick={(e) => !e.target.closest("button,a") && onOpen()}>
      <header><h3>{x.name}</h3><span className="gi-act"><i />{x.style === "long" ? (mine ? T("Add, long-term") : T("Buy, long-term")) : mine ? T("Add, swing") : T("Buy, swing")}</span><p>{NAME()[x.funnel]}{x.pf && x.pf.name ? ` · ${x.pf.name}` : ""}</p></header>
      <p className="ge-val"><b>{s && s.what === "acted" && s.usd ? usd(s.usd) : ready ? usd(x.total) : "–"}</b></p>
      <p className="ge-share">{ready ? T("You'd lose about {n} if the safety exit is hit.", { n: usd(s && s.what === "acted" && s.loss ? s.loss : p.loss) }) : ""}</p>
      <Spark d={x.pictures && x.pictures.three_months} days={x.pictures && x.pictures.three_months_days} name={x.name} />
      <div className="gi-why">
        <ul className="gi-sets" aria-label={T("Passed every Set at the close of {day}", { day: dayMonth(day) })}>{(x.stages || []).map((n) => <li key={n}><Icon n="check" size={13} tone={false} />{SETS()[n] || n}</li>)}</ul>
        {mine && <p><b>{mine.value == null ? T("You already hold this.") : T("You already hold {v}.", { v: usd(mine.value) })}</b> {T("This adds to it.")}</p>}
        {ready && p.capped && <p>{T("Cut to stay within 20% of your money in one asset.")}</p>}
      </div>
      <div className="ge-mid"><CaseView h={h} d={{ case: x.case, pictures: x.pictures, market: x.market_name, at: x.at }} pop={pop} quiet /></div>
      <footer className="gk-foot"><p className={s || (x.ctx && no) ? (s ? "" : "ge-warn") : "ge-note"}>{s ? (s.done ? <span className="gk-ok"><Icon n="circle-check" size={16} tone={false} />{T("Done: {platform} shows it", { platform: x.pf ? x.pf.name : "" })}</span> : <Stands s={s} on={x.pf ? x.pf.name : ""} onUndo={onUndo} />) : no || (on ? T("Counted in the money flow") : T("Not counted in the money flow"))}{!s && x.ctx && !x.ctx.ok && <> <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></>}</p>
        <div><Links h={h} name={x.name} onGo={() => { place.back = x.key; }} /><button type="button" className="gk-ib" aria-expanded={open} onClick={onOpen} aria-label={open ? T("Close {name}", { name: x.name }) : T("See the plan: {name}", { name: x.name })} title={T("See the plan and the case")}><Icon n={open ? "chevron-up" : "chevron-down"} size={18} tone={false} /></button>
          {!s && <><button type="button" className="gk-ib" onClick={() => onAsk("dismiss")} aria-label={T("Dismiss {name}", { name: x.name })} title={T("Dismiss, and say why")}><Icon n="x" size={18} tone={false} /></button><button type="button" className="primary gk-go" disabled={!!no} onClick={() => onAsk("buy")}>{T("Execute")}</button></>}</div></footer>
    </article>);
}

const Pick = ({ label, value, options, onPick }) => <div className="gk-pick"><span>{label}</span><div className="seg" role="group" aria-label={label}>{options.map(([k, n]) => <button key={k} type="button" className={value === k ? "on" : ""} aria-pressed={value === k} onClick={() => onPick(k)}>{n}</button>)}</div></div>;
function Ladder({ x, set, still, lite }) {
  const p = x.plan, ch = x.ch, pick = (k, extra = {}) => (v) => set({ ...ch, [k]: v, prices: [], stop: null, ...extra });
  return <><TicketChart ctx={x.ctx} p={p} onMove={still ? undefined : (k, i, v) => set(k === "order" ? { ...ch, prices: Object.assign(p.rows.map((r) => r.price), { [i]: v }) } : { ...ch, [k]: v })} />
    {!lite && !still && <div className="gk-picks"><Pick label={T("Place the orders")} value={ch.place} onPick={(v) => set({ ...ch, place: v, orders: v === "single" ? 1 : Math.max(2, ch.orders === 1 ? 3 : ch.orders), prices: [], stop: null })} options={[["single", T("One price")], ["moves", x.style === "long" ? T("Weekly move") : T("Daily move")], ["fib", T("Fibonacci")]]} />
      {ch.place !== "single" && <Pick label={T("Orders")} value={ch.orders} onPick={pick("orders")} options={[2, 3, 4, 5].map((n) => [n, String(n)])} />}<Pick label={T("Risk")} value={ch.risk} onPick={(v) => set({ ...ch, risk: v, per: x.ctx.risk_levels[v] })} options={Object.entries(x.ctx.risk_levels || {}).map(([k, v]) => [k, `${v}%`])} /></div>}
    {!lite && !still && ch.place !== "single" && <p className="ge-note">{T("A strong breakout may never come back to these orders.")}</p>}{!lite && ch.half && <p className="ge-note">{T("Half size: this plan was made close to a big release.")}</p>}
    <div className="gk-figs"><div><span>{T("Total if all fill")}</span><b>{usd(p.total)}</b></div><div><span>{T("Average price")}</span><b>{px(p.avg)}</b></div><div><span>{T("If the safety exit is hit")}</span><b className="bad">{p.loss == null ? "–" : usd(-p.loss)}</b></div><div><span>{T("Take profit")}</span><b>{ch.notp && !p.tp1 && x.style === "swing" ? T("None, as in George's settings") : p.tp1 ? T("A third at {p}", { p: px(p.tp1) }) : T("None: you move the safety exit up as the price rises")}</b></div></div></>;
}

export function IdeaDetail({ x, M, no, on, blocked, total, set, onFlip, onAsk, onUndo, innerRef }) {
  const s = x.standing, block = M[x.market], f = (block.funnels || []).find((q) => q.name === x.funnel) || { stages: [] }, steps = f.stages.length ? [[x.market === "equity" ? T("Equities checked") : T("Coins checked"), f.stages[0].checked], ...f.stages.map((q) => [SETS()[q.set] || SETS()[q.label] || q.label, q.passed])] : [], most = Math.max(1, ...steps.map((q) => q[1]));
  const ready = x.plan && x.plan.ok, edited = x.start && !sameKind(x.start, x.ch), h = { id: "ideadetail" + x.key, name: x.name, side: "long", key: x.key, symbol: x.symbol };
  return (
    <section className="gk-drop" ref={innerRef} style={{ "--c": STYLE_COLOR[x.style] }} aria-label={x.name}>
      <div className="gk-top"><div><h3>{x.name}</h3><p>{x.mine && x.mine.value != null && x.total > 0 ? T("You already hold {v}. With this you would hold {t}, {n}% of your money. Your limit is 20%.", { v: usd(x.mine.value), t: usd(x.mine.value + x.total), n: Math.round(((x.mine.value + x.total) / total) * 100) }) : T("It closed at a new high (55 days or longer) at one of the last 3 closes.")} {ready && !s ? T("This is George's plan: drag any level to change it.") : ""}</p>{ready && <p className="ge-note">{T("Worked out at the price of {when}. A sudden drop could cost more than the plan says.", { when: moment(x.ctx.price_at) })}</p>}
        {x.market === "equity" && <p>{T("No earnings due covers the next 10 days only. A long-term trade will run through later reports.")}</p>}</div>
        <label className="gk-count"><input type="checkbox" checked={!!on} disabled={!!s || blocked || !(x.total > 0)} onChange={onFlip} /> {T("Count it in the money flow")}</label></div>
      <div className="gk-grid"><div>{ready ? <Ladder x={x} set={set} still={!!s} /> : <p className="ge-note">{no}</p>}
        <div className="gk-do"><Links h={h} name={x.name} onGo={() => { place.back = x.key; }} />{s ? (s.done ? null : <Stands s={s} on={x.pf ? x.pf.name : ""} onUndo={onUndo} />) : <>{no && ready && <span className="ge-warn gk-no">{no}</span>}{edited && <button type="button" className="ghost bordered" onClick={() => set(null)}>{T("Back to George's plan")}</button>}
          {ready && <button type="button" className="ghost bordered" onClick={() => onAsk("ticket")}>{T("Full ticket")}</button>}<button type="button" className="ghost bordered" onClick={() => onAsk("dismiss")}>{T("Dismiss")}</button><button type="button" className="primary" disabled={!!no} onClick={() => onAsk("buy")}>{x.total > 0 ? T("Execute: buy {v}", { v: usd(x.total) }) : T("Execute")}</button></>}</div></div>
        <CaseTable h={h} d={{ case: x.case, pictures: x.pictures, market: x.market_name, at: x.at }} idea title={T("The case for buying it")} /></div>
      {steps.length > 0 && <div className="gk-checks"><h4><Icon n="funnel" size={15} tone={false} /> {T("How it got here: {funnel}", { funnel: NAME()[x.funnel] })}</h4><div className="gk-path">{steps.map(([n, v]) => <div key={n}><b>{v}</b><span>{n}</span><i style={{ width: Math.max(3, (v / most) * 100) + "%" }} /></div>)}</div></div>}
    </section>);
}

// The confirmation: the ticket's own draggable chart, the sums, and the Journal's questions. Real orders can't be sent yet, so it saves the plan
export function Buy({ x, no, set, onDone, onClose }) {
  const [v, setV] = useState({}), [state, setState] = useState(""), rid = useRef(uuid()), saved = useRef(null), p = x.plan, on = x.pf.name, title = x.mine ? T("Add to {name}", { name: x.name }) : T("Buy {name}", { name: x.name });
  const go = async () => {
    setState("busy");
    try {
      const sig = JSON.stringify([p.rows.map((r) => [r.price, r.amount, r.stop]), p.tp1, v]);
      if (!saved.current || saved.current.sig !== sig) {
        const got = await call("/trade/plan/save", { method: "POST", body: { key: x.key, side: "long", platform: x.pf.code, connection_id: x.conn, orders: p.rows.map((r) => ({ price: r.price, amount: Math.round(r.amount * 100) / 100, stop: r.stop, target: p.tp1 || null })),
          note: { mode: "flotilla", style: p.style, risk: p.riskPct, place: x.ch.place, market: x.ch.market, smaller: false, half: !!x.ch.half, rate: x.rate, exits: { tp: !x.ch.notp, trail: x.ch.trails !== false }, regime: x.ctx.regime, readings: x.ctx.readings, events: (p.events || []).map((e) => e.name), total: p.total, loss: p.loss, avg: p.avg, tp1: p.tp1, rr: p.rr, break_even: p.breakEven, stop_why: p.why, atr: p.atr,
            george: { score: x.case.score, answers: Object.fromEntries(Object.entries(x.case.questions).map(([q, r]) => [q, r.answer])), funnel: x.funnel }, purpose: purposeOf(v, x.ctx, p) } } });
        saved.current = { sig, id: got.plan_id };
      }
      await onDone({ request_id: rid.current, plan_id: saved.current.id, connection_id: x.conn, words: ((v && v.why) || "").trim() }); onClose();
    } catch (e) { setState(/two_step/.test(String(e && e.message)) ? refusal(e) : T("That couldn't be saved. Please try again.")); }
  };
  return <Modal label={title} wide busy={state === "busy"} onClose={onClose}><h2>{title}</h2><p className="gk-real"><span>{T("Real money")}</span> {T("on {platform}", { platform: on })}</p>
    <Ladder x={x} set={set} lite /><p className="ge-note">{p.rows.length > 1 ? T("The same safety exit is on every order. A price gap can make the loss bigger.") : T("A price gap can make the loss bigger.")}</p>
    <p className="gk-hand"><Icon n="info" size={16} tone={false} /><span>{T("MarketNavi can't send orders to your real {platform} account yet. Save the plan, then place it on {platform}. George ticks it off when {platform} shows it.", { platform: on })}</span></p>
    <PurposeBox ctx={x.ctx} side="long" style={x.style} value={v} onChange={setV} />
    {no && <p className="ge-warn">{no}</p>}{state && state !== "busy" && <p className="ge-warn" role="alert">{state}</p>}
    <div className="gk-btns"><button type="button" className="ghost bordered" disabled={state === "busy"} onClick={onClose}>{T("Back")}</button><button type="button" className="primary" disabled={!!no || state === "busy"} onClick={go}>{T("Save the plan: buy {v}", { v: usd(x.total) })}</button></div></Modal>;
}

// d: /george/ideas, list: every idea dressed, book: what fits
export default function Ideas({ d, again, list: every, book, total, pop, set, onFlip, onAsk, onUndo, againCtx, target }) {
  const [only, pick] = useState(["equity", "crypto"].includes(currentSettings().george_ideas) ? currentSettings().george_ideas : null), [all, setAll] = useState(place.all), [open, setOpen] = useState(null), row = useRef(null), drop = useRef(null);
  const setOnly = (k) => { pick(k); showAll(false); saveSettings({ george_ideas: k || "all" }).catch(() => {}); }, showAll = (v) => { place.all = v; setAll(v); };
  useEffect(() => { if (target) { pick(null); showAll(true); setOpen(target.key); } }, [target]);
  useEffect(() => { if (open && drop.current) drop.current.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); }, [open]);
  const n = (b, k) => (b.counts || {})[k], M = d && !d.error ? d.markets : null, blocks = M ? [M.equity, M.crypto] : [];
  const show = every.filter((x) => !(x.mine && x.mine.out && !(x.standing && x.standing.what === "acted"))), out = every.filter((x) => !show.includes(x)), list = show.filter((x) => !only || x.market === only);
  const scored = blocks.flatMap((b) => b.ideas), low = scored.filter((x) => x.case && x.case.score != null && x.case.score < d.min_score).length, none = scored.filter((x) => !x.case || x.case.score == null).length, blank = blocks.reduce((a, b) => a + (n(b, "unknown") || 0), 0);
  const late = (b) => { const eq = b.market === "equity"; if (b.status === "never") return eq ? T("George hasn't looked at equities yet.") : T("George hasn't looked at coins yet."); if (!b.late) return null;
    return eq ? T("These equity ideas are from the close on {day}. The next close hasn't been read yet.", { day: dayMonth(b.day) }) : T("These coin ideas are from the close on {day}. The next close hasn't been read yet.", { day: dayMonth(b.day) }); };
  const counted = show.filter((x) => book.on[x.key]).length, io = list.find((x) => x.key === open);
  const word = (x) => (x.standing ? (x.standing.done ? T("Done") : x.standing.what === "acted" ? T("Plan saved") : T("Dismissed")) : !x.ctx ? "…" : book.on[x.key] ? (book.why[x.key] ? T("Needs a sale first") : T("Counted")) : T("Not counted"));
  const mini = show.slice(0, 8).map((x) => <button type="button" key={x.key} className={"gi-mini tap" + (x.standing ? " past" : "")} onClick={() => onAsk(x, "show")}><span><b>{x.name}</b><small>{word(x)}</small></span><span className="gk-mv"><b>{x.total > 0 ? usd(x.total) : "–"}</b><small>{x.mine ? T("to add") : T("to buy")}</small></span><Spark d={x.pictures && x.pictures.three_months} days={90} name={x.name + "m"} bare /><strong>+{x.case.score}</strong></button>);
  const mount = (el) => land(el, row, place);
  return (
    <Fold name="ideas" icon="lightbulb" title={T("New ideas")} first force={target} note={!M ? "" : `${show.length === 1 ? T("1 from the funnels") : T("{n} from the funnels", { n: show.length })}${show.length ? `, ${T("{n} counted in the money flow", { n: counted })}` : ""}`} summary={mini.length > 0 && <div className="gi-sum">{mini}</div>}>
      {d === null ? <p className="ge-wait" role="status">{T("Loading…")}</p> : !M ? <p className="ge-warn">{T("The new ideas couldn't be read just now.")} <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></p> : <>
        {blocks.some((b) => b.status !== "never") && <div className="gi-pipe"><button type="button" className={"gi-pool" + (only ? "" : " on")} aria-pressed={!only} onClick={() => setOnly(null)}><b>{(n(M.equity, "pool") || 0) + (n(M.crypto, "pool") || 0)}</b><span>{T("equities and coins checked")}<small>{T("{a} equities, {b} coins", { a: n(M.equity, "pool") || 0, b: n(M.crypto, "pool") || 0 })}</small></span></button><Icon n="chevron-right" size={20} className="gi-arr" />
          {blocks.map((b) => <button key={b.market} type="button" style={{ "--c": STYLE_COLOR[b.market === "equity" ? "long" : "swing"] }} className={only === b.market ? "on" : ""} aria-pressed={only === b.market} onClick={() => setOnly(only === b.market ? null : b.market)}><b>{show.filter((x) => x.market === b.market).length}</b><span>{b.market === "equity" ? T("Equity breakout") : T("Crypto breakout")}<small>{b.day ? T("close of {day}", { day: dayMonth(b.day) }) : T("not run yet")}</small></span><Icon n="funnel" size={18} tone={false} /></button>)}</div>}
        {blocks.map((b) => late(b)).filter(Boolean).map((t) => <p key={t} className="ge-warn gi-line">{t}</p>)}
        {list.length > 0 && <p className="ge-note gi-line">{T("Fresh breakout means a new high at one of the last 3 closes. The price may have fallen back or run on since, so check the chart first. An idea leaving this list is not a reason to sell.")}</p>}
        {list.length ? <div className="gi-row" ref={mount} onScroll={(e) => { place.x = e.currentTarget.scrollLeft; }}>{list.slice(0, all ? 99 : MOST).map((x) => <Idea key={x.key} x={x} day={M[x.market].day} no={whyNot(x, book)} on={book.on[x.key]} open={open === x.key} pop={pop} onOpen={() => setOpen(open === x.key ? null : x.key)} onAsk={(w) => onAsk(x, w)} onUndo={onUndo} again={() => againCtx(x.key)} />)}</div>
          : blocks.every((b) => b.status !== "never" && !b.late) && <p className="sub">{T("No new ideas. George checked {a} equities and {b} coins at the last close.", { a: n(M.equity, "pool") || 0, b: n(M.crypto, "pool") || 0 })}</p>}
        {list.length > MOST && !all && <button type="button" className="ghost bordered gi-all" onClick={() => showAll(true)}>{T("Show all {n}", { n: list.length })}</button>}
        {io && <IdeaDetail key={io.key} innerRef={drop} x={io} M={M} no={whyNot(io, book)} on={book.on[io.key]} blocked={book.blocked[io.key]} total={total} set={(c) => set(io.key, c)} onFlip={() => onFlip(io.key, !book.on[io.key])} onAsk={(w) => onAsk(io, w)} onUndo={onUndo} />}
        <p className="ge-note gi-line">{[low > 0 && (low === 1 ? T("1 more breakout scored too low.") : T("{n} more breakouts scored too low.", { n: low })), none > 0 && (none === 1 ? T("1 couldn't be scored.") : T("{n} couldn't be scored.", { n: none })), blank > 0 && T("{n} checks had no answer, so an idea could be missing.", { n: blank }), out.length > 0 && T("Not shown: {list}.", { list: out.map((x) => `${x.name} (${x.mine.out})`).join(", ") }), show.length > 0 && T("Many breakouts fail, and Fresh breakout is marked Tested, no edge found. Each plan aims to lose no more than {n}% of your money at its safety exit; a sudden drop could cost more. Nothing is sent from here.", { n: book.most.per })].filter(Boolean).join(" ")}</p>
      </>}
    </Fold>);
}
