import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { supabase } from "../../lib/supabase.js";
import { closes, connections, note as loadNote, saveNote, TRADE_COLS } from "../../lib/api.js";
import { price as fmtPrice, pct, usd } from "../../lib/format.js";
import { journalDays, readingsAt, dayIn, todayIn, shiftDay } from "../../lib/journal.js";
import { plans as loadPlans, planKey, heldDays, ranPast } from "../../lib/plans.js";
import { names as platformNames } from "./Connections.jsx";
import { Face, MOODS, TAGS, dayState } from "../journal/parts.jsx";
import { PURPOSE, PurposeIcon, PlanSheet, outLabel } from "../journal/Purpose.jsx";
import { outcome, steps } from "../../lib/planCheck.js";
import { MK, stateOf } from "./TradesD.jsx";
import Failed from "../../components/Failed.jsx";
import { extra, one, useRead } from "../../lib/store.js";
import { whyFailed } from "../../lib/service.js";

// 📈 One trade's own page (29 Nov 2026, approved mock-up E): its purpose and result, the price while it was held with
// the take-profit, the stop, the entry and the planned exit (shaded where it was held past the plan, with the high and
// what was given back from it), your daily log on those days, then Time held, Way to the target, Stop, Regime,
// and your note. Address: #journal/trades/trade/<t + trade id | p + open position id>.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const dShort = (d) => new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const dLong = (d) => new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));

