import React, { useEffect, useState } from "react";
import { supabase } from "../../lib/supabase.js";
import { call } from "../../lib/service.js";
import Icon from "../../components/Icon.jsx";
import { authenticators, stepPassed } from "../../components/TwoStep.jsx";

// 🧪 eToro demo trading lab (6 Dec 2026, Angus: learn the write API on the demo portfolio before the trade plan
// workflow). Admin only during the beta, English only like the rest of Admin. Demo money only: the data service
// (service/etoro_demo.py) only calls eToro's demo endpoints, and every action needs a sign-in that passed two-step.
// Each action is recorded with what was sent and eToro's answer (demo_trade_actions), shown at the bottom.

const WHY = {
  two_step: "This needs a sign-in that passed two-step. Turn two-step on in Settings → Account, then sign out and in again.",
  no_key: "No demo key saved yet.",
  refused: "eToro refused the key. Check it is a Demo key with Write permission, and that it hasn't expired or been limited to other IP addresses.",
  slow_down: "eToro asked us to slow down (about 20 trading calls a minute). Wait a minute and try again.",
  not_set_up: "The data service can't read the key yet: SUPABASE_SERVICE_ROLE_KEY isn't set on Render (marketnavi-data → Environment).",
  no_table: "The lab's tables aren't there yet: run sql/2027-01-07_demo_trading.sql in Supabase.",
  vault: "The key couldn't be read from Vault just now.",
  unreachable: "eToro couldn't be reached just now.",
  demo_only: "Refused: the lab only talks to eToro's demo endpoints.",
  amount_or_units: "Give an amount or units, not both.",
  need_trigger: "An 'at a price' order needs the price that triggers it.",
  already_sent: "This order was already sent once, so it wasn't sent again. Use Look up to see whether it went through.",
  not_recorded: "Nothing was sent: the order couldn't be recorded first. Try again in a minute.",
  bad_leverage: "Leverage is capped at 5 in the lab.",
};
const why = (e) => {
  const d = (e && (e.detail || e.message)) || "";
  if (d.startsWith("refused|")) {              // "refused|403|eToro's words": our advice plus what eToro said
    const [, code, said] = d.split("|");
    return `${WHY.refused} eToro answered HTTP ${code}${said ? `: “${said}”` : ""}.`;
  }
  return WHY[d] || (d.startsWith("bad_") ? `Check the ${d.slice(4)}.` : d.startsWith("etoro_") ? `eToro answered HTTP ${d.slice(6)}.` : d || "That didn't work.");
};
// eToro's "no stop": a long's stop at 0.01 (far below any real price), as on the first demo trade (6 Dec 2026)
const noStop = (sl, open) => sl == null || Number(sl) === 0 || (Number(sl) <= 0.01 && Number(open) > 1);
const pick = (o, ...names) => { for (const n of names) if (o && o[n] != null) return o[n]; return null; };
const fmt = (v, d = 2) => (v == null || v === "" ? "—" : Number(v).toLocaleString("en-GB", { maximumFractionDigits: d }));
// Was the answer definite? A time-out or an unreachable eToro may still have placed the order: keep the request ID,
// so pressing Send again is refused by the server ("already sent") instead of sending a second order.
const unsure = (x) => /unreachable|timeout|timed out|etoro_5|502|503|504|already_sent|already sent/i.test(String((x && (x.detail || x.message)) || x || ""));
const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (c ^ (Math.random() * 16) >> (c / 4)).toString(16)));

export default function DemoLab({ when }) {
  const [gate, setGate] = useState(null);          // {two: bool (two-step on), passed: bool}
  const [key, setKey] = useState(undefined);
  const load = () => supabase.from("demo_trade_keys").select("label, created_at, last_used_at, last_error").limit(1)
    .then(({ data, error }) => setKey(error ? { missing: true } : (data && data[0]) || null));
  useEffect(() => {
    Promise.all([authenticators().catch(() => []), stepPassed()]).then(([l, p]) => setGate({ two: l.length > 0, passed: p }));
    load();
  }, []);
  if (!gate || key === undefined) return <p className="sub">Loading…</p>;
  return (
    <div className="lab">
      <p className="sub">Learn and test eToro's trading API on the <b>demo</b> portfolio (virtual money). Nothing here can touch a real account: the data service only calls eToro's demo endpoints. Every action is recorded below with what was sent and what eToro answered.</p>
      {!(key && !key.missing) && <Outbound />}
      {!gate.two ? (
        <div className="note bad">Turn on two-step sign-in first: <a href="#settings/account">Settings → Account → Two-step sign-in</a>. A trading key can't be saved or used without it.</div>
      ) : !gate.passed ? (
        <div className="note bad">This sign-in didn't pass two-step. Sign out and in again with your code.</div>
      ) : key && key.missing ? (
        <div className="note bad">{WHY.no_table}</div>
      ) : !key ? <KeyForm onSaved={load} /> : (
        <>
          <KeyRow k={key} when={when} onGone={load} />
          <Lab when={when} />
        </>
      )}
    </div>
  );
}

