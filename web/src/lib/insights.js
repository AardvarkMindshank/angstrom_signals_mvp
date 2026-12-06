// 🔎 Pure helpers for the asset-insight cards (6 Dec 2026, the "New asset insights" mock-ups). The data comes from
// asset_insights (asset_insights.py, the background worker); everything here is arithmetic on it, so it can be tested.

const DAY = 864e5;
const isoDay = (t) => new Date(t).toISOString().slice(0, 10);

// Past reports with a result, oldest first (the last eight).
export const reportsDone = (ins) => ((ins && ins.earnings) || []).filter((r) => r.actual != null).slice(-8);

export function median(xs) {
  const v = xs.filter((x) => x != null && isFinite(x)).sort((a, b) => a - b);
  if (!v.length) return null;
  const k = v.length;
  return k % 2 ? v[(k - 1) / 2] : (v[k / 2 - 1] + v[k / 2]) / 2;
}

// The usual size of the move the day after a report (the median of the last eight, either way). Needs three.
export function typicalMove(ins) {
  const m = reportsDone(ins).map((r) => r.move).filter((v) => v != null).map(Math.abs);
  return m.length >= 3 ? median(m) : null;
}

// The last year of daily bars: low and high with their dates, where the price sits (0..1), and the band holding the
// middle half of the closes ("where the price spent most of the year").
export function yearRange(bars, price, now = Date.now()) {
  const since = isoDay(now - 365 * DAY);
  const yr = (bars || []).filter((b) => b && b.t >= since && b.h != null && b.l != null);
  if (yr.length < 60) return null;
  let lo = yr[0], hi = yr[0];
  for (const b of yr) { if (b.l < lo.l) lo = b; if (b.h > hi.h) hi = b; }
  const p = price ?? yr[yr.length - 1].c;
  const span = hi.h - lo.l;
  if (!(span > 0) || p == null) return null;
  const closes = yr.map((b) => b.c).filter((c) => c != null).sort((a, b) => a - b);
  const q = (f) => closes[Math.min(closes.length - 1, Math.max(0, Math.round(f * (closes.length - 1))))];
  const at = (v) => Math.max(0, Math.min(1, (v - lo.l) / span));
  return { low: lo.l, lowDay: lo.t, high: hi.h, highDay: hi.t, price: p, pos: at(p), band: [at(q(0.25)), at(q(0.75))],
    belowHigh: (1 - p / hi.h) * 100, aboveLow: (p / lo.l - 1) * 100 };
}

// Where the price sits between the all-time low and high on a log scale (0..1), and the rise needed for a new high.
export function athSpot(price, ath, atl) {
  if (!price || !ath || !atl || ath <= atl) return null;
  const pos = Math.log(price / atl) / Math.log(ath / atl);
  return { pos: Math.max(0, Math.min(1, pos)), times: ath / price, off: (price / ath - 1) * 100 };
}

// Fully diluted value against market value: green under 1.3×, amber to 2×, red above.
export function dilutionFlag(mcap, fdv) {
  if (!mcap || !fdv) return null;
  const x = fdv / mcap;
  return { ratio: x, level: x < 1.3 ? "low" : x <= 2 ? "some" : "high" };
}

// The share of the supply already out: of the cap where there is one, otherwise of the total.
export function circulatingShare(supply) {
  const s = supply || {};
  const of = s.max || s.total;
  if (!s.circulating || !of) return null;
  return Math.max(0, Math.min(1, s.circulating / of));
}

export const RATING_TONE = { strong_buy: "good", buy: "good", hold: "", underperform: "bad", sell: "bad", strong_sell: "bad" };

// Ratings counted from the newest month of the trend (strong buy … strong sell).
export function ratingSplit(trend) {
  const t = (trend || []).find((r) => r.period === "0m") || (trend || [])[0];
  if (!t) return null;
  const parts = [t.sb, t.b, t.h, t.s, t.ss].map((v) => v || 0);
  const total = parts.reduce((a, b) => a + b, 0);
  return total ? { parts, total } : null;
}

// Upgrades, downgrades and the average change in price targets over the last `days`.
export function analystMoves(actions, days = 30, now = Date.now()) {
  const since = isoDay(now - days * DAY);
  const recent = (actions || []).filter((a) => String(a.date || "") >= since);
  const moves = recent.filter((a) => a.pt && a.prior_pt).map((a) => (a.pt / a.prior_pt - 1) * 100);
  return { up: recent.filter((a) => a.action === "up").length, down: recent.filter((a) => a.action === "down").length,
    target: moves.length ? moves.reduce((a, b) => a + b, 0) / moves.length : null, count: recent.length };
}

// The newest cluster of open-market buys: two or more insiders buying within 14 days, in the last 120 days.
export function insiderCluster(insiders, now = Date.now()) {
  const since = isoDay(now - 120 * DAY);
  const buys = (insiders || []).filter((i) => i.kind === "buy" && String(i.date || "") >= since).sort((a, b) => (a.date < b.date ? 1 : -1));
  for (let i = 0; i < buys.length; i++) {
    const end = buys[i].date, start = isoDay(new Date(end + "T12:00:00Z").getTime() - 14 * DAY);
    const run = buys.filter((b) => b.date <= end && b.date >= start);
    const people = new Set(run.map((b) => b.name));
    if (people.size >= 2) {
      const days = run.map((b) => b.date).sort();
      return { people: people.size, roles: [...new Set(run.map((b) => b.role).filter(Boolean))].slice(0, 3),
        value: run.reduce((a, b) => a + (b.value || 0), 0), from: days[0], to: days[days.length - 1],
        span: Math.round((new Date(days[days.length - 1]) - new Date(days[0])) / DAY) + 1 };
    }
  }
  return null;
}

// How far down the "low → high" squeeze scale a reading sits, and its word.
export const squeezeWord = (v) => (v == null ? null : v >= 70 ? "high" : v >= 40 ? "elevated" : "low");

// The expected move for a period from an annualised implied volatility (Deribit's DVOL): DVOL × √(days / 365).
export const volMove = (dvol, days) => (dvol ? dvol * Math.sqrt(days / 365) : null);
export const dvolWord = (v) => (v == null ? null : v >= 80 ? "stormy" : v >= 60 ? "lively" : v >= 40 ? "usual" : "calm");
