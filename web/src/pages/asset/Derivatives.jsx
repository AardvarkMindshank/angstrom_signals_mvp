import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { maxPain, earningsHistory, dividendOf } from "../../lib/assets.js";
import { usd, compact, pct, tone, dayMonthYear, stamp, num } from "../../lib/format.js";
import { assetOptions, assetMaxPain, assetMaxPainStack } from "../../lib/service.js";
import MaxPainStack from "./MaxPainStack.jsx";
import LiqMap from "./LiqMap.jsx";
import OrderBookHeat from "./OrderBookHeat.jsx";
import { Analysts, EarningsReaction, ExpectedMove, DvolCard, Insiders, Ownership, Crowd } from "./InsightCards.jsx";
import { extra } from "../../lib/store.js";

// Crypto: the futures market (funding, open interest, liquidations and where they cluster) and Max pain. Equities
// ("Earnings & options"): the earnings dates, options positioning, Max pain and short interest.
export default function Derivatives({ row, crypto, who, price, symbol, ins }) {
  if (crypto) return <Futures row={row} symbol={symbol} price={price} who={who} />;
  return <EquityTab row={row} who={who} price={price} ins={ins} symbol={symbol} />;
}

function EquityTab({ row, who, price, ins, symbol }) {
  const [opt, setOpt] = useState(undefined);
  useEffect(() => {
    let live = true;
    setOpt(undefined);
    if (!price) { setOpt({ error: "no price" }); return undefined; }
    assetOptions(row.asset_key, price).then((o) => live && setOpt(o)).catch(() => live && setOpt({ error: "unreachable" }));
    return () => { live = false; };
  }, [row.asset_key, price]);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      {ins && ins.analysts && ins.analysts.count ? <Analysts ins={ins} price={price} /> : null}
      {ins && (ins.earnings || []).filter((r) => r.actual != null).length >= 3 ? <EarningsReaction ins={ins} row={row} /> : <Earnings row={row} who={who} />}
      {ins && <ExpectedMove ins={ins} row={row} price={price} symbol={symbol} />}
      {ins && <Insiders ins={ins} row={row} />}
      <Dividends row={row} price={price} />
      <Options opt={opt} price={price} />
      <MaxPain assetKey={row.asset_key} crypto={false} price={price} />
      {ins && ins.short && (ins.short.pct_float != null || ins.short.days_to_cover != null) ? <Ownership ins={ins} /> : <ShortInterest opt={opt} />}
    </div>
  );
}

