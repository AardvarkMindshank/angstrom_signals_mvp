import React, { useEffect, useMemo, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import Icon from "../../components/Icon.jsx";
import { useTraining } from "../../lib/training.js";
import { voyage, secs } from "./voyage.js";

// 🧭 Help › Training videos as a voyage (10 Dec 2026, the approved "Training videos map" mock-up): every video a stop
// on one route, grouped into its series, done stops ticked green with the route behind you green, the next stop
// marked with a little boat. Desktop: the route runs across (scroll or the arrows), hover a stop for its card, click
// to play. Phone: the route runs down the page, tap a stop for a sheet with Play. Stops have kinds (voyage.js), so
// quizzes, tasks and an award can join the route later.
const STEP = 58, PAD = 36, GAP = 44, BOX_H = 182, MAP_H = 392;

function useNarrow() {
  const q = "(max-width: 699px)";
  const [n, setN] = useState(() => window.matchMedia(q).matches);
  useEffect(() => { const m = window.matchMedia(q); const f = () => setN(m.matches); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, []);
  return n;
}

export default function Voyage({ series, play }) {
  const done = useTraining();
  const narrow = useNarrow();
  const legs = useMemo(() => voyage(series), [series]);
  const stops = legs.flatMap((l) => l.stops.map((s) => ({ ...s, leg: l.key, legName: l.name })));
  const key = (s) => `${s.kind}:${s.id}`;
  const isDone = (s) => done.has(key(s));
  const nextIdx = stops.findIndex((s) => !isDone(s));
  const doneN = stops.filter(isDone).length;
  const leftMin = Math.round(stops.filter((s) => !isDone(s)).reduce((a, s) => a + secs(s.length), 0) / 60);
  const [hover, setHover] = useState(null);
  const [picked, setPicked] = useState(null);
  const map = useRef(null);
  const [width, setWidth] = useState(358);
  useEffect(() => {
    if (!map.current || typeof ResizeObserver === "undefined") return undefined;
    const o = new ResizeObserver(() => setWidth(map.current ? map.current.clientWidth : 358));
    o.observe(map.current);
    return () => o.disconnect();
  }, [narrow]);
  const go = (s) => { if (s.kind === "video") play(s.video); };
  // A tap (or click) plays; on a phone, press and hold a stop for its card, as hovering shows it on a desktop.
  const hold = useRef(null);
  const press = (s) => (e) => {
    if (!narrow) return;
    const x = e.clientX, y = e.clientY;
    hold.current = { fired: false, x, y, t: setTimeout(() => { hold.current.fired = true; setPicked(s); if (navigator.vibrate) navigator.vibrate(10); }, 450) };
  };
  const moved = (e) => { const h = hold.current; if (h && !h.fired && Math.hypot(e.clientX - h.x, e.clientY - h.y) > 10) { clearTimeout(h.t); hold.current = null; } };
  const lift = () => { const h = hold.current; if (h && !h.fired) { clearTimeout(h.t); hold.current = null; } };
  const open = (s) => { const h = hold.current; if (h && h.fired) { hold.current = null; return; } go(s); };

  // Where everything sits: across (desktop) or down (phone).
  const layout = useMemo(() => {
    const boxes = [], at = [];
    if (!narrow) {
      let x = 80, k = 0;
      legs.forEach((l, li) => {
        const w = PAD * 2 + (l.stops.length - 1) * STEP, y = li % 2 ? 150 : 50;
        boxes.push({ key: l.key, x, y, w, h: BOX_H });
        l.stops.forEach((s, i) => { at[k++] = [x + PAD + i * STEP, y + (i % 2 ? 136 : 90)]; });
        x += w + GAP;
      });
      return { boxes, at, w: x + 40, h: MAP_H };
    }
    const cols = [width / 6, width / 2, (width * 5) / 6];
    // A snake: each row starts on the side where the last one ended, also from one series to the next.
    let y = 0, k = 0, ltr = true;
    legs.forEach((l) => {
      const rows = Math.ceil(l.stops.length / 3), h = 56 + rows * 64;
      boxes.push({ key: l.key, x: 0, y, w: width, h });
      for (let r = 0; r < rows; r++) {
        const n = Math.min(3, l.stops.length - r * 3);
        for (let c = 0; c < n; c++) at[k++] = [cols[ltr ? c : 2 - c], y + 80 + r * 64];
        const end = ltr ? n - 1 : 2 - (n - 1);
        ltr = end === 2 ? false : end === 0 ? true : !ltr;
      }
      y += h + 16;
    });
    return { boxes, at, w: width, h: y };
  }, [legs, narrow, width]);

  const pts = (a) => a.map((p) => p.join(",")).join(" ");
  const upto = nextIdx < 0 ? stops.length : nextIdx;
  const toLeg = (k) => {
    const b = layout.boxes.find((x) => x.key === k);
    if (!b || !map.current) return;
    if (narrow) map.current.querySelector(`[data-leg="${k}"]`)?.scrollIntoView({ behavior: "smooth", block: "start" });
    else map.current.scrollTo({ left: Math.max(0, b.x - 60), behavior: "smooth" });
  };
  const nudge = (d) => map.current && map.current.scrollBy({ left: d * 600, behavior: "smooth" });
  const nxt = nextIdx >= 0 ? stops[nextIdx] : null;
  const card = hover != null && !narrow ? stops[hover] : null;
  const cardAt = card && map.current ? (() => {
    const [cx] = layout.at[hover], sx = cx - map.current.scrollLeft;
    return { left: sx + 360 < map.current.clientWidth ? sx + 40 : Math.max(8, sx - 330), top: 14 };
  })() : null;

  return (
    <div className="voy">
      <div className="voyhead">
        <p className="sub">{narrow ? T("One route through the whole app, a minute or two a stop. Tap a stop to watch it; press and hold for what it covers.") : T("One route through the whole app, a minute or two a stop. Hover a stop for what it covers; click to watch.")}</p>
        <div className="voyprog">
          <div className="voyprogtxt"><b>{T("{n} of {total} watched", { n: doneN, total: stops.length })}</b>
            <span className="m">{leftMin > 0 ? T("about {n} min left", { n: leftMin }) : T("All done")}</span></div>
          <div className="voybar"><i style={{ width: `${Math.round((doneN / Math.max(1, stops.length)) * 100)}%` }} /></div>
        </div>
        {nxt && <button type="button" className="primary voygo" onClick={() => go(nxt)}><Icon n="play" size={15} tone={false} /> {doneN ? T("Continue: {title}", { title: nxt.title }) : T("Start: {title}", { title: nxt.title })}</button>}
      </div>

      <div className={"voywrap" + (narrow ? " down" : "")}>
        <div className="voymap" ref={map} onScroll={() => hover != null && setHover(null)}>
          <div className="voyinner" style={{ width: layout.w, height: layout.h }}>
            <svg width={layout.w} height={layout.h} aria-hidden="true">
              {upto > 0 && <polyline className="voyroute done" points={pts(layout.at.slice(0, Math.min(stops.length, upto + 1)))} />}
              {upto < stops.length && <polyline className="voyroute ahead" points={pts(layout.at.slice(Math.max(0, upto)))} />}
            </svg>
            {legs.map((l, i) => {
              const b = layout.boxes[i], n = l.stops.filter(isDone).length;
              return <div key={l.key} data-leg={l.key} className="voyleg" style={{ left: b.x, top: b.y, width: b.w, height: b.h }}>
                <b>{l.name}</b><span className="m">{n}/{l.stops.length}</span></div>;
            })}
            {stops.map((s, i) => {
              const [cx, cy] = layout.at[i], d = isDone(s), nx = i === nextIdx;
              return (
                <button key={key(s)} type="button" data-notip className={"voystop" + (d ? " done" : nx ? " next" : "")} style={{ left: cx - 25, top: cy - 25 }}
                  aria-label={`${s.title}${d ? " · " + T("watched") : nx ? " · " + T("up next") : ""}`}
                  onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} onClick={() => open(s)}
                  onPointerDown={press(s)} onPointerMove={moved} onPointerUp={lift} onPointerCancel={lift} onContextMenu={(e) => narrow && e.preventDefault()}>
                  <Icon n={s.icon} size={21} tone={false} />
                  {d && <span className="voytick" aria-hidden="true"><Icon n="check" size={11} tone={false} /></span>}
                  {nx && <span className="voyboat" aria-hidden="true"><Icon n="sailboat" size={24} tone={false} /></span>}
                </button>
              );
            })}
          </div>
        </div>
        {!narrow && <>
          <button type="button" className="voynav l" onClick={() => nudge(-1)} aria-label={T("Back along the route")}><Icon n="chevron-left" tone={false} /></button>
          <button type="button" className="voynav r" onClick={() => nudge(1)} aria-label={T("On along the route")}><Icon n="chevron-right" tone={false} /></button>
        </>}
        {card && cardAt && (
          <div className="voycard" style={cardAt}>
            {card.video && <video src={`${card.video.url}#t=4`} preload="metadata" muted playsInline tabIndex={-1} aria-hidden="true" />}
            <div className="voycardbody">
              <span className="m">{card.legName} · {card.length}</span>
              <b>{card.title}</b>
              {card.blurb && <span>{card.blurb}</span>}
              <span className={"voystate" + (isDone(card) ? " done" : "")}>{isDone(card) ? T("Watched ✓ · click to watch again") : hover === nextIdx ? T("Up next · click to play") : T("Click to play")}</span>
            </div>
          </div>
        )}
      </div>

      <div className="voylegs">
        {legs.map((l) => {
          const n = l.stops.filter(isDone).length, mins = Math.round(l.stops.reduce((a, s) => a + secs(s.length), 0) / 60);
          return (
            <button key={l.key} type="button" className="voylegcard" onClick={() => toLeg(l.key)}>
              <span className="voylegtop"><b>{l.name}</b><span className="m">{n}/{l.stops.length} · {T("{n} min", { n: mins })}</span></span>
              <span className="voydots">{l.stops.map((s) => <i key={key(s)} className={isDone(s) ? "done" : stops[nextIdx] && key(stops[nextIdx]) === key(s) ? "next" : ""} />)}</span>
            </button>
          );
        })}
      </div>

      {picked && (
        <div className="voysheetback" onClick={(e) => { if (e.target === e.currentTarget) setPicked(null); }}>
          <section className="voysheet" role="dialog" aria-modal="true" aria-label={picked.title}>
            <button type="button" className="ghost icon voyx" onClick={() => setPicked(null)} aria-label={T("Close")}><Icon n="x" size={18} tone={false} /></button>
            {picked.video && <video src={`${picked.video.url}#t=4`} preload="metadata" muted playsInline tabIndex={-1} aria-hidden="true" />}
            <span className="m">{picked.legName} · {picked.length}</span>
            <b className="voysheett">{picked.title}</b>
            {picked.blurb && <p>{picked.blurb}</p>}
            <button type="button" className="primary" onClick={() => { const s = picked; setPicked(null); go(s); }}>
              <Icon n="play" size={15} tone={false} /> {isDone(picked) ? T("Watch again") : T("Play")}</button>
          </section>
        </div>
      )}
    </div>
  );
}