// The address eToro will see the data service calling from, for the key's IP allowlist (eToro's form takes single
// addresses, not Render's ranges).
function Outbound() {
  const [o, setO] = useState(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => { call("/demo/outbound").then(setO).catch(() => setO({ error: true })); }, []);
  const list = (o && o.addresses) || [];
  return (
    <div className="note">
      <b>For eToro's IP allowlist:</b>{" "}
      {!o ? "checking which address this service calls from…" : o.error || !list.length ? "couldn't check just now (the allowlist is optional; you can leave it empty for the demo key)." : (<>
        paste <code>{list.join(",")}</code>{" "}
        <button type="button" className="ghost sm" onClick={() => { try { navigator.clipboard.writeText(list.join(",")); setCopied(true); } catch (e) { /* no clipboard */ } }}>{copied ? "Copied" : "Copy"}</button>
        <span className="m"> · seen in {o.checked} checks just now. Render can switch to another address in its Singapore range; if eToro then answers "forbidden", come back here and add the new one.</span>
      </>)}
    </div>
  );
}

function KeyForm({ onSaved }) {
  const [api, setApi] = useState(""), [user, setUser] = useState(""), [label, setLabel] = useState("eToro demo");
  const [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const save = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    const { error } = await supabase.rpc("demo_save_key", { p_keys: { api_key: api.trim(), user_key: user.trim() }, p_label: label.trim() });
    setBusy(false);
    if (error) { const m = String(error.message || ""); setErr(m.includes("two_step") ? WHY.two_step : m.includes("admin") ? "Admins only during the beta." : m.includes("demo_save_key") ? WHY.no_table : "That key couldn't be saved."); return; }
    setApi(""); setUser(""); onSaved();
  };
  return (
    <form className="labbox form" onSubmit={save}>
      <h3>Connect the eToro demo account</h3>
      <ol className="labsteps">
        <li>In eToro: Settings → Trading → API Key Management → Create New Key.</li>
        <li>Environment <b>Demo</b>, Permissions <b>Write</b>. Optional: an expiry date. Leave the IP allowlist empty: our server's address isn't fixed.</li>
        <li>Confirm with the code eToro texts you, then copy the key from Generated Keys.</li>
      </ol>
      <label>Your demo Write key (x-user-key)<input type="password" autoComplete="off" value={user} onChange={(e) => setUser(e.target.value)} required /></label>
      <label>eToro public API key (x-api-key)<input type="password" autoComplete="off" value={api} onChange={(e) => setApi(e.target.value)} required /></label>
      <label>Name<input type="text" maxLength={60} value={label} onChange={(e) => setLabel(e.target.value)} /></label>
      <p className="m">The keys go straight into Supabase Vault (encrypted). Only the data service can read them back, and only to call eToro's demo endpoints.</p>
      {err && <div className="note bad">{err}</div>}
      <div><button type="submit" className="primary" disabled={busy || !api.trim() || !user.trim()}><Icon n="lock" size={15} /> Save the demo key</button></div>
    </form>
  );
}

function KeyRow({ k, when, onGone }) {
  const [ask, setAsk] = useState(false);
  const gone = async () => { const { error } = await supabase.rpc("demo_delete_key"); if (!error) onGone(); };
  return (
    <div className="labkey">
      <span>🔐 <b>{k.label || "eToro demo"}</b> · saved {when(k.created_at)}{k.last_used_at ? ` · last used ${when(k.last_used_at)}` : ""}</span>
      {k.last_error && <span className="bad">{k.last_error}</span>}
      {ask ? <span className="labask">Remove the key? <button type="button" className="ghost danger" onClick={gone}>Remove</button> <button type="button" className="ghost" onClick={() => setAsk(false)}>Cancel</button></span>
        : <button type="button" className="linkish" onClick={() => setAsk(true)}>Remove key</button>}
    </div>
  );
}

