// Assets: what the search finds and what an asset page reads. Everything comes from the same shared tables the classic
// app and the background worker fill (asset_market, the crypto and equity universes, readings_daily, tides_daily),
// so every number matches the rest of MarketNavi. Member rows (alerts, trades, watchlists) go through the row rules.
import { supabase, me } from "./supabase.js";
import { cfSearchList, cfOf } from "./markets.js";

const must = ({ data, error }) => { if (error) throw error; return data; };
const once = (fn) => { let p = null; const get = () => (p = p || fn().catch((e) => { p = null; throw e; })); get.reset = () => { p = null; }; return get; };

export const keyFor = (kind, id) => `${kind === "crypto" ? "Crypto" : "Stock"}|${id}`;
export const parseKey = (key) => {
  const [k, id] = String(key || "").split("|");
  return k && id ? { kind: k === "Crypto" ? "crypto" : "equity", id } : null;
};

// ---- the search's list of assets ---------------------------------------------------------------------------------

export const universe = once(async () => {
  const [c, e] = await Promise.all([
    supabase.from("crypto_universe").select("coin_id,symbol,name,rank,pair").eq("included", true).order("rank").limit(1000),
    supabase.from("equity_universe").select("ticker,name,sector,rank").eq("included", true).order("rank").limit(1000),
  ]);
  const crypto = (c.data || []).map((r) => ({ key: keyFor("crypto", r.coin_id), kind: "crypto", id: r.coin_id, symbol: r.symbol,
    // Only a real Binance pair: a coin priced from Yahoo is stored as "yahoo:XMR-USD", which was shown on its page as
    // "Binance yahoo:XMR-USD" and asked of Binance for its hourly candles (25 Dec 2026).
    name: r.name, rank: r.rank, pair: String(r.pair || "").startsWith("yahoo:") ? null : r.pair }));
  const equity = (e.data || []).map((r) => ({ key: keyFor("equity", r.ticker), kind: "equity", id: r.ticker, symbol: r.ticker,
    name: r.name, rank: r.rank, sector: r.sector }));
  return [...crypto, ...cfSearchList(), ...equity.filter((a) => !cfOf(a.id))];
});

export const watchlists = once(async () => {
  const u = await me();
  if (!u || !u.user) return { crypto: {}, equity: {} };
  const rows = must(await supabase.from("user_preferences").select("crypto_watchlist,stock_watchlist").eq("user_id", u.user.id).limit(1)) || [];
  return { crypto: (rows[0] && rows[0].crypto_watchlist) || {}, equity: (rows[0] && rows[0].stock_watchlist) || {} };
});

const norm = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

// Best matches first: exact symbol, then symbol or name starting with the words, then containing them; watched and
// larger assets break ties.
export function match(list, typed, watched, limit = 8) {
  const q = norm(typed).trim();
  if (!q) return [];
  const scored = [];
  for (const a of list) {
    const s = norm(a.symbol), n = norm(a.name);
    let score = 0;
    if (s === q) score = 100; else if (n === q) score = 95;
    else if (s.startsWith(q)) score = 80; else if (n.startsWith(q)) score = 70;
    else if (n.split(/[\s.-]+/).some((w) => w.startsWith(q))) score = 60;
    else if (q.length >= 3 && n.includes(q)) score = 40;
    if (!score) continue;
    if (watched.has(a.key)) score += 15;
    score -= Math.min(10, (a.rank || 999) / 100);
    scored.push([score, a]);
  }
  return scored.sort((x, y) => y[0] - x[0]).slice(0, limit).map((x) => x[1]);
}

// ---- one asset ---------------------------------------------------------------------------------------------------

const rows = new Map();
const ROW = "asset_key,kind,asset_id,closes,prices,prices_updated_at,readings,sentiment_score,sentiment_report,"
  + "sentiment_updated_at,logo_url,market_cap,market_rank,next_earnings,liq_levels,liq_updated_at";

// Kept 4 minutes (11 Dec 2026: kept for the whole visit, an open asset page showed prices from hours before).
const ROW_MS = 4 * 60000;
const rowAt = new Map();

export function asset(key, { fresh = false } = {}) {
  if (fresh || !rows.has(key) || Date.now() - (rowAt.get(key) || 0) > ROW_MS) {
    rowAt.set(key, Date.now());
    rows.set(key, supabase.from("asset_market").select(ROW).eq("asset_key", key).limit(1)
      .then((r) => (must(r) || [])[0] || null).catch((e) => { rows.delete(key); throw e; }));
  }
  return rows.get(key);
}

