import React, { useEffect, useLayoutEffect, useMemo, useRef, useState, Suspense, lazy, useCallback } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { call } from "../../lib/service.js";
import { usd, moment, dayMonthOf, dayOf, when as whenText } from "../../lib/format.js";
import { currentSettings, keepChoice } from "../../lib/account.js";
import { exitWhy } from "../asset/pro/Ladder.jsx";
import { plan as makePlan, checks as makeChecks } from "../../lib/ticket.js";
import { trendTone, toneColour } from "../../lib/trend.js";
import { KINDS, PURPOSE, PurposeIcon, outLabel } from "../journal/Purpose.jsx";
import { OUT_STEPS } from "../../lib/plans.js";
import { tradeMode, tp1Split, autoTrail, ticketAs } from "../../lib/trademode.js";
import { Sketch } from "../../components/SplitPick.jsx";
import Mic from "../../components/Mic.jsx";
import { stepPassed } from "../../components/TwoStep.jsx";
import { typed } from "../../lib/typed.js";

// 🎫 The trade ticket (docs/design/trade.md; mock-up approved by Angus, 21 Dec 2026). One ticket for every way in:
// the Pro chart's "Send to Trade" (carrying its ladder), the asset page's "Trade now", the Watchlists rows, and each
// position in Watchlists › My positions and Trade Log › Open now (which open it on Manage / Close). The plan is worked
// out in lib/ticket.js from the server's context (service/trade_ticket.py) as the member changes it. This first
// version plans only: sending orders comes next, through one executor on the eToro demo first (trade.md section 7).

const priceText = (v) => { if (v == null || !isFinite(v)) return "—"; const a = Math.abs(v);
  if (a < 1) return v.toLocaleString(undefined, { maximumSignificantDigits: 4 });      // 0.7655, not 0.765500
  const d = a >= 1000 ? 0 : a >= 100 ? 2 : 3;
  return v.toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d }); };
const num = (s, near) => typed(s, near);
// 🎫 The plan the Pro chart's ladder handed over: read once, then gone; ignored when older than 10 minutes, and every
// value checked (it sits in the browser, so it is never trusted as it is).
const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (c ^ (Math.random() * 16) >> (c / 4)).toString(16)));
// The server's refusal words (service/etoro_demo.py LabError), in plain words for the page
export const why = (e) => {
  const m = String((e && e.message) || e || "");
  return m.includes("two_step") ? T("This needs a sign-in that passed two-step: sign out and in again with your code.")
    : m.includes("over_cash") ? T("More than the free cash on the demo account.")
    : m.includes("already_sent") ? T("That order was already sent once, so it wasn't sent again. Refresh to see it.")
    : m.includes("no_instrument") ? T("This asset wasn't found on eToro, so it can't be sent to the demo.")
    : m.includes("bad_stop") || m.includes("bad_target") || m.includes("bad_price") ? T("A price in the plan isn't valid any more. Go back to the plan and check it.")
    : m.includes("no_live_price") ? T("eToro has no live price for this just now (the market may be closed), so an order at today's price can't be sent. Try again when it's open.")
    : m.includes("over_size") ? T("More than 20% of the demo account in one position. Lower the size.")
    : m.includes("unreachable") ? T("No answer from eToro: the order may have gone through. Check the demo account before sending again.")
    : m.includes("orders_waiting") ? T("Orders in this asset are still waiting to fill.")
    : m.includes("over_risk") ? T("The loss at the safety exits is more than your boldest risk setting allows. Lower the size.")
    : m.includes("over_limit") ? T("This would take the demo account over its 5% total risk limit.")
    : m.includes("target_side") ? T("A take profit must sit at least 0.2% past today's price, on the profit side.")
    : m.includes("not_closer") ? T("The new safety exit must be closer than the old one, and on the right side of today's price.")
    : m.includes("admin") ? T("Admins only while trading is being tested.")
    : m.includes("slow_down") ? T("eToro asked us to slow down. Wait a minute and try again.")
    : m.includes("refused") ? T("eToro refused the demo key. Check it in Admin › eToro demo lab.")
    : T("That didn't go through. Refresh to see what eToro has, before trying again.");
};
const GeorgeView = lazy(() => import("./GeorgeView.jsx"));
// a price rounded the way eToro quotes it (as the server's _tick), and the 0.2% take-profit gap the server keeps
const tick = (x) => (x ? Number(x.toFixed(x >= 100 ? 2 : x >= 1 ? 4 : 8)) : x);
const TP_GAP = 0.002;
const tickStep = (x) => (x >= 100 ? 0.01 : x >= 1 ? 0.0001 : 1e-8);
// the allowed price nearest a limit: rounded, then stepped back one tick at a time toward the allowed side if the
// rounding crossed the limit (QA, 22 Dec 2026: otherwise a dragged level never reaches its limit)
const snapAllowed = (ok, no, bad) => {
  let v = tick(ok);
  const dir = Math.sign(no - ok) || 1;
  for (let n = 0; n < 6 && v && bad(v); n++) v = tick(v - dir * tickStep(v));
  return v && !bad(v) ? v : null;
};
const stored = (key, price) => {
  let s = null;
  try { s = JSON.parse(sessionStorage.getItem(`mn_ticket_${key}`) || "null"); } catch (e) { return null; }
  if (!s || typeof s !== "object" || !(Date.now() - Number(s.at) < (s.idea || s.keep ? 864e5 : 600000))) return null;   // an idea or a saved plan lasts the day
  const ok = (v) => typeof v === "number" && isFinite(v) && v > 0;
  const one = s.place === "single";
  const orders = Number.isInteger(s.orders) && s.orders >= (one ? 1 : 2) && s.orders <= 5 ? s.orders : null;
  const prices = Array.isArray(s.prices) && s.prices.length === orders && s.prices.every((v) => ok(v) && Math.abs(v / price - 1) <= 0.5) ? s.prices : null;
  return { side: ["long", "short"].includes(s.side) ? s.side : null, market: ["trending", "consolidating"].includes(s.market) ? s.market : null,
    place: ["moves", "fib", "single"].includes(s.place) ? (prices && !one ? "moves" : s.place) : null, orders, deepest: ok(s.deepest) && s.deepest <= 3 ? s.deepest : null, prices,
    // from George's new ideas (30 Dec 2026): the same plan his card shows
    style: ["swing", "long"].includes(s.style) ? s.style : null, risk: ["cautious", "balanced", "bold", "custom"].includes(s.risk) ? s.risk : null, half: s.half === true, per: ok(s.per) && s.per <= 2 ? s.per : null, notp: s.notp === true, exits: s.exits && typeof s.exits === "object" ? { tp: s.exits.tp !== false, trail: s.exits.trail !== false } : null, smaller: typeof s.smaller === "boolean" ? s.smaller : null, stop: ok(s.stop) ? s.stop : null, tp1: ok(s.tp1) ? s.tp1 : null, risk_pct: ok(s.risk_pct) ? s.risk_pct : null, platform: typeof s.platform === "string" ? s.platform : null, idea: s.idea === true };
};
// A handed-over plan lasts until it is sent or the ticket is left, so a refresh keeps it
const forget = (key) => { try { sessionStorage.removeItem(`mn_ticket_${key}`); } catch (e) { /* private window */ } };
const handed = (key) => { try { return JSON.parse(sessionStorage.getItem(`mn_ticket_${key}`)) || {}; } catch (e) { return {}; } };

// A price box that keeps what is typed until it's a number, then hands it up
// "about" an estimated earnings date; "any day now" when the report is overdue
const eventWhen = (e) => (e.when === "any_day" ? T("any day now") : e.when === "about" ? T("about {when}, not confirmed yet", { when: moment(e.at) }) : moment(e.at));
// near: today's price, which says how "49.500" was meant; an amount in dollars has none
function PriceBox({ value, onChange, label, clearable, near, amount }) {
  // dollars: plain 50 or 1500.50, never "50.000" or "1.500", which can be read two ways
  const show = (v) => (v == null ? "" : amount ? v.toLocaleString(undefined, { useGrouping: false, minimumFractionDigits: Number.isInteger(v) ? 0 : 2, maximumFractionDigits: 2 }) : priceText(v));
  // clearable (Bareboat): emptying the box clears the value, so an optional number can be removed again
  const [txt, setTxt] = useState(show(value));
  const focused = useRef(false);
  useEffect(() => { if (!focused.current) setTxt(show(value)); }, [value]);
  return <input type="text" inputMode="decimal" value={txt} aria-label={label} onFocus={() => { focused.current = true; }}
    onBlur={() => { focused.current = false; setTxt(show(value)); }}
    onChange={(e) => { setTxt(e.target.value); const n = num(e.target.value, near); if (n > 0) onChange(n); else if (clearable && !e.target.value.trim()) onChange(null); }} />;
}

// 📱 A finger on a draggable level must not scroll the page. iPhones and Chrome ignore touch-action on a shape inside a
// drawing, so the touch itself is held (QA, 29 Dec 2026); anywhere else on the chart the page still scrolls.
function useHoldTouch(svg) {
  useEffect(() => { const el = svg.current; if (!el) return undefined;
    const hold = (e) => { if (e.target.closest && e.target.closest("[data-drag]") && e.cancelable) e.preventDefault(); };
    el.addEventListener("touchstart", hold, { passive: false }); return () => el.removeEventListener("touchstart", hold); });
}

// The daily price with the plan drawn on it: orders (dashed blue), safety exit (red), take-profit 1 (green), the
// average if every order fills (dotted), the loss and gain zones shaded at the right
// The ticket's chart: the price with the plan's ladder, safety exit and take profit beside it (as agreed), drawn as
// the app's simple chart (Angus, 21 Dec 2026): the line green up / red down / amber flat over the period, softly
// shaded below; taller, so the ladder's spread shows; the price labels sized to fit.
export function TicketChart({ ctx, p, held, onMove }) {
  const ref = useRef(null), svg = useRef(null);
  useHoldTouch(svg);
  const [W, setW] = useState(600);
  const [drag, setDrag] = useState(null);       // a level being dragged: {k: "order"|"stop"|"tp1", i, scale, bad}
  useLayoutEffect(() => { const el = ref.current; if (!el) return undefined; const ro = new ResizeObserver(() => setW(el.clientWidth || 600)); ro.observe(el); setW(el.clientWidth || 600); return () => ro.disconnect(); }, []);
  const c = (ctx.chart || {}).c || [], t = (ctx.chart || {}).t || [];
  const H = W < 480 ? 300 : 380, gut = (W < 480 ? 84 : 104) + (!held && onMove ? 20 : 0), pw = W - gut, hx = pw * 0.74;
  const lines = [p.stop != null ? p.realStop ?? p.stop : null, p.tp1, p.avg, ...(p.rows || []).map((r) => r.price)].filter((v) => v > 0);
  let lo0 = Math.min(...c.slice(-60), ...lines), hi0 = Math.max(...c.slice(-60), ...lines);
  // 🖐 Room to drag (Angus, 21 Dec 2026): on a plan that can be dragged, leave clear space past the deepest level
  // (below it for a long, above for a short) and a little past the take profit, so the lower rungs and the safety
  // exit can be moved somewhere meaningful, not pinned against the chart's edge.
  if (!held && onMove && lines.length) {
    // the room is measured on the price itself, not on the levels, so moving a level inside it never rescales the chart
    const cs = [...c.slice(-60), ctx.price], minC = Math.min(...cs), maxC = Math.max(...cs), base = maxC - minC || maxC * 0.05;
    const levels = [...(p.rows || []).map((r) => r.price), p.realStop ?? p.stop].filter((v) => v > 0);
    // a level only widens the chart once it is past the room (dragged to the edge and dropped there)
    if (p.side === "short") { const edge = maxC + base * 0.35; hi0 = Math.max(hi0, edge, ...levels.map((v) => (v > edge ? v + base * 0.08 : edge))); }
    else { const edge = minC - base * 0.35; lo0 = Math.max(0, Math.min(lo0, edge, ...levels.map((v) => (v < edge ? v - base * 0.08 : edge)))); }
    if (p.tp1 > 0) { if (p.side === "short") lo0 = Math.min(lo0, p.tp1 - base * 0.08); else hi0 = Math.max(hi0, p.tp1 + base * 0.08); }
  }
  // while a level is dragged the scale stays as it was when the drag began, so the line stays under the finger
  const { lo, hi, pad } = drag ? drag.scale : { lo: lo0, hi: hi0, pad: (hi0 - lo0) * 0.06 || hi0 * 0.01 };
  const y = (v) => 6 + (hi + pad - v) / (hi - lo + 2 * pad) * (H - 28);
  const yv = (py) => hi + pad - (py - 6) / (H - 28) * (hi - lo + 2 * pad);
  const closes = c.slice(-60), x = (i) => 4 + i / Math.max(1, closes.length - 1) * (hx - 4);
  const x0 = x(closes.length - 1);
  const path = closes.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const tone = toneColour(trendTone(((closes[closes.length - 1] / closes[0]) - 1) * 100));
  const area = `${path} L${x0.toFixed(1)},${H - 18} L${x(0)},${H - 18} Z`, gid = held ? "tkfh" : "tkfn";
  const stop = p.realStop ?? p.stop;
  const labels = [
    ...(p.tp1 ? [{ v: p.tp1, t: priceText(p.tp1), c: "var(--good)", k: "tp1" }] : []),
    { v: ctx.price, t: `${T("Now")} ${priceText(ctx.price)}`, c: "var(--ang-text)", b: 1 },
    ...(held ? (p.avg ? [{ v: p.avg, t: `${T("Avg")} ${priceText(p.avg)}`, c: "var(--t-blue)" }] : []) : (p.rows || []).map((r, i) => ({ v: r.price, t: `${i + 1} · ${priceText(r.price)}`, c: "var(--t-blue)", k: "order", i }))),
    ...(stop ? [{ v: stop, t: priceText(stop), c: "var(--bad)", k: "stop" }] : []),
  ].map((l) => ({ ...l, ly: y(l.v) })).sort((a, b) => a.ly - b.ly);
  if (labels.length) labels[0].ly = Math.max(labels[0].ly, 12);            // never off the top either
  for (let i = 1; i < labels.length; i++) labels[i].ly = Math.max(labels[i].ly, labels[i - 1].ly + 15);
  // never pushed off the bottom of the chart: stack upwards from the last room instead
  for (let i = labels.length - 1, maxY = H - 26; i >= 0; i--, maxY -= 15) labels[i].ly = Math.min(labels[i].ly, maxY);
  // 🖐 Dragging the plan's levels (Angus, 21 Dec 2026): grab a price on the right and move it. A move that can't work is
  // refused as it happens (the line stops at the last allowed price, with a red ✕ and the reason).
  const sign = p.side === "short" ? -1 : 1, canDrag = !held && !!onMove;
  const why = (k, i, v) => {
    const rows = p.rows || [];
    if (!(v > 0)) return T("A price must be above zero.");
    if (k === "order") {
      if (sign * (v - ctx.price) > 0) return p.side === "short" ? T("An order can't sit below today's price: it would fill at once.") : T("An order can't sit above today's price: it would fill at once.");
      // the plan's own exit moves with the orders; only an exit the member set holds them back
      if (stop && (!p.why || p.why === "yours") && sign * (v - (p.stop ?? stop)) <= 0) return T("An order can't sit past the safety exit: it could only fill after the exit is hit.");
      return null;
    }
    if (k === "stop") {
      const deepest = sign > 0 ? Math.min(...rows.map((r) => r.price)) : Math.max(...rows.map((r) => r.price));
      if (sign * (deepest - v) <= 0) return T("The safety exit must sit past the deepest order.");
      if (p.minPct > 0 && Math.abs(v / deepest - 1) * 100 < p.minPct) return T("eToro keeps the safety exit at least {pct}% from an order's price.", { pct: p.minPct });
      return null;
    }
    if (k === "tp1" && sign * (v - p.avg) <= 0) return p.side === "short" ? T("Take profit 1 must sit below the average entry.") : T("Take profit 1 must sit above the average entry.");
    return null;
  };
  const pointY = (e) => { const r = svg.current.getBoundingClientRect(); return (e.clientY - r.top) * (H / r.height); };
  const grab = (e) => {
    if (!canDrag) return;
    const py = pointY(e), near = labels.filter((l) => l.k).sort((a, b) => Math.abs(a.ly - py) - Math.abs(b.ly - py))[0];
    if (!near || Math.abs(near.ly - py) > 24) return;
    e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId);
    // labels that would overlap are spread out, away from their lines: keep that gap, so a grab never moves the level by itself
    setDrag({ k: near.k, i: near.i, scale: { lo, hi, pad }, bad: null, dy: py - y(near.v), y0: py, moved: false });
  };
  const slide = (e) => {
    if (!drag) return;
    // a drag stays inside the chart: drop at the edge and the chart widens to give more room
    if (!drag.moved && Math.abs(pointY(e) - drag.y0) < 4) return;         // a tap or a tremble moves nothing
    const py = Math.min(Math.max(pointY(e) - (drag.dy || 0), 8), H - 20), v = Number(yv(py).toPrecision(5)), bad = why(drag.k, drag.i, v);
    if (bad) {                       // stop at the edge of what's allowed (found by halving the gap), not short of it
      let ok = drag.last ?? (drag.k === "order" ? p.rows[drag.i].price : drag.k === "stop" ? stop : p.tp1), no = v;
      for (let n = 0; n < 24; n++) { const mid = (ok + no) / 2; if (why(drag.k, drag.i, mid)) no = mid; else ok = mid; }
      const edge = Number(ok.toPrecision(5)), safe = why(drag.k, drag.i, edge) ? ok : edge;
      setDrag({ ...drag, bad, last: safe, moved: true });
      onMove(drag.k, drag.i, safe);
      return;
    }
    setDrag({ ...drag, bad: null, last: v, moved: true });
    onMove(drag.k, drag.i, v);
  };
  const drop = () => setDrag(null);
  const tick = (i) => t[t.length - closes.length + i];
  const ticks = (pw < 360 ? [Math.round(closes.length * 0.1), Math.round(closes.length * 0.7)] : [Math.round(closes.length * 0.1), Math.round(closes.length * 0.45), Math.round(closes.length * 0.85)]);
  const line = (v, col, dash, w = 1.5) => <line x1={x0} x2={pw} y1={y(v)} y2={y(v)} stroke={col} strokeWidth={w} strokeDasharray={dash || undefined} />;
  return (
    <div className="tk-chart" ref={ref}>
      <svg ref={svg} role="img" aria-label={T("Daily price with the plan's orders, safety exit and take profit")} style={{ height: H }} viewBox={`0 0 ${W} ${H}`}
        onPointerMove={slide} onPointerUp={drop} onPointerCancel={drop}>
        {stop && p.avg && <rect x={hx} width={pw - hx} y={Math.min(y(p.avg), y(stop))} height={Math.abs(y(stop) - y(p.avg))} fill="var(--bad-bg)" />}
        {p.tp1 && p.avg && <rect x={hx} width={pw - hx} y={Math.min(y(p.tp1), y(p.avg))} height={Math.abs(y(p.avg) - y(p.tp1))} fill="var(--good-bg)" />}
        <line x1={hx} x2={hx} y1="0" y2={H - 18} stroke="var(--ang-border)" strokeDasharray="2 3" />
        {p.tp1 && line(p.tp1, "var(--good)")}{stop && line(stop, "var(--bad)")}{p.avg && line(p.avg, held ? "var(--t-blue)" : "var(--grey)", "2 3", 1.25)}
        {(p.rows || []).map((r, i) => <React.Fragment key={i}>{line(r.price, "var(--t-blue)", held ? "" : "5 4", 1.25)}</React.Fragment>)}
        <defs><linearGradient id={gid} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={tone} stopOpacity="0.16" /><stop offset="1" stopColor={tone} stopOpacity="0" /></linearGradient></defs>
        <path d={area} fill={`url(#${gid})`} />
        <path d={path} fill="none" stroke={tone} strokeWidth="2.2" strokeLinejoin="round" />
        <circle cx={x(closes.length - 1)} cy={y(closes[closes.length - 1])} r="3.5" fill={tone} />
        {p.tp1 && <text x={pw - 4} y={y(p.tp1) - 5} fontSize="11" fontWeight="600" fill="var(--good)" textAnchor="end">{p.mode === "bareboat" ? T("Take profit") : T("Take profit 1")}</text>}
        {stop && <text x={pw - 4} y={y(stop) - 5} fontSize="11" fontWeight="600" fill="var(--bad)" textAnchor="end">{T("Safety exit")}</text>}
        {labels.map((l, i) => { const on = drag && drag.k === l.k && drag.i === l.i;
          return <g key={i}><path d={`M${pw},${y(l.v)} L${pw + 4},${y(l.v)} L${pw + 9},${l.ly}`} fill="none" stroke={l.c} strokeWidth="1" />
            {canDrag && l.k && <rect x={pw + 8} y={l.ly - 8} width={gut - 10} height="16" rx="4" fill={on ? l.c : "var(--ang-surface)"} stroke={l.c} strokeWidth="1" opacity={on ? 1 : 0.9} />}
            <text x={pw + 12} y={l.ly + 4} fontSize="11.5" fontWeight={l.b ? 700 : 600} fill={on ? "var(--ang-surface)" : l.c}>{(canDrag && l.k ? "⠿ " : "") + l.t}</text></g>; })}
        {drag && drag.bad && (() => { const l = labels.find((x) => x.k === drag.k && x.i === drag.i); return l ? <text x={pw - 6} y={l.ly + 4} fontSize="14" fontWeight="700" fill="var(--bad)" textAnchor="end">✕</text> : null; })()}
        {canDrag && <rect x={pw} y="0" width={gut} height={H - 18} fill="transparent" data-drag="" style={{ cursor: drag ? "grabbing" : "ns-resize", touchAction: "none" }} onPointerDown={grab} />}
        {ticks.map((i) => tick(i) && <text key={i} x={x(i)} y={H - 4} fontSize="11" fill="var(--ang-muted)" textAnchor="middle">{dayMonthOf(tick(i) + "T12:00:00Z")}</text>)}
        <text x={(hx + pw) / 2} y={H - 4} fontSize="11" fill="var(--ang-muted)" textAnchor="middle">{held ? T("position") : T("plan")}</text>
      </svg>
      {drag && drag.bad ? <p className="tk-dragwhy bad" role="status">✕ {drag.bad}</p>
        : canDrag && <p className="tk-dragwhy m">{T("Drag a price on the right (⠿) to move it.")}</p>}
      <div className="cap">{!held && <span><i style={{ borderColor: "var(--t-blue)", borderTopStyle: "dashed" }} />{T("Orders")}</span>}
        {stop && <span><i style={{ borderColor: "var(--bad)" }} />{T("Safety exit")}</span>}
        {p.tp1 && <span><i style={{ borderColor: "var(--good)" }} />{p.mode === "bareboat" ? T("Take profit") : T("Take profit 1")}</span>}
        <span><i style={{ borderColor: held ? "var(--t-blue)" : "var(--grey)", borderTopStyle: "dotted" }} />{held ? T("Your average") : T("Average if all fill")}</span></div>
    </div>
  );
}

