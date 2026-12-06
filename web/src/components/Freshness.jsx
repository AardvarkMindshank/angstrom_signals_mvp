import React, { useEffect, useRef, useState } from "react";
import { T } from "../lib/i18n.js";
import Icon from "./Icon.jsx";
import { afterPaint } from "./Switch.jsx";
import { VERSION, releases, txt } from "../lib/release.js";

// ⟳ Keeping the app fresh (29 Nov 2026).
// 1. "A new version is ready": when the app comes back to the screen (and every 15 minutes while open), it reads the
//    published build's stamp (version.json, never cached); if it differs from the one running, a small bar offers
//    Refresh. It never reloads by itself, so nothing typed is lost.
// 2. Pull to refresh in the Home Screen app, where iPhone has no reload of its own: pull down from the top of the page
//    and let go past the line to reload. In a browser tab the browser's own pull or reload button does this.
const RUNNING = typeof __BUILD__ === "string" ? __BUILD__ : "";
const PULL = 80;                                     // how far to pull, in pixels, before letting go reloads

function standalone() {
  try { return window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true; } catch (e) { return false; }
}

// Started inside something that scrolls or drags on its own (the side panel, a table, a chart, a text box)?
function ownScroller(el) {
  for (let n = el; n && n !== document.body; n = n.parentElement) {
    if (/^(INPUT|TEXTAREA|SELECT|CANVAS)$/.test(n.tagName) || n.isContentEditable) return true;
    const s = getComputedStyle(n);
    if (/(auto|scroll)/.test(s.overflowY) && n.scrollHeight > n.clientHeight + 2 && n.scrollTop > 0) return true;
    if (n.classList && (n.classList.contains("sidepanel") || n.classList.contains("lwchart") || n.classList.contains("prochart"))) return true;
  }
  return false;
}

