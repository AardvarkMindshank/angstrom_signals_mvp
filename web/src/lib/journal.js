// 📔 The Journal's data (29 Nov 2026): the member's own days (journal_days) and their trades by day, in the member's
// own time zone (a trade closed at 02:00 in Bangkok belongs to that Bangkok day, not the day before in UTC).
import { supabase, me } from "./supabase.js";
import { TRADE_COLS } from "./api.js";
import { rows, save } from "./store.js";

const must = ({ data, error }) => { if (error) throw error; return data; };

export { dayIn, todayIn, shiftDay, weekdayOf, mondayOf, monthStart, monthDays, isDay, tradingDay, journaled, checkedIn, hasCourse, lastTradingDay, streak } from "./days.js";
import { dayIn, shiftDay } from "./days.js";

// ---- the member's days ---------------------------------------------------------------------------------------------
export const PLAN_MAX = 8;
export const blankDay = (day) => ({ day, mood: null, plan: [], tags: [], note: "", checked_in_at: null, traded: null });
const COLS = "day,mood,plan,tags,note,checked_in_at,updated_at";
// "traded" (the member's own "I traded" / "I didn't trade") needs sql/2026-12-31_journal_trading_days.sql; until it has
// run, the Journal reads and saves days without it.
let tradedCol = true;

export async function journalDays(from, to) {
  const ask = (cols) => supabase.from("journal_days").select(cols).gte("day", from).lte("day", to).order("day");
  let got = tradedCol ? await ask(COLS + ",traded") : { error: true };
  if (got.error) { got = await ask(COLS); if (!got.error) tradedCol = false; }
  const rows = must(got) || [];
  return Object.fromEntries(rows.map((r) => [r.day, { ...blankDay(r.day), ...r, plan: Array.isArray(r.plan) ? r.plan : [] }]));
}

// What the member changed on a day: "before" is the day as the page showed it, "after" what they made of it. Only that is written, on the
// day as stored now (lib/store.js save): a point added on a phone never wipes a check-in made on a computer (1 Jan 2027).
const tidy = (row) => ({ mood: row.mood || null, tags: (row.tags || []).slice(0, 12), note: String(row.note || "").slice(0, 4000),
  plan: (row.plan || []).filter((p) => p && String(p.t || "").trim()).slice(0, PLAN_MAX).map((p) => ({ t: String(p.t).trim().slice(0, 160), s: ["k", "p", "n"].includes(p.s) ? p.s : null })),
  ...(tradedCol ? { traded: row.traded === true || row.traded === false ? row.traded : null } : {}) });
export async function saveJournalDay(before, after, checkingIn) {
  const at = new Date().toISOString();
  const got = await save("journal_days", { day: after.day }, tidy(before), tidy(after), { cols: COLS + (tradedCol ? ",traded" : ""),
    always: checkingIn ? { checked_in_at: before.checked_in_at || at } : undefined });
  return { ...blankDay(after.day), ...got };
}

// ---- trades by day -------------------------------------------------------------------------------------------------
const TRIP = TRADE_COLS;              // the Trade log's own columns, so a trade opens in the same trade card
const OPEN = "id,connection_id,position_id,asset_key,asset_class,name,symbol,direction,opened_at,entry_price,current_price,invested_usd,pnl_usd,copied,leverage";

// An open staking reward or airdrop (tradelog.is_reward's rule, as journal_waypoints.reward_position): a small
// unleveraged crypto buy in a coin eToro stakes, credited in the first two weeks of a month, or an airdropped coin.
const STAKING = new Set(["ADA", "SOL", "TRX", "DOT", "ETH", "ALGO", "ATOM", "XTZ", "AVAX", "NEAR", "POL", "MATIC", "ADA.X"]);
const AIRDROPS = new Set(["LUNA2", "LUNA", "LUNC", "FLR", "SGB"]);
export function rewardPosition(p) {
  if ((p.asset_class || "crypto") !== "crypto" || (p.leverage || 1) !== 1 || p.direction === "short") return false;
  const usd = Number(p.invested_usd || 0);
  if (!usd || usd >= 25) return false;
  const sym = String(p.symbol || "").toUpperCase();
  if (AIRDROPS.has(sym)) return true;
  const at = new Date(p.opened_at);
  return STAKING.has(sym) && !isNaN(at) && at.getUTCDate() <= 14;
}
// tradesByDay's answer as tradingDay() wants it: did the member open or close a trade of their own that day?
export const tradedOn = (trades) => (d) => !!(trades[d] && (trades[d].opened.length || trades[d].closed.length));

