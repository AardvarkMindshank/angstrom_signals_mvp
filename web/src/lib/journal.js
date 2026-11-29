// 📔 The Journal's data (29 Nov 2026): the member's own days (journal_days) and their trades by day, in the member's
// own time zone (a trade closed at 02:00 in Bangkok belongs to that Bangkok day, not the day before in UTC).
import { supabase, me } from "./supabase.js";
import { TRADE_COLS } from "./api.js";

const must = ({ data, error }) => { if (error) throw error; return data; };

export { dayIn, todayIn, shiftDay, weekdayOf, mondayOf, monthStart, monthDays, isDay } from "./days.js";
import { dayIn, shiftDay } from "./days.js";

// ---- the member's days ---------------------------------------------------------------------------------------------
export const PLAN_MAX = 8;
export const blankDay = (day) => ({ day, mood: null, plan: [], tags: [], note: "", checked_in_at: null });

export async function journalDays(from, to) {
  const rows = must(await supabase.from("journal_days").select("day,mood,plan,tags,note,checked_in_at,updated_at")
    .gte("day", from).lte("day", to).order("day")) || [];
  return Object.fromEntries(rows.map((r) => [r.day, { ...blankDay(r.day), ...r, plan: Array.isArray(r.plan) ? r.plan : [] }]));
}

export async function saveJournalDay(row, checkingIn) {
  const u = await me();
  const plan = (row.plan || []).filter((p) => p && String(p.t || "").trim()).slice(0, PLAN_MAX)
    .map((p) => ({ t: String(p.t).trim().slice(0, 160), s: ["k", "p", "n"].includes(p.s) ? p.s : null }));
  const body = { user_id: u.user.id, day: row.day, mood: row.mood || null, plan, tags: (row.tags || []).slice(0, 12),
    note: String(row.note || "").slice(0, 4000), updated_at: new Date().toISOString() };
  if (checkingIn) body.checked_in_at = row.checked_in_at || new Date().toISOString();
  const got = must(await supabase.from("journal_days").upsert(body, { onConflict: "user_id,day" }).select("day,mood,plan,tags,note,checked_in_at,updated_at"));
  return { ...blankDay(row.day), ...((got || [])[0] || body) };
}

// ---- trades by day -------------------------------------------------------------------------------------------------
const TRIP = TRADE_COLS;              // the Trade log's own columns, so a trade opens in the same trade card
const OPEN = "id,connection_id,position_id,asset_key,asset_class,name,symbol,direction,opened_at,entry_price,current_price,invested_usd,pnl_usd,copied";

// Every trade opened or closed between two days (inclusive, in the zone), and positions still open that were opened
// then, grouped by day: { "2026-11-26": { opened: [...], closed: [...] } }. A trade opened and closed the same day is in
// both lists. Rewards (staking payouts) are left out.
export async function tradesByDay(from, to, zone) {
  const lo = new Date(shiftDay(from, -1) + "T00:00:00Z").toISOString(), hi = new Date(shiftDay(to, 2) + "T00:00:00Z").toISOString();
  const [trips, open] = await Promise.all([
    supabase.from("trade_round_trips").select(TRIP).eq("reward", false)
      .or(`and(opened_at.gte.${lo},opened_at.lt.${hi}),and(closed_at.gte.${lo},closed_at.lt.${hi})`).limit(1000),
    supabase.from("trade_open_positions").select(OPEN).gte("opened_at", lo).lt("opened_at", hi).limit(500),
  ]);
  // Copied trades follow someone else's decisions, so the Journal leaves them out (as the Trade log's "Yours" and the
  // Review do); out.copies (not enumerated) says how many were left out.
  const out = {};
  let copies = 0;
  Object.defineProperty(out, "copies", { get: () => copies, enumerable: false });
  const slot = (d) => (out[d] = out[d] || { opened: [], closed: [] });
  const inside = (d) => d && d >= from && d <= to;
  (must(trips) || []).forEach((t) => {
    const o = dayIn(t.opened_at, zone), c = dayIn(t.closed_at, zone);
    if (t.copied) { if (inside(o) || inside(c)) copies += 1; return; }
    if (inside(o)) slot(o).opened.push({ ...t, live: false });
    if (inside(c)) slot(c).closed.push(t);
  });
  if (!open.error) (open.data || []).forEach((p) => { const o = dayIn(p.opened_at, zone); if (!inside(o)) return; if (p.copied) copies += 1; else slot(o).opened.push({ ...p, live: true }); });
  return out;
}

// The market that day: MarketNavi's daily reading (regime and trend) for some assets.
export async function readingsOn(day, keys) {
  if (!keys.length) return {};
  const rows = must(await supabase.from("readings_daily").select("asset_key,day,trend,regime").in("asset_key", keys.slice(0, 40))
    .lte("day", day).gte("day", shiftDay(day, -4)).order("day", { ascending: false })) || [];
  const out = {};
  rows.forEach((r) => { if (!out[r.asset_key]) out[r.asset_key] = r; });     // the newest reading on or just before the day
  return out;
}

// MarketNavi's daily reading for many (asset, day) pairs at once: { "Crypto|solana|2026-11-26": {trend, regime} }.
// The reading on the day, or the newest of the 4 days before it (weekends and holidays for shares).
export async function readingsAt(pairs) {
  const ok = pairs.filter((p) => p.key && p.day);
  if (!ok.length) return {};
  const keys = [...new Set(ok.map((p) => p.key))].slice(0, 80);
  const days = ok.map((p) => p.day).sort();
  const rows = must(await supabase.from("readings_daily").select("asset_key,day,trend,regime").in("asset_key", keys)
    .gte("day", shiftDay(days[0], -4)).lte("day", days[days.length - 1]).limit(10000)) || [];
  const by = {};
  rows.forEach((r) => { (by[r.asset_key] = by[r.asset_key] || []).push(r); });
  Object.values(by).forEach((l) => l.sort((a, b) => (a.day < b.day ? 1 : -1)));
  const out = {};
  ok.forEach(({ key, day }) => { const r = (by[key] || []).find((x) => x.day <= day && x.day >= shiftDay(day, -4)); if (r) out[`${key}|${day}`] = r; });
  return out;
}

// The member's own open positions for some platforms (all when scope is "all"), newest first.
export async function openPositions(scope, whose) {
  let q = supabase.from("trade_open_positions").select(OPEN).order("opened_at", { ascending: false }).limit(500);
  if (scope && scope !== "all") q = q.eq("connection_id", scope);
  if (whose === "own") q = q.eq("copied", false);
  if (whose === "copied") q = q.eq("copied", true);
  return (must(await q) || []).map((p) => ({ ...p, live: true }));
}

// ---- the Journal's reviews (journal_review.py writes them) ----------------------------------------------------------
export async function journalReviews() {
  return must(await supabase.from("trade_reviews").select("week_start,scope,review,created_at").like("scope", "journal:%")
    .order("week_start", { ascending: false }).limit(60)) || [];
}
// Ask for a week's or month's review; the background worker writes it within a few minutes.
export async function askJournalReview(kind, start, zone, language) {
  const u = await me();
  must(await supabase.from("trade_reviews").upsert({ user_id: u.user.id, week_start: start, scope: `journal:${kind}`, language: language || "en",
    review: { pending: true, zone: zone || "UTC" } }, { onConflict: "user_id,week_start,scope" }));
}
