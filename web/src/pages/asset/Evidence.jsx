import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { dayMonthYear, num } from "../../lib/format.js";
import { supabase } from "../../lib/supabase.js";
import Icon from "../../components/Icon.jsx";
import { one } from "../../lib/store.js";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";

// Evidence (the classic app's long-run test, 5 Dec 2026): over this asset's own history, has a high or low Trend
// reading been followed by matching moves? A plain verdict first, then the figures. The background worker
// (evidence.py, from run_alerts) keeps one record per watched asset in asset_evidence; this page only reads it.
export const EVIDENCE_VERSION = 2;          // evidence.VERSION: an older record is waiting for its rebuild

export default function Evidence({ assetKey, name }) {
  const [rec, setRec] = useState(undefined), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    setRec(undefined);
    one(supabase.from("asset_evidence").select("payload, computed_at").eq("asset_key", assetKey).limit(1))
      .then((data) => live && setRec(data && data.payload && data.payload.version === EVIDENCE_VERSION ? { ...data.payload, computed_at: data.computed_at } : null))
      .catch(async (e) => { const bad = await whyFailed(e); if (live) setRec({ bad }); });
    return () => { live = false; };
  }, [assetKey, round]);

  if (rec === undefined) return <section className="card"><p className="sub">{T("Loading…")}</p></section>;
  if (rec && rec.bad) return <section className="card"><Failed what={T("The long-run test couldn't be read.")} why={rec.bad} again={() => setRound((n) => n + 1)} /></section>;
  if (rec === null) return <section className="card"><p className="sub">{T("The long-run test for {name} hasn't been prepared yet. MarketNavi adds it within a few minutes of an asset being watched, then refreshes it daily.", { name })}</p></section>;
  if (rec.too_short) return <section className="card"><p className="sub">{T("{name} doesn't have enough price history to test yet. The test needs about two and a half years of daily prices.", { name })}</p></section>;

  const v = rec.verdict || {};
  const hs = v.horizons || [];
  const frames = (list) => list.length === 1 ? (list[0] === 1 ? T("the next-day time frame") : T("the {n}-day time frame", { n: list[0] }))
    : T("the {list}-day time frames", { list: list.join(", ") });
  const banner = v.level === "holds" && !v.reverse ? ["good", "circle-check", T("Held up in this test"), T("A high Trend reading was followed by stronger prices at {frames}. Still not a forecast: check it on similar assets.", { frames: frames(hs) })]
    : v.level === "holds" ? ["warn", "triangle-exclamation-point", T("Held up in reverse"), T("A high Trend reading was followed by weaker prices at {frames}.", { frames: frames(hs) })]
    : v.level === "hint" ? ["warn", "triangle-exclamation-point", T("A faint hint at one time frame"), T("Not enough to rely on.")]
    : ["", "info", T("No evidence the Trend reading has helped for this asset"), T("Treat it as a description of where the price sits now, not a forecast.")];
  const H = rec.horizons || {};
  const order = Object.keys(H).map(Number).sort((a, b) => a - b);
  const LABEL = (d) => (d === 1 ? T("Next day") : T("{n} days", { n: d }));
  const chance = Math.max(0, ...order.map((d) => H[d].noise || 0));
  const sign = (x, d = 2) => (x == null ? "—" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d));
  // "What usually followed": the first time frame that held, else 7 days, else the longest
  const at = hs.length ? hs[0] : H[7] ? 7 : order[order.length - 1];
  const b = H[at] || {};
  const hi = b.high || {}, lo = b.low || {};
  const st = rec.strategy || {};
  const FACTOR = { Stretch: T("Stretch"), Flow: T("Flow"), "Trend-following view": T("Trend-following view"), "Mean-reversion view": T("Mean-reversion view") };
  const bull = rec.bull ?? 50, bear = rec.bear ?? -50;

  return (
    <section className="card ev">
      <div>
        <h2>{T("Has the Trend reading held up for {name}?", { name })}</h2>
        <p className="sub">{T("Years of daily prices, replayed with no look-ahead: each day's Trend reading against the move that followed.")}</p>
      </div>
      <div className={"evbanner " + banner[0]}>
        <Icon n={banner[1]} size={22} />
        <div><b>{banner[2]}</b><span>{banner[3]}</span></div>
      </div>
      <div className="evcols">
        <div>
          <h3>{T("Link to later price, by time frame")}</h3>
          {order.map((d) => {
            const ic = H[d].ic, clear = ic != null && H[d].noise != null && Math.abs(ic) >= H[d].noise;
            return (
              <div key={d} className="evrow" title={T("Differences within ±{f} could be chance", { f: (H[d].noise || 0).toFixed(2) })}>
                <span className="m">{LABEL(d)}</span>
                <span className="evtrack">
                  <span className="evband" style={{ left: `${50 - chance * 50}%`, width: `${chance * 100}%` }} />
                  <span className="evzero" />
                  {ic != null && <span className={"evfill" + (clear ? " clear" : "")} style={{ [ic >= 0 ? "left" : "right"]: "50%", width: `${Math.min(50, Math.abs(ic) * 50)}%` }} />}
                </span>
                <b className={clear ? "good" : "m"}>{sign(ic)}</b>
              </div>
            );
          })}
          <p className="sub">{T("From −1 to +1. The grey band is the chance level: a link inside it can't be told apart from luck.")}</p>
        </div>
        <div>
          <h3>{at === 1 ? T("What usually followed, the next day") : T("What usually followed, {n} days on", { n: at })}</h3>
          <div className="evfacts">
            <span>{T("After Trend {v} or above", { v: sign(bull, 0) })} <span className="m">({T("{n} days", { n: num(hi.n || 0) })})</span></span><b className={hi.mean == null ? "m" : hi.mean >= 0 ? "good" : "bad"}>{hi.n ? sign(hi.mean, 1) + "%" : "—"}</b>
            <span>{T("After Trend {v} or below", { v: sign(bear, 0) })} <span className="m">({T("{n} days", { n: num(lo.n || 0) })})</span></span><b className={lo.mean == null ? "m" : lo.mean >= 0 ? "good" : "bad"}>{lo.n ? sign(lo.mean, 1) + "%" : "—"}</b>
            <span>{at === 1 ? T("An average day") : T("An average {n} days", { n: at })}</span><b className="m">{b.base_mean == null ? "—" : sign(b.base_mean, 1) + "%"}</b>
          </div>
          {st.strategy_return_pct != null && st.buy_hold_return_pct != null && (
            <div className="evnote">{T("Holding from a Trend reading of +50 until it fell below 0 returned {a}, against {b} for holding throughout (after costs, trading the day after; in the market {c} of days).",
              { a: sign(st.strategy_return_pct, 0) + "%", b: sign(st.buy_hold_return_pct, 0) + "%", c: Math.round(st.exposure_pct || 0) + "%" })}</div>
          )}
        </div>
      </div>
      <div className="evfoot m">
        {(v.factors || []).length > 0 && <span>{T("Other readings that cleared the chance level at two or more time frames: {list}. With this many comparisons, one or two may clear it by luck.", { list: v.factors.map((x) => FACTOR[x] || x).join(", ") })}</span>}
        <span>{T("Daily prices from {a} to {b} ({n} days). Tested on this asset's own history; refreshed daily. A description of the past, not advice and not a forecast.", { a: dayMonthYear(rec.first_scored), b: dayMonthYear(rec.asof), n: num(rec.scored_days || 0) })}</span>
      </div>
    </section>
  );
}
