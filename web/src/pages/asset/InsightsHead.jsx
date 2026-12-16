import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { usd, pct, compact, dayMonthYear, monthYear, dateWeekday, moment, weekdayOf, dayNameOf, clock } from "../../lib/format.js";
import { assetRate } from "../../lib/service.js";
import { Rock } from "../../components/Rock.jsx";
import Icon from "../../components/Icon.jsx";
import { assetHref } from "../../components/Search.jsx";
import { yearRange, typicalMove, athSpot, dilutionFlag, circulatingShare, ratingSplit, RATING_TONE } from "../../lib/insights.js";

// 🔎 The top of an asset page (6 Dec 2026, mock-ups 1 and 2 of "New asset insights"): the company's or project's own
// links, then for a stock the 52-week range with the analysts' view and the next company event, and for a coin how
// far it is from its all-time high and how much of its supply is still to come.

const I = {
  website: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18" /></>,
  ir: <path d="M4 19V5M4 19h16M8 15l3-4 3 2 5-6" />,
  sec: <><path d="M7 3h7l4 4v14H7z" /><path d="M14 3v4h4M10 12h5M10 16h5" /></>,
  whitepaper: <><path d="M7 3h7l4 4v14H7z" /><path d="M14 3v4h4M10 12h5M10 16h5" /></>,
  explorer: <><path d="M4 7l8-4 8 4v10l-8 4-8-4z" /><path d="M4 7l8 4 8-4M12 11v10" /></>,
  x: <path d="M4 4l16 16M20 4L4 20" />,
  github: <path d="M8 8l-4 4 4 4M16 8l4 4-4 4M13 6l-2 12" />,
  reddit: <path d="M4 5h16v11H9l-5 4z" />,
  etoro: <path d="M14 4h6v6M20 4l-9 9M18 14v5H5V6h5" />,
};
const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return ""; } };

function LinkRow({ links, stock, symbol }) {
  const l = { ...(links || {}) };
  if (stock && symbol) l.etoro = `https://www.etoro.com/markets/${encodeURIComponent(symbol.toLowerCase())}`;
  const name = {
    website: stock ? T("Company website") : T("Website"), ir: T("Investor relations"), sec: T("Filings at the SEC"),
    whitepaper: T("Whitepaper"), explorer: T("Block explorer"), x: T("On X"), github: T("Code on GitHub"),
    reddit: T("Community on Reddit"), etoro: T("Open on eToro"),
  };
  const more = { ir: T("results, presentations, calls"), sec: T("annual and quarterly reports, insider forms"),
    github: T("developer activity") };
  const order = ["website", "ir", "sec", "whitepaper", "explorer", "x", "github", "reddit", "etoro"].filter((k) => l[k]);
  if (!order.length) return null;
  return (
    <div className="inlinks">
      {order.map((k) => {
        const tip = [name[k], more[k] || (k === "website" || k === "explorer" ? host(l[k]) : "")].filter(Boolean).join(" · ");
        return (
          <a key={k} className="inlink" href={l[k]} target="_blank" rel="noopener noreferrer" title={tip} aria-label={tip}>
            <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{I[k]}</svg>
          </a>
        );
      })}
    </div>
  );
}

// Links in the header, under the name (stocks and coins).
export function HeadLinks({ ins, crypto, symbol }) {
  if (!ins || !ins.links) return null;
  return <LinkRow links={ins.links} stock={!crypto} symbol={symbol} />;
}

