import React, { useEffect, useState } from "react";
import { T, lang } from "../../lib/i18n.js";
import { dayMonth, dateWeekday, monthNames } from "../../lib/format.js";
import { call, whyFailed } from "../../lib/service.js";
import { NewReading } from "./InsightCards.jsx";
import Failed from "../../components/Failed.jsx";

// 🧭 The Drivers tab of a commodity or currency (Commodities and Forex phase 2, 10 Dec 2026; mock-up "Commodities and
// Forex: Drivers (phase 2)", approved): what is moving this asset and whether that is changing. A two-line summary,
// then only the cards that fit the asset: positioning, the rate gap, US stocks, the time of year, links to other
// markets and the Tides currents. Each new reading runs from −100 to +100 like Trend, Stretch and Flow.

const TONE = { up: "good", down: "bad", flat: "" };
const PILL = { up: "low", down: "high", flat: "flat" };
const signed = (v, d = 0) => (v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d));
const k = (v) => (v == null ? "—" : Math.abs(v) >= 1000 ? `${signed(v / 1000)}k` : signed(v));

export default function Drivers({ assetKey }) {
  const [d, setD] = useState(undefined), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    setD(undefined);
    call(`/asset/drivers?key=${encodeURIComponent(assetKey)}&lang=${lang}`, { timeout: 90000 })
      .then((x) => live && setD(x)).catch(async (e) => { const error = await whyFailed(e); if (live) setD({ available: false, error }); });
    return () => { live = false; };
  }, [assetKey, round]);
  if (d === undefined) return <div className="empty" style={{ height: 320 }}>{T("Working out what drives it…")}</div>;
  if (d.error) return <Failed what={T("The drivers couldn't be read.")} why={d.error} again={() => setRound((n) => n + 1)} />;
  if (!d.available) return <p className="sub">{T("No drivers for this asset yet.")}</p>;
  const c = d.cards || {};
  return (
    <div className="incards drivers">
      {d.summary && <div className="innote plain"><b>{T("What's driving {name} now", { name: d.asset.name })}</b><span>{d.summary}</span></div>}
      <div className="drgrid">
        {c.positioning && <Positioning p={c.positioning} />}
        {c.rates && <Rates r={c.rates} events={d.events} />}
        {c.stocks && <Stocks s={c.stocks} />}
        {c.seasonality && <Season z={c.seasonality} />}
        {c.links && <Links l={c.links} />}
        {c.tides && <Tides list={c.tides} />}
        {!c.rates && d.events && d.events.length > 0 && <Events list={d.events} />}
      </div>
      <p className="inp m">{T("Descriptive readings, not a forecast or advice.")}</p>
    </div>
  );
}

function Head({ title, verdict, tone, sub }) {
  return (
    <div className="inrow"><b style={{ fontSize: 14 }}>{title}</b>{verdict ? <span className={"inpill " + PILL[tone || "flat"]}>{verdict}</span> : sub ? <span className="lbl">{sub}</span> : null}</div>
  );
}

function Positioning({ p }) {
  const maxNet = Math.max(1, ...p.weeks.map((w) => Math.abs(w.net)));
  return (
    <section className="incard">
      <Head title={T("Who is betting which way")} verdict={p.verdict} tone={p.reading >= 60 ? "down" : p.reading <= -60 ? "up" : "flat"} />
      {p.long_pct != null && <>
        <div className="inrow"><span className="lbl">{T("Big speculators (hedge funds)")}</span><b className={p.net >= 0 ? "good" : "bad"}>{p.net >= 0 ? T("Net long") : T("Net short")}</b></div>
        <div className="drls" role="img" aria-label={T("Long {l}%, short {s}%", { l: Math.round(p.long_pct), s: Math.round(100 - p.long_pct) })}>
          <i className="l" style={{ width: `${p.long_pct}%` }}>{T("Long {n}%", { n: Math.round(p.long_pct) })}</i>
          <i className="s" style={{ width: `${100 - p.long_pct}%` }}>{T("Short {n}%", { n: Math.round(100 - p.long_pct) })}</i>
        </div>
      </>}
      <div className="inrow"><span className="lbl">{T("Against the last 3 years")}</span><b>{T("{n}th percentile", { n: p.percentile })}</b></div>
      <div className="drgauge" aria-hidden="true">
        <span className="track" />
        {p.four_weeks_ago_percentile != null && <span className="was" style={{ left: `${p.four_weeks_ago_percentile}%` }} title={T("4 weeks ago")} />}
        <span className="now" style={{ left: `${p.percentile}%` }} />
      </div>
      <div className="inrow lbl"><span>{T("Most short")}</span><span>{T("Most long")}</span></div>
      <div className="drbars" role="img" aria-label={T("Net position over the last 12 weeks")}>
        {p.weeks.map((w) => <i key={w.date} className={w.net >= 0 ? "pos" : "neg"} style={{ height: `${Math.max(4, 100 * Math.abs(w.net) / maxNet)}%` }} title={`${dayMonth(w.date)}: ${k(w.net)}`} />)}
      </div>
      <div className="inrow lbl"><span>{dayMonth(p.weeks[0].date)}</span><span>{T("{w} {n} contracts this week", { w: p.rising ? T("added") : T("cut"), n: k(Math.abs(p.change_week)).replace("+", "") })} · {T("{n} weeks in a row", { n: p.streak })}</span><span>{dayMonth(p.as_of)}</span></div>
      <NewReading name={T("Positioning")} value={p.reading} tone={p.reading >= 60 || p.reading <= -60 ? "warn" : ""}>{T("Where speculators sit against their 3-year range, −100 (most short) to +100 (most long). Very one-sided positioning is often read as a crowded trade.")}</NewReading>
      <span className="inp m">{T("CFTC Commitments of Traders, as of Tuesday {d}, published Friday · {c}", { d: dayMonth(p.as_of), c: p.contract })}</span>
    </section>
  );
}

