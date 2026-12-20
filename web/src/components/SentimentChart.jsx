import React, { useEffect, useMemo, useRef, useState } from "react";
import { T } from "../lib/i18n.js";
import { dayMonthYear, usd } from "../lib/format.js";
import { sentimentHistory, daily, localDay } from "../lib/sentimentHistory.js";
import { scoreTone, toneColour } from "../lib/trend.js";
import Pill from "./Pill.jsx";

// 📰 Sentiment over time (30 Nov 2026): one point a day (the day's last score) on −100..+100, the line in one colour by
// its change over the period shown (green up, red down, amber flat, as every chart; 20 Dec 2026), hollow dots where the news was thin that day, and the price
// faintly behind on its own scale, so you can see whether the news mood led or followed the price. Pointing at a day
// shows its score, articles and price. Used for an asset (News tab) and for a market (Market sentiment).
const RANGES = [["1M", 31], ["3M", 92], ["All", 0]];
const W = 1000, H = 200, PAD = 12;

export function useNight() {
  const read = () => document.documentElement.classList.contains("night");
  const [night, setNight] = useState(read);
  useEffect(() => {
    const m = new MutationObserver(() => setNight(read()));
    m.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => m.disconnect();
  }, []);
  return night;
}

export default function SentimentChart({ subject, bars, priceName }) {
  const [pts, setPts] = useState(null);
  const [range, setRange] = useState(() => { try { return localStorage.getItem("mn_sent_range") || "3M"; } catch (e) { return "3M"; } });
  const [hover, setHover] = useState(null);
  const box = useRef(null);
  useEffect(() => {
    let live = true; setPts(null);
    sentimentHistory([subject]).then((h) => live && setPts(daily(h[subject] || []))).catch(() => live && setPts([]));
    return () => { live = false; };
  }, [subject]);
  const pick = (k) => { setRange(k); try { localStorage.setItem("mn_sent_range", k); } catch (e) { /* private window */ } };

  const view = useMemo(() => {
    if (!pts || pts.length < 2) return null;
    const days = RANGES.find((r) => r[0] === range)[1];
    const today = localDay(Date.now());
    // The view starts where the history starts if that is later (no empty stretch on the left while it builds up).
    const head = localDay(Date.parse(pts[0].day) - 2 * 864e5);
    const first = days ? [localDay(Date.now() - days * 864e5), head].sort()[1] : head;
    const span = Math.max(1, (Date.parse(today) - Date.parse(first)) / 864e5);
    const X = (day) => ((Date.parse(day) - Date.parse(first)) / 864e5 / span) * W;
    const Y = (v) => PAD + ((100 - v) / 200) * (H - 2 * PAD);
    const shown = pts.filter((p) => p.day >= first);
    const price = (bars || []).filter((b) => b && b.t >= first && b.c != null);
    let pricePath = "", priceHold = "";
    if (price.length > 1) {
      // The price's scale spans at least 8% of the price, so a few days' small moves don't fill the whole height.
      const lo0 = Math.min(...price.map((b) => b.c)), hi0 = Math.max(...price.map((b) => b.c));
      const mid = (lo0 + hi0) / 2, r = Math.max(hi0 - lo0, mid * 0.08) || 1, lo = mid - r / 2;
      const PY = (c) => PAD + 6 + (1 - (c - lo) / r) * (H - 2 * PAD - 12);
      pricePath = price.map((b, i) => `${i ? "L" : "M"}${X(b.t).toFixed(1)} ${PY(b.c).toFixed(1)}`).join(" ");
      // No trading since the last close (a weekend or holiday): the last price carries on, dotted, to today.
      const last = price[price.length - 1];
      if (last.t < today) priceHold = `M${X(last.t).toFixed(1)} ${PY(last.c).toFixed(1)} L${X(today).toFixed(1)} ${PY(last.c).toFixed(1)}`;
    }
    return { first, today, X, Y, shown, price, pricePath, priceHold };
  }, [pts, bars, range]);

  if (pts === null) return <div className="sentchart"><div className="empty" style={{ height: H }}>{T("Loading…")}</div></div>;
  if (!view || view.shown.length < 1) {
    return <div className="sentchart"><h3>{T("Sentiment over time")}</h3><p className="sub">{T("Not enough history yet: it builds up as the news is scored each day.")}</p></div>;
  }
  const { X, Y, shown, price, pricePath, priceHold } = view;
  // One colour for the period shown, by its change, as every chart (20 Dec 2026); the tip's pill gives each day's level.
  const tone = toneColour(scoreTone(shown.map((p) => p.v)));
  const move = (e) => {
    const r = box.current.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * W;
    let best = null;
    shown.forEach((p, i) => { const d = Math.abs(X(p.day) - x); if (!best || d < best.d) best = { d, i }; });
    setHover(best ? best.i : null);
  };
  const h = hover != null ? shown[hover] : null;
  const hp = h ? [...price].reverse().find((b) => b.t <= h.day) : null;
  const left = h ? Math.min(78, Math.max(0, (X(h.day) / W) * 100 - 11)) : 0;
  return (
    <div className="sentchart">
      <div className="bar" style={{ marginBottom: 6 }}>
        <div><h3 style={{ margin: 0 }}>{T("Sentiment over time")}</h3>
          <span className="m">{T("The last score each day. Hollow dots: thin news that day (few independent stories).")}</span></div>
        <div className="chips right" role="group" aria-label={T("Period")}>
          {RANGES.map(([k]) => <button key={k} type="button" className={range === k ? "on" : ""} aria-pressed={range === k} onClick={() => pick(k)}>{k === "All" ? T("All") : k}</button>)}
        </div>
      </div>
      <div className="chartbox sentbox">
        <span className="sentaxis" style={{ top: Y(100) - 7 }}>+100</span><span className="sentaxis" style={{ top: Y(0) - 7 }}>0</span><span className="sentaxis" style={{ top: Y(-100) - 7 }}>−100</span>
        <div className="sentplot" ref={box} onMouseMove={move} onMouseLeave={() => setHover(null)}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={T("Sentiment over time")} style={{ width: "100%", height: H, display: "block" }}>
          {[50, -50].map((g) => <line key={g} x1="0" x2={W} y1={Y(g)} y2={Y(g)} stroke="var(--ang-border)" strokeDasharray="2 5" vectorEffect="non-scaling-stroke" />)}
          <line x1="0" x2={W} y1={Y(0)} y2={Y(0)} stroke="var(--ang-border)" vectorEffect="non-scaling-stroke" />
          {pricePath && <path d={pricePath} fill="none" stroke="var(--ang-muted)" strokeOpacity="0.4" strokeWidth="1.5" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />}
          {priceHold && <path d={priceHold} fill="none" stroke="var(--ang-muted)" strokeOpacity="0.4" strokeWidth="1.5" strokeDasharray="2 4" vectorEffect="non-scaling-stroke"><title>{T("No trading since the last close: the last price is carried on")}</title></path>}
          {shown.slice(1).map((p, i) => { const a = shown[i]; return <line key={p.day} x1={X(a.day)} y1={Y(a.v)} x2={X(p.day)} y2={Y(p.v)} stroke={tone} strokeWidth="2.4" strokeLinecap="round" vectorEffect="non-scaling-stroke" />; })}
          {h && <line x1={X(h.day)} x2={X(h.day)} y1="0" y2={H} stroke="var(--grey)" strokeDasharray="3 4" vectorEffect="non-scaling-stroke" />}
        </svg>
        {/* dots in HTML so they stay round when the chart stretches */}
        {shown.map((p, i) => <i key={p.day} className={"sentdot" + (p.thin ? " thin" : "") + (hover === i ? " on" : "")}
          style={{ left: `${(X(p.day) / W) * 100}%`, top: Y(p.v), "--c": tone }} />)}
        {h && (
          <div className="senttip" style={{ left: `${left}%` }}>
            <b>{dayMonthYear(h.day)}</b>
            <span><Pill v={h.v} kind="sent" size="sm" /> {h.n ? T("{n} articles", { n: h.n }) : ""}{h.thin ? " · " + T("Thin news") : ""}</span>
            {hp && <span className="m">{priceName || T("Price")} {usd(hp.c)}</span>}
          </div>
        )}
        </div>
      </div>
      <div className="axis sentaxisrow"><span>{dayMonthYear(view.first)}</span>{pricePath && <span className="sentkey"><i />{priceName || T("Price")}</span>}<span>{dayMonthYear(view.today)}</span></div>
    </div>
  );
}
