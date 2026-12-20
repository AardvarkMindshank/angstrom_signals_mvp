import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { T, lang } from "../../lib/i18n.js";
import { price as fmtPrice } from "../../lib/format.js";
import Mic from "../../components/Mic.jsx";
import { savePlan, dropPlan, OUT_STEPS, planMath } from "../../lib/plans.js";
import { readingsOn, dayIn } from "../../lib/journal.js";

// 🎯 A trade's purpose (29 Nov 2026, approved mock-up C "What's it for?"): the six kinds, their icons (the mock-up's
// line drawings, Lucide's style) and the sheet that sets the purpose and plan.
const PATH = {
  trend: "M22 7 13.5 15.5 8.5 10.5 2 17M16 7h6v6", dip: "M2 6l7 9 4-4 9 7M17 18h5v-5", swing: "M2 12c2.5-5 5-5 7.5 0s5 5 7.5 0 3.5-4 5-2",
  hold: "M12 22V8M5 12H2a10 10 0 0 0 20 0h-3M12 2a3 3 0 1 0 0 6 3 3 0 1 0 0-6",
  hedge: "M20 13c0 5-3.5 7.5-7.7 9a1 1 0 0 1-.6 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.2-2.7a1.2 1.2 0 0 1 1.6 0C14.5 3.8 17 5 19 5a1 1 0 0 1 1 1z",
  punt: "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8 8h.01M16 16h.01M12 12h.01", none: "M12 5v14M5 12h14",
};
export const KINDS = ["trend", "dip", "swing", "hold", "hedge", "punt"];
// [short name on the tiles, full name in tables and reviews]
export const PURPOSE = () => ({ trend: [T("Trend"), T("Follow a trend")], dip: [T("Dip"), T("Buy a dip")], swing: [T("Swing"), T("Short swing")],
  hold: [T("Long hold"), T("Long-term hold")], hedge: [T("Hedge"), T("Hedge")], punt: [T("Punt"), T("A punt")] });
export function PurposeIcon({ kind, size = 16, stroke = 2, colour = "currentColor" }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={colour} strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATH[kind] || PATH.none} /></svg>;
}

const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
export const outLabel = (d) => (d == null ? T("No limit") : d === 1 ? T("1 day") : d % 30 === 0 && d >= 30 ? (d === 30 ? T("1 month") : T("{n} months", { n: d / 30 }))
  : d % 7 === 0 ? (d === 7 ? T("1 week") : T("{n} weeks", { n: d / 7 })) : T("{n} days", { n: d }));
const REGIME = () => ({ trending_up: [T("Trending up"), "up"], trending_down: [T("Trending down"), "down"], trending_mixed: [T("Trending, mixed"), "mixed"],
  ranging: [T("Ranging"), "side"], transitional: [T("Transitional"), "side"] });

// Why a save failed, in plain words: the plans table not installed yet is told apart from a passing problem.
const why = (e) => (e && (e.code === "PGRST205" || e.code === "42P01" || /trade_plans/.test(e.message || ""))
  ? T("Plans can't be saved until the database update for them is installed.") : T("Could not save. Please try again."));