// Light rows for the search's top hit and the watchlist list: price, change, logo, readings.
export async function brief(keys) {
  if (!keys.length) return {};
  const got = must(await supabase.from("asset_market").select("asset_key,closes,logo_url,readings").in("asset_key", keys)) || [];
  const out = {};
  got.forEach((r) => {
    const f = (r.readings && r.readings.fields) || {};
    const c = (r.closes || []).filter((x) => x != null);
    out[r.asset_key] = { logo: r.logo_url, price: f.latest_price ?? c[c.length - 1], change: f.change_1d,
      trend: f.trend, stretch: f.stretch, flow: f.flow };
  });
  return out;
}

// Just the logos for a set of asset keys (the Trade Log's tables, 29 Nov 2026): one small request, kept for the visit.
const logoCache = {};
export async function logos(keys) {
  const need = [...new Set(keys.filter((k) => k && !(k in logoCache)))].slice(0, 200);
  if (need.length) {
    const got = must(await supabase.from("asset_market").select("asset_key,logo_url").in("asset_key", need)) || [];
    need.forEach((k) => { logoCache[k] = null; });
    got.forEach((r) => { logoCache[r.asset_key] = r.logo_url || null; });
  }
  return Object.fromEntries(keys.filter(Boolean).map((k) => [k, logoCache[k] || null]));
}

export async function readingsHistory(key, days = 120) {
  const since = new Date(Date.now() - days * 864e5).toISOString().slice(0, 10);
  return must(await supabase.from("readings_daily").select("day,trend,stretch,flow,regime").eq("asset_key", key)
    .gte("day", since).order("day")) || [];
}

// 🌊 The Tide for the asset page, from the same live reading as Snapshot and Tides (tides_snapshots, made through the
// day), in the shape of a finished day's row (tides_daily). It used to read only the last finished day, so it could
// say "Neither" while Snapshot said "headwind" (Angus, 4 Dec 2026). The finished day is the fallback.
const HELP = 0.2;           // tides_history.HELP: beyond ±0.2 a current is helping or hurting
export function liveTide(b) {
  if (!b || !b.tide || b.tide.status !== "ok") return null;
  const w = b.winds || {}, row = {
    day: String(b.computed_at || "").slice(0, 10), tide: b.tide.label, tide_held: b.tide.held_days, tide_since: b.tide.since,
    sea: b.sea && b.sea.status === "ok" ? b.sea.state : null,
    wind_crypto: w.crypto ? w.crypto.wind : null, wind_equity: w.equity ? w.equity.wind : null,
  };
  Object.entries(b.currents || {}).forEach(([k, c]) => {
    if (!c || c.status !== "ok" || c.contribution == null) return;
    row[k + "_contrib"] = c.contribution;
    row[k + "_effect"] = c.contribution > HELP ? "helping" : c.contribution < -HELP ? "hurting" : "neutral";
  });
  return row;
}
export const tide = once(async () => {
  try {
    const r = must(await supabase.from("tides_snapshots").select("body").order("computed_at", { ascending: false }).limit(1)) || [];
    const row = liveTide(r[0] && r[0].body);
    if (row) return row;
  } catch (e) { /* the finished day below */ }
  return (((must(await supabase.from("tides_daily").select("day,body").order("day", { ascending: false }).limit(1)) || [])[0]) || {}).body || null;
});

// Max pain for the next expiry after today (as the classic app opens it): the latest snapshot's rows, one per expiry,
// and of those the soonest expiry not yet past (5 Dec 2026: the latest row alone could be yesterday's expiry).
export async function maxPain(key) {
  try {
    const rows = must(await supabase.from("options_pain").select("recorded_at,expiry,spot,max_pain,call_oi,put_oi,strikes,source")
      .eq("asset_key", key).order("recorded_at", { ascending: false }).limit(20)) || [];
    if (!rows.length) return null;
    const today = new Date().toISOString().slice(0, 10);
    const latest = rows.filter((r) => String(r.recorded_at).slice(0, 10) === String(rows[0].recorded_at).slice(0, 10));
    const ahead = rows.filter((r) => String(r.expiry) >= today).sort((a, b) => String(a.expiry).localeCompare(String(b.expiry))
      || String(b.recorded_at).localeCompare(String(a.recorded_at)));
    return ahead[0] || latest[0];
  } catch (e) { return null; }
}

// 💵 A stock's dividend facts (asset_market.dividend, kept by the worker from Yahoo; 6 Dec 2026). Read on its own, so a
// missing column (before sql/2027-01-08_dividends.sql) never stops the asset page.
export async function dividendOf(assetKey) {
  try {
    const { data, error } = await supabase.from("asset_market").select("dividend").eq("asset_key", assetKey).limit(1);
    return error ? null : ((data && data[0] && data[0].dividend) || null);
  } catch (e) { return null; }
}

