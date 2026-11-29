import React, { useEffect, useState } from "react";
import { T } from "../lib/i18n.js";

// ⚡ "The tap answers first" (30 Nov 2026): a pill, tab or toggle shows the new choice the moment it is pressed, and the
// content catches up. The old content stays on screen, dimmed with a small spinner, until the new one is ready, so
// nothing flashes blank.
//
// useSwitch(current): for tab bars whose choice lives in the address (#page/section). Returns [shown, go, pending]:
//   shown — what to highlight (the pressed tab at once, then the page's own value once it arrives),
//   go(key, hash) — highlight key now, then change the address after the highlight has been drawn,
//   pending — the content is still the old one (dim it).
// linkProps(key, hash, go): onClick for an <a href> tab, so a plain click switches at once while a middle or
// Ctrl-click still opens a new tab.
export function useSwitch(current) {
  const [asked, setAsked] = useState(current);
  useEffect(() => { setAsked(current); }, [current]);
  const go = (key, hash) => {
    setAsked(key);
    if (hash != null) afterPaint(() => { if (window.location.hash.replace(/^#/, "") !== hash) window.location.hash = hash; });
  };
  return [asked, go, asked !== current];
}

// Run fn once the browser has drawn the current frame (so a highlight shows before heavy work starts).
export function afterPaint(fn) {
  let done = false;
  const run = () => { if (!done) { done = true; fn(); } };
  requestAnimationFrame(() => setTimeout(run, 0));
  setTimeout(run, 120);            // a hidden or busy tab may not draw frames: go ahead anyway
}

export function linkProps(key, hash, go) {
  return {
    href: "#" + hash,
    onClick: (e) => {
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      go(key, hash);
    },
  };
}

// The small spinner shown beside a switch while its content loads.
export function Busy({ on, label }) {
  if (!on) return null;
  return <span className="busydot" role="status" aria-label={label || T("Loading…")} title={label || T("Loading…")} />;
}