// The sheet: what it's for, your plan (take-profit and stop around the entry), out by, how sure, and why (typed or
// said). Later closes it; Save keeps it. A plan already set opens with its choices, and can be removed.
export function PlanSheet({ trade, plan, zone, where, onClose, onSaved }) {
  const short = trade.direction === "short";
  const hasEntry = Number(trade.entry_price) > 0;        // some platforms send no entry price for an open position
  const [p, setP] = useState(() => ({ kind: plan ? plan.kind : "", take_profit: plan && plan.take_profit ? String(plan.take_profit) : "", stop: plan && plan.stop ? String(plan.stop) : "",
    out_days: plan ? plan.out_days : 14, sure: plan ? plan.sure || 0 : 0, why: plan ? plan.why || "" : "" }));
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [mk, setMk] = useState(null);
  useEffect(() => {
    const k = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", k);
    const day = dayIn(trade.opened_at, zone);
    if (trade.asset_key && day) readingsOn(day, [trade.asset_key]).then((r) => setMk(r[trade.asset_key] || null)).catch(() => {});
    return () => document.removeEventListener("keydown", k);
  }, []);
  const set = (k, v) => { setP((x) => ({ ...x, [k]: v })); setMsg(""); };
  const m = planMath(trade.entry_price, p.take_profit, p.stop, short);
  const step = Math.max(0, OUT_STEPS.indexOf(p.out_days ?? null));
  const save = async () => {
    if (!p.kind) { setMsg(T("Choose what it's for first.")); return; }
    if (m.toTarget != null && m.toTarget <= 0) { setMsg(short ? T("For a short, the take-profit sits below the entry.") : T("The take-profit sits above the entry.")); return; }
    if (m.toStop != null && m.toStop >= 0) { setMsg(short ? T("For a short, the safety exit sits above the entry.") : T("The safety exit sits below the entry.")); return; }
    setBusy(true);
    try { onSaved(await savePlan(trade, p)); } catch (e) { setMsg(why(e)); setBusy(false); }
  };
  const remove = async () => { setBusy(true); try { await dropPlan(trade); onSaved(null); } catch (e) { setMsg(why(e)); setBusy(false); } };
  const when = (() => { try { return new Intl.DateTimeFormat(loc(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: zone }).format(new Date(trade.opened_at)); } catch (e) { return ""; } })();
  const [mkWord, mkWay] = mk ? (REGIME()[mk.regime] || [mk.trend > 0 ? T("Trending up") : mk.trend < 0 ? T("Trending down") : T("Ranging"), mk.trend > 0 ? "up" : mk.trend < 0 ? "down" : "side"]) : [];
  const SURE = [T("A guess"), T("Not very"), T("Fairly"), T("Quite"), T("Very")];
  const bar = (n) => (p.sure >= n ? "on" : "");
  return createPortal(
    <div className="psback" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="psheet" role="dialog" aria-modal="true" aria-label={T("What's it for?")}>
        <div className="pshead">
          <div className="pstop"><span>{[T("New position"), when, where].filter(Boolean).join(" · ")}</span>
            <button type="button" className="psx" onClick={onClose} aria-label={T("Close")} title={T("Close")}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M18 6 6 18" /><path d="m6 6 12 12" /></svg></button></div>
          <div className="psrow">
            <div><div className="psname">{trade.symbol || trade.name}</div><div className="psat">{hasEntry ? (short ? T("Short at {price}", { price: fmtPrice(trade.entry_price) }) : T("Long at {price}", { price: fmtPrice(trade.entry_price) })) : (short ? T("Short") : T("Long"))}</div></div>
            {mk && <div className={"psmk " + mkWay} title={T("MarketNavi's reading of the asset the day you opened it")}><PurposeIcon kind={mkWay === "up" ? "trend" : mkWay === "down" || mkWay === "mixed" ? "dip" : "swing"} size={18} stroke={2.5} /><span>{mkWord}</span></div>}
          </div>
        </div>
        <div className="psbody">
          <section>
            <h2>{T("What's it for?")}</h2>
            <div className="pskinds">
              {KINDS.map((k) => (
                <button key={k} type="button" aria-pressed={p.kind === k} className={p.kind === k ? "on" : ""} onClick={() => set("kind", k)} title={PURPOSE()[k][1]}>
                  <PurposeIcon kind={k} size={28} stroke={1.8} />{PURPOSE()[k][0]}
                </button>
              ))}
            </div>
          </section>
          <section>
            <h3>{T("Your plan")}</h3>
            <div className="psplan">
              <div className="psscale" aria-hidden="true"><span className="pst" /><span className="psg" /><span className="psr" /><span className="psdot" /></div>
              <div className="psfields">
                <label className="good">{T("Take profit")}<input type="text" inputMode="decimal" value={p.take_profit} onChange={(e) => set("take_profit", e.target.value)} placeholder={T("optional")} /></label>
                <span className="psbought"><span>{short ? T("Sold") : T("Bought")}</span><b>{hasEntry ? fmtPrice(trade.entry_price) : "—"}</b></span>
                <label className="bad">{T("Safety exit")}<input type="text" inputMode="decimal" value={p.stop} onChange={(e) => set("stop", e.target.value)} placeholder={T("optional")} /></label>
              </div>
            </div>
            <div className="psmath">
              <span>{m.toTarget != null ? <><b className="good">{(m.toTarget >= 0 ? "+" : "") + m.toTarget.toFixed(1)}%</b> {T("to target")}</> : ""}</span>
              <span>{m.rr != null ? <>{T("Reward to risk")} <b>{T("{n} to 1", { n: m.rr.toFixed(1) })}</b></> : ""}</span>
              <span>{m.toStop != null ? <><b className="bad">{m.toStop.toFixed(1)}%</b> {T("to safety exit")}</> : ""}</span>
            </div>
          </section>
          <section>
            <h3>{T("Out by")} <span className="psout">{outLabel(p.out_days ?? null)}</span></h3>
            <input type="range" className="psrange" min="0" max={OUT_STEPS.length - 1} step="1" value={step} onChange={(e) => set("out_days", OUT_STEPS[Number(e.target.value)])}
              aria-label={T("Out by")} aria-valuetext={outLabel(p.out_days ?? null)} style={{ "--p": `${(step / (OUT_STEPS.length - 1)) * 100}%` }} />
            <div className="psticks">{[[1, T("1 day")], [14, T("2 weeks")], [90, T("3 months")], [null, T("No limit")]].map(([d, l]) => {
              const at = (OUT_STEPS.indexOf(d) / (OUT_STEPS.length - 1)) * 100;
              return <span key={l} style={{ left: `${at}%`, transform: at === 0 ? "none" : at === 100 ? "translateX(-100%)" : "translateX(-50%)" }}>{l}</span>;
            })}</div>
          </section>
          <section className="pssure">
            <h3>{T("How sure?")}</h3>
            <div className="psbars" role="group" aria-label={T("How sure: {n} of 5", { n: p.sure || 0 })}>
              {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" className={bar(n)} style={{ height: 7 + n * 5 }} onClick={() => set("sure", p.sure === n ? 0 : n)} aria-label={SURE[n - 1]} title={SURE[n - 1]} />)}
            </div>
            <span className="m">{p.sure ? SURE[p.sure - 1] : ""}</span>
            <Mic value={p.why} onChange={(v) => set("why", v)} max={1000} size={20} big />
          </section>
          <label className="pswhy">{T("Why? Type it, or press the microphone and say it.")}
            <textarea rows={2} maxLength={1000} value={p.why} onChange={(e) => set("why", e.target.value)} /></label>
          {msg && <p className="m psmsg" role="alert">{msg}</p>}
          <div className="psbtns">
            {plan ? <button type="button" className="ghost" disabled={busy} onClick={remove}>{T("Remove")}</button> : <button type="button" className="ghost" onClick={onClose}>{T("Later")}</button>}
            <button type="button" className="primary" disabled={busy} onClick={save}>{T("Save")}</button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
