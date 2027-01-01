// 🎫 The trade ticket's plan (docs/design/trade.md; mock-up approved by Angus, 21 Dec 2026). Pure functions: the
// ticket calls plan() with the server's context (service/trade_ticket.py) and the member's choices, and draws what
// comes back. The entry ladder is the Pro chart Ladder's own engine (planByMoves / planOnFib), so both always agree.
// The server re-checks every number before any order is sent (the executor, trade.md section 7).
import { planByMoves, planOnFib, safetyExit } from "../pages/asset/pro/Ladder.jsx";

export const STYLES = ["day", "swing", "long"];
export const HOLD_DAYS = { swing: 10, long: 90 };         // a style's typical holding time, for events and costs
const TP1_R = { swing: 2, long: null };                  // take-profit 1 at 2R for a swing; long-term trails only
const TP1_SHARE = { swing: 1 / 3, long: 0 };
const TRAIL = { swing: 2.5, long: 3 };                   // the trailing stop's distance: daily (swing) or weekly (long) ranges

// plan(ctx, choice) -> everything the ticket shows. choice: {side, style, market ("trending"|"consolidating"),
// orders, place ("moves"|"fib"|"single"), deepest, prices: [overrides], stop (override), tp1 (override), risk
// ("cautious"|"balanced"|"bold"), capital, platform (code), smaller (true: halve the size when a big event falls
// inside the holding time)}
const num = (v) => (v == null || v === "" || !isFinite(Number(v)) ? null : Number(v));
export function plan(ctx, ch) {
  const style = ch.style === "long" ? "long" : "swing";
  const side = ch.side === "short" ? "short" : "long", sign = side === "long" ? 1 : -1;
  const atr = style === "long" ? (ctx.atr_week || ctx.atr * 2.2) : ctx.atr;
  const price = ctx.price;
  const pf = (ctx.platforms || []).find((p) => p.code === ch.platform) || (ctx.platforms || [])[0] || { fee_pct: 0, min_stop_pct: 0 };
  // 1. The entry: one price, or the ladder (the Pro chart's engine), with any price the member typed over it
  let lad;
  if (ch.place === "single") {
    const p = ch.prices && ch.prices[0] > 0 ? ch.prices[0] : price;
    lad = { ok: true, rows: [{ n: 1, price: p, share: 1, moves: Math.abs(p - price) / atr }], avg: p };
  } else if (ch.place === "fib") {
    const sw = (ctx.swings || {})[side] || {};
    lad = planOnFib(ctx, price, atr, sw.low, sw.high, side, ch.market, ch.orders);
  } else {
    lad = planByMoves(ctx, price, atr, side, ch.market, ch.orders, ch.deepest);
  }
  if (!lad || !lad.ok) return { ok: false, reason: (lad && lad.reason) || "no_plan" };
  const rows = lad.rows.map((r, i) => {
    const p = ch.prices && ch.prices[i] > 0 ? ch.prices[i] : r.price;
    return { ...r, price: p, moves: Math.abs(p - price) / atr, pct: (p / price - 1) * 100 };
  });
  const avg = 1 / rows.reduce((a, r) => a + r.share / r.price, 0);
  const deepest = side === "long" ? Math.min(...rows.map((r) => r.price)) : Math.max(...rows.map((r) => r.price));
  // 2. The safety exit. Swing: the engine's one rule (Ladder.jsx safetyExit), worked out again whenever an order's price
  // changes. Long-term: 3 weekly ranges. The member can move it, but never to the wrong side of an order (it would be
  // hit before that order could fill); a price the member set is never moved by the plan
  let stop, why, badStop = false;
  if (style === "long") { stop = avg - sign * 3 * atr; why = "weekly"; }
  else {
    const sw = (ctx.exit_swings || {})[side] || {};
    ({ stop, why } = safetyExit(rows, atr, side, side === "long" ? sw.low : sw.high));
  }
  if (ch.stop > 0) {
    stop = ch.stop; why = "yours";             // kept as typed, even on the wrong side of an order: the warning is about this price
  }
  if (style === "long" && why !== "yours" && sign * (deepest - stop) <= 0) stop = deepest - sign * 0.5 * atr;
  if (sign * (deepest - stop) <= 0) badStop = true;            // an edited order sits past the safety exit
  const ahead = rows.findIndex((r) => sign * (r.price - price) > 0);   // a buy above (short: a sell below) today's price
  // The platform's closest allowed safety exit (eToro crypto: 10%), taken from each order's own price, the
  // stricter reading until the demo shows which eToro uses: each order may get its own, further, safety exit
  const minPct = pf.min_stop_pct || 0;
  const rowStop = (r) => (minPct > 0 && Math.abs(stop / r.price - 1) * 100 < minPct ? r.price * (1 - sign * minPct / 100) : stop);
  // 3. Size from the risk setting: the money lost at the safety exits if every order fills, after costs. Costs:
  // the fee in and out, and the exit filling worse than its price (a tenth of a daily range, a fifth for shares)
  const fee = (pf.fee_pct || 0) / 100;
  const slip = (ctx.kind === "equity" ? 0.2 : 0.1) * ctx.atr;
  const legs = rows.map((r) => { const s = rowStop(r); return { ...r, stop: s, perUnit: Math.abs(r.price - s) + r.price * fee + s * fee + slip, R: Math.abs(r.price - s) }; });
  const tooClose = legs.some((r) => r.stop !== stop);
  const farStop = legs.some((r) => Math.abs(r.stop / r.price - 1) > 0.5);     // the order service refuses these (etoro_demo.send_plan)
  const realStop = side === "long" ? Math.min(...legs.map((r) => r.stop)) : Math.max(...legs.map((r) => r.stop));
  const lossPerMoney = legs.reduce((a, r) => a + r.share / r.price * r.perUnit, 0);        // loss per 1 put in
  const rPerMoney = legs.reduce((a, r) => a + r.share / r.price * r.R, 0);
  const acct = ctx.account || {};
  const capital = acct.unread ? null : acct.capital || (ch.capital > 0 ? ch.capital : null);          // a connected account's own money first; the typed figure only without one
  const riskPct = ch.per > 0 ? ch.per : (ctx.risk_levels || { balanced: 1 })[ch.risk] || 1, lim = (pf.code === "etoro_demo" && ctx.demo_limits) || ctx.limits || {};      // the demo's order service has limits of its own
  const now = Date.now();
  const events = (ctx.events || []).filter((e) => Date.parse(e.at) - now < HOLD_DAYS[style] * 864e5);
  const halve = !!ch.smaller && events.some((e) => e.major);
  const riskAmt = capital ? capital * riskPct / 100 * (halve || ch.half ? 0.5 : 1) : null;            // half: George's setting around big releases
  let total = riskAmt && lossPerMoney > 0 ? riskAmt / lossPerMoney : null;
  let capped = false;
  // the limit is for the whole holding, so what is held already counts (agreed 29 Dec 2026)
  // with leverage a holding controls more than the money in it; a value we don't have can't be taken as nothing
  const controls = (h) => { const v = num(h.value), i = num(h.invested); return h.leverage > 1 && i != null ? i * h.leverage + (num(h.pnl) || 0) : v != null ? v : i; };
  const same = ((ctx.account || {}).holding || []).filter((h) => (h.direction === "short") === (side === "short")).map(controls);
  const unknownHeld = same.some((v) => v == null), mine = same.reduce((a, v) => a + (v || 0), 0);
  if (unknownHeld) total = null;
  const room = capital ? Math.max(0, capital * lim.position_value / 100 - mine) : null;
  if (total && capital && total > room) { total = room; capped = true; }
  const units = total ? total / avg : null;
  const R = rPerMoney * avg;                                   // the move to the safety exits, per unit at the average
  // 4. Exits: take-profit 1 at 2R (a third), the rest trails; long-term: trailing only
  const badTp = ch.tp1 > 0 && sign * (ch.tp1 - avg) <= 0;
  const tp1 = ch.tp1 > 0 && !badTp ? ch.tp1 : TP1_R[style] && !ch.notp ? avg + sign * TP1_R[style] * R : null;
  // what the order service refuses (etoro_demo.send_plan), said here first, with Bareboat's own words
  const tpSide = tp1 != null && (rows.some((r) => sign * (tp1 - r.price) <= 0) || sign * (tp1 - price) <= 0);
  const tpNear = tp1 != null && !tpSide && Math.abs(tp1 / price - 1) < 0.002;
  const farOrder = rows.some((r) => Math.abs(r.price / price - 1) > 0.5);
  const pastOrder = rows.some((r) => sign * (r.price - price) > 0 && Math.abs(r.price / price - 1) > 0.01);
  const refused = farStop || tpSide || tpNear || farOrder || pastOrder;
  const share1 = TP1_SHARE[style];
  const fees = total ? total * fee * 2 : null;
  const loss = total ? total * lossPerMoney : null;
  const winUnit = tp1 ? Math.abs(tp1 - avg) - avg * fee - tp1 * fee : null;               // per unit, after fees
  const gain1 = units && tp1 ? units * share1 * winUnit : null;
  const rr = tp1 ? Math.abs(tp1 - avg) / R : null;
  const lossUnit = lossPerMoney * avg;
  // break-even win rate after costs, for a trade that ends wholly at take profit 1 or at the safety exit
  const breakEven = winUnit > 0 ? lossUnit / (winUnit + lossUnit) : null;
  // 5. Checks: open risk before and after, crypto moving together, cash on the platform (leverage)
  const acc = ctx.account || {};
  const before = capital ? (acc.risk_usd || {}).total / capital * 100 : null;
  const after = capital && loss ? before + loss / capital * 100 : null;
  const cBefore = capital ? (acc.risk_usd || {}).crypto / capital * 100 : null;
  const cAfter = ctx.kind === "crypto" && capital && loss ? cBefore + loss / capital * 100 : null;
  const overCrypto = after != null && after <= lim.total_risk && cAfter != null && cAfter > lim.cluster_risk;      // only the crypto limit is passed
  const overLimit = after != null && (after > lim.total_risk || (cAfter != null && cAfter > lim.cluster_risk));
  const cash = pf.cash;
  return {
    ok: true, style, side, atr, price, rows: legs.map((r) => ({ ...r, amount: total ? total * r.share : null })), avg, stop, why, badStop, badTp, farStop, tpSide, tpNear, farOrder, pastOrder, refused, ahead,
    tooClose, realStop, minPct, stopMoves: R / atr, riskPct, riskAmt, halve, events, overLimit, overCrypto, unknownHeld,
    units, total, capped, loss, fees, feesKnown: pf.fees_known !== false, costR: loss && fees != null ? (fees + total * slip / avg) / loss : null,
    tp1, share1, gain1, rr, breakEven,
    trail: TRAIL[style], before, after, cBefore, cAfter, limits: lim,
    cash, needsMore: cash != null && total != null && total > cash ? total - cash : 0,
    shortOk: side === "long" || pf.can_short, capital, platform: pf.code,
  };
}