function Rates({ r, events }) {
  const W = 300, H = 90, vals = r.months.map((m) => m.gap), lo = Math.min(...vals), hi = Math.max(...vals);
  const y = (v) => (hi === lo ? H / 2 : H - 6 - (H - 12) * (v - lo) / (hi - lo));
  const pts = r.months.map((m, i) => `${(i * W) / Math.max(1, r.months.length - 1)},${y(m.gap)}`).join(" ");
  return (
    <section className="incard">
      <Head title={T("The rate gap")} verdict={r.verdict} tone={r.tone} />
      <div className="drthree">
        <div><span className="lbl">{T("{c} rate", { c: r.base })}</span><b className="inbig">{r.base_rate.toFixed(2)}%</b></div>
        <div><span className="lbl">{T("{c} rate", { c: r.quote })}</span><b className="inbig">{r.quote_rate.toFixed(2)}%</b></div>
        <div className="hl"><span className="lbl">{T("The gap")}</span><b className="inbig">{signed(r.gap, 2)}</b></div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="drline" role="img" aria-label={T("The gap over the last 2 years")}><polyline points={pts} /></svg>
      <div className="inrow lbl"><span>{dayMonth(r.months[0].date)}</span><span>{T("3-month change {v} points", { v: signed(r.change_3m, 2) })}</span><span>{dayMonth(r.as_of)}</span></div>
      <p className="inp">{T("Money tends to flow toward the higher rate. What moves a pair is usually the gap changing.")}</p>
      {events && events.length > 0 && <EventRows list={events} />}
      <NewReading name={T("Rate gap trend")} value={r.reading}>{T("How fast the gap has been widening (+) or narrowing (−) over 3 months.")}</NewReading>
      <span className="inp m">{T("Rates from FRED (the Fed's target, the ECB's deposit rate, others the 3-month interbank rate), as of {d}.", { d: dayMonth(r.as_of) })}</span>
    </section>
  );
}

function Stocks({ s }) {
  const W = 300, H = 100;
  const all = [...s.band.flatMap((b) => [b.low, b.high]), ...s.this_year.map((x) => x.value)];
  const lo = Math.min(...all), hi = Math.max(...all);
  const x = (w) => ((w - 1) * W) / 52, y = (v) => H - 4 - (H - 8) * (v - lo) / (hi - lo || 1);
  const area = s.band.map((b) => `${x(b.week)},${y(b.high)}`).join(" ") + " " + [...s.band].reverse().map((b) => `${x(b.week)},${y(b.low)}`).join(" ");
  const line = s.this_year.map((p) => `${x(p.week)},${y(p.value)}`).join(" ");
  const unit = s.kind === "gas" ? T("bn cubic feet") : T("thousand barrels");
  const what = { crude: T("US crude oil in storage"), gasoline: T("US gasoline in storage"), gas: T("US natural gas in storage") }[s.kind];
  return (
    <section className="incard">
      <Head title={what} verdict={s.verdict} tone={s.tone} />
      <div className="drthree two">
        <div><span className="lbl">{T("Week to {d}", { d: dayMonth(s.as_of) })}</span><b className="inbig">{Math.round(s.level).toLocaleString()}</b><span className="lbl">{unit}</span></div>
        <div><span className="lbl">{T("This week")}</span><b className={"inbig " + (s.change_week > 0 ? "bad" : "good")}>{signed(s.change_week)}</b></div>
        <div className="hl"><span className="lbl">{T("Against the 5-year normal")}</span><b className="inbig">{signed(s.vs_normal_pct, 1)}%</b></div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="drstock" role="img" aria-label={T("This year against the range of the 5 years before")}><polygon points={area} /><polyline points={line} /></svg>
      <div className="inrow lbl"><span>{T("Jan")}</span><span>{T("This year, against the 5-year range")}</span><span>{T("Dec")}</span></div>
      <p className="inp">{T("More in storage than usual for the time of year means comfortable supply, which tends to weigh on the price; less than usual the opposite.")}</p>
      <NewReading name={T("Stocks against normal")} value={s.reading}>{T("Above normal reads negative, below normal positive.")}</NewReading>
      <span className="inp m">{T("US Energy Information Administration, weekly.")}</span>
    </section>
  );
}

