// 🔴 Unread marks (8 Dec 2026): the lamp on the Social button, the counts on its tabs, and the dots on Snapshot,
// Journal, an asset's Community tab and Admin. One database call (unread_marks) gives every count; it is asked
// when the app opens, once a minute while the app is in view, and again whenever a place is marked as seen.
// Each member's "last looked" times live in the database (user_seen), so a phone and a computer agree.
import { useEffect, useState } from "react";
import { supabase } from "./supabase.js";
import { watchlists, keyFor } from "./assets.js";

let marks = {};
let keys = null, keysAt = 0;
let prev = null;               // the "last looked" times as they were when the app opened (for "New since…")
const listeners = new Set();
const tell = () => listeners.forEach((f) => f(marks));

async function followed() {
  if (keys && Date.now() - keysAt < 10 * 60000) return keys;     // the watchlists, again every 10 minutes
  try {
    const w = await watchlists();
    keys = [...Object.keys(w.crypto || {}).map((id) => keyFor("crypto", id)), ...Object.keys(w.equity || {}).map((id) => keyFor("equity", id)),
      "Mood|crypto", "Mood|stock", "Tides|macro"];
    keysAt = Date.now();
  } catch (e) { keys = keys || []; }
  return keys;
}

let asked = 0;                 // each count request is numbered; an answer older than the newest one already used is ignored
let used = 0;
export async function refresh() {
  const n = ++asked;
  try {
    const { data, error } = await supabase.rpc("unread_marks", { asset_keys: await followed() });
    if (!error && data && n > used) { used = n; marks = data; tell(); }
  } catch (e) { /* no unread function yet: no marks */ }
}

// When this member last looked at each place, as it was before this visit marked anything ({place: time}).
export async function lastLooked() {
  if (prev) return prev;
  try {
    const { data } = await supabase.from("user_seen").select("place,seen_at").limit(500);
    prev = Object.fromEntries((data || []).map((r) => [r.place, r.seen_at]));
  } catch (e) { prev = {}; }
  return prev;
}

// A look at a place: its count clears at once and the database remembers when.
const pending = new Set();
export async function seen(...places) {
  await lastLooked();
  const now = new Date().toISOString();
  prev = { ...prev, ...Object.fromEntries(places.map((p) => [p, now])) };
  const zero = { "chat:public": "public", "chat:group": "group", "chat:direct": "direct", comments: "comments", snapshot: "snapshot" };
  let changed = false;
  const saves = [];
  for (const p of places) {
    if (zero[p] && marks[zero[p]]) { marks = { ...marks, [zero[p]]: 0, ...(p === "chat:direct" ? { direct_people: 0 } : {}) }; changed = true; }
    if (p === "journal" && (marks.journal_trades || marks.journal_review)) { marks = { ...marks, journal_trades: 0, journal_review: 0 }; changed = true; }
    if (p === "admin" && marks.admin && marks.admin.bulletins) { marks = { ...marks, admin: { ...marks.admin, bulletins: 0 } }; changed = true; }
    if (pending.has(p)) continue;
    pending.add(p);
    saves.push(supabase.rpc("mark_seen", { p_place: p }).then(() => pending.delete(p), () => pending.delete(p)));
  }
  if (changed) tell();
  if (saves.length) Promise.all(saves).then(refresh);   // counts again once every look is saved, so an earlier fetch can't bring a cleared marker back
}

// When a place was last looked at, before now (three days ago if never, as the database counts).
export const since = (looked, place) => (looked && looked[place]) || new Date(Date.now() - 3 * 86400e3).toISOString();

export async function assetUnread(key) {
  try { const { data } = await supabase.rpc("unread_asset", { p_key: key }); return Number(data) || 0; } catch (e) { return 0; }
}

let started = false;
function start() {
  if (started) return;
  started = true;
  lastLooked().then(refresh);
  setInterval(() => { if (document.visibilityState === "visible") refresh(); }, 60000);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") refresh(); });
}

export function useUnread() {
  const [m, setM] = useState(marks);
  useEffect(() => { start(); listeners.add(setM); setM(marks); return () => { listeners.delete(setM); }; }, []);
  return m;
}

// The Social lamp: the most personal thing waiting. "direct" (red, with how many people), "group" (gold),
// "general" (teal: the open chat or comments on what you follow), or null.
export function lamp(m) {
  if (m.direct_people > 0) return { kind: "direct", n: m.direct_people };
  if (m.group > 0) return { kind: "group" };
  if (m.public > 0 || m.comments > 0) return { kind: "general" };
  return null;
}

export const adminCount = (m) => (m.admin ? Object.values(m.admin).reduce((a, b) => a + (Number(b) || 0), 0) : 0);
