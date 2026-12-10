import React, { lazy, Suspense, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { T } from "../lib/i18n.js";
import { pagePicture, pageNow } from "../lib/pagepicture.js";
import Icon from "./Icon.jsx";

const Feedback = lazy(() => import("../pages/help/Feedback.jsx"));

// 💬 The Feedback tab (10 Dec 2026, the approved "Feedback tab" mock-up): a slim tab half way down the LEFT edge
// (the right edge opens Social and the Navigator), desktop and tablet only (phones open Feedback from Help). Click it,
// point at the spot with a red dot (or skip), and the form opens with a picture of the page and the dot on it.
export default function FeedbackTab() {
  // step: null · "point" · "busy" (drawing the picture) · "form"
  const [step, setStep] = useState(null);
  const [picture, setPicture] = useState(null);
  const [where, setWhere] = useState("");
  const [dot, setDot] = useState(null);
  const [open, setOpen] = useState(false);       // the form stays mounted while pointing again, so the words are kept

  useEffect(() => {
    if (!step) return undefined;
    const key = (e) => { if (e.key === "Escape") close(); };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [step]);

  const start = () => { setWhere(pageNow()); setDot(null); setStep("point"); };
  const take = async (x, y) => {
    setStep("busy");
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));   // the overlay gone first
    let b = null;
    try { b = await pagePicture(x, y); } catch (e) { b = null; }                       // no picture: the form still opens
    setPicture(b);
    setOpen(true);
    setStep("form");
  };
  const close = () => { setStep(null); setPicture(null); setOpen(false); };

  return (
    <>
      {!step && (
        <button type="button" className="fbtab" data-fbskip="" onClick={start} title={T("Point at something and tell us")} aria-label={T("Feedback: point at something and tell us")}>
          <Icon n="message-square-text" size={15} /><span>{T("Feedback")}</span>
        </button>
      )}
      {step === "point" && createPortal(
        <div className="fbpoint" data-fbskip="" onMouseMove={(e) => setDot([e.clientX, e.clientY])}
          onClick={(e) => { if (e.target === e.currentTarget) take(e.clientX, e.clientY); }}>
          <div className="fbpointbar">
            <span className="fbreddot" aria-hidden="true" />
            <b>{T("Click the spot you mean")}</b>
            <button type="button" className="ghost bordered" onClick={() => take(null, null)}>{T("Skip")}</button>
            <button type="button" className="ghost" onClick={close}>{T("Cancel (Esc)")}</button>
          </div>
          {dot && <span className="fblaser" style={{ left: dot[0], top: dot[1] }} aria-hidden="true" />}
        </div>, document.body)}
      {step === "busy" && createPortal(<div className="fbbusy" data-fbskip="" aria-live="polite">{T("Taking a picture of the page…")}</div>, document.body)}
      {open && createPortal(
        <div className="fbdlgback" data-fbskip="" hidden={step !== "form"} onClick={(e) => { if (e.target === e.currentTarget) close(); }}>
          <section className="fbdlg" role="dialog" aria-modal="true" aria-label={T("Feedback")}>
            <div className="fbdlghead">
              <Icon n="message-square-text" size={18} />
              <h2>{T("Feedback")}</h2>
              <button type="button" className="ghost icon" onClick={close} title={T("Close")} aria-label={T("Close")}><Icon n="x" size={18} /></button>
            </div>
            <Suspense fallback={<p className="sub">{T("Loading…")}</p>}>
              <Feedback picture={picture} where={where} onRepoint={() => setStep("point")} />
            </Suspense>
          </section>
        </div>, document.body)}
    </>
  );
}
