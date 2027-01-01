import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { pct, usd, tone, dayMonth } from "../../lib/format.js";
import ValueChart from "../../components/ValueChart.jsx";
import { portfolioDays, portfolioNow, heldBetween } from "../../lib/journal.js";
import { Logo } from "../../components/Search.jsx";
import { useLogos } from "../../components/Fold.jsx";
import { journalDays, tradesByDay, todayIn, shiftDay, monthStart, monthDays, weekdayOf, mondayOf, isDay, dayIn, tradedOn, tradingDay, journaled, checkedIn,
  hasCourse } from "../../lib/journal.js";
import { Face, MOODS, dayState, tradeName } from "./parts.jsx";
import { plans as loadPlans, planKey, heldDays, ranPast } from "../../lib/plans.js";
import { PURPOSE, PurposeIcon, KINDS } from "./Purpose.jsx";
import { useSwitch, linkProps } from "../../components/Switch.jsx";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";
import { extra } from "../../lib/store.js";

// 📔 Journal › Overview (29 Nov 2026, approved mock-up A). The period switch and the month arrows sit in the Journal's
// header (OverviewBar). Then: the latest weekly review, four rings for the period (each against the period before), week
// by week for the last 8 weeks, the month as a calendar beside mood and activity, and your trades over time.
// The numbers count trading days only (1 Dec 2026, lib/days.js): days off are faded on the calendar and never count
// against the member.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const fmt = (opts) => new Intl.DateTimeFormat(loc(), { ...opts, timeZone: "UTC" });
const at = (d) => new Date(d + "T12:00:00Z");
const monthLabel = (d) => fmt({ month: "long", year: "numeric" }).format(at(d));
const monthName = (d) => fmt({ month: "long" }).format(at(d));
const dayShort = (d) => fmt({ day: "numeric", month: "short" }).format(at(d));
const weekdays = () => Array.from({ length: 7 }, (_, i) => fmt({ weekday: "short" }).format(new Date(Date.UTC(2026, 10, 23 + i, 12))));
const PERIODS = () => [["week", T("Week")], ["month", T("Month")], ["quarter", T("Quarter")]];
const between = (a, b) => { const out = []; for (let d = a; d <= b; d = shiftDay(d, 1)) out.push(d); return out; };
const lastOf = (m) => { const all = monthDays(m); return all[all.length - 1]; };

// Which period the address asks for: #journal/overview/<a day in it>/<week|month|quarter> (2 Dec 2026: the arrows
// step by the period picked; weeks run Monday to Sunday, quarters are calendar quarters).
const quarterStart = (d) => `${d.slice(0, 5)}${String(Math.floor((Number(d.slice(5, 7)) - 1) / 3) * 3 + 1).padStart(2, "0")}-01`;
const startOf = (d, period) => (period === "week" ? mondayOf(d) : period === "quarter" ? quarterStart(d) : monthStart(d));
const nextMonth = (m) => monthStart(shiftDay(m, 32));
const prevMonth = (m) => monthStart(shiftDay(m, -1));
// The period that starts n periods away from `start`.
function step(start, period, n) {
  let d = start;
  for (let i = 0; i < Math.abs(n); i += 1) {
    if (period === "week") d = shiftDay(d, n > 0 ? 7 : -7);
    else if (period === "quarter") d = n > 0 ? nextMonth(nextMonth(nextMonth(d))) : prevMonth(prevMonth(prevMonth(d)));
    else d = n > 0 ? nextMonth(d) : prevMonth(d);
  }
  return d;
}
const endOf = (start, period) => (period === "week" ? shiftDay(start, 6) : period === "quarter" ? lastOf(step(start, "month", 2)) : lastOf(start));
function chosen(route, today) {
  const period = ["week", "month", "quarter"].includes(route[3]) ? route[3] : "month";
  const day = isDay(route[2]) && route[2] <= today ? route[2] : today;
  return { start: startOf(day, period), period };
}
const href = (start, period, today) => (start === monthStart(today) && period === "month" ? "#journal" : `#journal/overview/${start}/${period}`);
const yearOf = (d) => d.slice(0, 4);
// "30 Nov – 6 Dec", "December 2026", "Q4 2026" (the week's year only when it isn't this year's)
export function periodName(start, period, today, short) {
  if (period === "month") return short ? fmt({ month: "short", year: "numeric" }).format(at(start)) : monthLabel(start);
  if (period === "quarter") return T("Q{n} {year}", { n: Math.floor((Number(start.slice(5, 7)) - 1) / 3) + 1, year: yearOf(start) });
  const end = shiftDay(start, 6);
  const f = fmt(yearOf(end) === yearOf(today) ? { day: "numeric", month: "short" } : { day: "numeric", month: "short", year: "numeric" });
  return f.formatRange ? f.formatRange(at(start), at(end)) : `${f.format(at(start))} – ${f.format(at(end))}`;
}

// The period's days so far, and the whole period just before it.
function spans(start, period, today) {
  const full = endOf(start, period);
  const end = full < today ? full : today;
  const prevStart = step(start, period, -1);
  return { start, end, full, prevStart, prevEnd: shiftDay(start, -1) };
}

const BEFORE = { week: () => T("The week before"), month: () => T("The month before"), quarter: () => T("The quarter before") };
const AFTER = { week: () => T("The week after"), month: () => T("The month after"), quarter: () => T("The quarter after") };