export function Range52({ bars, price, fmt }) {
  const money = fmt || usd;
  const r = yearRange(bars, price);
  if (!r) return null;
  const at = Math.round(r.pos * 100);
  return (
    <div className="incard inrange">
      <div className="inrow"><span className="m">{T("52-week range")}</span><b>{T("{p}% of the way up", { p: at })}</b></div>
      <div className="inbar" role="img" aria-label={T("The price is {p}% of the way from the year's low to its high.", { p: at })}>
        <i className="intrack" />
        <i className="inband" style={{ left: r.band[0] * 100 + "%", width: Math.max(2, (r.band[1] - r.band[0]) * 100) + "%" }} title={T("Where the price spent most of the year")} />
        <i className="innow" style={{ left: at + "%" }} />
        <span className="innowl" style={{ left: Math.max(4, Math.min(96, at)) + "%" }}>{T("now")}</span>
      </div>
      <div className="inrow ends"><span><b>{money(r.low)}</b> <span className="m">{T("low")} · {dayMonthYear(r.lowDay)}</span></span><span><b>{money(r.high)}</b> <span className="m">{T("high")} · {dayMonthYear(r.highDay)}</span></span></div>
      <span className="inp">
        {r.belowHigh < 0.5 ? T("At the year's high.") : r.pos >= 0.5 ? T("{p}% below the year's high.", { p: r.belowHigh.toFixed(1) }) : T("{p}% above the year's low.", { p: r.aboveLow.toFixed(1) })}
        {" "}{T("The shaded part is where the price spent most of the year.")}
      </span>
    </div>
  );
}

export const RATING = () => ({ strong_buy: T("Strong buy"), buy: T("Buy"), hold: T("Hold"), underperform: T("Underperform"), sell: T("Sell"), strong_sell: T("Strong sell") });

function AnalystChip({ ins, price, assetKey }) {
  const a = (ins && ins.analysts) || {};
  if (!a.key || a.key === "none" || !a.count) return null;
  const tgt = (a.target || {}).mean;
  const tone = RATING_TONE[a.key] || "";
  return (
    <a className={"inchip " + (tone || "flat")} href={assetHref(assetKey, "earnings")} title={T("What analysts say: open the full card")}>
      <span className="l">{T("Analysts")}</span>
      <b>{RATING()[a.key] || a.key}</b>
      <span className="s">{T("{n} analysts", { n: (ratingSplit(a.trend) || {}).total || a.count })}{tgt ? ` · ${T("target {p}", { p: usd(tgt) })}${price ? ` (${pct((tgt / price - 1) * 100, 1)})` : ""}` : ""}</span>
    </a>
  );
}

function EventChip({ row, ins, div, assetKey }) {
  const today = new Date().toISOString().slice(0, 10);
  const ev = [];
  if (row.next_earnings && row.next_earnings >= today) ev.push({ d: row.next_earnings, k: "earnings" });
  if (div && div.next_ex && div.next_ex >= today) ev.push({ d: div.next_ex, k: "div" });
  if (!ev.length) return null;
  const e = ev.sort((a, b) => (a.d < b.d ? -1 : 1))[0];
  const usual = e.k === "earnings" ? typicalMove(ins) : null;
  return (
    <a className="inchip co" href={assetHref(assetKey, "earnings")} title={T("Open the Earnings & options tab")}>
      <span className="l">{T("Next company event")}</span>
      <b>{e.k === "earnings" ? T("Earnings") : T("Ex-dividend")}</b>
      <span className="s">{dateWeekday(e.d)}{usual != null ? ` · ${T("usually moves ±{p}%", { p: usual.toFixed(1) })}` : ""}
        {e.k === "div" && div.last_amount ? ` · ${T("about ${a} a share", { a: div.last_amount.toFixed(2) })}` : ""}</span>
    </a>
  );
}

