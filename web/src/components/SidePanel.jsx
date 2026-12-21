import React, { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { createPortal } from "react-dom";
import { T } from "../lib/i18n.js";
import NavigatorChat, { Sparkle } from "./Navigator.jsx";
import Social from "./Social.jsx";
import { useUnread, lamp } from "../lib/unread.js";

// One panel on the right for 💬 Social and ✨ the AI Navigator, switched by its two tabs (one place to look, and the
// page keeps its width). It slides over the page, or, pinned, sits beside it and the page makes room.
// The top bar's two buttons open it on their tab; openNavigator() opens it on the Navigator with a question.
const read = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private window */ } };

export default function SidePanel({ onScreen }) {
  const isWide = () => typeof window !== "undefined" && window.matchMedia("(min-width: 1100px)").matches;
  // Reopens by itself only when pinned on a wide screen; on a phone it always starts closed.
  const [open, setOpen] = useState(() => read("mn_panel_open", false) && read("mn_panel_pinned", false) && isWide());
  const [tab, setTab] = useState(() => read("mn_panel_tab", "social"));
  const [pinned, setPinned] = useState(() => read("mn_panel_pinned", false));
  const [incoming, setIncoming] = useState(null);
  const [wide, setWide] = useState(isWide);
  useEffect(() => { const m = window.matchMedia("(min-width: 1100px)"); const f = () => setWide(m.matches); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, []);

  const show = (t) => { setTab(t); setOpen(true); write("mn_panel_tab", t); write("mn_panel_open", true); };
  const close = () => { setOpen(false); write("mn_panel_open", false); };
  useEffect(() => {
    const f = (e) => { show("navigator"); setIncoming({ ...(e.detail || {}), n: Date.now() }); };
    window.addEventListener("mn-navigator", f);
    const msg = () => show("social");          // 🪪 a member card's Message button (9 Dec 2026)
    window.addEventListener("mn:message", msg);
    // Going to another page from inside the panel (a member card's "Edit your profile"): on a phone, or whenever the
    // panel floats over the page, it gets out of the way; docked beside the page on a wide screen, it stays.
    const away = () => { if (!(pinned && window.matchMedia("(min-width: 1100px)").matches)) close(); };
    window.addEventListener("mn:panel-away", away);
    // On a phone the panel covers the whole page, so following a link in it (an asset, a page, a mention) looked like
    // nothing happened: there it closes so you see where you went. On a tablet or desktop it stays open; the page
    // beside it changes (Angus, 10 Dec 2026).
    const phone = () => window.matchMedia("(max-width: 699px)").matches;
    const went = () => { if (phone()) close(); };
    window.addEventListener("hashchange", went);
    const k = (e) => { if (e.key === "Escape" && !pinned) close(); };
    window.addEventListener("keydown", k);
    return () => { window.removeEventListener("mn-navigator", f); window.removeEventListener("mn:message", msg); window.removeEventListener("mn:panel-away", away); window.removeEventListener("hashchange", went); window.removeEventListener("keydown", k); };
  }, [pinned]);
  useEffect(() => { document.body.classList.toggle("docked", open && pinned && wide); }, [open, pinned, wide]);

  // ↔ Width, on a wide screen only: drag the left edge (or arrow keys on it), double-click to reset. Kept per device.
  // Between 320px (chat stays readable) and half the screen (the page never gets squeezed out); pinned, the page
  // follows as you drag. Phones and tablets keep the panel full width.
  const DEFAULT_W = 420;
  const clampW = (w) => Math.round(Math.max(320, Math.min(w, Math.max(320, window.innerWidth * 0.5))));
  const [width, setWidth] = useState(() => read("mn_panel_w", DEFAULT_W));
  useEffect(() => {
    const root = document.documentElement;
    if (wide) root.style.setProperty("--panel-w", clampW(width) + "px"); else root.style.removeProperty("--panel-w");
  }, [width, wide]);
  useEffect(() => { const f = () => setWidth((w) => clampW(w)); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, []);
  const setW = (w) => { const v = clampW(w); setWidth(v); write("mn_panel_w", v); };
  const drag = (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    document.body.classList.add("resizing");
    const move = (m) => setWidth(clampW(window.innerWidth - m.clientX));
    const up = (u) => {
      document.body.classList.remove("resizing");
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      setW(window.innerWidth - u.clientX);
    };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  };
  const keys = (e) => {
    if (e.key === "ArrowLeft") { e.preventDefault(); setW(width + 20); }
    else if (e.key === "ArrowRight") { e.preventDefault(); setW(width - 20); }
  };

  const marks = useUnread();
  const lit = lamp(marks);
  const litTip = !lit ? "" : lit.kind === "direct" ? T("{n} people sent you a private message", { n: lit.n })
    : lit.kind === "group" ? T("New in one of your communities") : T("New in the chat or on assets you follow");
  const btn = (t, icon, label, tip, extra) => (
    <button type="button" className={"panelbtn" + (open && tab === t ? " on" : "")} aria-pressed={open && tab === t} title={tip}
      onClick={() => (open && tab === t ? close() : show(t))}>{icon}<span>{label}</span>{extra}</button>
  );
  return (
    <>
      {btn("social", <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"><path d="M4 5h16v11H9l-5 4z" /></svg>, T("Social"), lit ? `${T("Members' comments and the chat.")} ${litTip}` : T("Members' comments and the chat."),
        lit && <b className={"lamp " + lit.kind} aria-label={litTip}>{lit.kind === "direct" ? lit.n : ""}</b>)}
      {btn("navigator", <Sparkle />, T("Navigator"), T("Ask the AI Navigator about the app, a reading, an asset or an idea."))}
      {createPortal(
        <aside className={"sidepanel" + (open ? " open" : "") + (pinned && wide ? " pinned" : "")} aria-label={tab === "social" ? T("Social") : T("AI Navigator")} aria-hidden={!open}
          onClick={(e) => { const a = e.target.closest && e.target.closest("a[href]"); if (a && a.target !== "_blank" && window.matchMedia("(max-width: 699px)").matches) close(); }}>
          {wide && <div className="spgrip" role="separator" aria-orientation="vertical" tabIndex={0} aria-label={T("Resize the panel")}
            aria-valuenow={clampW(width)} title={T("Drag to resize · double-click to reset")} onPointerDown={drag} onKeyDown={keys}
            onDoubleClick={() => setW(DEFAULT_W)} />}
          <div className="sphead">
            <div className="sptabs" role="tablist">
              <button type="button" role="tab" aria-selected={tab === "social"} className={tab === "social" ? "on" : ""} title={T("Comments and chat with other members.")} onClick={() => show("social")}>{T("Social")}</button>
              <button type="button" role="tab" aria-selected={tab === "navigator"} className={tab === "navigator" ? "on nav" : "nav"} title={T("Ask the AI Navigator about markets and the app.")} onClick={() => show("navigator")}><Sparkle /> {T("AI Navigator")}</button>
            </div>
            {wide && (
              <button type="button" className={"ghost icon" + (pinned ? " on" : "")} aria-pressed={pinned} title={pinned ? T("Unpin: let the panel slide over the page") : T("Pin beside the page")}
                onClick={() => { setPinned(!pinned); write("mn_panel_pinned", !pinned); }}>
                <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill={pinned ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"><path d="M9 3h6l-1 6 4 4H6l4-4zM12 13v8" /></svg>
              </button>
            )}
            <button type="button" className="ghost icon" onClick={close} aria-label={T("Close")}><Icon n="x" /></button>
          </div>
          <div className="spbody">
            <div style={{ display: tab === "social" ? "block" : "none" }} className="spscroll"><Social visible={open && tab === "social"} /></div>
            <div style={{ display: tab === "navigator" ? "flex" : "none", flex: 1, minHeight: 0 }}><NavigatorChat onScreen={onScreen} ask={incoming} /></div>
          </div>
        </aside>, document.body)}
    </>
  );
}
