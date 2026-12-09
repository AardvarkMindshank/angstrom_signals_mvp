// 🔗 Live mentions (8 Dec 2026): what a message names becomes a pill with the live figure beside it, worked out when
// the message is shown (nothing is stored), so it is never out of date. Four kinds:
//   asset    any coin, share, commodity or currency pair the app tracks: $SOL, SOL or NVDA in capitals, or its name
//            (Solana, Nvidia, Silver, EUR/USD)
//   tide     a Tides topic: gold, oil, inflation, the dollar, VIX, the yield curve, bond yields
//   event    the next date on the Storm warnings calendar: the Fed decision, CPI, PPI, the jobs report
//   term     an app word with a capital letter: Trend, Stretch, Flow, Sonar, Funnel
// Only the first mention of each thing in a message becomes a pill, so a long post doesn't turn into a wall of them.
import { supabase } from "./supabase.js";
import { universe, calendar } from "./assets.js";
import { T } from "./i18n.js";

// Tickers that are everyday words (or market words) count only with a $ in front.
const STOP = new Set(("A AI ALL AM AN AND ANY ARE AS AT ATH BE BIG BUY BY CAN CEO CFO CPI DD DM ETF EU EUR FED FOMO FOR GDP GO GOOD HAS HI HOLD "
  + "HOT IF IN IPO IS IT JOBS KEY LOL LOW MAX MIN NEW NFP NO NOT NOW OF OK ON ONE OR OUT PM PPI RSI SEC SO THE TO TOP UK UP US USA USD "
  + "UTC VIX WE WIN YES YOU ANY BIG FUN FAST REAL TRUE SAFE GAS OPEN LIVE LOVE MOVE CASH GOLD OIL BOND HIGH SELL LONG SHORT PUMP DUMP").split(" "));
// Names that are also ordinary words: only as $TICKER or the ticker in capitals.
const NAME_STOP = new Set(["Flow", "Near", "Gas", "Sun", "Core", "Maker", "Magic", "Render", "Hype", "One", "Target", "Block", "Gap",
  "Box", "Live", "Ice", "Rose", "Beam", "Mask", "Stacks", "Theta", "Pepe", "Bonk", "Gold", "Oil", "Global", "General", "First",
  "Union", "Energy", "Ocean", "Wave", "Moon", "Safe", "Celo", "Ankr", "Origin", "Space", "Echo", "Harmony", "Kava", "Pi"]);
const CF_NAMES = { "BZ=F": ["Brent"], "NG=F": ["Natgas"], "CL=F": ["WTI crude"], "ZS=F": ["Soybean"] };
const SUFFIX = /[,.]?\s+(inc\.?|incorporated|corp\.?|corporation|co\.?|company|ltd\.?|limited|plc|holdings?|group|n\.v\.|s\.a\.|ag|se|class [a-c]|ordinary shares?|common stock|adr|the)$/i;
export const short = (name) => { let s = String(name || "").trim(), p; do { p = s; s = s.replace(SUFFIX, "").trim(); } while (s !== p); return s; };
export const title = (s) => (s === s.toUpperCase() && s.length > 3 ? s.charAt(0) + s.slice(1).toLowerCase() : s);

// The markets on Snapshot's overview (market_overview, refreshed with every run): today's move. [phrase, case-sensitive]
const MARKETS = { spx: [["S&P 500", 1], ["S&P", 1], ["SP500", 1]], ndx: [["Nasdaq", 1], ["Nasdaq 100", 1]], dji: [["Dow Jones", 1], ["Dow", 1]],
  ftse: [["FTSE 100", 1], ["FTSE", 1], ["Footsie", 1]], dax: [["DAX", 1]], n225: [["Nikkei 225", 1], ["Nikkei", 1]], hsi: [["Hang Seng", 1]],
  gold: [["gold", 0]], oil: [["oil", 0], ["crude", 0], ["WTI", 1]], dxy: [["the dollar", 0], ["US dollar", 0], ["DXY", 1]],
  vix: [["VIX", 1], ["fear index", 0]], us10y: [["10-year yield", 0], ["10-year yields", 0], ["bond yields", 0], ["US 10-year", 0]] };
// Tides topics with no market price: the latest reading.
const TIDES = { inflation: ["inflation", "CPI"], curve: ["yield curve"], short_rates: ["2-year yield", "2-year yields", "short rates"] };
const EVENTS = { fomc: ["Fed decision", "Fed meeting", "FOMC", "rate decision", "Fed rate decision"], cpi: ["CPI day", "CPI release", "CPI report"],
  ppi: ["PPI"], jobs: ["jobs report", "payrolls", "non-farm payrolls", "NFP"] };
