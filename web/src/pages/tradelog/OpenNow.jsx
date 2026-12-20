import React, { useEffect, useState } from "react";
import { supabase } from "../../lib/supabase.js";
import { myPriceAlerts } from "../../lib/priceAlerts.js";
import { T } from "../../lib/i18n.js";
import Icon from "../../components/Icon.jsx";
import { money, pct, tone, moment } from "../../lib/format.js";
import TableFilter, { useTableFilter, termsOf, bare } from "../../components/TableFilter.jsx";
import { useFold, useLogos, FoldName } from "../../components/Fold.jsx";
import { assetHref } from "../../components/Search.jsx";
import PriceAlertSheet, { AlertBell, TicketLink } from "../../components/PriceAlert.jsx";
import { stopTone, STOP_TIP, RISK_TIP, PNL_TIP } from "../../lib/positions.js";

export default function OpenNow({ d, admin }) {
  const o = d.open;
  const f = useTableFilter("mn_tl_open_filter");
  const slide = useFold();
  const logo = useLogos(((o && o.rows) || []).map((r) => r.key));
  const [sheet, setSheet] = useState(null);
  const [alerts, setAlerts] = useState({});
  const [facts, setFacts] = useState({});
  // 🔔 The member's active price alerts (the bells) and, for each held asset MarketNavi prices, its usual daily range
  // and last 30 closes: the stop's distance in daily ranges, and the alert sheet's chart (20 Dec 2026).
  const keys = ((o && o.rows) || []).map((r) => r.key).filter(Boolean);
  useEffect(() => {
    myPriceAlerts().then((l) => setAlerts(Object.fromEntries(l.filter((x) => x.active).map((x) => [x.asset_key, x])))).catch(() => {});
    if (keys.length) supabase.from("asset_market").select("asset_key,closes,readings,prices_updated_at").in("asset_key", keys.slice(0, 200))
      .then(({ data }) => setFacts(Object.fromEntries((data || []).map((r) => [r.asset_key, { atr_pct: ((r.readings || {}).fields || {}).atr_pct ?? null,
        mn_price: ((r.readings || {}).fields || {}).latest_price ?? null,
        closes: (r.closes || []).filter((x) => x != null).slice(-30), price_at: r.prices_updated_at,
        prev_close: ((r.closes || []).filter((x) => x != null).slice(-2)[0]) ?? null }]))), () => {});
  }, [keys.join(",")]);
  if (!o) return <section className="card"><div className="empty">{T("Open positions show after the next sync (press Refresh).")}</div></section>;
  const now = { up: T("Up-trend"), down: T("Down-trend"), side: T("Sideways") };
  // The reading keeps its own colour (direction, not judgement: style guide); a tag says when it points against the
  // side you hold (trader review, 20 Dec 2026): an up-trend on a short, a down-trend on a long.
  const against = (r) => r.now && r.now !== "side" && r.side !== "mixed" && (r.now === "up") === (r.side === "short");
  const QUICK = [
    ["profit", T("In profit"), T("Open profit above zero"), (r) => r.pnl > 0, "loss"], ["loss", T("In loss"), T("Open loss below zero"), (r) => r.pnl < 0, "profit"],
    ["nostop", T("No safety exit"), T("No position in it has a safety exit set"), (r) => r.stop_pct == null && !r.stops_set],
    ["up", T("Up-trend"), T("MarketNavi's reading today: trending up"), (r) => r.now === "up", "down"],
    ["down", T("Down-trend"), T("MarketNavi's reading today: trending down"), (r) => r.now === "down", "up"],
  ];
  const terms = termsOf(f.q), active = QUICK.filter((x) => f.quick[x[0]]);
  const full = o.rows.map((r) => { const f = facts[r.key] || {};
    return { ...r, ...f, stop_atr: r.stop_pct != null && f.atr_pct ? Math.abs(r.stop_pct) / f.atr_pct : null }; });
  const rows = full.filter((r) => (!terms.length || terms.some((t) => bare(r.name).includes(t) || bare(r.symbol).includes(t))) && active.every((x) => x[3](r)));
  return (
    <section className="card">
      <div className="tiles" style={{ marginBottom: 16 }}>
        <div><div className="ml" style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("Account value")}</div><div style={{ fontSize: 24, fontWeight: 600 }}>{money(o.account, false)}</div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("Open trades plus spare cash.")}</div></div>
        <div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("In open trades")}</div><div style={{ fontSize: 24, fontWeight: 600 }}>{money(o.invested, false)}</div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("{n} positions in {a} assets", { n: o.positions, a: o.assets })}</div></div>
        <div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("Open profit or loss")}</div><div className={tone(o.pnl)} style={{ fontSize: 24, fontWeight: 600 }}>{money(o.pnl)}</div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{pct(o.pnl_pct, 1)}</div></div>
        <div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("Spare cash")}</div><div style={{ fontSize: 24, fontWeight: 600 }}>{money(o.cash, false)}</div></div>
        {o.at_risk != null && <div title={RISK_TIP()}><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("If every safety exit is hit")}</div><div className="bad" style={{ fontSize: 24, fontWeight: 600 }}>{T("at least")} −{pct(o.at_risk, 1, false)}</div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{o.no_stop ? T("of the account, plus {n} with no safety exit", { n: o.no_stop }) : T("of the account")}</div></div>}
        {o.largest && <div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{T("Largest holding")}</div><div style={{ fontSize: 24, fontWeight: 600 }}>{pct(o.largest.pct, 0, false)}</div><div style={{ fontSize: 12, color: "var(--ang-muted)" }}>{o.largest.name}</div></div>}
      </div>
      <TableFilter f={f} quicks={QUICK} placeholder={T("Filter: name or ticker, several with commas")}
        count={T("{n} of {total} assets", { n: rows.length, total: o.rows.length })} />
      {f.on && !rows.length && <p className="sub">{T("No asset matches this filter.")}</p>}
      <div className="tscroll" onScroll={slide}>
        <table className="t foldt">
          <thead><tr>
            <th className="sticky"><span>{T("Asset")}</span></th><th title={T("Long: you gain if the price rises. Short: you gain if it falls.")}>{T("Side")}</th><th>{T("Positions")}</th><th className="r">{T("Invested")}</th><th className="r">{T("Value")}</th>
            <th className="r" title={PNL_TIP()}>{T("Profit or loss")}</th><th className="r" title={T("The move needed to reach your safety exit (up on a short), and the same in the asset's usual daily ranges.") + " " + STOP_TIP()}>{T("To safety exit")}</th><th className="r">{T("Overnight fees")}</th><th>{T("Now")}</th>
            <th className={"bellc pinr pinl" + (admin ? " pinr2" : "")} title={T("Price alerts: tap a bell to set one")}><Icon n="bell" size={14} tone={false} /></th>{admin && <th className="bellc pinr" title={T("Open the trade ticket")}><Icon n="ticket" size={14} tone={false} /></th>}
          </tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.name}>
                <td className="sticky"><FoldName name={r.name} ticker={r.symbol} logo={logo[r.key]} href={r.key ? assetHref(r.key, "chart") : null} /></td>
                <td><span className="sidepill">{r.side === "short" ? <>↘ {T("Short")}</> : r.side === "mixed" ? T("Both") : <>↗ {T("Long")}</>}</span></td>
                <td className="m">{r.positions}</td>
                <td className="r">{money(r.invested, false)}</td>
                <td className="r">{money(r.value, false)}</td>
                <td className={"r b " + tone(r.pnl)}>{money(r.pnl)}</td>
                <td className={"r " + (r.stop_pct == null && !r.stops_set ? "bad b" : stopTone(r.stop_atr) || "m")} title={STOP_TIP()}>{r.stop_pct != null ? <>{pct(r.stop_pct, 0)}{r.stop_atr != null && <> · {r.stop_atr.toFixed(1)}×</>}</> : r.stops_set ? T("{n} of {all} set", { n: r.stops_set, all: r.positions }) : T("No safety exit")}</td>
                <td className="r m">{r.fees ? money(r.fees, false) : "—"}</td>
                <td>{r.now ? <><span className={"pill " + r.now}>{now[r.now]}</span>{against(r) && <span className="against" title={T("This reading points the other way to your position")}> {T("against you")}</span>}</> : <span className="m">—</span>}</td>
                {/* the sheet uses MarketNavi's price and time (the alert is checked on them), never the platform's last sync */}
                <td className={"bellc pinr pinl" + (admin ? " pinr2" : "")}>{r.key && r.mn_price != null && <AlertBell a={{ ...r, price: r.mn_price, symbol: r.symbol || r.name }} set={!!alerts[r.key]} onOpen={setSheet} />}</td>
                {admin && <td className="bellc pinr">{r.key && <TicketLink a={{ key: r.key, symbol: r.symbol || r.name }} />}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="sub" style={{ margin: "10px 0 0" }}>{T("The Now column is MarketNavi's reading for the asset today (trend and regime), for the assets MarketNavi follows, with “against you” when it points the other way to your position. As at the last sync, {when}.", { when: moment(o.as_at) })}
        {" "}{T("Each market's readings for your positions:")} <a className="linkish" href="#signals/crypto/positions">{T("Watchlists › My positions")}</a>.</p>
      {sheet && <PriceAlertSheet a={sheet} existing={alerts[sheet.key]} onClose={() => setSheet(null)}
        onSave={(x) => { setAlerts((m) => { const n = { ...m }; if (x) n[sheet.key] = x; else delete n[sheet.key]; return n; }); setSheet(null); }} />}
    </section>
  );
}
