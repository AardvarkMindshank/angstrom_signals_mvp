import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { calendar, dividendOf } from "../../lib/assets.js";
import { weekday, dayMonthYear } from "../../lib/format.js";
import { TIDE, TIDE_PLAIN, SEA, SEA_PLAIN, WIND, CURRENT, EFFECT, EVENT } from "./words.js";

const KEYS = ["short_rates", "long_rates", "curve", "dollar", "inflation", "gold", "fear", "copper_gold", "oil", "credit", "equity_rotation", "crypto_rotation"];

// The market around the asset: the Tide (money moving into or out of risk), the sea state, what is pushing it, and
// the scheduled events ahead.
export default function Conditions({ sea, crypto, row }) {
  const [events, setEvents] = useState([]);
  const [div, setDiv] = useState(null);
  useEffect(() => { calendar().then(setEvents); }, []);
  useEffect(() => { if (!crypto && row) dividendOf(row.asset_key).then(setDiv); }, [row && row.asset_key]);
  const now = Date.now();
  const ahead = events.filter((e) => new Date(e.at).getTime() > now - 864e5).slice(0, 6);
  // 💵 this stock's own dates (6 Dec 2026): its next earnings report and ex-dividend date, when within six weeks
  const own = [];
  const soon = (d) => { const n = d ? Math.round((new Date(d + "T12:00:00Z") - now) / 864e5) : null; return n != null && n >= 0 && n <= 42 ? n : null; };
  if (!crypto && row) {
    const e = soon(row.next_earnings), x = soon(div && div.next_ex);
    if (e != null) own.push({ k: "earn", label: T("Earnings report"), d: row.next_earnings, n: e });
    if (x != null) own.push({ k: "div", label: T("Ex-dividend date"), d: div.next_ex, n: x, note: div.last_amount ? T("about ${a} a share", { a: div.last_amount.toFixed(2) }) : "" });
    own.sort((a, b) => a.n - b.n);
  }
  if (!sea) return <div className="empty">{T("Loading…")}</div>;
  const wind = sea[crypto ? "wind_crypto" : "wind_equity"];
  const currents = KEYS.filter((k) => sea[k + "_contrib"] != null).sort((a, b) => Math.abs(sea[b + "_contrib"]) - Math.abs(sea[a + "_contrib"]));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      <section className="card">
        <h2>{TIDE()[sea.tide] || T("The Tide")} <span className="m" style={{ fontWeight: 500 }}>· {TIDE_PLAIN()[sea.tide] || ""}</span></h2>
        <p className="sub">{T("Held {n} trading days, since {d}. The sea is {state} ({plain}).", { n: sea.tide_held, d: dayMonthYear(sea.tide_since), state: SEA()[sea.sea] || sea.sea, plain: SEA_PLAIN()[sea.sea] || "" })}</p>
        <div className="facts">
          <span>{crypto ? T("For crypto") : T("For equities")} <b className={wind === "headwind" ? "bad" : wind === "tailwind" ? "good" : ""}>{WIND()[wind] || "—"}</b></span>
        </div>
        <h3>{T("What is pushing it")}</h3>
        <div className="parts">
          {currents.map((k) => {
            const v = Math.round(sea[k + "_contrib"] * 100);
            return (
              <div key={k} className="part">
                <span>{CURRENT()[k]} <span className="m">· {EFFECT()[sea[k + "_effect"]] || ""}</span></span>
                <span className="ptrack"><span className="pzero" /><span className={"pfill " + (v >= 0 ? "good" : "bad")} style={{ left: v >= 0 ? "50%" : `${50 + v / 2}%`, width: `${Math.abs(v) / 2}%` }} /></span>
                <b className={v >= 0 ? "good" : "bad"}>{v > 0 ? "+" : v < 0 ? "−" : ""}{Math.abs(v)}</b>
              </div>
            );
          })}
        </div>
        <p className="sub">{T("Green helps risk assets, red holds them back.")} <a href="#tides" className="linkish">{T("Open Tides ›")}</a></p>
      </section>
      <section className="card">
        <h2>{T("Events ahead")}</h2>
        <p className="sub">{own.length ? T("This company's own dates first, then the scheduled US releases that often move markets.") : T("Scheduled US releases that often move markets.")}</p>
        <ol className="events">
          {own.map((o) => (
            <li key={o.k} className="own">
              <span className="tier co" aria-hidden="true" />
              <b>{o.label} · {row.asset_id}</b>
              <span className="m">{o.note || ""}</span>
              <span className="when">{weekday(o.d + "T12:00:00Z")} · {o.n === 0 ? T("today") : o.n === 1 ? T("tomorrow") : T("in {n} days", { n: o.n })}</span>
            </li>
          ))}
          {ahead.map((e) => {
            const days = Math.round((new Date(e.at).getTime() - now) / 864e5);
            return (
              <li key={e.kind + e.at}>
                <span className={"tier t" + e.tier} aria-hidden="true" />
                <b>{EVENT()[e.kind] || e.kind}</b>
                <span className="m">{e.reference}</span>
                <span className="when">{weekday(e.at)} · {days <= 0 ? T("today") : days === 1 ? T("tomorrow") : T("in {n} days", { n: days })}</span>
              </li>
            );
          })}
          {!ahead.length && <li className="m">{T("No scheduled events in the calendar yet.")}</li>}
        </ol>
      </section>
    </div>
  );
}
