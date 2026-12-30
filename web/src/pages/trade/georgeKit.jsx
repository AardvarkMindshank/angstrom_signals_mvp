// 🧭 The parts George's page is built from: sections that fold, the strength bars, the "why" box, the dialogs and the words of each
// reason (docs/design/whole_trade.md, G; the drawing in docs/design/drafts/george_positions).
import React, { useEffect, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import Mic from "../../components/Mic.jsx";
import { T } from "../../lib/i18n.js";
import { dayMonth, moment } from "../../lib/format.js";
import { currentSettings, saveSettings } from "../../lib/account.js";
import { Answer, BAND, BANDS, QS, V, exact, sg, stageWord, usd } from "./georgeCase.jsx";
export { exact, sg, usd };

export const STYLE_COLOR = { long: "var(--t-teal)", swing: "var(--t-blue)", hold: "var(--t-gold)", none: "var(--ang-muted)", cash: "var(--t-slate)" };
export const ACT = (side) => ({ close: [T("Close"), "x", "var(--bad)"], part: [T("Part close"), "minus", "var(--warn)"], raise: [side === "short" ? T("Lower the safety exit") : T("Raise the safety exit"), "shield", "var(--t-blue)"], hold: [T("Hold"), "check", "var(--good)"] });
export const units = (v) => (v == null ? "–" : Number(v).toLocaleString("en-US", { maximumFractionDigits: v >= 1000 ? 0 : v >= 10 ? 2 : v >= 0.1 ? 3 : 6 }));
// h: its holding; a price in pence, yen or an exchange rate carries no dollar sign
export const price = (v, h) => (v == null ? "–" : (h && h.dollars === false ? "" : "$") + Number(v).toLocaleString("en-US", v >= 1000 ? { maximumFractionDigits: 0 } : v >= 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumSignificantDigits: 4 }));
export const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (c ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (c / 4)))).toString(16)));

// A section that folds to what matters; open or shut is remembered. First visit: only the first is open
export function Fold({ name, icon, title, note, summary, first, force, children }) {
  const saved = (currentSettings().george_open || {})[name], [open, setOpen] = useState(saved === undefined ? !!first : !!saved);
  const put = (v) => { setOpen(v); saveSettings({ george_open: { ...(currentSettings().george_open || {}), [name]: v } }).catch(() => {}); };
  useEffect(() => { if (force && !open) put(true); }, [force]);                       // something tapped in the folded summary opens the section on it
  return <section className={"ge-fold" + (open ? "" : " shut")}><button type="button" className="ge-fh" aria-expanded={open} onClick={() => put(!open)}><Icon n={icon} size={18} /><h2>{title}</h2><span className="ge-note">{note}</span><span className="ge-tog"><span>{open ? T("Close") : T("Open")}</span><Icon n={open ? "chevron-up" : "chevron-down"} size={18} tone={false} /></span></button>{open ? children : summary}</section>;
}

export function Gauge({ now, was, small }) {
  const c = now >= 20 ? "var(--good)" : now <= -20 ? "var(--bad)" : "var(--warn)";
  return <span className={"gk-gauge" + (small ? " sm" : "")} role="img" aria-label={T("{n} out of 100", { n: sg(now) }) + (was == null ? "" : " " + T("({n} when you bought)", { n: sg(was) }))}><i className="z" /><i className="fill" style={{ "--c": c, left: Math.min(50, 50 + now / 2) + "%", width: Math.abs(now) / 2 + "%" }} />{was != null && <i className="was" style={{ left: 50 + was / 2 + "%" }} />}<i className="now" style={{ "--c": c, left: 50 + now / 2 + "%" }} /></span>;
}
// The case, question by question; one opens to its picture and votes
export function CaseTable({ h, d, was, title, idea }) {
  const [open, setOpen] = useState(null), c = d.case, v = V();
  return (
    <div className="gk-case"><div className="gk-sh"><h4>{title}</h4><span className="ge-note">{T("{k} of {n} questions answered", { k: c.known, n: c.asked })}</span></div>
      {c.score == null ? <p>{T("Not enough known to score")}</p> : <><div className="gk-big"><b style={{ "--c": BAND[c.band] }}>{sg(c.score)}</b><span>{BANDS()[c.band]}{was != null && <small>{T("It was {n} when you bought", { n: sg(was) })}</small>}</span></div>
        <Gauge now={c.score} was={was} /><div className="gk-ends"><span>{T("−100 against")}</span><span>0</span><span>{T("+100 for")}</span></div></>}
      <p className="ge-note gk-one">{idea ? T("How strongly our signals agree with this trade. It is not the chance of making money, and it doesn't set the size.") : T("How strongly our signals agree with this trade. It is not the chance of making money, and it never closes a trade by itself.")}</p>
      <div className="gk-q head"><span>{T("Question")}</span><span>{was != null ? <><i className="gk-tick" />{T("when bought")}</> : T("Strength")}</span><span>{T("Now")}</span></div>
      {QS().map(([q, icon, name, asks]) => { const r = c.questions[q], on = open === q; if (!r) return <div key={q} className="gk-q off"><Icon n={icon} size={17} tone={false} /><span className="gk-qn"><b>{name}</b><small>{T("Not asked for this asset")}</small></span></div>;
        return <React.Fragment key={q}><button type="button" className="gk-q" aria-expanded={on} onClick={() => setOpen(on ? null : q)}><Icon n={icon} size={17} tone={false} /><span className="gk-qn"><b>{name}</b><small>{asks}</small></span>{r.answer === "U" ? <span className="gk-gauge sm" /> : <Gauge small now={Math.round(r.strength * 100)} />}<span className={"gk-ans " + v[r.answer][2]}><Icon n={v[r.answer][1]} size={13} tone={false} />{(q === "stage" && stageWord(r.word)) || v[r.answer][0]}</span><Icon n={on ? "chevron-up" : "chevron-down"} size={16} tone={false} /></button>
          {on && <div className="gk-answer"><Answer h={h} d={d} q={q} bare /></div>}</React.Fragment>; })}
    </div>);
}

