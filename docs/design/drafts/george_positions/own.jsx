// Flotilla: your own idea. The ticket is the app's own TradeTicket, unchanged; only the side panel's old "Background"
// readings give way to George's view, in Autopilot's format (Angus, 29 Dec 01:22). Microsoft and its answers are invented.
import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import TradeTicket from "../src/pages/trade/TradeTicket.jsx";
import Icon from "../src/components/Icon.jsx";
import { QS, RISK0, TOTAL } from "./data.js";
const X = { id: "msft", own: true, name: "Microsoft", at: "eToro", kind: "equity", px: 505, day: 0.015, week: 0.034, trend: 0.03, seed: 17, stage: "Pausing", extra: { stage: "RSI 51, so it isn't stretched", money: "Volume today: 0.8 times usual" } };
const VOTES = { swing: { trend: "AFMAMF", stage: "FMFMA", money: "AAMAM", crowd: null, reason: "FMFFMMM", around: "FM" }, long: { trend: "FFFFMF", stage: "FMFMA", money: "FAMAF", crowd: null, reason: "FMFFMMM", around: "FF" } };
export const OWN = X;
const flip = (v) => v && [...v].map((c) => (c === "F" ? "A" : c === "A" ? "F" : c)).join("");
export default function Own({ pop, kit }) {
  const { say, strong, score, band, Case, Links } = kit, box = useRef(null), [at, setAt] = useState({}), [pick, setPick] = useState({ side: "long", style: "swing" });
  useEffect(() => {
    const el = box.current, look = () => {
      const on = [...el.querySelectorAll('.tk-row [aria-checked="true"], .tk-row [aria-pressed="true"], .tk-row .on')].map((b) => b.textContent.trim());
      const n = { side: on.includes("Short") ? "short" : "long", style: on.includes("Long-term") ? "long" : "swing" }; setPick((p) => (p.side === n.side && p.style === n.style ? p : n));
      const put = (k, host, after) => { if (!host) return null; let d = host.querySelector(":scope > .o-slot"); if (!d) { d = document.createElement("div"); d.className = "o-slot " + k; host.insertBefore(d, after || null); } return d; };
      const ins = el.querySelector("aside.ins"), desk = put("desk", ins, ins && ins.querySelector(":scope > .tk-deskchecks")?.nextSibling), phone = put("phone", el.querySelector(".tk-phonechecks"));
      setAt((a) => (a.desk === desk && a.phone === phone ? a : { desk, phone }));
    };
    look(); const mo = new MutationObserver(look); mo.observe(el, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "aria-checked", "aria-pressed"] });
    const go = (e) => { const a = e.target.closest && e.target.closest('a[href^="#"]'); if (a) { e.preventDefault(); window.dispatchEvent(new CustomEvent("asset", { detail: a.getAttribute("href").startsWith("#asset") ? "Microsoft's own page" : "Settings" })); } }; el.addEventListener("click", go);
    return () => { mo.disconnect(); el.removeEventListener("click", go); };
  }, []);
  const make = (vs) => ({ ...X, ans: Object.fromEntries(Object.entries(vs).map(([q, v]) => [q, v && [null, say(q, v), v, "", q === "stage" ? X.stage : "", X.extra[q]]])), sc: Object.fromEntries(Object.entries(vs).filter(([, v]) => v).map(([q, v]) => [q, [null, strong(q, v)]])) });
  const base = VOTES[pick.style], short = pick.side === "short", x = short ? { ...make(Object.fromEntries(Object.entries(base).map(([q, v]) => [q, flip(v)]))), raw: make(base) } : make(base);
  const s = score(x, 1), names = (k) => QS.filter((q) => x.ans[q.id] && x.ans[q.id][1] === k).map((q) => q.name).join(", "), A = names("A"), gap = short ? "shorts are on paper only" : pick.style === "swing" ? "no sharp drop to buy" : "no fresh breakout";
  const view = <div className="o-view"><div className="lbl">George's view</div>
    <Case x={x} pop={pop} />
    <p className="o-say">{s >= 20 ? <><b>{band(s)[1]}, but not on my list:</b> {gap}. Your call.</> : <><b>I wouldn't put this forward.</b> {A ? `Against: ${A}. ` : ""}Your call.</>}</p>
    <p className="m o-why">{s < 20 && `Not on my list: ${gap}. `}This judges Microsoft {short ? "falling" : "rising"}, not the prices you set.</p>
    <div className="o-foot"><span><Links x={X} /></span><small className="m">Checked Tue 5 Jan, 07:30 Bangkok. Shown, not tested.</small></div></div>;
  return <div className="p-flo" ref={box}><p className="m o-eg">Example: you searched for Microsoft. This is the app's own ticket, with invented prices. Only “George’s view” is new; it replaces the Trend, Stretch and Flow numbers. Try Short, or Long-term.</p>
    <TradeTicket assetKey="equity:MSFT" view="new" />{at.desk && createPortal(view, at.desk)}{at.phone && createPortal(view, at.phone)}</div>;
}
