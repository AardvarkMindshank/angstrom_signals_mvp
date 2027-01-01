import React, { useEffect, useState } from "react";
import { T } from "../../lib/i18n.js";
import { alerts, trades } from "../../lib/assets.js";
import { alertText } from "./words.js";
import { money, pct, tone, stamp, dayOf, moment } from "../../lib/format.js";
import { useFold } from "../../components/Fold.jsx";
import Icon from "../../components/Icon.jsx";
import { supabase } from "../../lib/supabase.js";
import { call, whyFailed } from "../../lib/service.js";
import { connections } from "../../lib/api.js";
import { extra, rows as rows_ } from "../../lib/store.js";
import Failed from "../../components/Failed.jsx";

// What the member has to do with this asset: trades and alerts.
// 💼 What you hold in this asset now, on each platform and the eToro demo, each with Manage (Angus, 21 Dec 2026)
const PF = () => ({ etoro: "eToro", binance: "Binance", coinbase: "Coinbase", kraken: "Kraken" });
function OpenHere({ assetKey, admin }) {
  const [rows, setRows] = useState([]), [asAt, setAsAt] = useState(null), [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([
      rows_(supabase.from("trade_open_positions").select("connection_id,direction,opened_at,invested_usd,value_usd,copied,read_at").eq("asset_key", assetKey).limit(200)),
      extra(connections(), []),
      admin ? call("/trade/demo/open").then((x) => x.open, () => null) : Promise.resolve(null),
    ]).then(([ps, cs, demo]) => {
      if (!live) return;
      const name = Object.fromEntries(cs.map((c) => [c.id, PF()[c.platform] || c.platform]));
      const by = {};
      setAsAt(ps.map((p) => p.read_at).filter(Boolean).sort()[0] || null);
      for (const p of ps) {                                 // copied positions show too, marked (as the closed table does)
        const k = p.connection_id + "|" + p.direction + "|" + !!p.copied, g = by[k] || (by[k] = { platform: name[p.connection_id] || "", side: p.direction, copied: !!p.copied, positions: 0, invested: 0, value: 0, since: p.opened_at });
        g.positions += 1; g.invested += p.invested_usd || 0; g.value += p.value_usd || 0;
        if (p.opened_at && (!g.since || p.opened_at < g.since)) g.since = p.opened_at;
      }
      const out = Object.values(by);
      const d = demo && (demo.rows || []).find((x) => x.key === assetKey);
      if (d) out.push({ demo: true, platform: T("eToro demo"), side: d.side, positions: d.positions, invested: d.invested, value: d.value, since: d.since });
      setRows(out.map((g) => ({ ...g, pnl: g.value - g.invested, pnl_pct: g.invested ? (g.value / g.invested - 1) * 100 : null })));
      setBad(null);
    }, async (e) => { const w = await whyFailed(e); if (live) setBad(w); });
    return () => { live = false; };
  }, [assetKey, round]);
  if (bad) return <Failed what={T("Your open positions couldn't be read.")} why={bad} again={() => setRound((n) => n + 1)} />;
  if (!rows.length) return null;
  return (
    <>
      <h3 className="tropen-h">{T("Open now")}</h3>
      <ul className="tropen">{rows.map((o, i) => (
        <li key={i}>
          <span className="sidepill">{o.side === "short" ? <>↘ {T("Short")}</> : o.side === "mixed" ? T("Both") : <>↗ {T("Long")}</>}</span>
          <div className="tropen-t"><b>{o.platform}</b>{o.copied && <span className="m"> · {T("Copied")}</span>}<span className="m block">{o.positions > 1 ? T("{n} positions", { n: o.positions }) + " · " : ""}{o.since ? T("since {day}", { day: dayOf(o.since) }) : ""}</span></div>
          <span className="tropen-v">{money(o.value, false)} <b className={tone(o.pnl)}>{money(o.pnl)}{o.pnl_pct != null ? ` (${pct(o.pnl_pct, 1)})` : ""}</b></span>
          {admin && <a className="ghost bordered" href={`#trade/ticket/${encodeURIComponent(assetKey)}`} title={T("Manage in the trade ticket")}><Icon n="ticket" size={14} /> {T("Manage")}</a>}
        </li>))}
      </ul>
      {asAt && <p className="reason">{T("Real positions show as at the last sync, {when}.", { when: moment(asAt) })}{rows.some((o) => o.demo) ? " " + T("The eToro demo is read live.") : ""}</p>}
      <h3 className="tropen-h">{T("Closed")}</h3>
    </>
  );
}