export default function TradeDetail({ account, tref, ask }) {
  const zone = account.zone;
  const [t, setT] = useState(undefined);
  const [plan, setPlan] = useState(null);
  const [pts, setPts] = useState(null);
  const [days, setDays] = useState({});
  const [mk, setMk] = useState({});
  const [conns, setConns] = useState([]);
  const [sheet, setSheet] = useState(false);
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    const demo = String(tref || "").startsWith("d"), ref = demo ? String(tref).slice(1) : String(tref || "");
    const id = Number(ref.slice(1)), isOpen = ref.startsWith("p");
    extra(connections().then((c) => live && setConns(c)));
    (async () => {
      try {
        const q = isOpen ? supabase.from(demo ? "demo_open_positions" : "trade_open_positions").select("id,connection_id,position_id,asset_key,asset_class,name,symbol,direction,opened_at,entry_price,current_price,invested_usd,pnl_usd,copied").eq("id", id)
          : supabase.from(demo ? "demo_round_trips" : "trade_round_trips").select(TRADE_COLS).eq("id", id);
        const found = await one(q.limit(1)), row = found ? { ...found, live: isOpen, demo } : null;
        if (!live) return;
        setT(row);
        if (!row) return;
        if (!demo) loadPlans().then((m) => {
          if (!live) return;
          const has = m[planKey(row)] || null;
          setPlan(has);
          if (ask === "purpose" && !has) setSheet(true);       // 🎫 from the no-purpose reminder: straight to the sheet
        }).catch(() => {});
        if (row.asset_key) closes(row.asset_key).then((p) => live && setPts(p)).catch(() => setPts([]));
        const a = dayIn(row.opened_at, zone), b = row.closed_at ? dayIn(row.closed_at, zone) : todayIn(zone);
        extra(journalDays(a, b).then((d) => live && setDays(d)));
        readingsAt([{ key: row.asset_key, day: a }, { key: row.asset_key, day: b }]).then((r) => live && setMk({ a: r[`${row.asset_key}|${a}`], b: r[`${row.asset_key}|${b}`] })).catch(() => {});
      } catch (e) { const w = await whyFailed(e); if (live) setBad(w); }
    })();
    return () => { live = false; };
  }, [tref, round]);

  if (t === undefined && bad) return <Failed what={T("This trade couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} />;
  if (t === undefined) return <div className="empty">{T("Loading…")}</div>;
  if (!t) return <div className="empty">{T("That trade isn't in your Trade log.")} <a className="linkish" href="#journal/trades">{T("Back to the Trade log")} ›</a></div>;
  const short = t.direction === "short", way = short ? -1 : 1;
  const a = dayIn(t.opened_at, zone), b = t.closed_at ? dayIn(t.closed_at, zone) : todayIn(zone);
  const held = heldDays(t), out = plan ? plan.out_days : null, past = ranPast(held, out);
  const planEnd = out ? shiftDay(a, out) : null;
  const entry = Number(t.entry_price), exit = t.live ? Number(t.current_price) : Number(t.exit_price);
  const res = t.live ? (t.invested_usd ? (t.pnl_usd / t.invested_usd) * 100 : null) : t.result_pct;
  const money = t.live ? (t.pnl_usd ?? null) : (t.net_result_usd ?? null);       // the same in dollars (3 Dec 2026)
  // The price while held: daily closes from 3 days before to 3 after (or today), the entry and exit as the ends.
  const lo = shiftDay(a, -3), hi = shiftDay(b > (planEnd || b) ? b : planEnd || b, t.closed_at ? 3 : 0);
  const series = (pts || []).filter(([d]) => d >= lo && d <= hi);
  const inHold = series.filter(([d]) => d >= a && d <= b);
  const best = inHold.length ? (short ? Math.min(...inHold.map((p) => p[1])) : Math.max(...inHold.map((p) => p[1]))) : null;
  const bestDay = best != null ? inHold.find((p) => p[1] === best)[0] : null;
  const worst = inHold.length ? (short ? Math.max(...inHold.map((p) => p[1])) : Math.min(...inHold.map((p) => p[1]))) : null;
  const gaveBack = best && exit && (exit - best) * way < 0 ? ((exit - best) / best) * 100 * way : null;
  const tp = plan && plan.take_profit ? Number(plan.take_profit) : t.take_profit ? Number(t.take_profit) : null;
  const sl = plan && plan.stop ? Number(plan.stop) : t.stop_loss ? Number(t.stop_loss) : null;
  const where = platformNames(conns)[t.connection_id];
  const P = plan ? PURPOSE()[plan.kind] : null;
  return (
    <div className="tddetail">
      <a className="linkish tdback" href="#journal/trades"><Icon n="chevron-left" size={14} /> {T("Back to the Trade log")}</a>
      <div className="tdhero">
        <button type="button" className={"tdhicon" + (plan ? "" : " add")} disabled={t.demo} onClick={() => setSheet(true)} title={plan ? T("Change the purpose and plan") : T("Add a purpose")}><PurposeIcon kind={plan ? plan.kind : "none"} size={26} /></button>
        <div className="tdht">
          <span className="tdhn">{t.symbol || t.name} · {t.demo ? <span className="tkbadge demo">{T("Demo")}</span> : P ? P[1] : <button type="button" className="linkish" onClick={() => setSheet(true)}>{T("Add a purpose")}</button>}</span>
          <span className="m">{[where, short ? T("short") : T("long"), t.closed_at ? T("{a} to {b}", { a: dShort(a), b: dLong(b) }) : T("Opened {day}, still open", { day: dLong(a) })].filter(Boolean).join(" · ")}</span>
        </div>
        <div className="tdhnums">
          <div><b className={res == null ? "" : res >= 0 ? "good" : "bad"}>{res == null ? "—" : pct(res, 1)}</b>
            {money != null && <em className={money >= 0 ? "good" : "bad"}>{(money > 0 ? "+" : "") + usd(money)}</em>}<span>{t.live ? T("so far") : T("result")}</span></div>
          {t.invested_usd ? <div><b>{usd(t.live ? t.invested_usd + (t.pnl_usd || 0) : t.invested_usd)}</b>
            <em>{t.live ? T("{amount} put in", { amount: usd(t.invested_usd) }) : "\u00a0"}</em><span>{t.live ? T("worth now") : T("put in")}</span></div> : null}
          {gaveBack != null && <div><b className="jwarn">{pct(gaveBack, 1)}</b><span>{T("given back from the high")}</span></div>}
        </div>
      </div>

      <section className="tdchart">
        {series.length >= 3 ? <PriceChart series={series} a={a} b={b} planEnd={planEnd} past={past} entry={entry} exit={exit} tp={tp} sl={sl} best={best} bestDay={bestDay} live={t.live} short={short} />
          : <p className="sub">{pts === null ? T("Loading…") : T("No price history for this asset in MarketNavi.")}</p>}
        <Lane a={a} b={b} days={days} />
      </section>

      <section className="tdcards">
        <div className="tdc">
          <span className="tdct"><Icon n="clock" size={18} />{T("Time held")}</span>
          <div className="tdtime">{out ? <><span className="in" style={{ width: `${Math.min(100, (Math.min(held, out) / Math.max(held, out)) * 100)}%` }} />{held > out && <span className="over" style={{ left: `${(out / held) * 100}%` }} />}</> : <span className="in" style={{ width: "100%" }} />}</div>
          <div className="tdcf"><span>{out ? <><b>{T("{n} days", { n: out })}</b> {T("planned")}</> : T("No time limit set")}</span><span><b className={past ? "jwarn" : ""}>{T("{n} days", { n: held })}</b> {t.live ? T("so far") : T("held")}</span></div>
        </div>
        <div className="tdc">
          <span className="tdct"><Icon n="target" size={18} />{T("Way to the target")}</span>
          {tp && entry ? (() => {
            const span = (tp - entry) * way, reach = best != null ? Math.max(0, ((best - entry) * way / span) * 100) : null, sold = exit ? ((exit - entry) * way / span) * 100 : null;
            return <><div className="tdway"><span className="best" style={{ width: `${Math.min(100, reach || 0)}%` }} /><span className="sold" style={{ width: `${Math.min(100, Math.max(0, sold || 0))}%` }} /></div>
              <div className="tdcf"><span>{T("Reached {n}% at best", { n: Math.min(100, Math.round(reach || 0)) })}</span><span>{t.live ? T("Now at {n}%", { n: Math.min(100, Math.round(sold || 0)) }) : T("Sold at {n}%", { n: Math.min(100, Math.round(sold || 0)) })}</span></div></>;
          })() : <span className="m">{T("No take-profit set.")} {!t.demo && <button type="button" className="linkish" onClick={() => setSheet(true)}>{T("Add one")}</button>}</span>}
        </div>
        <div className="tdc">
          <span className="tdct"><Icon n="shield" size={18} />{T("Safety exit")}</span>
          {sl && worst != null ? (() => {
            const hit = (worst - sl) * way <= 0, gap = ((worst - sl) / sl) * 100 * way;
            return <div className="tdstop"><span className={"tdsicon " + (hit ? "bad" : "good")}><Icon n={hit ? "x" : "check"} size={22} tone={false} /></span>
              <span>{hit ? T("The price reached your safety exit.") : T("Never hit.")}<br />{T("Closest: {price}, {n}% from it.", { price: fmtPrice(worst), n: Math.abs(gap).toFixed(1) })}</span></div>;
          })() : <span className="m">{T("No safety exit set.")} {!sl && !t.demo && <button type="button" className="linkish" onClick={() => setSheet(true)}>{T("Add one")}</button>}</span>}
        </div>
        <div className="tdc">
          <span className="tdct"><Icon n="chart-line" size={18} />{T("Regime")}</span>
          {(() => {
            const sa = stateOf(t.entry || mk.a), sb = stateOf(t.exit || mk.b);
            if (!sa && !sb) return <span className="m">{T("MarketNavi doesn't follow this asset.")}</span>;
            const chip = (s, word) => <span className={"tdmchip " + (s || "")}>{s && <Icon n={MK()[s][1]} size={14} tone={false} />}{word}</span>;
            return <><div className="tdmrow">{chip(sa, short ? T("Sold") : T("Bought"))}<Icon n="arrow-right" size={16} />{chip(sb, t.live ? T("Now") : short ? T("Bought back") : T("Sold"))}</div>
              <span className="m">{[sa && MK()[sa][0], sb && MK()[sb][0]].filter(Boolean).join(" → ")}</span></>;
          })()}
        </div>
      </section>

      <PlanAgainst trip={t} zone={zone} />

      <section className="tdnotes">
        {plan && plan.why && <div className="tdnote"><Icon n="lightbulb" size={18} /><span><b>{T("Why you took it:")}</b> "{plan.why}"</span></div>}
        {!t.live && !t.demo && <TradeNote trip={t} />}
        {t.demo && <p className="m">{T("A demo trade: it isn't counted in your results.")}</p>}
      </section>
      {sheet && !t.demo && <PlanSheet trade={t} plan={plan} zone={zone} where={where} onClose={() => setSheet(false)} onSaved={(row) => { setPlan(row); setSheet(false); }} />}
    </div>
  );
}

function PriceChart({ series, a, b, planEnd, past, entry, exit, tp, sl, best, bestDay, live, short }) {
  const W = 1180, H = 380, L = 40, R = 1140, top = 20, bot = 340;
  const vals = series.map((p) => p[1]).concat([entry, exit].filter(Boolean)).concat([tp, sl].filter((v) => v && v < Math.max(...series.map((p) => p[1])) * 1.5 && v > Math.min(...series.map((p) => p[1])) * 0.5));
  const mn = Math.min(...vals), mx = Math.max(...vals), pad = (mx - mn || mx * 0.05) * 0.08;
  const Y = (v) => top + ((mx + pad - v) / (mx - mn + 2 * pad)) * (bot - top);
  const first = series[0][0], last = series[series.length - 1][0];
  const span = Math.max(1, (new Date(last + "T12:00:00Z") - new Date(first + "T12:00:00Z")) / 864e5);
  const X = (d) => L + ((new Date(d + "T12:00:00Z") - new Date(first + "T12:00:00Z")) / 864e5 / span) * (R - L);
  const line = series.map(([d, v]) => `${X(d).toFixed(1)},${Y(v).toFixed(1)}`).join(" ");
  const inside = series.filter(([d]) => d >= a && d <= b);
  const area = inside.length > 1 ? `M${X(inside[0][0]).toFixed(1)},${Y(entry).toFixed(1)} ` + inside.map(([d, v]) => `L${X(d).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") + ` L${X(inside[inside.length - 1][0]).toFixed(1)},${Y(entry).toFixed(1)} Z` : "";
  const ax = X(a < first ? first : a), bx = X(b > last ? last : b);
  const px = planEnd && planEnd >= first && planEnd <= last ? X(planEnd) : null;
  const show = (v) => v && Y(v) > top - 2 && Y(v) < bot + 2;
  const hx = bestDay ? X(bestDay) : null, hy = best ? Y(best) : null;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={T("The price while you held it, with your plan")} className="tdsvg">
      {past && px != null && <rect x={px} y="10" width={Math.max(0, bx - px)} height={bot - 10} className="tdpast" />}
      {past && px != null && <text x={px + 14} y="30" className="tdpastt">{T("Held past your plan: {n} days", { n: Math.round((new Date(b) - new Date(planEnd)) / 864e5) })}</text>}
      {show(tp) && <><line x1={L} y1={Y(tp)} x2={R} y2={Y(tp)} className="tdtp" /><text x={L + 6} y={Y(tp) - 8} className="tdtpt">{T("Take profit {price}", { price: fmtPrice(tp) })}</text></>}
      {show(sl) && <><line x1={L} y1={Y(sl)} x2={R} y2={Y(sl)} className="tdsl" /><text x={L + 6} y={Y(sl) + 19} className="tdslt">{T("Safety exit {price}", { price: fmtPrice(sl) })}</text></>}
      {entry > 0 && <><line x1={L} y1={Y(entry)} x2={R} y2={Y(entry)} className="tden" /><text x={R - 4} y={Y(entry) - 6} textAnchor="end" className="tdent">{(short ? T("Sold {price}", { price: fmtPrice(entry) }) : T("Bought {price}", { price: fmtPrice(entry) }))}</text></>}
      {px != null && <><line x1={px} y1="10" x2={px} y2={bot} className="tdpl" /><text x={px} y={bot + 16} textAnchor="middle" className="tdplt">{T("Planned out by {day}", { day: dShort(planEnd) })}</text></>}
      {/* Shaded between the price and your entry: green where the trade was in profit, red where it was at a loss
          (above the entry for a long, below it for a short). 7 Dec 2026: it was one green shape whichever way. */}
      {area && <>
        <defs>
          <clipPath id="tdabove"><rect x="0" y="0" width={W} height={Math.max(0, Y(entry))} /></clipPath>
          <clipPath id="tdbelow"><rect x="0" y={Y(entry)} width={W} height={Math.max(0, H - Y(entry))} /></clipPath>
        </defs>
        <path d={area} className="tdarea" clipPath={short ? "url(#tdbelow)" : "url(#tdabove)"} />
        <path d={area} className="tdarea loss" clipPath={short ? "url(#tdabove)" : "url(#tdbelow)"} />
      </>}
      <polyline points={line} className="tdline" />
      {hx != null && !live && exit && <><line x1={hx} y1={hy} x2={bx} y2={hy} className="tdgive" /><line x1={bx + 14} y1={hy} x2={bx + 14} y2={Y(exit)} className="tdgive2" /></>}
      {hx != null && <><circle cx={hx} cy={hy} r="6" className="tdhigh" /><text x={hx} y={hy - 14} textAnchor="middle" className="tdhight">{(short ? T("Low {price}", { price: fmtPrice(best) }) : T("High {price}", { price: fmtPrice(best) }))}</text></>}
      {entry > 0 && <circle cx={ax} cy={Y(entry)} r="7" className="tdin" />}
      {exit > 0 && <><circle cx={bx} cy={Y(exit)} r="7" className="tdout" /><text x={bx - 12} y={Y(exit) + 26} textAnchor="end" className="tdoutt">{live ? T("Now {price}", { price: fmtPrice(exit) }) : short ? T("Bought back {price}", { price: fmtPrice(exit) }) : T("Sold {price}", { price: fmtPrice(exit) })}</text></>}
    </svg>
  );
}

// Your daily log on the days held: up to 7 check-ins spread along the hold, each with its face and what stood out.
function Lane({ a, b, days }) {
  const list = Object.values(days).filter((r) => r.day >= a && r.day <= b && (r.mood || r.checked_in_at)).sort((x, y) => (x.day < y.day ? -1 : 1));
  const pick = list.length <= 7 ? list : Array.from({ length: 7 }, (_, i) => list[Math.round((i * (list.length - 1)) / 6)]);
  const span = Math.max(1, (new Date(b) - new Date(a)) / 864e5);
  const tagWord = Object.fromEntries(TAGS().map(([k, w]) => [k, w]));
  const STATE = { k: T("Course kept"), p: T("Course partly kept"), n: T("Course not kept") };
  return (
    <div className="tdlane">
      <span className="tdlanet">{T("Your daily log on those days")}</span>
      {pick.length ? (
        <div className="tdlaner"><span className="tdlaneline" />
          {pick.map((r) => {
            const left = 3.4 + ((new Date(r.day) - new Date(a)) / 864e5 / span) * 93.2, st = dayState(r);
            const tag = STATE[st] || (r.tags && r.tags[0] ? tagWord[r.tags[0]] : "") || (r.mood ? MOODS()[r.mood - 1] : "");
            return (
              <a key={r.day} href={`#journal/day/${r.day}`} className={"tdlp s-" + (st || "none")} style={{ left: `${left}%` }} aria-label={`${dShort(r.day)}: ${tag}`}>
                <span className="tdlf"><Face mood={r.mood || 3} size={26} stroke={1.8} /></span><b>{dShort(r.day)}</b><span>{tag}</span>
              </a>
            );
          })}
        </div>
      ) : <p className="sub" style={{ margin: 0 }}>{T("No check-ins on these days.")} <a className="linkish" href="#journal/day">{T("Open the Daily log")} ›</a></p>}
    </div>
  );
}

