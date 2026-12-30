// The MarketNavi data service (service/app.py on Render): live Sets, Sonar, topic search and the AI Navigator, the
// parts that need MarketNavi's Python engine or the AI keys. Every call carries the member's own sign-in.
import { supabase } from "./supabase.js";

export const DATA_URL = (import.meta.env.VITE_DATA_URL || "https://marketnavi-data.onrender.com").replace(/\/$/, "");

export class ServiceError extends Error {
  constructor(status, detail) { super(detail || String(status)); this.status = status; this.detail = detail || ""; }
}

// A call that can't reach the service at all (it is restarting after an update, say) is tried again once, a few
// seconds later, before the page says it isn't reachable.
export async function call(path, opts = {}) {
  try { return await once(path, opts); } catch (e) {
    // only when the request surely did nothing: no connection at all, or the service answered 502/503 (not up yet);
    // never after a time-out, which may have saved something
    if (!(e instanceof ServiceError) || !(e.detail === "unreachable" || e.status === 502 || e.status === 503)) throw e;
    // A read (GET) waits out a short restart: tried again at 4, 10 and 20 seconds (10 Dec 2026: Soundings said "isn't
    // reachable" during an update and never tried again). Anything else once, after 4 seconds.
    const waits = (opts.method || "GET") === "GET" ? [4000, 6000, 10000] : [4000];
    for (let i = 0; ; i++) {
      await new Promise((r) => setTimeout(r, waits[i]));
      try { return await once(path, opts); } catch (e2) {
        if (i === waits.length - 1 || !(e2 instanceof ServiceError) || !(e2.detail === "unreachable" || e2.status === 502 || e2.status === 503)) throw e2;
      }
    }
  }
}

async function once(path, { method = "GET", body, timeout = 90000 } = {}) {
  const { data } = await supabase.auth.getSession();
  const token = data && data.session ? data.session.access_token : "";
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeout);
  try {
    const r = await fetch(DATA_URL + path, { method, signal: ctl.signal,
      headers: { Authorization: `Bearer ${token}`, ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined });
    if (!r.ok) { let d = ""; try { d = (await r.json()).detail; } catch (e) { /* not JSON */ } throw new ServiceError(r.status, d); }
    return await r.json();
  } catch (e) {
    if (e instanceof ServiceError) throw e;
    throw new ServiceError(0, ctl.signal.aborted ? "timeout" : "unreachable");
  } finally { clearTimeout(timer); }
}

// Why a read failed, in one word the page can put into a sentence (30 Dec 2026: a time-out, a restart and a refusal all read the same). Asks the
// service whether it is up, and since when. {kind, at, code, since}; kind: offline, signin, refused, owner, slow, restarted, down, dropped, failed
export async function whyFailed(e) {
  const at = new Date().toISOString(), status = (e && e.status) || 0, detail = String((e && e.detail) || ""), code = status ? `${status}${/^[\w ]{1,60}$/.test(detail) ? " " + detail : ""}` : detail || "?";
  const say = (kind, more) => ({ kind, at, code, ...more });
  if (typeof navigator !== "undefined" && navigator.onLine === false) return say("offline");
  if (status === 401) return say("signin");
  if (status === 403) return say("refused");
  if (status === 503 && detail.startsWith("owner")) return say("owner");
  const h = await once("/health", { timeout: 8000 }).catch(() => null);
  if (!h) return say("down");
  if (/^\w+ \w+$/.test(detail) && status === 502) return say("failed");                       // the service itself said what failed: not a restart
  if (h.started && Date.parse(h.at || at) - Date.parse(h.started) < 5 * 6e4) return say("restarted", { since: h.started });
  return say(detail === "timeout" ? "slow" : status ? "failed" : "dropped");
}
export const assetSets = (key) => call(`/asset/sets?key=${encodeURIComponent(key)}`, { timeout: 45000 });
export const sonar = (rows) => call("/sonar", { method: "POST", body: { time: rows.map((r) => r.time), open: rows.map((r) => r.open),
  high: rows.map((r) => r.high), low: rows.map((r) => r.low), close: rows.map((r) => r.close), volume: rows.map((r) => r.volume || 0) } });
