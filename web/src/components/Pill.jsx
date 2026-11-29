import React from "react";
import { pillColours } from "../lib/sentiment.js";
import { signed } from "../lib/format.js";

// A reading as a colour-coded pill (29 Nov 2026), so sentiment and the Trend, Stretch and Flow signals stand out from
// the app's other numbers. The colour slides continuously from deep red through amber to deep green with the number
// (lib/sentiment.js pillColours). kind "sent" for sentiment (assets and markets), "read" for Trend, Stretch and Flow.
// size "big" or "huge" for headline figures, "sm" for small. With href it is a link.
export default function Pill({ v, kind = "read", size, href, title, children, className = "", style }) {
  const c = pillColours(v, kind);
  const cls = `spill ${size ? size + " " : ""}${c ? "cont" : "s-none"}${className ? " " + className : ""}`;
  const st = c ? { ...c, ...(style || {}) } : style;
  const body = children ?? (v == null || !isFinite(v) ? "—" : signed(v));
  return href ? <a className={cls} href={href} title={title} style={st}>{body}</a> : <span className={cls} title={title} style={st}>{body}</span>;
}
