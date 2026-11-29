import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { pct } from "../../lib/format.js";
import { journalDays, tradesByDay, todayIn, shiftDay, monthStart, monthDays, weekdayOf, isDay } from "../../lib/journal.js";
import { Face, MOODS, dayState, streak, tradeName } from "./parts.jsx";

// 📔 Journal › Overview (29 Nov 2026, approved mock-up A, first stage): today's prompt and the month at a glance. Each
// day shows how it went against its plan (its colour), the mood (a face) and how many trades (a badge: hover it, or
// tap it on a phone, for the trades). Tap a day to open it in the Daily log. The month moves with the arrows.
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const monthLabel = (d) => new Intl.DateTimeFormat(loc(), { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const dayShort = (d) => new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(d + "T12:00:00Z"));
const weekdays = () => Array.from({ length: 7 }, (_, i) => new Intl.DateTimeFormat(loc(), { weekday: "short", timeZone: "UTC" }).format(new Date(Date.UTC(2026, 10, 23 + i, 12))));

export default function Overview({ account, month: asked }) {
  const zone = account.zone;
  const today = todayIn(zone);
  const month = isDay(asked) && asked <= today ? monthStart(asked) : monthStart(today);
  const go = (m) => { window.location.hash = m === monthStart(today) ? "journal" : `journal/overview/${m}`; };
  const all = monthDays(month);
  const [days, setDays] = useState(null);
  const [trades, setTrades] = useState({});
  const [pop, setPop] = useState(null);              // the day whose trades are shown (a tap on a phone)
  useEffect(() => {
    let live = true; setDays(null); setPop(null);
    const last = all[all.length - 1];
    const from = month < shiftDay(today, -60) ? month : shiftDay(today, -60);      // back far enough for the check-in run
    journalDays(from, last > today ? today : last).then((d) => live && setDays(d)).catch(() => live && setDays({}));
    tradesByDay(month, last, zone).then((t) => live && setTrades(t)).catch(() => live && setTrades({}));
    return () => { live = false; };
  }, [month]);
  useEffect(() => {
    if (!pop) return;
    const close = (e) => { if (!e.target.closest || !e.target.closest(".jcal .tb")) setPop(null); };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, [pop]);

  const todayRow = days && days[today];
  const planned = !!(todayRow && todayRow.plan && todayRow.plan.length);
  const checked = !!(todayRow && (todayRow.checked_in_at || todayRow.mood));
  const STATE_TIP = { k: T("Plan kept this day"), p: T("Plan partly kept this day"), n: T("Plan not kept this day"), c: T("Checked in, no plan points"), "": T("No check-in this day") };
  const lead = weekdayOf(month);
  return (
    <>
      <div className="jmonthbar">
        <button type="button" className="jround" onClick={() => go(monthStart(shiftDay(month, -1)))} aria-label={T("The month before")} title={T("The month before")}><Icon n="chevron-left" size={16} /></button>
        <span className="jmonth">{monthLabel(month)}</span>
        <button type="button" className="jround" disabled={month >= monthStart(today)} onClick={() => go(monthStart(shiftDay(month, 32)))} aria-label={T("The month after")} title={T("The month after")}><Icon n="chevron-right" size={16} /></button>
      </div>

      <a className="jtoday" href="#journal/day">
        <span className="jtodayicon"><Icon n={checked ? "circle-check" : planned ? "moon" : "sunrise"} size={22} tone={false} /></span>
        <span className="jtodaytext">
          <span className="jtodayhead">{T("Today")}{days && ` · ${T("{n} days checking in without a gap", { n: streak(days, today) })}`}</span>
          <span>{checked ? T("Checked in. Well done.") : planned ? T("Your plan is set. Check in this evening.") : T("Start the day: watch the Morning Outlook and set a few plan points.")}</span>
        </span>
        <span className="jtodaygo">{checked ? T("Open today") : planned ? T("Check in") : T("Plan today")}<Icon n="chevron-right" size={16} tone={false} /></span>
      </a>

      <section className="jsec jcalcard">
        <div className="jsechead"><h2>{T("Your month")}</h2><span className="m">{T("Each day: plan kept, mood and trades. Tap a day to open it.")}</span></div>
        <div className="jcal jcalhead" aria-hidden="true">{weekdays().map((w) => <span key={w}>{w}</span>)}</div>
        <div className="jcal" role="grid" aria-label={monthLabel(month)}>
          {Array.from({ length: lead }, (_, i) => <span key={"b" + i} className="jcell blank" />)}
          {all.map((d) => {
            const r = days && days[d], st = dayState(r), future = d > today;
            const t = trades[d] || { opened: [], closed: [] };
            const seen = new Map();
            t.opened.forEach((x) => seen.set((x.live ? "p" : "t") + x.id, { x, sold: false }));
            t.closed.forEach((x) => seen.set("t" + x.id + "c", { x, sold: true }));
            const items = [...seen.values()];
            const count = new Set(items.map(({ x }) => (x.live ? "p" : "t") + x.id)).size;
            const aria = [dayShort(d), r && r.mood ? MOODS()[r.mood - 1] : "", count ? T("{n} trades", { n: count }) : "", STATE_TIP[st]].filter(Boolean).join(", ");
            return (
              <div key={d} className={`jcell s-${st || "none"}${future ? " future" : ""}${d === today ? " today" : ""}`}>
                {future ? <span className="jcn">{Number(d.slice(8))}</span> : <a className="jcfill" href={`#journal/day/${d}`} aria-label={aria} />}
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
          <span><i className="s-k" />{T("Plan kept")}</span>
          <span><i className="s-p" />{T("Partly")}</span>
          <span><i className="s-n" />{T("Not kept")}</span>
          <span><i className="s-c" />{T("Checked in, no plan")}</span>
          <span><i className="s-none" />{T("No check-in")}</span>
          <span><Face mood={4} size={16} stroke={2} />{T("Mood: rough to great")}</span>
          <span><b className="jcount small">2</b>{T("Trades")}</span>
        </div>
      </section>
    </>
  );
}
