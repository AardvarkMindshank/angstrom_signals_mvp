// 🧭 George's new ideas (30 Dec 2026; docs/design/whole_trade.md, "The ideas row"): what the provided breakout funnels let through at the last
// daily close (george_ideas.py), best score first, each with the plan the trade ticket would make. Nothing is sent from here:
// the button opens the ticket filled in the same way.
import React, { useMemo, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { dayMonth, moment, usd as px } from "../../lib/format.js";
import { plan as makePlan } from "../../lib/ticket.js";
import { currentSettings, saveSettings } from "../../lib/account.js";
import { CaseView, Fold, Spark, usd, useCall, useSeen } from "./George.jsx";

const MOST = 6;
const NAME = () => ({ "Equity breakout": T("Equity breakout"), "Crypto breakout": T("Crypto breakout") });
export const STYLE_COLOR = { long: "var(--t-teal)", swing: "var(--t-blue)" };
// The set-up a breakout uses (head-trader, 30 Dec 2026): one order at the price now, half a percent at risk
export const choice = (x, ctx) => ({ side: "long", style: x.style, market: "trending", orders: 1, place: "single", deepest: null, prices: [], stop: null, tp1: null, risk: "cautious", smaller: x.style === "swing",
  capital: ctx.settings.capital || null, platform: ctx.settings.platform || ((ctx.platforms || []).find((p) => p.connected) || (ctx.platforms || [])[0] || {}).code });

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

function Idea({ x, day, mine, pop }) {
  const [ref, seen] = useSeen(), [ctx, again] = useCall(`/trade/context?${new URLSearchParams({ key: x.key, lang, fast: "1" })}`, seen);
  const ok = ctx && ctx.ok && ctx.price > 0, ch = ok ? choice(x, ctx) : null, p = useMemo(() => (ok ? makePlan(ctx, ch) : null), [ctx]);
  const pf = ok && (ctx.platforms || []).find((q) => q.code === ch.platform);
  const ready = p && p.ok && p.total > 0, open = () => { place.back = true; try { sessionStorage.setItem(`mn_ticket_${x.key}`, JSON.stringify({ at: Date.now(), side: "long", style: x.style, market: "trending", place: "single", risk: "cautious", smaller: x.style === "swing", platform: ch.platform, idea: true })); } catch (e) { /* private window: the ticket opens with its own choices */ } window.location.hash = `trade/ticket/${encodeURIComponent(x.key)}/new`; };
  const h = { id: "idea" + x.key, name: x.name, side: "long" };
  return (
    <article ref={ref} className="ge-card gi-card" style={{ "--c": STYLE_COLOR[x.style] }} aria-label={x.name}>
      <header><h3>{x.name}</h3><span className="gi-act"><i />{x.style === "long" ? (mine ? T("Add, long-term") : T("Buy, long-term")) : mine ? T("Add, swing") : T("Buy, swing")}</span><p>{NAME()[x.funnel]}{pf ? ` · ${pf.name}` : ""}</p></header>
      <p className="ge-val"><b>{ready ? usd(p.total) : "–"}</b><small>{ready ? T("at about {p}, price of {when}", { p: px(p.avg), when: moment(ctx.price_at) }) : ""}</small></p>
      <p className="ge-share">{!seen || ctx === null ? T("Working out the plan…") : !ok ? T("We can't get a current price, so the ticket is off.") : ready ? T("Safety exit {p}. If it is hit, you lose about {n}; a sudden drop could cost more.", { p: px(p.realStop), n: usd(p.loss) }) : p && p.unknownHeld ? T("No plan: we don't know the value of what you already hold.") : T("No plan: your money or your limits leave no room for it.")}</p>
      <Spark d={x.pictures && x.pictures.three_months} days={x.pictures && x.pictures.three_months_days} name={x.name} />
      <div className="gi-why">
        <ul className="gi-sets" aria-label={T("Passed every Set at the close of {day}", { day: dayMonth(day) })}>{(x.stages || []).map((n) => <li key={n}><Icon n="check" size={13} tone={false} />{SETS()[n] || n}</li>)}</ul>
        {x.market === "equity" && <p>{T("No earnings due covers the next 10 days only. A long-term trade will run through later reports.")}</p>}
        {mine && <p><b>{mine.value == null ? T("You already hold this.") : T("You already hold {v}.", { v: usd(mine.value) })}</b> {T("This adds to it.")}</p>}
        {ready && p.capped && <p>{T("Cut to stay within 20% of your money in one asset.")}</p>}
        {p && p.ok && p.overLimit && <p className="ge-warn">{p.overCrypto ? T("With this trade, your open crypto trades would risk more than your {n}% limit.", { n: p.limits.cluster_risk }) : T("With this trade, your open trades would risk more than your {n}% limit.", { n: p.limits.total_risk })}</p>}
        {p && p.ok && p.needsMore > 0 && <p className="ge-warn">{T("Needs {n} more on {platform}.", { n: usd(p.needsMore), platform: pf ? pf.name : "" })}</p>}
      </div>
      <div className="ge-mid"><CaseView h={h} d={{ case: x.case, pictures: x.pictures, market: x.market_name, at: x.at }} pop={pop} /></div>
      <footer className="gi-foot"><a href={`#asset/${encodeURIComponent(x.key)}`} aria-label={T("Research {name}", { name: x.name })} title={T("Research {name}", { name: x.name })}><Icon n="chart-line" size={18} tone={false} /></a><a href={`#ripples/${encodeURIComponent(x.symbol)}`} aria-label={T("{name} in the news", { name: x.name })} title={T("{name} in the news", { name: x.name })}><Icon n="newspaper" size={18} tone={false} /></a>
        {ctx && !ok ? <button type="button" className="ghost bordered" onClick={again}>{T("Try again")}</button> : <button type="button" className="primary" disabled={!ready} title={T("Opens the trade ticket with this plan filled in. Nothing is sent.")} onClick={open}>{T("Open the ticket")}</button>}</footer>
    </article>);
}

const place = { all: false, x: 0, back: false };                            // where the row was left, for this visit: Back returns to it
export default function Ideas({ holdings, pop }) {
  const [d, again] = useCall("/george/ideas", true), [only, pick] = useState(["equity", "crypto"].includes(currentSettings().george_ideas) ? currentSettings().george_ideas : null), [all, setAll] = useState(place.all), row = useRef(null);
  const setOnly = (k) => { pick(k); showAll(false); saveSettings({ george_ideas: k || "all" }).catch(() => {}); }, showAll = (v) => { place.all = v; setAll(v); };
  const n = (b, k) => (b.counts || {})[k];
  const M = d && !d.error ? d.markets : null, blocks = M ? [M.equity, M.crypto] : [];
  const good = blocks.flatMap((b) => b.ideas.filter((x) => x.case && x.case.score != null && x.case.score >= d.min_score)).map((x) => ({ ...x, mine: held(x, holdings) }));
  const show = good.filter((x) => !(x.mine && x.mine.out)).sort((a, b) => b.case.score - a.case.score), out = good.filter((x) => x.mine && x.mine.out);
  const low = blocks.reduce((a, b) => a + b.ideas.filter((x) => x.case && x.case.score != null).length, 0) - good.length, list = show.filter((x) => !only || x.market === only), none = blocks.flatMap((b) => b.ideas).filter((x) => !x.case || x.case.score == null).length, blank = blocks.reduce((a, b) => a + (n(b, "unknown") || 0), 0);
  const late = (b) => { const eq = b.market === "equity"; if (b.status === "never") return eq ? T("George hasn't looked at equities yet.") : T("George hasn't looked at coins yet."); if (!b.late) return null;
    return eq ? T("These equity ideas are from the close on {day}. The next close hasn't been read yet.", { day: dayMonth(b.day) }) : T("These coin ideas are from the close on {day}. The next close hasn't been read yet.", { day: dayMonth(b.day) }); };
  const mini = show.slice(0, 4).map((x) => <span key={x.key} className="gi-mini"><span><b>{x.name}</b><small>{NAME()[x.funnel]}</small></span><Spark d={x.pictures && x.pictures.three_months} days={90} name={x.name + "m"} bare /><strong>+{x.case.score}</strong></span>);
  return (
    <Fold name="ideas" icon="lightbulb" title={T("New ideas")} first note={!M ? "" : show.length === 1 ? T("1 from the funnels") : T("{n} from the funnels", { n: show.length })} summary={mini.length > 0 && <div className="gi-sum">{mini}</div>}>
      {d === null ? <p className="ge-wait" role="status">{T("Loading…")}</p> : !M ? <p className="ge-warn">{T("The new ideas couldn't be read just now.")} <button type="button" className="linkish ge-again" onClick={again}>{T("Try again")}</button></p> : <>
        {blocks.some((b) => b.status !== "never") && <div className="gi-pipe"><button type="button" className={"gi-pool" + (only ? "" : " on")} aria-pressed={!only} onClick={() => setOnly(null)}><b>{(n(M.equity, "pool") || 0) + (n(M.crypto, "pool") || 0)}</b><span>{T("equities and coins checked")}<small>{T("{a} equities, {b} coins", { a: n(M.equity, "pool") || 0, b: n(M.crypto, "pool") || 0 })}</small></span></button><Icon n="chevron-right" size={20} className="gi-arr" />
          {blocks.map((b) => <button key={b.market} type="button" style={{ "--c": STYLE_COLOR[b.market === "equity" ? "long" : "swing"] }} className={only === b.market ? "on" : ""} aria-pressed={only === b.market} onClick={() => setOnly(only === b.market ? null : b.market)}><b>{show.filter((x) => x.market === b.market).length}</b><span>{b.market === "equity" ? T("Equity breakout") : T("Crypto breakout")}<small>{b.day ? T("close of {day}", { day: dayMonth(b.day) }) : T("not run yet")}</small></span></button>)}</div>}
        {blocks.map((b) => late(b)).filter(Boolean).map((t) => <p key={t} className="ge-warn gi-line">{t}</p>)}
        {list.length > 0 && <p className="ge-note gi-line">{T("Fresh breakout means a new high at one of the last 3 closes. The price may have fallen back or run on since, so check the chart first. An idea leaving this list is not a reason to sell.")}</p>}
        {list.length ? <div className="gi-row" ref={(el) => { if (el && row.current !== el) { row.current = el; el.scrollLeft = place.x; if (place.back) { place.back = false; const bar = document.querySelector(".top"); el.style.scrollMarginTop = `${bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0}px`; el.scrollIntoView({ block: el.offsetHeight > window.innerHeight * 0.8 ? "start" : "center" }); } } }} onScroll={(e) => { place.x = e.currentTarget.scrollLeft; }}>{list.slice(0, all ? 99 : MOST).map((x) => <Idea key={x.key} x={x} day={M[x.market].day} mine={x.mine} pop={pop} />)}</div>
          : blocks.every((b) => b.status !== "never" && !b.late) && <p className="sub">{T("No new ideas. George checked {a} equities and {b} coins at the last close.", { a: n(M.equity, "pool") || 0, b: n(M.crypto, "pool") || 0 })}</p>}
        {list.length > MOST && !all && <button type="button" className="ghost bordered gi-all" onClick={() => showAll(true)}>{T("Show all {n}", { n: list.length })}</button>}
        <p className="ge-note gi-line">{[low > 0 && (low === 1 ? T("1 more breakout scored too low.") : T("{n} more breakouts scored too low.", { n: low })), none > 0 && (none === 1 ? T("1 couldn't be scored.") : T("{n} couldn't be scored.", { n: none })), blank > 0 && T("{n} checks had no answer, so an idea could be missing.", { n: blank }), out.length > 0 && T("Not shown: {list}.", { list: out.map((x) => `${x.name} (${x.mine.out})`).join(", ") }), show.length > 0 && T("Many breakouts fail, and Fresh breakout is marked Tested, no edge found. Each plan aims to lose no more than half a percent of your money at its safety exit; a sudden drop could cost more. Nothing is sent from here.")].filter(Boolean).join(" ")}</p>
      </>}
    </Fold>);
}