export const assetEarnings = (key) => call(`/asset/earnings?key=${encodeURIComponent(key)}`);
export const assetRate = (key) => call(`/asset/rate?key=${encodeURIComponent(key)}`);
export const search = (q) => call(`/search?q=${encodeURIComponent(q)}`);
export const ask = (question, history, language, onScreen) => call("/navigator", { method: "POST", timeout: 180000,
  body: { question, history, language, start: "panel", on_screen: onScreen || "" } });

// ✨ The Navigator's answer written as it comes (29 Nov 2026): one JSON object per line from /navigator/stream.
// onEvent gets {t: "text", d} (more words), {t: "status", d} (what it is looking up) and {t: "reset"} (start the words
// again). Resolves with the finished answer ({answer, notes, used, limit}). When the stream can't be opened at all
// (an older service, say), the ordinary answer is fetched instead.
export async function askStream(question, history, language, onScreen, onEvent) {
  const body = { question, history, language, start: "panel", on_screen: onScreen || "" };
  const { data } = await supabase.auth.getSession();
  const token = data && data.session ? data.session.access_token : "";
  let r;
  try {
    r = await fetch(DATA_URL + "/navigator/stream", { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch (e) { return ask(question, history, language, onScreen); }
  if (r.status === 404 || r.status === 405 || !r.body) return ask(question, history, language, onScreen);
  if (!r.ok) { let d = ""; try { d = (await r.json()).detail; } catch (e) { /* not JSON */ } throw new ServiceError(r.status, d); }
  const reader = r.body.getReader(), dec = new TextDecoder();
  let buf = "", done = null;
  for (;;) {
    let chunk;
    try { chunk = await reader.read(); } catch (e) { throw new ServiceError(0, "unreachable"); }
    if (chunk.done) break;
    buf += dec.decode(chunk.value, { stream: true });
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
      if (!line) continue;
      let ev; try { ev = JSON.parse(line); } catch (e) { continue; }
      if (ev.t === "done") done = ev;
      else if (ev.t === "error") throw new ServiceError(502, ev.d);
      else onEvent(ev);
    }
  }
  if (!done) throw new ServiceError(502, "cut off");
  try { window.__mnNavSteps = { setup: done.setup_s, steps: done.steps }; } catch (e) { /* only for checking speed */ }
  return done;
}
export const assetMatrix = (key) => call(`/asset/matrix?key=${encodeURIComponent(key)}`, { timeout: 90000 });
export const readingsPast = (key) => call(`/asset/readings_past?key=${encodeURIComponent(key)}`, { timeout: 90000 });
export const assetOrderBook = (key) => call(`/asset/orderbook?key=${encodeURIComponent(key)}`, { timeout: 30000 });
export const assetMaxPainStack = (key, price) => call(`/asset/maxpain_stack?key=${encodeURIComponent(key)}&price=${encodeURIComponent(price || 0)}`, { timeout: 90000 });
export const assetMaxPain = (key, expiry, price) => call(`/asset/maxpain?key=${encodeURIComponent(key)}&expiry=${encodeURIComponent(expiry || "")}&price=${encodeURIComponent(price || 0)}`, { timeout: 60000 });
export const assetOptions = (key, price) => call(`/asset/options?key=${encodeURIComponent(key)}&price=${encodeURIComponent(price)}`, { timeout: 60000 });
export const assetCrowding = (key) => call(`/asset/crowding?key=${encodeURIComponent(key)}`, { timeout: 30000 });
export const assetDvol = (key) => call(`/asset/dvol?key=${encodeURIComponent(key)}`, { timeout: 30000 });
