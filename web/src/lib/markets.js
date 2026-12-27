// 🛢️💱 Commodities and Forex (9 Dec 2026): the two markets beside crypto and equities, listed once in
// data/cf_assets.json (the data service reads the same file, cf_markets.py). Their prices are Yahoo tickers stored like
// equities (asset key "Stock|GC=F"), so this file is how the app tells them apart: which market an asset is in, its
// own name and icon, how its price is quoted, and which trading sessions are open.
import LIST from "../data/cf_assets.json";
import { T } from "./i18n.js";

export const CF = LIST.assets.filter((a) => !a.retired);      // retired: recognised below, never listed
const BY = Object.fromEntries(LIST.assets.map((a) => [a.ticker.toUpperCase(), a]));

export const MARKETS = ["crypto", "equity", "commodity", "forex"];

// The asset's entry, from its id ("GC=F") or key ("Stock|GC=F"); null for anything else.
export const cfOf = (idOrKey) => {
  const s = String(idOrKey || "");
  const id = s.includes("|") ? (s.startsWith("Stock|") ? s.slice(6) : "") : s;
  return BY[id.toUpperCase()] || null;
};

// "crypto", "equity", "commodity" or "forex" for an asset key.
export const marketOfKey = (key) => {
  const s = String(key || "");
  if (s.startsWith("Crypto|")) return "crypto";
  const a = cfOf(s);
  return a ? a.market : "equity";
};

export const marketLabel = (m) => ({ crypto: T("Crypto"), equity: T("Equities"), commodity: T("Commodities"), forex: T("Forex") })[m] || m;
export const marketTitle = (m) => ({ crypto: T("Crypto Watchlist & Signals"), equity: T("Equity Watchlist & Signals"),
  commodity: T("Commodities Watchlist & Signals"), forex: T("Forex Watchlist & Signals") })[m];
export const marketIcon = (m) => ({ crypto: "bitcoin", equity: "trending-up", commodity: "flame", forex: "arrow-left-right" })[m];

// The groups within each market, in the list's order, for the quick filters and the asset page.
export const GROUPS = () => ({
  metals_precious: T("Precious metals"), metals_industrial: T("Industrial metals"), energy: T("Energy"), grains: T("Grains"),
  softs: T("Softs"), majors: T("Majors"), crosses: T("Crosses"), world: T("Wider world"), dollar: T("Dollar"),
});
export const groupsOf = (market) => [...new Set(CF.filter((a) => a.market === market).map((a) => a.group))];

// "Commodity · Precious metals" under the name on the asset page.
export const kindLine = (a) => (a.market === "forex" ? T("Forex") : T("Commodity")) + " · " + (GROUPS()[a.group] || "");

// The price as the market quotes it: dollars for most commodities, US cents for grains and most softs (Yahoo's
// futures quote "580" for wheat at 580 cents a bushel), and a currency pair's own decimals with no currency sign.
export function cfPrice(a, v) {
  if (v == null || !isFinite(v)) return "—";
  if (a.market === "forex") return Number(v).toLocaleString("en-US", { minimumFractionDigits: a.decimals ?? 4, maximumFractionDigits: a.decimals ?? 4 });
  const cents = String(a.unit || "").startsWith("¢");
  const n = Number(v).toLocaleString("en-US", { minimumFractionDigits: v < 10 ? 3 : 2, maximumFractionDigits: v < 10 ? 3 : 2 });
  return cents ? `${n}¢` : `$${n}`;
}
export const unitHint = (a) => (a && a.unit ? T("Quoted in {unit}", { unit: a.unit }) : "");

// 🕑 The three forex sessions, in UTC hours (Sydney and Tokyo together as Asia). Forex trades from Sunday 22:00 to
// Friday 22:00 UTC; outside that every session is closed.
const SESSIONS = [["asia", 0, 9], ["london", 7, 16], ["newyork", 12, 21]];
export const sessionNames = () => ({ asia: T("Asia"), london: T("London"), newyork: T("New York") });
export function sessionsOpen(at = new Date()) {
  const d = at.getUTCDay(), h = at.getUTCHours() + at.getUTCMinutes() / 60;
  const shut = d === 6 || (d === 5 && h >= 22) || (d === 0 && h < 22);
  return SESSIONS.map(([k, a, b]) => [k, !shut && (a <= b ? h >= a && h < b : h >= a || h < b)]);
}

// The 32 assets as search entries, beside the crypto and equity universes.
export const cfSearchList = () => CF.map((a, i) => ({ key: `Stock|${a.ticker}`, kind: a.market, id: a.ticker, symbol: a.symbol,
  name: a.name, rank: i + 1, icon: a.icon, group: a.group }));