function Futures({ row, symbol, price, who }) {
  const liq = row.liq_levels || {};
  const vol = who && (who.id === "bitcoin" || who.id === "ethereum") ? <DvolCard assetKey={row.asset_key} name={who.id === "bitcoin" ? "Bitcoin" : "Ethereum"} /> : null;
  if (liq.status !== "ok") return vol || <div className="empty">{T("No futures data for this coin: it isn't traded on the futures markets MarketNavi follows.")}</div>;
  const s = liq.series || {};
  const lastOf = (k) => (s[k] || []).filter((v) => v != null).slice(-1)[0];
  const dayAgo = (k) => { const v = s[k] || []; return v.length >= 25 ? v[v.length - 25] : null; };
  const oi = lastOf("oi"), oi0 = dayAgo("oi"), fund = lastOf("funding"), ls = lastOf("ls");
  const l24 = (s.liq_long || []).slice(-24).reduce((a, b) => a + (b || 0), 0), s24 = (s.liq_short || []).slice(-24).reduce((a, b) => a + (b || 0), 0);
  const p = liq.price;
  const levels = [...(liq.shorts || []).map((x) => ({ ...x, side: "shorts" })), ...(liq.longs || []).map((x) => ({ ...x, side: "longs" }))]
    .filter((x) => x.price && x.usd).sort((a, b) => b.price - a.price);
  const most = Math.max(1, ...levels.map((x) => x.usd));
  const cut = levels.findIndex((x) => x.price <= p);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      <section className="tiles closed" aria-label={T("Futures market")}>
        <div className="tile" title={T("The value of all open futures positions on Binance, Bybit and OKX. Rising means new money is betting.")}>
          <div className="l">{T("Open interest")}</div><div className="v">{compact(oi)}</div>
          <div className="s">{oi && oi0 ? <span className={tone(oi - oi0)}>{pct((oi / oi0 - 1) * 100, 1)} {T("in 24 hours")}</span> : ""}</div></div>
        <div className="tile" title={T("What one side pays the other to hold its position, each funding period. Positive: longs pay shorts, so traders lean long. Negative: shorts pay longs. Large either way is a sign of a crowded side.")}>
          <div className="l">{T("Funding rate")}</div><div className="v">{fund == null ? "—" : (fund > 0 ? "+" : "") + fund.toFixed(4) + "%"}</div>
          <div className="s">{fund == null ? "" : fund >= 0.03 ? T("high, longs crowded") : fund < 0 ? T("negative, shorts paying") : T("normal")}</div></div>
        <div className="tile" title={T("Positions actually force-closed in the last 24 hours, longs and shorts.")}>
          <div className="l">{T("Liquidated, 24h")}</div><div className="v">{compact(l24 + s24)}</div>
          <div className="s">{T("longs {a} · shorts {b}", { a: compact(l24), b: compact(s24) })}</div></div>
        <div className="tile" title={T("Accounts holding longs for each account holding shorts. Above 1 means more traders are long.")}>
          <div className="l">{T("Long/short ratio")}</div><div className="v">{ls == null ? "—" : ls.toFixed(2)}</div>
          <div className="s">{ls == null ? "" : ls > 1 ? T("more traders long") : T("more traders short")}</div></div>
      </section>

      <Crowd assetKey={row.asset_key} />
      {vol}

      {liq.map && (liq.map.rows || []).length > 2 ? (
        <section className="card">
          <h2>{T("Liquidation map")}</h2>
          <p className="sub">{T("Where leveraged positions would be forced to close, by price and by leverage. Bars below the price are longs (closed if it falls), above it are shorts (closed if it rises). The lines add them up away from the price: how much forced selling or buying a move in each direction would set off.")}</p>
          <LiqMap map={liq.map} price={p} updated={T("Updated {when}.", { when: stamp(row.liq_updated_at) })} />
          {symbol && <p className="sub"><a className="linkish" href={`https://www.coinglass.com/pro/futures/LiquidationHeatMap?coin=${encodeURIComponent(symbol)}`} target="_blank" rel="noopener noreferrer" title={T("CoinGlass's own liquidation heatmap for this coin, in a new tab.")}>{T("CoinGlass liquidation heatmap")} ↗</a></p>}
        </section>
      ) : (
      <section className="card">
        <h2>{T("Where liquidations cluster")}</h2>
        <p className="sub">{T("Estimated prices where leveraged positions would be forced to close. Shorts above the price, longs below. Price now {p}.", { p: usd(p) })}</p>
        <div className="ladder">
          {levels.map((x, i) => {
            const before = i === cut;
            return (
              <React.Fragment key={x.side + x.price}>
                {before && <div className="lnow"><span>{T("Price now")} {usd(p)}</span></div>}
                <div className="lrow">
                  <span className="lp">{usd(x.price)}</span>
                  <span className="lbar"><span className={x.side === "shorts" ? "good" : "bad"} style={{ width: `${(x.usd / most) * 100}%` }} /></span>
                  <span className="lv">{compact(x.usd)}</span>
                  <span className="m lg">{p ? pct((x.price / p - 1) * 100, 1) : ""}</span>
                </div>
              </React.Fragment>
            );
          })}
          {cut === -1 && <div className="lnow"><span>{T("Price now")} {usd(p)}</span></div>}
        </div>
        <p className="sub">{T("Updated {when}.", { when: stamp(row.liq_updated_at) })}{symbol && <> · <a className="linkish" href={`https://www.coinglass.com/pro/futures/LiquidationHeatMap?coin=${encodeURIComponent(symbol)}`} target="_blank" rel="noopener noreferrer" title={T("CoinGlass's own liquidation heatmap for this coin, in a new tab.")}>{T("CoinGlass liquidation heatmap")} ↗</a></>}</p>
      </section>
      )}

      {(row.asset_key === "Crypto|bitcoin" || row.asset_key === "Crypto|ethereum") && (
        <section className="card">
          <h2>{T("Order-book heatmap")}</h2>
          <p className="sub">{T("The buy and sell orders waiting in Binance's futures order book at each price, over the last day. Brighter means more money waiting; a long streak means it sat there a long time. Price often stalls at a big wall.")}</p>
          <OrderBookHeat assetKey={row.asset_key} />
        </section>
      )}

      <MaxPain assetKey={row.asset_key} crypto price={price} />
    </div>
  );
}

