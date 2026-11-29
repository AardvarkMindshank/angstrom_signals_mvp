import React, { useEffect, useState } from "react";
import { T, lang } from "../lib/i18n.js";
import Icon from "./Icon.jsx";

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

export function Player({ video, series, onClose, onPick }) {
  const list = (series.find((s) => s.key === video.series) || { videos: [] }).videos;
  const i = list.findIndex((v) => v.slug === video.slug);
  const go = (n) => list[n] && onPick({ ...list[n], series: video.series });
  useEffect(() => { const k = (e) => e.key === "Escape" && onClose(); window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  return (
    <div className="dvpop" onClick={onClose}>
      <div className="dvbox" onClick={(e) => e.stopPropagation()}>
        <button type="button" className="ghost icon dvclose" onClick={onClose} aria-label={T("Close")}><Icon n="x" /></button>
        <video key={video.slug} src={video.url} controls autoPlay playsInline />
        <div className="bar" style={{ marginTop: 10, color: "#fff" }}>
          <button type="button" className="ghost" disabled={i <= 0} onClick={() => go(i - 1)} style={{ color: "#fff" }}><Icon n="chevron-left" /> {T("Back")}</button>
          <b style={{ flex: 1, textAlign: "center" }}>{video.title} · {i + 1}/{list.length}</b>
          <button type="button" className="ghost" disabled={i >= list.length - 1} onClick={() => go(i + 1)} style={{ color: "#fff" }}>{T("Next")} <Icon n="chevron-right" /></button>
        </div>
      </div>
    </div>
  );
}
