// The account's own settings, stored where the classic app keeps them, so a change here shows there too:
// user_preferences.settings (merged, other keys kept), alert_preferences (alerts and emails) and profiles.
import { supabase, me } from "./supabase.js";
import { read, one, save, saveKeys } from "./store.js";

const must = ({ data, error }) => { if (error) throw error; return data; };
const uid = async () => { const data = await me(); return data.user.id; };

export async function preferences() {
  const id = await uid();
  const rows = must(await supabase.from("user_preferences").select("settings,crypto_watchlist,stock_watchlist").eq("user_id", id).limit(1)) || [];
  const r = rows[0] || {};
  if (liveSettings && r.settings && !saving) Object.assign(liveSettings, copy(r.settings));      // what this page shows is what its next change is made from
  return { settings: r.settings || {}, crypto: r.crypto_watchlist || {}, equity: r.stock_watchlist || {} };
}

// The settings the app loaded at sign-in (App.jsx hands its object here): every save changes it at once, so a page opened again reads what
// was just chosen, not what was there at sign-in (20 Dec 2026: Equities went back to the funnel). What is stored changes only by what the
// member changed (lib/store.js save), so a second device's choices stay, item by item.
let liveSettings = null, saving = 0;
const copy = (x) => (x === undefined ? undefined : JSON.parse(JSON.stringify(x)));
export const shareSettings = (s) => { liveSettings = s; };
export const currentSettings = () => liveSettings || {};
// shown: the settings as the page showed them (its own copy). A page that builds on currentSettings() needn't say. Without it, a list another
// device had added to since would lose that addition, as the page never showed it.
export async function saveSettings(updates, shown) {
  const before = {}, live = liveSettings || (await preferences()).settings;
  for (const k in updates) before[k] = copy((shown || live)[k]);
  const held = Object.fromEntries(Object.keys(updates).map((k) => [k, live[k]]));
  if (liveSettings) Object.assign(liveSettings, updates);
  saving++;
  let stored;
  try { stored = await saveKeys(before, updates); }
  catch (e) { if (liveSettings) for (const k in updates) if (liveSettings[k] === updates[k]) liveSettings[k] = held[k]; throw e; }      // as stored, so the next try isn't taken for "no change"
  finally { saving--; }
  if (liveSettings && !saving) for (const k in updates) if (stored[k] !== undefined) liveSettings[k] = stored[k];
  return stored;
}

// A choice kept for the account (a view, an order, a filter). It takes effect at once; if it couldn't be saved the app says so (App.jsx), so
// nobody finds it forgotten later. Before 1 Jan 2027 each page threw that failure away.
export const notSaved = (shown) => window.dispatchEvent(new CustomEvent("mn:notsaved", { detail: { shown: shown === true } }));      // shown: the change stays on screen, only its memory failed
export const keepChoice = (updates, shown) => saveSettings(updates, shown).catch((e) => { console.warn("not saved:", e.message); notSaved(true); });

// One watchlist entry, added (name given) or removed (name null), changed in place by the database (sql/2026-12-20_tradelog_autowatch.sql), so
// it never undoes an asset added meanwhile from another device or the Trade Log.
export const watchSet = (kind, id, name) => read(supabase.rpc("watchlist_set", { p_kind: kind === "crypto" ? "crypto" : "equity", p_id: id, p_name: name == null ? null : name }));

export async function alertPrefs() {
  const id = await uid();
  return one(supabase.from("alert_preferences").select("*").eq("user_id", id).limit(1));
}

export async function saveAlertPrefs(updates) {
  const id = await uid();
  const got = must(await supabase.from("alert_preferences").update(updates).eq("user_id", id).select("user_id")) || [];
  if (!got.length) must(await supabase.from("alert_preferences").upsert({ user_id: id, ...updates }, { onConflict: "user_id" }));
}

// A new account's time zone, from the device, the first time it signs in (the daily summary and the Passage Plan
// are timed by it; it stays as chosen in Settings after that).
export async function settleZone() {
  const a = await alertPrefs();
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  if ((!a || !a.digest_tz) && zone) await saveAlertPrefs({ digest_tz: zone });
}

export async function profile() {
  const id = await uid();
  // Your own full row (with your country) comes through my_profile(): other members can't read the country column.
  if (!id) return {};
  const r = await read(supabase.rpc("my_profile"));
  return (Array.isArray(r) ? r[0] : r) || {};
}

export async function saveProfile(before, updates) {
  const { country, ...rest } = updates;
  if (Object.keys(rest).length) await save("profiles", {}, before, rest, { cols: "user_id,display_name,bio,avatar_url,updated_at" });
  // The country is saved through its own function (sql/2027-02-11_profiles_country_private.sql).
  if ("country" in updates && (country || null) !== (before.country || null)) must(await supabase.rpc("save_my_country", { p_country: country ? String(country).toUpperCase() : null }));
}

// A profile photo, made 512 px square-ish JPEG in the browser first, into the same storage the classic app uses.
export async function uploadAvatar(file) {
  if (file.size > 5e6) throw new Error("big");
  const img = await createImageBitmap(file);
  const k = Math.min(1, 512 / Math.max(img.width, img.height));
  const c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  const blob = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.85));
  const id = await uid();
  const path = `${id}/avatar.jpg`;
  const bucket = supabase.storage.from("avatars");
  const up = await bucket.upload(path, blob, { contentType: "image/jpeg", upsert: true });
  if (up.error) throw up.error;
  return `${bucket.getPublicUrl(path).data.publicUrl}?v=${Date.now()}`;
}

export async function names(ids) {
  if (!ids.length) return {};
  try {
    const rows = must(await supabase.from("profiles").select("user_id,display_name").in("user_id", ids)) || [];
    return Object.fromEntries(rows.map((r) => [String(r.user_id).toLowerCase(), r.display_name || "Member"]));
  } catch (e) { return {}; }
}

let metaP = null;
export const meta = () => (metaP = metaP || fetch(import.meta.env.BASE_URL + "data/meta.json").then((r) => r.json()).catch(() => ({ languages: [], zones: ["UTC"], voices: {} })));