export default function Activity({ assetKey, who, account }) {
  const admin = !!(account && account.admin);
  const slide = useFold();
  const [al, setAl] = useState(null), [tr, setTr] = useState(null), [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([alerts(who.id), trades(assetKey)]).then(([a, t]) => { if (live) { setAl(a); setTr(t.filter((x) => !x.reward)); setBad(null); } }, async (e) => { const w = await whyFailed(e); if (live) setBad(w); });
    return () => { live = false; };
  }, [assetKey, round]);
  if (bad && !tr) return <Failed what={T("Your activity couldn't be read.")} why={bad} again={() => setRound((n) => n + 1)} />;
  const own = (tr || []).filter((t) => !t.copied);
  const net = own.reduce((a, t) => a + (t.net_result_usd || 0), 0);
  const wins = own.filter((t) => (t.net_result_usd || 0) > 0).length;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      <section className="card">
        <h2>{T("Your trades")}</h2>
        <OpenHere assetKey={assetKey} admin={admin} />
        {tr === null ? <p className="sub">{T("Loading…")}</p> : !tr.length ? <p className="sub">{T("No closed trades in this asset in your Trade Log.")} <a className="linkish" href="#journal/trades">{T("Open the Trade Log")} ›</a></p> : (
          <>
            <div className="facts" style={{ margin: "10px 0 14px" }}>
              <span>{T("Your own trades")} <b>{own.length}</b> <span className="m">{T("{w} wins, {l} losses", { w: wins, l: own.length - wins })}</span></span>
              <span>{T("Result")} <b className={tone(net)}>{money(net)}</b></span>
              {tr.length > own.length && <span>{T("Copied")} <b>{tr.length - own.length}</b></span>}
            </div>
            <div className="scroll" onScroll={slide}><table className="t pin1" style={{ minWidth: 520 }}>
              <thead><tr><th>{T("Closed")}</th><th>{T("Side")}</th><th className="r">{T("Result")}</th><th className="r">%</th><th /></tr></thead>
              <tbody>{tr.slice(0, 12).map((t) => (
                <tr key={t.id}><td className="m">{dayOf(t.closed_at)}</td><td><span className="sidepill">{t.direction === "short" ? <>↘ {T("Short")}</> : <>↗ {T("Long")}</>}</span></td>
                  <td className={"r b " + tone(t.net_result_usd)}>{money(t.net_result_usd)}</td><td className={"r " + tone(t.result_pct)}>{pct(t.result_pct, 1)}</td>
                  <td className="m">{t.copied ? T("Copied") : ""}</td></tr>
              ))}</tbody>
            </table></div>
            <p className="sub"><a className="linkish" href="#journal/trades">{T("Open the Trade Log")} ›</a></p>
          </>
        )}
      </section>
      <section className="card">
        <h2>{T("Your alerts")}</h2>
        {al === null ? <p className="sub">{T("Loading…")}</p> : !al.length ? <p className="sub">{T("No alerts for this asset yet.")}</p> : (
          <ol className="events">
            {al.map((a) => <li key={a.id}><span className={"tier " + (/DOWN/.test(a.alert_type) ? "bad" : "good")} aria-hidden="true" /><b>{alertText(a.message)}</b><span className="when">{stamp(a.created_at)}</span></li>)}
          </ol>
        )}
      </section>
    </div>
  );
}
