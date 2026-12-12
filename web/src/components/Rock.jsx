import React from "react";
import { T } from "../lib/i18n.js";

// 🪨 Rocks ahead (11 Dec 2026, Angus chose option B): sharp, faceted reef rocks breaking the waterline. A scheduled
// release (Fed, CPI, jobs) is a charted hazard on the route: you know where it is and steer carefully past it. Two rocks
// mark a major release, one a notable one. Colours are fixed (the rock is grey, the sea teal) so it reads on any theme.
export function Rock({ size = 18, title }) {
  return (
    <svg className="rock" width={Math.round(size * 1.6)} height={size} viewBox="0 10 48 30" role={title ? "img" : undefined}
      aria-hidden={title ? undefined : "true"} aria-label={title || undefined} style={{ flex: "none", verticalAlign: "middle" }}>
      {title ? <title>{title}</title> : null}
      <path d="M3 32 L10 18 L17 13 L24 19 L27 32 Z" fill="#a8a29e" />
      <path d="M10 18 L17 13 L15 24 Z" fill="#d6d3d1" />
      <path d="M17 13 L24 19 L15 24 Z" fill="#78716c" />
      <path d="M3 32 L10 18 L15 24 L12 32 Z" fill="#8a837d" />
      <path d="M15 24 L24 19 L27 32 L12 32 Z" fill="#57534e" />
      <path d="M22 32 L30 20 L36 17 L42 23 L45 32 Z" fill="#a8a29e" />
      <path d="M30 20 L36 17 L34 25 Z" fill="#d6d3d1" />
      <path d="M36 17 L42 23 L34 25 Z" fill="#6b6560" />
      <path d="M34 25 L42 23 L45 32 L30 32 Z" fill="#4b4540" />
      <path d="M22 32 L30 20 L34 25 L30 32 Z" fill="#8a837d" />
      <path d="M1 32 h46 v8 h-46z" fill="#0e7490" />
      <path d="M1 32.5 C4 30.5 7 34 10 32.5 M14 32.5 C17 30.5 20 34 23 32.5 M27 32.5 C30 30.5 33 34 36 32.5 M40 32.5 C42 31 45 33.5 47 32.5"
        stroke="#ecfeff" strokeWidth="1.7" fill="none" strokeLinecap="round" />
    </svg>
  );
}

// How many rocks a release gets: two for major, one for notable (macro_calendar.pennants sends "🪨🪨" / "🪨").
export function Rocks({ tier, count, size = 15 }) {
  const n = count != null ? count : tier === 2 ? 2 : tier === 1 ? 1 : 0;
  if (!n) return null;
  const label = n >= 2 ? T("Major") : T("Notable");
  return <span className="rocks" title={label} style={{ display: "inline-flex", gap: 2, alignItems: "center" }}>
    {Array.from({ length: n }, (_, i) => <Rock key={i} size={size} />)}</span>;
}

export const rockCount = (s) => (String(s || "").match(/🪨/gu) || []).length;