function Lab({ when }) {
  const [pf, setPf] = useState(null), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const [log, setLog] = useState([]);
  const [names, setNames] = useState({});          // instrument id → symbol, from searches and the log
  const loadLog = () => supabase.from("demo_trade_actions").select("*").order("at", { ascending: false }).limit(60)
    .then(({ data }) => { setLog(data || []); const n = {}; (data || []).forEach((r) => { if (r.instrument_id && r.symbol) n[r.instrument_id] = r.symbol; }); setNames((o) => ({ ...n, ...o })); });
  const refresh = async () => {
    setBusy(true); setErr("");
    try { setPf(await call("/demo/portfolio", { timeout: 40000 })); } catch (e) { setErr(why(e)); }
    setBusy(false); loadLog();
  };
  useEffect(() => { refresh(); }, []);
  const after = () => { setTimeout(refresh, 1500); };
  return (
    <>
      <section className="labbox">
        <div className="labhead"><h3>Demo account</h3><button type="button" className="ghost" onClick={refresh} disabled={busy}><Icon n="refresh-cw" size={15} /> Refresh</button></div>
        {err && <div className="note bad">{err}</div>}
        {pf && (
          <>
            <div className="labfigs">
              <div><span className="m">Available</span><b>${fmt(pf.credit)}</b></div>
              <div><span className="m">Unrealised P&L</span><b className={pf.unrealized > 0 ? "good" : pf.unrealized < 0 ? "bad" : ""}>${fmt(pf.unrealized)}</b></div>
              <div><span className="m">Open positions</span><b>{pf.positions.length}</b></div>
              <div><span className="m">Pending orders</span><b>{pf.orders.length + pf.closing.length}</b></div>
            </div>
            <Positions list={pf.positions} names={names} when={when} onDone={after} />
            <Orders list={[...pf.orders, ...pf.closing]} names={names} when={when} onDone={after} />
          </>
        )}
      </section>
      <NewOrder onDone={after} onName={(id, s) => setNames((o) => ({ ...o, [id]: s }))} />
      <History log={log} when={when} />
    </>
  );
}

function Result({ r }) {
  if (!r) return null;
  if (r.error) return <div className="note bad">{r.error}</div>;
  return <details className="labreply" open><summary>eToro answered HTTP {r.status}{r.status === 202 ? " (accepted: eToro applies it in a moment; press Refresh to see it)" : ""}{r.requestId ? ` · request ${r.requestId.slice(0, 8)}…` : ""}</summary><pre>{JSON.stringify(r.reply, null, 1)}</pre></details>;
}

