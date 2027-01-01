import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { dayMonth, usd, pct } from "../../lib/format.js";
import { pillColours } from "../../lib/sentiment.js";
import { assetMatrix, whyFailed } from "../../lib/service.js";
import { trendTone, toneColour } from "../../lib/trend.js";
import Failed from "../../components/Failed.jsx";

// ▦ The last 30 days (the classic app's Signal matrix, 5 Dec 2026): the daily close, then each reading on the same
// dates, each day using only the prices up to that day, and how closely each row lined up with the move that followed
// (its lead) over the next 1, 3 or 7 days. Worked out by the data service (service/matrix.py).
export default function Matrix({ assetKey }) {
  const [got, setGot] = useState(null), [round, setRound] = useState(0);
  const [h, setH] = useState("3");
  useEffect(() => {
    let live = true;
    setGot(null);
    assetMatrix(assetKey).then((g) => live && setGot(g)).catch(async (e) => { const why = await whyFailed(e); if (live) setGot({ status: "error", why }); });
    return () => { live = false; };
  }, [assetKey, round]);

  if (!got) return <section className="card"><p className="sub">{T("Working out the last 30 days… The first look each day can take up to half a minute.")}</p></section>;
  if (got.status === "error") return <section className="card"><Failed what={T("The last 30 days couldn't be worked out.")} why={got.why} again={() => setRound((n) => n + 1)} /></section>;
  if (got.status !== "ok") return <section className="card"><p className="sub">{T("Not enough daily prices yet for the last 30 days.")}</p></section>;

  const { dates, closes, rows } = got;
  const N = dates.length;
  const NAME = { trend: T("Trend"), stretch: T("Stretch"), flow: T("Flow"), market: T("Market news sentiment"), asset: T("News sentiment") };
  const KIND = { reading: T("Reading"), sentiment: T("Sentiment"), group: T("Your Group"), set: T("Your Set: Yes / No") };
  const lo = Math.min(...closes), hi = Math.max(...closes);
  const pts = closes.map((c, i) => `${((i / (N - 1)) * 900).toFixed(1)},${(56 - ((c - lo) / (hi - lo || 1)) * 52).toFixed(1)}`).join(" ");
  const change = closes[0] ? ((closes[N - 1] - closes[0]) / closes[0]) * 100 : null;
  const ticks = [0, Math.round((N - 1) / 3), Math.round((2 * (N - 1)) / 3), N - 1];
  const trendLead = (rows.find((r) => r.id === "trend") || {}).leads || {};
  const floor = (trendLead[h] || {}).noise;
  const WINDOWS = [["1", T("Next day")], ["3", T("Next {n} days", { n: 3 })], ["7", T("Next {n} days", { n: 7 })]];
  const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(2);

  return (
    <section className="card mx">
      <div className="mxtop">
        <div>
          <h2>{T("The last 30 days")}</h2>
          <p className="sub">{T("The daily close, then each reading on the same dates, using only the prices up to that day.")}</p>
        </div>
        <div className="mxlead">
          <span className="m">{T("Lead window")}</span>
          <div className="seg" role="radiogroup" aria-label={T("Lead window")}>
            {WINDOWS.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={h === k} className={h === k ? "on" : ""} onClick={() => setH(k)}>{l}</button>)}
          </div>
        </div>
      </div>
      <div className="mxgrid">
        <div className="mxname mxhead" /><div className="mxhead" /><div className="mxend mxhead" title={T("How closely each row lined up with the move that followed, from −1 to +1")}>{T("Lead")}</div>
        <div className="mxname"><span>{T("Price")}</span></div>
        <svg className="mxprice" role="img" aria-label={T("Daily close over the last 30 days")} viewBox="0 0 900 60" preserveAspectRatio="none">
          <polyline points={pts} fill="none" stroke={toneColour(trendTone(change))} strokeWidth="2" vectorEffect="non-scaling-stroke" />
        </svg>
        <div className="mxend m">{usd(closes[N - 1])}{change != null && <> · <span className={trendTone(change)}>{pct(change)}</span></>}</div>
        {rows.map((r) => {
          const L = (r.leads || {})[h] || {};
          const name = NAME[r.id] || r.name;
          return (
            <React.Fragment key={r.id}>
              <div className="mxname"><span>{name}</span><span className="m">{KIND[r.kind]}</span></div>
              <div className="mxcells" style={{ gridTemplateColumns: `repeat(${N}, minmax(0, 1fr))` }}>
                {r.values.map((v, i) => {
                  if (r.kind === "set") {
                    const a = (r.answers || [])[i];
                    const word = a === "yes" ? T("Yes") : a === "no" ? T("No") : "—";
                    return <div key={i} className={"mxc " + (a || "none")} title={`${dayMonth(dates[i])}: ${word}`}><span>{word}</span></div>;
                  }
                  const c = pillColours(v, r.kind === "sentiment" ? "sent" : "read");
                  const shown = v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(Math.round(v));
                  return <div key={i} className={"mxc" + (c ? " cont" : " none")} style={c || undefined} title={`${dayMonth(dates[i])}: ${shown}`}><span>{shown}</span></div>;
                })}
              </div>
              <div className={"mxend" + (L.reliable ? " clear" : "")} title={L.lead == null ? T("Too few days with a later price to tell.") : L.reliable ? T("Clears the chance level for this window.") : T("Inside the chance level: can't be told apart from luck.")}>
                {L.lead == null ? "—" : sign(L.lead)}{L.reliable && <> · {T("clear")}</>}
              </div>
            </React.Fragment>
          );
        })}
        <div className="mxname" />
        <div className="mxaxis m">{ticks.map((i) => <span key={i}>{dayMonth(dates[i])}</span>)}</div>
        <div className="mxend" />
      </div>
      <div className="mxkey m">
        <span className="mxbar" aria-hidden="true" /><span>{T("−100 to +100, red to green; Sets: green Yes, red No")}</span>
      </div>
      <p className="sub">
        {h === "1" ? T("Lead, on the right: how closely each row lined up with the price move over the next day, from −1 to +1.")
          : T("Lead, on the right: how closely each row lined up with the price move over the next {n} days, from −1 to +1.", { n: h })}{" "}
        {T("Positive means a high reading came before a rise.")}{" "}
        {floor != null ? T("30 days gives only a few independent comparisons, so a lead counts only when it clears the chance level (±{f} here); the others are greyed.", { f: floor.toFixed(2) })
          : T("30 days gives only a few independent comparisons, so a lead counts only when it clears the chance level; the others are greyed.")}{" "}
        {T("A hint, not a forecast. Hover a square for its date and value.")}
      </p>
      {(got.more_groups > 0 || got.more_sets > 0) && <p className="sub">{T("Showing your three most recently changed Groups and Sets.")}</p>}
    </section>
  );
}