// A dialog over the page: Escape or the dimmed page closes it, and the keyboard goes back to where it was
export function Modal({ label, wide, busy, onClose, children }) {
  const ref = useRef(null), shut = useRef(onClose); shut.current = busy ? () => {} : onClose;
  useEffect(() => { const was = document.activeElement, card = was && was.closest && was.closest("article,section"); if (ref.current) ref.current.focus({ preventScroll: true }); const k = (e) => { if (e.key === "Escape") shut.current(); if (e.key === "Tab" && ref.current) { const f = [...ref.current.querySelectorAll("button:not(:disabled),a[href],textarea,input")].filter((x) => x.offsetParent); if (!f.length) return; const a = document.activeElement, end = e.shiftKey ? f[0] : f[f.length - 1]; if (a === end || !ref.current.contains(a) || a === ref.current) { e.preventDefault(); (e.shiftKey ? f[f.length - 1] : f[0]).focus(); } } };
    const html = document.documentElement, o = html.style.overflow; html.style.overflow = "hidden"; window.addEventListener("keydown", k); return () => { html.style.overflow = o; window.removeEventListener("keydown", k); setTimeout(() => { if (was && was.isConnected) was.focus({ preventScroll: true }); else if (card && card.isConnected) { card.tabIndex = -1; card.focus({ preventScroll: true }); } }, 60); }; }, []);
  return <div className="tk-dim" onClick={(e) => { if (e.target === e.currentTarget) shut.current(); }}><div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={label} className={"tk-modal gk-modal" + (wide ? " wide" : "")}>{children}</div></div>;
}
// The ticket's own "Why?" box: type it, or say it
export function Why({ id, value, onChange }) {
  return <div className="tk-purpose gk-why"><p className="tk-q" id={id}>{T("Why?")} <span className="m">{T("Type it, or press the microphone and say it.")}</span></p><div className="tk-why"><textarea rows={2} maxLength={1000} aria-labelledby={id} value={value} onChange={(e) => onChange(e.target.value)} /><Mic value={value} onChange={onChange} max={1000} size={20} /></div></div>;
}
export const WHY_NOT = () => ({
  idea: [["too_risky", T("Too risky for me")], ["bad_timing", T("Bad timing")], ["own_enough", T("I own enough like it")], ["no_trust", T("I don't trust the reason")], ["dont_know", T("I don't know it well enough")], ["elsewhere", T("I'd rather use the money elsewhere")]],
  position: [["still_believe", T("I still believe in it")], ["too_soon", T("Too soon")], ["news_passes", T("The news will pass")], ["my_way", T("I'll do it my own way")], ["disagree", T("I don't agree with the rule")], ["tax", T("Tax or platform reasons")]] });
