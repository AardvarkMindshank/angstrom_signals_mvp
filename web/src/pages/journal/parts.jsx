import React from "react";
import { T } from "../../lib/i18n.js";

// 📔 Small pieces the Journal's pages share (29 Nov 2026, from the approved Journal mock-ups).

// The five mood faces, rough to great (Lucide's line style; the mouths from the mock-up).
const MOUTH = ["M16 17s-1.5-3-4-3-4 3-4 3", "M15.5 16s-1.2-1.3-3.5-1.3S8.5 16 8.5 16", "M8 15h8", "M8 14s1.5 2 4 2 4-2 4-2", "M7 13h10a5 5 0 0 1-10 0Z"];
export const MOODS = () => [T("Rough"), T("Flat"), T("OK"), T("Good"), T("Great")];
export function Face({ mood, size = 24, stroke = 1.9, label }) {
  const m = mood >= 1 && mood <= 5 ? mood : 3;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round"
      role={label ? "img" : undefined} aria-label={label || undefined} aria-hidden={label ? undefined : true}>
      <circle cx="12" cy="12" r="10" /><path d="M9 9h.01M15 9h.01" /><path d={MOUTH[m - 1]} />
    </svg>
  );
}

// The check-in's tags: [key kept in the database, label, Lucide icon (drawn with Icon), what it means].
export const TAGS = () => [
  ["patient", T("Patient"), "hourglass", T("Waited for the trades you planned")],
  ["rushed", T("Rushed"), "zap", T("Acted faster than you meant to")],
  ["fomo", T("Missing out"), "eye", T("Felt you were missing a move")],
  ["tired", T("Tired"), "bed", T("Low on sleep or energy")],
  ["distracted", T("Distracted"), "gamepad-2", T("Other things pulled your attention")],
  ["with", T("With the signals"), "check", T("Your trades went the way MarketNavi's readings pointed")],
  ["against", T("Against the signals"), "x", T("Your trades went against MarketNavi's readings")],
];

// A plan point's state as the check-in sets it, tapped round: not answered → kept → partly → not kept → not answered.
export const NEXT_STATE = { null: "k", k: "p", p: "n", n: null };
export const STATE_WORD = () => ({ k: T("Kept"), p: T("Partly"), n: T("Not kept") });
export const STATE_ICON = { k: "check", p: "minus", n: "x" };

export { dayState, streak } from "../../lib/days.js";

// A trade's line on the page: Bought / Sold, the asset, and its result.
export const tradeName = (t) => t.symbol || t.name || "?";
