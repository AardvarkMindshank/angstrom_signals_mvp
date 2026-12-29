// The made-up answers for george.html, in place before anything else loads.
import DATA from "./george.json";

const say = (x, status = 200) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json" } });
const real = window.fetch, q = new URLSearchParams(location.search);
window.fetch = async (url, o) => {
  const u = String(url && url.url ? url.url : url);
  if (u.includes("/george/positions")) return say(q.get("old") ? { ...DATA.P, platforms: DATA.P.platforms.map((p, i) => ({ ...p, state: i ? "old" : "fresh" })) } : DATA.P);
  if (u.includes("/george/ideas")) { const I = JSON.parse(JSON.stringify(DATA.I)); if (q.get("never")) for (const k in I.markets) I.markets[k] = { market: k, status: "never", late: true, ideas: [], counts: {} }; if (q.get("late")) Object.assign(I.markets.equity, { late: true, as_of: "2026-12-28" }); if (q.get("none")) for (const k in I.markets) I.markets[k].ideas = []; return q.get("fail") ? say({}, 500) : say(I); }
  if (u.includes("/trade/context")) { await new Promise((r) => setTimeout(r, 120)); const k = new URL(u).searchParams.get("key"); return say(k.includes("AMT") ? { ok: false } : DATA.X[k]); }
  if (u.includes("/george/case")) { const s = new URL(u).searchParams, c = DATA.C[s.get("key")]; await new Promise((r) => setTimeout(r, q.get("slow") ? 6e5 : 150)); return q.get("fail") ? say({}, 500) : q.get("faults") ? say({ ...c, case: { ...c.case, faults: 3 } }) : say(s.get("style") ? c : { ...c, case: null }); }
  if (u.includes("user_preferences")) return q.get("nosave") && o && o.method !== "GET" ? say({ message: "no" }, 500) : say(o && o.method === "GET" ? [{ settings: {} }] : []);
  return real(url, o);
};
