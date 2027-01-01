import React, { useEffect, useRef, useState } from "react";
import { supabase } from "../lib/supabase.js";
import { T } from "../lib/i18n.js";
import { dayOf } from "../lib/format.js";
import Copyright from "./Copyright.jsx";
import { whyFailed } from "../lib/service.js";
import Failed from "./Failed.jsx";

// 🔐 Two-step sign-in (6 Dec 2026, Angus: optional in Settings, enforced for trading keys). A six-digit code from an
// authenticator app (Supabase Auth's TOTP: free, no SMS). After the password or Google, the app asks for the code;
// in Settings → Account it is turned on with a QR code and off with a code. Trading with a write key needs a sign-in
// that passed this step: the data service checks the sign-in itself (service/app.py, two_step).

// The account's own verified authenticators.
export async function authenticators() {
  const { data, error } = await supabase.auth.mfa.listFactors();
  if (error) throw error;
  return (data && data.totp ? data.totp : []).filter((f) => f.status === "verified");
}

// Whether this sign-in still has to give a code: the account has two-step on, and this sign-in hasn't passed it.
export async function codeNeeded() {
  try {
    const { data } = await supabase.auth.mfa.getAuthenticatorAssuranceLevel();
    return !!data && data.nextLevel === "aal2" && data.currentLevel !== "aal2";
  } catch (e) { return false; }
}

// This sign-in passed two-step (or there is none on the account: then false).
export async function stepPassed() {
  try {
    const { data } = await supabase.auth.mfa.getAuthenticatorAssuranceLevel();
    return !!data && data.currentLevel === "aal2";
  } catch (e) { return false; }
}

const clean = (v) => String(v || "").replace(/\D/g, "").slice(0, 6);

function CodeBox({ value, onChange, autoFocus }) {
  return <input className="tscode" type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]*" maxLength={6}
    value={value} onChange={(e) => onChange(clean(e.target.value))} autoFocus={autoFocus} aria-label={T("Six-digit code")} placeholder="000000" />;
}

async function verify(factorId, code) {
  const { error } = await supabase.auth.mfa.challengeAndVerify({ factorId, code });
  return !error;
}

// After the password or Google: the code from the authenticator app.
export function TwoStepSignIn({ onDone }) {
  const [list, setList] = useState(null);
  const [pick, setPick] = useState(null);
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { authenticators().then((l) => { setList(l); setPick(l[0] ? l[0].id : null); }).catch(() => setList([])); }, []);
  const go = async (e) => {
    e && e.preventDefault();
    if (code.length !== 6 || !pick) return;
    setBusy(true); setErr("");
    const ok = await verify(pick, code);
    setBusy(false);
    if (ok) onDone(); else { setErr(T("That code didn't match. Codes change every 30 seconds: use the one showing now.")); setCode(""); }
  };
  useEffect(() => { if (code.length === 6) go(); }, [code]);
  return (
    <div className="signin">
      <div className="card signbox">
        <img className="logo-full day" src={import.meta.env.BASE_URL + "brand/full-light.png?v=b2"} alt="MarketNavi" width="1003" height="800" />
        <img className="logo-full night" src={import.meta.env.BASE_URL + "brand/full-dark.png?v=b2"} alt="MarketNavi" width="1003" height="800" />
        <h2 className="signh">{T("Two-step sign-in")}</h2>
        <p className="sub">{T("Enter the six-digit code from your authenticator app.")}</p>
        <form className="form" onSubmit={go}>
          {list && list.length > 1 && (
            <label>{T("Authenticator")}
              <select value={pick || ""} onChange={(e) => setPick(e.target.value)}>
                {list.map((f) => <option key={f.id} value={f.id}>{f.friendly_name || T("Authenticator app")}</option>)}
              </select>
            </label>
          )}
          <CodeBox value={code} onChange={setCode} autoFocus />
          {err && <div className="note bad">{err}</div>}
          <button type="submit" className="primary" disabled={busy || code.length !== 6}>{T("Continue")}</button>
        </form>
        <p className="sub tsfoot">{T("Lost your phone? Use a spare authenticator if you added one, or email support@marketnavi.ai to reset two-step.")}</p>
        <button type="button" className="linkish back" onClick={() => supabase.auth.signOut()}>{T("Log out")}</button>
      </div>
      <Copyright />
    </div>
  );
}