// 🎫 The chart on Manage (Angus, 21 Dec 2026): as a trade's page in the Trade log: the price since your first open
// position (or the last 3 months, your choice, kept for your account), shaded between the price and your average
// (green in profit, red at a loss), each entry where and when it was made, your safety exits and take profits, and
// the price now. On the eToro demo the safety exit and take profit can be dragged (⠿): only ever closer for the exit,
// on the profit side for the take profit; letting go asks before anything is sent.
export function HeldChart({ ctx, holding, onDrop, sel, onSel, locked }) {
  const ref = useRef(null), svg = useRef(null);
  useHoldTouch(svg);
  const [W, setW] = useState(900);
  // drawn at the inner width (the box has side padding), so it is never shrunk to fit (UI review)
  const inner = (el) => { const cs = getComputedStyle(el); return Math.round(el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)) || 900; };
  useLayoutEffect(() => { const el = ref.current; if (!el) return undefined; const ro = new ResizeObserver(() => setW(inner(el))); ro.observe(el); setW(inner(el)); return () => ro.disconnect(); }, []);
  const [range, setRange] = useState(() => (currentSettings().ticket_held_range === "3m" ? "3m" : "since"));
  const pick = (v) => { setRange(v); keepChoice({ ticket_held_range: v }); };
  const [drag, setDrag] = useState(null);       // {k: "stop"|"target", v, scale, bad}
  const [ghostWhy, setGhostWhy] = useState(false);   // the reason under a tapped ghost handle
  const since = ctx.held_chart && ctx.held_chart.c && ctx.held_chart.c.length > 1 ? ctx.held_chart : null;
  // 3 calendar months for every market (crypto trades every day, so a count of days would be about 2 months there)
  const from3m = ctx.chart && ctx.chart.t.length ? (() => { const d = new Date(ctx.chart.t[ctx.chart.t.length - 1] + "T12:00:00Z"), day = d.getUTCDate(); d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() - 3);
    d.setUTCDate(Math.min(day, new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate())); return d.toISOString().slice(0, 10); })() : null;   // 31 May -> 28/29 Feb
  const k3m = ctx.chart ? Math.max(0, ctx.chart.t.findIndex((d) => d >= from3m)) : 0;
  const recent = ctx.chart ? { t: ctx.chart.t.slice(k3m), c: ctx.chart.c.slice(k3m) } : null;
  const src = range === "since" && since ? since : recent;
  // picking a position whose entry is before the 3 months shown widens the chart to Since first entry, so the
  // picked entry is always on it (Angus, 23 Dec 2026). Not saved: his chosen range stays 3 months next time.
  const hiddenPick = !!(sel && range === "3m" && since && recent && recent.t.length && holding.some((h) =>
    `${h.platform}:${h.position_id}` === sel && h.opened_at && String(h.opened_at).slice(0, 10) < recent.t[0]));
  const [auto, setAuto] = useState(false);          // widened for a picked older entry, not by the member
  useEffect(() => { if (hiddenPick) { setRange("since"); setAuto(true); } }, [hiddenPick]);
  useEffect(() => { if (!sel && auto) { setRange(currentSettings().ticket_held_range === "3m" ? "3m" : "since"); setAuto(false); } }, [sel, auto]);
  useEffect(() => { setGhostWhy(false); }, [sel]);
  if (!src || src.c.length < 2) return null;
  const pick0 = sel ? holding.find((h) => `${h.platform}:${h.position_id}` === sel) : null;
  // a picked demo position is checked by its own direction (a long and a short can be held together)
  const short = pick0 && pick0.platform === "etoro_demo" ? pick0.direction === "short" : holding.length > 0 && holding.every((h) => h.direction === "short"), sign = short ? -1 : 1;
  const units = holding.reduce((a, h) => a + (h.units || (h.invested && h.entry ? h.invested / h.entry : 0)), 0);
  const avg = units ? holding.reduce((a, h) => a + (h.units || (h.invested && h.entry ? h.invested / h.entry : 0)) * h.entry, 0) / units : null;
  const now = ctx.price;
  const demoAll = holding.filter((h) => h.platform === "etoro_demo" && !h.waiting);   // a row eToro is still applying can't be dragged (code review)
  // 🎯 a picked position is changed on its own; none picked, every demo position together (Angus, 23 Dec 2026)
  const keyOf = (h) => `${h.platform}:${h.position_id}`;
  const picked = sel ? holding.find((h) => keyOf(h) === sel) : null;
  const pickedReal = !!(picked && picked.platform !== "etoro_demo");
  const demo = picked ? (pickedReal ? [] : [picked]) : demoAll;
  // a picked position shows only its own levels (QA); the scale still fits everyone's, so the chart doesn't jump
  const allStops = [...new Set(holding.map((h) => h.stop).filter((v) => v > 0))];
  const allTargets = [...new Set(holding.map((h) => h.target).filter((v) => v > 0))];
  const stops = picked ? [picked.stop].filter((v) => v > 0) : allStops, targets = picked ? [picked.target].filter((v) => v > 0) : allTargets;
  const H = W < 480 ? 300 : 360, L = 6, Rx = W - 6, top = 26, bot = H - 26;
  const addAt = (k) => now * (1 + (k === "stop" ? -1 : 1) * sign * 0.1);   // where an "Add …" handle starts: 10% away
  // entries inside the dates shown; earlier ones are left off (not stacked on the left edge) and counted instead
  const start = src.t[0], seen = holding.filter((h) => h.entry > 0 && h.opened_at && String(h.opened_at).slice(0, 10) >= start);
  const before = holding.filter((h) => h.entry > 0 && h.opened_at && String(h.opened_at).slice(0, 10) < start).length;
  const vals = [...src.c, now, ...seen.map((h) => h.entry), ...(avg ? [avg] : []), ...allStops, ...allTargets,
    ...(drag ? [drag.v] : []),
    // the greyed handles of real positions with no level yet sit 10% away: keep them on the chart
    ...((!onDrop || !demoAll.length) && !pickedReal && holding.some((h) => h.platform !== "etoro_demo")
      ? [...(stops.length ? [] : [addAt("stop")]), ...(targets.length ? [] : [addAt("target")])] : [])];
  const lo0 = Math.min(...vals), hi0 = Math.max(...vals);
  const { lo, hi } = drag ? drag.scale : { lo: lo0 - (hi0 - lo0) * 0.06, hi: hi0 + (hi0 - lo0) * 0.06 };
  const Y = (v) => top + (hi - v) / (hi - lo || 1) * (bot - top);
  const Yv = (py) => hi - (py - top) / (bot - top) * (hi - lo);
  const day0 = Date.parse(src.t[0] + "T12:00:00Z"), dayN = Date.parse(src.t[src.t.length - 1] + "T12:00:00Z");
  const X = (d) => L + Math.max(0, Math.min(1, (Date.parse(String(d).slice(0, 10) + "T12:00:00Z") - day0) / Math.max(1, dayN - day0))) * (Rx - 14 - L);
  const pts = src.c.map((v, i) => [X(src.t[i]), Y(v)]);
  const long = dayN - day0 > 300 * 864e5;                  // over ~10 months: dates carry their year
  const line = pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const nx = pts[pts.length - 1][0], ny = Y(now);
  // "Now" below its dot as on a trade's page, unless a level line or the bottom is there: then above it
  const levelYs = [...stops, ...targets, ...(avg ? [avg] : [])].map(Y);
  // the text sits from 13px above its baseline to 3px below, right-aligned just left of the dot
  const nowW = (T("Now {price}", { price: priceText(now) }).length) * 7.2, nowX0 = nx - 12 - nowW;
  const clear = (y, line) => y <= bot && y >= top + 12 && levelYs.every((ly) => ly < y - 14 || ly > y + 5)
    && (!line || pts.every(([x, py]) => x < nowX0 || x > nx - 8 || py < y - 16 || py > y + 6));
  const nowCands = [ny + 26, ny - 14, ny + 40, ny - 28];
  const nowY = nowCands.find((y) => clear(y, true)) ?? nowCands.find((y) => clear(y, false)) ?? (ny > bot - 30 ? ny - 14 : ny + 26);
  const area = avg ? `M${pts[0][0]},${Y(avg)} ` + pts.map(([x, y]) => `L${x.toFixed(1)},${y.toFixed(1)}`).join(" ") + ` L${nx},${Y(avg)} Z` : "";
  // dragging (demo positions only): the exit only ever closer, the take profit on the profit side of today's price
  // the demo parts' closest exit (each is checked on its own on eToro, so a new level must beat the closest one)
  const withStop = demo.filter((h) => h.stop > 0).map((h) => h.stop);
  const closest = withStop.length ? (sign > 0 ? Math.max(...withStop) : Math.min(...withStop)) : null;
  const minPct = ctx.kind === "crypto" ? (((ctx.platforms || []).find((x) => x.code === "etoro_demo") || {}).min_stop_pct || 0) : 0;
  // eToro checks each part against its own live price: the take profit must clear the least favourable one
  const cur = demo.map((h) => h.current).filter((v) => v > 0);
  const tpRef = cur.length ? (sign > 0 ? Math.max(...cur) : Math.min(...cur)) : now;
  const why = (k, v) => {
    if (!(v > 0)) return T("A price must be above zero.");
    if (k === "stop") {
      if (sign * (now - v) <= now * TP_GAP) return short ? T("A safety exit must sit at least 0.2% above today's price.") : T("A safety exit must sit at least 0.2% below today's price.");
      if (closest && sign * (v - closest) <= 0) return T("The safety exit only ever moves closer: further away would count as a new trade against your limits.");
      if (minPct && Math.abs(v / now - 1) * 100 < minPct) return T("eToro keeps crypto safety exits at least {pct}% from the price, so this one would be refused.", { pct: minPct });
      return null;
    }
    if (sign * (v - tpRef) <= tpRef * TP_GAP) return short ? T("A take profit must sit at least 0.2% below today's price.") : T("A take profit must sit at least 0.2% above today's price.");
    return null;
  };
  // dragging only when every demo part is on the chart's side (a level can't suit a long and a short at once)
  const mixed = demo.some((h) => (h.direction === "short") !== short);
  const can = !!onDrop && demo.length > 0 && !mixed;
  const handles = (can ? [
    { k: "stop", v: demo.some((h) => h.stop > 0) ? (sign > 0 ? Math.max(...demo.map((h) => h.stop || 0)) : Math.min(...demo.map((h) => h.stop || Infinity))) : addAt("stop"), add: !demo.some((h) => h.stop > 0) },
    { k: "target", v: demo.some((h) => h.target > 0) ? (sign > 0 ? Math.min : Math.max)(...demo.map((h) => h.target).filter((v) => v > 0)) : addAt("target"), add: !demo.some((h) => h.target > 0) },
  ] : []).filter((h) => !h.add);
  const pointY = (e) => { const b = svg.current.getBoundingClientRect(); return (e.clientY - b.top) * (H / b.height); };
  // captured on the svg, not the handle: the handle hides while it is dragged
  // a drag moves the level by how far the finger moves, from where it was grabbed: a label pushed away from its line
  // no longer makes the level jump to the finger on the first move (22 Dec 2026)
  // while a dragged level waits for its confirm (or is being sent), nothing else can be dragged (code review)
  const grab = (k) => (e) => { e.preventDefault(); if (locked) return; svg.current.setPointerCapture(e.pointerId); const h0 = handles.find((h) => h.k === k); setDrag({ k, v: h0.v, v0: h0.v, scale: { lo, hi }, bad: null, moved: false, y0: pointY(e), ly0: Y(h0.v) }); };
  const slide = (e) => {
    if (!drag) return;
    const v = tick(Yv(drag.ly0 + pointY(e) - drag.y0)), bad = why(drag.k, v);
    if (bad) {
      let ok = drag.v, no = v;
      for (let n = 0; n < 24; n++) { const mid = (ok + no) / 2; if (why(drag.k, mid)) no = mid; else ok = mid; }
      const okT = snapAllowed(ok, no, (x) => why(drag.k, x));
      setDrag({ ...drag, v: okT ?? drag.v, bad, moved: true });
    } else setDrag({ ...drag, v, bad: null, moved: true });
  };
  // a release within a tick or so of where the level started is no move at all (e.g. held at the "only closer" limit)
  const drop = () => { if (!locked && can && demo.length && drag && drag.moved && !why(drag.k, drag.v) && Math.abs(drag.v - drag.v0) > tickStep(drag.v0) * 1.5) onDrop(drag.k, drag.v, demo); setDrag(null); };
  // ghost handles on real positions (UI review, 23 Dec 2026): the same pills, greyed, where dragging will work once
  // real accounts can be changed; a tap says why not. Only when no demo part can be dragged.
  const realOnly = pickedReal || (!onDrop || !demo.length ? holding.some((h) => h.platform !== "etoro_demo") : false);
  // none set yet: the pill sits where dragging would start (10% away), named without a price; a picked real position
  // shows its own levels
  const gStops = pickedReal ? [picked.stop].filter((v) => v > 0) : stops, gTargets = pickedReal ? [picked.target].filter((v) => v > 0) : targets;
  const ghosts = pickedReal ? [
    ...(gStops.length ? [{ k: "stop", v: gStops[0] }] : []), ...(gTargets.length ? [{ k: "target", v: gTargets[0] }] : []),
  ] : realOnly ? [
    gStops.length ? { k: "stop", v: sign > 0 ? Math.max(...gStops) : Math.min(...gStops) } : { k: "stop", v: addAt("stop"), none: true },
    gTargets.length ? { k: "target", v: sign > 0 ? Math.min(...gTargets) : Math.max(...gTargets) } : { k: "target", v: addAt("target"), none: true },
  ] : [];
  const pillTxt = (h) => `⠿ ${h.none ? (h.k === "stop" ? T("Safety exit") : T("Take profit")) : h.k === "stop" ? T("Safety exit {price}", { price: priceText(h.v) }) : T("Take profit {price}", { price: priceText(h.v) })}`;
  const pills = [...(!drag ? handles : []), ...ghosts].map((h) => ({ ...h, x2: L + pillTxt(h).length * 6.9 + 24, y: Y(h.v) }));
  const avgTxt = avg ? (short ? T("Sold, average {price}", { price: priceText(avg) }) : T("Bought, average {price}", { price: priceText(avg) })) : "";
  const avgX0 = Rx - 4 - avgTxt.length * 6.6;
  const avgFree = (y) => y > top + 10 && y < bot - 2 && pills.every((p) => p.x2 < avgX0 || p.y < y - 26 || p.y > y + 14)
    && (nx - 12 < avgX0 || Math.abs(nowY - y) > 16)
    && seen.every((h) => X(h.opened_at) < avgX0 - 8 || Math.abs(Y(h.entry) - (y - 4)) > 14);   // nor on an entry dot
  const avgY = avg ? ([-6, 16, -24, 32, -42, 50, -60].map((d) => Y(avg) + d).find(avgFree) ?? Y(avg) - 6) : 0;
  // two levels of a kind within 16px: only the one closest to the price (or its pill) is named, so names never pile up
  const crowded = (list, v) => list.some((o) => o !== v && Math.abs(Y(o) - Y(v)) < 16 && (Math.abs(o - now) < Math.abs(v - now) || [...handles, ...ghosts].some((h) => h.v === o)));
  const lab = (txt, x, y, cls, anchor = "start") => <text x={x} y={y} className={cls} textAnchor={anchor}>{txt}</text>;
  const first = since ? since.first : null;
  return (
    <div className="tdchart tk-held" ref={ref}>
      <div className="tk-heldbar">
        <div className="seg" role="group" aria-label={T("Period")}>
          {since && <button type="button" className={range === "since" ? "on" : ""} aria-pressed={range === "since"} onClick={() => { setAuto(false); pick("since"); }}>{T("Since first entry")}</button>}
          <button type="button" className={range !== "since" || !since ? "on" : ""} aria-pressed={range !== "since" || !since} onClick={() => { setAuto(false); if (sel && onSel) onSel(null); pick("3m"); }}>{T("3 months")}</button>
        </div>
        {first && <span className="m">{T("First entry {day}", { day: dayOf(first + "T12:00:00Z") })}{before > 0 ? ` · ${before === 1 ? T("1 entry before these dates not shown") : T("{n} entries before these dates not shown", { n: before })}` : ""}</span>}
      </div>
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: H }} className="tdsvg" role="img" aria-label={T("The price since your positions opened, with your entries, average, safety exits and take profits")}
        onPointerMove={slide} onPointerUp={drop} onPointerCancel={drop}>
        {avg && area && <>
          <defs>
            <clipPath id="tkabove"><rect x="0" y="0" width={W} height={Math.max(0, Y(avg))} /></clipPath>
            <clipPath id="tkbelow"><rect x="0" y={Y(avg)} width={W} height={Math.max(0, H - Y(avg))} /></clipPath>
          </defs>
          <path d={area} className="tdarea" clipPath={short ? "url(#tkbelow)" : "url(#tkabove)"} />
          <path d={area} className="tdarea loss" clipPath={short ? "url(#tkabove)" : "url(#tkbelow)"} />
        </>}
        <polyline points={line} className="tdline" />
        {targets.map((v) => <g key={"tp" + v}><line x1={L} x2={Rx} y1={Y(v)} y2={Y(v)} className="tdtp" />{!handles.some((h) => h.k === "target" && h.v === v) && !crowded(targets, v) && lab(T("Take profit {price}", { price: priceText(v) }), L + 4, Y(v) - 6, "tdtpt")}</g>)}
        {stops.map((v) => <g key={"sl" + v}><line x1={L} x2={Rx} y1={Y(v)} y2={Y(v)} className="tdsl" />{!handles.some((h) => h.k === "stop" && h.v === v) && !crowded(stops, v) && lab(T("Safety exit {price}", { price: priceText(v) }), L + 4, Y(v) + 16, "tdslt")}</g>)}
        {avg && <><line x1={L} x2={Rx} y1={Y(avg)} y2={Y(avg)} className="tden" />{lab(avgTxt, Rx - 4, avgY, "tdent", "end")}</>}
        {/* 👆 tap an entry to pick its position in the list below, and a row to light its entry here (Angus, 22 Dec 2026) */}
        {[...seen].sort((a, b) => (`${a.platform}:${a.position_id}` === sel) - (`${b.platform}:${b.position_id}` === sel)).map((h, i) => <g key={"in" + h.position_id + i} className={"tdpick" + (sel != null && `${h.platform}:${h.position_id}` === sel ? " on" : "")}
          onClick={onSel ? () => onSel(`${h.platform}:${h.position_id}`) : undefined}>{onSel && <circle cx={X(h.opened_at)} cy={Y(h.entry)} r="12" fill="transparent" />}
          <circle cx={X(h.opened_at)} cy={Y(h.entry)} r={sel != null && `${h.platform}:${h.position_id}` === sel ? 7 : seen.length > 8 ? 3.5 : 5} className="tdin tdheld"><title>{T("Opened {day} at {price}", { day: dayMonthOf(h.opened_at), price: priceText(h.entry) })}</title></circle></g>)}
        <circle cx={nx} cy={ny} r="7" className="tdout" />{lab(T("Now {price}", { price: priceText(now) }), nx - 12, nowY, "tdoutt", "end")}
        {drag && <><line x1={L} x2={Rx} y1={Y(drag.v)} y2={Y(drag.v)} className={drag.k === "stop" ? "tdsl" : "tdtp"} strokeWidth="2.5" />
          {lab(`⠿ ${drag.k === "stop" ? T("Safety exit {price}", { price: priceText(drag.v) }) : T("Take profit {price}", { price: priceText(drag.v) })}`, L + 10, Y(drag.v) - 8, drag.k === "stop" ? "tdslt" : "tdtpt")}
          {drag.bad && <text x={L + 2} y={Y(drag.v) + 20} fontSize="14" fontWeight="700" fill="var(--bad)">✕</text>}</>}
        {/* the level's own name, at the left of its line, is the handle on the demo (a pill with ⠿, 44px to grab) */}
        {!drag && handles.map((h) => { const other = handles.find((o) => o.k !== h.k), gap = other ? Y(h.v) - Y(other.v) : 99;
          const off = Math.abs(gap) < 44 ? (gap >= 0 ? 1 : -1) * (44 - Math.abs(gap)) / 2 : 0;   // two handles close together: pushed apart, each 44px to grab (UI review)
          const yc = Y(h.v) + off, txt = `⠿ ${h.k === "stop" ? T("Safety exit {price}", { price: priceText(h.v) }) : T("Take profit {price}", { price: priceText(h.v) })}`, w = txt.length * 6.9 + 16;
          return <g key={"h" + h.k} data-drag="" style={{ cursor: "ns-resize", touchAction: "none" }} onPointerDown={grab(h.k)}>
            <rect x={L} y={yc - 22} width={w + 8} height="44" fill="transparent" />
            <rect x={L + 2} y={yc - 10} width={w} height="20" rx="10" fill="var(--ang-surface)" stroke={h.k === "stop" ? "var(--bad)" : "var(--good)"} />
            <text x={L + 10} y={yc + 4} fontSize="12" fontWeight="700" fill={h.k === "stop" ? "var(--bad-ink)" : "var(--good-ink)"}>{txt}</text></g>; })}
        {!drag && ghosts.map((h) => { const txt = pillTxt(h), w = txt.length * 6.9 + 16, yc = Y(h.v);
          return <g key={"g" + h.k} className="tdghost" style={{ cursor: "pointer" }} onClick={() => setGhostWhy(!ghostWhy)}>
            <rect x={L} y={yc - 22} width={w + 8} height="44" fill="transparent" />
            <rect x={L + 2} y={yc - 10} width={w} height="20" rx="10" fill="var(--ang-surface)" stroke="var(--ang-muted)" strokeDasharray="3 3" />
            <text x={L + 10} y={yc + 4} fontSize="12" fontWeight="700" fill="var(--ang-muted)">{txt}</text></g>; })}
        {[0, Math.round((src.t.length - 1) / 2), src.t.length - 1].map((i, k) => <text key={i} x={X(src.t[i])} y={H - 6} fontSize="11.5" fill="var(--ang-muted)" textAnchor={k === 0 ? "start" : k === 2 ? "end" : "middle"}>{long ? dayOf(src.t[i] + "T12:00:00Z") : dayMonthOf(src.t[i] + "T12:00:00Z")}</text>)}
      </svg>
      {pickedReal && !ghostWhy ? <p className="tk-dragwhy m">{demoAll.length ? T("This is a real {pf} position: MarketNavi can't change it yet. Pick an eToro demo position to drag its levels.", { pf: PF_NAME()[picked.platform] || picked.platform })
          : T("MarketNavi can't change real {pf} positions yet. Change this one in {pf} for now.", { pf: PF_NAME()[picked.platform] || picked.platform })}</p>
        : ghostWhy && realOnly ? <p className="tk-dragwhy bad" role="status">✕ {T("Dragging works on eToro demo positions. MarketNavi can't change real {pf} positions yet.", { pf: [...new Set((pickedReal ? [picked] : holding).filter((h) => h.platform !== "etoro_demo").map((h) => PF_NAME()[h.platform] || h.platform))].join(", ") })}</p>
        : drag && drag.bad ? <p className="tk-dragwhy bad" role="status">✕ {drag.bad}</p>
        : mixed && onDrop ? <p className="tk-dragwhy m">{T("Long and short parts are held together: change each one in the table below.")}</p>
        : can ? <p className="tk-dragwhy m">{!handles.length ? T("Set a safety exit or take profit below; then you can drag it on the chart.")
          : picked && demoAll.length > 1 ? T("Dragging changes the picked position only. Tap it again to change all {n} demo positions together.", { n: demoAll.length })
          : demoAll.length > 1 ? T("Dragging changes all {n} demo positions together. Pick one on the chart or in the list to change it alone.", { n: demoAll.length })
          : T("Drag the safety exit or take profit (⠿) on the chart: you confirm before anything goes to eToro.")}</p> : null}
    </div>
  );
}

