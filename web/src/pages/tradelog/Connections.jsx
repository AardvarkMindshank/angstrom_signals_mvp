import React, { useEffect, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import Icon from "../../components/Icon.jsx";
import { authenticators, stepPassed } from "../../components/TwoStep.jsx";
import { rpc } from "../../lib/api.js";
import { stamp } from "../../lib/format.js";
import { supabase, me } from "../../lib/supabase.js";
import { watchlists } from "../../lib/assets.js";

export const LIMIT = { free: 0, plus: 1, pro: 2, elite: 10 };
export const PLATFORMS = { etoro: "eToro", binance: "Binance", coinbase: "Coinbase", kraken: "Kraken" };
const STATUS = () => ({ new: T("Importing"), importing: T("Importing"), ok: T("Connected"), failing: T("Needs attention"), paused: T("Paused") });

// Each connection's name: the member's own label, else the platform, numbered when there are several.
export function names(conns) {
  const seen = {}, out = {};
  [...conns].sort((a, b) => String(a.created_at).localeCompare(String(b.created_at))).forEach((c) => {
    const base = PLATFORMS[c.platform] || c.platform;
    seen[base] = (seen[base] || 0) + 1;
    out[c.id] = (c.label || "").trim() || (seen[base] === 1 ? base : `${base} ${seen[base]}`);
  });
  return out;
}

// Connect a platform with a read-only key: eToro, Binance (spot and Convert), Coinbase or Kraken (7 Dec 2026). Each has its own steps and
// fields; the keys go straight to the database, which keeps them encrypted, and only the background worker reads them.
const GUIDE = () => ({
  etoro: {
    steps: [T("In eToro, open Settings, then Trading, then API Key Management, and create a key."),
      T("Choose Read permission only (never Write) and your real account. Leave the IP list empty."),
      T("Paste the key below, with eToro's public key. MarketNavi stores them encrypted and can only read your trades. It can never place, change or close a trade.")],
    // the same order as eToro's own key pop-up: your key first, then eToro's public key (Angus, 6 Dec 2026)
    fields: [["user_key", T("Your eToro API key (Read)"), "password"], ["api_key", T("eToro public key"), "password"]],
    sure: T("I created this key with Read permission only"),
    done: T("Connected. Your closed trades will appear within about 5 minutes."),
  },
  binance: {
    steps: [T("In Binance (app or website), open your profile, then API Management, and create an API key (System generated). Name it, for example, MarketNavi."),
      T("Leave only Enable Reading ticked: never Spot & Margin Trading or Withdrawals. IP access can stay Unrestricted, since a read-only key can't trade or withdraw."),
      T("Paste the API key and the Secret key below. Binance shows the Secret key only once. MarketNavi reads your spot trades, Converts and balances; it can never trade or move funds.")],
    fields: [["api_key", T("Binance API key"), "password"], ["api_secret", T("Binance Secret key"), "password"]],
    sure: T("I created this key with Enable Reading only"),
    done: T("Connected. Your Binance trades will appear within about 5 minutes; a year of Converts is read over the next hour."),
  },
  coinbase: {
    steps: [T("Sign in at portal.cdp.coinbase.com (the Coinbase Developer Platform) with your Coinbase login, open API keys, and create a Secret API key."),
      T("Choose View permission only (never Trade or Transfer) and, under advanced settings, the ECDSA signature algorithm."),
      T("Download the key file. Paste its name (it starts with organizations/) and its private key below, or paste the whole file into the first box. MarketNavi reads your trades and balances; it can never trade or move funds.")],
    fields: [["api_key", T("Coinbase key name (organizations/…)"), "password"], ["api_secret", T("Coinbase private key"), "textarea"]],
    sure: T("I created this key with View permission only"),
    done: T("Connected. Your Coinbase trades will appear within about 5 minutes."),
  },
  kraken: {
    steps: [T("In Kraken (Kraken Pro, or kraken.com on a computer), open Settings, then API, and create a new key. Name it, for example, MarketNavi."),
      T("Tick only Query Funds and Query Closed Orders & Trades: never Deposit, Withdraw, Create & Modify Orders or Cancel/Close Orders."),
      T("Paste the API key and the Private key below. Kraken shows the Private key only once. MarketNavi reads your trades and balances; it can never trade or move funds.")],
    fields: [["api_key", T("Kraken API key"), "password"], ["api_secret", T("Kraken Private key"), "password"]],
    sure: T("I created this key with the two Query permissions only"),
    done: T("Connected. Your Kraken trades will appear within about 5 minutes."),
  },
});

export function Connect({ onDone }) {
  const [platform, setPlatform] = useState("etoro");
  const [vals, setVals] = useState({});
  const [label, setLabel] = useState("eToro");
  const [sure, setSure] = useState(false);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const [gate, setGate] = useState(null);          // two-step: switched on, and passed by this sign-in (security review)
  useEffect(() => {
    Promise.all([authenticators(), stepPassed()]).then(([l, p]) => setGate({ two: l.length > 0, passed: p }))
      .catch(() => setGate({ failed: true }));          // can't tell: say so, don't claim two-step is off
  }, []);
  const g = GUIDE()[platform];
  const choose = (p) => { setPlatform(p); setVals({}); setSure(false); setMsg(null); setLabel(PLATFORMS[p]); };
  const set = (k, v) => {
    // Coinbase: the whole downloaded key file pasted in one box fills both fields.
    if (platform === "coinbase" && /"privateKey"/.test(v)) {
      try { const j = JSON.parse(v); setVals({ api_key: j.name || j.id || "", api_secret: j.privateKey || "" }); return; } catch (e) { /* not the whole file */ }
    }
    setVals({ ...vals, [k]: v });
  };
  const submit = async (e) => {
    e.preventDefault();
    const keys = Object.fromEntries(g.fields.map(([k]) => [k, String(vals[k] || "").trim()]));
    if (Object.values(keys).some((v) => !v) || !sure) { setMsg(["bad", T("Paste both keys and tick the box first.")]); return; }
    setBusy(true);
    try {
      await rpc("tradelog_save_connection", { p_platform: platform, p_label: label.trim() || PLATFORMS[platform], p_keys: keys });
      setVals({}); setSure(false);
      setMsg(["good", g.done]);
      onDone && onDone();
    } catch (err) {
      setMsg(["bad", /two-step/.test(String((err && err.message) || err))
        ? T("Saving a platform key needs a sign-in that passed two-step. Turn on two-step in Settings › Account.")
        : T("Could not save the connection. Please try again.")]);
    }
    setBusy(false);
  };
  return (
    <section className="card">
      <h2>{T("Connect a platform (read-only)")}</h2>
      <div className="seg" role="radiogroup" aria-label={T("Platform")} style={{ margin: "10px 0", display: "inline-flex", width: "auto" }}>
        {Object.entries(PLATFORMS).map(([k, n]) => <button key={k} type="button" role="radio" aria-checked={platform === k} className={platform === k ? "on" : ""} onClick={() => choose(k)}>{n}</button>)}
      </div>
      {gate && gate.two && gate.passed && <ol className="steps">{g.steps.map((x, i) => <li key={i}>{x}</li>)}</ol>}
      <p className="sub">{T("MarketNavi will never ask for a key by email or message.")}</p>
      {gate && gate.failed && <div className="note bad">{T("Couldn't check two-step just now. Please try again in a minute.")}</div>}
      {gate && !gate.failed && !gate.two && <div className="note bad">{T("Connecting a platform needs two-step sign-in. Turn it on first.")} <a href="#settings/account" className="tap44">{T("Settings › Account")}</a></div>}
      {gate && gate.two && !gate.passed && <div className="note bad">{T("This sign-in didn't pass two-step. Sign out and in again with your code.")}</div>}
      {gate && gate.two && gate.passed && <form className="form" onSubmit={submit} autoComplete="off">
        {g.fields.map(([k, lab, kind]) => (
          <label key={platform + k}>{lab}
            {kind === "textarea"
              ? <textarea rows={4} spellCheck={false} value={vals[k] || ""} onChange={(e) => set(k, e.target.value)} style={{ fontFamily: "monospace", fontSize: 12 }} />
              : <input type="password" value={vals[k] || ""} onChange={(e) => set(k, e.target.value)} />}
          </label>
        ))}
        <label>{T("Name for this platform's tab")}<input type="text" maxLength={30} value={label} onChange={(e) => setLabel(e.target.value)} /></label>
        <label className="check"><input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />{g.sure}</label>
        {msg && <div className={"note " + msg[0]}>{msg[1]}</div>}
        <button type="submit" className="primary" disabled={busy}>{T("Connect")}</button>
      </form>}
    </section>
  );
}

// Rename or disconnect a connection, or delete everything.
export function Manage({ conns, plan, onChange }) {
  const label = names(conns);
  const [edits, setEdits] = useState({});
  const [wipe, setWipe] = useState(false);
  const [sure, setSure] = useState(null);         // Disconnect asks once more before it removes a platform
  const [asked, setAsked] = useState({});         // each platform's own Refresh: what happened, shown beside it
  const refresh = async (c) => {
    let msg;
    let ok = false;
    try { ok = await rpc("tradelog_request_refresh", { p_id: c.id }); msg = ok ? T("Refresh requested. The time above updates by itself when it's done.") : T("Synced recently. Try again in a few minutes."); }
    catch (e) { msg = T("Could not ask for a refresh. Please try again."); }
    setAsked((a) => ({ ...a, [c.id]: msg }));
    setTimeout(() => setAsked((a) => ({ ...a, [c.id]: "" })), ok ? 15000 : 5000);
    if (ok && onChange) {                         // the list is read again every 30 seconds for 10 minutes, so the time moves on
      clearInterval(poll.current);
      const until = Date.now() + 10 * 60000;
      poll.current = setInterval(() => { if (Date.now() > until) clearInterval(poll.current); else onChange(); }, 30000);
    }
  };
  const poll = useRef(null);
  useEffect(() => () => clearInterval(poll.current), []);
  const status = STATUS();
  const act = async (fn) => { try { await fn(); onChange && onChange(); } catch (e) { /* the row rules said no */ } };
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <section className="card">
        <h2>{T("Manage connections")}</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 14, marginTop: 10 }}>
          {conns.slice().sort((a, b) => String(label[a.id]).localeCompare(String(label[b.id]))).map((c) => (
            <div key={c.id} className="conn">
              <div><b>{label[c.id]}</b> · <span className="m">{status[c.status] || status.new}</span>
                {c.last_sync_at && <span className="m" title={T("When MarketNavi last fetched the trades and positions from the platform")}> · {T("Trades fetched {when}", { when: stamp(c.last_sync_at) })}</span>}
                {c.last_error && <div className="note bad" style={{ marginTop: 6 }}>{T(c.last_error)}</div>}
              </div>
              <div className="bar">
                <input type="text" maxLength={30} value={edits[c.id] ?? label[c.id]} onChange={(e) => setEdits({ ...edits, [c.id]: e.target.value })} aria-label={T("Name for this platform's tab")} />
                <button type="button" className="ghost" disabled={!(edits[c.id] || "").trim() || edits[c.id] === label[c.id]}
                  onClick={() => act(() => rpc("tradelog_rename_connection", { p_id: c.id, p_label: edits[c.id].trim() }))}>{T("Save name")}</button>
                <button type="button" className="ghost" onClick={() => refresh(c)} title={T("Fetch this platform's trades again now")}><Icon n="refresh-cw" size={15} /> {T("Refresh")}</button>
                {sure === c.id
                  ? <><button type="button" className="danger-btn" onClick={() => { setSure(null); act(() => rpc("tradelog_delete_connection", { p_id: c.id })); }}>{T("Disconnect {name}", { name: label[c.id] })}</button>
                    <button type="button" className="ghost" onClick={() => setSure(null)}>{T("Cancel")}</button></>
                  : <button type="button" className="ghost" onClick={() => setSure(c.id)}>{T("Disconnect")}</button>}
              </div>
              {asked[c.id] && <p className="m" role="status" style={{ margin: "6px 0 0" }}>{asked[c.id]}</p>}
            </div>
          ))}
        </div>
        <div className="danger">
          <label className="check"><input type="checkbox" checked={wipe} onChange={(e) => setWipe(e.target.checked)} />{T("Delete every connection, trade, snapshot and note")}</label>
          <button type="button" className="danger-btn" disabled={!wipe} onClick={() => act(() => rpc("tradelog_delete_everything", {}))}>{T("Delete all my Trade Log data")}</button>
        </div>
      </section>
      <AutoWatch />
      {conns.length < (LIMIT[plan] ?? 2)
        ? <Connect onDone={onChange} />
        : <p className="sub">{T("Your plan includes {n} connection(s). Disconnect one, or upgrade, to add another.", { n: LIMIT[plan] ?? 2 })}</p>}
    </div>
  );
}

