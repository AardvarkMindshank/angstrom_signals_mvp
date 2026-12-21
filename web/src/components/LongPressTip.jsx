import React, { useEffect, useState } from "react";

// 👆 On a phone there is no hover, so a control's explanation (its title, or the label of an icon-only control) shows
// in a small bubble on a long press instead (Angus, 21 Dec 2026: "a long press should give an explanation", not select
// the text). Mounted once for the whole app; mouse users keep the normal hover text.
const HOLD = 450;                                   // ms before the bubble shows
const SHOW = 4000;                                  // ms it stays (or until the next touch)

// only controls and small labels explain themselves: plain text inside a box with a note stays plain text (QA)
const CONTROL = "button, a, [role=tab], [role=radio], [role=switch], [role=menuitem], .chip, .tag, .inpill, .sidepill, .sscore, .tscchip, [data-tip]";

function tipOf(el) {
  const c = el && el.closest ? el.closest(CONTROL) : null;
  if (!c || c.closest("[data-notip]")) return null;        // a control with its own long press (the Voyage map)
  const t = c.getAttribute("data-tip") || c.getAttribute("title");
  if (t && t.trim()) return [c, t.trim()];
  const label = c.getAttribute("aria-label");
  if (label && !c.textContent.trim()) return [c, label];   // an icon-only control: its label is the explanation
  return null;
}

export default function LongPressTip() {
  const [tip, setTip] = useState(null);
  useEffect(() => {
    if (!window.matchMedia || !window.matchMedia("(pointer: coarse)").matches) return undefined;
    let timer = null, hide = null, at = null, shown = false, lifted = 0;
    const clear = () => { clearTimeout(timer); timer = null; at = null; };
    const down = (e) => {
      setTip(null); shown = false;
      const t = e.touches && e.touches[0], found = t && tipOf(e.target);
      if (!found) return;
      at = { x: t.clientX, y: t.clientY };
      timer = setTimeout(() => {
        const r = found[0].getBoundingClientRect();
        shown = true;
        setTip({ text: found[1], x: Math.min(Math.max(r.left + r.width / 2, Math.min(162, window.innerWidth / 2)), window.innerWidth - Math.min(162, window.innerWidth / 2)), y: r.top, below: r.top < 90, b: r.bottom });
        clearTimeout(hide); hide = setTimeout(() => setTip(null), SHOW);
      }, HOLD);
    };
    const move = (e) => { const t = e.touches && e.touches[0]; if (at && t && Math.hypot(t.clientX - at.x, t.clientY - at.y) > 10) { clear(); if (shown) setTip(null); } };
    const up = () => { if (shown) lifted = Date.now(); clear(); };
    // the press that showed a bubble doesn't also tap the control, however long it was held (QA)
    const click = (e) => { if (shown && Date.now() - lifted < 700) { e.preventDefault(); e.stopPropagation(); shown = false; } };
    const menu = (e) => { if (shown || timer) e.preventDefault(); };
    window.addEventListener("touchstart", down, { passive: true });
    window.addEventListener("touchmove", move, { passive: true });
    window.addEventListener("touchend", up);
    window.addEventListener("touchcancel", up);
    window.addEventListener("click", click, true);
    window.addEventListener("contextmenu", menu);
    const gone = () => setTip(null);
    window.addEventListener("scroll", gone, { passive: true, capture: true });
    return () => {
      clear(); clearTimeout(hide);
      window.removeEventListener("touchstart", down); window.removeEventListener("touchmove", move);
      window.removeEventListener("touchend", up); window.removeEventListener("touchcancel", up);
      window.removeEventListener("click", click, true); window.removeEventListener("contextmenu", menu);
      window.removeEventListener("scroll", gone, { capture: true });
    };
  }, []);
  if (!tip) return null;
  return <div className={"lptip" + (tip.below ? " below" : "")} role="tooltip" style={{ left: tip.x, top: tip.below ? tip.b + 10 : tip.y - 10 }}>{tip.text}</div>;
}