export const reasonWord = (k) => [...WHY_NOT().idea, ...WHY_NOT().position].find((x) => x[0] === k)?.[1] || (k === "other" ? T("Other") : "");
export function Dismiss({ kind, name, onSave, onClose }) {
  const [why, setWhy] = useState(""), [t, setT] = useState(""), [state, setState] = useState(""), rid = useRef(uuid()), say = why || (t.trim() ? "other" : "");
  const go = async () => { setState("busy"); try { await onSave({ request_id: rid.current, reason: say, words: t.trim() }); onClose(); } catch (e) { setState("failed"); } };
  return <Modal label={T("Dismiss {name}", { name })} busy={state === "busy"} onClose={onClose}><h2>{T("Dismiss {name}", { name })}</h2>
    <div className="gk-whys" role="group" aria-label={T("Reason")}>{WHY_NOT()[kind].map(([k, w]) => <button key={k} type="button" aria-pressed={why === k} className={why === k ? "on" : ""} onClick={() => setWhy(why === k ? "" : k)}>{w}</button>)}</div>
    <Why id="gk-why" value={t} onChange={setT} />
    <p className="ge-note">{kind === "idea" ? T("It comes back only if it breaks out again.") : T("It comes back for a new reason, or if the same one happens again or grows. The checks and your safety exit carry on.")}</p>
    {state === "failed" && <p className="ge-warn" role="alert">{T("That couldn't be saved. Please try again.")}</p>}
    <div className="gk-btns"><button type="button" className="ghost bordered" disabled={state === "busy"} onClick={onClose}>{T("Back")}</button><button type="button" className="primary" disabled={!say || state === "busy"} onClick={go}>{T("Dismiss")}</button></div></Modal>;
}

// ---- the words of every reason. x: the position's advice (position_runner.py), n: its name, on: its platform
const rangeWord = (x) => (x.extra.range_word === "week" ? T("weekly") : T("daily"));
export const REASON = (x, h, on) => {
  const f = x.facts, e = x.extra, crypto = (h.key || "").startsWith("Crypto|"), short = h.side === "short", owed = h.leverage > 1 || (h.share != null && Math.abs(h.share - f.share_pct) > 1);
  const size = owed ? T("{name} controls {n}% of your money, counting leverage and every platform.", { name: h.name, n: Math.round(f.share_pct) }) : T("{name} is {n}% of your money.", { name: h.name, n: Math.round(f.share_pct) }), sold = T("We can't see your sales, so check whether you have already sold part.");
  return {
    exit_passed: [T("The price is past your safety exit"), T("It is at {p}, past your safety exit. Check {platform}, then close it.", { p: price(e.price, h), platform: on })],
    report_due: [T("Its earnings report is close"), T("It could move the price from the open on {day}. A safety exit can't protect you from the jump.", { day: dayMonth(e.report_day) })],
    trend_gone: [short ? T("The long fall has ended") : T("The long trend has gone"), h.side === "short" ? T("The week closed at {p}, above its 10-month average of {a}.", { p: price(e.close, h), a: price(e.average, h) }) : T("The week closed at {p}, below its 10-month average of {a}.", { p: price(e.close, h), a: price(e.average, h) })],
    past_trail: [T("It is past where its safety exit belongs"), Math.abs(e.trail - h.entry) < 1e-6 * h.entry ? T("It closed at {p}, back past what you paid.", { p: price(e.close, h) }) : T("It closed at {p}. Three {range} ranges from its best close is {t}.", { p: price(e.close, h), range: rangeWord(x), t: price(e.trail, h) })],
    too_big: [T("It is too much of your money"), `${size} ${T("Your limit is 20%.")}`],
    target: [T("It has made twice its risk"), T("Profit is {n} times what you risked.", { n: (f.profit_r || 0).toFixed(1) }) + (e.one_r_estimated ? " " + T("The risk is estimated: we don't know your first safety exit.") : "") + (f.part_sold === "unknown" ? " " + sold : "")],
    second_target: [T("It has made four times its risk"), T("Your settings sell the rest here.")],
    no_exit: [T("It has no safety exit"), f.parts_without_exit === h.parts ? T("Nothing limits the loss if the price turns.") : T("{n} of its {m} parts have none.", { n: f.parts_without_exit, m: h.parts })],
    first_third: [T("You have taken your first profit"), T("The rest shouldn't become a loss.")],
    trail: [T("Its safety exit can follow the price"), e.at_floor === "entry" ? T("Its safety exit belongs at {p}: what you paid.", { p: price(e.new_exit, h) }) : e.at_floor === "platform" ? T("Its safety exit belongs at {p}: the closest eToro allows.", { p: price(e.new_exit, h) }) : T("Its best close is {b}. The safety exit follows three {range} ranges behind.", { b: price(e.best, h), range: rangeWord(x) })],
    forced_close: [T("A forced close is near"), f.forced_before_exit && !(f.forced_close_ranges <= 2) ? T("{platform} could close it before your safety exit is reached, because it uses borrowed money (our estimate).", { platform: on }) : T("{platform} would close it at about {p}, because it uses borrowed money (our estimate).", { platform: on, p: price(e.forced, h) })],
    exit_unread: [T("We can't see your safety exit"), e.belongs ? T("{platform} doesn't share it. It belongs at about {p}.", { platform: on, p: price(e.belongs, h) }) : T("{platform} doesn't share it.", { platform: on })],
    trail_passed: [T("It is past where its safety exit belongs"), Math.abs(e.trail - h.entry) < 1e-6 * h.entry ? T("It closed back past what you paid before George was watching.") : T("Three {range} ranges from its best close is {t}. It passed that before George was watching.", { range: rangeWord(x), t: price(e.trail, h) })],
    breakout_failed: [T("The breakout has failed"), T("It closed more than one usual day's range back past the {p} level it broke.", { p: price(e.level, h) })],
    chart_turned: [T("The chart has turned"), T("Its short-term structure and its trend are both against you.")],
    not_working: [T("It isn't working yet"), crypto ? T("After {n} days, the profit is still less than what you risked.", { n: f.days_held }) : T("After {n} trading days, the profit is still less than what you risked.", { n: f.days_held })],
    tired: [T("The move looks tired"), T("Momentum is fading after the first profit was taken.")],
    rates_gone: [T("Interest rates no longer help"), T("The rate gap is now against this trade.")],
    shape_against: [T("A chart shape points against you"), T("It was confirmed in the last few candles.")],
    report_maybe: [T("An earnings report may be due"), T("The date isn't confirmed.")],
    reason_against: [T("The news or the facts are against it"), T("Tap the Reason icon to see them.")],
    crowd_against: [T("The crowd is already on your side"), T("Fewer are left to join.")],
    context_against: [T("Its market is against it"), T("Tap the Context icon to see it.")],
    case_weaker: [T("The case has weakened"), T("It was {a} when you bought and is {b} now.", { a: sg((f.score_drop || 0) + (x.score ?? 0)), b: sg(x.score ?? 0) })],
    nearly_big: [T("It is a little over your size limit"), `${size} ${T("Your limit is 20%; George suggests selling from 22%.")}`],
    too_big_elsewhere: [T("It is too much of your money"), `${size} ${T("George suggests selling from the larger holding.")}`],
  };
};
export const CHECK = () => ({ exit_passed: T("Safety exit passed"), report_due: T("Report due"), trend_gone: T("Long trend gone"), past_trail: T("Past its trail"), too_big: T("Over the size limit"), target: T("Target reached"), second_target: T("Four times the risk"), no_exit: T("No safety exit set"), first_third: T("First third sold"), trail: T("Trail") });
const UNKNOWN = () => ({ "The price you paid doesn't match our prices for that day": T("The price you paid doesn't match our prices for that day"), "Our prices don't go back to when you bought": T("Our prices don't go back to when you bought"), "This platform doesn't give us safety exits": T("This platform doesn't give us safety exits"),
  "Starts once the first third is sold": T("Starts once the first third is sold"), "Decided at the next close": T("Decided at the next close"), "No safety exit to move": T("No safety exit to move"), "The risk taken isn't known": T("The risk taken isn't known"), "Its value isn't known": T("Its value isn't known"), "Not enough weekly prices": T("Not enough weekly prices"), "No report date": T("No report date") });
