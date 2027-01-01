import { supabase } from "../../lib/supabase.js";
import { ticketPlans, tripPlanKey, steps, summary } from "../../lib/planCheck.js";
import React, { useEffect, useMemo, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { trades } from "../../lib/api.js";
import { pct } from "../../lib/format.js";
import { journalDays, openPositions, readingsAt, dayIn } from "../../lib/journal.js";
import { plans as loadPlans, planKey, heldDays, ranPast } from "../../lib/plans.js";
import { marketState } from "./Trades.jsx";
import { names as platformNames } from "./Connections.jsx";
import { Face, MOODS } from "../journal/parts.jsx";
import { PURPOSE, PurposeIcon, PlanSheet } from "../journal/Purpose.jsx";
import { useFold } from "../../components/Fold.jsx";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";
import { extra } from "../../lib/store.js";

// 📒 Trade log › Trades (29 Nov 2026, approved mock-up D): every trade with its purpose, how long it was held against
// its plan, the market when it was opened, its result and the mood that day. Open trades first, then the closed ones
// (50 at a time). Chips: All, Ran past plan, No purpose. A row opens the trade's own page; "Add a purpose" opens the
// "What's it for?" sheet.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const shortDay = (iso, zone) => { try { return new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", timeZone: zone }).format(new Date(iso)); } catch (e) { return ""; } };
export const MK = () => ({ up: [T("Trending up"), "arrow-up-right", "up"], mixed: [T("Down, unconfirmed"), "arrow-down-right", "mixed"],
  side: [T("Ranging"), "arrow-right", "side"], down: [T("Trending down"), "arrow-down-right", "down"] });
// A reading as one of the four market states the Journal uses.
export function stateOf(r) {
  if (!r) return null;
  if (r.regime === "trending_mixed") return "mixed";
  const s = marketState(r);
  return s === "side" ? "side" : s;
}
export const tripRef = (t) => (t.demo ? "d" : "") + (t.live ? "p" : "t") + t.id;     // "d…": the eToro demo's

export default function TradesD({ scope, whose, since, hideRewards, zone, conns, onSummary }) {
  const slide = useFold();
  const [open, setOpen] = useState(null);
  const [closed, setClosed] = useState([]);
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [plans, setPlans] = useState({});
  const [tps, setTps] = useState({});                   // 🎫 the trade ticket's plans behind these trades (lib/planCheck.js)
  const [moods, setMoods] = useState({});
  const [mkt, setMkt] = useState({});
  const [chip, setChip] = useState("all");
  const [q, setQ] = useState("");
  const [sheet, setSheet] = useState(null);
  const label = platformNames(conns || []);
  const load = (offset) => {
    setBusy(true);
    trades({ scope, whose, since, offset, hideRewards }).then((got) => { setClosed((r) => (offset ? r.concat(got) : got)); setMore(got.length === 50); setBusy(false); })
      .catch(() => { setBusy(false); setMore(false); });
  };
  const [bad, setBad] = useState(null);
  const loadOpen = () => openPositions(scope, whose).then((l) => { setOpen(l); setBad(null); }).catch(async (e) => setBad(await whyFailed(e)));
  useEffect(() => {
    setOpen(null); setClosed([]);
    loadOpen();
    extra(loadPlans().then(setPlans));
    extra(ticketPlans(supabase).then(setTps));
    load(0);
  }, [scope, whose, since]);
  const all = useMemo(() => [...(open || []), ...closed], [open, closed]);
  const sum = useMemo(() => summary(tps, all), [tps, all]);
  const kept = useMemo(() => {                            // each trade's plan: its steps kept, over all the plan's parts
    const parts = {}; for (const t of all) { const p = tps[tripPlanKey(t)]; if (p) (parts[p.id] = parts[p.id] || []).push(t); }
    const out = {}; for (const t of all) { const p = tps[tripPlanKey(t)]; if (p) out[tripRef(t)] = steps(p, parts[p.id]); }
    return out;
  }, [tps, all]);
  useEffect(() => { if (onSummary) onSummary(sum); }, [sum]);
  // The mood on each trade's first day, and the market that day for open trades (closed ones carry it from the sync).
  useEffect(() => {
    if (!all.length) return;
    const days = all.map((t) => dayIn(t.opened_at, zone)).filter(Boolean).sort();
    journalDays(days[0], days[days.length - 1]).then((d) => setMoods(Object.fromEntries(Object.entries(d).map(([k, v]) => [k, v.mood])))).catch(() => {});
    const need = all.filter((t) => t.live || !t.entry).map((t) => ({ key: t.asset_key, day: dayIn(t.opened_at, zone) }));
    readingsAt(need).then(setMkt).catch(() => {});
  }, [all.length]);

  const rows = all.map((t) => {
    const tp = tps[tripPlanKey(t)], tpur = tp && tp.plan && tp.plan.purpose && tp.plan.purpose.kind ? tp.plan.purpose : null;
    const p = plans[planKey(t)] || (t.demo && tpur ? { kind: tpur.kind, out_days: tpur.out_days, ticket: true } : null), held = heldDays(t), out = p ? p.out_days : null;
    const day = dayIn(t.opened_at, zone);
    const st = stateOf(t.entry || mkt[`${t.asset_key}|${day}`]);
    const res = t.live ? (t.invested_usd ? (t.pnl_usd / t.invested_usd) * 100 : null) : t.result_pct;
    return { t, p, held, out, past: !t.live && ranPast(held, out), day, st, res, mood: moods[day] };
  });
  const terms = q.trim().toLowerCase();
  const shown = rows.filter((r) => (chip === "past" ? r.past : chip === "none" ? !r.p : true)
    && (!terms || `${r.t.symbol} ${r.t.name}`.toLowerCase().includes(terms)));
  const scale = Math.min(120, Math.max(14, ...rows.map((r) => Math.max(r.held || 0, r.out || 0))));
  const W = (d) => `${Math.min(100, Math.max(2, (d / scale) * 100))}%`;
  const count = { all: rows.length, past: rows.filter((r) => r.past).length, none: rows.filter((r) => !r.p).length };
  const dates = (r) => (r.t.live || !r.t.closed_at ? T("Bought {day}", { day: shortDay(r.t.opened_at, zone) })
    : T("{a} to {b}", { a: shortDay(r.t.opened_at, zone), b: shortDay(r.t.closed_at, zone) }));
  if (open === null && busy) return <div className="empty">{T("Loading…")}</div>;
  return (
    <div className="tdwrap">
      <section className="tdmain">
        {bad && <Failed what={T("Your open positions couldn't be read.")} why={bad} again={loadOpen} />}
        <div className="tdbar">
          {[["all", T("All {n}", { n: count.all }), null], ...(scope === "demo" ? [] : [["past", T("Ran past plan {n}", { n: count.past }), "past"], ["none", T("No purpose {n}", { n: count.none }), "none"]])].map(([k, l, dot]) => (
            <button key={k} type="button" className={"tdchip" + (chip === k ? " on" : "")} aria-pressed={chip === k} onClick={() => setChip(k)}>{dot && <i className={"tdcd " + dot} />}{l}</button>
          ))}
          <label className="tdsearch"><Icon n="search" size={16} /><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={T("Filter trades")} aria-label={T("Filter trades")} /></label>
        </div>
        <div className="tdtable pin1" onScroll={slide}>
          <div className="tdinner">
            <div className="tdrow tdhead"><span>{T("Trade")}</span><span>{T("Purpose")}</span><span>{T("Held against plan")}</span><span>{T("Market at entry")}</span><span className="r">{T("Result")}</span><span title={T("Your mood that day")}>{T("Mood")}</span><span title={T("Steps of the trade ticket's plan you kept")}>{T("Plan kept")}</span></div>
            {shown.map((r) => {
              const none = !r.p, [mw, micon, mway] = r.st ? MK()[r.st] : [];
              return (
                <div key={tripRef(r.t)} className={"tdrow" + (none && !r.t.demo ? " nopurpose" : "")}>
                  <a className="tdcell tdname" href={`#journal/trades/trade/${tripRef(r.t)}`}><b>{r.t.symbol || r.t.name} <span className="m">{label[r.t.connection_id] || ""}</span></b><span className="m">{dates(r)}</span></a>
                  {r.t.demo ? (r.p ? <span className="tdcell tdpurpose"><span className="tdpi"><PurposeIcon kind={r.p.kind} size={15} /></span><span>{PURPOSE()[r.p.kind][1]}</span></span> : <span className="tdcell m">—</span>) : none
                    ? <button type="button" className="tdcell tdadd" onClick={() => setSheet(r.t)}><span className="tdpi add"><PurposeIcon kind="none" size={15} /></span>{T("Add a purpose")}</button>
                    : <button type="button" className="tdcell tdpurpose" onClick={() => setSheet(r.t)} title={T("Change the purpose and plan")}><span className="tdpi"><PurposeIcon kind={r.p.kind} size={15} /></span><span>{PURPOSE()[r.p.kind][1]}</span></button>}
                  <a className="tdcell tdheld" href={`#journal/trades/trade/${tripRef(r.t)}`} title={r.out ? T("Held {n} days, planned {p}", { n: r.held, p: r.out }) : T("Held {n} days, no time limit set", { n: r.held })}>
                    <span className="tdtrack">{r.out && <span className="tdplan" style={{ width: W(r.out) }} />}<span className={"tdfill" + (r.t.live ? " live" : r.past ? " past" : "")} style={{ width: W(r.held || 1) }} /></span>
                    <span className="tdd">{r.out ? `${r.held}/${r.out} d` : `${r.held} d`}</span>
                  </a>
                  <span className={"tdcell tdmk " + (mway || "")}>{r.st ? <><Icon n={micon} size={14} tone={false} />{mw}</> : <span className="m">—</span>}</span>
                  <b className={"tdcell r " + (r.t.live ? "m" : r.res >= 0 ? "good" : "bad")}>{r.t.live ? T("open") : r.res == null ? "—" : pct(r.res, 1)}</b>
                  <span className="tdcell tdface">{r.mood ? <Face mood={r.mood} size={22} stroke={1.8} label={T("Mood that day: {mood}", { mood: MOODS()[r.mood - 1] })} /> : <span className="m" title={T("No check-in that day")}>·</span>}</span>
                  {(() => { const k = kept[tripRef(r.t)]; return <span className="tdcell tdkept" title={k && !k.seen ? T("Steps not visible on this platform") : undefined}>{k && k.of
                    ? <><span className={"mark " + (k.kept === k.of ? "good" : k.late && k.kept + k.late === k.of ? "warn" : "bad")}>{k.kept === k.of ? "✓" : k.late && k.kept + k.late === k.of ? "!" : "✕"}</span>{T("{k} of {n}", { k: k.kept, n: k.of })}</>
                    : <span className="m">—</span>}</span>; })()}
                </div>
              );
            })}
            {!shown.length && <div className="empty">{chip === "none" ? T("Every trade here has a purpose.") : chip === "past" ? T("No trade ran past its plan.") : T("No trades yet.")}</div>}
          </div>
        </div>
        <div className="tdkey">
          <span><i className="k plan" />{T("Planned time")}</span><span><i className="k within" />{T("Held, within plan")}</span>
          <span><i className="k past" />{T("Held, past plan")}</span><span><i className="k live" />{T("Still open")}</span>
        </div>
        {more && <button type="button" className="ghost" disabled={busy} onClick={() => load(closed.length)}>{busy ? T("Loading…") : T("Show more")}</button>}
      </section>
      {(scope !== "demo" || sum.plans > 0) && <aside className="tdside">
        <span className="tdsidehead">{T("Plans against what happened")}</span>
        {sum.plans > 0 && <StepsCard sum={sum} />}
        {scope !== "demo" && <PlanOutcome rows={rows} />}
        {scope !== "demo" && <PurposeMarket rows={rows} />}
        {scope !== "demo" && <OpenLeft rows={rows} />}
      </aside>}
      {sheet && <PlanSheet trade={sheet} plan={plans[planKey(sheet)]} zone={zone} where={label[sheet.connection_id]} onClose={() => setSheet(null)}
        onSaved={(row) => { setPlans((m) => { const n = { ...m }; if (row) n[planKey(row)] = row; else delete n[planKey(sheet)]; return n; }); setSheet(null); }} />}
    </div>
  );
}

// 🎫 The trade ticket's plans: steps kept, the step most often missed, and whether keeping the plan paid (kept in full
// against not, average R) once there are at least 5 closed plans on each side.
function StepsCard({ sum }) {
  const R = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}R`;
  return <div className="tdcard">
    <b>{T("Plan steps kept")}</b>
    {sum.of ? <span className="tdline"><span>{T("{k} of {n}", { k: sum.kept, n: sum.of })}</span><span className="tdlbar"><span className="gold" style={{ width: `${(sum.kept / sum.of) * 100}%` }} /></span><b>{Math.round((sum.kept / sum.of) * 100)}%</b></span>
      : <span className="m">{T("Shows once a plan's steps can be judged.")}</span>}
    {sum.most && <span className="m">{T("Most missed: {what} ({n})", { what: sum.most.what, n: sum.most.n })}</span>}
    {sum.vs.ready ? <>
      <span className="tdline"><span>{T("Plan kept in full")}</span><span className="m">{T("{n} plans", { n: sum.vs.yes })}</span><b className={sum.vs.yesR >= 0 ? "good" : "bad"}>{R(sum.vs.yesR)}</b></span>
      <span className="tdline"><span>{T("Plan not kept")}</span><span className="m">{T("{n} plans", { n: sum.vs.no })}</span><b className={sum.vs.noR >= 0 ? "good" : "bad"}>{R(sum.vs.noR)}</b></span>
      <span className="m">{T("Average result in R, closed plans only: a pattern, not proof.")}</span></>
      : sum.of > 0 && <span className="m">{T("Kept against not kept, in R, shows once there are 20 closed plans of each ({a} and {b} so far).", { a: sum.vs.yes, b: sum.vs.no })}</span>}
  </div>;
}

// Of the closed trades with a plan: time limit kept, target reached, stop hit.
export function PlanOutcome({ rows }) {
  const c = rows.filter((r) => !r.t.live && r.p);
  const timed = c.filter((r) => r.out), tp = c.filter((r) => r.p.take_profit), sl = c.filter((r) => r.p.stop);
  const reached = (r) => { const x = Number(r.t.exit_price), g = Number(r.p.take_profit); return r.t.direction === "short" ? x <= g : x >= g; };
  const hit = (r) => { const x = Number(r.t.exit_price), s = Number(r.p.stop); return r.t.direction === "short" ? x >= s : x <= s; };
  const lines = [[T("Time limit kept"), timed.filter((r) => !r.past).length, timed.length, "acc"], [T("Target reached"), tp.filter(reached).length, tp.length, "good"],
    [T("Safety exit hit"), sl.filter(hit).length, sl.length, "bad"]];
  return (
    <div className="tdcard">
      <b>{T("Plan against outcome")}</b>
      {c.length ? lines.map(([l, n, of, k]) => (
        <span key={l} className="tdline"><span>{l}</span><span className="tdlbar"><span className={k} style={{ width: of ? `${(n / of) * 100}%` : 0 }} /></span><b>{of ? `${n}/${of}` : "—"}</b></span>
      )) : <span className="m">{T("Shows once trades with a plan have closed.")}</span>}
    </div>
  );
}

// Every trade with a purpose by the market it was opened in: circle size the number of trades, colour the average result.
export function PurposeMarket({ rows }) {
  const states = ["up", "mixed", "side", "down"];
  const cells = states.map((s) => { const l = rows.filter((r) => r.p && !r.t.live && r.st === s && r.res != null); return { s, n: l.length, avg: l.length ? l.reduce((a, r) => a + r.res, 0) / l.length : null }; });
  const most = Math.max(1, ...cells.map((c) => c.n));
  return (
    <div className="tdcard">
      <b>{T("Purpose against market")}</b>
      <span className="tdgrid">{cells.map((c) => (
        <span key={c.s} className="tdgc" title={`${MK()[c.s][0]}: ${c.n ? T("{n} trades, average {avg}", { n: c.n, avg: pct(c.avg, 1) }) : T("No trades")}`}>
          <span className={"tdbub " + (c.n ? (c.avg >= 3 ? "g2" : c.avg >= 0 ? "g1" : c.avg > -3 ? "r1" : "r2") : "none")} style={c.n ? { width: 10 + (c.n / most) * 14, height: 10 + (c.n / most) * 14 } : undefined} />
        </span>))}</span>
      <span className="tdgl">{states.map((s) => <span key={s}>{MK()[s][0]}</span>)}</span>
      <span className="m">{T("Closed trades with a purpose, by the market when you opened them. Size: how many. Colour: average result.")}</span>
    </div>
  );
}

// Open trades with a time limit: how much of it is used.
export function OpenLeft({ rows }) {
  const l = rows.filter((r) => r.t.live && r.p).slice(0, 6);
  return (
    <div className="tdcard">
      <b>{T("Open now: time left on each plan")}</b>
      {l.length ? l.map((r) => (
        <span key={tripRef(r.t)} className="tdopen"><b>{r.t.symbol || r.t.name}</b>
          <span className="tdlbar"><span className={r.out && r.held > r.out ? "warn" : "acc"} style={{ width: r.out ? `${Math.min(100, (r.held / r.out) * 100)}%` : 0 }} /></span>
          <span className="m">{!r.out ? T("no limit") : r.held > r.out ? T("{n} days over", { n: r.held - r.out }) : T("{n} days left", { n: r.out - r.held })}</span></span>
      )) : <span className="m">{T("Give an open trade a purpose and a time, and it shows here.")}</span>}
    </div>
  );
}