function TradeNote({ trip }) {
  const { data: kept, why, again } = useRead(() => loadNote(trip.id), [trip.id]);
  const [text, setText] = useState(null);           // the words being changed; null: not editing
  const [now, setNow] = useState(null);             // as last saved here
  const [msg, setMsg] = useState("");
  if (!kept) return why ? <Failed what={T("Your note couldn't be read.")} why={why} again={again} /> : null;
  const was = now || kept, edit = text !== null;
  const save = async () => { try { setNow(await saveNote(trip, was, { ...was, note: text })); setText(null); setMsg(""); } catch (e) { setMsg(T("Could not save the note. Please try again.")); } };
  return (
    <div className="tdnote">
      <Icon n="pencil" size={18} />
      {edit ? (
        <span className="tdnoteedit"><textarea rows={3} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} aria-label={T("Your note")} />
          <span className="bar"><button type="button" className="primary" onClick={save}>{T("Save note")}</button><button type="button" className="ghost" onClick={() => { setText(null); setMsg(""); }}>{T("Cancel")}</button>{msg && <span className="m">{msg}</span>}</span></span>
      ) : was.note ? <span><b>{T("Your note:")}</b> "{was.note}" <button type="button" className="linkish" onClick={() => setText(was.note)}>{T("Edit")}</button></span>
        : <button type="button" className="linkish" onClick={() => setText("")}>{T("Add a note about this trade")}</button>}
    </div>
  );
}