// A choice row. An option that can't work stays in place, greyed, and says why when tapped (no hover on a phone).
function Seg({ value, options, onPick, label, disabled }) {
  const [why, setWhy] = useState(null);
  return (
    <div className="segwrap"><div className="seg" role="radiogroup" aria-label={label}>
      {options.map(([k, text, icon, off]) => <button key={k} type="button" role="radio" aria-checked={value === k} aria-disabled={off || disabled ? "true" : undefined} title={off || undefined}
        className={(value === k ? "on" : "") + (off ? " off" : "")} onClick={() => (off ? setWhy(why === off ? null : off) : disabled ? setWhy(disabled) : onPick(k))}>{icon && <Icon n={off ? "ban" : icon} size={15} />} {text}</button>)}
    </div>{why && <div className="reason">{why}</div>}</div>
  );
}

function Insight({ icon, tone, children, tested }) {
  return <div className="it"><span className="ic" style={tone ? { color: `var(--${tone})` } : undefined}><Icon n={icon} size={16} tone={false} /></span>
    <div className="t">{children}{tested && <div className="tested">{tested}</div>}</div></div>;
}

// A badge or control whose reason shows on hover and on a tap
function Tap({ className, tip, children }) {
  const [open, setOpen] = useState(false);
  return <><button type="button" className={className} title={tip} aria-expanded={open} onClick={() => setOpen(!open)}>{children}</button>{open && <span className="reason tapwhy">{tip}</span>}</>;
}
const word = (v) => (v == null ? "" : v >= 60 ? T("strong") : v >= 20 ? T("firm") : v > -20 ? T("weak") : v > -60 ? T("firm") : T("strong"));

// ⏳ While the ticket loads (Angus, 23 Dec 2026: "Loading…" for a long time looked stuck): the server's own steps, in
// its order, each shown for as long as it took on this device's last load (service/trade_ticket.py context timings),
// with the seconds counting.
// each label is a T("…") call made when shown, so the translation check sees it (and the language in use applies)
const LOAD_STEPS = [["ladder", () => T("Reading today's prices and the price ladder")], ["chart", () => T("Reading a year of daily prices")],
  ["account", () => T("Reading your positions and cash")], ["names", () => T("Checking your platforms")], ["demo", () => T("Reading your eToro demo account")],
  ["held", () => T("Drawing the chart since your first entry")], ["events", () => T("Checking for earnings and market events")]];
export function TicketLoading({ from }) {
  const [ms, setMs] = useState(0);
  useEffect(() => { const t0 = Date.now(), id = setInterval(() => setMs(Date.now() - t0), 250); return () => clearInterval(id); }, []);
  let last = {};
  try { last = JSON.parse(localStorage.getItem("ticket_timings") || "{}") || {}; } catch (e) { last = {}; }
  const k0 = from ? Math.max(0, LOAD_STEPS.findIndex((x) => x[0] === from)) : 0;
  let acc = 0, at = LOAD_STEPS.length - 1;
  for (let i = k0; i < LOAD_STEPS.length; i++) { acc += Math.max(400, Number(last[LOAD_STEPS[i][0]]) || 1200); if (ms < acc) { at = i; break; } }
  return <div className="empty tk-loading" style={{ height: 300 }} role="status" aria-live="polite">
    <span className="spin" aria-hidden="true" /> {LOAD_STEPS[at][1]()}… <span className="m">{T("{n} s", { n: Math.floor(ms / 1000) })}</span></div>;
}

