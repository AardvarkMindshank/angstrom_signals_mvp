// 🧭 George's page: what fits the money (docs/design/whole_trade.md, G). Pure sums, no trading rule: the ideas, their plans and
// the changes to positions come from the funnels and the ticket's own plan(); here they are only added up. Tested in Node.
const sum = (l, f) => l.reduce((a, x) => a + (f(x) || 0), 0);

// platforms: [{id, cash}] · sales: [{id, conn, usd, risk, on, state}] · ideas: [{key, conn, total, loss, crypto, score, state}] best first
// state: null (open), "waiting" (planned, not seen on the platform yet), "done" (seen there), "out" (dismissed)
// ticks: {key: true|false}, what the member chose; the rest start ticked while they fit, best first (Angus, 29 Dec 2026)
// risk: {now, limit, crypto, cryptoLimit} in money. A sale or purchase the platform already shows is in its cash and in the risk.
// gates: what George's settings add (rooms(), below); without them only money and risk decide.
export function book({ platforms, sales, ideas, ticks = {}, risk, gates: G = null }) {
  const cash = Object.fromEntries(platforms.map((p) => [p.id, p.cash])), open = sales.filter((s) => s.on && s.state !== "done" && s.state !== "out");
  const coming = (id) => sum(open.filter((s) => s.conn === id), (s) => s.usd), room = Object.fromEntries(platforms.map((p) => [p.id, p.cash == null ? null : p.cash + coming(p.id)]));
  const at = { all: risk.now - sum(open, (s) => s.risk), crypto: risk.crypto - sum(open.filter((s) => s.crypto), (s) => s.risk) };
  const over = (x) => at.all + x.loss > risk.limit + 0.5 ? "risk" : x.crypto && at.crypto + x.loss > risk.cryptoLimit + 0.5 ? "crypto" : null;
  const g = G && { ...G, market: { ...G.market }, rate: { ...G.rate }, style: { ...G.style } };
  if (g) for (const s of open) { const v = s.size ?? s.usd; g.cash += s.usd; if (s.market) g.market[s.market] -= v; if (s.rate) g.rate[s.rate] -= v; if (s.style) g.style[s.style] -= v; }
  // the first of the settings an idea would break. A small slack, so rounding never decides
  const shut = (x) => (!g ? null : g.unread ? "unread" : x.release ? "release" : g.brake ? "brake" : g.open >= g.most.open ? "open" : g.today >= g.most.day ? "day" : (g.market[x.market] || 0) + x.total > g.most.market + 1 ? "market"
    : x.rate !== "low" && g.reading ? "reading" : x.rate !== "low" && (g.rate[x.rate] || 0) + x.total > g.most[x.rate] + 1 ? x.rate : (g.style[x.style] || 0) + x.total > g.most[x.style] + 1 ? "style" : g.cash - x.total < g.most.cash - 1 ? "spare" : null);
  const lacks = (x) => (room[x.conn] == null ? "cash" : x.total > room[x.conn] + 1 ? "money" : over(x) || shut(x));
  const on = {}, why = {}, take = (x) => { on[x.key] = true; if (room[x.conn] != null) room[x.conn] -= x.total; at.all += x.loss; if (x.crypto) at.crypto += x.loss;
    if (g) { g.open += 1; if (x.state !== "waiting") g.today += 1; g.cash -= x.total; g.market[x.market] = (g.market[x.market] || 0) + x.total; g.rate[x.rate] = (g.rate[x.rate] || 0) + x.total; g.style[x.style] = (g.style[x.style] || 0) + x.total; } };
  const live = ideas.filter((x) => x.total > 0 && x.state !== "out" && x.state !== "done");
  for (const x of live.filter((y) => y.state === "waiting")) take(x);            // already planned: its money and risk are spoken for
  const rest = live.filter((y) => y.state !== "waiting");
  for (const x of [...rest.filter((y) => ticks[y.key] === true), ...rest.filter((y) => ticks[y.key] === undefined)]) if (!lacks(x)) take(x);
  for (const x of rest) {
    const no = on[x.key] ? null : lacks(x);
    if (no === "money") why[x.key] = { code: no, need: x.total - room[x.conn] };
    else if (no) why[x.key] = { code: no };
    else if (x.total > cash[x.conn] + 1) {                                  // it fits only once a sale is done
      const mine = open.filter((s) => s.conn === x.conn && s.usd > 0), one = mine.filter((s) => cash[x.conn] + s.usd >= x.total - 1);
      why[x.key] = { code: "sell", first: (one.length ? one : mine).map((s) => s.name), any: one.length > 1, short: (one.length ? one : mine).every((s) => s.short), free: cash[x.conn] };
    }
  }
  return { on, why, room, cash, risk: at.all, crypto: at.crypto, blocked: Object.fromEntries(rest.map((x) => [x.key, !on[x.key] && !!lacks(x)])) };
}

// Left and right of the picture. What the platform already shows is drawn as done and taken back out of its cash.
export function flow({ platforms, sales, ideas, on }) {
  const src = [], dst = [];
  for (const p of platforms) {
    const s = sales.filter((x) => x.conn === p.id && x.on && x.state !== "out" && x.usd > 0), b = ideas.filter((x) => x.conn === p.id && (x.state === "done" || on[x.key]));
    if (!s.length && !b.length && !(p.cash > 0)) continue;
    const start = Math.max(0, (p.cash || 0) - sum(s.filter((x) => x.state === "done"), (x) => x.usd) + sum(b.filter((x) => x.state === "done"), (x) => x.total));
    const left = Math.max(0, start + sum(s, (x) => x.usd) - sum(b, (x) => x.total));
    src.push({ id: "c" + p.id, at: p.id, cash: true, style: "cash", usd: start }, ...s.map((x) => ({ id: x.id, at: p.id, name: x.name, part: x.part, short: x.short, style: x.style, usd: x.usd, done: x.state === "done" })));
    dst.push(...b.map((x) => ({ id: x.key, at: p.id, name: x.name, held: x.held, style: x.style, usd: x.total, done: x.state === "done" })), { id: "s" + p.id, at: p.id, cash: true, style: "cash", usd: left });
  }
  const t = (l, d) => sum(l.filter((n) => !n.cash && (!d || n.done)), (n) => n.usd);
  return { src, dst, selling: t(src), sold: t(src, true), buying: t(dst), bought: t(dst, true), left: sum(dst.filter((n) => n.cash), (n) => n.usd) };
}