// 🎫 Plan against what happened (Angus, 21 Dec 2026; mock-up "The plan, from ticket to Journal" ③): the ticket's
// write-once plan for this trade, on any platform, beside what happened: the purpose, the time limit, the entry,
// size, risk, safety exit, take profit 1 and the exit; the member's own steps (lib/planCheck.js); where the result
// landed in R; and the plan's dated log. Shown only when the trade came from a ticket plan.
const PLAN_COLS = "id,account,platform,connection_id,side,style,created_at,plan,links,tp1_at,events,status";
// times in the member's own time zone (Settings), named once in the section's header
const whenOf = (t, zone) => { if (!t) return ""; try { return new Date(t).toLocaleString(loc(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: zone || undefined }); } catch (e) { return new Date(t).toLocaleString(loc(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); } };
const zoneName = (zone) => String(zone || Intl.DateTimeFormat().resolvedOptions().timeZone || "").split("/").pop().replace(/_/g, " ");
const PFN = { etoro: "eToro", binance: "Binance", coinbase: "Coinbase", kraken: "Kraken", etoro_demo: "eToro demo" };
function PlanAgainst({ trip, zone }) {
  const [pl, setPl] = useState(undefined), [trips, setTrips] = useState([]);
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        let q = supabase.from("trade_ticket_plans").select(PLAN_COLS).contains("links", { positions: [String(trip.position_id)] });
        q = trip.demo ? q.eq("account", "demo") : q.eq("connection_id", trip.connection_id);
        const { data, error } = await q.limit(1);
        if (error) throw error;
        const plan = (data || [])[0] || null;
        if (!live) return;
        setPl(plan);
        if (!plan) return;
        const ids = (plan.links || {}).positions || [];
        let r = supabase.from(trip.demo ? "demo_round_trips" : "trade_round_trips").select(TRADE_COLS).in("position_id", ids.slice(0, 50));
        if (!trip.demo) r = r.eq("connection_id", trip.connection_id);
        const got = await r.limit(100);
        const all = [...(got.data || []), ...(trip.live ? [trip] : [])];
        if (live) setTrips(all.length ? all : [trip]);
      } catch (e) { if (live) setPl(false); }
    })();
    return () => { live = false; };
  }, [trip.position_id, trip.connection_id, trip.demo]);
  if (pl === undefined || pl === false) return null;               // loading, or couldn't read: say nothing
  if (!pl) return trip.demo ? <p className="m">{T("No trade ticket plan is linked to this trade.")}</p> : null;
  const p = pl.plan || {}, pur = p.purpose || {}, short = pl.side === "short";
  const o = outcome(pl, trips), st = steps(pl, trips), fmt = (v) => (v == null ? "—" : fmtPrice(v));
  const ev = pl.events || [], moves = ev.filter((e) => e.k === "move"), fills = ev.filter((e) => e.k === "fill");
  const stop0 = ((p.orders || [])[0] || {}).stop, lastStop = moves.length ? moves[moves.length - 1].to : null;
  const exitClose = [...ev].reverse().find((e) => e.k === "close");
  const SURE = [T("A guess"), T("Not very"), T("Fairly"), T("Quite"), T("Very")];
  const firstOpen = Math.min(...trips.map((t) => new Date(t.opened_at).getTime()).filter(Boolean));
  const lastShut = Math.max(...trips.map((t) => (t.closed_at ? new Date(t.closed_at).getTime() : Date.now())));
  const held = isFinite(firstOpen) ? Math.max(0, Math.round((lastShut - firstOpen) / 864e5)) : null;
  const rows = [
    pur.kind && [T("Purpose"), <><b>{PURPOSE()[pur.kind][1]}</b>{pur.sure ? ` · ${SURE[pur.sure - 1]}` : ""}{pur.suggested ? <span className="s">{T("as the ticket suggested")}</span> : null}{pur.why ? <span className="s">“{pur.why}”</span> : null}</>, null],
    [T("Out by"), <b>{outLabel(pur.out_days ?? null)}</b>, held != null ? T("Held {n} days", { n: held }) : "—"],
    [T("Entry"), T("{n} orders, average {avg} if all fill", { n: (p.orders || []).length, avg: fmt(p.avg) }),
      trips.length ? (trips.length === 1 ? T("1 part, average {avg}", { avg: fmt(o.avg) }) : T("{n} parts, average {avg}", { n: trips.length, avg: fmt(o.avg) })) : T("Nothing filled yet")],
    [T("Size"), T("{usd} at most", { usd: usd(p.total) }), o.invested ? T("{usd} used", { usd: usd(o.invested) }) : "—"],
    [T("Risk"), p.page && p.page.loss != null ? (p.page.risk ? T("{usd} at the safety exit ({pct}% of capital)", { usd: usd(p.page.loss), pct: p.page.risk }) : T("{usd} at the safety exit", { usd: usd(p.page.loss) })) : "—", o.risk ? T("{usd} on what filled", { usd: usd(o.risk) }) : "—"],
    [T("Safety exit"), fmt(stop0), st.seen ? (moves.length ? (moves.length === 1 ? T("Moved once, to {price}", { price: fmt(lastStop) }) : T("Moved {n} times, last to {price}", { n: moves.length, price: fmt(lastStop) })) : T("Not moved")) : T("{platform} doesn't show this", { platform: PFN[pl.platform] || pl.platform })],
    [T("Take profit 1"), p.tp1 ? fmt(p.tp1) : T("None: trailing only"), pl.tp1_at ? T("Reached {when}", { when: whenOf(pl.tp1_at, zone) }) : st.seen && o.all ? T("Not reached") : "—"],
    [T("Exit"), pl.style === "long" ? T("The rest by the long-term exit: a weekly close past the 10-month average") : T("The rest by the trailing safety exit"), exitClose ? T("{how} {when}, at {price}", { how: exitClose.how === "stop" ? T("Safety exit hit") : exitClose.how === "target" ? T("Take profit hit") : T("Closed by hand"), when: whenOf(exitClose.t, zone), price: fmt(exitClose.price) })
      : o.all ? T("Closed {when}", { when: whenOf(new Date(lastShut).toISOString(), zone) }) : T("Still open")],
  ].filter(Boolean);
  const LOG = { sent: (e) => T("Plan sent: {n} orders", { n: e.n || (p.orders || []).length }), fill: (e) => T("Order filled at {price}", { price: fmt(e.price) }),
    cancel: () => T("Waiting order cancelled"), move: (e) => T("Safety exit moved to {price}", { price: fmt(e.to) }), tp1: () => T("Take profit 1 reached"),
    remind: (e) => ({ tp1: T("Reminder: cancel the waiting orders"), stop: T("Reminder: cancel the waiting orders"), stale: T("Reminder: waiting orders gone stale"),
      trail: T("Reminder: move the safety exit to {price}", { price: fmt(Number(String(e.view || "").replace(/^trail-/, ""))) }), past: T("Reminder: close now"),
      exit10: T("Reminder: the long-term exit"), earn: T("Reminder: earnings ahead") }[e.what] || T("Reminder")),
    close: (e) => (e.how === "stop" ? T("Safety exit hit: closed at {price}", { price: fmt(e.price) }) : e.how === "target" ? T("Take profit hit: closed at {price}", { price: fmt(e.price) }) : T("Closed by hand at {price}", { price: fmt(e.price) })) };
  const DOT = { sent: "", fill: "good", cancel: "good", move: "good", tp1: "gold", remind: "warn", close: "bad" };
  const lateMove = (e) => e.k === "move" && ev.some((r) => r.k === "remind" && r.what === "trail" && new Date(e.t) - new Date(r.t) > 864e5
    && !ev.some((m) => m.k === "move" && m !== e && new Date(m.t) >= new Date(r.t) && new Date(m.t) < new Date(e.t)));
  const span = o.best && o.best > 0 ? 1 + o.best : null, at = (r) => (span ? Math.max(0, Math.min(100, ((r + 1) / span) * 100)) : 50);
  return <section className="tdvs">
    <div className="tdvsh"><h3><Icon n="ticket" size={18} /> {T("Plan against what happened")}</h3>
      <span className="m">{pl.account === "demo" ? T("Plan sent {when}", { when: whenOf(pl.created_at, zone) }) : T("Plan saved {when}", { when: whenOf(pl.created_at, zone) })}{o.all ? ` · ${T("closed {when}", { when: whenOf(new Date(lastShut).toISOString(), zone) })}` : ""} ({zoneName(zone)})</span></div>
    <div className="tdvsfig">
      <div><span className="l">{T("Plan steps kept")}</span><span className="v">{st.of ? T("{k} of {n}", { k: st.kept, n: st.of }) : "—"}</span><span className="m">{!st.seen ? T("steps not visible here") : st.late ? T("{n} late", { n: st.late }) : " "}</span></div>
      <div><span className="l">{T("Result")}</span><span className={"v " + (o.net == null ? "" : o.net >= 0 ? "good" : "bad")}>{o.net == null ? "—" : `${o.net >= 0 ? "+" : "−"}${usd(Math.abs(o.net))}`}</span><span className="m">{o.all ? T("after costs") : T("so far, closed parts")}</span></div>
      <div><span className="l">{T("In R")}</span><span className={"v " + (o.r == null ? "" : o.r >= 0 ? "good" : "bad")}>{o.r == null ? "—" : `${o.r >= 0 ? "+" : "−"}${Math.abs(o.r).toFixed(1)}R`}</span><span className="m">{o.risk ? T("1R = {usd}", { usd: usd(o.risk) }) : " "}</span></div>
    </div>
    <table className="tdvst"><thead><tr><th /><th>{T("The plan")}</th><th>{T("What happened")}</th></tr></thead>
      <tbody>{rows.map(([k, a, b]) => <tr key={k}><td>{k}</td><td data-l={T("The plan")}>{a}</td><td data-l={T("What happened")}>{b ?? "—"}</td></tr>)}</tbody></table>
    <div className="tdvscols">
      <div>
        <p className="rowtitle">{T("Your steps: did you keep to the plan?")}</p>
        {st.items.length ? <ul className="tdsteps">{st.items.map((x) => <li key={x.key}><span className={"mark " + x.tone}>{x.tone === "good" ? "✓" : x.tone === "warn" ? "!" : "✕"}</span><span>{x.text}{x.sub && <span className="s">{x.sub}</span>}</span></li>)}</ul>
          : <p className="m">{st.seen ? T("Nothing to judge yet.") : T("{platform} doesn't show your order history to MarketNavi, so steps such as moving the safety exit can't be judged here.", { platform: PFN[pl.platform] || pl.platform })}</p>}
        <p className="m">{T("Only your own steps count. Fills by the platform at your prices (take profit, safety exit) aren't steps.")}</p>
        {o.r != null && span && <>
          <p className="rowtitle" style={{ marginTop: 20 }}>{T("Where the result landed")}</p>
          <div className="tdr" role="img" aria-label={T("Result {r}R, between −1R at the first safety exit and +{best}R had everything sold at take profit 1", { r: o.r.toFixed(1), best: o.best.toFixed(1) })}>
            <span className="z bad" style={{ width: `${at(0)}%` }} /><span className="z good" style={{ left: `${at(0)}%`, right: 0 }} /><span className="tick" style={{ left: `${at(o.r)}%` }} /></div>
          <div className="tdrl"><span style={{ left: 0 }}>−1R</span><span style={{ left: `${at(0)}%`, transform: "translateX(-50%)" }}>0</span>
            <b style={{ left: `${at(o.r)}%`, transform: "translateX(-50%)" }}>{`${o.r >= 0 ? "+" : "−"}${Math.abs(o.r).toFixed(1)}R`}</b>{at(o.r) < 72 && <span style={{ right: 0 }}>{`+${o.best.toFixed(1)}R`}</span>}</div>
          <p className="m">{T("The scale runs from −1R at the first safety exit to +{r}R had everything sold at take profit 1. R = the result divided by what you stood to lose at that safety exit on what filled.", { r: o.best.toFixed(1) })}</p></>}
      </div>
      <div>
        <p className="rowtitle">{T("Timeline")}</p>
        {ev.length ? <ul className="tdlog">{ev.map((e, i) => <li key={i}><span className={"dot " + (lateMove(e) ? "warn" : DOT[e.k] || "")} /><span>{(LOG[e.k] || (() => e.k))(e)}{lateMove(e) ? `, ${T("a day or more late")}` : ""}</span><span className="when">{whenOf(e.t, zone)}</span></li>)}</ul>
          : <ul className="tdlog"><li><span className="dot" /><span>{T("Plan saved")}</span><span className="when">{whenOf(pl.created_at, zone)}</span></li>
            {trips.map((t) => <li key={t.id}><span className="dot good" /><span>{T("Opened at {price}", { price: fmt(t.entry_price) })}</span><span className="when">{whenOf(t.opened_at, zone)}</span></li>)}
            {trips.filter((t) => t.closed_at).map((t, i, all) => <li key={"c" + t.id}><span className="dot bad" /><span>{all.length > 1 ? T("Part {n} closed at {price}", { n: i + 1, price: fmt(t.exit_price) }) : T("Closed at {price}", { price: fmt(t.exit_price) })}</span><span className="when">{whenOf(t.closed_at, zone)}</span></li>)}</ul>}
      </div>
    </div>
    <p className="note tdvsnote">{T("This judges whether you followed your plan, not whether the trade made money: a trade can keep the plan and lose, or break it and win.")}</p>
  </section>;
}