const TERMS = { Trend: "signals", Stretch: "signals", Flow: "signals", Sonar: "chart", Funnel: "funnels", Funnels: "funnels" };
// How an asset is named in a pill or a suggestion: "Nvidia", "Apple", "SolarEdge Technologies" (no Inc., no shouting).
export const nameOf = (a) => (a.kind === "crypto" || a.kind === "forex" ? a.name : title(short(a.name))) || a.symbol;
export const TERM_LINE = () => {
  const funnel = T("Funnel: checks a pool of assets against your Sets step by step, from long timeframes down to the hour; what's left are the matches.");
  return {
    Trend: T("Trend: price against its 50- and 200-day averages, over weeks to months, from -100 (falling) to +100 (rising)."),
    Stretch: T("Stretch: how far price has run up or down within its recent range (1 to 4 weeks). Stretched up is not a reason to sell."),
    Flow: T("Flow: whether volume is backing the rises or the falls, over days to weeks."),
    Sonar: T("Sonar: chart markers over a band of moving averages that flag trend turns and momentum."),
    Funnel: funnel, Funnels: funnel,
  };
};

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
let built = null;
// The things that can be mentioned, and one pattern that finds them.
export function catalog() {
  built = built || universe().catch(() => []).then(buildCatalog);
  return built;
}
export function buildCatalog(list) {
  {
    const bySym = {}, byName = {};
    const better = (a, b) => (!b ? a : a.kind === "crypto" && (a.rank || 999) <= 200 ? a : b.kind === "crypto" && (b.rank || 999) <= 200 ? b : (a.rank || 999) <= (b.rank || 999) ? a : b);
    list.forEach((a) => {
      const s = String(a.symbol || "").toUpperCase();
      if (s) bySym[s] = better(a, bySym[s]);
      const n = a.kind === "forex" ? a.name : title(short(a.name));
      if (n.length >= 3 && !NAME_STOP.has(n) && (a.rank || 999) <= (a.kind === "crypto" ? 300 : 600) && !(n.toUpperCase() === n && STOP.has(n))) byName[n] = better(a, byName[n]);
      // 🛢️💱 Commodities and Forex: a pair also without its slash ($EURUSD, EURUSD), and the everyday short names
      if (a.kind === "forex" && s.includes("/")) bySym[s.replace("/", "")] = a;
      if (a.kind === "commodity" && CF_NAMES[a.id]) CF_NAMES[a.id].forEach((w) => { byName[w] = a; });
    });
    const phrases = [];        // [text, kind, id, caseSensitive]
    Object.entries(MARKETS).forEach(([k, ws]) => ws.forEach(([w, cs]) => phrases.push([w, "market", k, !!cs])));
    Object.keys(byName).forEach((n) => phrases.push([n, "asset", n, true]));
    Object.entries(TIDES).forEach(([k, ws]) => ws.forEach((w) => phrases.push([w, "tide", k, w === w.toUpperCase()])));
    Object.entries(EVENTS).forEach(([k, ws]) => ws.forEach((w) => phrases.push([w, "event", k, w === w.toUpperCase()])));
    Object.keys(TERMS).forEach((w) => phrases.push([w, "term", w, true]));
    phrases.sort((x, y) => y[0].length - x[0].length);
    const exact = new Map(), loose = new Map();
    phrases.forEach(([w, kind, id, cs]) => { (cs ? exact : loose).set(cs ? w : w.toLowerCase(), [kind, id]); });
    const alt = phrases.map(([w]) => esc(w)).join("|");
    // $TICKER, a TICKER in capitals, or a phrase; never inside a link or a word.
    const re = new RegExp(`(?<![\\w/@.$-])(?:(${alt})|\\$([A-Za-z][A-Za-z0-9]{0,9})|([A-Z][A-Z0-9]{1,5}))(?![\\w-])`, "gi");
    return { bySym, byName, exact, loose, re };
  }
}

