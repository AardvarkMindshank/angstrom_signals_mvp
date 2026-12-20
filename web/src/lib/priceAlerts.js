import { supabase, me } from "./supabase.js";

// 🔔 Price alerts (20 Dec 2026): the member's own rows in price_alerts (sql/2027-02-05_price_alerts.sql), read and
// written here; the alert worker checks them on each price pass (price_alerts.py). One shape for the sheet, the bells
// and the Alerts list: { id, kind, level, dir, move, repeat, note, set_price, created_at, active, symbol, asset_key }.

const COLS = "id,asset_key,symbol,kind,level,direction,move_pct,repeat,note,set_price,created_at,updated_at,active,last_fired_at,last_fired_price";
const num = (v) => (v == null ? null : Number(v));

export const fromRow = (r) => ({ id: r.id, asset_key: r.asset_key, symbol: r.symbol, kind: r.kind, level: num(r.level), dir: r.direction,
  move: num(r.move_pct), repeat: !!r.repeat, note: r.note || "", set_price: num(r.set_price), created_at: r.created_at, updated_at: r.updated_at,
  active: r.active !== false, last_fired_at: r.last_fired_at, last_fired_price: num(r.last_fired_price) });

const must = ({ data, error }) => { if (error) throw new Error(error.message); return data; };

// Saves the sheet's alert for one asset: a new row, or the existing one changed (which re-arms it).
export async function savePriceAlert(a, v, existing) {
  const row = { asset_key: a.key, symbol: String(a.symbol || "").slice(0, 60), kind: v.kind,
    level: v.kind === "level" ? v.level : null, direction: v.kind === "level" ? v.dir : null,
    move_pct: v.kind === "move" ? v.move : null, repeat: v.kind === "level" ? !!v.repeat : false,
    note: String(v.note || "").slice(0, 140), set_price: v.set_price || null };
  if (existing && existing.id) {
    return fromRow(must(await supabase.from("price_alerts").update(row).eq("id", existing.id).select(COLS))[0]);
  }
  const u = await me();
  return fromRow(must(await supabase.from("price_alerts").insert({ ...row, user_id: u.user.id }).select(COLS))[0]);
}

export async function deletePriceAlert(id) {
  must(await supabase.from("price_alerts").delete().eq("id", id));
}

// Every alert the member has set, active ones first, newest first.
export async function myPriceAlerts() {
  const rows = must(await supabase.from("price_alerts").select(COLS).order("created_at", { ascending: false }).limit(200)) || [];
  return rows.map(fromRow).sort((x, y) => Number(y.active) - Number(x.active));
}

// What the sheet needs about an asset when it isn't opened from a table row (the Alerts list): today's price, when,
// the usual daily range and the last 30 closes for the little chart.
export async function sheetAsset(key, symbol) {
  const r = must(await supabase.from("asset_market").select("closes,readings,prices_updated_at").eq("asset_key", key).limit(1))[0] || {};
  const f = (r.readings && r.readings.fields) || {};
  const closes = (r.closes || []).filter((x) => x != null).slice(-30);
  return { key, symbol, price: f.latest_price ?? closes[closes.length - 1] ?? null, price_at: r.prices_updated_at,
    atr_pct: f.atr_pct ?? null, closes, prev_close: closes.length > 1 ? closes[closes.length - 2] : null };
}
