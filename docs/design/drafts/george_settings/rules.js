// George's settings: the numbers each preset fills (head trader, 30 Dec 2026). In the built version these come from provided.py.
export const PRESETS = {
  cautious: { loss: 0.5, total: 3, group: 1.5, hold: 15, brake: 3, first: "steady", rocks: "wait", sell: "third" },
  balanced: { loss: 1, total: 6, group: 3, hold: 20, brake: 6, first: "strong", rocks: "half", sell: "third" },
  bold: { loss: 2, total: 10, group: 6, hold: 30, brake: 10, first: "strong", rocks: "carry", sell: "trail" },
};
export const SAME = { equity: true, crypto: true, buys: "one", orders: 3 };          // not part of a preset
export const RANGE = {
  loss: () => [0.25, 2, 0.25], total: (s) => [Math.max(2, s.loss * 3), 10, 0.5], group: (s) => [Math.max(1, s.loss), Math.min(6, s.total), 0.5],
  hold: () => [10, 30, 1], brake: () => [2, 10, 1],
};
export const nameOf = (s) => Object.keys(PRESETS).find((k) => Object.entries(PRESETS[k]).every(([q, v]) => s[q] === v)) || null;
// a number that another one has overtaken moves with it, so no choice can be impossible
export function fix(s) { const o = { ...s }; for (const k of ["total", "group"]) { const [a, b] = RANGE[k](o); o[k] = Math.min(b, Math.max(a, o[k])); } return o; }
// What the settings do to the same ideas: in order, each takes its money and its risk while there is room
export function fit(s, { money, cash, risk, ideas, holds }) {
  const cap = Math.min(20, s.hold), sales = holds.filter((h) => Math.round(h.share * 10) / 10 >= Math.round(s.hold * 11) / 10).map((h) => ({ ...h, usd: (h.share - s.hold) / 100 * money, risk: h.risk * (1 - s.hold / h.share) }));
  let free = cash + sales.reduce((a, h) => a + h.usd, 0), at = risk - sales.reduce((a, h) => a + h.risk, 0); const groups = {};
  for (const h of holds) { const gone = sales.find((x) => x.name === h.name); groups[h.group] = (groups[h.group] || 0) + h.risk - (gone ? gone.risk : 0); }
  const list = ideas.filter((i) => s[i.market]).sort((a, b) => (s.first === "steady" ? a.exit - b.exit : b.score - a.score)).map((i) => {
    const want = s.loss / 100 * money, usd = Math.min(want / (i.exit / 100), cap / 100 * money), loss = usd * i.exit / 100;
    const why = at + loss > s.total / 100 * money + 0.5 ? "total" : (groups[i.group] || 0) + loss > s.group / 100 * money + 0.5 ? "group" : usd > free + 0.5 ? "cash" : null;
    if (!why) { free -= usd; at += loss; groups[i.group] = (groups[i.group] || 0) + loss; }
    return { ...i, usd, loss, why };
  });
  return { list, sales, free, at, on: list.filter((i) => !i.why) };
}
export const DATA = { money: 100000, cash: 81000, risk: 1000, holds: [{ name: "NVIDIA", share: 19, risk: 1000, group: "Technology" }],
  ideas: [{ name: "Solana", market: "crypto", group: "Crypto", exit: 15, score: 71 }, { name: "Walmart", market: "equity", group: "Consumer staples", exit: 9, score: 64 }, { name: "Eli Lilly", market: "equity", group: "Health care", exit: 12, score: 58 },
    { name: "Caterpillar", market: "equity", group: "Industrials", exit: 11, score: 55 }, { name: "Chainlink", market: "crypto", group: "Crypto", exit: 18, score: 49 }, { name: "JPMorgan", market: "equity", group: "Financials", exit: 10, score: 43 },
    { name: "Bitcoin", market: "crypto", group: "Crypto", exit: 10, score: 38 }, { name: "Coca-Cola", market: "equity", group: "Consumer staples", exit: 7, score: 27 }] };