function Earnings({ row, who }) {
  const [past, setPast] = useState([]);
  useEffect(() => { earningsHistory(who.id).then(setPast); }, [who.id]);
  const days = row.next_earnings ? Math.round((new Date(row.next_earnings + "T12:00:00Z") - Date.now()) / 864e5) : null;
  return (
    <section className="card">
      <h2>{T("Earnings")}</h2>
      <div className="facts" style={{ marginTop: 10 }}>
        <span>{T("Next report")} <b>{row.next_earnings ? dayMonthYear(row.next_earnings) : T("none scheduled")}</b>{days != null && days >= 0 ? <span className="m"> · {T("in {n} days", { n: days })}</span> : null}</span>
      </div>
      {past.length > 0 && (<>
        <h3>{T("Past reports")}</h3>
        <div className="facts">{past.map((p) => <span key={p.report_date}>{dayMonthYear(p.report_date)}</span>)}</div>
      </>)}
      <p className="sub" style={{ marginTop: 14 }}>{T("Prices often move sharply around an earnings report.")}</p>
    </section>
  );
}

// 💵 Dividends (6 Dec 2026, Angus): the next ex-dividend date matters to a trader: the price usually opens lower by about
// the dividend that morning (a stop just under the price can be hit by it), and a long position held over it gets the
// dividend while a short one pays it. The payment date is when the cash arrives; the price doesn't react to it.
// 💵 Readings use prices as traded, so a payout reads as a fall (25 Dec 2026, trader-reviewed thresholds): a note for
// assets paying 4% or more a year, and for about 50 trading days after a single dividend worth 2% or more.
export function DividendNote({ div, price }) {
  if (!div || !div.pays || !price) return null;
  const last = div.last_amount ? (div.last_amount / price) * 100 : 0, year = div.year_total ? (div.year_total / price) * 100 : 0;
  const since = div.last_ex ? -daysTo(div.last_ex) : null;
  const big = last >= 2 && since != null && since >= 0 && since <= 72;
  if (!big && year < 4) return null;
  return <p className="sub" style={{ margin: 0 }}>{big ? T("The price dropped by about {p}% on {d} because a dividend was paid out, not because of selling.", { p: last.toFixed(1), d: dayMonthYear(div.last_ex) }) + " " : ""}
    {year >= 4 ? T("Paid about {p}% in dividends over the last 12 months. Each payment lowers the price, so Trend and relative strength can look weaker than the return holders got.", { p: year.toFixed(1) }) : ""}</p>;
}

export const daysTo = (d) => (d ? Math.round((new Date(d + "T12:00:00Z") - Date.now()) / 864e5) : null);
function Dividends({ row, price }) {
  const [div, setDiv] = useState(undefined);
  useEffect(() => { dividendOf(row.asset_key).then(setDiv); }, [row.asset_key]);
  if (!div) return null;                                  // not looked up yet: nothing rather than a guess
  const amt = div.last_amount, yr = div.year_total;
  const pct = amt && price ? (amt / price) * 100 : null, yld = yr && price ? (yr / price) * 100 : null;
  const days = daysTo(div.next_ex);
  return (
    <section className="card">
      <h2>{T("Dividends")}</h2>
      {!div.pays ? <p className="sub">{T("{name} hasn't paid a dividend in the last two years.", { name: row.asset_id })}</p> : (<>
        <div className="facts" style={{ marginTop: 10 }}>
          <span>{T("Next ex-dividend date")} <b>{div.next_ex ? dayMonthYear(div.next_ex) : T("not announced yet")}</b>{days != null && days >= 0 ? <span className="m"> · {days === 0 ? T("today") : days === 1 ? T("tomorrow") : T("in {n} days", { n: days })}</span> : null}</span>
          {amt ? <span>{T("Last dividend")} <b>${amt.toFixed(amt < 0.1 ? 3 : 2)}</b> <span className="m">{T("a share")}{pct != null ? ` · ${T("about {p}% of the price", { p: pct.toFixed(2) })}` : ""}</span></span> : null}
          {yld != null ? <span>{T("Last 12 months")} <b>${yr.toFixed(2)}</b> <span className="m">· {T("a yield of about {p}%", { p: yld.toFixed(1) })}</span></span> : null}
          {/* Yahoo's payment date can belong to the dividend just gone ex (Microsoft: ex 19 Nov, paid 10 Dec, next ex in
              February), so it is labelled as the next one's only when it falls on or after the next ex-date */}
          {div.next_pay && div.next_ex && div.next_pay >= div.next_ex ? <span>{T("Paid on")} <b>{dayMonthYear(div.next_pay)}</b></span> : null}
          {div.last_ex ? <span>{T("Last ex-dividend date")} <b>{dayMonthYear(div.last_ex)}</b>{div.next_pay && !(div.next_ex && div.next_pay >= div.next_ex) ? <span className="m"> · {T("paid on {d}", { d: dayMonthYear(div.next_pay) })}</span> : null}</span> : null}
        </div>
        <p className="sub" style={{ marginTop: 14 }}>{T("On the ex-dividend date the price usually opens lower by about the dividend, so a safety exit just under the price can be hit by it. A long position held over that date gets the dividend; a short one pays it.")}</p>
      </>)}
    </section>
  );
}