// The few sentences the insights panel shows, in a fixed order: blockers first, then the plan, then background.
// Each is [tone, icon, text pieces]; the component translates and formats them.
export function checks(ctx, p) {
  const out = [];
  if (!p.shortOk) out.push(["bad", "ban", "short_spot"]);
  if (p.tooClose) out.push(["warn", "triangle-exclamation-point", "too_close"]);
  if (p.events.some((e) => e.major)) out.push(["warn", "triangle-exclamation-point", "event"]);
  if (p.badStop) out.push(["bad", "ban", "bad_stop"]);
  if (p.farStop) out.push(["bad", "ban", "far_stop"]);
  if (p.badTp) out.push(["bad", "ban", "bad_tp"]);
  for (const k of ["tpSide", "tpNear", "farOrder", "pastOrder"]) if (p[k]) out.push(["bad", "ban", k]);
  if (p.ahead >= 0 && !p.pastOrder) out.push(["warn", "triangle-exclamation-point", "ahead"]);
  if (p.side === "short" && (p.platform === "etoro" || p.platform === "etoro_demo")) out.push(["warn", "triangle-exclamation-point", "cfd"]);
  if (p.after != null) out.push([p.overLimit ? "bad" : "good", p.overLimit ? "triangle-exclamation-point" : "circle-check", "limits"]);
  if (p.needsMore > 0) out.push(["warn", "coins", "cash"]);
  if (p.capped) out.push(["warn", "shield", "capped"]);
  if (p.unknownHeld) out.push(["bad", "ban", "unknown_held"]);
  return out;
}
