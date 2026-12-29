// The made-up answers for george.html, in place before anything else loads.
import DATA from "./george.json";

const say = (x, status = 200) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json" } });
const real = window.fetch, q = new URLSearchParams(location.search);
window.fetch = async (url, o) => {
  const u = String(url && url.url ? url.url : url);
  if (u.includes("/george/positions")) return say(q.get("old") ? { ...DATA.P, platforms: DATA.P.platforms.map((p, i) => ({ ...p, state: i ? "old" : "fresh" })) } : DATA.P);
  if (u.includes("/george/case")) { const s = new URL(u).searchParams, c = DATA.C[s.get("key")]; await new Promise((r) => setTimeout(r, q.get("slow") ? 6e5 : 150)); return q.get("fail") ? say({}, 500) : q.get("faults") ? say({ ...c, case: { ...c.case, faults: 3 } }) : say(s.get("style") ? c : { ...c, case: null }); }
  if (u.includes("user_preferences")) return q.get("nosave") && o && o.method !== "GET" ? say({ message: "no" }, 500) : say(o && o.method === "GET" ? [{ settings: {} }] : []);
  return real(url, o);
};
