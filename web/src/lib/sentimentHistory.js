import { supabase } from "./supabase.js";

// 📰 News sentiment over time (30 Nov 2026). Every update for the two markets ("crypto", "stock") and each asset
// (keys such as Crypto|sui) is kept in sentiment_history, stored 0..100; here it is on the −100..+100 scale shown
// everywhere. Kept for the visit, per set of keys and period.
export const shownScore = (s) => (s == null || !isFinite(Number(s)) ? null : Math.max(-100, Math.min(100, Number(s) * 2 - 100)));

const cache = new Map();
const PAGE = 1000;

// {key: [{at: ms, v, thin, n}]} oldest first. thin: coverage was thin (few independent stories); n: articles scored.
export function sentimentHistory(keys, days = 400) {
  const want = [...new Set(keys.filter(Boolean))].sort();
  const id = want.join(",") + "|" + days;
  if (!want.length) return Promise.resolve({});
  if (!cache.has(id)) {
    const since = new Date(Date.now() - days * 864e5).toISOString();
    const load = async () => {
      const out = Object.fromEntries(want.map((k) => [k, []]));
      for (let from = 0; from < 8000; from += PAGE) {
        const { data, error } = await supabase.from("sentiment_history").select("subject_key,score,recorded_at,coverage,article_ids")
          .in("subject_key", want).gte("recorded_at", since).order("recorded_at").range(from, from + PAGE - 1);
        if (error) throw error;
        (data || []).forEach((r) => {
          const v = shownScore(r.score), at = Date.parse(r.recorded_at);
          if (v != null && isFinite(at) && out[r.subject_key]) out[r.subject_key].push({ at, v, thin: r.coverage === "thin", n: (r.article_ids || []).length });
        });
        if (!data || data.length < PAGE) break;
      }
      return out;
    };
    cache.set(id, load().catch((e) => { cache.delete(id); throw e; }));
  }
  return cache.get(id);
}

// The member's own calendar day of a moment.
export const localDay = (ms) => { const d = new Date(ms); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };

// One point per day: the last update of that day (with that update's coverage and articles).
export function daily(points) {
  const out = new Map();
  (points || []).forEach((p) => out.set(localDay(p.at), { ...p, day: localDay(p.at) }));
  return [...out.values()];
}

// The score known on a day (the last one on or before it), or null.
export function onDay(points, day) {
  let got = null;
  for (const p of points || []) { if (localDay(p.at) <= day) got = p; else break; }
  return got;
}

// For candle times (unix seconds, ascending), the latest score at or before each candle's close: the next candle's
// open, the newest candle now. null before the first update.
export function stepAt(points, times) {
  const out = [];
  let j = -1;
  for (let i = 0; i < times.length; i++) {
    const end = (i + 1 < times.length ? times[i + 1] : Date.now() / 1000) * 1000;
    while (j + 1 < points.length && points[j + 1].at <= end) j++;
    out.push(j < 0 ? null : points[j].v);
  }
  return out;
}