// The pieces of a message: plain text and mentions ({kind, id, text, asset}).
export function parse(text, cat) {
  if (!cat || !text) return [String(text || "")];
  const out = [], seen = new Set();
  let last = 0, m;
  cat.re.lastIndex = 0;
  while ((m = cat.re.exec(text))) {
    let hit = null;
    if (m[1]) {                                   // a name or phrase (names keep their capital letter)
      const w = m[1], p = cat.exact.get(w) || cat.loose.get(w.toLowerCase());
      if (p && p[0] === "asset") hit = { kind: "asset", id: cat.byName[p[1]].key, asset: cat.byName[p[1]] };
      else if (p) hit = { kind: p[0], id: p[1] };
      // A name that is also its ticker, written in capitals ("SUI" for Sui): the ticker.
      else if (w === w.toUpperCase() && /^[A-Z][A-Z0-9]{1,9}$/.test(w) && !STOP.has(w) && cat.bySym[w]) hit = { kind: "asset", id: cat.bySym[w].key, asset: cat.bySym[w] };
    } else if (m[2]) {                            // $TICKER
      const a = cat.bySym[m[2].toUpperCase()];
      if (a) hit = { kind: "asset", id: a.key, asset: a };
    } else if (m[3] && m[3] === m[3].toUpperCase() && !STOP.has(m[3])) {    // a TICKER in capitals
      const a = cat.bySym[m[3]];
      if (a) hit = { kind: "asset", id: a.key, asset: a };
    }
    if (!hit || seen.has(hit.kind + hit.id)) continue;
    seen.add(hit.kind + hit.id);
    if (m.index > last) out.push(text.slice(last, m.index));
    out.push({ ...hit, text: m[2] ? m[2].toUpperCase() : m[0] });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

// ---- the live figures, fetched in batches and kept a few minutes ---------------------------------------------------
const FRESH = 5 * 60000;
const assetCache = new Map();     // key -> {at, row}
let waiting = new Set(), timer = null, resolvers = [];
export function assetFigures(keys) {
  const need = keys.filter((k) => { const c = assetCache.get(k); return !c || Date.now() - c.at > FRESH; });
  if (!need.length) return Promise.resolve(Object.fromEntries(keys.map((k) => [k, assetCache.get(k).row])));
  need.forEach((k) => waiting.add(k));
  return new Promise((res) => {
    resolvers.push(() => res(Object.fromEntries(keys.map((k) => [k, (assetCache.get(k) || {}).row || null]))));
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const batch = [...waiting]; waiting = new Set();
      const done = resolvers; resolvers = [];
      for (let i = 0; i < batch.length; i += 100) {
        try {
          const { data } = await supabase.from("asset_market").select("asset_key,closes,closes_updated_at,logo_url,readings").in("asset_key", batch.slice(i, i + 100));
          batch.slice(i, i + 100).forEach((k) => assetCache.set(k, { at: Date.now(), row: null }));
          (data || []).forEach((r) => {
            const f = (r.readings && r.readings.fields) || {}, c = (r.closes || []).filter((x) => x != null);
            assetCache.set(r.asset_key, { at: Date.now(), row: { logo: r.logo_url, price: f.latest_price ?? c[c.length - 1], change: f.change_1d,
              closes: c, closesAt: r.closes_updated_at } });
          });
        } catch (e) { /* shown without a figure */ }
      }
      done.forEach((f) => f());
    }, 60);
  });
}

let marketsAt = 0, marketsP = null;
export function marketFigures() {
  if (!marketsP || Date.now() - marketsAt > FRESH) {
    marketsAt = Date.now();
    marketsP = supabase.from("market_overview").select("data").eq("id", "latest").limit(1)
      .then(({ data }) => { const d = (data && data[0] && data[0].data) || {}; return { items: d.items || {}, at: d.fetched_at || null }; })
      .catch(() => ({ items: {}, at: null }));
  }
  return marketsP;
}

let tidesAt = 0, tidesP = null;
export function tideFigures() {
  if (!tidesP || Date.now() - tidesAt > FRESH) {
    tidesAt = Date.now();
    tidesP = supabase.from("tides_snapshots").select("body,computed_at").order("computed_at", { ascending: false }).limit(1)
      .then(({ data }) => ((data && data[0] && data[0].body) || {}).currents || {}).catch(() => ({}));
  }
  return tidesP;
}

export async function nextEvent(kind) {
  const list = await calendar();
  const now = Date.now();
  return (list || []).filter((e) => e.kind === kind && Date.parse(e.at) > now).sort((a, b) => Date.parse(a.at) - Date.parse(b.at))[0] || null;
}

// The move since a post: the close on the day it was posted against the price now (null when that day isn't held).
export function sinceMove(row, postedAt, crypto) {
  if (!row || !row.closes || !row.closes.length || !row.price) return null;
  const end = new Date(row.closesAt || Date.now()), start = new Date(postedAt);
  let days = 0;
  for (let d = new Date(start); d < end; d.setUTCDate(d.getUTCDate() + 1)) { const w = d.getUTCDay(); if (crypto || (w !== 0 && w !== 6)) days += 1; }
  const i = row.closes.length - 1 - Math.max(0, days - 1);
  if (i < 0) return null;
  const then = row.closes[i];
  return then ? ((row.price - then) / then) * 100 : null;
}
