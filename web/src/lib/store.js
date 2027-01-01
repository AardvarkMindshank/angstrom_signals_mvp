// 🗄️ The one way the app reads the member's database, and the one way it changes a row the member edits (docs/design/reading_and_saving.md, 1 Jan 2027).
// Before: each page read for itself and most took a failed read for "nothing there"; each page saved the whole row it had loaded
// earlier, over newer work from another device. tests/test_web_store.py keeps every page to this file.
import { useCallback, useEffect, useState } from "react";
import { supabase, me } from "./supabase.js";
import { whyFailed } from "./service.js";

export class ReadError extends Error {
  constructor(error, status) {
    super((error && error.message) || "read failed");
    this.status = status || 0; this.code = (error && error.code) || ""; this.detail = /timed out|aborted|TimeoutError/i.test(this.message) ? "timeout" : status ? `database ${String(this.code).replace(/\W/g, "") || "error"}` : "unreachable";
  }
}

// read(query): what the database answered, or a thrown ReadError. Never "nothing" for a failure.
export async function read(query) {
  return must(await query);
}
export const must = (r) => { if (r.error) throw new ReadError(r.error, r.status); return r.data; };      // an answer already in hand
export const rows = async (query) => (await read(query)) || [];
export const one = async (query) => (await rows(query))[0] || null;

// An extra that isn't what the page is about (a logo, a small count): the page goes on without it, and the console says so.
export const extra = (job, instead = null) => Promise.resolve(job).catch((e) => { console.warn("left out:", (e && e.message) || e); return instead; });

// Saving: only what the member changed, put into the row AS IT IS NOW (not the copy the page loaded, which another device may have
// passed). merged(before, after, now): "before" is what the page showed, "after" what the member made of it, "now" what is stored.
// A list keeps what another device added and loses only what was taken out here; an object goes key by key; anything else: the change wins.
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const isObj = (x) => x !== null && typeof x === "object" && !Array.isArray(x);
const idOf = (x) => (isObj(x) ? (x.id != null ? "id:" + x.id : x.t != null && typeof x.t === "string" ? "t:" + x.t : JSON.stringify(x)) : JSON.stringify(x));
export function merged(before, after, now) {
  if (same(before, after)) return now;
  if (now == null || same(before, now)) return after;
  if (Array.isArray(after) && Array.isArray(now)) {
    const was = new Map((before || []).map((x) => [idOf(x), x])), mine = new Map(after.map((x) => [idOf(x), x])), stored = new Set(now.map(idOf));
    return [...now.filter((x) => mine.has(idOf(x)) || !was.has(idOf(x))).map((x) => (mine.has(idOf(x)) ? merged(was.get(idOf(x)), mine.get(idOf(x)), x) : x)),
      ...after.filter((x) => !stored.has(idOf(x)) && !was.has(idOf(x)))];
  }
  if (isObj(after) && isObj(now)) {
    const out = { ...now }, b = isObj(before) ? before : {};
    for (const k of new Set([...Object.keys(b), ...Object.keys(after)])) {
      if (!(k in after)) delete out[k]; else if (!same(b[k], after[k])) out[k] = merged(b[k], after[k], now[k]);
    }
    return out;
  }
  return after;
}

// save(table, key, before, after): writes only the columns that changed and gives the stored row back. The row is written only if nobody changed
// it since it was read a moment before (its updated_at); otherwise it is read and worked out again, up to four times. When the row can't be
// read, nothing is saved and the caller hears why. always: columns to write with any change.
const TRIES = 4, queues = new Map();
const inTurn = (name, job) => { const run = (queues.get(name) || Promise.resolve()).then(job); queues.set(name, run.catch(() => {})); return run; };
export function save(table, key, before, after, { cols = "*", always } = {}) {
  return inTurn(table + JSON.stringify(key), async () => {
    const { user } = await me(), id = { user_id: user.id, ...key }, where = (q) => Object.entries(id).reduce((x, [k, v]) => x.eq(k, v), q);
    for (let n = 0; n < TRIES; n++) {
      const now = await one(where(supabase.from(table).select(cols)).limit(1)), set = {};
      for (const k in after) if (!(k in id) && !same((before || {})[k], after[k])) set[k] = merged((before || {})[k], after[k], now ? now[k] : null);
      if (now && !Object.keys(set).length && !always) return now;
      Object.assign(set, always, { updated_at: new Date().toISOString() });
      if (now) {
        const q = where(supabase.from(table).update(set)), got = await one((now.updated_at ? q.eq("updated_at", now.updated_at) : q.is("updated_at", null)).select(cols));
        if (got) return got;
      } else {
        const r = await supabase.from(table).insert({ ...id, ...set }).select(cols);
        if (!r.error) return r.data[0];
        if (r.error.code !== "23505") throw new ReadError(r.error, r.status);              // 23505: another device made the row just now
      }
    }
    throw new ReadError({ message: "changed elsewhere", code: "changed" }, 409);
  });
}

// The member's settings live in one column, so the database does the same check setting by setting (settings_put, sql/2027-02-16).
export function saveKeys(before, after) {
  return inTurn("settings", async () => {
    const { user } = await me();
    for (let n = 0; n < TRIES; n++) {
      const row = await one(supabase.from("user_preferences").select("settings").eq("user_id", user.id).limit(1)), now = (row && row.settings) || {}, was = {}, set = {};
      for (const k in after) { was[k] = now[k] ?? null; set[k] = merged(before[k], after[k], now[k]) ?? null; }
      const got = await read(supabase.rpc("settings_put", { p_was: was, p_set: set }));
      if (got) return got;
    }
    throw new ReadError({ message: "changed elsewhere", code: "changed" }, 409);
  });
}

// useRead(fn, deps): {data, why, busy, again}. data stays on screen while it is read again and when a later read fails; why says what
// happened when the last read failed (components/Failed.jsx draws it). Read again by itself when the connection returns.
export function useRead(fn, deps) {
  const [got, setGot] = useState({ data: undefined, why: null, busy: true }), [n, setN] = useState(0);
  const again = useCallback(() => setN((x) => x + 1), []);
  useEffect(() => { setGot({ data: undefined, why: null, busy: true }); }, deps);
  useEffect(() => {
    let live = true;
    setGot((g) => ({ ...g, busy: true }));
    fn().then((data) => live && setGot({ data, why: null, busy: false }),
      async (e) => { const why = await whyFailed(e); if (live) setGot((g) => ({ ...g, why, busy: false })); });
    return () => { live = false; };
  }, [...deps, n]);
  useEffect(() => {
    if (!got.why) return undefined;
    window.addEventListener("online", again);
    return () => window.removeEventListener("online", again);
  }, [got.why]);
  return { ...got, again };
}