export default function TradeTicket({ assetKey, view: askedView }) {
  const [ctx, setCtx] = useState(undefined);
  const [ch, setCh] = useState(null);
  const [review, setReview] = useState(false);
  const [viewNew, setViewNew] = useState(askedView === "new");
  // George's idea comes with his plan, so its ticket is the filled-in one, whatever way was used last; so does a plan saved from it (30 Dec 2026)
  const [{ idea, way }] = useState(() => { const s = handed(assetKey); return { idea: !!s.idea, way: s.idea || s.way === "flotilla" ? "flotilla" : null }; });
  ticketAs(way);                    // set while drawing, so every part of this ticket reads the same way
  useEffect(() => { window.scrollTo(0, 0); return () => { ticketAs(null); forget(assetKey); }; }, [assetKey]);
  const george = useRef(null), onCase = useCallback((x) => { george.current = x; }, []);      // his score now, kept with the plan
  const [round, setRound] = useState(0);                 // bumped to reload the context (after sending or closing)
  useEffect(() => {
    let live = true; if (!round) setCtx(undefined);
    const ask = (fast) => call(`/trade/context?${new URLSearchParams({ key: assetKey, lang, ...(fast ? { fast: "1" } : {}) })}`, { timeout: 60000 });
    const keep = (c) => { try { if (c && c.timings) localStorage.setItem("ticket_timings", JSON.stringify(c.timings)); } catch (e) { /* private mode */ } };
    const start = (c) => {          // the ticket's first choices, from a context that carries every platform
      const from = stored(assetKey, c.price) || {};
      const trending = String(c.regime || "").startsWith("trending");
      const pfs = c.platforms || [];
      const platform = (pfs.some((x) => x.code === from.platform) && from.platform) || c.settings.platform || (pfs.find((x) => x.connected && x.orders) || pfs.find((x) => x.connected) || pfs[0] || {}).code;
      setCh({ fromLadder: !!from.prices, side: from.side || "long", style: from.style || "swing", market: from.market || (trending ? "trending" : "consolidating"),
        orders: from.orders || 3, place: from.place || "moves", deepest: from.deepest ?? null, prices: from.prices || [], stop: from.stop ?? null, tp1: from.tp1 ?? null,
        half: !!from.half, per: from.per || null, notp: !!from.notp, exits: from.exits || null, risk: from.risk || (Object.entries(c.risk_levels || {}).find(([, v]) => v === from.risk_pct) || [])[0] || c.settings.risk || "balanced", capital: c.account && c.account.capital ? null : c.settings.capital || null, platform, smaller: from.smaller ?? true });
    };
    const fail = () => live && setCtx({ ok: false, why: T("The trade ticket couldn't load just now. Please try again in a minute.") });
    if (round) {                    // a reload after sending or closing: the full context, choices kept
      ask(false).then((c) => { if (live) { keep(c); setCtx(c); } }).catch(fail);
      return () => { live = false; };
    }
    // ⚡ (23 Dec 2026) both asked at once: the fast one (no live eToro demo read) shows real positions straight away;
    // the full one replaces it, and only the full one sets the ticket's first choices (the demo is a platform only
    // there). A full answer that fails or says not ok shows its message, never a half-loaded ticket.
    // Only a sign-in that passed two-step can have the demo read at all, so only then is the fast one asked too.
    let full = null;
    const whole = () => ask(false).then((c) => {
      if (!live) return;
      full = c; keep(c); setCtx(c);
      if (c && c.ok) start(c);
    }).catch(() => { full = full || {}; fail(); });   // a failed full answer still ends the fast one's turn
    stepPassed().then((two) => {
      if (!live) return;
      if (two) ask(true).then((c) => { if (live && !full && c && c.ok && c.demo_pending) setCtx(c); }).catch(() => { /* the full one decides */ });
      whole();
    });
    return () => { live = false; };
  }, [assetKey, round]);
  // 🧪 On the eToro demo the plan is sized on the demo account's own money and risk, not the real account's
  const onDemo = !!(ch && ch.platform === "etoro_demo" && ctx && ctx.demo && ctx.demo.connected);
  const pctx = useMemo(() => (ctx && ctx.ok ? (onDemo ? { ...ctx, account: ctx.demo } : ctx) : ctx), [ctx, onDemo]);
  const p = useMemo(() => (pctx && pctx.ok && ch && tradeMode() !== "bareboat" ? makePlan(pctx, onDemo ? { ...ch, capital: null } : ch) : null), [pctx, ch, onDemo]);   // Bareboat: no plan worked out
  const split = tp1Split();
  // how the trailing part is looked after: by MarketNavi after each close (eToro demo, the setting on), else by hand
  const autoOn = onDemo && autoTrail();
  // George's own way out of a swing, when it isn't the usual one (his settings; a real plan only: the demo follows the ticket's)
  const ownWay = !!(p && ch && ch.exits && p.style === "swing" && ch.platform !== "etoro_demo" && !(ch.exits.tp && ch.exits.trail));
  const trailWhy = p && p.style === "long"
    ? (autoOn ? T("A trailing exit that MarketNavi moves for you: after each weekly close, to about 3 weekly moves behind the best close so far, only ever closer. If a close is already past it, MarketNavi closes the position.")
      : T("A trailing exit, by hand: once a week, move the safety exit to about 3 weekly moves behind the best close so far, only ever closer."))
    : (autoOn ? T("A trailing exit that MarketNavi moves for you: from take profit 1, after each daily close, to 2.5 daily moves behind the best close so far (never below your average entry plus costs), only ever closer. If a close is already past it, MarketNavi closes the position.")
      : T("A trailing exit, by hand: after take profit 1, move the safety exit to your average entry. Then once a day after the close, move it to 2.5 daily moves behind the best close so far, only ever closer."));
  // no platform connected: the money the trade is sized on, typed once and kept for the next ticket
  const capTimer = useRef(null);
  const typeCapital = (v) => { setCh((c) => ({ ...c, capital: v })); clearTimeout(capTimer.current); capTimer.current = setTimeout(() => keepChoice({ trade_capital: v }), 800); };
  const sentIds = useRef({});                         // the request IDs of each plan's orders, kept across Review boxes

  if (ctx === undefined || (ctx && ctx.ok && !ch && !ctx.demo_pending)) return <div className="page"><TicketLoading /></div>;
  if (!ctx.ok) return <div className="page"><section className="card"><p className="sub">{ctx.why}</p></section></div>;
  const set = (k) => (v) => setCh((c) => ({ ...c, [k]: v, ...(k === "place" || k === "orders" || k === "market" || k === "side" || k === "style" ? { prices: [], stop: null, tp1: null } : {}) }));
  const pf = (ctx.platforms || []).find((x) => x.code === (ch && ch.platform)) || {};
  // What you hold: on the platform picked, never real and demo money added together (QA, 21 Dec 2026)
  const realHeld = (ctx.account || {}).holding || [], demoHeld = (ctx.demo || {}).holding || [];
  const demoAny = demoHeld.length + ((ctx.demo || {}).orders || []).length > 0;
  const showDemo = onDemo ? demoAny || !realHeld.length : !realHeld.length && demoAny;
  const holding = showDemo ? demoHeld : realHeld;
  const pending = showDemo ? (ctx.demo || {}).orders || [] : [];
  // the badge says whose money is on screen: in Manage, the positions shown (real or demo), not the ticket's platform
  // (Angus, 23 Dec 2026: real eToro positions were labelled "Demo money")
  const managing = (holding.length || pending.length) && !viewNew;
  // ⚡ the demo is still being read: real positions show now; with none, keep the loading line until it arrives, so
  // nothing is planned or sent on the demo without its own money and positions
  if (ctx.demo_pending && !(managing && !showDemo)) return <div className="page"><TicketLoading from="demo" /></div>;
  const head = (sub) => (
    <div className="tk-head"><h2>{ctx.name} <span className="m">{ctx.symbol}</span></h2><span className="price">{usd(ctx.price)}</span>
      {(() => {        // the platform's name (Angus, 23 Dec 2026: not "Real money" / "Demo money")
        const codes = managing ? [...new Set(holding.map((h) => h.platform))] : [ch && ch.platform].filter(Boolean);
        const demoOnly = codes.length > 0 && codes.every((c) => c === "etoro_demo");
        const name = codes.map((c) => PF_NAME()[c] || c).join(" · ");
        const tip = managing ? (demoOnly ? T("Positions on your eToro demo account: demo money, not real.")
          : T("Your real positions, as at the last sync. MarketNavi can't change them yet: that comes after the eToro demo test."))
          : demoOnly ? T("Orders go to your eToro demo account: demo money, not real.") : T("This version sends orders to the eToro demo only. Real accounts come next.");
        return name ? <Tap className={"tkbadge " + (demoOnly ? "demo" : "real")} tip={tip}>{name}</Tap> : null;
      })()}
      <span className="m sub2">{sub || T("Price as of {when}", { when: moment(ctx.price_at) })}</span></div>
  );

  if ((holding.length || pending.length) && !viewNew) return <Manage ctx={ctx} assetKey={assetKey} holding={holding} pending={pending} head={head} view={askedView}
    which={realHeld.length && demoAny ? (showDemo ? "demo" : "real") : null}
    onWhich={(w) => setCh((c) => ({ ...c, platform: w === "demo" ? "etoro_demo" : ((ctx.platforms || []).find((x) => x.code !== "etoro_demo" && x.connected) || {}).code || "etoro" }))} onNew={() => setViewNew(true)} onReload={() => setRound((r) => r + 1)} />;
  // ⛵ Bareboat (Angus, 21 Dec 2026): a plain ticket, every number typed by you, no suggestions
  if (tradeMode() === "bareboat") return <BareTicket ctx={ctx} assetKey={assetKey} head={head} sentIds={sentIds.current} onSent={() => { setViewNew(false); setRound((r) => r + 1); }} onSwitch={() => setCh((c) => ({ ...c }))} />;
  if (!p || !p.ok) return <div className="page"><section className="card">{head()}<p className="sub">{p && p.reason === "past_levels"
    ? T("The price is already past every Fibonacci level of the last move on that side. Pick another way to place the orders.")
    : p && p.reason === "no_swing" ? T("No recent swing to measure Fibonacci levels on. Pick another way to place the orders.") : T("No plan can be worked out for this asset just now.")}</p>
    <Seg value={ch.place} label={T("Place the orders")} onPick={set("place")} options={[["moves", T("Daily move"), "ruler"], ["fib", T("Fibonacci"), "layers"], ["single", T("One price"), "target"]]} /></section></div>;

  const crypto = ctx.kind === "crypto";
  const cks = makeChecks(pctx, p);
  const riskOptions = Object.entries({ ...(ctx.risk_levels || {}), ...(ch.risk === "custom" && ch.per ? { custom: ch.per } : {}) }).map(([k, v]) => [k, `${{ cautious: T("Cautious"), balanced: T("Balanced"), bold: T("Adventurous"), custom: T("Custom") }[k]} ${v}%`]);
  const major = p.events.find((e) => e.major), others = p.events.filter((e) => e !== major);      // every event while the trade would be held
  const cfd = p.side === "short" && (pf.code === "etoro" || pf.code === "etoro_demo");
  const checkFirst = (
    <div className="grp"><div className="lbl">{T("Check first")}</div>
      {!cks.length && !others.length && ctx.events_read !== false && <Insight icon="circle-check" tone="good">{T("Nothing blocks this plan.")}</Insight>}
      {cks.map(([tone, icon, what]) => <Insight key={what} icon={icon} tone={tone}>{
              what === "short_spot" ? T("Short isn't possible on {platform}: it's a spot account.", { platform: pf.name })
              : what === "too_close" ? <>{(p.rows.length > 1 ? T("{platform} keeps safety exits at least {pct}% from each order's price, so they sit from {near} to {far}, and the size is worked out on those (to be confirmed on the demo).", { platform: pf.name, pct: p.minPct, near: priceText(p.rows[0].stop), far: priceText(p.realStop) })
                : T("{platform} keeps safety exits at least {pct}% from the order's price, so it sits at {price}, and the size is worked out on that (to be confirmed on the demo).", { platform: pf.name, pct: p.minPct, price: priceText(p.realStop) }))}</>
              : what === "event" ? <><b>{major.name}</b>: {eventWhen(major)}, {T("inside this trade's holding time.")} {p.halve ? T("Your setting: go smaller, so the size is halved.") : ""}</>
              : what === "bad_stop" ? T("Your safety exit sits between the orders or on the wrong side: an order further out could only fill after it is hit. Put it past the deepest order.")
              : what === "far_stop" && p.why === "yours" ? T("Your safety exit is more than 50% from an order, so this can't be sent. Move it closer.")
              : what === "far_stop" && p.style === "long" ? T("This asset typically moves about {pct}% in a week, so a long-term safety exit would sit more than 50% from an order and can't be sent. Swing is a shorter trade with a closer exit. If you set a closer exit here, an ordinary week could hit it.", { pct: Math.round((p.atr / p.price) * 100) })
              : what === "far_stop" ? T("The safety exit is more than 50% from an order, so this can't be sent. This asset may move too much in a day for this kind of trade.")
              : what === "bad_tp" ? T("Take profit 1 sits on the wrong side of the average entry, so the plan uses {price} instead. Put it past the average entry.", { price: priceText(p.tp1) })
              : what === "tpSide" ? (p.side === "long" ? T("A take profit for a long sits above every order's price and today's price.") : T("A take profit for a short sits below every order's price and today's price."))
              : what === "tpNear" ? T("A take profit must sit at least 0.2% past today's price, on the profit side.")
              : what === "farOrder" ? T("An order more than half today's price away isn't accepted.")
              : what === "pastOrder" ? (p.side === "long" ? T("An order can't sit above today's price: it would fill at once.") : T("An order can't sit below today's price: it would fill at once."))
              : what === "ahead" ? T("Order {n} is past today's price: a limit order there fills straight away, at about the market price.", { n: p.ahead + 1 })
              : what === "cfd" ? T("A short on eToro is a CFD, not the asset itself: it pays an overnight fee every night, weekends included. That fee isn't counted in this plan yet.")
              : what === "limits" ? <>{p.overLimit ? `${T("Over your limit: lower the risk setting or close something first.")} ` : ""}{T("Total at risk {before} → {after} of {limit}", { before: `${p.before.toFixed(1)}%`, after: `${p.after.toFixed(1)}%`, limit: `${p.limits.total_risk}%` })}
                {p.cAfter != null ? <>; {T("crypto (moves together) {before} → {after} of {limit}", { before: `${p.cBefore.toFixed(1)}%`, after: `${p.cAfter.toFixed(1)}%`, limit: `${p.limits.cluster_risk}%` })}</> : null}.</>
              : what === "cash" ? T("More than your free cash on {platform}.", { platform: pf.name })
              : what === "unknown_held" ? T("No plan: we don't know the value of what you already hold.")
              : what === "capped" ? T("The size is capped at 20% of your capital in one position.") : null}</Insight>)}
      {others.map((e) => <Insight key={e.name + e.at} icon="calendar"><b>{e.name}</b>: {eventWhen(e)}{p.style === "long" ? "." : <>, {T("within the 10 days we allow for a swing trade.")}</>}</Insight>)}
      {p.style === "long" && <Insight icon="calendar">{T("Big US releases and rate decisions are checked for the next 2 weeks only; a long-term trade can last months.")}</Insight>}
      {ctx.events_read === false && <Insight icon="triangle-exclamation-point" tone="warn">{T("We couldn't check every date for this asset just now. Look for an earnings report or a rate decision yourself before you trade.")}</Insight>}
          </div>
  );

  // the app's own readings, when George's view can't be read or isn't open to this member
  const background = <div className="grp"><div className="lbl">{T("Background")}</div>
            {[["trend", "trending-up", T("Trend")], ["stretch", "target", T("Stretch")], ["flow", "audio-lines", T("Flow")]].map(([k, icon, name]) => {
              const v = (ctx.readings || {})[k];
              if (v == null) return null;
              const against = k !== "stretch" && v * (p.side === "long" ? 1 : -1) <= -20;
              return <Insight key={k} icon={icon} tone={against ? "warn" : undefined} tested={T("Shown, not tested")}><b>{name} {v > 0 ? "+" : ""}{Math.round(v)}</b> ({word(v)}){against ? ` · ${T("against this trade")}` : ""}</Insight>;
            })}
  </div>;
  const view = <Suspense fallback={background}><GeorgeView assetKey={assetKey} name={ctx.name} symbol={ctx.symbol} side={p.side} style={p.style} onCase={onCase} fallback={background} /></Suspense>;

  return (
    <div className="page">
      <div className="tk-wrap">
        <div className="tk">
          <a className={`linkish tk-backtop ${idea ? "always" : ""}`} href={idea ? "#trade" : `#asset/${assetKey}/chart`}>← {idea ? T("Back to George's ideas") : T("Back to the chart")}</a>
          {head()}
          <TicketChart ctx={ctx} p={p} onMove={(k, i, v) => setCh((c) => k === "order" ? { ...c, prices: Object.assign(p.rows.map((x) => x.price), { [i]: v }) } : { ...c, [k]: v })} />
          <div className="ins tk-phonechecks">{checkFirst}{view}</div>
          <div className="tk-row"><span className="m">{T("Style")}</span>
            <div><Seg value={p.style} label={T("Style")} onPick={set("style")} options={[["day", T("Day"), null, T("Day trades come later: no signal has been tested on intraday prices yet.")], ["swing", T("Swing")], ["long", T("Long-term")]]} />
              <div className="reason">{p.style === "long" ? T("Measured on the weekly chart; months. A trailing exit only.") : T("Measured on the daily chart; days to weeks.")}</div></div></div>
          <div className="tk-row"><span className="m">{T("Side")}</span>
            <div><Seg value={p.side} label={T("Side")} onPick={set("side")} options={[["long", T("Long"), "trending-up"], ["short", T("Short"), "trending-down", pf.can_short === false ? T("Short isn't possible on a spot account.") : null]]} />
              {pf.can_short === false && <div className="reason">{T("Short isn't possible on a spot account: pick a platform that allows it.")}</div>}</div></div>
          <div className="tk-row"><span className="m">{T("Platform")}</span>
            <div className="plats">{(ctx.platforms || []).map((x) => (
              <button key={x.code} type="button" className={"plat" + (x.code === ch.platform ? " on" : "")} aria-pressed={x.code === ch.platform}
                onClick={() => { set("platform")(x.code); keepChoice({ trade_platforms: { ...(currentSettings().trade_platforms || {}), [ctx.kind]: x.code } }); }}>
                {x.code === ch.platform && <Icon n="star" size={14} />} {x.name}
                <span className="why">{x.connected ? (x.cash != null ? T("{cash} free", { cash: usd(x.cash) }) : T("connected")) : T("not connected")}{x.orders ? "" : ` · ${T("read only for now")}`}</span></button>))}
              {pf.note && <div className="reason" style={{ flexBasis: "100%" }}>{pf.note}</div>}</div></div>

          <div className="tk-sec">
            <h3><Icon n="layers" size={16} /> {p.rows.length > 1 ? (onDemo ? T("Entry: {n} orders", { n: p.rows.length }) : T("Entry: {n} limit orders", { n: p.rows.length })) : T("Entry: one order")} <span className="m">{ch.fromLadder ? T("from the Pro chart's ladder · change any price") : T("worked out by the ladder engine · change any price")}</span></h3>
            <div className="tk-pick">
              <Seg value={ch.place} label={T("Place the orders")} onPick={set("place")} options={[["moves", T("Daily move"), "ruler"], ["fib", T("Fibonacci"), "layers", (ctx.swings || {})[p.side] ? null : T("No recent swing to measure Fibonacci levels on.")], ["single", T("One price"), "target"]]} />
              {ch.place !== "single" && <Seg value={String(ch.orders)} label={T("Orders")} onPick={(v) => set("orders")(Number(v))} options={["2", "3", "4", "5"].map((n) => [n, n])} />}
            </div>
            <div className="latscroll"><table className="lattbl lad">
              <thead><tr><th>{T("Order")}</th><th className="r">{T("Price")}</th><th className="r">{T("Share")}</th><th className="r">{T("Amount")}</th>{p.tooClose && <th className="r">{T("Safety exit")}</th>}<th className="r">{p.style === "long" ? T("Weekly moves") : T("Daily moves")}</th></tr></thead>
              <tbody>{p.rows.map((r, i) => (
                <tr key={i}><td>{T("Order {n}", { n: i + 1 })}</td>
                  <td className="r" data-l={T("Price")}><PriceBox near={ctx.price} value={r.price} label={T("Order {n} price", { n: i + 1 })} onChange={(v) => setCh((c) => { const prices = p.rows.map((x) => x.price); prices[i] = v; return { ...c, prices }; })} /></td>
                  <td className="r" data-l={T("Share")}>{Math.round(r.share * 100)}%</td>
                  <td className="r" data-l={T("Amount")}>{usd(r.amount)}</td>
                  {p.tooClose && <td className="r bad" data-l={T("Safety exit")}>{priceText(r.stop)}</td>}
                  <td className="r" data-l={p.style === "long" ? T("Weekly moves") : T("Daily moves")}>{r.moves.toFixed(2)}</td></tr>))}</tbody>
            </table></div>
            {p.rows.length > 1 && <p className="reason">{(p.style === "long" ? T("Nothing cancels by itself yet: cancel unfilled orders on {platform} yourself if the safety exit is hit, the price runs one weekly move away from order 1, or after 5 weeks.", { platform: pf.name })
              : T("Nothing cancels by itself yet: cancel unfilled orders on {platform} yourself if the safety exit is hit, take profit 1 is reached, the price runs one daily move away from order 1, or after 5 days.", { platform: pf.name }))}</p>}
          </div>

          <div className="tk-sec">
            <h3><Icon n="circle-x" size={16} /> {T("Exits")} <span className="m">{p.style === "long" ? T("suggested for a long-term trade · change any") : T("suggested for a swing trade · change any")}</span></h3>
            <div className="latscroll"><table className="lattbl cards exits">
              <thead><tr><th>{T("What")}</th><th className="r">{T("Price")}</th><th className="r">{T("Share")}</th></tr></thead>
              <tbody>
                <tr><td><b className="bad">{T("Safety exit")}</b><span className="why">{exitWhy(p.why, p.side, p.rows.length) || { weekly: T("3 weekly moves past your average"), yours: T("Your price") }[p.why]
                  }{p.tooClose ? ` · ${T("Closer than {platform} allows: each order's safety exit sits {pct}% from its own price (shown in the orders above), and the size is worked out on those.", { platform: pf.name, pct: p.minPct })}` : ""}</span></td>
                  <td className="r" data-l={T("Price")}><PriceBox near={ctx.price} value={p.stop} label={T("Safety exit price")} onChange={(v) => setCh((c) => ({ ...c, stop: v }))} /></td><td className="r" data-l={T("Share")}>{T("all")}</td></tr>
                {p.tp1 && <tr><td><b>{T("Take profit 1")}</b><span className="why">{T("{r}R from the average entry (R = the amount at risk)", { r: p.rr.toFixed(1) })}</span></td>
                  <td className="r" data-l={T("Price")}><PriceBox near={ctx.price} value={p.tp1} label={T("Take profit 1 price")} onChange={(v) => setCh((c) => ({ ...c, tp1: v }))} /></td><td className="r" data-l={T("Share")}>{ownWay ? T("a third") : split === "all" ? T("all") : split === "none" ? T("none: the trail starts here") : T("a third")}</td></tr>}
                {ownWay ? <tr><td><b>{p.tp1 ? T("The rest") : T("All of it")}</b><span className="why">{ch.exits.trail ? T("The safety exit follows the price from the start, as in George's settings") : p.tp1 ? T("Sold at four times the risk, as in George's settings") : T("Stays until the safety exit, as in George's settings")}</span></td>
                  <td className="r" data-l={T("Price")}>{ch.exits.trail ? T("trails") : p.tp1 ? priceText(p.avg + ((p.tp1 - p.avg) / p.rr) * 4) : "—"}</td><td className="r" data-l={T("Share")}>{p.tp1 ? T("two thirds") : T("all")}</td></tr>
                : (split !== "all" || !p.tp1 || p.style === "long") && <tr><td><b>{split === "none" ? T("Trail it all") : !p.tp1 ? T("All of it") : T("The rest")}</b><span className="why">{trailWhy}</span></td>
                  <td className="r" data-l={T("Price")}>{T("trails")}</td><td className="r" data-l={T("Share")}>{p.tp1 && split === "third" ? T("two thirds") : T("all")}</td></tr>}
              </tbody></table></div>
          </div>

          <div className="tk-sec">
            <h3><Icon n="shield" size={16} /> {T("Size")} <span className="m">{T("from your risk setting")}</span></h3>
            <Seg value={ch.risk} label={T("Risk per trade")} onPick={(v) => { setCh((c) => ({ ...c, risk: v, per: v === "custom" ? c.per || ctx.risk_levels.custom : null })); if (v !== "custom") keepChoice({ trade_risk: v }); }} options={riskOptions} />
            {!onDemo && !(ctx.account || {}).capital && !(ctx.account || {}).unread && <div className="tk-cap"><span className="m">{T("Your trading capital, in US dollars")}</span>
              <PriceBox amount clearable value={ch.capital} label={T("Your trading capital, in US dollars")} onChange={typeCapital} /></div>}
            <div className="figs">
              <div className="fig"><span className="m">{T("Total if all fill")}</span><span className="v">{usd(p.total)}</span></div>
              <div className="fig"><span className="m">{T("Average entry")}</span><span className="v">{priceText(p.avg)}</span></div>
              <div className="fig"><span className="m">{T("Loss at the safety exit")}</span><span className="v bad">{p.loss != null ? `−${usd(p.loss)}` : "—"}</span></div>
              <div className="fig"><span className="m">{!p.tp1 ? T("Take profit 1") : split === "all" ? T("Take profit 1 (all of it sold)") : split === "none" ? T("Take profit 1 (nothing sold: it trails)") : T("Take profit 1 (on the third sold)")}</span>
                <span className="v good">{p.gain1 != null && split !== "none" ? `+${usd(split === "all" && p.share1 ? p.gain1 / p.share1 : p.gain1)}` : "—"}</span></div>
            </div>
            <p className="reason">{p.capital ? T("Sized from the average entry down to the safety exit, after costs, on {capital} trading capital.", { capital: usd(p.capital) }) : (ctx.account || {}).unread ? T("Your account couldn't be read just now, so no size is worked out. Please try again in a minute.") : T("Type your trading capital above, or connect a platform, to size the trade.")}
              {p.halve ? ` ${T("Halved because {event} falls inside the holding time.", { event: major.name })}` : ""}{p.capped ? ` ${T("Capped at 20% of your capital in one position.")}` : ""}{ch.half ? <> {T("Half size: this plan was made close to a big release.")} <button type="button" className="linkish" onClick={() => setCh((c) => ({ ...c, half: false }))}>{T("Use the full size")}</button></> : null}</p>
            <div className={"lev" + (p.needsMore > 0 ? " bad" : "")}><b><Icon n={p.needsMore > 0 ? "triangle-exclamation-point" : "check"} size={15} /> {p.needsMore > 0 ? T("More than your free cash") : cfd ? T("No leverage, but a CFD") : T("No leverage")}</b>
              <span className="reason">{p.cash == null ? T("Your free cash on {platform} isn't known yet: it shows after the next sync.", { platform: pf.name }) : p.needsMore > 0
                ? T("Needs {more} more than the {cash} free on {platform}. Lower the risk setting rather than add leverage.", { more: usd(p.needsMore), cash: usd(p.cash), platform: pf.name })
                : T("Uses {total} of your {cash} free on {platform}.", { total: usd(p.total), cash: usd(p.cash), platform: pf.name })}</span></div>
          </div>

          <PurposeBox ctx={ctx} side={p.side} style={p.style} value={ch.purpose} onChange={set("purpose")} />

          <div className="tk-go">
            <button type="button" className="primary" onClick={() => setReview(true)} disabled={!p.shortOk || !p.total || p.overLimit || p.badStop || p.refused || p.badTp || p.needsMore > 0}><Icon n="check" size={16} /> {T("Review the order")}</button>
            <a className="ghost back" href={`#asset/${assetKey}/chart`} title={T("Back to the chart")} aria-label={T("Back to the chart")}><Icon n="chart-line" size={16} /> <span className="segt">{T("Back to the chart")}</span></a>
          </div>
        </div>

        <aside className="ins" aria-label={T("Insights")}>
          <h3><Icon n="sparkles" size={16} /> {T("Insights")}</h3>
          <div className="tk-deskchecks">{checkFirst}</div>
          <div className="tk-deskchecks">{view}</div>
          <div className="grp"><div className="lbl">{T("The plan")}</div>
            {p.rr && p.breakEven != null && !ownWay && split === "third" && <Insight icon="target">{T("Take profit 1 is {rr} times the risk away, and a third sells there. After {platform}'s fees, a trade that ended fully at either take profit 1 or the safety exit would need to win {be} of the time to break even. The trailing rest is what pays for the losing trades.", { rr: p.rr.toFixed(1), platform: pf.name, be: `${Math.round(p.breakEven * 100)}%` })}</Insight>}
            {p.rr && p.breakEven != null && !ownWay && split === "all" && <Insight icon="target">{T("Take profit 1 is {rr} times the risk away, and all of it sells there. After {platform}'s fees, a trade that ended at either take profit 1 or the safety exit would need to win {be} of the time to break even.", { rr: p.rr.toFixed(1), platform: pf.name, be: `${Math.round(p.breakEven * 100)}%` })}</Insight>}
            {p.rr && !ownWay && split === "none" && <Insight icon="target">{T("No take profit: all of it trails from take profit 1 ({rr} times the risk away). Big trends pay more, but a trade that turns back gives up more of its gain.", { rr: p.rr.toFixed(1) })}</Insight>}
            <Insight icon="ruler">{T("Safety exit {n} from the average entry.", { n: `${p.stopMoves.toFixed(1)} ${p.style === "long" ? T("weekly moves") : T("daily moves")}` })}
              {p.stopMoves < 1 ? ` ${T("Inside ordinary daily noise: an ordinary day could reach it.")}` : ""}</Insight>
            {p.fees != null && (p.feesKnown ? <Insight icon="receipt">{T("Costs about {fees} in {platform} fees (in and out), already counted in the size: {r} of the amount at risk.", { fees: usd(p.fees), platform: pf.name, r: `${Math.round((p.costR || 0) * 100)}%` })}</Insight>
              : <Insight icon="receipt" tone="warn">{T("Spread and overnight fees on {platform} aren't counted in this plan yet.", { platform: pf.name })}</Insight>)}
            {crypto && <Insight icon="hourglass">{T("Weekends: crypto books are thin, and a price can jump through the safety exit. The loss could then be bigger than planned.")}</Insight>}
            {!crypto && ctx.kind === "equity" && <Insight icon="hourglass">{T("Shares can open past the safety exit after a night or a weekend, and fill there.")}</Insight>}
          </div>
        </aside>
      </div>
      {review && <Review ctx={ctx} p={p} ch={ch} george={george.current} pf={pf} assetKey={assetKey} store={sentIds.current} onClose={() => setReview(false)} onSent={() => { forget(assetKey); setReview(false); setViewNew(false); setRound((r) => r + 1); }} />}
    </div>
  );
}