// 🔎 Asset insights (6 Dec 2026, the "New asset insights" mock-ups): the extra facts the worker keeps for watched and
// funnel assets (asset_insights.py): links, the 52-week range, analysts, director dealings, earnings reactions, the
// expected move, ownership and short interest; for coins the links, all-time high and supply. "market:crypto" holds
// the crypto sectors and trending coins. Null when not looked up yet (or before sql/2027-01-09_asset_insights.sql).
export async function insightsOf(assetKey) {
  try {
    const { data, error } = await supabase.from("asset_insights").select("data,checked_at").eq("asset_key", assetKey).limit(1);
    return error || !data || !data[0] ? null : { ...data[0].data, checked_at: data[0].checked_at };
  } catch (e) { return null; }
}

// The new readings, one row a day (insight_readings), oldest first.
export async function insightReadings(assetKey, days = 120) {
  try {
    const { data, error } = await supabase.from("insight_readings").select("*").eq("asset_key", assetKey)
      .order("day", { ascending: false }).limit(days);
    return error ? [] : (data || []).reverse();
  } catch (e) { return []; }
}

export async function earningsHistory(ticker) {
  try {
    const today = new Date().toISOString().slice(0, 10);       // past reports only (the table also holds the next one)
    return must(await supabase.from("earnings_history").select("report_date").eq("ticker", ticker).lt("report_date", today)
      .order("report_date", { ascending: false }).limit(8)) || [];
  } catch (e) { return []; }
}

// ---- the member's own rows for one asset ---------------------------------------------------------------------------

export async function alerts(id) {
  try {
    return must(await supabase.from("user_notifications").select("id,alert_type,message,created_at,is_read")
      .eq("asset_symbol", id).order("created_at", { ascending: false }).limit(30)) || [];
  } catch (e) { return []; }
}

export async function trades(key) {
  try {
    return must(await supabase.from("trade_round_trips").select("id,opened_at,closed_at,direction,net_result_usd,result_pct,copied,reward,connection_id,invested_usd,leverage")
      .eq("asset_key", key).order("closed_at", { ascending: false }).limit(200)) || [];
  } catch (e) { return []; }
}

export async function openPositions(key) {
  try {
    return must(await supabase.from("trade_open_positions").select("*").eq("asset_key", key)) || [];
  } catch (e) { return []; }
}

// ---- intraday candles (crypto) ----------------------------------------------------------------------------------
// Binance's public market-data address, read straight from the browser: no key, nothing about the member is sent.
const BINANCE = "https://data-api.binance.vision/api/v3/klines";
export async function candles(pair, interval, limit = 500) {
  const r = await fetch(`${BINANCE}?symbol=${encodeURIComponent(pair)}&interval=${interval}&limit=${limit}`);
  if (!r.ok) throw new Error("candles " + r.status);
  return (await r.json()).map((k) => ({ time: Math.floor(k[0] / 1000), open: +k[1], high: +k[2], low: +k[3], close: +k[4], volume: +k[5] }));
}

// ---- the macro calendar (written at build time from macro_calendar.py) ------------------------------------------
export const calendar = once(async () => {
  try { const r = await fetch(import.meta.env.BASE_URL + "data/calendar.json"); return r.ok ? await r.json() : []; } catch (e) { return []; }
});

// ---- how a watchlist entry is named -------------------------------------------------------------------------------
// Every coin is stored as "Name (TICKER)", e.g. "Solana (SOL)", "Aave (AAVE)"; just "XRP" when the name is exactly the
// ticker. The same rule as crypto_universe.coin_label in Python (the classic app and the worker use that one).
export function coinLabel(name, symbol) {
  const n = String(name || "").replace(/\s*\([^()]*\)\s*$/, "").trim();
  const s = String(symbol || "").trim().toUpperCase();
  if (!s) return n;
  if (!n || n === s) return s;
  return `${n} (${s})`;
}

// The name to store for an asset being added: from the search list (name and ticker), else what the page had.
export async function watchName(kind, id, fallback) {
  if (kind !== "crypto") return String(fallback || id).replace(/\s*\([^()]*\)\s*$/, "").trim() || id;
  try {
    const row = (await universe()).find((a) => a.kind === "crypto" && a.id === id);
    if (row) return coinLabel(row.name, row.symbol);
  } catch (e) { /* the list isn't to hand: the page's own name */ }
  return String(fallback || id);
}

