import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { T } from "../lib/i18n.js";
import Icon from "./Icon.jsx";

// 🗑️ The app's two ways of guarding a delete, both right where you pressed:
// · ConfirmButton: for what can't be undone or others see (a chat message, a comment, blocking someone). The button
//   turns into "Delete? [Delete] [Cancel]" in its own place; it goes back by itself after a few seconds.
// · useDelayed + UndoButton: for small things (a watchlist coin, clearing alerts). It is saved at
//   once, and an Undo button stands where you pressed for a few seconds; Undo saves it back.
// The big ones (a Set, a funnel, a scan, Trade Log data) keep their red "Delete <name>" confirm in place.

export function ConfirmButton({ children, ask = T("Delete?"), yes = T("Delete"), onYes, className = "linkish", title, label }) {
  const [open, setOpen] = useState(false);
  useEffect(() => { if (!open) return; const t = setTimeout(() => setOpen(false), 6000); return () => clearTimeout(t); }, [open]);
  if (!open) return <button type="button" className={className} title={title} aria-label={label || title} onClick={() => setOpen(true)}>{children}</button>;
  return (
    <span className="confirm" role="group">
      <span className="m">{ask}</span>
      <button type="button" className="danger-btn sm" onClick={() => { setOpen(false); onYes(); }}>{yes}</button>
      <button type="button" className="ghost sm" onClick={() => setOpen(false)}>{T("Cancel")}</button>
    </span>
  );
}

// later.run(key, commit, back, done): saves at once and offers Undo for a few seconds; Undo saves it back (back). done runs when the offer ends
// (take the row off the list, say). A commit that fails takes the offer away: the page said so itself. later.held(key): Undo is on offer.
// Before 1 Jan 2027 the save itself waited for those seconds, and was lost when the page was closed or reloaded meanwhile.
export function useDelayed(ms = 6000) {
  const jobs = useRef({}), turn = useRef(Promise.resolve());
  const [, tick] = useState(0);
  const end = (key, finished) => { const j = jobs.current[key]; if (!j) return null; clearTimeout(j.t); delete jobs.current[key]; tick((n) => n + 1); if (finished && j.done) j.done(); return j; };
  useEffect(() => () => Object.keys(jobs.current).forEach((k) => end(k, true)), []);
  return {
    run: (key, commit, back, done) => {
      end(key); jobs.current[key] = { back, done, t: setTimeout(() => end(key, true), ms) }; tick((n) => n + 1);
      turn.current = turn.current.then(commit).catch(() => end(key));
    },
    undo: (key) => { const j = end(key); if (j) turn.current = turn.current.then(j.back).catch(() => {}); },
    held: (key) => !!jobs.current[key],
  };
}

export function UndoButton({ onUndo, className = "" }) {
  return <button type="button" className={"undo " + className} onClick={onUndo}><Icon n="undo-2" size={15} /> {T("Undo")}</button>;
}

// A small pop-up beside the button that asks first (29 Nov 2026: removing a watchlist asset). It floats over the page,
// so a table's scrolling box can't cut it off. Closes on Cancel, Esc or a click elsewhere.
export function ConfirmPop({ children, ask, yes = T("Remove"), onYes, className = "ghost icon", title, label }) {
  const [at, setAt] = useState(null);
  const btn = useRef(null), pop = useRef(null);
  useEffect(() => {
    if (!at) return;
    const away = (e) => { if (pop.current && !pop.current.contains(e.target) && !btn.current.contains(e.target)) setAt(null); };
    const key = (e) => { if (e.key === "Escape") setAt(null); };
    const gone = () => setAt(null);
    document.addEventListener("pointerdown", away); window.addEventListener("keydown", key); window.addEventListener("scroll", gone, true);
    if (pop.current) { const b = pop.current.querySelector("button"); if (b) b.focus(); }
    return () => { document.removeEventListener("pointerdown", away); window.removeEventListener("keydown", key); window.removeEventListener("scroll", gone, true); };
  }, [at]);
  const open = () => {
    const r = btn.current.getBoundingClientRect(), w = 260;
    setAt({ left: Math.min(Math.max(8, r.left), window.innerWidth - w - 8), top: r.bottom + 6 > window.innerHeight - 110 ? Math.max(8, r.top - 104) : r.bottom + 6, width: w });
  };
  return (
    <>
      <button ref={btn} type="button" className={className} title={title} aria-label={label || title} aria-haspopup="dialog" aria-expanded={!!at} onClick={() => (at ? setAt(null) : open())}>{children}</button>
      {at && createPortal(
        <div ref={pop} className="cpop" role="dialog" aria-label={ask} style={at}>
          <p>{ask}</p>
          <div className="bar">
            <button type="button" className="danger-btn sm" onClick={() => { setAt(null); onYes(); }}>{yes}</button>
            <button type="button" className="ghost sm" onClick={() => setAt(null)}>{T("Cancel")}</button>
          </div>
        </div>, document.body
      )}
    </>
  );
}