// The exact orders the plan would send. On the eToro demo, Send places them (service/etoro_demo.py send_plan checks
// every number again against eToro's live price): each entry order with its own safety exit, at market when eToro's
// live price is already there, else as eToro's market-if-touched (its API has no limit order); each order goes as
// two, a third with take profit 1 and two thirds without, since eToro can't sell part of a position at a price.
// One request ID per order, kept while this box is open: Send again resends only what didn't go (the server never
// sends a part twice).
// ⛵ Bareboat: a plain ticket. You type the side, the orders (price and amount), the safety exit and the take profit;
// nothing is suggested, sized or explained. Only what the platform would refuse is stopped, as you type it, with the
// reason (a short on a spot account, a safety exit on the wrong side or closer than the platform allows, more than
// your free cash). The order still goes through the same review, confirm and never-twice sending, and into the Journal.
function BareTicket({ ctx, assetKey, head, sentIds, onSent, onSwitch }) {
  const pfs = ctx.platforms || [];
  const [b, setB] = useState(() => ({ side: "long", platform: ctx.settings.platform || (pfs.find((x) => x.connected && x.orders) || pfs.find((x) => x.connected) || pfs[0] || {}).code,
    rows: [{ price: null, amount: null }], stop: null, tp: null, purpose: null }));
  const [review, setReview] = useState(false);
  const pf = pfs.find((x) => x.code === b.platform) || {};
  const sign = b.side === "long" ? 1 : -1;
  const set = (k) => (v) => setB((x) => ({ ...x, [k]: v }));
  const setRow = (i, k, v) => setB((x) => ({ ...x, rows: x.rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)) }));
  const rows = b.rows.map((r) => ({ price: r.price || ctx.price, amount: r.amount || 0, market: !r.price }));
  const total = rows.reduce((a, r) => a + r.amount, 0);
  const avg = total > 0 ? total / rows.reduce((a, r) => a + r.amount / r.price, 0) : null;
  const minPct = pf.min_stop_pct || 0;
  // what the platform would refuse, said where it happens
  const shortNo = b.side === "short" && pf.can_short === false;
  const stopSide = b.stop != null && rows.some((r) => sign * (r.price - b.stop) <= 0);
  const stopNear = b.stop != null && !stopSide && minPct > 0 && rows.some((r) => Math.abs(b.stop / r.price - 1) * 100 < minPct);
  // the take profit must be past every order's own price, as the order service checks (trader review, 21 Dec 2026)
  const tpSide = b.tp != null && (rows.some((r) => sign * (b.tp - r.price) <= 0) || sign * (b.tp - ctx.price) <= 0);
  // order prices the order service accepts: within half of today's price either way, and one at or past today's
  // price fills at once, so it must sit within 1% of it (etoro_demo.send_plan)
  const farOrder = b.rows.some((r) => r.price && Math.abs(r.price / ctx.price - 1) > 0.5);
  const pastOrder = b.rows.some((r) => r.price && sign * (r.price - ctx.price) > 0 && Math.abs(r.price / ctx.price - 1) > 0.01);
  const tpNear = b.tp != null && !tpSide && Math.abs(b.tp / ctx.price - 1) < TP_GAP;   // the server's 0.2% gap
  const overCash = pf.cash != null && total > pf.cash;
  // MarketNavi's own limits, checked again by the order service on every order: shown as you type
  const acct = (b.platform === "etoro_demo" ? ctx.demo : ctx.account) || {};
  const cap = acct.capital || ctx.settings.capital || null, lim = (b.platform === "etoro_demo" && ctx.demo_limits) || ctx.limits || {};
  const tiny = rows.some((r) => r.amount > 0 && r.amount < 10);
  const stopFar = b.stop != null && rows.some((r) => sign * (r.price - b.stop) > 0 && Math.abs(b.stop / r.price - 1) > 0.5);
  const missing = rows.some((r) => !(r.amount > 0));
  const loss = b.stop != null && avg != null ? rows.reduce((a, r) => a + r.amount * Math.abs(r.price - b.stop) / r.price, 0) : null;
  const noStop = b.stop == null;                        // MarketNavi's rule: limits are measured from the safety exit
  const lossPct = cap && loss != null ? (loss / cap) * 100 : null;
  const overRisk = lossPct != null && lossPct > 2.3;
  const risk = acct.risk_usd || {};
  const overTotal = !!(cap && loss != null && ((risk.total || 0) + loss) / cap * 100 > (lim.total_risk || 5));
  const overCrypto = !!(cap && loss != null && ctx.kind === "crypto" && ((risk.crypto || 0) + loss) / cap * 100 > (lim.cluster_risk || 3));
  const overSize = !!(cap && total / cap * 100 > (lim.position_value || 20) + 0.5);
  const blocked = farOrder || pastOrder || shortNo || stopSide || stopNear || stopFar || tpSide || tpNear || overCash || missing || noStop || tiny || overRisk || overTotal || overCrypto || overSize;
  // the one line above Review that names what to fix first (style guide: a disabled button says why)
  const fixFirst = missing ? T("Fix first: give every order an amount.") : noStop ? T("Fix first: add a safety exit.")
    : shortNo ? T("Fix first: pick Long, or a platform that allows shorts.") : T("Fix first: the line marked in red above.");
  const p = { side: b.side, style: null, rows: rows.map((r) => ({ price: r.price, amount: r.amount, stop: b.stop })), stop: b.stop, realStop: b.stop, tp1: b.tp,
    total, avg, loss, events: [], price: ctx.price, mode: "bareboat" };
  const bad = (on, text) => on && <div className="reason bad"><Icon n="x" size={14} /> {text}</div>;
  return (
    <div className="page">
      <div className="tk-wrap one">
        <div className="tk tk-bare">
          <a className="linkish tk-backtop" href={`#asset/${assetKey}/chart`}>← {T("Back to the chart")}</a>
          {head()}
          <p className="m tk-barenote"><Icon n="sailboat" size={15} /> {T("Bareboat: you type every number. Nothing is suggested.")} <button type="button" className="linkish" onClick={() => { keepChoice({ trade_mode: "flotilla" }); onSwitch(); }}>{T("Switch to Flotilla")}</button></p>
          {avg != null && <TicketChart ctx={ctx} p={p} />}
          <div className="tk-row"><span className="m">{T("Side")}</span>
            <div><Seg value={b.side} label={T("Side")} onPick={set("side")} options={[["long", T("Long"), "trending-up"], ["short", T("Short"), "trending-down", pf.can_short === false ? T("Short isn't possible on a spot account.") : null]]} />
              {bad(shortNo, T("Short isn't possible on {platform}: it's a spot account.", { platform: pf.name }))}</div></div>
          <div className="tk-row"><span className="m">{T("Platform")}</span>
            <div className="plats">{pfs.map((x) => (
              <button key={x.code} type="button" className={"plat" + (x.code === b.platform ? " on" : "")} aria-pressed={x.code === b.platform} onClick={() => set("platform")(x.code)}>
                {x.code === b.platform && <Icon n="star" size={14} />} {x.name}
                <span className="why">{x.connected ? (x.cash != null ? T("{cash} free", { cash: usd(x.cash) }) : T("connected")) : T("not connected")}{x.orders ? "" : ` · ${T("read only for now")}`}</span></button>))}</div></div>
          <div className="tk-sec">
            <h3><Icon n="layers" size={16} /> {b.rows.length > 1 ? T("Entry: {n} orders", { n: b.rows.length }) : T("Entry: one order")} <span className="m">{T("a blank price uses today's price: the review shows how it goes")}</span></h3>
            <div className="latscroll"><table className="lattbl lad">
              <thead><tr><th>{T("Order")}</th><th className="r">{T("Price")}</th><th className="r">{T("Amount")}</th></tr></thead>
              <tbody>{b.rows.map((r, i) => (
                <tr key={i}><td><div className="tk-ordername">{T("Order {n}", { n: i + 1 })}{b.rows.length > 1 && <button type="button" className="ghost icon tk-del" aria-label={T("Remove order {n}", { n: i + 1 })} title={T("Remove order {n}", { n: i + 1 })}
                    onClick={() => setB((x) => ({ ...x, rows: x.rows.filter((_, j) => j !== i) }))}><Icon n="trash" size={16} /></button>}</div></td>
                  <td className="r" data-l={T("Price")}><PriceBox near={ctx.price} value={r.price} label={T("Order {n} price", { n: i + 1 })} onChange={(v) => setRow(i, "price", v)} clearable /></td>
                  <td className="r" data-l={T("Amount")}><PriceBox value={r.amount} label={T("Order {n} amount in dollars", { n: i + 1 })} onChange={(v) => setRow(i, "amount", v)} clearable amount /></td></tr>))}</tbody>
            </table></div>
            {b.rows.length < 5 && <p><button type="button" className="ghost bordered tk-add" onClick={() => setB((x) => ({ ...x, rows: [...x.rows, { price: null, amount: null }] }))}><Icon n="plus" size={15} /> {T("Add an order")}</button></p>}
            {bad(missing && b.rows.some((r) => r.price || r.amount), T("Every order needs an amount."))}
            {bad(tiny, T("Each order needs at least $10: eToro's smallest order."))}
            {bad(farOrder, T("An order more than half today's price away isn't accepted."))}
            {bad(pastOrder, b.side === "long" ? T("An order above today's price fills at once, so keep it within 1% of today's price, or leave the price blank.") : T("An order below today's price fills at once, so keep it within 1% of today's price, or leave the price blank."))}
          </div>
          <div className="tk-sec">
            <h3><Icon n="circle-x" size={16} /> {T("Exits")} <span className="m">{T("safety exit needed · take profit optional")}</span></h3>
            <div className="latscroll"><table className="lattbl cards exits">
              <thead><tr><th>{T("What")}</th><th className="r">{T("Price")}</th></tr></thead>
              <tbody>
                <tr><td><b className="bad">{T("Safety exit")}</b>{noStop && total > 0 ? <span className="why">{T("MarketNavi's rule, not the platform's: its risk limits are measured from the safety exit, so every order needs one.")}</span> : null}{bad(stopSide, b.side === "long" ? T("A safety exit for a long sits below every order.") : T("A safety exit for a short sits above every order."))}
                  {bad(stopNear, T("{platform} keeps safety exits at least {pct}% from each order's price.", { platform: pf.name, pct: minPct }))}
                  {bad(stopFar, T("A safety exit more than half the price away isn't accepted."))}</td>
                  <td className="r" data-l={T("Price")}><PriceBox near={ctx.price} value={b.stop} label={T("Safety exit price")} onChange={set("stop")} clearable /></td></tr>
                <tr><td><b>{T("Take profit")}</b>{bad(tpSide, b.side === "long" ? T("A take profit for a long sits above every order's price and today's price.") : T("A take profit for a short sits below every order's price and today's price."))}{bad(tpNear, T("A take profit must sit at least 0.2% past today's price, on the profit side."))}</td>
                  <td className="r" data-l={T("Price")}><PriceBox near={ctx.price} value={b.tp} label={T("Take profit price")} onChange={set("tp")} clearable /></td></tr>
              </tbody></table></div>
          </div>
          <div className="tk-sec">
            <div className="figs">
              <div className="fig"><span className="m">{T("Total if all fill")}</span><span className="v">{usd(total)}</span></div>
              <div className="fig"><span className="m">{T("Average entry")}</span><span className="v">{priceText(avg)}</span></div>
              <div className="fig"><span className="m">{T("Loss at the safety exit")}</span><span className="v bad">{loss != null ? `−${usd(loss)}` : "—"}</span></div>
            </div>
            {bad(overCash, T("More than your free cash on {platform}.", { platform: pf.name }))}
            {bad(overRisk, T("The loss at the safety exit is {pct} of your capital: MarketNavi's limit is 2.3% a trade.", { pct: `${(lossPct || 0).toFixed(1)}%` }))}
            {bad(!overRisk && (overTotal || overCrypto), overCrypto ? T("This would take the risk on all your crypto over MarketNavi's {limit} limit.", { limit: `${lim.cluster_risk || 3}%` }) : T("This would take the risk on everything you hold over MarketNavi's {limit} limit.", { limit: `${lim.total_risk || 5}%` }))}
            {bad(overSize, T("One position over {limit} of your capital isn't accepted.", { limit: `${lim.position_value || 20}%` }))}
          </div>
          <PurposeBox ctx={ctx} side={b.side} style={null} value={b.purpose} onChange={set("purpose")} suggest={false} />
          {blocked && <p className="reason bad tk-fixfirst">{fixFirst}</p>}
          <div className="tk-go">
            <button type="button" className="primary" onClick={() => setReview(true)} disabled={blocked}><Icon n="check" size={16} /> {T("Review the order")}</button>
            <a className="ghost back" href={`#asset/${assetKey}/chart`} title={T("Back to the chart")} aria-label={T("Back to the chart")}><Icon n="chart-line" size={16} /> <span className="segt">{T("Back to the chart")}</span></a>
          </div>
        </div>
      </div>
      {review && <Review ctx={ctx} p={p} ch={{ purpose: b.purpose }} pf={pf} assetKey={assetKey} store={sentIds} onClose={() => setReview(false)} onSent={onSent} />}
    </div>
  );
}

