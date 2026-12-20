// ⚡ The Watchlists tables kept in this browser (8 Dec 2026). Each table is stored with when it arrived:
// under two minutes old it is shown as it is, with no refetch and no dimming; older, it shows at once and the fresh one
// replaces it. warm() fetches the tables for crypto and equities in the background soon after the app opens, so
// the first visit, and switching between crypto and equities, open on a fresh table.
import { call } from "./service.js";
import { lang } from "./i18n.js";
import { currentSettings } from "./account.js";

// The view this market opens on, as saved on the account, named in the request: the service keeps tables for 5 minutes
// by what was asked, so asking by name means a new choice is never answered with the old view (QA, 20 Dec 2026).
const SAVED = { crypto: ["funnel_pick", "funnel_stage", "crypto_table"], equity: ["eq_funnel_pick", "eq_funnel_stage", "equity_table"],
  commodity: ["co_funnel_pick", "co_funnel_stage", "commodity_table"], forex: ["fx_funnel_pick", "fx_funnel_stage", "forex_table"] };
export function savedView(market) {
  const s = currentSettings(), [p, st, m] = SAVED[market] || [];
  if (!m || !Object.keys(s).length) return {};
  const mode = s[m] === "funnel" || s[m] === "positions" ? s[m] : "watchlist";
  return { mode, ...(mode === "funnel" && s[p] ? { pick: s[p] } : {}), ...(mode === "funnel" && s[st] ? { stage: s[st] } : {}) };
}

export const FRESH_MS = 2 * 60000;
export const keyOf = (market, mode, pick, stage) => `mn_sig_${market}_${mode || ""}_${pick || ""}_${stage || ""}`;

export function kept(key) {
  try { return JSON.parse(localStorage.getItem(key)) || null; } catch (e) { return null; }
}
export const fresh = (t) => !!(t && t._at && Date.now() - t._at < FRESH_MS);

export function keep(key, table) {
  try { localStorage.setItem(key, JSON.stringify({ ...table, _at: Date.now() })); } catch (e) { /* full or private window */ }
}

const pending = {};
// One market's table in the member's saved view (their watchlist, or the funnel and stage they left it on).
export function warm(market) {
  const key = keyOf(market);
  if (fresh(kept(key)) || pending[key]) return pending[key] || Promise.resolve();
  pending[key] = call(`/signals?${new URLSearchParams({ market, lang, ...savedView(market) })}`, { timeout: 60000 })
    // kept only if the view is still the saved one: a choice made while this was fetching wins
    .then((g) => { if (!g || !g.mode || g.mode === (savedView(market).mode || g.mode)) keep(key, g); }).catch(() => {}).finally(() => { delete pending[key]; });
  return pending[key];
}

// The markets this member trades, one after the other (gentle on the service).
export async function warmAll(settings) {
  const s = settings || {};
  const markets = [s.trade_crypto !== false && "crypto", s.trade_equities !== false && "equity",
    s.trade_commodities !== false && "commodity", s.trade_forex !== false && "forex"].filter(Boolean);
  for (const m of markets) await warm(m);
}