// ---- the watchlist button -----------------------------------------------------------------------------------------
// The classic app keeps each watchlist as {id: name} on the account's preferences row; this changes one entry.
export async function setWatched(kind, id, name, on) {
  // One entry changed in place by the database (sql/2026-12-20_tradelog_autowatch.sql); before that SQL, the old way.
  const r = await supabase.rpc("watchlist_set", { p_kind: kind === "crypto" ? "crypto" : "equity", p_id: id, p_name: on ? await watchName(kind, id, name) : null });
  if (!r.error) { watchlists.reset(); return; }
  const u = await me();
  const col = kind === "crypto" ? "crypto_watchlist" : "stock_watchlist";
  const rows = must(await supabase.from("user_preferences").select(col).eq("user_id", u.user.id).limit(1)) || [];
  const list = { ...((rows[0] && rows[0][col]) || {}) };
  if (on) list[id] = await watchName(kind, id, name); else delete list[id];
  must(await supabase.from("user_preferences").update({ [col]: list }).eq("user_id", u.user.id));
  watchlists.reset();
  return list;
}

// ---- community: takes on the news mood, comments and replies (the same tables and functions as the classic app) --
const one = (r) => must(r);
export async function crowd(key) {
  try { const rows = one(await supabase.rpc("sentiment_crowd", { asset_keys: [key] })) || []; return crowdRow(rows[0]); }
  catch (e) { return { up: 0, down: 0, mine: null }; }
}
// A crowd row (sentiment_crowd, market_mood_crowd) on the shown −100..+100 scale. Own scores are stored 0..100, as
// every sentiment score is; only members who disagree give one.
export const crowdRow = (r) => {
  r = r || {};
  const sh = (x) => (x == null ? null : Math.round((+x - 50) * 2));
  return { up: +r.thumbs_up || 0, down: +r.thumbs_down || 0, mine: r.my_vote == null ? null : +r.my_vote,
    alt_count: +r.alt_count || 0, alt_avg: sh(r.alt_avg), alt_spread: r.alt_spread == null ? null : Math.round(+r.alt_spread * 2), my_alt: sh(r.my_alt) };
};
export const altStored = (alt) => (alt == null ? null : Math.max(0, Math.min(100, Math.round(alt / 2 + 50))));
export async function vote(key, at, v, alt = null) {
  const u = await me();
  if (v !== 1 && v !== -1) { one(await supabase.from("sentiment_votes").delete().eq("user_id", u.user.id).eq("asset_key", key)); return; }
  one(await supabase.from("sentiment_votes").upsert({ user_id: u.user.id, asset_key: key, sentiment_at: at, vote: v, alt_score: v === -1 ? altStored(alt) : null }, { onConflict: "user_id,asset_key" }));
}
export async function comments(key) {
  try { return one(await supabase.rpc("sentiment_comments", { asset_keys: [key] })) || []; } catch (e) { return []; }
}
export async function replies() {
  try { return one(await supabase.rpc("sentiment_replies")) || []; } catch (e) { return []; }
}
export const COMMENT_LIMIT = 160;
const clean = (s) => String(s || "").split(/\s+/).filter(Boolean).join(" ").slice(0, COMMENT_LIMIT);
export async function postComment(key, at, body, score, summary) {
  const u = await me();
  const row = { user_id: u.user.id, asset_key: key, sentiment_at: at, body: clean(body),
    created_at: new Date().toISOString(), responded_score: score, responded_summary: String(summary || "").slice(0, 220) || null };
  // One comment per member per reading (sql/2027-01-05). Until that SQL has run, the table still keys on the asset.
  const r = await supabase.from("sentiment_comments").upsert(row, { onConflict: "user_id,asset_key,sentiment_at" });
  one(r.error && r.error.code === "42P10" ? await supabase.from("sentiment_comments").upsert(row, { onConflict: "user_id,asset_key" }) : r);
}
export async function deleteNote(id, kind) { one(await supabase.rpc("delete_own_signal_message", { target_id: id, target_kind: kind })); }
export async function voteNote(id, kind, v) {
  const u = await me();
  const table = kind === "reply" ? "sentiment_reply_votes" : "sentiment_comment_votes", col = kind === "reply" ? "reply_id" : "comment_id";
  if (v !== 1 && v !== -1) { one(await supabase.from(table).delete().eq("user_id", u.user.id).eq(col, id)); return; }
  one(await supabase.from(table).upsert({ user_id: u.user.id, [col]: id, vote: v }, { onConflict: `user_id,${col}` }));
}
export async function postReply(commentId, body) {
  const u = await me();
  one(await supabase.from("sentiment_replies").insert({ user_id: u.user.id, comment_id: commentId, body: clean(body) }));
}

// ---- the member's own chart drawings (drawn in the classic app's chart) -----------------------------------------
export const drawingKey = (kind, id) => (kind === "crypto" ? `crypto:${String(id).toLowerCase()}` : `equity:${String(id).toUpperCase()}`);
export async function drawings(kind, id) {
  try {
    const u = await me();
    const rows = must(await supabase.from("chart_drawings").select("items").eq("user_id", u.user.id).eq("asset_key", drawingKey(kind, id)).limit(1)) || [];
    return (rows[0] && rows[0].items) || [];
  } catch (e) { return []; }
}
