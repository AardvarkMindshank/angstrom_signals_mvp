import React, { useEffect, useMemo, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import Mic from "../../components/Mic.jsx";
import { T, lang } from "../../lib/i18n.js";
import { supabase, me, mineKey } from "../../lib/supabase.js";
import { closes, connections } from "../../lib/api.js";
import { watchlists, keyFor } from "../../lib/assets.js";
import { price as fmtPrice, pct, tone, usd } from "../../lib/format.js";
import { portfolioDays, portfolioNow } from "../../lib/journal.js";
import ValueChart from "../../components/ValueChart.jsx";
import { journalDays, saveJournalDay, tradesByDay, readingsOn, heldOn, todayIn, shiftDay, mondayOf, blankDay, PLAN_MAX, tradedOn, tradingDay, checkedIn, lastTradingDay, streak } from "../../lib/journal.js";
import { Video, Outlook, Passage } from "../snapshot/Snapshot.jsx";
import { Rich } from "../../components/Navigator.jsx";
import { Logo, assetHref } from "../../components/Search.jsx";
import { tickerOf, useLogos } from "../../components/Fold.jsx";
import { names as platformNames } from "../tradelog/Connections.jsx";
import { plans as loadPlans, planKey, heldDays, ranPast } from "../../lib/plans.js";
import { PURPOSE, PurposeIcon, PlanSheet, outLabel } from "./Purpose.jsx";
import { Face, MOODS, TAGS, NEXT_STATE, STATE_WORD, STATE_ICON, dayState, tradeName } from "./parts.jsx";
import Pill from "../../components/Pill.jsx";
import { sentimentHistory, onDay, localDay } from "../../lib/sentimentHistory.js";
import { useSwitch } from "../../components/Switch.jsx";
import { trendTone, toneColour, lineChange } from "../../lib/trend.js";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";
import { extra } from "../../lib/store.js";
import { notSaved } from "../../lib/account.js";

// 📔 Journal › Daily log (29 Nov 2026, approved mock-up B): one day. The week strip picks the day; then the morning (the
// day's video, Morning Outlook and Passage Plan, and the member's own course), the market that day, the trades opened
// and closed that day (from the Trade log), and the check-in (mood, each course point kept or not, a few tags, a note,
// by voice too). Beside it: this week's trading days at a glance and the run of trading days journaled.
// One visit a day (1 Dec 2026): today's page starts with the check-in on the last trading day, if it's still to do,
// then today's course. The Journal counts trading days only (lib/days.js); a day can be marked traded or not.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const monthLabel = (d) => new Intl.DateTimeFormat(loc(), { month: "short", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const dayLabel = (d) => new Intl.DateTimeFormat(loc(), { weekday: "short", day: "numeric", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const shortDay = (d) => new Intl.DateTimeFormat(loc(), { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
// The two check-ins' dates, written the same way: "Tuesday, Oct 6" (Angus, 3 Dec 2026)
const checkDay = (d) => new Intl.DateTimeFormat(lang, { weekday: "long", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const longDay = (d) => new Intl.DateTimeFormat(loc(), { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const clock = (iso, zone) => { try { return new Intl.DateTimeFormat(loc(), { hour: "2-digit", minute: "2-digit", timeZone: zone }).format(new Date(iso)); } catch (e) { return ""; } };
const REGIME = () => ({ trending_up: [T("Trending up"), "up"], trending_down: [T("Trending down"), "down"], trending_mixed: [T("Trending, mixed"), "side"],
  ranging: [T("Ranging"), "side"], transitional: [T("Transitional"), "side"] });
const ARROW = { up: "arrow-up-right", down: "arrow-down-right", side: "arrow-right" };

// A check-in being written is kept as what the member changed, on top of the day as stored: {mood, note, tags: {tag: on}, s: {point: kept or not}}.
// So a note or tag saved on another device is never wiped by a form that was opened before it arrived (1 Jan 2027). It is kept for each day while
// the app is open, so a look at another day or tab never loses it.
const half = { get: (day) => { try { return JSON.parse(sessionStorage.getItem(mineKey("mn_checkin_" + day))) || {}; } catch (e) { return {}; } },
  set: (day, k) => { try { if (Object.keys(k).length) sessionStorage.setItem(mineKey("mn_checkin_" + day), JSON.stringify(k)); else sessionStorage.removeItem(mineKey("mn_checkin_" + day)); } catch (e) { /* private window */ } } };
const blanks = {}, NONE = (d) => (blanks[d] = blanks[d] || blankDay(d));                // the same empty day each time it is asked for
const withEdits = (d, e) => ({ ...d, ...("mood" in e ? { mood: e.mood } : {}), ...("note" in e ? { note: e.note } : {}),
  tags: [...(d.tags || []).filter((t) => !e.tags || e.tags[t] !== false), ...Object.keys(e.tags || {}).filter((t) => e.tags[t] && !(d.tags || []).includes(t))],
  plan: (d.plan || []).map((p) => (e.s && p.t in e.s ? { ...p, s: e.s[p.t] } : p)) });
const editsOf = (row, d) => {
  const e = {}, had = d.tags || [], has = row.tags || [], tags = {}, s = {};
  if ((row.mood || null) !== (d.mood || null)) e.mood = row.mood || null;
  if ((row.note || "") !== (d.note || "")) e.note = row.note || "";
  for (const t of new Set([...had, ...has])) if (had.includes(t) !== has.includes(t)) tags[t] = has.includes(t);
  for (const p of row.plan || []) { const q = (d.plan || []).find((x) => x.t === p.t); if (q && (q.s || null) !== (p.s || null)) s[p.t] = p.s || null; }
  if (Object.keys(tags).length) e.tags = tags;
  if (Object.keys(s).length) e.s = s;
  return e;
};
function useCheckIn(day, stored, known) {
  const [cur, setCur] = useState({ day: null, e: {} });
  const e = cur.day === day ? cur.e : half.get(day), keep = (x) => { half.set(day, x); setCur({ day, e: x }); };
  const row = withEdits(stored, e);
  useEffect(() => { if (!known) return; const left = editsOf(row, stored); if (JSON.stringify(left) !== JSON.stringify(e)) keep(left); }, [day, stored, known]);      // what is stored now is no longer an edit
  // once saved as r: only what was changed after it was sent is still an edit
  const settled = (r, sent, latest) => keep(editsOf(withEdits(r, editsOf(latest, sent)), r));
  return [row, (next) => keep(editsOf(next, stored)), settled];
}

export default function DailyLog({ account, day: asked }) {
  const zone = account.zone;
  const today = todayIn(zone);
  const day = asked && asked <= today ? asked : today;
  const [shownDay, goDay, dayPending] = useSwitch(day);           // ⚡ the pressed day lights up at once
  const go = (d) => goDay(d, d === today ? "journal/day" : `journal/day/${d}`);
  const monday = mondayOf(day), sunday = shiftDay(monday, 6);
  const week = useMemo(() => Array.from({ length: 7 }, (_, i) => shiftDay(monday, i)), [monday]);

  const [days, setDays] = useState(null);           // journal rows by day, the last 90 days and this week
  const [trades, setTrades] = useState({});         // trades by day, the same days
  const [conns, setConns] = useState([]);
  const [market, setMarket] = useState(null);
  const [written, setWritten] = useState(null);
  const [have, setHave] = useState(null);           // the first day read
  const [plans, setPlans] = useState({});
  const [sheet, setSheet] = useState(null);          // the trade whose purpose is being set
  const [done, setDone] = useState(null);            // the trading day just checked in on this morning
  // 💼 the portfolio's value at each close this week (portfolio_daily) and now (7 Dec 2026)
  const [pf, setPf] = useState({ rows: [], now: null });
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);      // the days couldn't be read: nothing can be saved over them (1 Jan 2027)
  useEffect(() => {
    let live = true;
    Promise.all([extra(portfolioDays(week[0], week[6]), []), week.includes(today) ? extra(portfolioNow()) : null])
      .then(([rows, now]) => live && setPf({ rows, now }));
    return () => { live = false; };
  }, [monday]);
  useEffect(() => { extra(connections().then(setConns)); extra(loadPlans().then(setPlans)); }, []);
  useEffect(() => {
    let live = true;
    const from = monday < shiftDay(today, -90) ? monday : shiftDay(today, -90);
    const to = sunday > today ? sunday : today;
    // both arrive together, so a day is never shown as a day off before its trades are in
    Promise.all([journalDays(from, to), tradesByDay(from, to, zone)])
      .then(([d, t]) => { if (live) { setTrades(t); setDays(d); setHave(from); setBad(null); } }, async (e) => { const w = await whyFailed(e); if (live) setBad(w); });
    return () => { live = false; };
  }, [monday, round]);
  const ready = !!days && !!have && day >= have;                // this week's days are in: until then nothing can be written over them
  const dayRow = (days && days[day]) || NONE(day), [row, draft, settled] = useCheckIn(day, dayRow, ready);
  const saved = (d) => (r) => setDays((all) => ({ ...all, [d]: r }));
  // The Passage Plan written by the Navigator that day, as the Logbook shows it.
  useEffect(() => {
    let live = true; setWritten(null);
    (async () => {
      try {
        const u = await me();
        const { data } = await supabase.from("navigator_logbook").select("day, body, created_at").eq("owner_id", u.user.id).eq("kind", "passage_plan")
          .eq("day", day).order("created_at", { ascending: false }).limit(1);
        if (live && data && data[0] && data[0].body) setWritten(data[0].body);
      } catch (e) { /* none */ }
    })();
    return () => { live = false; };
  }, [day]);

  const ofDay = trades[day] || { opened: [], closed: [] };
  const cards = useMemo(() => {
    const seen = new Map();
    ofDay.opened.forEach((t) => seen.set((t.live ? "p" : "t") + t.id, { t, opened: true, closed: false }));
    ofDay.closed.forEach((t) => { const k = "t" + t.id; seen.set(k, { t, opened: seen.has(k), closed: true }); });
    return [...seen.values()].sort((a, b) => String(a.closed ? a.t.closed_at : a.t.opened_at).localeCompare(String(b.closed ? b.t.closed_at : b.t.opened_at)));
  }, [trades, day]);

  // The market that day, in three plain sections: MarketNavi's reading for each traded asset (on its trade card),
  // open positions held that day but not traded, and the top of the watchlist (six: three of each kind when both
  // watchlists have assets). Each is crypto first, then equities, by name.
  useEffect(() => {
    let live = true; setMarket(null);
    (async () => {
      const names = new Map(), fulls = new Map();
      cards.forEach(({ t }) => { if (t.asset_key && !names.has(t.asset_key)) names.set(t.asset_key, tradeName(t)); });
      const traded = [...names.keys()];
      const held = [];
      try {
        (await heldOn(day, zone)).forEach((t) => { if (t.asset_key && !names.has(t.asset_key)) { names.set(t.asset_key, tradeName(t)); held.push(t.asset_key); } });
      } catch (e) { /* no trades */ }
      const watch = [];
      try {
        const w = await watchlists();
        // equities by ticker like the crypto (AAPL, not Apple), the full name on hover
        const of = (kind, list) => Object.entries(list || {}).map(([id, name]) => [keyFor(kind, id), kind === "equity" ? String(id).toUpperCase() : tickerOf(String(name || id)), String(name || id)]).filter(([k]) => !names.has(k));
        const c = of("crypto", w.crypto), e = of("equity", w.equity);
        const nc = c.length && e.length ? Math.max(3, 6 - e.length) : 6;
        [...c.slice(0, nc), ...e.slice(0, 6 - Math.min(nc, c.length))].forEach(([k, n, f]) => { names.set(k, n); fulls.set(k, f); watch.push(k); });
      } catch (e) { /* no watchlist */ }
      const keys = [...traded, ...held.slice(0, 40), ...watch];
      const [got, hist] = await Promise.all([extra(readingsOn(day, keys), {}), extra(sentimentHistory(keys), {})]);
      // 📰 each asset's news sentiment that day (the last score on or before it, if within a week)
      const mood = (k) => { const p = onDay(hist[k], day); return p && localDay(p.at) >= shiftDay(day, -7) ? p.v : null; };
      const item = (k) => ({ key: k, name: names.get(k), full: fulls.get(k), r: got[k] || null, mood: mood(k) });
      if (live) setMarket({ traded: Object.fromEntries(traded.map((k) => [k, item(k)])), held: held.slice(0, 40).map(item), watch: watch.filter((k) => got[k]).map(item) });
    })();
    return () => { live = false; };
  }, [day, cards.length]);
  const readOf = (market && market.traded) || {};
  const pfRow = pf.rows.find((r) => r.day === day) || null;

  // the chosen day kept in sight when the strip scrolls sideways (phones)
  const strip = useRef(null);
  useEffect(() => {
    const el = strip.current && strip.current.querySelector(".jwday.on");
    if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [shownDay, days === null]);
  if (days === null) return bad ? <Failed what={T("Your journal couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} /> : <div className="empty">{T("Loading…")}</div>;

  const label = platformNames(conns);
  const isFuture = (d) => d > today;
  const traded = tradedOn(trades), since = shiftDay(today, -90);
  const stored = (d) => days[d] || NONE(d);
  // This morning's first step: the check-in on the last trading day (two weeks back at most), while it's still to do.
  const last = day === today ? lastTradingDay(days, traded, today, shiftDay(today, -14)) : null;
  const due = last && !checkedIn(days[last]) ? last : null;
  return (
    <>
      {bad && <Failed what={T("This week couldn't be read.")} why={bad} again={() => setRound((n) => n + 1)} />}
      <div className="jtoprow">
      <div className="jweekcol">
      <div className="jweekbar">
        <button type="button" className="jtodaypill" disabled={shownDay === today} onClick={() => go(today)}
          title={T("Jump to today")} aria-label={T("Jump to today")}>{T("Today")}<Icon n="arrow-right" size={14} tone={false} /></button>
      </div>
      <div className="jweek" ref={strip} role="group" aria-label={T("Week")}>
        <button type="button" className="jwarrow" onClick={() => go(shiftDay(day, -7))} aria-label={T("The week before")} title={T("The week before")}><Icon n="chevron-left" size={16} /></button>
        {week.map((d) => {
          const r = days[d], st = dayState(r), n = (trades[d] ? new Set([...trades[d].opened, ...trades[d].closed].map((t) => (t.live ? "p" : "t") + t.id)).size : 0);
          const td = !isFuture(d) && tradingDay(r, traded(d)), todo = td && d < today && !checkedIn(r);
          const tip = isFuture(d) ? "" : !td ? T("Day off: no trades and no course") : todo ? T("Traded, not checked in yet") : "";
          return (
            <button key={d} type="button" disabled={isFuture(d)} onClick={() => go(d)} aria-current={d === shownDay ? "date" : undefined}
              className={`jwday s-${st || "none"}${d === shownDay ? " on" : ""}${!isFuture(d) && !td ? " off" : ""}${todo ? " due" : ""}`}
              aria-label={[longDay(d), tip].filter(Boolean).join(", ")} title={[longDay(d), tip].filter(Boolean).join(" · ")}>
              <span className="jwlabel">{dayLabel(d)}<span className="jwmonth">{monthLabel(d)}</span></span>
              <span className={r && r.mood ? "jwface" : "jwface none"}><Face mood={r && r.mood ? r.mood : 3} size={30} stroke={1.8} label={r && r.mood ? MOODS()[r.mood - 1] : undefined} /></span>
              <span className="jwdots">{Array.from({ length: Math.min(n, 6) }, (_, i) => <i key={i} />)}</span>
            </button>
          );
        })}
        <button type="button" className="jwarrow" disabled={sunday >= today} onClick={() => go(shiftDay(day, 7) > today ? today : shiftDay(day, 7))} aria-label={T("The week after")} title={T("The week after")}><Icon n="chevron-right" size={16} /></button>
      </div>
      <WeekValue strip={strip} week={week} pf={pf} today={today} shown={shownDay} go={go} />
      </div>
        <WeekRing week={week} days={days} today={today} traded={traded} run={streak(days, traded, today, since)} />
      </div>

      <div className={"jdaywrap" + (dayPending ? " switching" : "")}>
        <div className="jmain">
          {due && <MorningCheckIn key={due} day={due} stored={stored(due)} trades={trades[due]} auto={traded(due)} zone={zone}
            onSaved={(r) => { saved(due)(r); if (r.checked_in_at) setDone(due); }} />}
          {!due && done && day === today && <p className="jdone" role="status"><Icon n="circle-check" size={18} tone={false} />{T("Checked in on {day}. Now chart today's course.", { day: shortDay(done) })}</p>}
          {/* the Morning Outlook and Passage Plan first: read them before charting the day's course (Angus, 4 Dec 2026) */}
          <details className="jlisten">
            <summary><span className="jlistenicon"><Icon n="headphones" size={20} tone={false} /></span>{T("Morning Outlook and Passage Plan: watch, listen or read")}<Icon n="chevron-down" size={18} /></summary>
            <div className="snaptop logtop">
              <Video account={account} day={day} key={"v" + day} />
              <Outlook day={day} />
              <Passage account={account} day={day} written={written ? <Rich text={written} /> : null} key={"p" + day} />
            </div>
            {["pro", "elite"].includes(account.plan) && <p className="sub" style={{ margin: 0 }}><Icon n="mic" size={16} /> {T("Listen in a podcast app:")} <a className="linkish" href="#settings/logbook">{T("get the feed links in ⚙️ Settings")} ›</a></p>}
          </details>
          <section className="jmorning" aria-label={T("Morning")}>
            {ready ? <PlanBox stored={dayRow} day={day} step={due ? 2 : 0} onSaved={saved(day)} /> : <div className="empty">{bad ? "—" : T("Loading…")}</div>}
          </section>

          <section className="jsec">
            <div className="jsechead"><h2>{T("Your trades this day")}</h2><span className="m">{T("From the Trade log")}</span></div>
            {!conns.length ? <p className="sub">{T("Connect a trading platform in the Trade log and your trades show here by day.")} <a className="linkish" href="#journal/trades">{T("Open the Trade log")} ›</a></p>
              : !cards.length ? <p className="sub">{T("No trades opened or closed this day.")}</p>
              : (
                <ByKind items={cards} keyOf={(c) => c.t.asset_key} nameOf={(c) => tradeName(c.t)} render={(list) => (
                  <div className="jtrades">
                    {list.map((c) => <TradeTile key={(c.t.live ? "p" : "t") + c.t.id} c={c} day={day} zone={zone} where={label[c.t.connection_id]}
                      plan={plans[planKey(c.t)]} onPlan={() => setSheet(c.t)} read={readOf[c.t.asset_key]} />)}
                  </div>
                )} />
              )}
            {sheet && <PlanSheet trade={sheet} plan={plans[planKey(sheet)]} zone={zone} where={label[sheet.connection_id]} onClose={() => setSheet(null)}
              onSaved={(r) => { setPlans((m) => { const n = { ...m }; if (r) n[planKey(r)] = r; else delete n[planKey(sheet)]; return n; }); setSheet(null); }} />}
          </section>

          {market && market.held.length > 0 && (
            <section className="jsec">
              <div className="jsechead"><h2>{T("Open positions")}</h2><span className="m">{T("Held this day but not traded: MarketNavi's daily reading of each, and its news sentiment that day.")}</span></div>
              <HeldSum row={pfRow} now={day === today ? pf.now : null} day={day} />
              <ByKind items={market.held} keyOf={(m) => m.key} nameOf={(m) => m.name} render={(list) => <div className="jmarket">{list.map((m) => <MarketTile key={m.key} m={m} worth={pfRow && pfRow.by_asset ? pfRow.by_asset[m.key] : null} />)}</div>} />
            </section>
          )}

          {market && market.watch.length > 0 && (
            <section className="jsec">
              <div className="jsechead"><h2>{T("Your watchlist")}</h2><span className="m">{T("The top of your watchlist: MarketNavi's daily reading of each, and its news sentiment that day.")}</span></div>
              <ByKind items={market.watch} keyOf={(m) => m.key} nameOf={(m) => m.name} render={(list) => <div className="jmarket">{list.map((m) => <MarketTile key={m.key} m={m} />)}</div>} />
            </section>
          )}

          <AgainstPlan trades={trades} plans={plans} />

          {ready && <CheckIn key={day} row={row} setRow={draft} settled={settled} day={day} today={today} future={isFuture(day)} stored={dayRow} auto={traded(day)} onSaved={saved(day)} />}
        </div>

      </div>
    </>
  );
}

// The day's plan, as the mock-up's Passage Plan card: your points for the day (typed or said), which the check-in
// ticks against. The day's date heads it; step 2 of the morning when the last trading day's check-in comes first.
// Saves on top of the day as stored, so a half-done check-in below isn't saved with it.
function PlanBox({ stored, day, step, onSaved }) {
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  const plan = stored.plan || [];
  const save = async (next) => {
    setMsg("");
    try { onSaved(await saveJournalDay(stored, { ...stored, plan: next }, false)); setMsg(T("Saved.")); setTimeout(() => setMsg(""), 2500); return true; }
    catch (e) { setMsg(T("Could not save. Please try again.")); return false; }
  };
  // The words stay in the box until they are saved, so nothing typed is lost if the save fails.
  const add = async (e) => { e.preventDefault(); const t = text.trim(); if (!t || plan.length >= PLAN_MAX) return; if (await save([...plan, { t, s: null }])) setText(""); };
  return (
    <section className="jcheck jpre">
      <div className="jsechead">{step ? <b className="jstep">{step}</b> : <span className="jmoon"><Icon n="sunrise" size={18} tone={false} /></span>}
        <h2>{T("Your Pre-Trading Check-in: {day}", { day: checkDay(day) })}</h2>
        <span className="m">{T("Your course for the day: the points your Post-Trading Check-in ticks against.")}</span></div>
      {plan.length > 0 && (
        <span className="jpoints">
          {plan.map((p, i) => (
            <span key={i} className="jpoint"><span className="jpdot"><Icon n="target" size={12} tone={false} /></span>{p.t}
              <button type="button" className="ghost icon" onClick={() => save(plan.filter((_, j) => j !== i))} aria-label={T("Remove this point")} title={T("Remove this point")}><Icon n="x" size={13} tone={false} /></button>
            </span>
          ))}
        </span>
      )}
      {plan.length < PLAN_MAX && (
        <form className="jnoterow" onSubmit={add}>
          <Mic value={text} onChange={setText} max={160} size={26} big />
          <label className="jnotebox">{T("Type or say a point for your course")}
            <input type="text" value={text} maxLength={160} onChange={(e) => setText(e.target.value)} enterKeyHint="done"
              placeholder={plan.length ? T("Another point") : T("e.g. Buy SOL only near its 50-day average")} />
          </label>
          <button type="submit" className="primary jsave" disabled={!text.trim()}>{T("Add")}</button>
        </form>
      )}
      {msg && <span className="jppfoot" role="status">{msg}</span>}
    </section>
  );
}

// "Bought 158.40 at 09:14": whole sentences, so each language can order the words its own way.
function footLine(kind, p, time, amount) {
  // with the money put in, when it's known (Angus, 3 Dec 2026): "Bought $500 at 1.25, 08:10 PM"
  if (amount != null && p != null && (kind === "bought" || kind === "short")) return kind === "bought"
    ? T("Bought {amount} at {price}, {time}", { amount, price: p, time }) : T("Sold short {amount} at {price}, {time}", { amount, price: p, time });
  if (p == null) return { bought: T("Bought at {time}", { time }), short: T("Sold short at {time}", { time }), sold: T("Sold at {time}", { time }), back: T("Bought back at {time}", { time }) }[kind];
  return { bought: T("Bought at {price}, {time}", { price: p, time }), short: T("Sold short at {price}, {time}", { price: p, time }),
    sold: T("Sold at {price}, {time}", { price: p, time }), back: T("Bought back at {price}, {time}", { price: p, time }) }[kind];
}

// One trade of the day: what it was, the price around that day, when and at what, and how it went.
// Crypto first, then equities, each sorted by name; a small label over each kind only when both are there.
function ByKind({ items, keyOf, nameOf, render }) {
  const sorted = (list) => [...list].sort((a, b) => String(nameOf(a)).localeCompare(String(nameOf(b))));
  const crypto = sorted(items.filter((x) => String(keyOf(x) || "").startsWith("Crypto|")));
  const equity = sorted(items.filter((x) => !String(keyOf(x) || "").startsWith("Crypto|")));
  if (!crypto.length || !equity.length) return render(crypto.length ? crypto : equity);
  return (
    <div className="jbykind">
      <h3 className="jkindhead">{T("Crypto")}</h3>{render(crypto)}
      <h3 className="jkindhead">{T("Equities")}</h3>{render(equity)}
    </div>
  );
}

// One asset's tile: MarketNavi's reading that day, and its news sentiment on the right.
function MarketTile({ m, worth }) {
  const [word, way] = m.r ? readWord(m.r) : [T("No reading that day"), "side"];
  const gain = worth && worth.p ? (worth.v / worth.p - 1) * 100 : null;
  return (
    <a className={"jmk " + way} href={assetHref(m.key, "chart")} title={T("Open {name}", { name: m.full && m.full !== m.name ? `${m.name} · ${m.full}` : m.name })}>
      <span className="jmkicon"><Icon n={ARROW[way]} size={18} tone={false} /></span>
      <span className="jmktext"><b>{m.name}</b><span>{word}</span>
        {worth && <span className="jmkworth" title={T("Worth {v} at that day's close; you paid {p}", { v: usd(worth.v), p: usd(worth.p) })}>
          <b>{usd(worth.v)}</b> {gain != null && <span className={tone(gain)}>{pct(gain, 1)}</span>}</span>}
      </span>
      <span className="jmkside">
        {m.mood != null && <Pill v={m.mood} kind="sent" size="sm" className="jmkmood" title={T("News sentiment that day, -100 to +100")} />}
      </span>
    </a>
  );
}

// MarketNavi's reading in words and its direction: [word, "up" | "down" | "side"]
function readWord(r) {
  return REGIME()[r.regime] || [r.trend > 0 ? T("Trending up") : r.trend < 0 ? T("Trending down") : T("Ranging"), r.trend > 0 ? "up" : r.trend < 0 ? "down" : "side"];
}

function TradeTile({ c, day, zone, where, plan, onPlan, read }) {
  const t = c.t;
  const [pts, setPts] = useState(null);
  const logos = useLogos([t.asset_key]);
  useEffect(() => { let live = true; if (t.asset_key) closes(t.asset_key).then((rows) => live && setPts(rows)).catch(() => {}); return () => { live = false; }; }, [t.asset_key]);
  const short = t.direction === "short";
  const tag = t.live ? T("Still open") : c.opened && c.closed ? T("Opened and closed") : c.closed ? T("Closed") : T("Opened");
  const at = c.closed ? t.closed_at : t.opened_at;
  const px = c.closed ? t.exit_price : t.entry_price;            // 0 is shown as 0 (an airdrop costs nothing): the facts
  const money = t.live ? t.pnl_usd : t.closed_at ? t.net_result_usd : null;            // the gain or loss in dollars
  const kind = c.closed ? (short ? "back" : "sold") : (short ? "short" : "bought");
  const res = t.live ? (t.invested_usd ? (t.pnl_usd / t.invested_usd) * 100 : null) : t.closed_at ? t.result_pct : null;
  const spark = useMemo(() => {
    if (!pts || pts.length < 5) return null;
    const lo = shiftDay(day, -12), hi = shiftDay(day, 6);
    const w = pts.filter(([d]) => d >= lo && d <= hi);
    if (w.length < 4) return null;
    const vals = w.map((p) => p[1]), min = Math.min(...vals), max = Math.max(...vals);
    const xy = w.map(([d, v], i) => [4 + (i * 232) / (w.length - 1), 50 - ((v - min) / (max - min || 1)) * 44, d]);
    let at2 = xy.findIndex((p) => p[2] >= day); if (at2 < 0) at2 = xy.length - 1;
    return { line: xy.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" "), dot: xy[at2], tone: toneColour(trendTone(lineChange(vals))) };
  }, [pts, day]);
  const inner = (
    <>
      <span className="jttop">
        <Logo a={{ symbol: tradeName(t), key: t.asset_key }} src={logos[t.asset_key]} size={36} />
        <span className="jtname"><b>{tradeName(t)}</b>{where && <span className="m"> {where}</span>}</span>
        <span className={"jttag " + (t.live ? "live" : c.closed ? "closed" : "opened")}>{tag}</span>
      </span>
      <button type="button" className={"jtsub jtpurpose" + (plan ? "" : " add")} onClick={onPlan} title={plan ? T("Change the purpose and plan") : T("Add a purpose")}>
          {plan ? <><PurposeIcon kind={plan.kind} size={13} />{[PURPOSE()[plan.kind][1], plan.take_profit ? T("out at {price}", { price: fmtPrice(plan.take_profit) }) : "", plan.out_days ? T("or in {when}", { when: outLabel(plan.out_days) }) : ""].filter(Boolean).join(" · ")}</>
            : T("No purpose yet: tap to add")}</button>
      {read && read.r && (() => { const [word, way] = readWord(read.r); return (
        <span className={"jtread " + way} title={T("MarketNavi's daily reading and news sentiment that day")}>
          <Icon n={ARROW[way]} size={13} tone={false} /><span>{word}</span>
          {read.mood != null && <Pill v={read.mood} kind="sent" size="sm" title={T("News sentiment that day, -100 to +100")} />}
        </span>); })()}
      {spark && (
        <svg viewBox="0 0 240 56" width="100%" height="56" aria-hidden="true" className="jtspark">
          <polyline points={spark.line} fill="none" stroke={spark.tone} strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
          <circle cx={spark.dot[0]} cy={spark.dot[1]} r="5" fill="var(--ang-surface)" stroke="var(--ang-text)" strokeWidth="2.5" />
        </svg>
      )}
      <span className="jtfoot"><span>{footLine(kind, px != null ? fmtPrice(px) : null, clock(at, zone), !c.closed && t.invested_usd != null ? usd(t.invested_usd) : null)}
        {t.live && t.invested_usd != null ? <><br />{T("Worth {value} now", { value: usd(t.invested_usd + (t.pnl_usd || 0)) })}</> : null}</span>
        <span className="jtres"><b className={tone(res)}>{res == null ? "" : pct(res, 1)}</b>{money != null && <span className={tone(money)}>{(money > 0 ? "+" : "") + usd(money)}</span>}</span></span>
    </>
  );
  // The whole card opens the trade's own page; the purpose line above it opens the "What's it for?" sheet.
  return <div className={"jtrade" + (plan ? "" : " nopurpose")}><a className="jtfill" href={`#journal/trades/trade/${(t.live ? "p" : "t") + t.id}`} aria-label={T("Open {name}", { name: tradeName(t) })} />{inner}</div>;
}

// "Did you trade this day?": worked out from the day's trades and course, or the member's own say. A second tap on
// their choice hands it back to the app. Saves on its own, on top of the day as stored.
function TradedMark({ stored, auto, onSaved }) {
  const [busy, setBusy] = useState(false);
  const mine = stored.traded === true || stored.traded === false;
  const now = tradingDay(stored, auto);
  const set = async (v) => {
    setBusy(true);
    try { onSaved(await saveJournalDay(stored, { ...stored, traded: stored.traded === v ? null : v }, false)); } catch (e) { notSaved(); }
    setBusy(false);
  };
  return (
    <div className="jtraded">
      <span className="seg" role="group" aria-label={T("Did you trade this day?")}>
        <button type="button" className={"segl" + (now ? " on" : "")} aria-pressed={now} disabled={busy} onClick={() => set(true)}
          title={T("A trading day: it counts in your Journal's numbers")}><Icon n="chart-candlestick" size={15} tone={false} />{T("Traded")}</button>
        <button type="button" className={"segl" + (!now ? " on" : "")} aria-pressed={!now} disabled={busy} onClick={() => set(false)}
          title={T("A day off: it isn't counted, and never breaks your run")}><Icon n="coffee" size={15} tone={false} />{T("Day off")}</button>
      </span>
      <span className="m">{mine ? T("Your choice. Tap it again to let MarketNavi decide.") : T("From your trades and course that day.")}</span>
    </div>
  );
}

// The check-in: how the day felt, each course point kept or not, a few tags, and a note (typed or said). Today's can
// be done this evening or tomorrow morning.
function CheckIn({ row, setRow, settled, day, today, future, stored, auto, onSaved, head }) {
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(row); latest.current = row;
  const set = (patch) => { setRow({ ...row, ...patch }); setMsg(""); };
  const words = STATE_WORD();
  const save = async () => {
    setBusy(true); setMsg("");
    try { const r = await saveJournalDay(stored, row, true); settled(r, row, latest.current); onSaved(r); setMsg(T("Check-in saved.")); }
    catch (e) { setMsg(T("Could not save. Please try again.")); }
    setBusy(false);
  };
  const toggleTag = (k) => set({ tags: row.tags.includes(k) ? row.tags.filter((x) => x !== k) : [...row.tags, k] });
  // "Save changes" waits for a change, as "Add" does (a first check-in can always be saved)
  const shape = (r) => JSON.stringify([r && r.mood != null ? r.mood : null, [...((r && r.tags) || [])].sort(), String((r && r.note) || "").trim(),
    ((r && r.plan) || []).map((p) => p.s || null)]);
  const changed = !row.checked_in_at || shape(row) !== shape(stored);
  return (
    <section className="jcheck">
      {head || <div className="jsechead"><span className="jmoon"><Icon n="sunset" size={18} tone={false} /></span><h2>{T("Your Post-Trading Check-in: {day}", { day: checkDay(day) })}</h2>
        <span className="m">{T("How this day went. Complete it in the evening or the following day to capture your sentiment.")}</span></div>}
      {future ? <p className="sub">{T("The check-in opens on the day.")}</p> : (
        <>
          <TradedMark stored={stored} auto={auto} onSaved={onSaved} />
          <div className="jmoods" role="group" aria-label={T("How was the day?")}>
            {MOODS().map((w, i) => (
              <button key={w} type="button" className={row.mood === i + 1 ? "on" : ""} aria-pressed={row.mood === i + 1} onClick={() => set({ mood: row.mood === i + 1 ? null : i + 1 })}>
                <Face mood={i + 1} size={36} stroke={1.7} />{w}
              </button>
            ))}
          </div>
          {row.plan.length > 0 && (
            <div className="jstates">
              <span className="jlabel">{T("Course points")}</span>
              {row.plan.map((p, i) => (
                <button key={i} type="button" className={"jstate s-" + (p.s || "none")} title={p.s ? words[p.s] : T("Tap to say how it went: kept, partly, not kept")}
                  onClick={() => set({ plan: row.plan.map((q, j) => (j === i ? { ...q, s: NEXT_STATE[q.s || null] } : q)) })}>
                  <span className="jsicon">{p.s ? <Icon n={STATE_ICON[p.s]} size={14} tone={false} /> : null}</span>{p.t}
                  {p.s && <span className="sr">{" · " + words[p.s]}</span>}
                </button>
              ))}
              <span className="m">{T("Tap to cycle: kept, partly, not kept")}</span>
            </div>
          )}
          <div className="jtags">
            {TAGS().map(([k, w, icon, tip]) => (
              <button key={k} type="button" className={row.tags.includes(k) ? "on" : ""} aria-pressed={row.tags.includes(k)} title={tip} onClick={() => toggleTag(k)}>
                <Icon n={icon} size={16} tone={false} />{w}
              </button>
            ))}
          </div>
          <div className="jnoterow">
            <Mic value={row.note} onChange={(v) => set({ note: v })} max={4000} size={26} big />
            <label className="jnotebox">{T("Type or say anything else about your day")}
              <textarea rows={1} maxLength={4000} value={row.note} onChange={(e) => { set({ note: e.target.value }); e.target.style.height = "auto"; e.target.style.height = Math.min(e.target.scrollHeight, 220) + "px"; }} />
            </label>
            <button type="button" className="primary jsave" disabled={busy || !changed} onClick={save}>{row.checked_in_at ? T("Save changes") : T("Save")}</button>
          </div>
          {msg && <span className="m jmsg" role="status">{msg}</span>}
        </>
      )}
    </section>
  );
}

// This morning's first step: the check-in on the last trading day, with that day's trades and how they went. Once it's
// saved (or the day is marked a day off), the page moves on to today's course.
function MorningCheckIn({ day, stored, trades, auto, zone, onSaved }) {
  const [row, setRow, settled] = useCheckIn(day, stored, true);
  const list = useMemo(() => {
    const seen = new Map();
    (trades ? trades.opened : []).forEach((t) => seen.set((t.live ? "p" : "t") + t.id, { t, closed: false }));
    (trades ? trades.closed : []).forEach((t) => seen.set("t" + t.id, { t, closed: true }));
    return [...seen.values()];
  }, [trades]);
  const head = (
    <>
      <div className="jsechead"><b className="jstep">1</b><h2>{T("Check in on {day}", { day: longDay(day) })}</h2>
        <span className="m">{T("Your last trading day. How did it go?")}</span></div>
      {list.length > 0 && (
        <div className="jrvtrades">
          {list.slice(0, 8).map(({ t, closed }) => {
            const res = t.live ? (t.invested_usd ? (t.pnl_usd / t.invested_usd) * 100 : null) : closed ? t.result_pct : null;
            return (
              <a key={(t.live ? "p" : "t") + t.id} className="jrvt" href={`#journal/trades/trade/${(t.live ? "p" : "t") + t.id}`}>
                <span className={"jttag " + (t.live ? "live" : closed ? "closed" : "opened")}>{t.live ? T("Still open") : closed ? T("Closed") : T("Opened")}</span>
                <b>{tradeName(t)}</b><span className="m">{clock(closed ? t.closed_at : t.opened_at, zone)}</span>
                <b className={tone(res)}>{res == null ? "" : pct(res, 1)}</b>
              </a>
            );
          })}
          {list.length > 8 && <span className="m">{T("and {n} more", { n: list.length - 8 })}</span>}
        </div>
      )}
    </>
  );
  return <div className="jmorningcheck"><CheckIn row={row} setRow={setRow} settled={settled} day={day} today="" future={false} stored={stored} auto={auto} head={head}
    onSaved={onSaved} /></div>;
}

// This week's trading days: checked in (and how they went against their course), or still to check in, as one ring.
function WeekRing({ week, days, today, traded, run }) {
  const n = { k: 0, p: 0, n: 0, c: 0, todo: 0 };
  week.forEach((d) => {
    if (d > today || !tradingDay(days[d], traded(d))) return;
    const s = dayState(days[d]);
    if (s && checkedIn(days[d])) n[s] += 1; else n.todo += 1;
  });
  const done = n.k + n.p + n.n + n.c, all = done + n.todo;
  const C = 2 * Math.PI * 44;
  let off = 0;
  const seg = (count, colour) => { const len = all ? (count / all) * C : 0; const el = count ? <circle key={colour} cx="55" cy="55" r="44" fill="none" stroke={colour} strokeWidth="12" strokeDasharray={`${Math.max(0, len - 2)} ${C}`} strokeDashoffset={-off} transform="rotate(-90 55 55)" /> : null; off += len; return el; };
  const rings = [seg(n.k, "#2bb3a5"), seg(n.p, "#c69420"), seg(n.n, "#f0626e"), seg(n.c, "rgba(255,255,255,.7)")];
  return (
    <div className="jring">
      <span className="jringhead">{T("This week's trading days")}</span>
      <div className="jringrow">
        <div className="jringsvg">
          <svg width="110" height="110" viewBox="0 0 110 110" role="img" aria-label={T("{n} of {of} trading days checked in", { n: done, of: all })}>
            <circle cx="55" cy="55" r="44" fill="none" stroke="rgba(255,255,255,.12)" strokeWidth="12" />{rings}
          </svg>
          <div className="jringnum"><b>{all ? done : "—"}</b><span>{all ? T("of {n} checked in", { n: all }) : T("none yet")}</span></div>
        </div>
        <div className="jringkey">
          <span><i style={{ background: "#2bb3a5" }} />{T("Course kept {n}", { n: n.k })}</span>
          <span><i style={{ background: "#c69420" }} />{T("Partly {n}", { n: n.p })}</span>
          <span><i style={{ background: "#f0626e" }} />{T("Not kept {n}", { n: n.n })}</span>
          {n.c > 0 && <span><i style={{ background: "rgba(255,255,255,.7)" }} />{T("Checked in, no course {n}", { n: n.c })}</span>}
          {n.todo > 0 && <span><i style={{ background: "rgba(255,255,255,.25)" }} />{T("To check in {n}", { n: n.todo })}</span>}
        </div>
      </div>
      <div className="jringrun"><Icon n="flame" size={22} tone={false} /><span>{T("{n} trading days in a row journaled", { n: run })}</span></div>
    </div>
  );
}

// This week's trades against their plans: within the plan (or still inside its time), ran past it, or no purpose.
function AgainstPlan({ trades, plans }) {
  const seen = new Map();
  Object.values(trades).forEach((d) => d.opened.forEach((t) => seen.set((t.live ? "p" : "t") + t.id, t)));
  const list = [...seen.values()];
  if (!list.length) return null;
  const n = { in: 0, past: 0, none: 0 };
  list.forEach((t) => { const p = plans[planKey(t)]; if (!p) n.none += 1; else if (ranPast(heldDays(t), p.out_days)) n.past += 1; else n.in += 1; });
  const pc = (k) => `${(n[k] / list.length) * 100}%`;
  return (
    <div className="jagainst">
      <span className="jagt">{T("Trades against your plan")}</span>
      <span className="jagbar"><span className="in" style={{ width: pc("in") }} /><span className="past" style={{ width: pc("past") }} /><span className="none" style={{ width: pc("none") }} /></span>
      <span className="jagkey"><span>{T("{n} in the plan", { n: n.in })}</span><span>{T("{n} ran past", { n: n.past })}</span><span>{T("{n} no purpose", { n: n.none })}</span></span>
    </div>
  );
}

// 💼 The week's value line under the day strip: one point per day at its close, lined up with the day buttons
// (measured), the day shown with a dot, today's point dotted (still moving). Tap a point to open that day.
function WeekValue({ strip, week, pf, today, shown, go }) {
  const box = useRef(null);
  const [xs, setXs] = useState(null);
  useEffect(() => {
    const measure = () => {
      const el = strip.current, me = box.current;
      if (!el || !me) return;
      const left = me.getBoundingClientRect().left, w = me.getBoundingClientRect().width;
      const btns = [...el.querySelectorAll(".jwday")];
      if (btns.length !== 7 || !w) return;
      setXs({ w, at: btns.map((b) => { const r = b.getBoundingClientRect(); return r.left + r.width / 2 - left; }) });
    };
    measure();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(measure) : null;
    if (ro && strip.current) ro.observe(strip.current);
    return () => ro && ro.disconnect();
  }, [strip, week[0]]);
  const by = Object.fromEntries(pf.rows.map((r) => [r.day, r]));
  const pts = [];
  week.forEach((d, i) => {
    const r = d === today && pf.now ? { value_usd: pf.now.value, paid_usd: pf.now.paid, live: true } : by[d];
    if (r && xs) pts.push({ x: xs.at[i], v: r.value_usd, p: r.paid_usd, dot: d === shown, dotted: !!r.live, d });
  });
  const first = pts[0], last = pts[pts.length - 1];
  const change = first && last && first.v ? (last.v / first.v - 1) * 100 : null;
  return (
    <div className="jwvalue" ref={box}>
      {xs && pts.length >= 2 && <>
        <div style={{ height: 46 }}>
          <ValueChart pts={pts} width={xs.w} height={46} pad={6}
            label={T("Value of your open positions at each close this week, from {a} to {b}", { a: usd(first.v), b: usd(last.v) })}
            onPick={(i) => go(pts[i].d)} />
        </div>
        <span className="m jwvsum">{T("Open positions at each close:")} <b>{usd(first.v)} → {usd(last.v)}</b>{last.dotted ? " " + T("(now)") : ""}{change != null && <> · <b className={tone(change)}>{pct(change, 1)}</b></>}
          <span className="jwvkey" title={T("Green where your positions were worth more than you paid for them, red where less. The dashed line is what you paid, so a new buy isn't mistaken for a gain. Crypto closes at 00:00 UTC, shares at their market's close; cash isn't included.")}>ⓘ</span></span>
      </>}
    </div>
  );
}

// 💼 The open positions' total that day, above their cards.
function HeldSum({ row, now, day }) {
  const r = now ? { value_usd: now.value, paid_usd: now.paid, positions: now.n } : row;
  if (!r) return null;
  const gain = r.value_usd - r.paid_usd, p = r.paid_usd ? (r.value_usd / r.paid_usd - 1) * 100 : null;
  return (
    <div className="jheldsum">
      <span><b>{T("{n} open", { n: r.positions })}</b></span>
      <span><b>{usd(r.value_usd)}</b> {now ? T("now") : T("at the close on {day}", { day: longDay(day) })}</span>
      <span><b className={tone(gain)}>{(gain > 0 ? "+" : "") + usd(gain)}{p != null ? ` · ${pct(p, 1)}` : ""}</b> {T("on what you paid ({p})", { p: usd(r.paid_usd) })}</span>
      {row && row.unpriced > 0 && <span className="m">{T("{n} without a stored price, counted at what you paid", { n: row.unpriced })}</span>}
    </div>
  );
}
