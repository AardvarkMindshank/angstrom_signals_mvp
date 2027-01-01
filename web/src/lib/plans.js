// 🎯 A trade's purpose and plan (29 Nov 2026, the Journal's mock-ups C, D and E): what it's for, take-profit and stop,
// how long it's meant to be held ("out by") and how sure. Kept in trade_plans, keyed like the Trade log's trades
// (connection + the platform's position id), so a plan set while a trade is open stays with it once it closes.
import { supabase } from "./supabase.js";
import { save } from "./store.js";

const must = ({ data, error }) => { if (error) throw error; return data; };
export const planKey = (t) => `${t.connection_id}|${t.position_id}`;

// The member's plans, all at once (a few hundred rows at most), kept for the visit.
let cache = null;
export async function plans(force) {
  if (cache && !force) return cache;
  const rows = must(await supabase.from("trade_plans").select("connection_id,position_id,kind,take_profit,stop,out_days,sure,why,set_at,updated_at").limit(5000)) || [];
  cache = Object.fromEntries(rows.map((r) => [planKey(r), r]));
  return cache;
}

const PLAN = ["kind", "take_profit", "stop", "out_days", "sure", "why"];
export async function savePlan(trade, p) {
  const num = (v) => { const n = Number(String(v ?? "").replace(/,/g, "")); return Number.isFinite(n) && n > 0 ? n : null; };
  const after = { kind: p.kind, take_profit: num(p.take_profit), stop: num(p.stop), out_days: p.out_days || null, sure: p.sure || null, why: String(p.why || "").slice(0, 1000) };
  const was = (cache || {})[planKey(trade)], before = was ? Object.fromEntries(PLAN.map((k) => [k, was[k]])) : {};
  const row = await save("trade_plans", { connection_id: trade.connection_id, position_id: String(trade.position_id) }, before, after,
    { cols: "connection_id,position_id,kind,take_profit,stop,out_days,sure,why,set_at,updated_at" });
  if (cache) cache[planKey(row)] = row;
  return row;
}

export async function dropPlan(trade) {
  must(await supabase.from("trade_plans").delete().eq("connection_id", trade.connection_id).eq("position_id", String(trade.position_id)));
  if (cache) delete cache[planKey(trade)];
}

// "Out by" choices on the slider: days, then no limit.
export const OUT_STEPS = [1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60, 90, null];

// Days a trade was (or has been) held, whole days, at least 1.
export function heldDays(t) {
  const a = new Date(t.opened_at).getTime(), b = t.closed_at ? new Date(t.closed_at).getTime() : Date.now();
  return Number.isFinite(a) && Number.isFinite(b) ? Math.max(1, Math.round((b - a) / 864e5)) : null;
}

// Held past its plan: more than a quarter longer than the days planned (a day or two over a 10-day plan is not "past").
export const ranPast = (held, out) => !!(out && held && held > out * 1.25);

// Take-profit and stop as distances from the entry, signed so "to target" and "to stop" read the same for a short.
export function planMath(entry, tp, stop, short) {
  const e = Number(entry), t = Number(tp), s = Number(stop);
  const way = short ? -1 : 1;
  const toTarget = e > 0 && t > 0 ? ((t - e) / e) * 100 * way : null;
  const toStop = e > 0 && s > 0 ? ((s - e) / e) * 100 * way : null;
  const rr = toTarget != null && toStop != null && toStop < 0 && toTarget > 0 ? toTarget / -toStop : null;
  return { toTarget, toStop, rr };
}
