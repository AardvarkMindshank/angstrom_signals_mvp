// 🧭 George's view on the member's own idea, at the side of the Flotilla ticket (docs/design/whole_trade.md, agreed 29 Dec 2026):
// the same six questions and score as on his own page. It judges the asset and direction, never the prices set, and never blocks,
// sizes or changes anything. When it can't be read (or isn't open to this member) the ticket's own background readings show instead.
import React, { useEffect } from "react";
import "./george.css";
import { T } from "../../lib/i18n.js";
import { CaseView, Pop, useCall, usePop } from "./georgeCase.jsx";
import { Links } from "./GeorgePosition.jsx";
import { QS } from "./georgeCase.jsx";

export default function GeorgeView({ assetKey, name, symbol, side, style, onCase, fallback }) {
  const [d, again] = useCall(`/george/case?key=${encodeURIComponent(assetKey)}&side=${side}&style=${style}&trade=breakout`, true), [I] = useCall("/george/ideas", true), [pop] = usePop(), c = d && d.case;
  useEffect(() => { if (onCase) onCase(c && c.score != null ? { score: c.score, answers: Object.fromEntries(Object.entries(c.questions).map(([q, r]) => [q, r.answer])), side, style } : null); }, [d]);
  if (d && (d.error || !c)) return fallback;
  const against = c ? QS().filter(([q]) => c.questions[q] && c.questions[q].answer === "A").map((q) => q[2]).join(", ") : "", kind = c && c.kind;
  const listed = I && I.markets ? ([I.markets.equity, I.markets.crypto].flatMap((b) => b.ideas).find((x) => x.key === assetKey && x.case && x.case.score >= I.min_score) || {}).style : null;
  const gap = side === "short" || !["equity", "crypto"].includes(kind) ? T("George doesn't look for these yet.") : T("It didn't pass his breakout funnels at the last close.");
  return (
    <div className="grp ge gv"><div className="lbl">{T("George's view")}</div>
      {!c ? <p className="ge-wait" role="status">{T("George is reading the signals…")}</p> : <>
        <CaseView h={{ id: "own" + assetKey + side + style, name, side, key: assetKey }} d={d} pop={pop} again={again} />
        <p className="gv-say">{c.score == null ? T("Too little is known to judge it. Your call.") : listed && side === "long" ? <><b>{(listed === style ? T("It is on George's list.") : listed === "long" ? T("It is on George's list as a long-term trade.") : T("It is on George's list as a swing trade."))}</b> {T("Your call.")}</> : c.score >= 20 ? <><b>{T("The signals are for it, but it isn't on George's list.")}</b> {gap} {T("Your call.")}</> : <><b>{T("George wouldn't put this forward.")}</b> {against ? T("Against: {list}.", { list: against }) : ""} {T("Your call.")}</>}</p>
        <p className="ge-note gv-why">{side === "short" ? T("This judges {name} falling, not the prices you set. Shown, not tested.", { name }) : T("This judges {name} rising, not the prices you set. Shown, not tested.", { name })}</p>
        <div className="gv-foot"><Links h={{ key: assetKey, name, symbol }} name={name} /></div></>}
      {pop.pop && <Pop key={pop.pop.h.id + (pop.pop.pin ? "" : pop.pop.q)} pop={pop.pop} setPop={pop.setPop} stay={pop.stay} leave={pop.leave} />}
    </div>);
}