// 🎯 Max pain, as the classic app showed it (5 Dec 2026): pick an expiry, see the open contracts by strike (calls and
// puts) near the price, with the max pain strike (violet) and the price (orange); worked out live from the options
// chain (Yahoo for stocks, Deribit for Bitcoin and Ethereum). The recorded snapshot is the fallback.
function MaxPain({ assetKey, crypto, price }) {
  const [expiry, setExpiry] = useState("");
  const [d, setD] = useState(undefined);
  const [busy, setBusy] = useState(false);
  const [snap, setSnap] = useState(undefined);
  useEffect(() => { setExpiry(""); setD(undefined); }, [assetKey]);
  // Another expiry: the one on show stays (a little faded) until the new one arrives, so nothing jumps or flickers.
  useEffect(() => {
    let live = true;
    setBusy(true);
    assetMaxPain(assetKey, expiry, price).then((x) => live && setD(x)).catch(() => live && setD({ error: "unreachable" }))
      .finally(() => live && setBusy(false));
    return () => { live = false; };
  }, [assetKey, expiry]);
  useEffect(() => { let live = true; extra(maxPain(assetKey)).then((p) => live && setSnap(p)); return () => { live = false; }; }, [assetKey]);
  const [stack, setStack] = useState(null);
  useEffect(() => { let live = true; setStack(null); assetMaxPainStack(assetKey, price).then((s) => live && setStack(s)).catch(() => {}); return () => { live = false; }; }, [assetKey]);
  // The expiry shown first: the nearest one, unless one of the next three holds at least three times its open
  // contracts (a daily expiry beside the big weekly or monthly one): then that bigger one (Angus, 6 Dec 2026).
  useEffect(() => {
    const sl = (stack && stack.slices) || [];
    if (expiry || sl.length < 2) return;
    let pick = sl[0];
    for (const x of sl.slice(1, 4)) if ((x.total || 0) >= 3 * (pick.total || 0)) pick = x;
    if (pick && pick.expiry && pick.expiry !== (d && d.expiry)) setExpiry(pick.expiry);
  }, [stack]);
  const head = <h2>{T("Max pain")}</h2>;
  const intro = <p className="sub">{T("The strike where the open options contracts would be worth the least at expiry: where option buyers as a group would lose the most. Some traders watch it as a pull on the price near expiry; it is not a price target, and it is not part of any reading.")}</p>;
  if (d === undefined) return <section className="card">{head}{intro}<p className="sub">{T("Loading…")}</p></section>;
  if (d.available === false) return <section className="card">{head}<p className="sub">{T("There is no options market MarketNavi records for this coin, so Max pain isn't available. It shows for Bitcoin and Ethereum.")}</p></section>;
  const picker = (d.expiries || []).length > 0 && (
    <label className="mpexp"><span className="m">{T("Expiry")}</span>
      <select value={expiry || d.expiry || ""} onChange={(e) => setExpiry(e.target.value)}>
        {d.expiries.map(([v]) => <option key={v} value={v}>{dayMonthYear(v)}</option>)}
      </select>
    </label>
  );
  const strikes = d.strikes || [];
  if (d.max_pain == null || strikes.length < 2) {
    const why = d.thin ? T("This expiry shows only {n} open contracts, too few for a meaningful max pain. The data source sometimes reports only a handful for a while (often outside US trading hours). Try another expiry, or check back later.", { n: num(Math.round(d.total || 0)) })
      : d.empty ? T("This expiry shows no open interest right now. The data source sometimes reports none for a while (often outside US trading hours, and on an option's last day). Try a later expiry, or check back later.")
        : T("The options figures couldn't be loaded just now. Try again in a minute or two.");
    return (
      <section className="card mp">{head}{intro}
        {stack && <MaxPainStack data={stack} selected={expiry || d.expiry} onPick={(e) => setExpiry(e)} />}
        {picker}<p className="sub">{why}</p>
        {snap && <p className="sub">{T("Last recorded: max pain {p} for the {d} expiry, with the price at {s} ({when}).", { p: usd(snap.max_pain), d: dayMonthYear(snap.expiry), s: usd(snap.spot), when: stamp(snap.recorded_at) })}</p>}
      </section>
    );
  }
  const spot = d.spot, level = d.max_pain;
  const gap = spot ? (level / spot - 1) * 100 : null;
  const most = Math.max(1, ...strikes.map((x) => Math.max(x[1], x[2])));
  const lo = strikes[0][0], hi = strikes[strikes.length - 1][0];
  const at = (v) => `${((strikes.findIndex((x) => x[0] >= v) === -1 ? strikes.length - 0.5 : Math.max(0, strikes.findIndex((x) => x[0] >= v)) + 0.5) / strikes.length) * 100}%`;
  const unit = d.unit === "coins" ? T("open interest in coins") : T("open contracts");
  return (
    <section className={"card mp" + (busy ? " busy" : "")}>
      {head}{intro}
      {stack && <MaxPainStack data={stack} selected={expiry || d.expiry} onPick={(e) => setExpiry(e)} />}
      <div className="mptop">
        {picker}
        <div className="otiles three">
          <div className="otile"><span className="m">{d.spot_is_index ? T("Index") : T("Latest price")}</span><b>{spot ? usd(spot) : "—"}</b><span className="m">{stamp(d.at)}</span></div>
          <div className="otile" title={T("Worked out from every strike of this expiry, not only the ones drawn.")}><span className="m">{T("Max pain")}</span><b>{usd(level)}</b>
            <span className="m">{gap == null ? "" : gap >= 0 ? T("{g}% above the price", { g: Math.abs(gap).toFixed(1) }) : T("{g}% below the price", { g: Math.abs(gap).toFixed(1) })}</span></div>
          <div className="otile"><span className="m">{T("Expiry")}</span><b>{dayMonthYear(d.expiry)}</b><span className="m">{num(Math.round(d.total || 0))} {unit}</span></div>
        </div>
      </div>
      {d.kept_from && <p className="sub">{T("The data source is showing no contracts just now, so these are the last figures it gave ({when}).", { when: stamp(d.kept_from) })}</p>}
      <div className="mpplot" role="img" aria-label={T("Open interest by strike, calls and puts, with max pain and the price")}>
        {strikes.map(([k, c, p]) => (
          <span key={k} className="mpcol" title={T("Strike {k}: calls {c} · puts {p}", { k: usd(k), c: num(Math.round(c)), p: num(Math.round(p)) })}>
            <span className="c" style={{ height: `${(c / most) * 100}%` }} /><span className="p" style={{ height: `${(p / most) * 100}%` }} />
          </span>
        ))}
        <span className="mppain" style={{ left: at(level) }} />
        {spot >= lo && spot <= hi && <span className="mpnow" style={{ left: at(spot) }} />}
      </div>
      <div className="gexaxis m"><span>{usd(lo)}</span><span>{usd(strikes[Math.floor(strikes.length / 2)][0])}</span><span>{usd(hi)}</span></div>
      <div className="gexkey m">
        <span><i className="mpc" />{T("Calls")}</span>
        <span><i className="mpp" />{T("Puts")}</span>
        <span><i className="mppl" />{T("Max pain {p}", { p: usd(level) })}</span>
        <span><i className="now" />{T("Price {p}", { p: usd(spot) })}</span>
      </div>
      {strikes.length < (d.all_strikes || 0) && <p className="sub">{T("The bars are the strikes nearest the price. Max pain is calculated from the full chain.")}</p>}
      <p className="sub">{crypto ? T("Open interest is in coins. Data: Deribit's public options book.") : T("Open interest is in contracts; it updates once a day. Data: Yahoo Finance.")} {T("Sets can read it through the Max pain signal in Canvas (Positioning).")}</p>
    </section>
  );
}

