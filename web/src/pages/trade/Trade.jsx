import React, { useEffect, useState } from "react";
import { T, lang } from "../../lib/i18n.js";
import { price, moment } from "../../lib/format.js";
import { call } from "../../lib/service.js";

// ⛵ Trade › George, the autopilot (10 Dec 2026, Angus and Drew; mock-up "AI Analyst mock-up", desktop
// "Opportunities"). "Beautiful and simple": George and his one-paragraph read of the markets at the top, a storm
// warning when a big release is near, then the possible trades on the left and the chosen one on the right: why it is
// here, what else agrees or disagrees, a laddered entry, where the idea is wrong and the targets. Members check the
// chart and decide; nothing here places an order.

const MARKET = () => ({ crypto: T("Crypto"), equity: T("Stocks"), commodity: T("Commodities"), forex: T("Forex") });
const STATE = () => ({ uptrend: [T("Uptrend"), "low"], downtrend: [T("Downtrend"), "high"], mixed: [T("Mixed"), "flat"] });
const WHY = () => ({
  "the near edge of the Sonar zone": T("the near edge of the Sonar zone"),
  "the far edge of the Sonar zone": T("the far edge of the Sonar zone"),
  "around today's price": T("around today's price"),
  "half a daily range away": T("half a daily range away"),
  "the middle of the entry zone": T("the middle of the entry zone"),
  "options max pain": T("options max pain"),
  "just before the biggest long-liquidation cluster": T("just before the biggest long-liquidation cluster"),
  "just before the nearest long-liquidation cluster": T("just before the nearest long-liquidation cluster"),
  "just before the biggest short-liquidation cluster": T("just before the biggest short-liquidation cluster"),
  "just before the nearest short-liquidation cluster": T("just before the nearest short-liquidation cluster"),
});
const FROM = () => ({ zone: T("the next Sonar zone"), liquidation: T("the liquidation cluster"), atr: T("one daily range") });
const LABEL = () => ({
  "News mood": T("News mood"), "Time of year": T("Time of year"), "Futures crowding": T("Futures crowding"), Funding: T("Funding"),
  Analysts: T("Analysts"), "Room to the analysts' target": T("Room to the analysts' target"), "After earnings": T("After earnings"),
  Speculators: T("Speculators"), "US stocks": T("US stocks"), "Rate gap": T("Rate gap"), Earnings: T("Earnings"),
});
const LEAN = () => ({ with: ["✓", T("with the idea"), "good"], against: ["✗", T("against it"), "bad"], neutral: ["•", T("neutral"), "m"], caution: ["!", T("take care"), "warn"] });
const dir = (o) => (o.direction === "long" ? [T("Long"), "low"] : [T("Short"), "high"]);

export function GeorgeBot({ size = 56 }) {
  // George: a small original robot with a sailor's cap (drawn here; artwork for the videos comes later)
  return (
    <svg className="george" width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={T("George, the autopilot")}>
      <line x1="32" y1="6" x2="32" y2="13" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="32" cy="5" r="3" fill="var(--t-gold, #f0b93c)" />
      <rect x="12" y="13" width="40" height="32" rx="11" fill="var(--ang-surface, #fff)" stroke="currentColor" strokeWidth="2.5" />
      <rect x="17" y="10" width="30" height="7" rx="3.5" fill="currentColor" />
      <circle cx="24.5" cy="28" r="4.5" fill="var(--t-blue, #1d4ed8)" /><circle cx="39.5" cy="28" r="4.5" fill="var(--t-blue, #1d4ed8)" />
      <circle cx="26" cy="26.5" r="1.4" fill="#fff" /><circle cx="41" cy="26.5" r="1.4" fill="#fff" />
      <path d="M24 37 Q32 42 41 36" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="20" y="47" width="24" height="12" rx="5" fill="currentColor" opacity=".85" />
      <circle cx="32" cy="53" r="3" fill="none" stroke="var(--ang-surface, #fff)" strokeWidth="1.6" />
      <path d="M32 50v6M29 53h6" stroke="var(--ang-surface, #fff)" strokeWidth="1.2" />
    </svg>
  );
}