// 🏛️ Next rate decision (phase 5 C1, design approved by Angus 16 Dec 2026): the next scheduled interest-rate decision
// of the banks of the currencies this pair trades in. The same box turns into "Rocks ahead" from the trading day before
// the decision until it happens; it keeps its size, so nothing moves. Times in the member's own time zone.
export function RateChip({ assetKey }) {
  const [box, setBox] = useState(undefined);
  useEffect(() => {
    let live = true;
    setBox(undefined);
    const load = () => assetRate(assetKey).then((r) => live && setBox(r.box || null)).catch(() => live && setBox((b) => (b === undefined ? null : b)));
    load();
    const t = setInterval(load, 10 * 60 * 1000);      // a page left open still turns calm again after the decision
    return () => { live = false; clearInterval(t); };
  }, [assetKey]);
  const href = assetHref(assetKey, "chart");
  const calm = (b, s, busy) => <a className="inchip rate flat" href={href} aria-busy={busy || undefined}>
    <span className="l"><Icon n="landmark" size={14} /> {T("Next rate decision")}</span><b>{b}</b><span className="s">{s}</span></a>;
  if (box === undefined) return calm("…", "\u00a0", true);
  if (box === null) return calm("—", T("Not available just now"));
  const next = box.next || [];
  const names = next.map((n) => n.name);
  const two = (a, b) => T("{a} and {b}", { a, b });
  // days counted from the member's own calendar day (a Fed decision at 18:00 UTC is the next morning in Bangkok)
  const days = (iso) => { const d = new Date(iso), t = new Date(); return Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(t.getFullYear(), t.getMonth(), t.getDate())) / 864e5); };
  const at = (n) => (n.approx ? "~" : "") + clock(n.at);
  // decisions on different days inside the warning are a day apart at most: the weekday alone keeps the line short
  const dayName = dayNameOf;
  const title = !names.length ? T("Not yet published")
    : box.warning ? (names.length > 1 ? T("{a} and {b} decisions", { a: names[0], b: names[1] }) : T("{bank} decision", { bank: names[0] }))
    : names.length > 1 ? two(names[0], names[1]) : names[0];
  const n0 = next[0];
  const d0 = n0 ? days(n0.at) : null;
  const sameDay = next.every((n) => weekdayOf(n.at) === weekdayOf(n0.at));
  const when = !n0 ? "" : box.warning
    ? (sameDay ? `${weekdayOf(n0.at)} · ${next.map((n) => (next.length > 1 ? n.bank + " " : "") + at(n)).join(", ")}`
      : next.map((n) => `${n.bank} ${dayName(n.at)} ${at(n)}`).join(" · ")) + " " + T("your time")
    : `${weekdayOf(n0.at)} · ${d0 === 0 ? T("today") : d0 === 1 ? T("tomorrow") : T("in {n} days", { n: d0 })}`;
  const pending = [...(box.unknown || []).map((u) => `${u.bank}: ${T("not yet published")}`),
    ...(box.no_bank || []).map((c) => T("{ccy}: no central bank calendar", { ccy: c }))];
  const tip = box.warning
    ? T("Rocks ahead: {what}. Prices can jump when a central bank announces its interest-rate decision. Shown from the trading day before until the decision. It says nothing about what the bank will decide. Tap to see it on the chart.",
      { what: next.map((n) => `${n.name}, ${moment(n.at)}`).join("; ") })
    : T("The next scheduled interest-rate decision for this pair's banks. Unscheduled (emergency) meetings aren't shown. Tap to see them on the chart.");
  return (
    <a className={"inchip rate " + (box.warning ? "rockwarn" : "flat")} href={href} title={[tip, ...(box.unknown || []).map((u) => `${u.name}: ${T("not yet published")}`)].join("\n")}>
      <span className="l">{box.warning ? <Rock size={12} /> : <Icon n="landmark" size={14} />} {box.warning ? T("Rocks ahead") : T("Next rate decision")}</span>
      <b>{title}</b>
      <span className="s">{[when, ...pending].filter(Boolean).join(" · ")}</span>
    </a>
  );
}

// Under the key-figure tiles, for a stock: the year's range, the analysts' view and the next company event.
export function StockStrip({ row, ins, div, price, assetKey }) {
  const range = <Range52 bars={row.prices} price={price} />;
  const a = <AnalystChip ins={ins} price={price} assetKey={assetKey} />, e = <EventChip row={row} ins={ins} div={div} assetKey={assetKey} />;
  return (
    <section className="instrip" aria-label={T("The year's range and what's next")}>
      {range}
      <div className="inchips">{a}{e}</div>
    </section>
  );
}