export default function Freshness() {
  const [ready, setReady] = useState(false);
  const [next, setNext] = useState("");               // 🏷️ the version waiting, when the waiting build is a new release
  const [notes, setNotes] = useState(null);           // its release notes, for the "What's new" pull-down
  const [open, setOpen] = useState(false);
  const [updated, setUpdated] = useState(null);       // "Updated to …": once per release on this device
  const [going, setGoing] = useState(false);          // Refresh pressed: spinning until the page reloads
  const [pull, setPull] = useState(0);
  const start = useRef(null);

  useEffect(() => {
    if (!RUNNING) return undefined;
    let last = 0;
    const check = async () => {
      if (Date.now() - last < 60000) return;
      last = Date.now();
      try {
        const r = await fetch(`${import.meta.env.BASE_URL}version.json?t=${Date.now()}`, { cache: "no-store" });
        const j = await r.json();
        if (j && j.build && j.build !== RUNNING) {
          setReady(true);
          if (j.version && j.version !== VERSION) {
            setNext(j.version);
            releases(true).then((r) => setNotes(((r && r.releases) || []).find((x) => x.version === j.version) || null));
          }
        }
      } catch (e) { /* offline: try again later */ }
    };
    const seen = () => { if (document.visibilityState === "visible") check(); };
    document.addEventListener("visibilitychange", seen);
    window.addEventListener("focus", seen);
    const timer = setInterval(check, 15 * 60000);
    const first = setTimeout(check, 20000);
    return () => { document.removeEventListener("visibilitychange", seen); window.removeEventListener("focus", seen); clearInterval(timer); clearTimeout(first); };
  }, []);

  useEffect(() => {
    if (!VERSION) return undefined;
    let seen = null;
    try { seen = localStorage.getItem("mn_seen_version"); localStorage.setItem("mn_seen_version", VERSION); } catch (e) { return undefined; }
    if (!seen || seen === VERSION) return undefined;     // a first visit gets no note; only a real update does
    releases().then((r) => { const x = ((r && r.releases) || []).find((y) => y.version === VERSION); setUpdated(x || { version: VERSION }); });
    const t = setTimeout(() => setUpdated(null), 10000);
    return () => clearTimeout(t);
  }, []);

  useEffect(() => {
    if (!standalone()) return undefined;
    const down = (e) => {
      if (window.scrollY > 0 || e.touches.length !== 1 || ownScroller(e.target)) { start.current = null; return; }
      start.current = e.touches[0].clientY;
    };
    const move = (e) => {
      if (start.current == null) return;
      const d = e.touches[0].clientY - start.current;
      if (d <= 0 || window.scrollY > 0) { setPull(0); return; }
      setPull(Math.min(d * 0.6, PULL * 1.4));
    };
    const up = () => {
      if (start.current == null) return;
      start.current = null;
      setPull((p) => { if (p >= PULL) { setTimeout(() => window.location.reload(), 150); return PULL; } return 0; });
    };
    window.addEventListener("touchstart", down, { passive: true });
    window.addEventListener("touchmove", move, { passive: true });
    window.addEventListener("touchend", up, { passive: true });
    window.addEventListener("touchcancel", up, { passive: true });
    return () => { window.removeEventListener("touchstart", down); window.removeEventListener("touchmove", move); window.removeEventListener("touchend", up); window.removeEventListener("touchcancel", up); };
  }, []);

  return (
    <>
      {pull > 8 && (
        <div className="ptr" style={{ height: pull }} aria-hidden="true">
          <span className={"ptrdot" + (pull >= PULL ? " go" : "")} style={{ transform: `rotate(${Math.round(pull / PULL * 270)}deg)` }}><Icon n="refresh-cw" size={18} /></span>
          <span className="ptrtext">{pull >= PULL ? T("Release to refresh") : T("Pull to refresh")}</span>
        </div>
      )}
      {ready && next && (
        <div className="freshbar rel" role="status">
          <div className="frow">
            <span className={going ? "freshspin" : ""} style={{ display: "inline-flex" }}><Icon n="refresh-cw" size={16} /></span>
            <b>{going ? T("Loading the new version…") : (() => { const [a, b = ""] = T("MarketNavi {v} is ready").split("{v}"); return <>{a}<span className="relver">{next}</span>{b}</>; })()}</b>
            <span style={{ flex: 1 }} />
            {!going && <button type="button" className="primary sm" onClick={() => { setGoing(true); afterPaint(() => window.location.reload()); }}>{T("Refresh")}</button>}
            <button type="button" className="ghost icon" title={T("Later")} aria-label={T("Later")} onClick={() => setReady(false)}><Icon n="x" size={15} /></button>
          </div>
          {notes && (notes.highlights || []).length > 0 && (
            <>
              <button type="button" className="ghost relmore" aria-expanded={open} onClick={() => setOpen((o) => !o)}>{T("What's new")} <Icon n={open ? "chevron-up" : "chevron-down"} size={14} /></button>
              {open && (
                <div className="reldrop">
                  {notes.highlights.map((h, i) => (
                    <div key={i} className="relhl"><i className={"t-" + (h.tone || "gold")}><Icon n={h.icon || "sparkles"} size={15} /></i><div><b>{txt(h.title)}</b><span>{txt(h.text)}</span></div></div>
                  ))}
                  <a className="rellink" href="#settings/about" onClick={() => setOpen(false)}>{T("Full release notes")} →</a>
                </div>
              )}
            </>
          )}
        </div>
      )}
      {updated && (
        <div className="reltoast" role="status">
          <span className="reltick"><Icon n="check" size={16} /></span>
          <div><b>{T("Updated to MarketNavi {v}", { v: updated.version })}</b>{updated.summary && <span>{txt(updated.summary)}</span>}</div>
          <a className="rellink" href="#settings/about" onClick={() => setUpdated(null)}>{T("What's new")}</a>
          <button type="button" className="ghost icon" title={T("Close")} aria-label={T("Close")} onClick={() => setUpdated(null)}><Icon n="x" size={15} /></button>
        </div>
      )}
      {ready && !next && (
        <div className="freshbar" role="status">
          <span className={going ? "freshspin" : ""} style={{ display: "inline-flex" }}><Icon n="refresh-cw" size={16} /></span>
          <span>{going ? T("Loading the new version…") : T("A new version is ready")}</span>
          {/* ⚡ the tap answers first (2 Dec 2026): the spinner shows at once, then the page reloads */}
          {!going && <button type="button" className="primary sm" onClick={() => { setGoing(true); afterPaint(() => window.location.reload()); }}>{T("Refresh")}</button>}
          <button type="button" className="ghost icon" title={T("Later")} aria-label={T("Later")} onClick={() => setReady(false)}><Icon n="x" size={15} /></button>
        </div>
      )}
    </>
  );
}
