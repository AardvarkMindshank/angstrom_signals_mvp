// Sentiment colours and words, one rule for the whole app (29 Nov 2026), as the classic app had them
// (score_colours.py): the shown score −100..+100 in five steps. Strongly positive from +40, positive from +6, mixed
// from −6 to +5, negative down to −40, strongly negative below. The words under a score: bullish coverage from +20,
// mildly bullish from +6, mixed, mildly bearish down to −20, bearish below. Used for assets and markets alike.
export function sentStep(v) {
  if (v == null || !isFinite(v)) return "s-none";
  if (v >= 40) return "s-sup";
  if (v >= 6) return "s-up";
  if (v >= -6) return "s-mix";
  if (v >= -40) return "s-down";
  return "s-sdown";
}

// Trend, Stretch and Flow (−100..+100) on the same five colour steps, at the lines their words use: a trend from ±20,
// a strong one from ±50; in between is mixed (amber, as sideways is elsewhere).
export function readStep(v) {
  if (v == null || !isFinite(v)) return "s-none";
  if (v >= 50) return "s-sup";
  if (v >= 20) return "s-up";
  if (v > -20) return "s-mix";
  if (v > -50) return "s-down";
  return "s-sdown";
}
