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
