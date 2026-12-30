// 🧭 George's page: what fits the money (docs/design/whole_trade.md, G). Pure sums, no trading rule: the ideas, their plans and
// the changes to positions come from the funnels and the ticket's own plan(); here they are only added up. Tested in Node.
const sum = (l, f) => l.reduce((a, x) => a + (f(x) || 0), 0);

// platforms: [{id, cash}] · sales: [{id, conn, usd, risk, on, state}] · ideas: [{key, conn, total, loss, crypto, score, state}] best first
// state: null (open), "waiting" (planned, not seen on the platform yet), "done" (seen there), "out" (dismissed)
// ticks: {key: true|false}, what the member chose; the rest start ticked while they fit, best first (Angus, 29 Dec 2026)
// risk: {now, limit, crypto, cryptoLimit} in money. A sale or purchase the platform already shows is in its cash and in the risk.
export function book({ platforms, sales, ideas, ticks = {}, risk }) {
  const cash = Object.fromEntries(platforms.map((p) => [p.id, p.cash])), open = sales.filter((s) => s.on && s.state !== "done" && s.state !== "out");
  const coming = (id) => sum(open.filter((s) => s.conn === id), (s) => s.usd), room = Object.fromEntries(platforms.map((p) => [p.id, p.cash == null ? null : p.cash + coming(p.id)]));
  const at = { all: risk.now - sum(open, (s) => s.risk), crypto: risk.crypto - sum(open.filter((s) => s.crypto), (s) => s.risk) };
  const over = (x) => at.all + x.loss > risk.limit + 0.5 ? "risk" : x.crypto && at.crypto + x.loss > risk.cryptoLimit + 0.5 ? "crypto" : null;
  const lacks = (x) => (room[x.conn] == null ? "cash" : x.total > room[x.conn] + 1 ? "money" : over(x));
  const on = {}, why = {}, take = (x) => { on[x.key] = true; room[x.conn] -= x.total; at.all += x.loss; if (x.crypto) at.crypto += x.loss; };
  const live = ideas.filter((x) => x.total > 0 && x.state !== "out" && x.state !== "done");
  for (const x of live.filter((y) => y.state === "waiting")) if (room[x.conn] != null) take(x);            // already planned: its money is spoken for
  const rest = live.filter((y) => y.state !== "waiting");
  for (const x of [...rest.filter((y) => ticks[y.key] === true), ...rest.filter((y) => ticks[y.key] === undefined)]) if (!lacks(x)) take(x);
  for (const x of rest) {
    const no = on[x.key] ? null : lacks(x);
    if (no === "money") why[x.key] = { code: no, need: x.total - room[x.conn] };
    else if (no) why[x.key] = { code: no };
    else if (x.total > cash[x.conn] + 1) {                                  // it fits only once a sale is done
      const mine = open.filter((s) => s.conn === x.conn && s.usd > 0), one = mine.filter((s) => cash[x.conn] + s.usd >= x.total - 1);
      why[x.key] = { code: "sell", first: (one.length ? one : mine).map((s) => s.name), any: one.length > 1, free: cash[x.conn] };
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
    src.push({ id: "c" + p.id, at: p.id, cash: true, style: "cash", usd: start }, ...s.map((x) => ({ id: x.id, at: p.id, name: x.name, part: x.part, style: x.style, usd: x.usd, done: x.state === "done" })));
    dst.push(...b.map((x) => ({ id: x.key, at: p.id, name: x.name, held: x.held, style: x.style, usd: x.total, done: x.state === "done" })), { id: "s" + p.id, at: p.id, cash: true, style: "cash", usd: left });
  }
  const t = (l, d) => sum(l.filter((n) => !n.cash && (!d || n.done)), (n) => n.usd);
  return { src, dst, selling: t(src), sold: t(src, true), buying: t(dst), bought: t(dst, true), left: sum(dst.filter((n) => n.cash), (n) => n.usd) };
}

// Has a planned change shown up on the platform? The holdings are what the platform last said; `was` is the holding when it was planned.
export function seen(d, holdings, readAt) {
  if (!(readAt && Date.parse(readAt) > Date.parse(d.created_at))) return false;           // not read since
  const now = holdings.find((h) => h.connection === d.connection_id && h.key === d.asset_key && h.side === d.side), was = (d.advice || {}).was || {};
  if (d.subject === "idea") return !!now && (now.units || 0) > (was.units || 0) * 1.0001;
  if (d.advice.act === "close") return !now;
  if (d.advice.act === "part") return !now || now.units < (was.units || 0) * 0.995;
  const to = d.advice.exit, s = now ? now.stops : [];
  return !!now && now.no_stop === 0 && s.length > 0 && (d.side === "short" ? Math.max(...s) <= to * 1.005 : Math.min(...s) >= to * 0.995);
}