function Review({ ctx, p, ch = {}, george, pf, assetKey, store, onClose, onSent }) {
  // fixed while this box is open, so "Send the rest again" sends the same parts (code review)
  const [split] = useState(() => tp1Split()), autoOn = autoTrail();
  const others = pendingSteps((ctx.demo || {}).orders || [], (ctx.demo || {}).plans || []).length;   // orders already waiting on this asset, as the list shows them
  const shut = useRef(onClose);
  const [busy, setBusy] = useState(false), [res, setRes] = useState(null), [err, setErr] = useState(""), [waiting, setWaiting] = useState(false);
  // the same plan keeps its request IDs even if this box is closed and opened again: never sent twice
  const sig = JSON.stringify([assetKey, p.mode || "flotilla", p.side, p.rows.map((r) => [r.price, Math.round(r.amount * 100), r.stop]), p.tp1, split]);   // a new split is a new plan
  if (!store[sig]) store[sig] = p.rows.map(() => uuid());
  const ids = useRef(store[sig]);
  shut.current = res ? onSent : onClose;               // after a send, closing it any way reloads what eToro has
  useEffect(() => { const k = (e) => { if (e.key === "Escape") shut.current(); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  const buy = p.side === "long" ? T("Buy") : T("Sell short");
  const demo = pf.code === "etoro_demo", canSend = demo && pf.orders === "send";
  const live = demo && ctx.demo && ctx.demo.live ? (p.side === "long" ? ctx.demo.live.ask : ctx.demo.live.bid) : null;
  const ref = live || p.price;
  const atMarket = (r) => (p.side === "long" ? r.price >= ref * 0.999 : r.price <= ref * 1.001);
  const send = async (more) => {
    setBusy(true); setErr(""); setWaiting(false);
    try {
      const got = await call("/trade/demo/send", { method: "POST", timeout: 120000, body: { key: assetKey, side: p.side, more: !!more || !!res, whole: p.mode === "bareboat", split: p.mode === "bareboat" ? undefined : split,
        orders: p.rows.map((r, i) => ({ price: r.price, amount: Math.round(r.amount * 100) / 100, stop: r.stop, target: p.tp1 || null, requestId: ids.current[i] })),
        // what the ticket showed, kept with the write-once plan record for the Journal (never used for an order)
        note: { mode: p.mode || "flotilla", ...(george && george.side === p.side && george.style === p.style ? { george: { score: george.score, answers: george.answers } } : {}), style: p.style, risk: p.riskPct, place: ch.place, market: ch.market, smaller: ch.smaller, regime: ctx.regime, readings: ctx.readings,
          events: (p.events || []).map((e) => e.name), total: p.total, loss: p.loss, avg: p.avg, tp1: p.tp1, rr: p.rr,
          break_even: p.breakEven, stop_why: p.why, atr: p.atr, purpose: purposeOf(ch.purpose, ctx, p) } } });
      const n = {}; (got.orders || []).forEach((o) => { n[o.n - 1] = o; }); setRes(n);
    } catch (e) { if (String(e && e.message).includes("orders_waiting")) setWaiting(true); else setErr(why(e)); }
    setBusy(false);
  };
  const [saved, setSavedState] = useState(!!store[sig + ":saved"]);   // the same plan isn't saved twice
  const setSaved = (v) => { store[sig + ":saved"] = v; setSavedState(v); };
  const saving = useRef(false);
  const save = async () => {                            // 🎫 a real account: keep the plan; the Trade log links the position
    if (saving.current) return;                         // a double tap saves once
    saving.current = true; setBusy(true); setErr("");
    try {
      await call("/trade/plan/save", { method: "POST", body: { key: assetKey, side: p.side, platform: pf.code, connection_id: pf.connection || null,
        orders: p.rows.map((r) => ({ price: r.price, amount: Math.round(r.amount * 100) / 100, stop: r.stop, target: p.tp1 || null })),
        note: { mode: p.mode || "flotilla", ...(george && george.side === p.side && george.style === p.style ? { george: { score: george.score, answers: george.answers } } : {}), style: p.style, risk: p.riskPct, place: ch.place, market: ch.market, smaller: ch.smaller, regime: ctx.regime, readings: ctx.readings,
          events: (p.events || []).map((e) => e.name), total: p.total, loss: p.loss, avg: p.avg, tp1: p.tp1, rr: p.rr,
          break_even: p.breakEven, stop_why: p.why, atr: p.atr, ...(ch.exits ? { exits: ch.exits } : {}), ...(ch.half ? { half: true } : {}), purpose: purposeOf(ch.purpose, ctx, p) } } });
      setSaved(true);
    } catch (e) { setErr(why(e)); saving.current = false; }
    setBusy(false);
  };
  const canSave = !demo && ["etoro", "binance", "coinbase", "kraken"].includes(pf.code) && pf.connected;
  const sent = !!res && p.rows.every((r, i) => res[i] && res[i].ok);
  const allNow = p.rows.every(atMarket);
  return (
    <div className="tk-dim" role="dialog" aria-modal="true" aria-label={T("Review the order")} onClick={(e) => { if (e.target === e.currentTarget && !busy) shut.current(); }}>
      <div className="tk-modal">
        <div className="bar"><h2 style={{ margin: 0 }}>{T("Review the order")}</h2><button type="button" className="ghost icon" style={{ marginLeft: "auto" }} onClick={res ? onSent : onClose} disabled={busy} aria-label={T("Close")}>✕</button></div>
        <p className="sub" style={{ margin: 0 }}>{p.style ? T("{platform} · {asset} · {style}", { platform: pf.name, asset: `${ctx.name} (${ctx.symbol})`, style: p.style === "long" ? T("Long-term") : T("Swing") }) : `${pf.name} · ${ctx.name} (${ctx.symbol})`}
          {live ? ` · ${T("eToro's price now {price}", { price: priceText(live) })}` : ""}</p>
        <ol className="tk-orders">
          {p.rows.map((r, i) => {
            const done = res && res[i];
            return <li key={i}>{demo ? (atMarket(r) ? T("{buy} {amount} at the market price now (at the next open if the market is closed); last price {price}", { buy, amount: usd(r.amount), price: priceText(ref) })
              : T("{buy} {amount} when eToro's price reaches {price}", { buy, amount: usd(r.amount), price: priceText(r.price) }))
              : T("{buy} {amount} at {price} (limit)", { buy, amount: usd(r.amount), price: priceText(r.price) })}
              {demo && <span className="m"> · {T("safety exit {price}", { price: priceText(r.stop) })}{p.mode === "bareboat" && p.tp1 ? ` · ${T("take profit {price}", { price: priceText(p.tp1) })}` : ""}</span>}
              {done && ((done.legs || []).some((l) => l.check) ? <b className="warn"> ? {T("sent before, or no answer: check it on eToro before sending again")}</b>
                : (done.legs || []).some((l) => l.ok) && !done.ok ? <b className="warn"> ⚠ {T("part sent: the take-profit third went; the rest didn't ({why}). Send the rest again.", { why: (done.legs || []).map((l) => l.said || (l.error && why(l.error))).find(Boolean) || T("refused") })}</b>
                : <b className={done.ok ? "good" : "bad"}> {done.ok ? `✓ ${T("sent")}` : `✕ ${(done.legs || []).map((l) => l.said || (l.error && why(l.error))).find(Boolean) || T("refused")}`}</b>)}</li>;
          })}
          {!demo && (p.tooClose ? p.rows.map((r, i) => <li key={"s" + i}>{T("Safety exit on order {n} at {price}", { n: i + 1, price: priceText(r.stop) })}</li>)
            : <li>{T("Safety exit at {price} on every order", { price: priceText(p.stop) })}</li>)}
          {!demo && p.tp1 && split === "none" && <li>{T("No take profit: trail it all by hand from take profit 1 ({price}).", { price: priceText(p.tp1) })}</li>}
          {!demo && p.tp1 && split !== "none" && <li>{p.mode === "bareboat" || split === "all" ? T("Take profit at {price}", { price: priceText(p.tp1) }) : p.rows.length > 1 ? T("Take profit 1 at {price}: {platform} can't sell part of a position at a price. Set it on order 2, or close a third by hand when it's reached.", { price: priceText(p.tp1), platform: pf.name })
            : T("Take profit 1 at {price}: close a third by hand when it's reached.", { price: priceText(p.tp1) })}</li>}
        </ol>
        <p className="reason">{T("If every order fills: {total} in all, average {avg}; about {loss} lost if the safety exit fills at its price, and a gap can make it more.", { total: usd(p.total), avg: priceText(p.avg), loss: usd(p.loss) })}</p>
        {demo && p.tp1 && p.mode !== "bareboat" && <p className="reason tk-splitnote"><Sketch k={split} />{split === "all" ? T("Each order goes to eToro whole, with take profit 1 at {price}: it all closes there.", { price: priceText(p.tp1) })
          : split === "none" ? T("Each order goes to eToro whole, with no take profit: it all trails from take profit 1 ({price}).", { price: priceText(p.tp1) })
          : T("Each order goes to eToro in two parts: ⅓ closes by itself at take profit 1 ({price}), ⅔ stays open and trails. Under Orders waiting to fill they show together as one step (an order under $30 goes whole, without take profit 1).", { price: priceText(p.tp1) })}
          </p>}
        {demo && p.mode !== "bareboat" && <a className="chip tk-setchip" href="#settings/trading" title={T("Change what happens at take profit 1, and whether MarketNavi moves the safety exit, in Settings › Trading")}><Icon n="settings" size={15} /> {T("Change in Settings")}</a>}
        {demo && p.mode !== "bareboat" && (split !== "all" || p.style === "long") && <p className="reason">{autoOn ? T("MarketNavi moves the safety exit closer for you after each close, and closes the position if a close is already past it. A safety exit isn't guaranteed: prices can jump past it.")
          : T("eToro keeps the safety exit fixed. After take profit 1, move it closer by hand with the shield beside it in Your positions.")}</p>}
        {(pf.code === "etoro" || demo) && <p className="reason">{T("On eToro the safety exit is called Stop Loss.")}</p>}
        {demo ? (!allNow && <p className="reason">{T("eToro's API has no limit orders. An order below today's price (above, for a short) waits until eToro's price reaches it, then fills at the next available price. After a gap that can be lower than your price (higher, for a short), even past the safety exit.")}</p>)
          : <p className="reason">{T("Check {platform}'s live price first: this plan uses the last daily close. If the price is already past order 1, that order fills straight away.", { platform: pf.name })}</p>}
        {!demo && !canSave && <p className="note bad">{T("Connect {platform} in the Trade log first.", { platform: pf.name })}</p>}
        {!demo && canSave && <p className="note">{saved ? T("Plan saved. Place the orders on {platform}: the next time the Trade log reads {platform}, the new position gets this plan and its purpose.", { platform: pf.name })
          : T("Sending from the ticket comes later for real accounts. Save the plan now, then place the orders on {platform} yourself: the Trade log links the new position to it.", { platform: pf.name })}</p>}
        {demo && !canSend && <p className="note">{pf.note}</p>}
        {/* other orders already waiting on this asset are left alone: say so plainly before sending, no extra step (Angus, 23 Dec 2026) */}
        {demo && (others > 0 || waiting) && !res && <p className="reason">{others > 1 ? T("Your {n} orders already waiting on {asset} stay as they are. This sends a new plan.", { n: others, asset: ctx.name })
          : T("Your order already waiting on {asset} stays as it is. This sends a new plan.", { asset: ctx.name })}</p>}
        {err && <p className="note bad">{err}</p>}
        <div className="tk-go">
          {sent ? <button type="button" className="primary" onClick={onSent}><Icon n="check" size={16} /> {allNow ? T("Done: see the position") : T("Done: see your orders")}</button>
            : !demo ? <button type="button" className="primary" disabled={!canSave || busy || saved} onClick={save} title={canSave ? undefined : T("Connect {platform} in the Trade log first.", { platform: pf.name })}><Icon n={saved ? "check" : "notebook-pen"} size={16} /> {saved ? T("Plan saved") : busy ? T("Saving…") : T("Save the plan")}</button>
            : <button type="button" className="primary" disabled={!canSend || busy} onClick={() => send(others > 0 || waiting)}><Icon n="send" size={16} /> {busy ? T("Sending…") : res ? T("Send the rest again") : T("Send to {platform}", { platform: pf.name })}</button>}
          <button type="button" className="ghost" onClick={res ? onSent : onClose} disabled={busy}>{res ? T("Close") : T("Back to the plan")}</button></div>
      </div>
    </div>
  );
}

// 🎫 The Journal's purpose questions, answered while the trade is prepared (Angus, 21 Dec 2026), saved with the plan.
// A purpose is suggested from today's reading and marked so; one tap changes it. One that contradicts the ticket's
// style (or side) is greyed, with the reason on hover. "Out by" starts at no limit: the trailing safety exit decides.
export function suggestPurpose(ctx, side, style) {
  if (style === "long") return "hold";
  const reg = String((ctx && ctx.regime) || ""), stretch = ((ctx && ctx.readings) || {}).stretch;
  const withTrend = (reg === "trending_up" && side === "long") || (reg === "trending_down" && side === "short");
  if (withTrend) return side === "long" && stretch != null && stretch <= -20 ? "dip" : "trend";
  if (reg === "ranging") return "swing";
  return null;
}
const ruledOut = (k, side, style) => (style && ((k === "hold" && style !== "long") || (k === "swing" && style === "long"))) || (k === "dip" && side === "short");
export const purposeOf = (v, ctx, p) => {
  // only a purpose the member picked (or confirmed) is saved: a suggestion left alone isn't theirs (trader review)
  const sug = suggestPurpose(ctx, p.side, p.style), mine = v && v.kind && !ruledOut(v.kind, p.side, p.style) ? v.kind : null;
  return mine ? { kind: mine, sure: (v && v.sure) || null, out_days: v ? v.out_days ?? null : null, why: (v && v.why) || "", suggested: sug === mine ? sug : null } : null;
};
export function PurposeBox({ ctx, side, style, value, onChange, suggest = true }) {
  const sug = suggest ? suggestPurpose(ctx, side, style) : null;
  const off = (k) => (style && k === "hold" && style !== "long" ? T("This ticket's style is Swing. Switch the style to Long-term to pick it.")
    : style && k === "swing" && style === "long" ? T("This ticket's style is Long-term. Switch the style to Swing to pick it.")
    : k === "dip" && side === "short" ? T("Buying a dip is for a long.") : null);
  const v0 = value || {}, v = off(v0.kind) ? { ...v0, kind: null } : v0, kind = v.kind || sug;   // a pick the style now rules out is dropped
  const set = (k, x) => onChange({ ...v, [k]: x });
  const SURE = [T("A guess"), T("Not very"), T("Fairly"), T("Quite"), T("Very")];
  const step = Math.max(0, OUT_STEPS.indexOf(v.out_days ?? null));
  const reg = ((ctx && ctx.regime_words) || {})[ctx && ctx.regime];
  return <div className="tk-sec tk-purpose">
    <h3><PurposeIcon kind={kind || "none"} size={16} /> {T("Purpose, for your Journal")} <span className="m">{T("optional")}</span></h3>
    <p className="m tk-pnote">{T("Saved with the plan: the Journal entry fills itself when an order fills.")}</p>
    <p className="tk-q">{T("What's it for?")} {!v.kind && sug && <span className="m">{reg ? T("Suggested from today's reading ({regime}): tap it to confirm, or pick another.", { regime: reg }) : T("Suggested from today's reading: tap it to confirm, or pick another.")}</span>}</p>
    <div className="pskinds tk-kinds" role="group" aria-label={T("What's it for?")}>
      {KINDS.map((k) => { const why = off(k); return <button key={k} type="button" disabled={!!why} aria-pressed={v.kind === k} className={v.kind === k ? "on" : !v.kind && sug === k ? "sug" : ""}
        onClick={() => set("kind", v.kind === k ? null : k)} title={why || PURPOSE()[k][1] + (k === sug && !v.kind ? ` (${T("suggested")})` : "")}><PurposeIcon kind={k} size={26} stroke={1.8} />{PURPOSE()[k][0]}</button>; })}
    </div>
    <div className="tk-qrow">
      <div><p className="tk-q">{T("Out by")} <b>{outLabel(v.out_days ?? null)}</b></p>
        <input type="range" className="psrange" min="0" max={OUT_STEPS.length - 1} step="1" value={step} onChange={(e) => set("out_days", OUT_STEPS[Number(e.target.value)])}
          aria-label={T("Out by")} aria-valuetext={outLabel(v.out_days ?? null)} style={{ "--p": `${(step / (OUT_STEPS.length - 1)) * 100}%` }} />
        <div className="psticks">{[[1, T("1 day")], [14, T("2 weeks")], [null, T("No limit")]].map(([d, l]) => {
          const at = (OUT_STEPS.indexOf(d) / (OUT_STEPS.length - 1)) * 100;
          return <span key={l} style={{ left: `${at}%`, transform: at === 0 ? "none" : at === 100 ? "translateX(-100%)" : "translateX(-50%)" }}>{l}</span>; })}</div>
</div>
      <div className="tk-sure"><p className="tk-q">{T("How sure?")} <span className="m">{v.sure ? SURE[v.sure - 1] : ""}</span></p>
        <div className="tk-bars" role="group" aria-label={T("How sure: {n} of 5", { n: v.sure || 0 })}>
          {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" className={(v.sure || 0) >= n ? "on" : ""} onClick={() => set("sure", v.sure === n ? null : n)} aria-label={SURE[n - 1]} aria-pressed={v.sure === n} title={SURE[n - 1]}><i style={{ height: 7 + n * 5 }} /></button>)}
        </div></div>
    </div>
    <p className="tk-q" id="tk-why-l">{T("Why?")} <span className="m">{T("Type it, or press the microphone and say it.")}</span></p>
    <div className="tk-why"><textarea rows={2} maxLength={1000} aria-labelledby="tk-why-l" value={v.why || ""} onChange={(e) => set("why", e.target.value)} />
      <Mic value={v.why || ""} onChange={(x) => set("why", x)} max={1000} size={20} /></div>
    {!v.kind && (v.why || v.sure || v.out_days) && <p className="note">{T("Pick what it's for to keep these answers: the Journal needs a purpose.")}</p>}
  </div>;
}

// Manage and close what you hold in this asset (on any connected platform). Positions and orders on the eToro demo
// can be changed here: move a safety exit closer, close all or part of a position, cancel an order that hasn't
// filled. Real accounts follow with the locked-down order service.
const PF_NAME = () => ({ etoro: "eToro", binance: "Binance", coinbase: "Coinbase", etoro_demo: T("eToro demo") });
export function Manage({ ctx, assetKey, holding: heldNow, pending: waitingNow, head, onNew, onReload, which, onWhich, view }) {
  const plans = ((ctx.demo || {}).plans || []);
  // ⚡ Shown at once, then checked (Angus, 23 Dec 2026: "show it immediately and self-correct if it didn't get set"):
  // a change eToro accepted is shown straight away, marked as waiting, until a read shows eToro has applied it; if it
  // still hasn't after 40 seconds the row goes back to what eToro has, with a note saying what didn't happen. Display
  // only: the summary figures stay eToro's own, and a row that is waiting can't be changed again (code review).
  const [optim, setOptim] = useState({});                       // position id → {stop?, target?, close?, at, was}
  const [gone, setGone] = useState({});                         // cancelled order id → when
  const near = (a, b) => (a || 0) > 0 && (b || 0) > 0 && Math.abs(a - b) <= Math.max(a, b) * 2e-4;   // within a tick
  const applied = (c, h) => (c.close === "all" ? !h
    : !!h && (c.stop === undefined || near(h.stop, c.stop)) && (c.target === undefined || (c.target ? near(h.target, c.target) : !h.target))
      && (!(c.close > 0) || (h.units || 0) < (c.was.units || 0) - c.close / 2));
  const findHeld = (id) => heldNow.find((x) => String(x.position_id) === String(id));
  const live = Object.fromEntries(Object.entries(optim).filter(([id, c]) => !applied(c, findHeld(id))));   // still waiting
  const holding = heldNow.filter((h) => !(live[h.position_id] && live[h.position_id].close === "all"))
    .map((h) => { const o = live[h.position_id]; if (!o) return h;
      const keep = o.close > 0 && h.units ? Math.max(0, 1 - o.close / h.units) : 1;
      return { ...h, stop: o.stop !== undefined ? o.stop : h.stop, target: o.target !== undefined ? (o.target || null) : h.target,
        value: (h.value || 0) * keep, invested: (h.invested || 0) * keep, pnl: h.pnl == null ? h.pnl : h.pnl * keep,
        units: (h.units || 0) * keep, waiting: true }; });
  const pending = waitingNow.filter((o) => !gone[o.order_id]);
  // from a trailing alert: only a level the server worked out for one of this asset's plans, never the link's own number
  const asked = /^trail-/.test(view || "") ? Number(String(view).slice(6)) : null;
  const trailPlan = asked > 0 ? plans.find((pl) => Number(pl.trail) > 0 && Math.abs(Number(pl.trail) - asked) <= Number(pl.trail) * 1e-6) : null;
  const trailTo = trailPlan ? Number(trailPlan.trail) : null;
  const trailParts = trailPlan ? holding.filter((h) => h.platform === "etoro_demo" && (trailPlan.positions || []).includes(String(h.position_id))) : [];
  const pendRef = useRef(null);
  useEffect(() => { if (view === "orders" && pendRef.current) pendRef.current.scrollIntoView({ block: "start", behavior: "smooth" }); }, [view]);
  const [open, setOpen] = useState(null);                       // [position_id, "move" | "close" | "target"]
  const [dropped, setDropped] = useState(null);                 // a level dragged on the chart, waiting for its confirm
  const [sel, setSel] = useState(null);                         // the position picked on the chart or in the list
  const [note, setNote] = useState("");
  useEffect(() => { setNote(""); setOpen(null); setDropped(null); setSel(null); }, [ctx, which]);
  useEffect(() => { setOptim({}); setGone({}); }, [which]);     // another account: nothing of this one is waiting
  const value = heldNow.reduce((a, h) => a + (h.value || 0), 0), inv = heldNow.reduce((a, h) => a + (h.invested || 0), 0);
  const units = heldNow.reduce((a, h) => a + (h.units || 0), 0);
  const avg = units ? heldNow.reduce((a, h) => a + (h.entry || 0) * (h.units || 0), 0) / units : null;
  const stops = holding.map((h) => h.stop).filter(Boolean);
  const long = holding.every((h) => h.direction !== "short");
  const stop = stops.length ? (long ? Math.max(...stops) : Math.min(...stops)) : null;
  // per position: a position with no safety exit counts at its full value (as the server counts it)
  const risk = heldNow.reduce((a, h) => a + (h.stop ? Math.max(0, (h.direction === "short" ? h.stop - (h.current || ctx.price) : (h.current || ctx.price) - h.stop) * (h.units || 0)) : (h.value || 0)), 0);
  const firstRisk = heldNow.length && heldNow.every((h) => h.stop && h.entry) ? heldNow.reduce((a, h) => a + Math.abs(h.entry - h.stop) * (h.units || 0), 0) : null;
  const pnl = heldNow.reduce((a, h) => a + (h.pnl ?? ((h.value || 0) - (h.invested || 0))), 0);
  const inR = firstRisk ? pnl / firstRisk : null;
  const missing = holding.filter((h) => !h.stop).length;
  const p = { rows: [], avg, stop: missing ? null : stop, realStop: missing ? null : stop, tp1: null };
  const first = holding.map((h) => h.opened_at).filter(Boolean).sort()[0];
  const demoRows = holding.some((h) => h.platform === "etoro_demo");
  // eToro applies a change some seconds after accepting it (Angus, 23 Dec 2026: a take profit showed only on a later
  // read), so the positions are read again until nothing is waiting (at most four times); leaving the page stops it
  const waitingRef = useRef(0), timers = useRef([]);
  waitingRef.current = Object.keys(live).length + Object.keys(gone).length;
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const done = (text, change) => {
    setOpen(null); setNote(text);
    if (change && change.orders) setGone((g) => ({ ...g, ...Object.fromEntries(change.orders.map((id) => [id, Date.now()])) }));
    if (change && change.positions) setOptim((o) => { const out = { ...o };
      Object.entries(change.positions).forEach(([id, c]) => { const h = heldNow.find((x) => String(x.position_id) === String(id));
        if (h) out[id] = { ...(o[id] || {}), ...c, at: Date.now(), was: { units: h.units } }; });
      return out; });
    timers.current.forEach(clearTimeout);
    timers.current = [3000, 10000, 25000, 45000].map((ms, i) => setTimeout(() => { if (i === 0 || waitingRef.current > 0) onReload(); }, ms));
  };
  // each new read: what eToro now shows is done; what it still doesn't show after 40 seconds is dropped, with a note.
  // Worked out from the current values first, then set (code review: notes built inside a state updater were lost)
  const optimRef = useRef(optim), goneRef = useRef(gone);
  optimRef.current = optim; goneRef.current = gone;
  useEffect(() => {
    const late = [], keepO = {}, keepG = {};
    Object.entries(optimRef.current).forEach(([id, c]) => { const h = findHeld(id);
      if (applied(c, h)) return;
      if (Date.now() - c.at <= 40000) { keepO[id] = c; return; }
      const at = h ? priceText(h.entry) : "";
      if (c.close) late.push(T("Not closed: eToro still has the position opened at {entry}. Close it again.", { entry: at }));
      else if (c.stop !== undefined) late.push(h && h.stop ? T("Safety exit not moved on the position opened at {entry}: eToro still has it at {price}. Set it again.", { entry: at, price: priceText(h.stop) })
        : T("Safety exit not set on the position opened at {entry}: eToro still has none. Set it again.", { entry: at }));
      else late.push(h && h.target ? T("Take profit not changed on the position opened at {entry}: eToro still has {price}. Set it again.", { entry: at, price: priceText(h.target) })
        : T("Take profit not set on the position opened at {entry}: eToro still has none. Set it again.", { entry: at })); });
    Object.entries(goneRef.current).forEach(([id, at]) => { if (!waitingNow.some((x) => String(x.order_id) === String(id))) return;
      if (Date.now() - at <= 40000) keepG[id] = at; else late.push(T("eToro still lists an order you cancelled: it shows again. Cancel it again.")); });
    // a change made after this read began stays (its time is newer than the read)
    setOptim((o) => ({ ...Object.fromEntries(Object.entries(o).filter(([id, c]) => !optimRef.current[id] || c !== optimRef.current[id])), ...keepO }));
    setGone((g) => ({ ...Object.fromEntries(Object.entries(g).filter(([id, at]) => goneRef.current[id] !== at)), ...keepG }));
    if (late.length) setNote([...new Set(late)].join(" "));
  }, [ctx]);
  const bare = tradeMode() === "bareboat";             // Bareboat: the same actions, no reminders or advice
  return (
    <div className="page"><div className="tk-wrap one"><div className="tk">
      {head(first ? T("open since {when}", { when: new Date(first).getFullYear() === new Date().getFullYear() ? moment(first) : dayOf(first) }) : T("orders waiting to fill"))}
      {which && <Seg value={which} label={T("Account")} onPick={onWhich} options={[["real", T("Real accounts")], ["demo", T("eToro demo")]]} />}
      <HeldChart ctx={ctx} holding={holding} locked={!!dropped} onDrop={demoRows ? (k, v, parts) => setDropped({ k, v, parts }) : null} sel={sel}
        onSel={(k) => { if (dropped) return; setSel(sel === k ? null : k); const row = document.getElementById(`tkpos-${k.replace(/[^A-Za-z0-9_-]/g, "_")}`); if (row) row.scrollIntoView({ block: "center", behavior: "smooth" }); }} />
      {dropped && <DropConfirm key={dropped.k + ":" + dropped.v + ":" + dropped.parts.map((h) => h.position_id).join(",")} what={dropped} parts={dropped.parts} assetKey={assetKey} onDone={(t, c) => { setDropped(null); done(t, c); }} onCancel={(any) => { setDropped(null); if (any) onReload(); }} />}
      {holding.length > 0 && <div className="figs">
        <div className="fig"><span className="m">{T("Holding")}</span><span className="v">{usd(value)}</span></div>
        <div className="fig"><span className="m">{T("Profit or loss")}</span><span className={"v " + (value - inv >= 0 ? "good" : "bad")}>{inv ? `${value - inv >= 0 ? "+" : ""}${((value / inv - 1) * 100).toFixed(1)}%` : "—"}</span></div>
        <div className="fig"><span className="m">{T("In R")}</span><span className="v">{inR != null ? `${inR >= 0 ? "+" : ""}${inR.toFixed(2)}R` : "—"}</span></div>
        <div className="fig"><span className="m">{T("At risk now")}</span><span className={"v " + (missing ? "bad" : "")}>{usd(risk)}</span>{missing > 0 && <span className="m bad">{T("No safety exit on {n} of {all}: counted at full value", { n: missing, all: holding.length })}</span>}</div>
      </div>}
      {note && <p className="note">{note}</p>}
      {!bare && trailTo > 0 && trailParts.length > 0 && <TrailAll level={trailTo} parts={trailParts} ctx={ctx} assetKey={assetKey} onDone={done} />}
      {demoRows && <p className="reason">{T("eToro demo, read live {when}.", { when: moment((ctx.demo || {}).read_at || new Date().toISOString()) })}</p>}
      {holding.length > 0 && <div className="tk-sec">
        <h3><Icon n="layers" size={16} /> {T("Your positions")} <button type="button" className="ghost icon tk-refresh" onClick={onReload} title={T("Refresh")} aria-label={T("Refresh")}><Icon n="refresh-cw" size={15} /></button></h3>
        <div className="latscroll"><table className="lattbl cards">
          <thead><tr><th>{T("Position")}</th><th className="r">{T("Opened")}</th><th className="r">{T("Entry")}</th><th className="r">{T("Value")}</th><th className="r">{T("Safety exit")}</th><th className="r">{T("Take profit")}</th><th>{T("Platform")}</th></tr></thead>
          {/* newest first (Angus, 23 Dec 2026); the chart keeps every position */}
          <tbody>{[...holding].sort((a, b) => String(b.opened_at || "").localeCompare(String(a.opened_at || ""))).map((h) => {
            const live = h.platform === "etoro_demo";
            const id = h.position_id, on = open && open[0] === id ? open[1] : null;
            const why = T("MarketNavi can't change real {pf} positions yet. Change this one in {pf} for now.", { pf: PF_NAME()[h.platform] || h.platform });
            return <React.Fragment key={h.platform + id}><tr id={`tkpos-${`${h.platform}:${id}`.replace(/[^A-Za-z0-9_-]/g, "_")}`} className={"tkposrow" + (sel === `${h.platform}:${id}` ? " sel" : "")}
              onClick={(e) => { if (!dropped && !e.target.closest("button, a, input")) setSel(sel === `${h.platform}:${id}` ? null : `${h.platform}:${id}`); }}><td><div className="tk-poshead"><span>{h.direction === "short" ? T("Short") : T("Long")}{h.leverage > 1 ? ` · ${h.leverage}×` : ""}
                {h.waiting && <button type="button" className="tk-wait" title={T("eToro has accepted the change and applies it in a moment; this row shows it already.")} onClick={() => setNote(T("eToro has accepted the change and applies it in a moment; this row shows it already."))}><span className="spin" aria-hidden="true" /><span className="tk-sr">{T("eToro applying")}</span></button>}</span>
              <button type="button" className={"tk-ib" + (live ? "" : " off") + (on === "close" ? " on" : "")} aria-disabled={live ? undefined : "true"} data-wait={h.waiting ? "1" : undefined}
                title={h.waiting ? T("eToro is still applying your last change: wait a few seconds") : live ? T("Close this position, all or part") : why} aria-label={T("Close this position, all or part")}
                onClick={() => h.waiting ? setNote(T("eToro is still applying your last change: wait a few seconds")) : setOpen(live ? (on === "close" ? null : [id, "close"]) : (on === "real" ? null : [id, "real"]))}><Icon n="octagon-x" size={18} /></button></div></td>
              <td className="r" data-l={T("Opened")}><div className="tk-stopcell"><span title={h.opened_at ? whenText(h.opened_at) : undefined}>{h.opened_at ? dayOf(h.opened_at) : "—"}</span><span className="tk-ibsp" /></div></td>
              <td className="r" data-l={T("Entry")}><div className="tk-stopcell">{priceText(h.entry)}<span className="tk-ibsp" /></div></td>
              <td className="r" data-l={T("Value")}><div className="tk-stopcell">{usd(h.value)}<span className="tk-ibsp" /></div></td>
              <td className="r" data-l={T("Safety exit")}><div className="tk-stopcell">{h.stop ? priceText(h.stop) : <span className="bad b">{T("No safety exit")}</span>}
                <button type="button" className={"tk-ib" + (live ? "" : " off") + (on === "move" ? " on" : "")} aria-disabled={live ? undefined : "true"} data-wait={h.waiting ? "1" : undefined}
                  title={h.waiting ? T("eToro is still applying your last change: wait a few seconds") : !live ? why : h.stop ? T("Move the safety exit closer") : T("Set a safety exit")} aria-label={h.stop ? T("Move the safety exit closer") : T("Set a safety exit")}
                  onClick={() => h.waiting ? setNote(T("eToro is still applying your last change: wait a few seconds")) : setOpen(live ? (on === "move" ? null : [id, "move"]) : (on === "real" ? null : [id, "real"]))}><Icon n="shield" size={18} /></button></div></td>
              <td className="r" data-l={T("Take profit")}><div className="tk-stopcell">{h.target ? priceText(h.target) : <span className="m">—</span>}
                <button type="button" className={"tk-ib" + (live ? "" : " off") + (on === "target" ? " on" : "")} aria-disabled={live ? undefined : "true"} data-wait={h.waiting ? "1" : undefined}
                  title={h.waiting ? T("eToro is still applying your last change: wait a few seconds") : !live ? why : h.target ? T("Change the take profit") : T("Set a take profit")} aria-label={h.target ? T("Change the take profit") : T("Set a take profit")}
                  onClick={() => h.waiting ? setNote(T("eToro is still applying your last change: wait a few seconds")) : setOpen(live ? (on === "target" ? null : [id, "target"]) : (on === "real" ? null : [id, "real"]))}><Icon n="target" size={18} /></button></div></td>
              <td className="r" data-l={T("Platform")}><div className="tk-stopcell">{PF_NAME()[h.platform] || h.platform}<span className="tk-ibsp" /></div></td></tr>
              {on === "real" && <tr className="tk-act"><td colSpan={7}><p className="tk-dragwhy bad" role="status">✕ {why}</p></td></tr>}
              {on && on !== "real" && <tr className="tk-act"><td colSpan={7}>{on === "move" ? <MoveExit h={h} ctx={ctx} assetKey={assetKey} onDone={done} onCancel={() => setOpen(null)} />
                : on === "target" ? <SetTarget h={h} ctx={ctx} assetKey={assetKey} onDone={done} onCancel={() => setOpen(null)} />
                : <ClosePos h={h} ctx={ctx} onDone={done} onCancel={() => setOpen(null)} />}</td></tr>}</React.Fragment>;
          })}</tbody>
        </table></div>
        <p className="reason">{T("MarketNavi only moves a safety exit closer. To take more risk, open a new trade.")}
          {" "}{demoRows ? T("Positions on the eToro demo can be changed and closed here; changing real accounts comes next.") : T("Changing orders on real accounts comes next.")}</p>
        {(ctx.account || {}).at && holding.some((h) => h.platform !== "etoro_demo") && <p className="reason">{T("Real positions show as at the last sync, {when}.", { when: moment(ctx.account.at) })}</p>}
      </div>}
      {pending.length > 0 && <div className="tk-sec" ref={pendRef}>
        <h3><Icon n="hourglass" size={16} /> {T("Orders waiting to fill")} <span className="m">{T("eToro demo")}</span>
          {pendingSteps(pending, plans).length > 1 && <CancelAll steps={pendingSteps(pending, plans)} onDone={done} />}</h3>
        <ul className="tk-pend">{pendingSteps(pending, plans).map((st, i, all) => <PendingStep key={st.parts.map((o) => o.order_id).join("-")} st={st} n={i + 1} of={all.length} onDone={done} />)}</ul>
        {!bare && plans.filter((pl) => pending.some((o) => (pl.order_ids || []).includes(String(o.order_id)))).map((pl) => <Snooze key={pl.id} plan={pl} onDone={done} />)}
        {!bare && <p className="reason">{T("Nothing cancels by itself yet: cancel an order here once the plan no longer holds. Once take profit 1 is reached, cancel the orders still waiting: they belong to this plan.")}</p>}
      </div>}
      <div className="tk-go tk-static"><button type="button" className="primary" onClick={onNew}><Icon n="plus" size={16} /> {bare ? T("New trade in it") : T("Plan a new trade in it")}</button></div>
    </div></div></div>
  );
}

// 🎫 From a trailing alert: move the safety exit of every part of the plan to one level (each part is checked on
// the server: only ever closer, never past the price).
function TrailAll({ level, parts, ctx, assetKey, onDone }) {
  const [busy, setBusy] = useState(false), [res, setRes] = useState({});   // position id → true (moved) or the reason
  const going = useRef(false);
  const short = parts.length && parts[0].direction === "short";
  const todo = parts.filter((h) => res[h.position_id] !== true && (short ? !h.stop || h.stop > level : !h.stop || h.stop < level));
  const go = async () => {
    if (going.current) return;                                   // a fast double tap starts it once
    going.current = true; setBusy(true);
    const out = { ...res };
    for (const h of todo) {
      try { await call(`/trade/demo/move/${h.position_id}`, { method: "POST", body: { key: assetKey, stop: level } }); out[h.position_id] = true; }
      catch (e) { out[h.position_id] = why(e); }
    }
    setRes(out); setBusy(false); going.current = false;
    const moved = Object.values(out).filter((x) => x === true).length;
    if (Object.values(out).every((x) => x === true)) onDone(T("Safety exit moved to {price} on {n} part(s). eToro applies it in a moment.", { price: priceText(level), n: moved }),
      { positions: Object.fromEntries(Object.entries(out).filter(([, x]) => x === true).map(([id]) => [id, { stop: tick(level) }])) });
  };
  const failed = Object.values(res).find((x) => x !== true);
  if (!todo.length) return <p className="note">{T("Every part's safety exit is already at {price} or closer.", { price: priceText(level) })}</p>;
  if (ctx.price > 0 && (short ? level <= ctx.price : level >= ctx.price)) return <p className="note bad">{T("The price ({now}) is already past {price}: close the position rather than move the safety exit.", { now: priceText(ctx.price), price: priceText(level) })}</p>;
  return <div className="tk-sec tk-trail">
    <h3><Icon n="trending-up" size={16} /> {T("Trail the safety exit")}</h3>
    <p>{T("Move the safety exit to {price} on {n} part(s) of this position.", { price: priceText(level), n: todo.length })}
      {" "}<span className="m">{T("Now {price}", { price: priceText(ctx.price) })}</span></p>
    {failed && <p className="reason bad">{failed}</p>}
    <div className="tk-go"><button type="button" className="primary" disabled={busy} onClick={go}>{busy ? T("Moving…") : T("Move all parts")}</button></div>
  </div>;
}

// 🎫 Leave a plan's waiting orders in place and be reminded later (Angus, 21 Dec 2026). A safety exit hit or take
// profit 1 is still told straight away.
function Snooze({ plan, onDone }) {
  const [busy, setBusy] = useState(false), [err, setErr] = useState(""), [done, setDone] = useState(false);
  const opts = plan.style === "long" ? [[7, T("1 week")], [14, T("2 weeks")]] : [[1, T("1 day")], [3, T("3 days")]];
  const until = plan.snooze_until && Date.parse(plan.snooze_until) > Date.now() ? plan.snooze_until : null;
  const go = async (days) => {
    setBusy(true); setErr("");
    try { await call("/trade/demo/snooze", { method: "POST", body: { plan_id: plan.id, days } }); setDone(true); onDone(T("Cleanup reminders for this plan snoozed.")); }
    catch (e) { setErr(why(e)); }
    setBusy(false);
  };
  return <div className="tk-actbox tk-snooze">
    <b>{plan.side === "short" ? T("Short") : T("Long")} · {plan.style === "long" ? T("Long-term") : T("Swing")} · {T("sent {when}", { when: moment(plan.created_at) })}</b>
    <span className="m">{until ? T("Cleanup reminders snoozed until {when}.", { when: moment(until) }) : T("Leave them, and remind me again in:")}</span>
    {opts.map(([d, l]) => <button key={d} type="button" className="ghost" disabled={busy || done} onClick={() => go(d)}><Icon n="alarm-clock" size={15} /> {l}</button>)}
    {err && <p className="reason bad">{err}</p>}
  </div>;
}

// Move a demo position's safety exit closer (never further away): eToro's own position edit
function MoveExit({ h, ctx, assetKey, onDone, onCancel }) {
  const now = h.current || ctx.price, short = h.direction === "short";
  const minPct = ctx.kind === "crypto" ? (((ctx.platforms || []).find((x) => x.code === "etoro_demo") || {}).min_stop_pct || 0) : 0;
  const [v, setV] = useState(h.stop || null), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const tv = tick(v);                                                       // checked as it will be sent
  const closer = tv > 0 && (short ? (!h.stop || tv < h.stop) && tv > now * (1 + TP_GAP) : (!h.stop || tv > h.stop) && tv < now * (1 - TP_GAP));   // 0.2% from today's price, as on the chart
  const roomy = !minPct || Math.abs(v / now - 1) * 100 >= minPct;           // eToro keeps crypto safety exits 10% away
  const going = useRef(false);                                              // one send per tap, however fast the taps
  const save = async () => {
    if (going.current) return;
    if (!closer) { setErr(short ? T("Pick a price below the current safety exit and at least 0.2% above today's price.") : T("Pick a price above the current safety exit and at least 0.2% below today's price.")); return; }
    if (!roomy) { setErr(T("eToro keeps crypto safety exits at least {pct}% from the price, so this one would be refused.", { pct: minPct })); return; }
    going.current = true; setBusy(true); setErr("");
    try { await call(`/trade/demo/move/${h.position_id}`, { method: "POST", body: { key: assetKey, stop: tick(v) } }); onDone(T("Safety exit moved to {price}. eToro applies it in a moment.", { price: priceText(tick(v)) }), { positions: { [h.position_id]: { stop: tick(v) } } }); }
    catch (e) { setErr(why(e)); }
    setBusy(false); going.current = false;
  };
  return <div className="tk-actbox"><label className="m">{T("New safety exit")} <PriceBox near={ctx.price} value={v} label={T("New safety exit")} onChange={setV} /></label>
    <span className="m">{T("Today {price}", { price: priceText(now) })}{minPct ? ` · ${T("at least {pct}% away", { pct: minPct })}` : ""}</span>
    <div className="tk-go"><button type="button" className="primary" disabled={busy || !(v > 0)} onClick={save}>{T("Move it")}</button><button type="button" className="ghost" onClick={onCancel}>{T("Cancel")}</button></div>
    {err && <p className="reason bad">{err}</p>}</div>;
}

// Set, change or remove a demo position's take profit (on the profit side of today's price)
function SetTarget({ h, ctx, assetKey, onDone, onCancel }) {
  const now = h.current || ctx.price, short = h.direction === "short";
  const [v, setV] = useState(h.target || null), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const tv = tick(v);                                                       // checked as it will be sent (the server is strict)
  const ok = tv > 0 && (short ? tv < now * (1 - TP_GAP) : tv > now * (1 + TP_GAP));
  const same = h.target > 0 && tick(v) === tick(h.target);
  const going = useRef(false);                                              // one send per tap, however fast the taps
  const send = async (target) => {
    if (going.current) return;
    if (target != null && !ok) { setErr(short ? T("A take profit must sit at least 0.2% below today's price.") : T("A take profit must sit at least 0.2% above today's price.")); return; }
    going.current = true; setBusy(true); setErr("");
    try { await call(`/trade/demo/target/${h.position_id}`, { method: "POST", body: { key: assetKey, target: target == null ? null : tick(target) } });
      onDone(target == null ? T("Take profit removed. eToro applies it in a moment.") : T("Take profit set at {price}. eToro applies it in a moment.", { price: priceText(tick(target)) }),
        { positions: { [h.position_id]: { target: target == null ? 0 : tick(target) } } }); }
    catch (e) { setErr(why(e)); }
    setBusy(false); going.current = false;
  };
  return <div className="tk-actbox"><label className="m">{T("Take profit")} <PriceBox near={ctx.price} value={v} label={T("Take profit")} onChange={setV} /></label>
    <span className="m">{T("Today {price}", { price: priceText(now) })}</span>
    <div className="tk-go"><button type="button" className="primary" disabled={busy || !(v > 0) || same} onClick={() => send(v)}>{h.target ? T("Change it") : T("Set it")}</button>
      <button type="button" className="ghost" onClick={onCancel}>{T("Cancel")}</button>
      {h.target > 0 && <button type="button" className="ghost" disabled={busy} onClick={() => send(null)}>{T("Remove it")}</button>}</div>
    {err && <p className="reason bad">{err}</p>}</div>;
}

// A safety exit or take profit dragged on the chart: nothing is sent until this is confirmed; each demo part is
// changed on its own (and checked on the server: an exit only ever closer).
function DropConfirm({ what, parts, assetKey, onDone, onCancel }) {
  const [busy, setBusy] = useState(false), [res, setRes] = useState({});
  const going = useRef(false);
  const stop = what.k === "stop";
  const todo = parts.filter((h) => res[h.position_id] !== true);
  const go = async () => {
    if (going.current) return;
    going.current = true; setBusy(true);
    const out = { ...res };
    for (const h of todo) {
      try {
        await call(stop ? `/trade/demo/move/${h.position_id}` : `/trade/demo/target/${h.position_id}`, { method: "POST", body: stop ? { key: assetKey, stop: what.v } : { key: assetKey, target: what.v } });
        out[h.position_id] = true;
      } catch (e) { out[h.position_id] = why(e); }
    }
    setRes(out); setBusy(false); going.current = false;
    const n = Object.values(out).filter((x) => x === true).length;
    if (Object.values(out).every((x) => x === true)) onDone(stop ? T("Safety exit moved to {price} on {n} part(s). eToro applies it in a moment.", { price: priceText(what.v), n })
      : T("Take profit set at {price} on {n} part(s). eToro applies it in a moment.", { price: priceText(what.v), n }),
      { positions: Object.fromEntries(Object.entries(out).filter(([, x]) => x === true).map(([id]) => [id, stop ? { stop: what.v } : { target: what.v }])) });
  };
  const failed = Object.values(res).find((x) => x !== true), some = parts.length - todo.length;
  return <div className="tk-actbox tk-drop">
    <p>{parts.length === 1 ? (stop ? T("Move the safety exit to {price} on the position opened at {entry} on the eToro demo?", { price: priceText(what.v), entry: priceText(parts[0].entry) })
        : T("Set the take profit at {price} on the position opened at {entry} on the eToro demo?", { price: priceText(what.v), entry: priceText(parts[0].entry) }))
      : stop ? T("Move the safety exit to {price} on {n} part(s) of this position on the eToro demo?", { price: priceText(what.v), n: parts.length })
      : T("Set the take profit at {price} on {n} part(s) of this position on the eToro demo?", { price: priceText(what.v), n: parts.length })}</p>
    {failed && <p className="reason bad">{some > 0 && T("{n} of {all} done.", { n: some, all: parts.length }) + " "}{(todo.some((h) => h.direction === "short") ? T("Not changed: sold at {list}.", { list: todo.map((h) => priceText(h.entry)).join(", ") }) : T("Not changed: bought at {list}.", { list: todo.map((h) => priceText(h.entry)).join(", ") })) + " "}{failed === why("") ? (some > 0 ? T("eToro didn't accept the rest.") : T("eToro didn't accept the change.")) : failed}</p>}
    <div className="tk-go tk-static"><button type="button" className="primary" disabled={busy || !todo.length} onClick={go}>{busy ? T("Sending…") : failed ? (some > 0 ? T("Try the rest again") : T("Try again")) : stop ? T("Move it") : T("Set it")}</button>
      <button type="button" className="ghost" disabled={busy} onClick={() => onCancel(some > 0)}>{T("Cancel")}</button></div></div>;
}

// Close all or part of a demo position, after a confirm (a close can't be undone)
function ClosePos({ h, ctx, onDone, onCancel }) {
  const [how, setHow] = useState("all"), [pctTxt, setPctTxt] = useState("33"), [sure, setSure] = useState(false), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const rid = useRef(uuid());
  const pct = Math.max(1, Math.min(99, Number(pctTxt) || 0));
  const units = how === "all" ? null : Math.round((h.units || 0) * pct / 100 * 1e6) / 1e6;
  const go = async () => {
    setBusy(true); setErr("");
    try { await call(`/demo/close/${h.position_id}`, { method: "POST", body: { instrumentId: Number(h.instrument_id), units, symbol: ctx.symbol, requestId: rid.current } }); onDone(how === "all" ? T("Closing the whole position. eToro applies it in a moment.") : T("Closing {pct}% of the position. eToro applies it in a moment.", { pct }),
      { positions: { [h.position_id]: { close: how === "all" ? "all" : units } } }); }
    catch (e) { setErr(why(e)); }
    setBusy(false);
  };
  return <div className="tk-actbox">
    <Seg value={how} label={T("Close")} onPick={(k) => { setHow(k); setSure(false); rid.current = uuid(); }} options={[["all", T("All")], ["part", T("Part")]]} />
    {how === "part" && <label className="m">{T("Share to close")} <input type="text" inputMode="numeric" value={pctTxt} onChange={(e) => { setPctTxt(e.target.value.replace(/[^0-9]/g, "").slice(0, 2)); setSure(false); rid.current = uuid(); }} /> %</label>}
    {sure ? <p className="reason">{how === "all" ? T("Close the whole position at the market price? This can't be undone.") : T("Close {pct}% of the position ({units} units) at the market price? This can't be undone.", { pct, units })}</p> : null}
    <div className="tk-go">{sure ? <button type="button" className="primary" disabled={busy} onClick={go}>{busy ? T("Closing…") : T("Yes, close it")}</button>
      : <button type="button" className="primary" disabled={how === "part" && !Number(pctTxt)} onClick={() => setSure(true)}>{T("Review the close")}</button>}
      <button type="button" className="ghost" onClick={onCancel} disabled={busy}>{T("Cancel")}</button></div>
    {err && <p className="reason bad">{err}</p>}</div>;
}

// 🪜 The waiting orders as the ladder's steps (Angus, 23 Dec 2026: six orders for a 3-step ladder were confusing).
// eToro can't sell part of a position at a price, so each step went as two orders at the same price and safety exit:
// a third with take profit 1 and two thirds without. They're shown, and cancelled, as one step; nearest the price first.
// Two orders pair only when they belong to the same sent plan, sit at the same price and safety exit, one has the take
// profit and the other none, and their amounts are about 1 : 2; anything else shows on its own (code review).
export function pendingSteps(orders, plans = []) {
  const planOf = (o) => (plans.find((pl) => (pl.order_ids || []).map(String).includes(String(o.order_id))) || {}).id;
  const ratioOk = (a, b) => { const [third, rest] = a.target ? [a, b] : [b, a];
    return Math.abs((rest.amount || 0) - 2 * (third.amount || 0)) <= 0.05 + 0.01 * (rest.amount || 0); };
  const steps = [];
  for (const o of orders) {
    const st = steps.find((x) => x.parts.length === 1 && x.side === o.side && x.price != null && x.price === o.price && x.stop === o.stop
      && planOf(x.parts[0]) != null && planOf(x.parts[0]) === planOf(o) && !x.parts[0].target !== !o.target && ratioOk(x.parts[0], o));
    if (st) st.parts.push(o); else steps.push({ side: o.side, price: o.price, stop: o.stop, parts: [o], auto: !!(plans.find((pl) => pl.id != null && pl.id === planOf(o)) || {}).auto });
  }
  steps.forEach((st) => { st.amount = st.parts.reduce((a, o) => a + (o.amount || 0), 0); st.parts.sort((a, b) => !!b.target - !!a.target); });
  return steps.sort((a, b) => (a.side === "short" ? (a.price || 0) - (b.price || 0) : (b.price || 0) - (a.price || 0)));
}

// Cancel every waiting order at once, after a confirm (Angus, 23 Dec 2026). Counted as the steps the list shows,
// not eToro's parts (QA: "4 orders" for 2 steps on screen)
function CancelAll({ steps, onDone }) {
  const orders = steps.flatMap((st) => st.parts);
  const [sure, setSure] = useState(false), [busy, setBusy] = useState(false);
  const going = useRef(false);
  const go = async () => {
    if (going.current) return;
    going.current = true; setBusy(true);
    const ok = [];
    for (const o of orders) { try { await call(`/demo/order/${o.order_id}`, { method: "DELETE" }); ok.push(o.order_id); } catch (e) { /* counted below */ } }
    setBusy(false); going.current = false; setSure(false);
    const whole = steps.filter((st) => st.parts.every((o) => ok.includes(o.order_id))).length;
    onDone(whole === steps.length ? T("All {n} waiting orders cancelled.", { n: steps.length })
      : T("{n} of {all} waiting orders cancelled; the rest may have just filled (check Your positions) or eToro didn't answer.", { n: whole, all: steps.length }), { orders: ok });
  };
  // the confirm takes the button's place at the same height, so nothing below moves (UI review)
  return sure ? <span className="tk-cancelall sure">
      <button type="button" className="danger-btn" disabled={busy} onClick={go} title={T("Cancel all {n} waiting orders?", { n: steps.length })}>{busy ? T("Cancelling…") : T("Yes, cancel {n}", { n: steps.length })}</button>
      <button type="button" className="ghost icon" disabled={busy} onClick={() => setSure(false)} title={T("Keep them")} aria-label={T("Keep them")}><Icon n="x" size={18} /></button></span>
    : <button type="button" className="ghost bordered tk-cancelall" onClick={() => setSure(true)} title={T("Cancel every order waiting to fill on this asset (you confirm first)")}>{T("Cancel all")}</button>;
}

function PendingStep({ st, n, of, onDone }) {
  const [sure, setSure] = useState(false), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const going = useRef(false);
  const go = async () => {
    if (going.current) return;
    going.current = true; setBusy(true); setErr("");
    const left = [];
    for (const o of st.parts) {
      try { await call(`/demo/order/${o.order_id}`, { method: "DELETE" }); } catch (e) { left.push(o); setErr(why(e)); }
    }
    setBusy(false); going.current = false;
    const cancelled = { orders: st.parts.filter((o) => !left.includes(o)).map((o) => o.order_id) };
    if (!left.length) onDone(of > 1 ? T("Step {n} cancelled.", { n }) : T("Order cancelled."), cancelled);
    else if (left.length < st.parts.length) onDone(left[0].target ? T("Only part of step {n} was cancelled: the third with take profit 1 is still waiting, or it has just filled (check Your positions).", { n })
      : T("Only part of step {n} was cancelled: the two thirds without take profit 1 are still waiting, or have just filled (check Your positions).", { n }), cancelled);
    else onDone(T("Step {n} wasn't cancelled: it may have just filled (check Your positions), or eToro didn't answer. The list is read again.", { n }));
  };
  const tp = st.parts.find((o) => o.target), rest = st.parts.find((o) => !o.target);
  const verb = st.side === "short" ? T("Sell short") : T("Buy");
  return <li className="tk-step"><div>
    <b>{of > 1 ? `${T("Step {n}", { n })}: ` : ""}{verb} {usd(st.amount)}{st.price ? ` ${T("at {price}", { price: priceText(st.price) })}` : ""}</b>
    {st.stop ? <span className="m"> · {T("safety exit {price}", { price: priceText(st.stop) })}</span> : null}
    {tp && rest ? <ul className="tk-parts">
        <li><span className="tk-frac">⅓</span> {usd(tp.amount)} {T("closes by itself at take profit 1 ({price})", { price: priceText(tp.target) })}</li>
        <li><span className="tk-frac">⅔</span> {usd(rest.amount)} {autoTrail() && st.auto ? T("stays open and trails") : T("stays open for you to trail")}</li></ul>
      : tp ? <span className="m"> · {T("take profit 1 {price}", { price: priceText(tp.target) })}</span> : null}</div>
    {sure ? <span className="tk-go"><button type="button" className="primary" disabled={busy} onClick={go}>{st.parts.length > 1 ? T("Yes, cancel both parts") : T("Yes, cancel it")}</button><button type="button" className="ghost" disabled={busy} onClick={() => setSure(false)}>{T("Keep it")}</button></span>
      : <button type="button" className="rowact" onClick={() => setSure(true)} title={st.parts.length > 1 ? T("Cancel this step (both its parts)") : T("Cancel this order")}>{of > 1 ? T("Cancel step") : T("Cancel")}</button>}
    {err && <span className="reason bad">{err}</span>}</li>;
}
