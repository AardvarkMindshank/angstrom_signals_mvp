// 🎫 A ticket plan against what happened (Angus, 21 Dec 2026). Pure functions, shared by a trade's page and the trades
// list. Only the member's own steps are judged (cancelling waiting orders when the plan said so, moving the safety
// exit on time and never further away, holding until the plan's exit, the time limit); fills eToro makes at the
// member's prices aren't steps. Steps come from the plan's own log (trade_ticket_plans.events, written by the data
// service's watcher), which only the eToro demo has today: on other platforms the steps say they can't be seen, and
// only the result, the time held and the exits are compared. Whether a trade made money is shown beside, never mixed in.
import { T } from "./i18n.js";

const DAY = 864e5;
const ms = (t) => new Date(t).getTime();
const hours = (a, b) => Math.max(0, Math.round((ms(b) - ms(a)) / 36e5));
const after = (t) => (h) => (h < 1 ? T("within the hour") : h < 48 ? T("{n} hours after the reminder", { n: h }) : T("{n} days after the reminder", { n: Math.round(h / 24) }));

// The trades linked to a plan (all its parts), and the plan's result, in dollars and in R. 1R: what the member stood
// to lose at the first safety exit on what filled (the position's full size, leverage included, × the distance from
// entry to that exit). R = the result divided by that.
export function outcome(plan, trips) {
  const p = (plan && plan.plan) || {};
  const short = plan && plan.side === "short";
  const stop0 = Number(((p.orders || [])[0] || {}).stop) || null;
  let net = 0, risk = 0, invested = 0, closed = 0, units = 0, cost = 0;
  for (const t of trips || []) {
    const inv = Number(t.invested_usd) || 0, e = Number(t.entry_price) || 0, size = inv * (Number(t.leverage) || 1);
    invested += inv;
    if (e > 0) { units += size / e; cost += size; }
    if (stop0 && e > 0) risk += size * Math.abs(e - stop0) / e;
    if (t.closed_at && t.net_result_usd != null) { net += Number(t.net_result_usd); closed += 1; }
  }
  const avg = units > 0 ? cost / units : null;
  const all = (trips || []).length > 0 && closed === (trips || []).length;
  return { net: closed ? net : null, risk: risk || null, r: closed && risk ? net / risk : null, invested, avg, all,
    best: p.tp1 && avg && stop0 ? (short ? avg - p.tp1 : p.tp1 - avg) / Math.abs(avg - stop0) : null };
}

// The member's steps: [{ key, tone: "good" | "warn" | "bad", text, sub }], and whether the log could see them. Every
// step gets a day (24 hours) to be done after the reminder that asked for it; a step that couldn't be done in time
// (the position closed first) isn't counted.
export function steps(plan, trips, now = Date.now()) {
  const ev = (plan && plan.events) || [], p = (plan && plan.plan) || {}, pur = p.purpose || {};
  const sign = plan && plan.side === "short" ? -1 : 1, out = [];
  const seen = plan && plan.account === "demo" && ev.length > 0;
  const open = plan && plan.status !== "done";
  const closes = ev.filter((e) => e.k === "close"), moves = ev.filter((e) => e.k === "move");
  const reminds = ev.filter((e) => e.k === "remind");
  const closedAt = (pid) => { const c = closes.find((x) => String(x.pid) === String(pid)); return c ? ms(c.t) : null; };
  const opened = (trips || []).length ? Math.min(...trips.map((t) => ms(t.opened_at)).filter(Boolean)) : null;
  const limitAt = pur.out_days && opened ? opened + pur.out_days * DAY : null;
  if (seen) {
    const wider = moves.filter((m) => m.removed || (m.to != null && sign * (m.to - m.from) < 0));
    if (moves.length) out.push({ key: "wider", tone: wider.length ? "bad" : "good",
      text: wider.some((m) => m.removed) ? T("Safety exit taken off") : wider.length ? (wider.length === 1 ? T("Safety exit moved further from the price once") : T("Safety exit moved further from the price {n} times", { n: wider.length }))
        : T("Safety exit never moved further from the price") });
    const cut = reminds.find((r) => r.what === "tp1" || r.what === "stop");
    if (cut) {                                          // done when no plan order was left waiting
      const c = ev.find((x) => (x.k === "cancel" || x.k === "fill") && x.left === 0 && ms(x.t) >= ms(cut.t)), h = c ? hours(cut.t, c.t) : null;
      const late = c ? h > 24 : now - ms(cut.t) > DAY;
      if (c || late) out.push({ key: "cancel", tone: !c ? "bad" : late ? "warn" : "good",
        text: !c ? T("Waiting orders not cancelled after the reminder") : late ? T("Waiting orders cancelled late") : T("Waiting orders cancelled when the plan said so"),
        sub: c ? after()(h) : null });
    }
    const trails = reminds.filter((r) => r.what === "trail");
    let onTime = 0, late = 0, missed = 0;
    for (const r of trails) {
      const level = Number(String(r.view || "").replace(/^trail-/, "")), parts = r.parts && r.parts.length ? r.parts : [null];
      let worst = 0, gone = false, undone = false;
      for (const pid of parts) {                        // every part open at the reminder should move
        const m = moves.find((x) => (pid == null || String(x.pid) === String(pid)) && ms(x.t) >= ms(r.t) && x.to != null && sign * (x.to - level) >= -Math.abs(level) * 1e-4);
        const shut = pid == null ? null : closedAt(pid);
        if (m && (!shut || ms(m.t) <= shut)) worst = Math.max(worst, ms(m.t) - ms(r.t));
        else if (shut && shut - ms(r.t) <= DAY) gone = true;        // closed before there was a day to act
        else undone = true;
      }
      if (undone) { if (now - ms(r.t) > DAY) missed += 1; } else if (worst || !gone) { if (worst <= DAY) onTime += 1; else late += 1; }
    }
    const n = onTime + late + missed;
    if (n) out.push({ key: "trail", tone: missed ? "bad" : late ? "warn" : "good",
      text: T("Safety exit moves: {k} of {n} on time", { k: onTime, n }),
      sub: late || missed ? [late ? T("{n} late", { n: late }) : "", missed ? T("{n} not made", { n: missed }) : ""].filter(Boolean).join(" · ") : null });
    // a close by hand is the plan's own exit after a close-now, long-term exit or earnings reminder, or the time limit
    const exits = reminds.filter((r) => r.what === "past" || r.what === "exit10" || r.what === "earn").map((r) => ms(r.t));
    const allowed = (c) => exits.some((x) => ms(c.t) >= x) || (limitAt && ms(c.t) >= limitAt && !plan.tp1_at);
    const byHand = closes.filter((c) => c.how === "closed");
    if (closes.length && !open) {
      const early = byHand.filter((c) => !allowed(c));
      out.push({ key: "held", tone: early.length ? "bad" : "good",
        text: early.length ? T("Closed by hand before the plan's exit") : T("Held until the plan's exit") });
    }
    const exitCall = reminds.find((r) => r.what === "past" || r.what === "exit10");
    if (exitCall) {
      const c = closes.find((x) => ms(x.t) >= ms(exitCall.t)), h = c ? hours(exitCall.t, c.t) : null;
      if (c || now - ms(exitCall.t) > DAY) out.push({ key: "exit", tone: c && h <= 24 ? "good" : c ? "warn" : "bad",
        text: c && h <= 24 ? T("Closed when the plan's exit said so") : c ? T("Closed late after the plan's exit") : T("Not closed after the plan's exit"), sub: c ? after()(h) : null });
    }
  }
  if (limitAt && (trips || []).length) {               // the time limit, in calendar days; a day's grace to close
    const end = Math.max(...trips.map((t) => (t.closed_at ? ms(t.closed_at) : now)));
    const over = !plan.tp1_at && end > limitAt + DAY;
    if (!open || over) out.push({ key: "time", tone: over ? "bad" : "good",
      text: over ? T("Held past the time limit without reaching take profit 1") : T("Out within the time limit") });
  }
  const good = out.filter((s) => s.tone === "good").length;
  return { items: out, kept: good, of: out.length, seen, late: out.filter((s) => s.tone === "warn").length };
}

