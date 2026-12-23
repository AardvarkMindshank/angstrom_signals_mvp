// 🎯 What happens at take profit 1, as three small pictures (Angus, 23 Dec 2026; ui-reviewer idea). Each sketch shows a
// price rising through take profit 1 (gold dashes): a third banked there (green ⅓) with the rest trailing under a
// stepped safety exit (red dashes); all of it banked there, the rest of the run missed (faint); or nothing banked
// and all of it trailing. The words are on the card, and its fuller meaning on a long press (title).
import { T } from "../lib/i18n.js";

const PATH = "M6 54 L20 46 L32 50 L46 30 L60 34 L74 22 L88 26 L104 12 L114 14";
const UPTO = "M6 54 L20 46 L32 50 L46 30";
const AFTER = "M46 30 L60 34 L74 22 L88 26 L104 12 L114 14";
const TRAIL = "M46 46 H64 V40 H86 V32 H114";

export function Sketch({ k }) {
  return (
    <svg viewBox="0 0 120 64" aria-hidden="true" className="splitsk">
      <line x1="4" x2="116" y1="30" y2="30" className="sk-tp" />
      {k === "all" ? <><path d={UPTO} className="sk-px" /><path d={AFTER} className="sk-miss" /></> : <path d={PATH} className="sk-px" />}
      {k !== "all" && <path d={TRAIL} className="sk-exit" />}
      {k === "third" && <><circle cx="46" cy="30" r="8" className="sk-bank" /><text x="46" y="33.5" className="sk-t">⅓</text></>}
      {k === "all" && <><circle cx="46" cy="30" r="9" className="sk-bank" /><path d="M41.5 30.5 L44.8 33.6 L50.5 27" className="sk-tick" /></>}
    </svg>
  );
}

export const splitTips = () => ({
  third: T("Our default: a third closes at take profit 1 and locks in some profit; two thirds trail, so a big trend can still pay."),
  all: T("It all closes at take profit 1: you bank that gain, but never catch a big run."),
  none: T("No take profit: it all trails from take profit 1. You catch big runs, but a trade that turns back gives up more of its gain."),
});

export default function SplitPick({ value, onChange, label }) {
  const tips = splitTips();
  const opts = [["third", T("Take a third")], ["all", T("Take it all")], ["none", T("Trail it all")]];
  return (
    <div className="splitcards" role="radiogroup" aria-label={label}>
      {opts.map(([k, l]) => (
        <button key={k} type="button" role="radio" aria-checked={value === k} className={"splitcard" + (value === k ? " on" : "")}
          title={tips[k]} onClick={() => onChange(k)}>
          <Sketch k={k} /><span>{l}</span>
        </button>))}
    </div>
  );
}