// Every trade opened or closed between two days (inclusive, in the zone), and positions still open that were opened
// then, grouped by day: { "2026-11-26": { opened: [...], closed: [...] } }. A trade opened and closed the same day is in
// both lists. Rewards (staking payouts) are left out.
export async function tradesByDay(from, to, zone) {
  const lo = new Date(shiftDay(from, -1) + "T00:00:00Z").toISOString(), hi = new Date(shiftDay(to, 2) + "T00:00:00Z").toISOString();
  // Copied trades follow someone else's decisions, so the Journal leaves them out (as the Trade log's "Yours" and the
  // Review do), and asks only for the member's own: a copy account closes thousands a month, which would otherwise
  // push their own past the row limit (1 Dec 2026). out.copies (not enumerated) says whether any were left out.
  const span = `and(opened_at.gte.${lo},opened_at.lt.${hi}),and(closed_at.gte.${lo},closed_at.lt.${hi})`;
  const [trips, open, copied] = await Promise.all([
    supabase.from("trade_round_trips").select(TRIP).eq("reward", false).not("copied", "is", true).or(span).order("closed_at").limit(5000),
    supabase.from("trade_open_positions").select(OPEN).gte("opened_at", lo).lt("opened_at", hi).limit(2000),
    supabase.from("trade_round_trips").select("id", { count: "exact", head: true }).eq("copied", true).or(span),
  ]);
  const out = {};
  must(copied);
  let copies = copied.count || 0;
  Object.defineProperty(out, "copies", { get: () => copies, enumerable: false });
  const slot = (d) => (out[d] = out[d] || { opened: [], closed: [] });
  const inside = (d) => d && d >= from && d <= to;
  (must(trips) || []).forEach((t) => {
    const o = dayIn(t.opened_at, zone), c = dayIn(t.closed_at, zone);
    if (t.copied) return;
    if (inside(o)) slot(o).opened.push({ ...t, live: false });
    if (inside(c)) slot(c).closed.push(t);
  });
  (must(open) || []).forEach((p) => { const o = dayIn(p.opened_at, zone); if (!inside(o)) return; if (p.copied) copies += 1; else if (!rewardPosition(p)) slot(o).opened.push({ ...p, live: true }); });
  return out;
}

// Trades held at any point from `from` to `to` (their own: no copies or rewards), for the Overview's trades chart
// (7 Dec 2026): closed trades that overlapped the span and every position still open, however long ago it was opened.
export async function heldBetween(from, to, zone) {
  const lo = new Date(shiftDay(from, -1) + "T00:00:00Z").toISOString(), hi = new Date(shiftDay(to, 2) + "T00:00:00Z").toISOString();
  const [trips, open] = await Promise.all([
    supabase.from("trade_round_trips").select(TRIP).eq("reward", false).not("copied", "is", true)
      .lt("opened_at", hi).gte("closed_at", lo).order("closed_at", { ascending: false }).limit(2000),
    supabase.from("trade_open_positions").select(OPEN).lt("opened_at", hi).limit(2000),
  ]);
  const out = [];
  (must(trips) || []).forEach((t) => {
    const o = dayIn(t.opened_at, zone), c = dayIn(t.closed_at, zone);
    if (!t.copied && o <= to && c >= from) out.push({ ...t, live: false, day: o });
  });
  (must(open) || []).forEach((p) => {
    const o = dayIn(p.opened_at, zone);
    if (!p.copied && !rewardPosition(p) && o <= to) out.push({ ...p, live: true, day: o });
  });
  return out;
}