// ⭐ Open positions onto the watchlist (tradelog_autowatch.py): off until the member turns it on. After each platform
// updates, the background job adds what they hold and don't watch yet. It never removes anything, and an asset it
// added that the member later removes is left alone from then on. Saved on its own row, so nothing else is touched.
function AutoWatch() {
  const [row, setRow] = useState(undefined);       // undefined: loading; null: the SQL isn't run yet
  const [err, setErr] = useState("");
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const u = await me();
        const r = await supabase.from("tradelog_autowatch").select("enabled,include_copied,last_report").eq("user_id", u.user.id).limit(1);
        if (!live) return;
        if (r.error) { setRow(null); return; }
        setRow((r.data && r.data[0]) || { enabled: false, include_copied: false, last_report: null });
      } catch (e) { live && setRow(null); }
    })();
    return () => { live = false; };
  }, []);
  if (row === undefined || row === null) return null;
  const save = async (updates) => {
    const next = { ...row, ...updates };
    setRow(next); setErr("");
    try {
      const u = await me();
      const r = await supabase.from("tradelog_autowatch").upsert({ user_id: u.user.id, enabled: next.enabled, include_copied: next.include_copied, updated_at: new Date().toISOString() });
      if (r.error) throw r.error;
      watchlists.reset();
    } catch (e) { setRow(row); setErr(T("That didn't save. Please try again.")); }
  };
  const rep = row.last_report || {};
  const sw = (on, label, onChange) => <button type="button" role="switch" aria-checked={!!on} aria-label={label} className={"switch" + (on ? " on" : "")} onClick={() => onChange(!on)}><span /></button>;
  return (
    <section className="card">
      <h2>{T("Watchlist")}</h2>
      <div className="srows">
        <div className="srow2">
          <div className="stext"><div className="stitle">{T("Add my open positions to my watchlist")}</div>
            <div className="shelp">{T("After each update, anything you hold on a connected platform that isn't on your watchlist yet is added, so your alerts, scans and daily plan cover it. Nothing is ever removed, and an asset you remove yourself isn't added again.")}</div></div>
          <div className="sctl">{sw(row.enabled, T("Add my open positions to my watchlist"), (v) => save({ enabled: v }))}</div>
        </div>
        {row.enabled && (
          <div className="srow2">
            <div className="stext"><div className="stitle">{T("Include positions from copy trading")}</div>
              <div className="shelp">{T("Assets held through traders you copy on eToro. Off: only your own positions.")}</div></div>
            <div className="sctl">{sw(row.include_copied, T("Include positions from copy trading"), (v) => save({ include_copied: v }))}</div>
          </div>
        )}
      </div>
      {err && <p className="note bad">{err}</p>}
      {row.enabled && (
        <div className="sub" style={{ display: "flex", flexDirection: "column", gap: 4, marginTop: 8 }}>
          {!rep.at && <span>{T("Your watchlist is checked after the next update, within about 5 minutes.")}</span>}
          {rep.added && rep.added.length > 0 && <span>{T("Last added ({when}): {names}", { when: stamp(rep.added_at || rep.at), names: rep.added.join(", ") })}</span>}
          {rep.uncovered && rep.uncovered.length > 0 && <span>{T("Not covered by MarketNavi yet, so not added: {names}", { names: rep.uncovered.join(", ") })}</span>}
          {rep.full > 0 && <span className="note bad">{rep.full === 1 ? T("1 asset didn't fit: your plan's watchlist is full.") : T("{n} assets didn't fit: your plan's watchlist is full.", { n: rep.full })}</span>}
        </div>
      )}
    </section>
  );
}
