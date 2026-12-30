// The made-up answers for george.html, in place before anything else loads.
import DATA from "./george.json";

const say = (x, status = 200) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json" } });
const real = window.fetch, q = new URLSearchParams(location.search);
window.fetch = async (url, o) => {
  const u = String(url && url.url ? url.url : url);
  if (u.includes("/george/positions")) return say(q.get("old") ? { ...DATA.P, platforms: DATA.P.platforms.map((p, i) => ({ ...p, state: i ? "old" : "fresh" })) } : DATA.P);
  if (u.includes("/george/ideas")) { const I = JSON.parse(JSON.stringify(DATA.I)); if (q.get("never")) for (const k in I.markets) I.markets[k] = { market: k, status: "never", late: true, ideas: [], counts: {} }; if (q.get("late")) Object.assign(I.markets.equity, { late: true, day: "2026-12-28" }); if (q.get("none")) for (const k in I.markets) I.markets[k].ideas = []; return q.get("fail") ? say({}, 500) : say(I); }
  if (u.includes("/george/position?")) { const id = new URL(u).searchParams.get("id"), a = DATA.A[id], s = DATA.S.find((x) => x.stands && x.subject === "position" && x.id0 === id); await new Promise((r) => setTimeout(r, 120)); return !a || q.get("fail") ? say({}, 500) : say({ ...a, standing: s ? { id: s.id, what: s.what, action: s.action, reason: s.reason, until: s.snooze_until, done: false } : null }); }
  if (u.includes("/george/decide")) { if (q.get("nosave")) return say({ detail: "no" }, 500); const b = JSON.parse(o.body), a = b.id && DATA.A[b.id], h = b.id && DATA.P.holdings.find((x) => x.id === b.id), i = b.key && [...DATA.I.markets.equity.ideas, ...DATA.I.markets.crypto.ideas].find((x) => x.key === b.key), now = new Date().toISOString();
    DATA.S.unshift({ id: DATA.S.length + 1, id0: b.id, subject: b.id ? "position" : "idea", what: b.what, action: a ? (a.advice.act === "hold" ? "raise" : a.advice.act) : "buy", asset_key: b.key || h.key, connection_id: b.connection_id || (h && h.connection), side: "long", reason: b.reason || "", words: b.words || "", agree: b.agree, score: (a || i).case && (a || i).case.score, price: h ? h.price : 100, name: (h || i).name, usd: a ? a.advice.amount.usd : 3000, units: a ? a.advice.amount.units : null, exit: b.exit, snooze_until: b.days ? new Date(Date.now() + b.days * 864e5).toISOString() : null, created_at: now, stands: true }); return say({ ok: true, id: DATA.S[0].id }); }
  if (u.includes("/george/undo/")) { const s = DATA.S.find((x) => x.id === Number(u.split("/").pop())); s.stands = false; s.undone_at = new Date().toISOString(); return say({ ok: true }); }
  if (u.includes("/george/decisions")) return say({ ok: true, decisions: DATA.S });
  if (u.includes("/trade/plan/save")) return say({ ok: true, plan_id: 7 });
  if (u.includes("/trade/george")) return say({ available: false, context: { storm: { name: "US jobs report", at: "2027-01-08T13:30:00Z" } } });
  if (u.includes("/trade/context")) { await new Promise((r) => setTimeout(r, 120)); const k = new URL(u).searchParams.get("key"); return say(k.includes("AMT") ? { ok: false } : DATA.X[k]); }
  if (u.includes("/george/case")) { const s = new URL(u).searchParams, c = DATA.C[s.get("key")]; await new Promise((r) => setTimeout(r, q.get("slow") ? 6e5 : 150)); return q.get("fail") ? say({}, 500) : q.get("faults") ? say({ ...c, case: { ...c.case, faults: 3 } }) : say(s.get("style") ? c : { ...c, case: null }); }
  if (u.includes("user_preferences")) return q.get("nosave") && o && o.method !== "GET" ? say({ message: "no" }, 500) : say(o && o.method === "GET" ? [{ settings: {} }] : []);
  return real(url, o);
};