export default function Trade() {
  const [d, setD] = useState(undefined);
  const [pick, setPick] = useState(null);
  useEffect(() => {
    let live = true;
    call(`/trade/george?lang=${lang}`, { timeout: 60000 })
      .then((x) => live && setD(x)).catch(() => live && setD({ available: false, error: true }));
    return () => { live = false; };
  }, []);
  const hero = (text, sub) => (
    <div className="trhero">
      <GeorgeBot />
      <div className="trhero-t">
        <h1>{T("George, your autopilot")}</h1>
        <p>{text}</p>
        {sub && <span className="lbl">{sub}</span>}
      </div>
    </div>
  );
  if (d === undefined) return <div className="page trade">{hero(T("Loading…"))}</div>;
  if (!d.available) return <div className="page trade">{hero(d.error ? T("George's list couldn't be loaded just now. Please try again in a minute.") : T("George hasn't finished his first watch yet. The list appears here within 4 hours."))}</div>;
  const opps = d.opportunities || [];
  const ready = opps.filter((o) => !o.almost), almost = opps.filter((o) => o.almost);
  const sel = opps.find((o) => o.key + o.direction === pick) || opps[0];
  const cx = d.context || {};
  const st = STATE();
  return (
    <div className="page trade">
      {hero(d.summary || T("George, the autopilot, watches the markets for you and lists the possible trades that pass every stage of a ready-made funnel. You check the chart and decide."),
        T("Last watch {when} · next about {next}", { when: moment(d.generated_at), next: moment(d.next_at) }))}
      {cx.storm && (
        <div className="trstorm" role="status">
          <b>⚑ {T("Storm warning: {name}, {when}", { name: cx.storm.name, when: moment(cx.storm.at) })}</b>
          <span>{T("Big releases can move prices sharply in either direction, whatever the charts say. Many traders wait until it has passed, or trade smaller.")}</span>
        </div>
      )}
      <div className="trmarkets">
        {Object.entries(d.markets || {}).map(([m, v]) => (
          <span key={m} className="trchip" title={v.share_up == null ? "" : T("{up} of {n} in a daily uptrend", { up: v.up, n: v.up + v.down })}>
            {MARKET()[m] || m} <span className={"inpill " + (st[v.state] || st.mixed)[1]}>{(st[v.state] || st.mixed)[0]}</span>
          </span>
        ))}
      </div>
      {opps.length === 0 ? <p className="sub">{T("Nothing passed every stage on this watch. That is an answer too: no setup fits right now.")}</p> : (
        <div className="trgrid">
          <section className="trlist" aria-label={T("Possible trades · {n}", { n: opps.length })}>
            {ready.length > 0 && <b className="trh">{T("Ready now · {n}", { n: ready.length })}</b>}
            {ready.map((o) => <Opp key={o.key + o.direction} o={o} sel={sel} setPick={setPick} />)}
            {almost.length > 0 && <>
              <b className="trh">{T("Almost ready · {n}", { n: almost.length })}</b>
              <span className="lbl">{T("Passed every stage except the last one, the entry trigger. Worth watching; not ready yet.")}</span>
            </>}
            {almost.map((o) => <Opp key={o.key + o.direction} o={o} sel={sel} setPick={setPick} />)}
          </section>
          {sel && <Detail o={sel} />}
        </div>
      )}
      <p className="inp m">{T("George describes which assets fit tested rules and where conditions change. It is not financial advice, and nothing here places an order.")}</p>
    </div>
  );
}

