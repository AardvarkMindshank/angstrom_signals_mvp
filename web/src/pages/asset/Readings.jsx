import React, { useState } from "react";
import { T } from "../../lib/i18n.js";
import { signed, tone, dayMonth } from "../../lib/format.js";
import { label, REGIME, HORIZON } from "./words.js";
import Pill from "../../components/Pill.jsx";
import Matrix from "./Matrix.jsx";
import Evidence from "./Evidence.jsx";
import { scoreTone, toneColour } from "../../lib/trend.js";

// Each reading's parts (signals_v2.CLUSTERS): name and a one-line hover note. Each reading is the plain average of
// the parts that have data.
const PARTS = () => ({
  trend: [["moving_averages", T("Moving averages (50, 200 days)"), T("Where the price sits against its 50- and 200-day averages.")],
    ["ichimoku", T("Ichimoku cloud"), T("Whether the price is above, inside or below the Ichimoku cloud.")],
    ["macd", T("MACD line"), T("Whether the 12-day average is above or below the 26-day one, and by how much.")]],
  stretch: [["rsi", T("RSI (14)"), T("How strong recent rises have been against recent falls.")],
    ["stochastic", T("Stochastic (14, 3, 3)"), T("Where the price sits within its range of the last 14 days.")],
    ["bollinger", T("Bollinger position (20, 2)"), T("How far the price is from its 20-day average, against its usual swings.")],
    ["momentum", T("Price change (7 candles)"), T("The move over the last 7 daily candles, scored against how much this asset usually moves over 7 candles.")],
    ["macd_acceleration", T("MACD histogram"), T("Whether the trend is speeding up or slowing down.")]],
  flow: [["obv", T("On-balance volume"), T("Whether more volume has traded on up days or on down days.")],
    ["heavy_volume", T("Volume-backed candle"), T("Which way the latest day moved from open to close, counted only when volume was above usual.")]],
});
const BEHIND = () => ({
  trend: [T("What's behind the Trend"), T("Each part from −100 to +100; the Trend is their average.")],
  stretch: [T("What's behind the Stretch"), T("Each part from −100 to +100; the Stretch is their average.")],
  flow: [T("What's behind the Flow"), T("Each part from −100 to +100; the Flow is their average.")],
});

// Trend, Stretch and Flow: where each stands, how it got there over the last months, and what is behind it.
// Now (where they stand), Last 30 days (the readings day by day beside the price) and Evidence (the long-run test).
export default function Readings({ f, hist, assetKey, name, paysDividends }) {
  const [view, setView] = useState("now");
  const VIEWS = [["now", T("Now")], ["days", T("Last 30 days")], ["evidence", T("Evidence")]];
  const pick = (
    <div className="seg rview" role="radiogroup" aria-label={T("Readings view")}>
      {VIEWS.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={view === k} className={view === k ? "on" : ""} onClick={() => setView(k)}>{l}</button>)}
    </div>
  );
  if (view !== "now") return <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>{pick}{view === "days" ? <Matrix assetKey={assetKey} /> : <Evidence assetKey={assetKey} name={name} />}</div>;
  return <ReadingsNow f={f} hist={hist} pick={pick} paysDividends={paysDividends} />;
}

// The days whose saved share readings were worked out on dividend-lowered prices: the daily record began on 1 Dec, and
// earlier days are worked out from today's stored prices (price_basis.py).
const OLD_DAYS = ["2026-12-01", "2026-12-24"];