// Which parts of a holding a safety exit at `exit` is for: those without one, and (unless some have none) those whose own is further away.
// A part whose own exit is closer to the price keeps it; a
// difference too small to see is no move
export const moves = (rows, side, exit, bare) => (exit > 0 ? rows.filter((p) => !p.stop || (!bare && (side === "short" ? -1 : 1) * (exit - p.stop) > exit * 5e-5)) : []);

// ---- George's settings (the board agreed 10-11 Dec 2026). s: the settings, B: the board's numbers (provided.GEORGE, sent by the server)
export const numbersOf = (s, B) => (s.risk.level === "custom" && s.risk.own ? s.risk.own : B.risk[s.risk.level] || B.risk.balanced);
export const sharesOf = (s, B) => { const m = s.mix.level === "custom" && s.mix.own ? s.mix.own : B.mix[s.mix.level] || B.mix.balanced; return { ...m, cash: 100 - m.day - m.swing - m.long }; };
// How far each style may go: [least, most], after what the sea and the tide take off (sea: {sea, tide}; unknown takes nothing)
export function bandsOf(s, B, sea) {
  const m = sharesOf(s, B), off = s.mix.moves && sea ? ((B.sea[sea.sea] || {})[sea.tide] || 0) : 0;
  const out = Object.fromEntries(Object.entries(B.band).map(([k, [below, above]]) => [k, [below == null ? 0 : Math.max(0, m[k] - below), Math.min(100, m[k] + above)]]));
  out.swing[1] = Math.max(0, out.swing[1] - off); out.cash[0] = Math.min(100, out.cash[0] + off / 2);
  return { ...out, off };
}
// An idea's or a trade's risk, from its usual day as % of its price. Unknown is high; a coin is never low
export const rateOf = (day, market, B) => (!(day > 0) || day >= B.rating.high ? "high" : day >= B.rating.med || market === "crypto" ? "med" : "low");
// Is a Fed decision, CPI or a jobs report close enough to matter now?
export const releaseNear = (list, B, now = Date.now()) => (list || []).find((r) => { const t = Date.parse(r.at); return now >= t - B.release_hours[0] * 36e5 && now < t + B.release_hours[1] * 36e5; }) || null;
// The platform George uses in a market: ticked ones that trade it, the preferred first. rows: [{platform, trades}], holds: {platform: {market: true}}
export function ticksOf(s, rows, holds) {
  const codes = [...new Set(rows.map((r) => r.platform))], can = (p, m) => rows.some((r) => r.platform === p && (r.trades || []).includes(m));
  return Object.fromEntries(["equity", "crypto"].map((m) => { const any = codes.some((p) => can(p, m) && (holds[p] || {})[m]);
    return [m, codes.filter((p) => can(p, m) && ((s.platforms.on[p] || {})[m] ?? (any ? !!(holds[p] || {})[m] : true)))]; }));
}
export const placeOf = (s, on, m, last) => (on[m].includes(s.platforms.first[m]) ? s.platforms.first[m] : on[m].includes(last) ? last : on[m][0] || null);
// The plan an idea starts with: one order at the price now unless a place or a number of steps is picked
export function startOf(s, regime) {
  const l = s.ladder, single = l.place === "auto" && l.steps === "auto", up = String(regime || "").startsWith("trending");
  return { place: single ? "single" : l.place === "auto" ? "moves" : l.place, orders: single ? 1 : l.steps === "auto" ? 3 : l.steps, market: l.shape === "equal" ? "consolidating" : l.shape === "bigger" || single || up ? "trending" : "consolidating" };
}
// Down this month, in % of what the money was when it began: closed trades, and trades opened this month and still held
export const monthOf = (month, open, total) => { const made = ((month || {}).closed || 0) + (open || 0), start = total - made; return start > 0 ? (made / start) * 100 : 0; };
// What the settings leave room for. trades: [{market, style, rate, size, fund, copied}], every open holding; open: George's own ideas still held; today: plans saved today
export function rooms({ s, B, total, cash, trades, open, today, month, sea }) {
  const n = numbersOf(s, B), own = trades.filter((t) => t.style !== "hold" && !t.copied), add = (l, k) => l.reduce((o, t) => ({ ...o, [t[k]]: (o[t[k]] || 0) + t.size }), {}), out = (l) => sum(l, (t) => t.worth ?? t.size);
  const trading = Math.max(0, total - out(trades.filter((t) => t.style === "hold" || t.copied))), b = bandsOf(s, B, sea), of = (p, m = total) => (p / 100) * m;
  return { market: add(trades.filter((t) => !t.fund), "market"), rate: add(own, "rate"), style: add(own, "style"), cash, open, today, brake: month <= -n.brake, month,
    most: { market: of(n.market), med: of(n.med), high: of(n.high), swing: of(b.swing[1], trading), long: of(b.long[1], trading), cash: of(b.cash[0], trading), open: n.open, day: n.day } };
}
