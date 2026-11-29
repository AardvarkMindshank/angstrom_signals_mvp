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

// The newest run of days checked in without a gap, counting back from today (or yesterday, if today is still open).
export function streak(days, today) {
  const done = (d) => { const r = days[d]; return !!(r && (r.checked_in_at || r.mood)); };
  let d = done(today) ? today : new Date(new Date(today + "T12:00:00Z").getTime() - 864e5).toISOString().slice(0, 10);
  let n = 0;
  while (done(d) && n < 400) { n += 1; d = new Date(new Date(d + "T12:00:00Z").getTime() - 864e5).toISOString().slice(0, 10); }
  return n;
}

