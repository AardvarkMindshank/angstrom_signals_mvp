import React from "react";
import { T } from "../../lib/i18n.js";
import { signed, tone, dayMonth } from "../../lib/format.js";
import { label, REGIME, HORIZON } from "./words.js";

// Each reading's parts (signals_v2.CLUSTERS): name and a one-line hover note. Each reading is the plain average of
// the parts that have data.
const PARTS = () => ({
  trend: [["moving_averages", T("Moving averages (50, 200 days)"), T("Where the price sits against its 50- and 200-day averages.")],
    ["ichimoku", T("Ichimoku cloud"), T("Whether the price is above, inside or below the Ichimoku cloud.")],
    ["macd", T("MACD line"), T("Whether the 12-day average is above or below the 26-day one, and by how much.")]],
  stretch: [["rsi", T("RSI (14)"), T("How strong recent rises have been against recent falls.")],
    ["stochastic", T("Stochastic (14, 3)"), T("Where the price sits within its range of the last 14 days.")],
    ["bollinger", T("Bollinger position (20, 2)"), T("How far the price is from its 20-day average, against its usual swings.")],
    ["momentum", T("7-day move"), T("How much the price has moved over the last week.")],
    ["macd_acceleration", T("MACD histogram"), T("Whether the trend is speeding up or slowing down.")]],
  flow: [["obv", T("On-balance volume"), T("Whether more volume has traded on up days or on down days.")],
    ["heavy_volume", T("Heavy-volume candle"), T("Whether the latest unusually busy day closed up or down.")]],
});
const BEHIND = () => ({
  trend: [T("What's behind the Trend"), T("Each part from −100 to +100; the Trend is their average.")],
  stretch: [T("What's behind the Stretch"), T("Each part from −100 to +100; the Stretch is their average.")],
  flow: [T("What's behind the Flow"), T("Each part from −100 to +100; the Flow is their average.")],
});

