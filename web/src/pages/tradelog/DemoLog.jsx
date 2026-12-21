// 🧪 The eToro demo account's trades in the Trade log (Angus, 21 Dec 2026): read from eToro's demo history into
// tables of their own (sql/2027-02-06_demo_journal.sql, service/demo_journal.py), so they never count in real results,
// stats, alerts or George. Refresh reads the demo account now; Delete all clears them (they come back on the next
// read, from eToro's own history, unless the demo account is reset there).
import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { supabase } from "../../lib/supabase.js";
import { call } from "../../lib/service.js";
import { money, pct, tone, stamp } from "../../lib/format.js";
import { ConfirmButton } from "../../components/Confirm.jsx";
import TradesD from "./TradesD.jsx";

const STALE_MS = 10 * 60000;                // opening the tab reads the demo account again after 10 minutes

export default function DemoLog({ account, conns }) {
  const [at, setAt] = useState(undefined);
  const [sum, setSum] = useState(null);
  const [steps, setSteps] = useState(null);        // 🎫 the ticket plans' steps kept (from TradesD)
  const [round, setRound] = useState(0);
  const [msg, setMsg] = useState(""), [busy, setBusy] = useState(false), [reading, setReading] = useState(false);
  const load = async () => {
    const k = await supabase.from("demo_trade_keys").select("journal_synced_at").limit(1);
    setAt(((k.data || [])[0] || {}).journal_synced_at || null);
    const r = await supabase.from("demo_round_trips").select("net_result_usd").limit(5000);
    const rows = r.data || [];
    const wins = rows.filter((x) => Number(x.net_result_usd) > 0).length;
    setSum({ n: rows.length, net: rows.reduce((a, x) => a + (Number(x.net_result_usd) || 0), 0), win: rows.length ? wins / rows.length * 100 : null });
    return ((k.data || [])[0] || {}).journal_synced_at || null;
  };
  const read = async () => {
    setBusy(true); setReading(true); setMsg("");
    try {
      const got = await call("/trade/demo/journal-sync", { method: "POST", timeout: 90000 });
      setMsg(got.recent ? T("Read a moment ago: up to date.") : T("Read {closed} closed and {open} open demo trades.", { closed: got.closed, open: got.open }));
      await load(); setRound((n) => n + 1);
    } catch (e) {
      const m = String((e && e.message) || "");
      setMsg(m.includes("two_step") ? T("Reading the demo account needs a sign-in that passed two-step: sign out and in again with your code.")
        : m.includes("no_key") ? T("No demo key saved yet: add it in Admin › eToro demo lab.") : T("The demo account couldn't be read just now. Please try again in a minute."));
    }
    setBusy(false); setReading(false);
  };
  useEffect(() => { load().then((when) => { if (!when || Date.now() - Date.parse(when) > STALE_MS) read(); }).catch(() => setAt(null)); }, []);
  const wipe = async () => {
    setBusy(true);
    try {
      const uid = (account.user || {}).id;
      if (!uid) throw new Error("no user");
      for (const t of ["demo_round_trips", "demo_open_positions"]) {
        const { error } = await supabase.from(t).delete().eq("user_id", uid);
        if (error) throw error;
      }
      setMsg(T("Demo trades deleted. They come back from eToro's demo history on the next read, unless you reset the demo account on eToro."));
      await load(); setRound((n) => n + 1);
    } catch (e) { setMsg(T("They couldn't be deleted just now. Please try again.")); }
    setBusy(false);
  };
  return (
    <>
      <div className="bar">
        <span className="meta"><span className="tkbadge demo">{T("Demo")}</span> {T("Demo money: these trades aren't counted in your results.")}
          {at ? ` ${T("Read from eToro {when}.", { when: stamp(at) })}` : ""}</span>
        <div className="right dlbar">
          {msg && <span className="m">{msg}</span>}
          <button type="button" className="ghost" disabled={busy} onClick={read}><Icon n="refresh-cw" size={15} /> {reading ? T("Reading…") : T("Refresh")}</button>
          <ConfirmButton className="ghost" ask={T("Delete all your demo trades from MarketNavi?")} yes={T("Delete all")} onYes={wipe}><Icon n="trash" size={15} /> {T("Delete all demo trades")}</ConfirmButton>
        </div>
      </div>
      {sum && sum.n > 0 && (
        <section className="tiles closed" aria-label={T("Demo trades")}>
          <div className="tile"><div className="l">{T("Result")}</div><div className={"v " + tone(sum.net)}>{money(sum.net)}</div><div className="s">{T("{n} closed trades", { n: sum.n.toLocaleString() })}</div></div>
          <div className="tile"><div className="l">{T("Win rate")}</div><div className="v">{pct(sum.win, 0, false)}</div><div className="s">{T("demo trades only")}</div></div>
          <div className="tile"><div className="l">{T("Plan steps kept")}</div><div className="v">{steps && steps.of > 0 ? `${Math.round((steps.kept / steps.of) * 100)}%` : "—"}</div><div className="s">{steps && steps.of > 0 ? T("{k} of {n}", { k: steps.kept, n: steps.of }) : T("from the trade ticket's plans")}</div></div>
        </section>
      )}
      {sum && sum.n === 0 && at && <p className="sub">{T("No closed demo trades yet. Open positions on the demo show below.")}</p>}
      <TradesD key={round} scope="demo" whose="all" since={null} hideRewards={false} zone={account.zone} conns={conns} onSummary={setSteps} />
    </>
  );
}
