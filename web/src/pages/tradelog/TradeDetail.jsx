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
import { PURPOSE, PurposeIcon, PlanSheet } from "../journal/Purpose.jsx";
import { MK, stateOf } from "./TradesD.jsx";

// 📈 One trade's own page (29 Nov 2026, approved mock-up E): its purpose and result, the price while it was held with
// the take-profit, the stop, the entry and the planned exit (shaded where it was held past the plan, with the high and
// what was given back from it), your daily log on those days, then Time held, Way to the target, Stop, Regime,
// and your note. Address: #journal/trades/trade/<t + trade id | p + open position id>.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const dShort = (d) => new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const dLong = (d) => new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));

export default function TradeDetail({ account, tref }) {
  const zone = account.zone;
  const [t, setT] = useState(undefined);
  const [plan, setPlan] = useState(null);
  const [pts, setPts] = useState(null);
  const [days, setDays] = useState({});
  const [mk, setMk] = useState({});
  const [conns, setConns] = useState([]);
  const [sheet, setSheet] = useState(false);
  useEffect(() => {
    let live = true;
    const demo = String(tref || "").startsWith("d"), ref = demo ? String(tref).slice(1) : String(tref || "");
    const id = Number(ref.slice(1)), isOpen = ref.startsWith("p");
    connections().then((c) => live && setConns(c)).catch(() => {});
    (async () => {
      try {
        const q = isOpen ? supabase.from(demo ? "demo_open_positions" : "trade_open_positions").select("id,connection_id,position_id,asset_key,asset_class,name,symbol,direction,opened_at,entry_price,current_price,invested_usd,pnl_usd,copied").eq("id", id)
          : supabase.from(demo ? "demo_round_trips" : "trade_round_trips").select(TRADE_COLS).eq("id", id);
        const { data } = await q.limit(1);
        const row = data && data[0] ? { ...data[0], live: isOpen, demo } : null;
        if (!live) return;
        setT(row);
        if (!row) return;
        if (!demo) loadPlans().then((m) => live && setPlan(m[planKey(row)] || null)).catch(() => {});
        if (row.asset_key) closes(row.asset_key).then((p) => live && setPts(p)).catch(() => setPts([]));
        const a = dayIn(row.opened_at, zone), b = row.closed_at ? dayIn(row.closed_at, zone) : todayIn(zone);
        journalDays(a, b).then((d) => live && setDays(d)).catch(() => {});
        readingsAt([{ key: row.asset_key, day: a }, { key: row.asset_key, day: b }]).then((r) => live && setMk({ a: r[`${row.asset_key}|${a}`], b: r[`${row.asset_key}|${b}`] })).catch(() => {});
      } catch (e) { if (live) setT(null); }
    })();
    return () => { live = false; };
  }, [tref]);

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

      <section className="tdnotes">
        {plan && plan.why && <div className="tdnote"><Icon n="lightbulb" size={18} /><span><b>{T("Why you took it:")}</b> "{plan.why}"</span></div>}
        {!t.live && !t.demo && <TradeNote trip={t} />}
        {t.demo && <p className="m">{T("A demo trade: it isn't counted in your results.")}</p>}
        {t.demo && <TicketPlan trip={t} />}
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
  const [text, setText] = useState(null);
  const [edit, setEdit] = useState(false);
  const [msg, setMsg] = useState("");
  useEffect(() => { loadNote(trip.id).then((n) => setText(n.note || "")).catch(() => setText("")); }, [trip.id]);
  if (text === null) return null;
  const save = async () => { try { await saveNote(trip, text, []); setEdit(false); setMsg(""); } catch (e) { setMsg(T("Could not save the note. Please try again.")); } };
  return (
    <div className="tdnote">
      <Icon n="pencil" size={18} />
      {edit ? (
        <span className="tdnoteedit"><textarea rows={3} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} aria-label={T("Your note")} />
          <span className="bar"><button type="button" className="primary" onClick={save}>{T("Save note")}</button><button type="button" className="ghost" onClick={() => setEdit(false)}>{T("Cancel")}</button>{msg && <span className="m">{msg}</span>}</span></span>
      ) : text ? <span><b>{T("Your note:")}</b> "{text}" <button type="button" className="linkish" onClick={() => setEdit(true)}>{T("Edit")}</button></span>
        : <button type="button" className="linkish" onClick={() => setEdit(true)}>{T("Add a note about this trade")}</button>}
    </div>
  );
}


// 🎫 The trade ticket's own plan for this demo trade (sql/2027-02-08_ticket_plans.sql): written once when the orders
// were sent, so plan and outcome can be compared honestly. Found by the eToro position it filled into.
function TicketPlan({ trip }) {
  const [pl, setPl] = useState(undefined);
  useEffect(() => {
    let live = true;
    supabase.from("trade_ticket_plans").select("created_at,style,side,plan,tp1_at")
      .contains("links", { positions: [String(trip.position_id)] }).limit(1)
      .then(({ data, error }) => live && setPl(error ? false : (data || [])[0] || null)).catch(() => live && setPl(false));
    return () => { live = false; };
  }, [trip.position_id]);
  if (!pl) return pl === null ? <p className="m">{T("No trade ticket plan is linked to this trade.")}</p> : null;   // false: couldn't read: say nothing
  const p = pl.plan || {}, page = p.page || {};
  const fmt = (v) => (v == null ? "—" : fmtPrice(v));
  const exits = [...new Set((p.orders || []).map((o) => o.stop))];
  return <section className="tdplan">
    <h3><Icon n="ticket" size={16} /> {T("The ticket's plan")} <span className="m">{T("sent {when}", { when: new Date(pl.created_at).toLocaleString(lang(), { dateStyle: "medium", timeStyle: "short" }) })}</span></h3>
    <ul>
      <li>{pl.side === "short" ? T("Short") : T("Long")} · {pl.style === "long" ? T("Long-term") : T("Swing")}{page.risk ? ` · ${T("risk {pct}% of capital", { pct: page.risk })}` : ""}</li>
      <li>{T("Entry: {n} orders, average {avg} if all filled", { n: (p.orders || []).length, avg: fmt(p.avg) })}</li>
      <li>{T("Safety exit: {price}", { price: exits.map(fmt).join(" · ") })}</li>
      <li>{p.tp1 ? T("Take profit 1: {price}{when}", { price: fmt(p.tp1), when: pl.tp1_at ? ` (${T("reached")})` : "" }) : T("No take profit 1: trailing only")}</li>
      {page.loss != null && <li>{T("Planned loss at the safety exit: {usd}", { usd: usd(page.loss) })}</li>}
    </ul>
  </section>;
}