// Positions the member held at some point during `day` (their own: no copies or rewards), whether or not opened or
// closed that day: closed trades that spanned it and positions still open that were opened by its end.
export async function heldOn(day, zone) {
  const lo = new Date(shiftDay(day, -1) + "T00:00:00Z").toISOString(), hi = new Date(shiftDay(day, 2) + "T00:00:00Z").toISOString();
  const [trips, open] = await Promise.all([
    supabase.from("trade_round_trips").select("asset_key,name,symbol,opened_at,closed_at").eq("reward", false).not("copied", "is", true)
      .lt("opened_at", hi).gte("closed_at", lo).limit(2000),
    supabase.from("trade_open_positions").select(OPEN).lt("opened_at", hi).limit(2000),
  ]);
  const out = [];
  (must(trips) || []).forEach((t) => { if (dayIn(t.opened_at, zone) <= day && dayIn(t.closed_at, zone) >= day) out.push(t); });
  (must(open) || []).forEach((p) => { if (!p.copied && !rewardPosition(p) && dayIn(p.opened_at, zone) <= day) out.push(p); });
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
  const demo = scope === "demo";                      // the eToro demo account's (demo_open_positions)
  let q = supabase.from(demo ? "demo_open_positions" : "trade_open_positions").select(OPEN).order("opened_at", { ascending: false }).limit(500);
  if (scope && scope !== "all" && !demo) q = q.eq("connection_id", scope);
  if (whose === "own") q = q.eq("copied", false);
  if (whose === "copied") q = q.eq("copied", true);
  return (must(await q) || []).map((p) => ({ ...p, live: true, demo }));
}

// When the newest ready Journal review was written (for the "new review" dot on the Review tab), or null.
export async function latestReviewAt() {
  // only the fields needed (the reviews themselves are large); the newest written among the ready ones
  const rows = must(await supabase.from("trade_reviews").select("created_at,pending:review->pending,empty:review->empty,written_at:review->>written_at")
    .like("scope", "journal:%").order("week_start", { ascending: false }).limit(60)) || [];
  const at = rows.filter((x) => !x.pending && !x.empty).map((x) => x.written_at || x.created_at).sort();
  return at.length ? at[at.length - 1] : null;
}

// ---- the Journal's reviews (journal_review.py writes them) ----------------------------------------------------------
export async function journalReviews() {
  return must(await supabase.from("trade_reviews").select("week_start,scope,review,created_at").like("scope", "journal:%")
    .order("week_start", { ascending: false }).limit(60)) || [];
}

// 💼 The portfolio's value at each day's close between two days (UTC dates; portfolio_daily.py works them out after
// each sync): [{ day, value_usd, paid_usd, positions, unpriced, by_platform, by_asset }]. [] until the SQL is run.
export async function portfolioDays(from, to) {
  const got = await rows(supabase.from("portfolio_daily").select("day,value_usd,paid_usd,positions,unpriced,by_platform,by_asset")
    .gte("day", from).lte("day", to).order("day").limit(400));
  return got.map((x) => ({ ...x, day: String(x.day).slice(0, 10), value_usd: Number(x.value_usd), paid_usd: Number(x.paid_usd) }));
}

// The open positions' value now (today's point, still moving), as the Trade log shows it: { value, paid, n }.
export async function portfolioNow() {
  const own = (await rows(supabase.from("trade_open_positions").select("asset_class,symbol,direction,opened_at,invested_usd,value_usd,leverage,copied").limit(5000))).filter((p) => !p.copied && !rewardPosition(p));
  if (!own.length) return null;
  const n = (v) => Number(v || 0);
  return { value: own.reduce((s, p) => s + n(p.value_usd != null ? p.value_usd : p.invested_usd), 0), paid: own.reduce((s, p) => s + n(p.invested_usd), 0), n: own.length };
}