// Settings → Account: turn two-step on (scan, then a code), add a spare, turn it off (a code).
export function TwoStepSettings({ flash }) {
  const [list, setList] = useState(null);
  const [setup, setSetup] = useState(null);           // {id, qr, secret} while adding one
  const [code, setCode] = useState("");
  const [off, setOff] = useState(null);               // the authenticator being removed
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(null);
  const [bad, setBad] = useState(null);             // never "Off" because it couldn't be read
  const load = () => authenticators().then((l) => { setList(l); setBad(null); }).catch(async (e) => setBad(await whyFailed(e)));
  useEffect(() => { load(); return () => { if (pending.current) supabase.auth.mfa.unenroll({ factorId: pending.current }).catch(() => {}); }; }, []);
  const start = async () => {
    setErr(""); setBusy(true);
    // a half-finished one from before is cleared first (Supabase allows only a few unverified at a time)
    try {
      const { data } = await supabase.auth.mfa.listFactors();
      for (const f of (data && data.all) || []) if (f.status !== "verified") await supabase.auth.mfa.unenroll({ factorId: f.id });
    } catch (e) { /* carry on */ }
    const name = `${T("Authenticator app")} · ${new Date().toISOString().slice(0, 16).replace("T", " ")}`;
    const { data, error } = await supabase.auth.mfa.enroll({ factorType: "totp", friendlyName: name });
    setBusy(false);
    if (error || !data) { setErr(T("Two-step couldn't be started just now. Please try again.")); return; }
    pending.current = data.id;
    setSetup({ id: data.id, qr: data.totp.qr_code, secret: data.totp.secret }); setCode("");
  };
  const cancel = async () => {
    if (setup) await supabase.auth.mfa.unenroll({ factorId: setup.id }).catch(() => {});
    pending.current = null; setSetup(null); setCode(""); setErr("");
  };
  const confirm = async (e) => {
    e && e.preventDefault();
    if (code.length !== 6 || !setup) return;
    setBusy(true); setErr("");
    const ok = await verify(setup.id, code);
    setBusy(false);
    if (!ok) { setErr(T("That code didn't match. Codes change every 30 seconds: use the one showing now.")); setCode(""); return; }
    pending.current = null; setSetup(null); setCode(""); flash(true); load();
  };
  const remove = async (e) => {
    e && e.preventDefault();
    if (code.length !== 6 || !off) return;
    setBusy(true); setErr("");
    // the code proves it is you (it lifts this sign-in to two-step), then the authenticator is removed
    const ok = await verify(off.id, code);
    if (!ok) { setBusy(false); setErr(T("That code didn't match. Codes change every 30 seconds: use the one showing now.")); setCode(""); return; }
    const { error } = await supabase.auth.mfa.unenroll({ factorId: off.id });
    setBusy(false);
    if (error) { setErr(T("That didn't work just now. Please try again.")); return; }
    await supabase.auth.refreshSession().catch(() => {});
    setOff(null); setCode(""); flash(true); load();
  };
  useEffect(() => { if (code.length === 6) (setup ? confirm : off ? remove : () => {})(); }, [code]);
  const on = list && list.length > 0;
  return (
    <div className="tsset">
      <div className="srow2 wide">
        <div className="stext">
          <div className="stitle">{T("Two-step sign-in")} {list && <span className={"tsstate" + (on ? " on" : "")}>{on ? T("On") : T("Off")}</span>}</div>
          <div className="shelp">{T("After your password or Google, MarketNavi asks for a six-digit code from an authenticator app on your phone (Google Authenticator, Authy, 1Password, Microsoft Authenticator). It is needed before you can connect a trading key.")}</div>
        </div>
        <div className="sctl">
          {list && !setup && !off && <button type="button" className={on ? "ghost" : "primary"} onClick={start} disabled={busy}>{on ? T("Add a spare authenticator") : T("Turn on")}</button>}
        </div>
      </div>
      {bad && !list && <Failed what={T("Your two-step sign-in couldn't be read.")} why={bad} again={load} />}
      {on && !setup && (
        <ul className="tslist">
          {list.map((f) => (
            <li key={f.id}>
              <span>🔐 {f.friendly_name || T("Authenticator app")}</span>
              <span className="m">{T("Added {d}", { d: dayOf(f.created_at) })}</span>
              {!off && <button type="button" className="linkish" onClick={() => { setOff(f); setCode(""); setErr(""); }}>{list.length > 1 ? T("Remove") : T("Turn off")}</button>}
            </li>
          ))}
        </ul>
      )}
      {setup && (
        <form className="tsbox" onSubmit={confirm}>
          <ol>
            <li>{T("Open your authenticator app and add an account by scanning this code.")}</li>
          </ol>
          <img className="tsqr" src={setup.qr} alt={T("QR code for your authenticator app")} width="180" height="180" />
          <p className="m">{T("Can't scan it? Type this key into the app instead:")} <code className="tskey">{setup.secret}</code></p>
          <ol start={2}><li>{T("Enter the six-digit code the app shows for MarketNavi.")}</li></ol>
          <CodeBox value={code} onChange={setCode} autoFocus />
          {err && <div className="note bad">{err}</div>}
          <div className="tsbtns">
            <button type="submit" className="primary" disabled={busy || code.length !== 6}>{T("Turn on two-step")}</button>
            <button type="button" className="ghost" onClick={cancel}>{T("Cancel")}</button>
          </div>
        </form>
      )}
      {off && (
        <form className="tsbox" onSubmit={remove}>
          <p>{list.length > 1 ? T("To remove {name}, enter its current code.", { name: off.friendly_name || T("Authenticator app") })
            : T("To turn two-step off, enter the current code from your authenticator app. Trading keys can't be used without it.")}</p>
          <CodeBox value={code} onChange={setCode} autoFocus />
          {err && <div className="note bad">{err}</div>}
          <div className="tsbtns">
            <button type="submit" className="primary" disabled={busy || code.length !== 6}>{list.length > 1 ? T("Remove") : T("Turn off")}</button>
            <button type="button" className="ghost" onClick={() => { setOff(null); setCode(""); setErr(""); }}>{T("Cancel")}</button>
          </div>
        </form>
      )}
    </div>
  );
}