// ‹ label › with a Today button when away from the current one: the Overview's period, and the calendar's month.
function Stepper({ label, short, back, fwd, home, kind }) {
  return (
    <div className="jstep2">
      <a className="jround" {...back} aria-label={BEFORE[kind]()} title={BEFORE[kind]()}><Icon n="chevron-left" size={16} /></a>
      <span className="jmonth"><span className="jlong">{label}</span><span className="jshort">{short || label}</span></span>
      {fwd ? <a className="jround" {...fwd} aria-label={AFTER[kind]()} title={AFTER[kind]()}><Icon n="chevron-right" size={16} /></a>
        : <span className="jround off" aria-hidden="true"><Icon n="chevron-right" size={16} /></span>}
      {/* always takes its space (hidden when already on today), so the arrows and label never move */}
      {home ? <a className="jtodaybtn" {...home} title={T("Back to today")}>{T("Today")}<Icon n="arrow-right" size={14} /></a>
        : <span className="jtodaybtn hold" aria-hidden="true">{T("Today")}<Icon n="arrow-right" size={14} /></span>}
    </div>
  );
}
const onTap = (fn) => ({ href: "#", role: "button", onClick: (e) => { e.preventDefault(); fn(); } });

export function OverviewBar({ account, route }) {
  const today = todayIn(account.zone);
  const chose = chosen(route, today);
  // ⚡ the period answers first; the figures below follow
  const [pick, go] = useSwitch(`${chose.start}|${chose.period}`);
  const [start, period] = pick.split("|");
  const to = (st, p) => linkProps(`${st}|${p}`, href(st, p, today).slice(1), go);
  const next = step(start, period, 1);
  const now = startOf(today, period);
  // another period keeps you at the same point in time: the one holding the current selection's last day (or today)
  const anchor = endOf(start, period) < today ? endOf(start, period) : today;
  const pickPeriod = (p) => { const st = startOf(anchor, p); go(`${st}|${p}`, href(st, p, today).slice(1)); };
  return (
    <div className="jobar">
      <div className="seg jsegwide" role="group" aria-label={T("Period")}>
        {PERIODS().map(([k, l]) => <a key={k} {...to(startOf(anchor, k), k)} className={"segl" + (period === k ? " on" : "")} aria-current={period === k ? "true" : undefined}>{l}</a>)}
      </div>
      <label className="jsegnarrow">
        <span className="sr">{T("Period")}</span>
        <select value={period} onChange={(e) => pickPeriod(e.target.value)}>
          {PERIODS().map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
        <Icon n="chevron-down" size={14} />
      </label>
      <Stepper kind={period} label={periodName(start, period, today)} short={periodName(start, period, today, true)} back={to(step(start, period, -1), period)}
        fwd={next <= today ? to(next, period) : null} home={start !== now ? to(now, period) : null} />
    </div>
  );
}

export default function Overview({ account, route }) {
  const zone = account.zone;
  const today = todayIn(zone);
  const { start, period } = chosen(route, today);
  const sp = spans(start, period, today);
  // The calendar (and mood beside it) opens on the period's latest month and can be stepped on its own; a new
  // period brings it back in line.
  const base = monthStart(sp.end);
  const [cal, setCal] = useState(base);
  useEffect(() => { setCal(base); }, [base, period]);
  const month = cal;
  // Week by week shows 8 weeks. Looking at one week (6 Dec 2026: a click on a column opens it), the columns stay
  // where they were, ending this week, with the picked one in gold, unless it is older than that, when it ends them.
  const thisMonday = mondayOf(today);
  const wEnd = period === "week" ? (sp.start >= shiftDay(thisMonday, -49) ? shiftDay(thisMonday, 6) : sp.full) : sp.end;
  const weeksFrom = shiftDay(mondayOf(wEnd), -49);                          // 8 weeks, Monday to Sunday
  const ganttFrom = shiftDay(sp.end, -59);                                  // 60 days of trades
  const from = [sp.prevStart, weeksFrom, ganttFrom, month, shiftDay(today, -60)].sort()[0];
  const [days, setDays] = useState(null);
  const [loading, setLoading] = useState(true);     // ⚡ a new period keeps the old figures on screen, dimmed, until the new ones arrive
  const [trades, setTrades] = useState({});
  const [plans, setPlans] = useState({});
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => { extra(loadPlans().then(setPlans)); }, []);
  useEffect(() => {
    let live = true; setLoading(true);
    Promise.all([journalDays(from, today), tradesByDay(from, today, zone)])
      .then(([d, t]) => { if (live) { setDays(d); setTrades(t); setLoading(false); setBad(null); } }, async (e) => { const w = await whyFailed(e); if (live) { setBad(w); setLoading(false); } });
    return () => { live = false; };
  }, [from, round]);
  const failed = bad && <Failed what={T("Your journal couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} />;
  if (days === null && bad) return failed;
  if (days === null) return <div className="empty">{T("Loading…")}</div>;
  const traded = tradedOn(trades);
  // (2 Dec 2026) the Overview looks back over the period picked: today's card and the review card went (the Daily
  // log and the Review tab hold them; a new review shows as a dot on the Review tab).
  return (
    <div className={loading ? "switching" : ""}>
      {failed}
      <PortfolioCard sp={sp} today={today} />
      <Rings days={days} trades={trades} traded={traded} sp={sp} period={period} plans={plans} today={today} />
      {trades.copies > 0 && <p className="m jcopynote"><Icon n="copy" size={14} /> {T("Copied trades aren't counted here: they follow someone else's decisions. You'll find them in the Trade log.")}</p>}
      <WeekByWeek days={days} trades={trades} traded={traded} end={period === "week" ? (wEnd < today ? wEnd : today) : sp.end} plans={plans} today={today}
        pick={period === "week" ? sp.start : null} />
      <div className="jtwo">
        <Calendar days={days} trades={trades} traded={traded} month={month} today={today} setMonth={setCal}
          week={period === "week" ? [sp.start, sp.full] : null} />
        <MoodActivity days={days} trades={trades} month={month} today={today} />
      </div>
      <TradesOverTime from={ganttFrom} end={sp.end} zone={zone} plans={plans} />
      <ResultsByPurpose trades={trades} end={sp.end} plans={plans} />
    </div>
  );
}


// Every distinct trade opened, and every one closed, between two days.
function collect(trades, a, b) {
  const opened = new Map(), closed = new Map();
  Object.entries(trades).forEach(([d, t]) => {
    if (d < a || d > b) return;
    t.opened.forEach((x) => opened.set((x.live ? "p" : "t") + x.id, { ...x, day: d }));
    t.closed.forEach((x) => closed.set("t" + x.id, { ...x, cday: d }));
  });
  return { opened: [...opened.values()], closed: [...closed.values()] };
}

// ---- the rings ----------------------------------------------------------------------------------------------------
function Rings({ days, trades, traded, sp, period, plans, today }) {
  const [open, setOpen] = useState(null);           // the ring whose explanation is shown (a tap on a phone)
  const count = (a, b) => {
    const list = between(a, b);
    const td = list.filter((d) => tradingDay(days[d], traded(d)));
    const answered = td.filter((d) => ["k", "p", "n"].includes(dayState(days[d])));
    const kept = answered.filter((d) => dayState(days[d]) === "k");
    const got = collect(trades, a, b), cl = got.closed;
    return { days: list.length, traded: td.length, journaled: td.filter((d) => journaled(days[d])).length, answered: answered.length, kept: kept.length,
      closed: cl.length, up: cl.filter((x) => x.net_result_usd > 0).length, opened: got.opened.length,
      coursed: got.opened.filter((x) => hasCourse(days[x.day])).length, purposed: got.opened.filter((x) => plans[planKey(x)]).length };
  };
  const now = count(sp.start, sp.end), was = count(sp.prevStart, sp.prevEnd);
  // Every ring reads the same way (1 Dec 2026): the period is named once, above them; each ring says what its two
  // numbers count ("of" what), and the line under it gives the period before in the same words.
  const ongoing = sp.end === today;
  const before = period === "week" ? T("Last week") : period === "quarter" ? T("The quarter before") : monthName(sp.prevStart);
  const title = period === "week" ? (ongoing ? T("This week so far") : T("The week of {day}", { day: dayShort(sp.start) }))
    : period === "quarter" ? (ongoing ? T("This quarter so far") : periodName(sp.start, "quarter", today))
    : ongoing ? T("{month} so far", { month: monthName(sp.start) }) : monthName(sp.start);
  const UNIT = { trading: (n, of) => T("{n} of {of} trading days", { n, of }), days: (n, of) => T("{n} of {of} days", { n, of }),
    checked: (n, of) => T("{n} of {of} days checked in on a course", { n, of }), trades: (n, of) => T("{n} of {of} trades", { n, of }) };
  const ring = (label, unit, sub, key, ofKey, colour, plain) => {
    const n = now[key], of = now[ofKey], pn = was[key], pof = was[ofKey];
    // Green when the share went up, amber when it went down; plain when there is nothing to compare (both empty), or
    // when more isn't better (how many days you trade).
    const better = !plain && of && pof && (n || pn) ? n / of > pn / pof ? true : n / of < pn / pof ? false : null : null;
    return { label, n, of, sub, colour, better, trend: pof ? T("{when}: {what}", { when: before, what: UNIT[unit](pn, pof) }) : T("{when}: none", { when: before }) };
  };
  const rings = [
    ring(T("Trading days journaled"), "trading", T("Of the days you traded: those with a course charted and a check-in."), "journaled", "traded", "var(--acc)"),
    ring(T("Days traded"), "days", T("Of all the days: those you opened or closed a trade of your own, or charted a course."), "traded", "days", "var(--grey)", true),
    ring(T("Course kept"), "checked", T("Of the days you checked in on a course: those it was fully kept."), "kept", "answered", "var(--good)"),
    ring(T("Trades on a course day"), "trades", T("Of the trades you opened: those on a day you'd charted a course."), "coursed", "opened", "#6b5bb5"),
    ring(T("Trades with a purpose"), "trades", T("Of the trades you opened: those given a purpose."), "purposed", "opened", "var(--gold)"),
    ring(T("Closed up"), "trades", T("Of the trades you closed: those closed in profit."), "up", "closed", "#2f6fb3"),
  ];
  const C = 2 * Math.PI * 40;
  return (
    <>
    <div className="jsechead jringshead"><h2>{title}</h2><span className="m">{T("Point at a ring, or tap it, for what it counts.")}</span></div>
    <div className="jrings">
      {/* One row of six (7 Dec 2026, Angus): the ring, its name under it and last period's figure; what it counts on
          hover, or a tap on a phone. */}
      {rings.map((r) => (
        <button key={r.label} type="button" className={"jringtile" + (open === r.label ? " open" : "")} title={r.sub}
          aria-expanded={open === r.label} onClick={() => setOpen(open === r.label ? null : r.label)}>
          <div className="jringsvg96">
            <svg width="84" height="84" viewBox="0 0 96 96" role="img" aria-label={T("{label}: {n} of {of}", { label: r.label, n: r.n, of: r.of })}>
              <circle cx="48" cy="48" r="40" fill="none" stroke="var(--ang-border)" strokeWidth="10" />
              {r.of > 0 && r.n > 0 && <circle cx="48" cy="48" r="40" fill="none" stroke={r.colour} strokeWidth="10" strokeLinecap="round" strokeDasharray={`${(r.n / r.of) * C} ${C}`} transform="rotate(-90 48 48)" />}
            </svg>
            <b>{r.of ? `${r.n}/${r.of}` : "—"}</b>
          </div>
          <b className="jringname">{r.label}</b>
          <span className={"jringtrend " + (r.better == null ? "m" : r.better ? "good" : "jwarn")}>{r.trend}</span>
          {open === r.label && <span className="jringsub m">{r.sub}</span>}
        </button>
      ))}
    </div>
    </>
  );
}

// ---- week by week, the last 8 weeks ------------------------------------------------------------------------------
function WeekByWeek({ days, trades, traded, end, plans, today, pick }) {
  const mondays = Array.from({ length: 8 }, (_, i) => shiftDay(mondayOf(end), (i - 7) * 7));
  const wk = (m) => between(m, shiftDay(m, 6));
  const label = (m) => T("{a} to {b}", { a: dayShort(m), b: dayShort(shiftDay(m, 6)) });
  // one dot per trading day: journaled (a course and a check-in) or not
  const journal = mondays.map((m) => wk(m).filter((d) => d <= end && tradingDay(days[d], traded(d))).map((d) => (journaled(days[d]) ? "y" : "o")));
  const plan = mondays.map((m) => wk(m).filter((d) => d <= end && tradingDay(days[d], traded(d))).map((d) => dayState(days[d])).filter((s) => ["k", "p", "n"].includes(s)));
  const purposed = mondays.map((m) => collect(trades, m, shiftDay(m, 6)).opened.map((x) => (plans[planKey(x)] ? "y" : "o")));
  const timed = mondays.map((m) => collect(trades, m, shiftDay(m, 6)).closed.map((x) => ({ x, p: plans[planKey(x)] })).filter((r) => r.p && r.p.out_days)
    .map((r) => (ranPast(heldDays(r.x), r.p.out_days) ? "r" : "w")));
  const last = pick && mondays.includes(pick) ? mondays.indexOf(pick) : 7;        // the gold column
  // The headline is the newest week shown (the gold column): this week, or, looking back at a past month, the week
  // it ends in. A week with nothing in it says so rather than "0 of 0".
  const which = mondays[last] === mondayOf(today) ? T("this week") : T("week of {day}", { day: dayShort(mondays[last]) });
  const open = (m) => href(m, "week", today);
  const head = (n, of) => ({ now: of ? T("{n} of {of}", { n, of }) : T("None"), share: (of ? Math.round((n / of) * 100) + "% · " : "") + which });
  // A busy week would overflow its column, so a column shows at most CAP dots, in the same mix of colours, with a
  // break at the top and the true number; the hover gives the exact counts.
  const CAP = 15;
  const fit = (l) => {
    if (l.length <= CAP) return { dots: l, over: 0 };
    const kinds = [...new Set(l)], share = kinds.map((k) => [k, (l.filter((x) => x === k).length / l.length) * (CAP - 1)]);
    const got = share.map(([k, v]) => [k, Math.max(v > 0 ? 1 : 0, Math.floor(v))]);
    let left = CAP - 1 - got.reduce((a, [, n]) => a + n, 0);
    share.map(([k, v], i) => [i, v - Math.floor(v)]).sort((a, b) => b[1] - a[1]).forEach(([i]) => { if (left > 0) { got[i][1] += 1; left -= 1; } });
    return { dots: got.flatMap(([k, n]) => Array(Math.max(0, n)).fill(k)), over: l.length };
  };
  const dots = (lists, kinds, unit) => lists.map((l, i) => ({ title: `${label(mondays[i])}: ${l.length} ${unit}` + (l.length ? " (" + Object.entries(kinds).map(([k, v]) => `${l.filter((x) => x === k).length} ${v[1]}`).join(", ") + ")" : ""), ...fit(l), last: i === last }));
  const panels = [
    { label: T("Trading days journaled"), ...head(journal[last].filter((s) => s === "y").length, journal[last].length),
      kinds: { y: ["y", T("journaled")], o: ["o", T("not journaled")] }, cols: dots(journal, { y: [0, T("journaled")], o: [0, T("not journaled")] }, T("trading days")),
      note: T("Every trading day is one dot"), tone: "plain" },
    { label: T("Course kept"), ...head(plan[last].filter((s) => s === "k").length, plan[last].length),
      kinds: { k: ["k", T("kept")], p: ["p", T("partly")], n: ["n", T("not kept")] }, cols: dots(plan, { k: [0, T("kept")], p: [0, T("partly")], n: [0, T("not kept")] }, T("days")),
      note: T("Every trading day with a course answered is one dot"), tone: "plain" },
    { label: T("Trades with a purpose"), ...head(purposed[last].filter((s) => s === "y").length, purposed[last].length),
      kinds: { y: ["y", T("with a purpose")], o: ["o", T("without")] }, cols: dots(purposed, { y: [0, T("with a purpose")], o: [0, T("without")] }, T("trades")),
      note: T("Every trade opened is one dot"), tone: "plain" },
    { label: T("Closed within plan"), ...head(timed[last].filter((s) => s === "w").length, timed[last].length),
      kinds: { w: ["w", T("within plan")], r: ["r", T("ran past its time")] }, cols: dots(timed, { w: [0, T("within plan")], r: [0, T("ran past its time")] }, T("closed trades")),
      note: timed[last].filter((s) => s === "r").length ? T("{n} of {of} ran past their time", { n: timed[last].filter((s) => s === "r").length, of: timed[last].length }) + " · " + which : T("Every closed trade with a time limit is one dot"),
      tone: timed[last].filter((s) => s === "r").length ? "warn" : "plain" },
  ];
  return (
    <section className="jwbw">
      <div className="jsechead"><h2>{T("Week by week")}</h2><span className="m">{T("8 weeks, one column each, the week in focus in gold (tap a column to open that week): one dot per trading day or trade, so every one counts and the mix of colours tells the story.")}</span></div>
      <div className="jwbwgrid">
        {panels.map((p) => (
          <div key={p.label} className="jwbwp">
            <span className="jwbwtop"><span className="m">{p.label}</span><span><b>{p.now}</b> <span className="m">{p.share}</span></span></span>
            <span className="jdotcols">
              {p.cols.map((c, i) => <a key={i} href={open(mondays[i])} title={c.title + " · " + T("Open this week")} aria-label={c.title + " · " + T("Open this week")}
                aria-current={c.last ? "true" : undefined} className={"jdotcol" + (c.last ? " last" : "") + (c.over ? " over" : "")}>{c.dots.map((x, j) => <i key={j} className={"jd-" + x} />)}{c.over ? <b className="jdover">{c.over}</b> : null}</a>)}
            </span>
            {p.kinds && <span className="jdotkey">{Object.entries(p.kinds).map(([k, v]) => <span key={k}><i className={"jd-" + k} />{v[1]}</span>)}</span>}
            {p.note && <span className={"jwbwnote " + p.tone}>{p.note}</span>}
          </div>
        ))}
      </div>
    </section>
  );
}

// ---- the month as a calendar --------------------------------------------------------------------------------------
function Calendar({ days, trades, traded, month, today, setMonth, week }) {
  const [pop, setPop] = useState(null);              // the day whose trades are shown (a tap on a phone)
  useEffect(() => {
    if (!pop) return;
    const close = (e) => { if (!e.target.closest || !e.target.closest(".jcal .tb")) setPop(null); };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, [pop]);
  const all = monthDays(month), lead = weekdayOf(month);
  const STATE_TIP = { k: T("Course kept this day"), p: T("Course partly kept this day"), n: T("Course not kept this day"), c: T("Checked in, no course points"), "": T("No check-in this day"),
    off: T("Day off: no trades and no course"), due: T("Traded, not checked in yet") };
  return (
    <section className="jsec jcalcard">
      <div className="jsechead"><h2>{T("Your month")}</h2><span className="m">{T("Each day: course kept, mood and trades. Tap a day to open it.")}</span></div>
      <Stepper kind="month" label={monthLabel(month)} short={periodName(month, "month", today, true)} back={onTap(() => setMonth(prevMonth(month)))}
        fwd={nextMonth(month) <= today ? onTap(() => setMonth(nextMonth(month))) : null}
        home={month !== monthStart(today) ? onTap(() => setMonth(monthStart(today))) : null} />
      <div className="jcal jcalhead" aria-hidden="true">{weekdays().map((w) => <span key={w}>{w}</span>)}</div>
      <div className="jcal" role="grid" aria-label={monthLabel(month)}>
        {Array.from({ length: lead }, (_, i) => <span key={"b" + i} className="jcell blank" />)}
        {all.map((d) => {
          const r = days[d], future = d > today, td = !future && tradingDay(r, traded(d));
          const off = d < today && !td, due = td && d < today && !checkedIn(r);
          const st = off && !dayState(r) ? "off" : due && !dayState(r) ? "due" : dayState(r);
          const t = trades[d] || { opened: [], closed: [] };
          const items = [...t.opened.map((x) => ({ x, sold: false })), ...t.closed.map((x) => ({ x, sold: true }))];
          const count = new Set(items.map(({ x }) => (x.live ? "p" : "t") + x.id)).size;
          const aria = [dayShort(d), r && r.mood ? MOODS()[r.mood - 1] : "", count ? T("{n} trades", { n: count }) : "", STATE_TIP[st]].filter(Boolean).join(", ");
          return (
            <div key={d} className={`jcell s-${st || "none"}${future ? " future" : ""}${d === today ? " today" : ""}${off ? " off" : ""}${due ? " due" : ""}${week && d >= week[0] && d <= week[1] ? " inweek" : ""}`}>
              {!future && <a className="jcfill" href={`#journal/day/${d}`} aria-label={aria} />}
              <span className="jctop">
                <span className="jcn">{Number(d.slice(8))}</span>
                {count > 0 && (
                  <span className={"tb" + (pop === d ? " open" : "")}>
                    <button type="button" className="jcount" onClick={(e) => { e.stopPropagation(); setPop(pop === d ? null : d); }} aria-expanded={pop === d}
                      aria-label={T("{n} trades on {day}", { n: count, day: dayShort(d) })}>{count}</button>
                    <span className="pop" role="tooltip">
                      <span className="pophead">{`${dayShort(d)} · ${T("{n} trades", { n: count })}`}</span>
                      {items.slice(0, 8).map(({ x, sold }, i) => (
                        <span key={i} className="popitem">
                          <span className={"poptag" + (sold ? "" : " in")}>{sold ? T("Sold") : x.live ? T("Still open") : T("Bought")}</span>
                          <b>{tradeName(x)}</b>
                          <span className="popwhat">{x.direction === "short" ? T("Sell") : T("Buy")}</span>
                          {sold && x.result_pct != null && <b className={x.result_pct >= 0 ? "up" : "down"}>{pct(x.result_pct, 1)}</b>}
                        </span>
                      ))}
                      {items.length > 8 && <span className="popfoot">{T("and {n} more", { n: items.length - 8 })}</span>}
                      <span className="popfoot">{STATE_TIP[st]}</span>
                    </span>
                  </span>
                )}
              </span>
              <span className="jcface">{r && r.mood ? <Face mood={r.mood} size={22} label={MOODS()[r.mood - 1]} /> : null}</span>
            </div>
          );
        })}
      </div>
      <div className="jkey">
        <span><i className="s-k" />{T("Course kept")}</span>
        <span><i className="s-p" />{T("Partly")}</span>
        <span><i className="s-n" />{T("Not kept")}</span>
        <span><i className="s-due" />{T("To check in")}</span>
        <span><i className="s-off" />{T("Day off")}</span>
        <span><Face mood={4} size={16} stroke={2} />{T("Mood: rough to great")}</span>
        <span><b className="jcount small">2</b>{T("Trades")}</span>
      </div>
    </section>
  );
}

// ---- mood and activity, the calendar's month ----------------------------------------------------------------------
function MoodActivity({ days, trades, month, today }) {
  const list = monthDays(month);
  const opened = list.map((d) => new Set(((trades[d] || {}).opened || []).map((x) => (x.live ? "p" : "t") + x.id)).size);
  const top = Math.max(3, ...opened);
  const X = (i) => 5 + i * (410 / (list.length - 1));
  const Y = (m) => 200 - ((m - 1) / 4) * 180;
  const pts = [], tired = [];
  list.forEach((d, i) => { const r = d <= today && days[d]; if (r && r.mood) { pts.push(`${X(i).toFixed(1)},${Y(r.mood).toFixed(1)}`); if ((r.tags || []).includes("tired")) tired.push([X(i), Y(r.mood)]); } });
  const tiredDays = list.filter((d) => days[d] && (days[d].tags || []).includes("tired"));
  const tiredTrades = tiredDays.reduce((n, d) => n + opened[list.indexOf(d)], 0), allTrades = opened.reduce((a, b) => a + b, 0);
  const ticks = [0, 7, 14, 21, list.length - 1].map((i) => list[i]);
  return (
    <section className="jsec jmoodcard">
      <div className="jsechead"><h2>{T("Mood and activity")}</h2><span className="m">{monthLabel(month)}</span></div>
      <svg viewBox="0 0 420 220" width="100%" role="img" aria-label={T("Mood line over trades opened, {month}", { month: monthLabel(month) })} className="jmoodsvg">
        {[20, 80, 140].map((y) => <line key={y} x1="0" y1={y} x2="420" y2={y} stroke="var(--ang-border)" />)}
        <line x1="0" y1="200" x2="420" y2="200" stroke="var(--grey)" strokeOpacity=".5" />
        {opened.map((n, i) => n > 0 && <rect key={i} x={X(i) - 5} y={200 - (n / top) * 120} width="10" height={(n / top) * 120} rx="2" className={days[list[i]] && (days[list[i]].tags || []).includes("tired") ? "jbartired" : "jbaropen"}><title>{`${dayShort(list[i])}: ${T("{n} trades opened", { n })}`}</title></rect>)}
        {pts.length > 1 && <polyline points={pts.join(" ")} fill="none" stroke="var(--gold)" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />}
        {pts.length === 1 && <circle cx={pts[0].split(",")[0]} cy={pts[0].split(",")[1]} r="4" fill="var(--gold)" />}
        {tired.map(([x, y], i) => <circle key={i} cx={x} cy={y} r="5" fill="var(--ang-surface)" stroke="var(--bad)" strokeWidth="2.5" />)}
      </svg>
      <div className="jaxis">{ticks.map((d) => <span key={d}>{dayShort(d)}</span>)}</div>
      <div className="jkey">
        <span><i className="jkline" />{T("Mood")}</span>
        <span><i className="jkbar" />{T("Trades opened")}</span>
        <span><i className="jkring" />{T("Tagged Tired")}</span>
      </div>
      {!pts.length && <p className="sub" style={{ margin: 0 }}>{T("The mood line fills in as you check in on your trading days.")}</p>}
      {tiredDays.length > 0 && allTrades > 0 && <div className="jinsight">{T("Tired days held {t} of the {all} trades you opened, on {d} days.", { t: tiredTrades, all: allTrades, d: tiredDays.length })}</div>}
    </section>
  );
}

// ---- your trades over time, the last 60 days ---------------------------------------------------------------------
// Every trade held at some point in the 60 days, not only those opened in them (7 Dec 2026: positions opened earlier
// and still open had gone missing). One opened before the span runs in from the left edge, faded. Up to 10 shown:
// open ones first, then the most recently closed.
const GANTT_ROWS = 10;
function TradesOverTime({ from, end, zone, plans }) {
  const [held, setHeld] = useState(null);
  useEffect(() => {
    let live = true;
    heldBetween(from, end, zone).then((l) => { if (live) setHeld(l); }).catch(() => { if (live) setHeld([]); });
    return () => { live = false; };
  }, [from, end, zone]);
  const all = (held || []).slice().sort((a, b) => (b.live - a.live) || String(b.closed_at || "").localeCompare(String(a.closed_at || ""))
    || String(b.opened_at).localeCompare(String(a.opened_at)));
  const rows = all.slice(0, GANTT_ROWS).sort((a, b) => String(a.opened_at).localeCompare(String(b.opened_at)));
  const more = all.length - rows.length;
  const logos = useLogos(rows.map((r) => r.asset_key));
  const last = shiftDay(from, 59);
  const span = 60, pos = (d) => `${(Math.max(0, Math.min(span, (at(d) - at(from)) / 864e5)) / span) * 100}%`;
  const ticks = [0, 15, 30, 45, 59].map((i) => shiftDay(from, i));
  if (!rows.length) return null;
  const outlines = rows.some((t) => { const p = plans[planKey(t)]; return p && p.out_days; });
  return (
    <section className="jsec jgantt">
      <div className="jsechead"><h2>{T("Your trades, last 60 days")}</h2>
        <span className="m">{outlines ? T("The outline is how long you planned to hold; the bar is how long you did.")
          : T("Each bar runs from the day you opened a trade to the day you closed it, or to today if it's still open.")}</span></div>
      {rows.map((t) => {
        const o = t.day, c = t.closed_at ? dayIn(t.closed_at, zone) : end;
        const early = o < from;
        const live = t.live || !t.closed_at;
        const res = live ? (t.live && t.invested_usd ? (t.pnl_usd / t.invested_usd) * 100 : null) : t.result_pct;
        const left = pos(o), width = `max(4px, calc(${pos(c > end ? end : c)} - ${left}))`;
        const p = plans[planKey(t)], pe = p && p.out_days ? shiftDay(o, p.out_days) : null;
        const planW = pe && pe >= from ? `calc(${pos(pe > last ? last : pe)} - ${left})` : null;
        return (
          <a key={(t.live ? "p" : "t") + t.id} className="jgrow" href={early ? `#journal/trades/trade/${(t.live ? "p" : "t") + t.id}` : `#journal/day/${o}`}
            title={`${tradeName(t)} · ${T("opened {d}", { d: dayShort(o) })}${t.closed_at ? " → " + dayShort(c) : ""}`}>
            <span className="jgname">{p ? <span className="jgpi"><PurposeIcon kind={p.kind} size={15} /></span> : <Logo a={{ symbol: tradeName(t), key: t.asset_key }} src={logos[t.asset_key]} size={28} />}<b>{tradeName(t)}</b><span className="m">{p ? PURPOSE()[p.kind][1] : t.direction === "short" ? T("Sell") : T("Buy")}</span></span>
            <span className="jgtrack">{planW && <span className="jgplan" style={{ left, width: planW }} />}<span className={"jgbar" + (live ? " live" : res >= 0 ? " up" : " down") + (early ? " early" : "")} style={{ left, width }} /></span>
            <b className={"jgres" + (live ? " m" : res >= 0 ? " good" : " bad")}>{live ? T("open") : res == null ? "—" : pct(res, 1)}</b>
          </a>
        );
      })}
      <div className="jgrow jgaxis"><span /><span className="jaxis">{ticks.map((d, i) => <span key={d}>{i === 4 && d >= end ? T("Today") : dayShort(d)}</span>)}</span><span /></div>
      {(more > 0 || rows.some((t) => t.day < from)) && <p className="m jgnote">
        {rows.some((t) => t.day < from) && T("A faded start means the trade was opened before {d}.", { d: dayShort(from) })}
        {more > 0 && <> <a className="linkish" href="#journal/trades">{T("{n} more in the Trade log", { n: more })} ›</a></>}
      </p>}
    </section>
  );
}

// ---- results by purpose, closed trades of the last 3 months -------------------------------------------------------
function ResultsByPurpose({ trades, end, plans }) {
  const { closed } = collect(trades, shiftDay(end, -91), end);
  const by = Object.fromEntries(KINDS.map((k) => [k, []]));
  closed.forEach((x) => { const p = plans[planKey(x)]; if (p && x.result_pct != null && by[p.kind]) by[p.kind].push(Number(x.result_pct)); });
  if (!closed.some((x) => plans[planKey(x)])) return null;
  const most = Math.max(5, ...KINDS.map((k) => (by[k].length ? Math.abs(by[k].reduce((a, b) => a + b, 0) / by[k].length) : 0)));
  return (
    <section className="jsec jrbp">
      <div className="jsechead"><h2>{T("Results by purpose")}</h2><span className="m">{T("Average result of closed trades, last 3 months")}</span></div>
      <div className="jrbpgrid">
        {KINDS.map((k) => {
          const l = by[k], avg = l.length ? l.reduce((a, b) => a + b, 0) / l.length : null, w = avg == null ? 0 : (Math.abs(avg) / most) * 50;
          return (
            <div key={k} className="jrbpc">
              <span className="jrbph"><PurposeIcon kind={k} size={18} />{PURPOSE()[k][1]}</span>
              <b className={avg == null ? "m" : avg >= 0 ? "good" : "bad"}>{avg == null ? "—" : pct(avg, 1)}</b>
              <span className="jrbpbar"><i className="mid" />{avg != null && <span className={avg >= 0 ? "up" : "down"} style={avg >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />}</span>
              <span className="m">{l.length ? T("{n} closed", { n: l.length }) : T("none closed yet")}</span>
            </div>
          );
        })}
      </div>
    </section>
  );
}

// 💼 Portfolio value over the period (7 Dec 2026, mock-up "Portfolio value"): the open positions' value at each
// close and what was paid for them, today's point dotted. Hover a day for its numbers; tap it to open its Daily log.
function PortfolioCard({ sp, today }) {
  const last = sp.end < today ? sp.end : today;
  const [got, setGot] = useState(null);
  const [hover, setHover] = useState(null);
  useEffect(() => {
    let live = true; setGot(null); setHover(null);
    Promise.all([extra(portfolioDays(sp.start, last), []), last === today ? extra(portfolioNow()) : null])
      .then(([rows, now]) => live && setGot({ rows, now }));
    return () => { live = false; };
  }, [sp.start, last]);
  if (!got) return null;
  const rows = got.rows.filter((r) => r.day < today || !got.now);
  const series = rows.map((r) => ({ d: r.day, v: r.value_usd, p: r.paid_usd, n: r.positions, live: false }));
  if (got.now) series.push({ d: today, v: got.now.value, p: got.now.paid, n: got.now.n, live: true });
  if (series.length < 2) return null;
  const W = 1000, step = W / (series.length - 1);
  const pts = series.map((q, i) => ({ x: i * step, v: q.v, p: q.p, dotted: q.live && i === series.length - 1 }));
  const first = series[0], end = series[series.length - 1];
  const change = end.v - first.v, changePct = first.v ? (end.v / first.v - 1) * 100 : null;
  const hi = series.reduce((a, q) => (q.v > a.v ? q : a)), lo = series.reduce((a, q) => (q.v < a.v ? q : a));
  const h = hover != null ? series[hover] : null;
  const prev = hover ? series[hover - 1] : null;
  return (
    <section className="jsec pfcard" aria-label={T("Portfolio value")}>
      <div className="pfhead">
        <div>
          <span className="pfkicker">{T("Portfolio value · {from} to {to}", { from: dayMonth(first.d), to: dayMonth(end.d) })}</span>
          <div className="pfbig"><b>{usd(end.v)}</b>
            <b className={tone(change)}>{(change > 0 ? "+" : "") + usd(change)}{changePct != null ? ` · ${pct(changePct, 1)}` : ""}</b>
            <span className="m">{end.live ? T("now") : T("at the close on {day}", { day: dayMonth(end.d) })}</span></div>
        </div>
        <div className="pfside m">
          <span>{T("Highest")} <b>{usd(hi.v)}</b> {dayMonth(hi.d)}</span>
          <span>{T("Lowest")} <b>{usd(lo.v)}</b> {dayMonth(lo.d)}</span>
          <span>{T("You paid")} <b>{usd(end.p)}</b></span>
        </div>
      </div>
      <div className="pfchart">
        <ValueChart pts={pts} width={W} height={200} label={T("Portfolio value at each close from {a} to {b}", { a: dayMonth(first.d), b: dayMonth(end.d) })}
          hover={hover} setHover={setHover} onPick={(i) => { window.location.hash = series[i].d === today ? "#journal/day" : `#journal/day/${series[i].d}`; }} />
        {h && <div className="pftip" style={{ left: `${Math.min(Math.max(hover / (series.length - 1) * 100, 12), 88)}%` }}>
          <b>{dayMonth(h.d)}</b>
          <span>{usd(h.v)} {h.live ? T("now") : T("at the close")}</span>
          {prev && <span className={tone(h.v - prev.v)}>{(h.v - prev.v > 0 ? "+" : "") + usd(h.v - prev.v)} {T("on the day")}</span>}
          <span className="m">{T("{n} open · you paid {p}", { n: h.n, p: usd(h.p) })}</span>
        </div>}
      </div>
      <p className="m pfnote">{T("The value of your open positions on your connected platforms at each close (crypto at 00:00 UTC, shares at their market's close); cash isn't included. Green where they were worth more than you paid, red where less; the dashed line is what you paid, so a new buy isn't mistaken for a gain. Tap a day to open its Daily log.")}</p>
    </section>
  );
}