const OPT_ERRORS = () => ({
  "The options chain could not be loaded.": T("The options figures couldn't be loaded just now. Try again in a minute or two."),
  "No options expiries in the next two months.": T("This stock has no options expiring in the next two months."),
  "Not enough options data to show positioning yet.": T("Not enough options data to show positioning yet."),
});

// 🧲 Where options traders are placed (options_levels.py via the data service): put/call ratios, the call and put
// walls, net gamma, and gamma by strike with the flip level.
function Options({ opt, price }) {
  const head = (
    <>
      <h2>{T("Options positioning")}</h2>
    </>
  );
  if (opt === undefined) return <section className="card">{head}<p className="sub">{T("Loading…")}</p></section>;
  const s = opt.summary;
  if (!s) {
    const known = OPT_ERRORS()[opt.error];
    return <section className="card">{head}<p className="sub">{known || T("Yahoo isn't showing open options contracts for this stock right now. It does this from time to time, often outside US trading hours; the figures come back once it refreshes.")}</p></section>;
  }
  const spot = s.spot || price;
  const gap = (lv) => (lv && spot ? pct((lv / spot - 1) * 100, 1) + " " + T("from here") : "");
  const money = (v) => (v < 0 ? "−" : "+") + compact(Math.abs(v));
  const pcrWord = (r, today) => (r == null ? "" : r > 1.1 ? (today ? T("leans bearish today") : T("leans bearish or hedged")) : r < 0.9 ? (today ? T("leans bullish today") : T("leans bullish")) : T("about even"));
  const strikes = s.strikes || [];
  const most = Math.max(1, ...strikes.map((x) => Math.abs(x.gex)));
  const lo = strikes.length ? strikes[0].strike : 0, hi = strikes.length ? strikes[strikes.length - 1].strike : 1;
  const at = (v) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo || 1)) * 100))}%`;
  const exp = (opt.expiries || []).map((e) => dayMonthYear(e)).join(", ");
  return (
    <section className="card opts">
      {head}
      <p className="sub">{T("Where options traders are placed, from the {n} nearest expiries ({list}), {c} open contracts. Hover any figure for what it means.", { n: (opt.expiries || []).length, list: exp, c: num(Math.round(s.contracts || 0)) })}</p>
      {opt.kept_from && <p className="sub">{T("Yahoo is showing no contracts just now, so these are the last figures it gave ({when}).", { when: stamp(opt.kept_from) })}</p>}
      <div className="otiles">
        <div className="otile" title={T("Open put contracts for each open call. Above 1 leans bearish or hedged, below 1 leans bullish.")}>
          <span className="m">{T("Put/call, open contracts")}</span><b>{s.pcr_oi == null ? "—" : s.pcr_oi.toFixed(2)}</b><span className={s.pcr_oi == null ? "" : s.pcr_oi > 1.1 ? "bad" : s.pcr_oi < 0.9 ? "good" : "m"}>{pcrWord(s.pcr_oi, false)}</span></div>
        <div className="otile" title={T("The same ratio for contracts traded today. It moves faster than open interest.")}>
          <span className="m">{T("Put/call, today's trades")}</span><b>{s.pcr_volume == null ? "—" : s.pcr_volume.toFixed(2)}</b><span className={s.pcr_volume == null ? "" : s.pcr_volume > 1.1 ? "bad" : s.pcr_volume < 0.9 ? "good" : "m"}>{pcrWord(s.pcr_volume, true)}</span></div>
        <div className="otile" title={T("The strike with the most open call contracts near the price. Rallies often stall near it.")}>
          <span className="m">{T("Call wall")}</span><b>{s.call_wall ? usd(s.call_wall) : "—"}</b><span className="m">{gap(s.call_wall)}</span></div>
        <div className="otile" title={T("The strike with the most open put contracts near the price. Falls often slow near it.")}>
          <span className="m">{T("Put wall")}</span><b>{s.put_wall ? usd(s.put_wall) : "—"}</b><span className="m">{gap(s.put_wall)}</span></div>
        <div className="otile" title={T("How much stock the market makers would trade to hedge a 1% move. Positive: they trade against the move, which tends to calm prices. Negative: with it, which tends to amplify.")}>
          <span className="m">{T("Net gamma")}</span><b>{money(s.net_gex)}</b><span className={s.net_gex >= 0 ? "good" : "bad"}>{s.net_gex >= 0 ? T("per 1% · tends to calm") : T("per 1% · tends to amplify")}</span></div>
      </div>
      {strikes.length > 1 && (
        <div className="gex">
          <h3>{T("Gamma by strike")}</h3>
          <div className="gexplot">
            <span className="gexmid" />
            {strikes.map((x) => (
              <span key={x.strike} className="gexcol" title={T("Strike {k}: gamma {g} per 1% · calls {c} · puts {p}", { k: usd(x.strike), g: money(x.gex), c: num(Math.round(x.call_oi)), p: num(Math.round(x.put_oi)) })}>
                <span className={x.gex >= 0 ? "up" : "down"} style={{ height: `${(Math.abs(x.gex) / most) * 50}%` }} />
              </span>
            ))}
            {spot >= lo && spot <= hi && <span className="gexnow" style={{ left: at(spot) }} />}
            {s.flip && s.flip >= lo && s.flip <= hi && <span className="gexflip" style={{ left: at(s.flip) }} />}
          </div>
          <div className="gexaxis m"><span>{usd(lo)}</span><span>{usd(strikes[Math.floor(strikes.length / 2)].strike)}</span><span>{usd(hi)}</span></div>
          <div className="gexkey m">
            <span><i className="now" />{T("Price now {p}", { p: usd(spot) })}</span>
            {s.flip ? <span><i className="flip" />{T("Gamma flip near {p}: above it moves tend to be damped, below it they tend to run", { p: usd(s.flip) })}</span> : null}
            <span><i className="up" />{T("calms moves")}</span>
            <span><i className="down" />{T("amplifies moves")}</span>
          </div>
        </div>
      )}
      <p className="sub">{T("Gamma is worked out from each contract's implied volatility, assuming market makers are long calls and short puts (the usual convention). Open interest updates once a day. Not part of any reading. Data: Yahoo Finance.")}</p>
    </section>
  );
}

// 🩳 Short interest: shares borrowed and sold, betting on a fall (Yahoo, published twice a month).
function ShortInterest({ opt }) {
  const si = opt && opt.short;
  return (
    <section className="card">
      <h2>{T("Short interest")}</h2>
      {opt === undefined ? <p className="sub">{T("Loading…")}</p> : !si ? <p className="sub">{T("No short interest figures are published for this stock.")}</p> : (
        <>
          <p className="sub">{T("Shares borrowed and sold, betting on a fall. A high share or many days to cover means more fuel for a squeeze if the price rises, though in published research on US stocks heavily shorted shares have on average done worse afterwards. Published twice a month.")}{si.as_of ? " " + T("As of {d}.", { d: dayMonthYear(si.as_of) }) : ""}</p>
          <div className="otiles four">
            <div className="otile"><span className="m">{T("Of tradable shares")}</span><b>{si.pct_float ? (si.pct_float * 100).toFixed(1) + "%" : "—"}</b><span className="m">{T("sold short")}</span></div>
            <div className="otile"><span className="m">{T("Shares sold short")}</span><b>{compact(si.shares).replace("$", "")}</b><span className="m" /></div>
            <div className="otile" title={T("How many days of normal trading it would take to buy back every short share.")}><span className="m">{T("Days to cover")}</span><b>{si.days_to_cover ? si.days_to_cover.toFixed(1) : "—"}</b><span className="m">{T("at usual volume")}</span></div>
            <div className="otile"><span className="m">{T("Change")}</span><b className={si.change == null ? "" : si.change > 0 ? "bad" : "good"}>{si.change == null ? "—" : (si.change > 0 ? "▲ " : "▼ ") + Math.abs(Math.round(si.change * 100)) + "%"}</b><span className="m">{T("vs the month before")}</span></div>
          </div>
        </>
      )}
    </section>
  );
}