export function checkInfo(k, r, x, h) {
  if (k === "past_trail" && x.warnings.includes("trail_passed")) return T("Passed before George was watching");                                                  // the small line under a check that isn't the reason
  const f = x.facts, e = x.extra;
  if (r.state === "unknown") return UNKNOWN()[r.why] || T("Can't check just now");
  return { exit_passed: e.exit ? T("Your safety exit is at {p}", { p: price(e.exit, h) }) : T("No"), no_exit: e.exit ? T("Your safety exit is at {p}", { p: price(e.exit, h) }) : T("No"), too_big: f.share_pct != null ? (h.leverage > 1 ? T("{n}% of your money, counting leverage", { n: Math.round(f.share_pct) }) : T("{n}% of your money", { n: f.share_pct < 1 ? "<1" : Math.round(f.share_pct) })) : T("No"),
    target: f.part_sold === "yes" ? T("Done: a first part is sold") : f.profit_r != null ? T("Profit is {n} times the risk", { n: f.profit_r.toFixed(1) }) : T("No"), second_target: f.takes_profit === false || f.trails !== false ? T("Not used: see George's settings") : f.profit_r != null ? T("Profit is {n} times the risk", { n: f.profit_r.toFixed(1) }) : T("No"), first_third: f.part_sold === "yes" ? T("Done") : f.part_sold === "unknown" ? T("We can't see your sales") : T("Not sold yet"), trail: f.trails === false ? T("Not used: see George's settings") : T("Already up to date"), trend_gone: e.average ? T("The average is at {p}", { p: price(e.average, h) }) : T("No") }[k] || T("No");
}
export const whenDone = (x) => (x.done_at ? T("Done, seen {when}", { when: moment(x.done_at) }) : T("Planned {when}", { when: moment(x.created_at) }));
