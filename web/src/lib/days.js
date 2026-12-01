// 📔 Days for the Journal (29 Nov 2026): plain dates ("YYYY-MM-DD") in the member's time zone, and how a day went.
// No imports, so the tests can run it with Node.

// ---- days in a time zone -------------------------------------------------------------------------------------------
const zoneFmt = {};
// "YYYY-MM-DD" for a moment, in the zone.
export function dayIn(when, zone) {
  const z = zone || undefined;
  const k = z || "_";
  if (!zoneFmt[k]) { try { zoneFmt[k] = new Intl.DateTimeFormat("en-CA", { timeZone: z, year: "numeric", month: "2-digit", day: "2-digit" }); } catch (e) { zoneFmt[k] = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" }); } }
  const d = when instanceof Date ? when : new Date(when);
  return isNaN(d) ? "" : zoneFmt[k].format(d);
}
export const todayIn = (zone) => dayIn(new Date(), zone);
// A calendar day moved by n days (no time zone involved: the day is just a date).
export function shiftDay(day, n) {
  const d = new Date(day + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
export const weekdayOf = (day) => (new Date(day + "T12:00:00Z").getUTCDay() + 6) % 7;   // Monday 0 … Sunday 6
export const mondayOf = (day) => shiftDay(day, -weekdayOf(day));
export const monthStart = (day) => day.slice(0, 8) + "01";
export function monthDays(day) {
  const first = monthStart(day);
  const next = shiftDay(first, 32).slice(0, 8) + "01";
  const out = []; for (let d = first; d < next; d = shiftDay(d, 1)) out.push(d);
  return out;
}
export const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || "")) && !isNaN(new Date(s + "T12:00:00Z"));

// How a day went against its plan, from the points answered: "k" all kept, "n" none kept, "p" in between; "c" checked
// in without answering any plan point; "" no check-in.
export function dayState(row) {
  if (!row) return "";
  const answered = (row.plan || []).map((p) => p.s).filter(Boolean);
  if (answered.length) {
    if (answered.every((s) => s === "k")) return "k";
    if (!answered.includes("k") && !answered.includes("p")) return "n";
    return "p";
  }
  return row.checked_in_at || row.mood ? "c" : "";
}

// ---- trading days (1 Dec 2026) ------------------------------------------------------------------------------------
// The Journal's numbers count only the days the member traded. A trading day: they marked it so ("traded": true), or,
// unless they marked it "didn't trade" (false), a day they opened or closed a trade of their own, or charted a course
// (deciding to stay out is part of trading). Copied trades, staking rewards and airdrops never make a trading day.
// Holding positions without touching them does not.
export const checkedIn = (r) => !!(r && (r.checked_in_at || r.mood));
export const hasCourse = (r) => !!(r && r.plan && r.plan.length);
export function tradingDay(r, traded) {
  if (r && r.traded === true) return true;
  if (r && r.traded === false) return false;
  return !!traded || hasCourse(r);
}
// A trading day fully journaled: a course charted, and a check-in on how it went.
export const journaled = (r) => hasCourse(r) && checkedIn(r);

// The newest trading day before a day (searching back to "from"), or null. tradedOn(day): trades that day.
export function lastTradingDay(days, tradedOn, before, from) {
  for (let d = shiftDay(before, -1); d >= from; d = shiftDay(d, -1)) if (tradingDay(days[d], tradedOn(d))) return d;
  return null;
}

// Trading days in a row fully journaled, counting back from today; days off never break it. Today, while not yet
// checked in, is still open; so is the last trading day before it, as its check-in is this morning's first step.
export function streak(days, tradedOn, today, from) {
  let n = 0, seen = false;
  for (let d = today; d >= from; d = shiftDay(d, -1)) {
    const r = days[d];
    if (!tradingDay(r, tradedOn(d))) continue;
    if (journaled(r)) n += 1;
    else if (d === today && !checkedIn(r)) { /* still open */ }
    else if (d < today && !seen && !checkedIn(r)) { /* this morning's check-in */ }
    else break;
    if (d < today) seen = true;
  }
  return n;
}
