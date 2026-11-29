import React from "react";
import { T } from "../lib/i18n.js";
import { daily, localDay } from "../lib/sentimentHistory.js";
import { signed } from "../lib/format.js";
import { useNight, lineColour } from "./SentimentChart.jsx";

// 📰 A small line of the last 7 days' news sentiment (one point a day, the day's last score), beside a sentiment pill:
// is the mood getting better or worse? Coloured as the pills are. Nothing when there are fewer than two days.
export default function SentSpark({ points, days = 7, w = 60, h = 22 }) {
  const night = useNight();
  const first = localDay(Date.now() - (days - 1) * 864e5);
  const d = daily(points).filter((p) => p.day >= first);
  if (d.length < 2) return null;
  const span = (Date.now() - Date.parse(first)) / 864e5 || 1;
  const X = (p) => Math.min(w - 2, Math.max(2, ((Date.parse(p.day) - Date.parse(first)) / 864e5 / span) * (w - 4) + 2));
  const lo = Math.min(...d.map((p) => p.v)), hi = Math.max(...d.map((p) => p.v)), mid = (lo + hi) / 2, r = Math.max(hi - lo, 20);
  const Y = (v) => h / 2 - ((v - mid) / r) * (h - 6);
  const a = d[0], b = d[d.length - 1];
  const tip = T("News sentiment over the last {n} days: {a} to {b}", { n: days, a: signed(a.v), b: signed(b.v) });
  return (
    <svg className="sentspark" width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={tip}><title>{tip}</title>
      {d.slice(1).map((p, i) => <line key={p.day} x1={X(d[i])} y1={Y(d[i].v)} x2={X(p)} y2={Y(p.v)} stroke={lineColour((d[i].v + p.v) / 2, night)} strokeWidth="2" strokeLinecap="round" />)}
      <circle cx={X(b)} cy={Y(b.v)} r="2.6" fill={lineColour(b.v, night)} />
    </svg>
  );
}