function ReadingsNow({ f, hist, pick, paysDividends }) {
  const sig = f.signals || {};
  const cl = sig.clusters || {};
  const r = sig.readings || {};
  const ctx = sig.context || {};
  if (sig.status !== "ok") return <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>{pick}<div className="empty">{T("The readings for this asset are being worked out.")}</div></div>;
  const rows = [["trend", T("Trend")], ["stretch", T("Stretch")], ["flow", T("Flow")]];
  const reg = (ctx.regime || {}).label;
  const n = (v, d = 0) => (v == null ? "—" : Number(v).toFixed(d));
  // Colours carry one meaning each: green or red for direction (above or below, up or down), amber for unusual
  // (stretched, wild, very busy or very quiet), plain when normal. None of them is a buy or sell signal.
  // A trending market whose averages haven't lined up yet (regime.mixed_detail): it says which way it leans and what
  // is still missing, while the measure itself stays "not confirmed" until the 50- and 200-day averages cross.
  const v50r = r.vs_sma_50_pct, v200r = r.vs_sma_200_pct;
  const detail = reg !== "trending_mixed" ? "" : ((ctx.regime || {}).detail
    || (v50r != null && v200r != null ? (v50r < 0 && v200r < 0 && v50r <= v200r ? "down_unconfirmed" : v50r > 0 && v200r > 0 && v50r >= v200r ? "up_unconfirmed" : "between") : "between"));
  const regName = detail === "down_unconfirmed" ? T("Trending down, not yet confirmed") : detail === "up_unconfirmed" ? T("Trending up, not yet confirmed") : (REGIME()[reg] || reg);
  const regTone = { trending_up: "good", trending_down: "bad", ranging: "warn", transitional: "warn", trending_mixed: "warn" }[reg] || "";
  const regPlain = detail === "down_unconfirmed" ? T("The price is below both averages, but the 50-day average is still above the 200-day.")
    : detail === "up_unconfirmed" ? T("The price is above both averages, but the 50-day average is still below the 200-day.")
    : ({ trending_up: T("A clear trend upwards."), trending_down: T("A clear trend downwards."), ranging: T("No clear direction: the price is moving sideways."),
      transitional: T("Changing between a trend and a range."), trending_mixed: T("A strong trend, with the price between its 50- and 200-day averages."), trending: T("A clear trend.") }[reg] || "");
  const rsi = r.rsi, adx = r.adx, v50 = r.vs_sma_50_pct, v200 = r.vs_sma_200_pct, atrP = r.atr_pct_percentile, vol = r.volume_ratio;
  const rsiPlain = rsi == null ? "" : rsi >= 70 ? T("Strong recent rises: stretched up.") : rsi <= 30 ? T("Strong recent falls: stretched down.")
    : rsi >= 55 ? T("Rises have had the edge lately.") : rsi <= 45 ? T("Falls have had the edge lately.") : T("Rises and falls about even.");
  const adxPlain = adx == null ? "" : adx < 20 ? T("No clear trend: the price is drifting rather than heading anywhere.") : adx < 25 ? T("A trend is starting to form.")
    : adx < 40 ? T("A clear trend, whichever way it is going.") : T("A very strong trend, whichever way it is going.");
  const v50Plain = v50 == null ? "" : v50 >= 0 ? T("Above where it has averaged over the last 50 days.") : T("Below where it has averaged over the last 50 days.");
  const v200Plain = v50 == null || v200 == null ? "" : v50 >= 0 && v200 >= 0 ? T("Above both averages: up on the short and the long view.")
    : v50 < 0 && v200 < 0 ? T("Below both averages: down on the short and the long view.")
    : v50 < 0 ? T("A recent drop inside a longer uptrend.") : T("A recent rise inside a longer downtrend.");
  const atrPlain = atrP == null ? T("How far the price typically swings in a day.") : atrP >= 80 ? T("Unusually wild for this asset: wider swings need wider safety exits.")
    : atrP <= 20 ? T("Unusually calm for this asset.") : T("A typical daily swing for this asset.");
  const volPlain = vol == null ? "" : vol >= 1.5 ? T("Much busier than usual.") : vol <= 0.6 ? T("Much quieter than usual.") : vol < 0.9 ? T("A little quieter than usual.") : vol > 1.15 ? T("A little busier than usual.") : T("About normal trading.");
  // Each part's real figure beside its score, so a score is never mistaken for a percentage (shown on phones too).
  const pc = (x, d = 1) => (x == null ? null : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(Number(x)).toFixed(d) + "%");
  const figure = (id) => {
    if (id === "moving_averages") return v50r == null ? "" : T("Price {a} vs the 50-day, {b} vs the 200-day", { a: pc(v50r, 0), b: v200r == null ? "—" : pc(v200r, 0) });
    if (id === "ichimoku") return ({ above: T("Price above the cloud"), below: T("Price below the cloud"), inside: T("Price inside the cloud") })[r.cloud] || "";
    if (id === "macd") return r.macd == null ? "" : T("MACD line {v}", { v: Number(r.macd).toPrecision(3) });
    if (id === "rsi") return r.rsi == null ? "" : T("RSI {v}", { v: Math.round(r.rsi) });
    if (id === "stochastic") return r.stoch_k == null ? "" : T("Stochastic {v} out of 100", { v: Math.round(r.stoch_k) });
    if (id === "bollinger") return r.bb_position == null ? "" : T("{p}% of the way from the lower to the upper band", { p: Math.round(r.bb_position * 100) });
    if (id === "momentum") return r.change_7d == null ? "" : r.atr_pct ? T("{m} in 7 days; it usually moves about {u} in a week", { m: pc(r.change_7d), u: Number(r.atr_pct * Math.sqrt(7)).toFixed(0) + "%" }) : T("{m} in 7 days", { m: pc(r.change_7d) });
    if (id === "macd_acceleration") return r.macd_histogram == null ? "" : T("Histogram {v}", { v: Number(r.macd_histogram).toPrecision(3) });
    if (id === "obv" || id === "heavy_volume") return r.volume_ratio == null ? "" : T("Volume ×{v} of usual", { v: Number(r.volume_ratio).toFixed(2) });
    return "";
  };
  const facts = [
    [T("RSI (14)"), n(rsi), r.rsi_percentile != null ? T("lower than {p}% of the last year", { p: Math.round(100 - r.rsi_percentile) }) : "", rsiPlain, rsi != null && (rsi >= 70 || rsi <= 30) ? "warn" : ""],
    [T("ADX, trend strength"), n(adx), ({ Strong: T("Strong"), Weak: T("Weak"), Moderate: T("Moderate"), Developing: T("Developing") })[(ctx.trend_strength || {}).label] || "", adxPlain, ""],
    [T("Price vs 50-day average"), v50 == null ? "—" : signed(v50) + "%", "", v50Plain, tone(v50)],
    [T("Price vs 200-day average"), v200 == null ? "—" : signed(v200) + "%", "", v200Plain, tone(v200)],
    [T("Volatility (ATR)"), r.atr_pct == null ? "—" : n(r.atr_pct, 1) + "%", atrP != null ? T("higher than {p}% of the last year", { p: Math.round(atrP) }) : "", atrPlain, atrP != null && (atrP >= 80 || atrP <= 20) ? "warn" : ""],
    [T("Volume vs usual"), vol == null ? "—" : "×" + n(vol, 2), "", volPlain, vol != null && (vol >= 1.5 || vol <= 0.6) ? "warn" : ""],
  ];
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      {pick}
      <section className="card">
        <h2>{T("Where the readings stand")}</h2>
        <p className="sub">{T("From the last finished daily candle ({day}). Each runs from −100 to +100; the line shows the last four months.", { day: dayMonth(sig.as_of) })}
          {paysDividends && hist.some((h) => h.day >= OLD_DAYS[0] && h.day <= OLD_DAYS[1]) ? " " + T("1 to 24 Dec 2026 on this line used prices adjusted for dividends; the other days use prices as traded.") : ""}</p>
        {reg && <div className={"rstate " + regTone}><span className="m">{T("Regime")}</span> <b>{regName}</b>{regPlain && <span className="m"> · {regPlain}</span>}</div>}
        <div className="rgrid">
          {rows.map(([k, name]) => {
            const c = cl[k] || {};
            return (
              <div key={k} className="rcol">
                <div className="rhead"><span>{name}</span><span className="m">{HORIZON()[c.horizon] || c.horizon || ""}</span></div>
                <div className="rbig"><Pill v={c.percent} size="huge" /></div>
                <div className="rlab">{label(c.label)}</div>
                <Spark hist={hist} k={k} />
              </div>
            );
          })}
        </div>
      </section>
      {rows.map(([k]) => {
        const comps = (cl[k] || {}).components || {};
        const parts = PARTS()[k].filter(([id]) => id in comps);
        if (!parts.length) return null;
        const [title, sub] = BEHIND()[k];
        return (
          <section key={k} className="card">
            <h2>{title}</h2>
            <p className="sub">{sub}</p>
            <div className="parts">
              {parts.map(([id, name, tip]) => {
                const v = comps[id] && comps[id].percent;
                const has = v != null && isFinite(v);
                const fig = figure(id);
                return (
                  <div key={id} className="part">
                    <span title={tip}>{name}{fig && <span className="pfig">{fig}</span>}</span>
                    <span className="ptrack"><span className="pzero" />{has && <span className={"pfill " + tone(v)} style={{ left: v >= 0 ? "50%" : `${50 + v / 2}%`, width: `${Math.abs(v) / 2}%` }} />}</span>
                    {has ? <b className={tone(v)}>{signed(v)}</b> : <span className="m">{T("no data")}</span>}
                  </div>
                );
              })}
            </div>
          </section>
        );
      })}
      <section className="card">
        <h2>{T("Market context: the raw figures")}</h2>
        <p className="sub">{T("The figures the readings are built from, in their usual units. Green or red shows direction, amber shows something unusual; neither is a signal to buy or sell.")}</p>
        <div className="facts-table">
          {facts.map(([k, v, s, plainText, tn]) => (
            <div key={k}>
              <span className="m">{k}</span><b className={tn}>{v}</b>
              {plainText && <span className="fplain">{plainText}</span>}
              {s && <span className="m">{s}</span>}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Spark({ hist, k }) {
  const pts = (hist || []).filter((h) => h[k] != null);
  if (pts.length < 3) return <div className="m" style={{ fontSize: 12.5, height: 64 }}>{T("History builds up day by day.")}</div>;
  const W = 300, H = 64, Y = (v) => H / 2 - (v / 100) * (H / 2 - 3);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${((i / (pts.length - 1)) * W).toFixed(1)} ${Y(p[k]).toFixed(1)}`).join(" ");
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" style={{ width: "100%", height: H, display: "block" }} aria-hidden="true">
        <line x1="0" x2={W} y1={H / 2} y2={H / 2} stroke="var(--ang-border)" />
        <path d={d} fill="none" stroke={toneColour(scoreTone(pts.map((p) => p[k])))} strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="axis"><span>{dayMonth(pts[0].day)}</span><span>{dayMonth(pts[pts.length - 1].day)}</span></div>
    </div>
  );
}
