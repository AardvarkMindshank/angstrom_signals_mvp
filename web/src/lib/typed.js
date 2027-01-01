// A number as people type it, in any of the app's languages (1 Jan 2027: German "0,512" was read as 512 and "49.500" as 49.5).
// One kind of mark used once, with exactly three digits after it ("49.500", "1,250"), can be thousands or decimals; the reading nearer to the
// price now (near) is the one meant. Without a price: a comma is thousands and a dot is decimals, except after a lone 0. Anything unclear is NaN.
export function typed(text, near) {
  const t = String(text ?? "").trim().replace(/^[$€£]\s*/, "").replace(/[\s\u00a0\u202f'’]/g, "");
  if (!/^\d*(?:[.,]\d+)*$/.test(t) || !/\d/.test(t)) return NaN;
  const marks = t.match(/[.,]/g) || [], plain = (s, decimal) => Number(s.replace(decimal === "," ? /\./g : /,/g, "").replace(",", "."));
  if (!marks.length) return Number(t);
  const grouped = (m) => new RegExp(`^[1-9]\\d{0,2}(\\${m}\\d{3})+$`).test(t);
  if (new Set(marks).size === 2) {                                   // both used: the last one is the decimal mark, the other must group by threes
    const last = marks[marks.length - 1], other = last === "," ? "." : ",";
    return new RegExp(`^[1-9]\\d{0,2}(\\${other}\\d{3})+\\${last}\\d+$`).test(t) ? plain(t, last) : NaN;
  }
  const m = marks[0];
  if (marks.length > 1) return grouped(m) ? Number(t.split(m).join("")) : NaN;
  const decimal = plain(t, m);
  if (!grouped(m)) return decimal;
  const thousands = Number(t.replace(m, ""));
  if (near > 0) return Math.abs(Math.log(thousands / near)) < Math.abs(Math.log(decimal / near)) ? thousands : decimal;
  return m === "," ? thousands : decimal;
}
