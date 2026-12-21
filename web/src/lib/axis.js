// A simple price axis (Angus, 21 Dec 2026: "the simple chart must have a vertical axis; keep it simple"): about four
// round prices across the chart's range, and how to write them ($ and as few decimals as the step needs).
export function niceTicks(lo, hi, count = 4) {
  if (!(hi > lo)) return [];
  const raw = (hi - lo) / count, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toPrecision(12));
  return out.map((v) => ({ v, step }));
}
export function tickText(v, step, dollar = true) {
  const d = Math.max(0, Math.min(8, -Math.floor(Math.log10(step) + 1e-9) + (step / 10 ** Math.floor(Math.log10(step)) === 2.5 ? 1 : 0)));
  return (dollar ? "$" : "") + v.toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
}
