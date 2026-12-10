import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { T, lang } from "../lib/i18n.js";
import Icon from "./Icon.jsx";
import { markDone } from "../lib/training.js";

// 🎬 The training-video player: in Help › Training videos, and from anywhere (29 Nov 2026: the AI Navigator's video
// links) with playVideo("s1-soundings"). Small on purpose: the Help page itself loads only when opened.
let cache = null;
export const helpData = () => (cache = cache || fetch(`${import.meta.env.BASE_URL}help/${lang}.json`).then((r) => (r.ok ? r.json() : fetch(`${import.meta.env.BASE_URL}help/en.json`).then((x) => x.json())))
  .catch(() => { cache = null; return null; }));
const load = helpData;

export function playVideo(slug) { window.dispatchEvent(new CustomEvent("mn-video", { detail: { slug } })); }
export function VideoHost() {
  const [d, setD] = useState(null), [video, setVideo] = useState(null);
  useEffect(() => {
    const on = (e) => load().then((x) => {
      if (!x) return;
      setD(x);
      for (const s of x.videos) { const v = s.videos.find((y) => y.slug === e.detail.slug); if (v) { setVideo({ ...v, series: s.key }); return; } }
      window.location.hash = "help/videos";              // an unknown name: the list of videos instead
    });
    window.addEventListener("mn-video", on);
    return () => window.removeEventListener("mn-video", on);
  }, []);
  return video && d ? <Player video={video} series={d.videos} onClose={() => setVideo(null)} onPick={setVideo} /> : null;
}

// A small window of its own over the page (29 Nov 2026, like the classic app's player window): drag it by its title
// bar, pick a size, go back or on through the series, start the series again, or pick from its list. It stays open as
// you move around the app, so you can follow along. On a phone it sits across the bottom of the screen.
const SIZES = { s: 360, m: 520, l: 800 };
const SAVED = "mn_video_window";
const saved = () => { try { return JSON.parse(localStorage.getItem(SAVED)) || {}; } catch (e) { return {}; } };
const keep = (v) => { try { localStorage.setItem(SAVED, JSON.stringify(v)); } catch (e) { /* private window */ } };

export function Player({ video, series, onClose, onPick }) {
  const group = series.find((s) => s.key === video.series) || { name: "", videos: [] };
  const list = group.videos;
  const i = list.findIndex((v) => v.slug === video.slug);
  const go = (n) => list[n] && onPick({ ...list[n], series: video.series });
  const [size, setSize] = useState(() => (SIZES[saved().size] ? saved().size : "m"));
  const [pos, setPos] = useState(() => saved().pos || null);       // null: the bottom-right corner
  const [listing, setListing] = useState(false);
  const [ended, setEnded] = useState(false);
  const box = useRef(null), drag = useRef(null);
  const width = SIZES[size];

  // Kept inside the window, also when the browser window gets smaller.
  const clamp = (p) => {
    const el = box.current, w = el ? el.offsetWidth : width, h = el ? el.offsetHeight : 320;
    return { x: Math.min(Math.max(8, p.x), Math.max(8, window.innerWidth - w - 8)), y: Math.min(Math.max(8, p.y), Math.max(8, window.innerHeight - h - 8)) };
  };
  useEffect(() => {
    const k = (e) => { if (e.key === "Escape") onClose(); };
    const r = () => setPos((p) => (p ? clamp(p) : p));
    window.addEventListener("keydown", k); window.addEventListener("resize", r);
    return () => { window.removeEventListener("keydown", k); window.removeEventListener("resize", r); };
  }, []);
  useEffect(() => { setEnded(false); }, [video.slug]);
  useEffect(() => { keep({ size, pos }); }, [size, pos]);
  useEffect(() => { setPos((p) => (p ? clamp(p) : p)); }, [size, listing]);
  useEffect(() => {          // the window grows when the video has loaded: kept on the screen
    if (!box.current || typeof ResizeObserver === "undefined") return;
    const o = new ResizeObserver(() => setPos((p) => (p ? clamp(p) : p)));
    o.observe(box.current);
    return () => o.disconnect();
  }, []);

  const down = (e) => {
    if (e.button !== 0 || e.target.closest("button")) return;
    const r = box.current.getBoundingClientRect();
    drag.current = { dx: e.clientX - r.left, dy: e.clientY - r.top };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const move = (e) => { if (drag.current) setPos(clamp({ x: e.clientX - drag.current.dx, y: e.clientY - drag.current.dy })); };
  const up = () => { drag.current = null; };
  const nextSize = { s: "m", m: "l", l: "s" }[size];

  // On the page itself (a portal), never inside a panel: a panel that slides in moves "fixed" things with it.
  return createPortal(
    <section ref={box} className={"vwin" + (pos ? " placed" : "")} role="dialog" aria-label={T("Training videos")}
      style={pos ? { left: pos.x, top: pos.y, width } : { width }}>
      <header className="vbar" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} title={T("Drag to move")}>
        <Icon n="grip-horizontal" size={16} tone={false} />
        <span className="vtitle"><b>{video.title}</b><span className="m">{group.name} · {i + 1}/{list.length}</span></span>
        <button type="button" className="ghost icon" onClick={() => setSize(nextSize)} aria-label={T("Video size")} title={T("Video size")}>
          <Icon n={size === "l" ? "minimize-2" : "maximize-2"} size={16} tone={false} /></button>
        <button type="button" className="ghost icon" onClick={onClose} aria-label={T("Close")} title={T("Close")}><Icon n="x" size={18} tone={false} /></button>
      </header>
      <video key={video.slug} src={video.url} controls autoPlay playsInline onEnded={() => { setEnded(true); markDone(`video:${video.slug}`); }}
        onTimeUpdate={(e) => { const v = e.currentTarget; if (v.duration && v.currentTime / v.duration >= 0.8) markDone(`video:${video.slug}`); }} />
      <div className="vctl">
        <button type="button" className="ghost icon" disabled={i <= 0} onClick={() => go(i - 1)} aria-label={T("Back")} title={T("Back")}><Icon n="chevron-left" tone={false} /></button>
        <button type="button" className={"ghost" + (ended && i < list.length - 1 ? " vnext" : "")} disabled={i >= list.length - 1} onClick={() => go(i + 1)}>{T("Next")} <Icon n="chevron-right" size={16} tone={false} /></button>
        <button type="button" className="ghost icon" disabled={i <= 0} onClick={() => go(0)} aria-label={T("Start the series again")} title={T("Start the series again")}><Icon n="rotate-ccw" size={16} tone={false} /></button>
        <button type="button" className={"ghost" + (listing ? " on" : "")} onClick={() => setListing(!listing)} aria-expanded={listing} style={{ marginLeft: "auto" }}>
          <Icon n="list-video" size={16} tone={false} /> {T("Videos in this series")}</button>
      </div>
      {listing && (
        <ol className="vlist">
          {list.map((v, n) => (
            <li key={v.slug}><button type="button" className={n === i ? "on" : ""} aria-current={n === i ? "true" : undefined} onClick={() => go(n)}>
              <span className="m">{n + 1}</span> <span style={{ flex: 1 }}>{v.title}</span> <span className="m">{v.length}</span></button></li>
          ))}
        </ol>
      )}
    </section>,
    document.body
  );
}