function AthCard({ ins, price }) {
  const ath = ins.ath || {}, atl = ins.atl || {};
  const s = athSpot(price, ath.price, atl.price);
  if (!s) return null;
  const off = s.off;
  return (
    <div className="incard inath">
      <div className="inrow"><span className="m">{T("From its all-time high")}</span><b className={"inbig " + (off <= -1 ? "bad" : "good")}>{off > -0.5 ? T("at the high") : pct(off, 1)}</b></div>
      <div className="inlog" role="img" aria-label={T("On a log scale between the all-time low and high, the price is {p}% of the way up.", { p: Math.round(s.pos * 100) })}>
        <i className="inline" /><i className="inlo" /><i className="inhi" />
        <i className="inme" style={{ left: `calc(${(s.pos * 100).toFixed(1)}% - 9px)` }} />
      </div>
      <div className="inrow ends"><span className="m">{T("low")} {usd(atl.price)}{atl.date ? ` · ${monthYear(atl.date)}` : ""}</span><span className="m">{T("high")} {usd(ath.price)}{ath.date ? ` · ${monthYear(ath.date)}` : ""}</span></div>
      <span className="inp">{s.times >= 1.05 ? T("It would need to rise {x}× to make a new high.", { x: s.times.toFixed(1) }) + " " : ""}{T("Shown on a log scale, so the early years don't flatten everything.")}</span>
    </div>
  );
}

function SupplyCard({ ins }) {
  const sup = ins.supply || {};
  const share = circulatingShare(sup);
  const flag = dilutionFlag(ins.market_cap, ins.fdv);
  if (share == null && !flag) return null;
  const word = flag && { low: T("Low dilution risk"), some: T("Some dilution to come"), high: T("High dilution risk") }[flag.level];
  const C = 2 * Math.PI * 15.9, sh = share == null ? 0 : share;
  const coins = (v) => (v == null ? "—" : compact(v).replace("$", ""));
  return (
    <div className="incard">
      <div className="inrow"><b>{T("Supply and dilution")}</b>{word && <span className={"inpill " + flag.level}>{word}</span>}</div>
      <div className="insupply">
        {share != null && (
          <svg width="96" height="96" viewBox="0 0 42 42" role="img" aria-label={T("{p}% of the supply is circulating", { p: Math.round(sh * 100) })}>
            <circle cx="21" cy="21" r="15.9" fill="none" className="inring0" strokeWidth="6" />
            <circle cx="21" cy="21" r="15.9" fill="none" className="inring" strokeWidth="6" strokeDasharray={`${(sh * C).toFixed(2)} ${C.toFixed(2)}`} transform="rotate(-90 21 21)" />
            <text x="21" y="21" textAnchor="middle" className="inringv">{Math.round(sh * 100)}%</text>
            <text x="21" y="27" textAnchor="middle" className="inringl">{T("circulating")}</text>
          </svg>
        )}
        <div className="infacts">
          <span><span className="m">{T("Circulating")}</span> <b>{coins(sup.circulating)}</b></span>
          <span><span className="m">{T("Max supply")}</span> <b>{sup.max ? coins(sup.max) : T("none (no cap)")}</b></span>
          <span><span className="m">{T("Market cap")}</span> <b>{compact(ins.market_cap)}</b> · <span className="m">{T("Fully diluted")}</span> <b>{compact(ins.fdv)}</b></span>
        </div>
      </div>
      {flag && flag.level !== "low" && (
        <div className={"innote " + flag.level}>{T("The fully diluted value is {x}× the market cap: more coins are still to be released, and unlocks often push the price down.", { x: flag.ratio.toFixed(1) })}</div>
      )}
      <span className="inp m">{T("Dilution flag: green under 1.3× fully diluted value to market cap, amber to 2×, red above. From CoinGecko, checked daily.")}</span>
    </div>
  );
}

// Under the key-figure tiles, for a coin: the all-time high and the supply.
export function CoinStrip({ ins, price }) {
  if (!ins) return null;
  return (
    <section className="instrip coin" aria-label={T("All-time high and supply")}>
      <AthCard ins={ins} price={price} />
      <SupplyCard ins={ins} />
    </section>
  );
}

// The coin's categories and launch year for the header's meta line ("Layer 1 · Smart contracts · since 2015").
export function coinMeta(ins) {
  if (!ins) return "";
  const cats = (ins.categories || []).slice(0, 2);
  const yr = ins.genesis ? String(ins.genesis).slice(0, 4) : "";
  return [...cats, yr ? T("since {y}", { y: yr }) : ""].filter(Boolean).join(" · ");
}
