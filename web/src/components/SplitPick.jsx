// 🎯 What happens at take profit 1, as three small pictures (Angus, 23 Dec 2026; ui-reviewer idea). Each sketch shows a
// price rising through take profit 1 (green dashes): a third banked there (a third of a coin) with the rest trailing
// under a stepped safety exit (red dashes); all of it banked there (a full coin), the rest of the run missed (faint);
// or nothing banked (an empty ring) and all of it trailing. The words are on the card, and its fuller meaning on a long press (title).
import { T } from "../lib/i18n.js";

const PATH = "M6 56 L20 48 L32 52 L46 34 L60 38 L74 24 L88 28 L104 10 L114 12";
const UPTO = "M6 56 L20 48 L32 52 L46 34";
const AFTER = "M46 34 L60 38 L74 24 L88 28 L104 10 L114 12";
const TRAIL = "M46 50 H62 V42 H80 V30 H98 V22 H114";       // steps up behind the price, past take profit 1 (UI review)

// the take profit 1 line and the safety exit drawn as on every chart in the app (.tdtp green, .tdsl red); at the
// crossing a coin shows the share banked: a third of a pie, a full coin, or an empty ring where the trail starts
export function Sketch({ k }) {
  return (
    <svg viewBox="0 0 120 64" aria-hidden="true" className="splitsk">
      <line x1="4" x2="116" y1="34" y2="34" className="sk-tp" />
      {k === "all" ? <><path d={UPTO} className="sk-px" /><path d={AFTER} className="sk-miss" /></> : <path d={PATH} className="sk-px" />}
      {k !== "all" && <path d={TRAIL} className="sk-exit" />}
      {k === "third" && <><circle cx="46" cy="34" r="8" className="sk-ring" /><path d="M46 34 L46 26 A8 8 0 0 1 52.93 38 Z" className="sk-bank" /></>}
      {k === "all" && <circle cx="46" cy="34" r="8" className="sk-bank" />}
      {k === "none" && <circle cx="46" cy="34" r="7" className="sk-ring" />}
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
    <div className="splitcards" role="radiogroup" aria-label={label}
      onKeyDown={(e) => { const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d) return;
        e.preventDefault(); const i = (opts.findIndex(([k]) => k === value) + d + opts.length) % opts.length; onChange(opts[i][0]);
        const next = e.currentTarget.querySelectorAll(".splitcard")[i]; if (next) next.focus(); }}>
      {opts.map(([k, l]) => (
        <button key={k} type="button" role="radio" aria-checked={value === k} className={"splitcard" + (value === k ? " on" : "")} tabIndex={value === k ? 0 : -1}
          title={tips[k]} onClick={() => onChange(k)}>
          <Sketch k={k} /><span>{l}</span>
        </button>))}
      <p className="splitkey"><i className="k-tp" />{T("take profit 1")}<i className="k-sl" />{T("safety exit")}<i className="k-coin" />{T("share banked")}</p>
    </div>
  );
}
