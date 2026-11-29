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

// Continuous colour (29 Nov 2026): instead of five steps, a pill's colour slides smoothly from deep red through amber
// to deep green as the number moves. The five step colours above are the anchors: Trend, Stretch and Flow at −100, −50,
// 0, +50, +100; sentiment (whose strong steps start at ±40) at −70, −35, 0, +35, +70. The fill deepens steadily away
// from 0, so a bigger number always looks stronger. Day and night colours both.
const ANCHORS = {
  day: { fg: [[127, 29, 29, 1], [185, 28, 28, 1], [180, 83, 9, 1], [21, 128, 61, 1], [20, 83, 45, 1]],
    bg: [[252, 165, 165, 1], [254, 202, 202, 1], [254, 243, 199, 1], [187, 247, 208, 1], [134, 239, 172, 1]] },
  night: { fg: [[254, 226, 226, 1], [252, 165, 165, 1], [252, 211, 77, 1], [134, 239, 172, 1], [220, 252, 231, 1]],
    bg: [[239, 68, 68, 0.45], [239, 68, 68, 0.26], [245, 158, 11, 0.18], [34, 197, 94, 0.26], [34, 197, 94, 0.45]] },
};
const mix = (stops, t) => {                     // t from 0 (most negative) to 1 (most positive)
  const x = Math.max(0, Math.min(1, t)) * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(x)), f = x - i;
  const c = stops[i].map((a, k) => a + (stops[i + 1][k] - a) * f);
  return `rgba(${Math.round(c[0])}, ${Math.round(c[1])}, ${Math.round(c[2])}, ${c[3].toFixed(2)})`;
};
export function pillColours(v, kind = "read") {
  if (v == null || !isFinite(v)) return null;
  const span = kind === "sent" ? 70 : 100;
  const t = (Math.max(-span, Math.min(span, v)) + span) / (2 * span);
  return { "--pfg": mix(ANCHORS.day.fg, t), "--pbg": mix(ANCHORS.day.bg, t), "--pfgn": mix(ANCHORS.night.fg, t), "--pbgn": mix(ANCHORS.night.bg, t) };
}