function Season({ z }) {
  const names = monthNames();
  return (
    <section className="incard">
      <Head title={T("How it usually moves by month")} verdict={z.verdict} tone={z.tone} />
      <div className="drmonths" role="img" aria-label={T("Share of years each month rose, {a}–{b}", { a: z.first_year, b: z.last_year })}>
        {z.months.map((m) => <div key={m.month} className={m.month === z.now.month ? "now" : ""} title={T("{m}: rose in {r} of {y} years, middle move {v}%", { m: names[m.month - 1], r: m.rose, y: m.years, v: signed(m.middle, 1) })}>
          <i className={m.share_up >= 60 ? "up" : m.share_up <= 40 ? "down" : "even"} style={{ height: `${Math.max(6, m.share_up)}%` }} /><span>{names[m.month - 1].slice(0, 1)}</span></div>)}
      </div>
      <div className="inrow"><span className="lbl">{T("{m}: rose in {r} of {y} years", { m: names[z.now.month - 1], r: z.now.rose, y: z.now.years })}</span>
        <span className="lbl">{T("middle move {v}%", { v: signed(z.now.middle, 1) })}{z.now.so_far != null ? " · " + T("so far this month {v}%", { v: signed(z.now.so_far, 1) }) : ""}</span></div>
      <NewReading name={T("Seasonal tendency")} value={z.reading}>{T("How one-sided this month has been over the years, −100 to +100. A tendency, not a rule.")}</NewReading>
      <span className="inp m">{T("From daily prices, {a}–{b}.", { a: z.first_year, b: z.last_year })}</span>
    </section>
  );
}

function Links({ l }) {
  const rows = ["bitcoin", "sp500", "dollar"].filter((x) => l[x]).map((x) => l[x]);
  return (
    <section className="incard">
      <Head title={T("Moving with other markets")} sub={T("last 30 days")} />
      {rows.map((r) => (
        <div key={r.name} className="drlink">
          <span>{r.name}</span>
          <span className="bar" aria-hidden="true"><i className={r.value >= 0 ? "pos" : "neg"} style={r.value >= 0 ? { left: "50%", width: `${50 * r.value}%` } : { right: "50%", width: `${-50 * r.value}%` }} /><em /></span>
          <b className={TONE[r.tone]}>{r.verdict}</b>
        </div>
      ))}
      <div className="inrow lbl"><span>{T("moves the opposite way")}</span><span>{T("no link")}</span><span>{T("moves together")}</span></div>
      {l.bitcoin && <NewReading name={T("Link to Bitcoin")} value={l.bitcoin.reading}>{T("−100 (always opposite) to +100 (always together), over 30 days.")}</NewReading>}
    </section>
  );
}

function Tides({ list }) {
  return (
    <section className="incard">
      <Head title={T("Its Tides currents")} sub={T("from Tides")} />
      {list.map((c) => (
        <div key={c.key} className="inrow"><span>{c.name} <span className="lbl">· {c.direction === "rising" ? T("rising") : c.direction === "falling" ? T("falling") : T("flat")}{c.change_7 != null ? ` · ${signed(c.change_7, 1)}${c.unit === "%" ? "%" : ""} ${T("this week")}` : ""}</span></span>
          <span className={"inpill " + PILL[c.tone]}>{c.verdict}</span></div>
      ))}
      <a className="inp m" href="#tides">{T("Open Tides")} ›</a>
    </section>
  );
}

function EventRows({ list }) {
  return (
    <div className="drevents">
      {list.map((e) => <div key={e.at + e.name} className="inrow"><b>{e.name}</b><span className="lbl">{dateWeekday(e.at)} · {new Date(e.at).toISOString().slice(11, 16)} UTC</span></div>)}
    </div>
  );
}

function Events({ list }) {
  return (
    <section className="incard">
      <Head title={T("Coming up")} sub={T("scheduled releases that move it")} />
      <EventRows list={list} />
    </section>
  );
}