// Trend, Stretch and Flow: where each stands, how it got there over the last months, and what is behind it.
export default function Readings({ f, hist }) {
  const sig = f.signals || {};
  const cl = sig.clusters || {};
  const r = sig.readings || {};
  const ctx = sig.context || {};
  if (sig.status !== "ok") return <div className="empty">{T("The readings for this asset are being worked out.")}</div>;
  const rows = [["trend", T("Trend")], ["stretch", T("Stretch")], ["flow", T("Flow")]];
  const reg = (ctx.regime || {}).label;
  const n = (v, d = 0) => (v == null ? "—" : Number(v).toFixed(d));
  // Colours carry one meaning each: green or red for direction (above or below, up or down), amber for unusual
  // (stretched, wild, very busy or very quiet), plain when normal. None of them is a buy or sell signal.
  const regTone = { trending_up: "good", trending_down: "bad", ranging: "warn", transitional: "warn", trending_mixed: "warn" }[reg] || "";
  const regPlain = { trending_up: T("A clear trend upwards."), trending_down: T("A clear trend downwards."), ranging: T("No clear direction: the price is moving sideways."),
    transitional: T("Changing between a trend and a range."), trending_mixed: T("Trending, but the signs disagree on the direction."), trending: T("A clear trend.") }[reg] || "";
  const rsi = r.rsi, adx = r.adx, v50 = r.vs_sma_50_pct, v200 = r.vs_sma_200_pct, atrP = r.atr_pct_percentile, vol = r.volume_ratio;
  const rsiPlain = rsi == null ? "" : rsi >= 70 ? T("Strong recent rises: stretched up.") : rsi <= 30 ? T("Strong recent falls: stretched down.")
    : rsi >= 55 ? T("Rises have had the edge lately.") : rsi <= 45 ? T("Falls have had the edge lately.") : T("Rises and falls about even.");
  const adxPlain = adx == null ? "" : adx < 20 ? T("No clear trend: the price is drifting rather than heading anywhere.") : adx < 25 ? T("A trend is starting to form.")
    : adx < 40 ? T("A clear trend, whichever way it is going.") : T("A very strong trend, whichever way it is going.");
  const v50Plain = v50 == null ? "" : v50 >= 0 ? T("Above where it has averaged over the last 50 days.") : T("Below where it has averaged over the last 50 days.");
  const v200Plain = v50 == null || v200 == null ? "" : v50 >= 0 && v200 >= 0 ? T("Above both averages: up on the short and the long view.")
    : v50 < 0 && v200 < 0 ? T("Below both averages: down on the short and the long view.")
    : v50 < 0 ? T("A recent drop inside a longer uptrend.") : T("A recent rise inside a longer downtrend.");
  const atrPlain = atrP == null ? T("How far the price typically swings in a day.") : atrP >= 80 ? T("Unusually wild for this asset: wider swings need wider stops.")
    : atrP <= 20 ? T("Unusually calm for this asset.") : T("A typical daily swing for this asset.");
  const volPlain = vol == null ? "" : vol >= 1.5 ? T("Much busier than usual.") : vol <= 0.6 ? T("Much quieter than usual.") : vol < 0.9 ? T("A little quieter than usual.") : vol > 1.15 ? T("A little busier than usual.") : T("About normal trading.");
  const facts = [
    [T("RSI (14)"), n(rsi), r.rsi_percentile != null ? T("lower than {p}% of the last year", { p: Math.round(100 - r.rsi_percentile) }) : "", rsiPlain, rsi != null && (rsi >= 70 || rsi <= 30) ? "warn" : ""],
    [T("ADX, trend strength"), n(adx), ({ Strong: T("Strong"), Weak: T("Weak"), Moderate: T("Moderate") })[(ctx.trend_strength || {}).label] || "", adxPlain, ""],
    [T("Price vs 50-day average"), v50 == null ? "—" : signed(v50) + "%", "", v50Plain, tone(v50)],
    [T("Price vs 200-day average"), v200 == null ? "—" : signed(v200) + "%", "", v200Plain, tone(v200)],
    [T("Volatility (ATR)"), r.atr_pct == null ? "—" : n(r.atr_pct, 1) + "%", atrP != null ? T("higher than {p}% of the last year", { p: Math.round(atrP) }) : "", atrPlain, atrP != null && (atrP >= 80 || atrP <= 20) ? "warn" : ""],
    [T("Volume vs usual"), vol == null ? "—" : "×" + n(vol, 2), "", volPlain, vol != null && (vol >= 1.5 || vol <= 0.6) ? "warn" : ""],
  ];
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      <section className="card">
        <h2>{T("Where the readings stand")}</h2>
        <p className="sub">{T("From the last finished daily candle ({day}). Each runs from −100 to +100; the line shows the last four months.", { day: dayMonth(sig.as_of) })}</p>
        {reg && <div className={"rstate " + regTone}><span className="m">{T("Market state")}</span> <b>{REGIME()[reg] || reg}</b>{regPlain && <span className="m"> · {regPlain}</span>}</div>}
        <div className="rgrid">
          {rows.map(([k, name]) => {
            const c = cl[k] || {};
            return (
              <div key={k} className="rcol">
                <div className="rhead"><span>{name}</span><span className="m">{HORIZON()[c.horizon] || c.horizon || ""}</span></div>
                <div className={"rbig " + tone(c.percent)}>{signed(c.percent)}</div>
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
                return (
                  <div key={id} className="part">
                    <span title={tip}>{name}</span>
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
  const last = pts[pts.length - 1][k];
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" style={{ width: "100%", height: H, display: "block" }} aria-hidden="true">
        <line x1="0" x2={W} y1={H / 2} y2={H / 2} stroke="var(--ang-border)" />
        <path d={d} fill="none" stroke={last >= 0 ? "var(--good)" : "var(--bad)"} strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="axis"><span>{dayMonth(pts[0].day)}</span><span>{dayMonth(pts[pts.length - 1].day)}</span></div>
    </div>
  );
}
