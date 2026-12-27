import { lang, T } from "./i18n.js";

// Formatters follow the member's language (Thai with the Gregorian calendar, as elsewhere in MarketNavi).
const loc = () => ({ "zh-CN": "zh-CN", "pt-BR": "pt-BR", th: "th-TH-u-ca-gregory" }[lang] || lang || "en");
const memo = {};
const fmt = (kind, opts, Ctor = Intl.NumberFormat) => {
  const k = `${loc()}|${kind}`;
  if (!memo[k]) memo[k] = new Ctor(loc(), opts);
  return memo[k];
};
const nf0 = () => fmt("n0", { maximumFractionDigits: 0 });
const nf1 = () => fmt("n1", { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const nf2 = () => fmt("n2", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const num = (v) => (v == null ? "—" : nf0().format(v));
// Small amounts keep their cents, so an average of a few cents isn't shown as "$0".
export function money(v, signed = true) {
  if (v == null) return "—";
  const s = "$" + (Math.abs(v) < 10 && v !== 0 ? nf2().format(Math.abs(v)) : nf0().format(Math.abs(Math.round(v))));
  if (!signed) return (v < 0 ? "−" : "") + s;
  return (v > 0 ? "+" : v < 0 ? "−" : "") + s;
}
export function pct(v, digits = 0, signed = true) {
  if (v == null) return "—";
  const body = (digits ? nf1() : nf0()).format(Math.abs(v)) + "%";
  if (!signed) return (v < 0 ? "−" : "") + body;
  return (v > 0 ? "+" : v < 0 ? "−" : "") + body;
}
export const price = (v) => (v == null ? "—" : fmt("p", { maximumSignificantDigits: 5 }).format(v));
export const tone = (v) => (v == null ? "" : v >= 0 ? "good" : "bad");
const parse = (d) => new Date(String(d).slice(0, 10) + "T12:00:00Z");
const dt = (kind, opts) => fmt(kind, opts, Intl.DateTimeFormat);
export const monthYear = (d) => (d ? dt("my", { month: "short", year: "numeric" }).format(parse(d)) : "—");
export const dayMonthYear = (d) => (d ? dt("dmy", { day: "numeric", month: "short", year: "numeric" }).format(parse(d)) : "—");
export const dayMonth = (d) => (d ? dt("dm", { day: "numeric", month: "short" }).format(parse(d)) : "—");
export const stamp = (iso) => (iso ? dt("st", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(iso)) : "—");
export const when = (iso) => (iso ? dt("wh", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(iso)) : "—");
export const monthNames = () => Array.from({ length: 12 }, (_, i) => dt("mn", { month: "short" }).format(new Date(Date.UTC(2026, i, 15))));
// Prices in dollars: more digits for small prices (a coin at $0.0042), fewer for large ones.
export const usd = (v) => (v == null ? "—" : (v < 0 ? "−$" : "$") + fmt(Math.abs(v) >= 1000 ? "u0" : Math.abs(v) >= 1 ? "u2" : "u5",
  Math.abs(v) >= 1000 ? { maximumFractionDigits: 0 } : Math.abs(v) >= 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumSignificantDigits: 4 }).format(Math.abs(v)));
export const compact = (v) => (v == null ? "—" : "$" + fmt("cp", { notation: "compact", maximumFractionDigits: 1 }).format(v));
export const signed = (v) => (v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + nf0().format(Math.abs(Math.round(v))));
// A date alone ("2026-12-27") is that calendar day everywhere, so it is read and shown in UTC (27 Dec 2026: in New York
// it said the day before); a moment is shown on the member's own day.
export const weekday = (iso) => {
  if (!iso) return "—";
  const o = { weekday: "short", day: "numeric", month: "short" };
  return (/^\d{4}-\d\d-\d\d$/.test(iso) ? dt("wdu", { ...o, timeZone: "UTC" }) : dt("wd", o)).format(new Date(iso));
};

// A moment that can change (a check, a close, when something began): always a time, in the member's own time zone,
// with the day of the week (5 Dec 2026: a date alone, read in UTC, made Friday's US close look like "Dec 4" in Bangkok).
// Never pass a timestamp to dayMonth / dayMonthYear, which are for calendar dates only.
export const moment = (iso) => (iso ? dt("mo", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(iso)) : "—");
export const clock = (iso) => (iso ? dt("ck", { hour: "2-digit", minute: "2-digit" }).format(new Date(iso)) : "—");
export function ago(iso, now = Date.now()) {
  if (!iso) return "";
  const m = (now - new Date(iso).getTime()) / 6e4;
  if (m < 0) return "";
  return m < 90 ? T("{n} min ago", { n: Math.max(1, Math.round(m)) }) : m < 2880 ? T("{n} hours ago", { n: Math.round(m / 60) }) : T("{n} days ago", { n: Math.round(m / 1440) });
}
// The day a moment fell on, in the member's own time zone (for tables of trades: a timestamp, so not dayMonthYear).
export const dayOf = (iso) => (iso ? dt("do", { day: "numeric", month: "short", year: "numeric" }).format(new Date(iso)) : "—");
// The day a moment fell on, short ("5 Dec"), in the member's own time zone: chart axes of timestamped candles.
export const dayMonthOf = (iso) => (iso ? dt("dmo", { day: "numeric", month: "short" }).format(new Date(iso)) : "—");
// The weekday and day a moment fell on ("Fri, Dec 4"), in the member's own time zone: zoomed-in chart axes.
export const dayNameOf = (iso) => (iso ? dt("dn", { weekday: "short" }).format(new Date(iso)) : "—");
export const weekdayOf = (iso) => (iso ? dt("wdo", { weekday: "short", day: "numeric", month: "short" }).format(new Date(iso)) : "—");
// A calendar date with its weekday ("Thu 29 Jan"): for dates such as a report day, not timestamps.
export const dateWeekday = (d) => (d ? dt("dwd", { weekday: "short", day: "numeric", month: "short" }).format(parse(d)) : "—");
