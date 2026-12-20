// The trend colour shared by the small price charts and their percent: amber ("sideways") inside ±2%, else green up or
// red down, as the classic app's tables had it (market_store.trend_tone). invert: for things where falling is good
// (the VIX, the dollar for risk assets).
export const SIDEWAYS_PERCENT = 2;

export function trendTone(pct, invert = false) {
  if (pct == null || !isFinite(pct)) return "";
  if (Math.abs(pct) < SIDEWAYS_PERCENT) return "warn";
  return (pct > 0) !== !!invert ? "good" : "bad";
}

export const toneColour = (tone) => (tone === "good" ? "var(--good)" : tone === "bad" ? "var(--bad)" : tone === "warn" ? "var(--warn)" : "var(--grey)");

// The percent move from the first to the last value of a line.
export function lineChange(values) {
  const v = (values || []).filter((x) => x != null && isFinite(x));
  return v.length > 1 && v[0] ? (v[v.length - 1] / v[0] - 1) * 100 : null;
}

// The same rule for a line of scores (news sentiment, -100 to +100), where a percent move means nothing: amber within
// ±5 points from the first to the last value, else green up or red down (20 Dec 2026: every small chart is coloured by
// its change over the period shown; the pill beside it gives the current level).
export const SIDEWAYS_POINTS = 5;
export function scoreTone(values) {
  const v = (values || []).filter((x) => x != null && isFinite(x));
  if (v.length < 2) return "";
  const d = v[v.length - 1] - v[0];
  return Math.abs(d) < SIDEWAYS_POINTS ? "warn" : d > 0 ? "good" : "bad";
}