function Opp({ o, sel, setPick }) {
  const on = sel && o.key === sel.key && o.direction === sel.direction;
  const [dw, dc] = dir(o);
  return (
    <button type="button" className={"tropp" + (on ? " on" : "") + (o.almost ? " almost" : "")} aria-pressed={on} onClick={() => setPick(o.key + o.direction)}>
      <span className="inrow"><b>{o.name}</b><span className={"inpill " + dc}>{dw}</span></span>
      <span className="lbl">{MARKET()[o.market]} · {T(o.setup)}</span>
      <span className="trlean"><span className="good">✓ {o.with || 0}</span> <span className="bad">✗ {o.against || 0}</span></span>
    </button>
  );
}

function Detail({ o }) {
  const lv = o.levels || {};
  const why = WHY(), from = FROM(), lab = LABEL(), lean = LEAN();
  const [dw, dc] = dir(o);
  return (
    <section className="incard trdetail">
      <div className="inrow"><b className="trh">{o.name}</b><span className={"inpill " + dc}>{dw}</span></div>
      {o.almost
        ? <p className="lbl">{T("Almost ready: passed {stages}; waiting for {last}.", { stages: (o.stages || []).map((s) => `${T(s.stage)} (${s.timeframe})`).join(" → "), last: T(o.waiting_for || "") })}</p>
        : <p className="lbl">{T("Passed every stage of {setup}:", { setup: T(o.setup) })} {(o.stages || []).map((s) => `${T(s.stage)} (${s.timeframe})`).join(" → ")}</p>}
      {(o.context || []).length > 0 && <>
        <b className="trsub">{T("What else the app sees")}</b>
        <div className="trctx">
          {o.context.map((c, i) => {
            const [mark, word, tone] = lean[c.lean] || lean.neutral;
            return <div key={i} className="inrow"><span><span className={tone} aria-hidden="true">{mark}</span> {lab[c.label] || c.label}</span><span className="lbl">{c.score != null ? (c.score > 0 ? "+" : "") + c.score + " · " : c.note ? (c.label === "Earnings" ? T("in {n} days", { n: c.days }) : T(c.note)) + " · " : ""}{word}</span></div>;
          })}
        </div>
      </>}
      {lv.note ? <p className="sub">{T("No levels for this one: not enough candles.")}</p> : <>
        <b className="trsub">{T("A laddered entry")}</b>
        <div className="trladder">
          {(lv.ladder || []).map((s, i) => (
            <div key={i} className="inrow"><span><b>{price(s.price)}</b> <span className="lbl">{Math.round(s.share * 100)}%</span></span><span className="lbl">{why[s.why] || s.why}</span></div>
          ))}
        </div>
        <div className="trlv">
          <div className="inrow"><span className="inpill high">{T("Wrong if")}</span><span>{o.direction === "long" ? T("a daily close below {p}", { p: price(lv.wrong_if && lv.wrong_if.price) }) : T("a daily close above {p}", { p: price(lv.wrong_if && lv.wrong_if.price) })}</span></div>
          <div className="inrow"><span className="inpill low">{T("Target 1")}</span><span><b>{price(lv.target_1 && lv.target_1.price)}</b> <span className="lbl">{from.atr}</span></span></div>
          {lv.target_2 && <div className="inrow"><span className="inpill low">{T("Target 2")}</span><span><b>{price(lv.target_2.price)}</b> <span className="lbl">{from[lv.target_2.from] || ""}</span></span></div>}
          {lv.max_pain != null && <div className="inrow"><span className="inpill flat">{T("Max pain")}</span><span><b>{price(lv.max_pain)}</b> <span className="lbl">{T("the next options expiry")}</span></span></div>}
          {lv.reward_risk != null && <div className="inrow"><span className="inpill flat">{T("Reward : risk")}</span><span>{T("about {r} : 1 to Target 1, from the average entry", { r: lv.reward_risk })}</span></div>}
        </div>
        <p className="lbl">{T("Price {p} when George looked. Levels come from the Sonar zones, the daily range, the liquidation clusters and options max pain.", { p: price(lv.price) })}</p>
      </>}
      <a className="btn" href={`#asset/${encodeURIComponent(o.key)}`}>{T("Open the chart")}</a>
    </section>
  );
}