// Plans kept in full against plans not, with the average R of each: shown only with at least 20 closed plans on each
// side (fewer is noise), and then as a pattern, not proof.
export function keptVsNot(rows, least = 20) {
  const yes = rows.filter((x) => x.of && x.kept === x.of && x.r != null), no = rows.filter((x) => x.of && x.kept < x.of && x.r != null);
  const avg = (a) => (a.length ? a.reduce((s, x) => s + x.r, 0) / a.length : null);
  return { yes: yes.length, no: no.length, yesR: avg(yes), noR: avg(no), ready: yes.length >= least && no.length >= least };
}

// The member's ticket plans that reached a position (any platform), for the trades list: key → plan, where the key
// is the trade's own ("d|<position>" on the eToro demo, "<connection>|<position>" elsewhere).
export async function ticketPlans(supabase) {
  const { data, error } = await supabase.from("trade_ticket_plans")
    .select("id,account,platform,connection_id,side,style,created_at,plan,links,tp1_at,events,status").in("status", ["open", "done"])
    .order("created_at", { ascending: false }).limit(500);
  if (error) throw error;
  const by = {};
  for (const p of data || []) for (const pid of (p.links || {}).positions || []) by[(p.account === "demo" ? "d" : p.connection_id) + "|" + pid] = p;
  return by;
}
export const tripPlanKey = (t) => (t.demo ? "d" : t.connection_id) + "|" + t.position_id;

const MISSED = () => ({ wider: T("safety exit moved further away"), cancel: T("waiting orders not cancelled on time"), trail: T("safety exit moves late"),
  held: T("closed by hand early"), exit: T("late after the plan's exit"), time: T("held past the time limit") });
// Across the plans behind the listed trades: steps kept, the step most often missed, and kept against not kept in R.
export function summary(byKey, trips) {
  const plans = {}, parts = {};
  for (const t of trips) { const p = byKey[tripPlanKey(t)]; if (p) { plans[p.id] = p; (parts[p.id] = parts[p.id] || []).push(t); } }
  let kept = 0, of = 0; const miss = {}; const rows = [];
  for (const p of Object.values(plans)) {
    const st = steps(p, parts[p.id]), o = outcome(p, parts[p.id]);
    kept += st.kept; of += st.of;
    for (const x of st.items) if (x.tone !== "good") miss[x.key] = (miss[x.key] || 0) + 1;
    if (o.all) rows.push({ kept: st.kept, of: st.of, r: o.r });
  }
  const top = Object.entries(miss).sort((a, b) => b[1] - a[1])[0];
  return { plans: Object.keys(plans).length, kept, of, most: top ? { what: MISSED()[top[0]] || top[0], n: top[1] } : null, vs: keptVsNot(rows) };
}