function Positions({ list, names, when, onDone }) {
  const [open, setOpen] = useState(null);          // [positionId, "edit" | "close"]
  if (!list.length) return <p className="sub">No open positions.</p>;
  return (
    <div className="tscroll">
      <table className="labt">
        <thead><tr><th>Position</th><th>Side</th><th className="r">Amount</th><th className="r">Units</th><th className="r">Open rate</th><th className="r">Lev.</th><th className="r">Stop</th><th className="r">Target</th><th>Opened</th><th /></tr></thead>
        <tbody>
          {list.map((p) => {
            const id = pick(p, "positionID", "positionId"), inst = pick(p, "instrumentID", "instrumentId");
            const trailing = pick(p, "isTslEnabled", "isTrailingStopLoss");
            return (
              <React.Fragment key={id}>
                <tr>
                  <td><b>{names[inst] || `#${inst}`}</b><div className="m">{id}</div></td>
                  <td>{pick(p, "isBuy") === false ? "Sell" : "Buy"}</td>
                  <td className="r">${fmt(pick(p, "amount"))}</td>
                  <td className="r">{fmt(pick(p, "units"), 6)}</td>
                  <td className="r">{fmt(pick(p, "openRate"), 5)}</td>
                  <td className="r">×{fmt(pick(p, "leverage"), 0)}</td>
                  <td className="r" title={noStop(pick(p, "stopLossRate"), pick(p, "openRate")) ? "eToro stores 'no stop' as a stop at 0.01 (a long can't fall below it)" : ""}>{noStop(pick(p, "stopLossRate"), pick(p, "openRate")) ? "none" : fmt(pick(p, "stopLossRate"), 5)}{trailing ? " ↗ trailing" : ""}</td>
                  <td className="r" title={!Number(pick(p, "takeProfitRate")) ? "eToro stores 'no target' as 0" : ""}>{!Number(pick(p, "takeProfitRate")) ? "none" : fmt(pick(p, "takeProfitRate"), 5)}</td>
                  <td>{when(pick(p, "openDateTime", "openDate"))}</td>
                  <td className="labacts">
                    <button type="button" className="ghost" onClick={() => setOpen([id, "edit"])}><Icon n="pencil" size={14} /> Stop / target</button>
                    <button type="button" className="ghost" onClick={() => setOpen([id, "close"])}>Close</button>
                  </td>
                </tr>
                {open && open[0] === id && <tr><td colSpan={10}>
                  {open[1] === "edit" ? <EditForm p={p} id={id} inst={inst} sym={names[inst]} onDone={() => { setOpen(null); onDone(); }} onCancel={() => setOpen(null)} />
                    : <CloseForm p={p} id={id} inst={inst} sym={names[inst]} onDone={() => { setOpen(null); onDone(); }} onCancel={() => setOpen(null)} />}
                </td></tr>}
              </React.Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function EditForm({ p, id, inst, sym, onDone, onCancel }) {
  const [sl, setSl] = useState(noStop(pick(p, "stopLossRate"), pick(p, "openRate")) ? "" : pick(p, "stopLossRate") || ""), [tp, setTp] = useState(Number(pick(p, "takeProfitRate")) ? pick(p, "takeProfitRate") : "");
  const [type, setType] = useState(pick(p, "isTslEnabled") ? "trailing" : "fixed"), [clearTp, setClearTp] = useState(false);
  const [r, setR] = useState(null), [busy, setBusy] = useState(false);
  const send = async (e) => {
    e.preventDefault(); setBusy(true);
    try { setR(await call(`/demo/position/${id}`, { method: "PATCH", body: { stopLossRate: sl ? Number(sl) : null, takeProfitRate: tp ? Number(tp) : null, stopLossType: type, clearTakeProfit: clearTp, instrumentId: inst, symbol: sym || "", requestId: uuid() } })); setTimeout(onDone, 2500); } catch (x) { setR({ error: why(x) }); }
    setBusy(false);
  };
  return (
    <form className="labform" onSubmit={send}>
      <label>Stop loss rate<input type="number" step="any" value={sl} onChange={(e) => setSl(e.target.value)} /></label>
      <label>Stop type<select value={type} onChange={(e) => setType(e.target.value)}><option value="fixed">Fixed</option><option value="trailing">Trailing</option></select></label>
      <label>Take profit rate<input type="number" step="any" value={tp} onChange={(e) => setTp(e.target.value)} disabled={clearTp} /></label>
      <label className="chk"><input type="checkbox" checked={clearTp} onChange={(e) => setClearTp(e.target.checked)} /> Remove the take profit</label>
      <div className="labbtns"><button type="submit" className="primary" disabled={busy}>Send change</button><button type="button" className="ghost" onClick={onCancel}>Cancel</button></div>
      <Result r={r} />
    </form>
  );
}

function CloseForm({ p, id, inst, sym, onDone, onCancel }) {
  const [units, setUnits] = useState(""), [r, setR] = useState(null), [busy, setBusy] = useState(false);
  const pending = React.useRef(null);                  // {units, requestId} until eToro's answer is definite
  const send = async (e) => {
    e.preventDefault(); setBusy(true);
    const u = units ? Number(units) : null;
    if (!pending.current || pending.current.units !== u) pending.current = { units: u, requestId: uuid() };
    try { setR(await call(`/demo/close/${id}`, { method: "POST", body: { instrumentId: inst, units: u, symbol: sym || "", requestId: pending.current.requestId } })); pending.current = null; setTimeout(onDone, 2500); }
    catch (x) { if (!unsure(x)) pending.current = null; setR({ error: why(x) }); }
    setBusy(false);
  };
  return (
    <form className="labform" onSubmit={send}>
      <label>Units to close (empty: all {fmt(pick(p, "units"), 6)})<input type="number" step="any" min="0" value={units} onChange={(e) => setUnits(e.target.value)} /></label>
      <div className="labbtns"><button type="submit" className="primary" disabled={busy}>{units ? "Close these units" : "Close the whole position"}</button><button type="button" className="ghost" onClick={onCancel}>Cancel</button></div>
      <Result r={r} />
    </form>
  );
}

function Orders({ list, names, when, onDone }) {
  const [r, setR] = useState({});
  if (!list.length) return null;
  const act = async (id, how) => {
    try { const x = how === "cancel" ? await call(`/demo/order/${id}`, { method: "DELETE" }) : await call(`/demo/order/${id}`); setR((o) => ({ ...o, [id]: x })); if (how === "cancel") onDone(); }
    catch (e) { setR((o) => ({ ...o, [id]: { error: why(e) } })); }
  };
  return (
    <>
      <h4>Pending orders</h4>
      <ul className="laborders">
        {list.map((o) => {
          const id = pick(o, "orderID", "orderId"), inst = pick(o, "instrumentID", "instrumentId");
          return (
            <li key={id}>
              <span><b>{names[inst] || `#${inst}`}</b> · order {id} · {pick(o, "isBuy") === false ? "sell" : "buy"} {pick(o, "amount") != null ? `$${fmt(o.amount)}` : `${fmt(pick(o, "units", "unitsToDeduct"), 6)} units`}{pick(o, "rate", "triggerRate") ? ` at ${fmt(pick(o, "rate", "triggerRate"), 5)}` : ""} · {when(pick(o, "openDateTime", "lastUpdate"))}</span>
              <span className="labacts"><button type="button" className="ghost" onClick={() => act(id, "check")}>Check status</button><button type="button" className="ghost danger" onClick={() => act(id, "cancel")}>Cancel order</button></span>
              <Result r={r[id]} />
            </li>
          );
        })}
      </ul>
    </>
  );
}

function NewOrder({ onDone, onName }) {
  const [q, setQ] = useState(""), [found, setFound] = useState(null), [inst, setInst] = useState(null);
  const [side, setSide] = useState("buy"), [by, setBy] = useState("amount"), [size, setSize] = useState("");
  const [lev, setLev] = useState("1"), [kind, setKind] = useState("mkt"), [trigger, setTrigger] = useState("");
  const [sl, setSl] = useState(""), [slType, setSlType] = useState("fixed"), [tp, setTp] = useState(""), [note, setNote] = useState("");
  const [r, setR] = useState(null), [busy, setBusy] = useState(false), [last, setLast] = useState(null);
  const find = async (e) => {
    e && e.preventDefault(); if (!q.trim()) return;
    try { const x = await call(`/demo/search?q=${encodeURIComponent(q.trim())}`); setFound(x.items || []); } catch (x) { setFound([]); setR({ error: why(x) }); }
  };
  const body = () => ({ instrumentId: inst && inst.id, symbol: inst ? inst.symbol : "", transaction: side, [by]: Number(size), leverage: Number(lev) || 1,
    orderType: kind, triggerRate: kind === "mit" ? Number(trigger) : null, stopLossRate: sl ? Number(sl) : null, stopLossType: slType,
    takeProfitRate: tp ? Number(tp) : null, note: note.trim() });
  const pending = React.useRef(null);                  // the order whose answer isn't definite yet: same request ID
  const send = async (again) => {
    setBusy(true);
    const fresh = body();
    const same = pending.current && JSON.stringify({ ...pending.current, requestId: null }) === JSON.stringify({ ...fresh, requestId: null });
    if (pending.current && !same && !again) {           // the last order's outcome is still unknown: look it up first
      setR({ error: "The last order's outcome isn't known yet. Use Look up first; nothing new was sent." }); setBusy(false); return;
    }
    const b = again && last ? last : same ? pending.current : { ...fresh, requestId: uuid() };
    pending.current = b; setLast(b);                    // Look up works even when the call fails
    try { setR(await call("/demo/order", { method: "POST", body: b })); pending.current = null; onDone(); }
    catch (x) { if (!unsure(x)) pending.current = null; setR({ error: why(x) }); }
    setBusy(false);
  };
  const ready = inst && Number(size) > 0 && (kind === "mkt" || Number(trigger) > 0);
  return (
    <section className="labbox">
      <h3>New demo order</h3>
      <form className="labsearch" onSubmit={find}>
        <input type="text" placeholder="Symbol, e.g. BTC or AAPL" value={q} onChange={(e) => setQ(e.target.value.toUpperCase())} aria-label="Symbol" />
        <button type="submit" className="ghost"><Icon n="search" size={15} /> Find</button>
      </form>
      {found && (found.length ? (
        <div className="labfound">{found.slice(0, 8).map((i) => (
          <button key={i.id} type="button" className={"chip" + (inst && inst.id === i.id ? " on" : "")} onClick={() => { setInst(i); onName(i.id, i.symbol); }}>
            {i.symbol} <span className="m">#{i.id}{i.name ? ` · ${i.name}` : ""}</span>
          </button>))}</div>
      ) : <p className="sub">No instrument found.</p>)}
      {inst && (
        <form className="labform" onSubmit={(e) => { e.preventDefault(); send(false); }}>
          <div className="seg" role="radiogroup" aria-label="Side">{[["buy", "Buy"], ["sell", "Sell"]].map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={side === k} className={side === k ? "on" : ""} onClick={() => setSide(k)}>{l}</button>)}</div>
          <div className="seg" role="radiogroup" aria-label="Size by">{[["amount", "Amount $"], ["units", "Units"]].map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={by === k} className={by === k ? "on" : ""} onClick={() => setBy(k)}>{l}</button>)}</div>
          <label>{by === "amount" ? "Amount (USD)" : "Units"}<input type="number" step="any" min="0" value={size} onChange={(e) => setSize(e.target.value)} required /></label>
          <label>Leverage<input type="number" min="1" max="5" step="1" value={lev} onChange={(e) => setLev(e.target.value)} /></label>
          <label>Order<select value={kind} onChange={(e) => setKind(e.target.value)}><option value="mkt">Market (now)</option><option value="mit">At a price (market-if-touched)</option></select></label>
          {kind === "mit" && <label>Trigger price<input type="number" step="any" value={trigger} onChange={(e) => setTrigger(e.target.value)} required /></label>}
          <label>Stop loss rate<input type="number" step="any" value={sl} onChange={(e) => setSl(e.target.value)} /></label>
          <label>Stop type<select value={slType} onChange={(e) => setSlType(e.target.value)}><option value="fixed">Fixed</option><option value="trailing">Trailing</option></select></label>
          <label>Take profit rate<input type="number" step="any" value={tp} onChange={(e) => setTp(e.target.value)} /></label>
          <label className="wide">Note for the log (what this tests)<input type="text" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. trailing stop on BTC, does it follow the peak?" /></label>
          <div className="labbtns wide">
            <button type="submit" className="primary" disabled={busy || !ready}><Icon n="send" size={15} /> Send demo order: {side} {inst.symbol}</button>
            {last && <button type="button" className="ghost" disabled={busy} onClick={async () => { setBusy(true); try { setR(await call(`/demo/lookup?ref=${encodeURIComponent(last.requestId)}`)); pending.current = null; } catch (x) { setR({ error: why(x) }); } setBusy(false); onDone(); }}
              title="Asks eToro which order was sent with the last request ID: the safe check before ever sending again">Look up the last one by request ID</button>}
            {last && <button type="button" className="ghost" disabled={busy} onClick={() => send(true)} title="Tries the last order again with the same request ID: MarketNavi refuses it before eToro sees it (an order is never sent twice)">Check: a resend is refused</button>}
          </div>
          <div className="wide"><Result r={r} /></div>
        </form>
      )}
      {!inst && r && <Result r={r} />}
    </section>
  );
}

function History({ log, when }) {
  return (
    <section className="labbox">
      <h3>What was sent, and what eToro answered</h3>
      {!log.length ? <p className="sub">Nothing yet.</p> : (
        <ul className="labhist">
          {log.map((a) => (
            <li key={a.id}>
              <details>
                <summary>
                  <span className={"labst " + (a.status >= 200 && a.status < 300 ? "good" : "bad")}>{a.status || "—"}</span>
                  <b>{a.action}</b> {a.symbol || (a.instrument_id ? `#${a.instrument_id}` : "")}
                  {a.order_id ? ` · order ${a.order_id}` : ""}{a.position_id ? ` · position ${a.position_id}` : ""}
                  <span className="m"> · {when(a.at)}{a.request_id ? ` · our request ${a.request_id.slice(0, 8)}` : ""}{a.note ? ` · ${a.note}` : ""}</span>
                </summary>
                <div className="labpair">
                  <div><span className="m">Sent{a.request_id ? ` · request ${a.request_id}` : ""}</span><pre>{JSON.stringify(a.sent, null, 1)}</pre></div>
                  <div><span className="m">eToro answered</span><pre>{JSON.stringify(a.reply, null, 1)}</pre></div>
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
