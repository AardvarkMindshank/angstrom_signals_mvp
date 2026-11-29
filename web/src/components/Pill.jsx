import React from "react";
import { sentStep, readStep } from "../lib/sentiment.js";
import { signed } from "../lib/format.js";

// A reading as a colour-coded pill (29 Nov 2026, as the classic app had them), so sentiment and the Trend, Stretch
// and Flow signals stand out from the app's other numbers. kind "sent" for sentiment (assets and markets), "read" for
// Trend, Stretch and Flow. size "big" for the headline figures. With href it is a link.
export default function Pill({ v, kind = "read", size, href, title, children, className = "", style }) {
  const cls = `spill ${size ? size + " " : ""}${kind === "sent" ? sentStep(v) : readStep(v)}${className ? " " + className : ""}`;
  const body = children ?? (v == null || !isFinite(v) ? "—" : signed(v));
  return href ? <a className={cls} href={href} title={title} style={style}>{body}</a> : <span className={cls} title={title} style={style}>{body}</span>;
}
