// The ideas half and the money flow: the ticket's own ladder chart and sums, as in the 27 Dec drawing (../george_page)
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon from "../src/components/Icon.jsx";
import { plan as makePlan } from "../src/lib/ticket.js";
import { TicketChart } from "../src/pages/trade/TradeTicket.jsx";
import { IDEAS, TOTAL, RISK0 } from "./data.js";
export const $ = (n) => (n < 0 ? "−$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
export const STY = { swing: ["Swing", "var(--t-blue)"], long: ["Long-term", "var(--t-teal)"], cash: ["Cash", "var(--t-slate)"] };
const LAD = {"styles": {"consolidating": {"first": 0.15, "deepest": 0.6, "weights": "equal"}, "trending": {"first": 0.3, "deepest": 0.9, "weights": "rising"}}, "sb": 0.4, "fib": {"2": [0.618, 0.786], "3": [0.5, 0.618, 0.786], "4": [0.5, 0.618, 0.65, 0.786], "5": [0.382, 0.5, 0.618, 0.65, 0.786], "6": [0.236, 0.382, 0.5, 0.618, 0.65, 0.786]}, "fsb": 0.2};      // the app's own ladder settings
export const ctxOf = (x) => {
  let r = x.seed * 9301 + 49297; const rnd = () => { r = (r * 9301 + 49297) % 233280; return r / 233280 - 0.5; };
  const n = 90, w = [0]; for (let i = 1; i < n; i++) w.push(w[i - 1] + rnd() * 1.7); const c = w.map((v, i) => x.px * (1 + x.trend * (i / (n - 1) - 1) + x.day * (x.kind === "crypto" ? 0.45 : 0.8) * (v - w[n - 1] * (i / (n - 1))))); const top = Math.max(...c.slice(0, -1)), cut = x.own ? 0 : Math.max(0, top - x.px * 0.985); for (let i = 0; i < n - 1; i++) c[i] -= cut; c[n - 1] = x.px;      // a fresh breakout: today is the high
  const d0 = Date.UTC(2027, 0, 4), day = []; for (let d = d0; day.length < n; d -= 864e5) { const wd = new Date(d).getUTCDay(); if (x.kind === "crypto" || (wd && wd < 6)) day.unshift(new Date(d).toISOString().slice(0, 10)); }
  const last = c.slice(-45), lo = Math.min(...last), hi = Math.max(...last), code = x.at.toLowerCase();
  return { ok: true, kind: x.kind, name: x.name, price: x.px, atr: x.px * x.day, atr_week: x.px * x.week, regime: "trending_up", styles: LAD.styles, stop_beyond: LAD.sb, fib_sets: LAD.fib, fib_stop_beyond: LAD.fsb,
    swings: { long: { low: lo, high: hi }, short: { low: lo, high: hi } }, exit_swings: {}, chart: { c, t: day }, events: [], risk_levels: { cautious: 0.5, balanced: 1, bold: 2 }, limits: { total_risk: 5, cluster_risk: 3, position_value: 20 - ((x.held || 0) / TOTAL) * 100 },
    account: { capital: TOTAL, risk_usd: { total: RISK0, crypto: 640 } }, platforms: [{ code, name: x.at, connected: true, can_short: false, cash: 12000, min_stop_pct: 0, fee_pct: 0.1, fees_known: true }] };
};
export const CTX = Object.fromEntries(IDEAS.map((x) => [x.id, ctxOf(x)]));
export const START = Object.fromEntries(IDEAS.map((x) => [x.id, { side: "long", style: x.style, market: "trending", orders: 3, place: "moves", deepest: null, prices: [], stop: null, tp1: null, risk: "cautious", capital: null, platform: x.at.toLowerCase(), smaller: false }]));
export const planOf = (x, ch) => makePlan(CTX[x.id], ch);
export const pf = (v) => { if (v == null) return "–"; const d = v >= 1000 ? 0 : v >= 10 ? 2 : 3; return "$" + v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }); };
const Pick = ({ v, set, label, o }) => <div className="g-pick"><span className="m">{label}</span><div className="seg" role="radiogroup" aria-label={label}>{o.map(([k, n]) => <button key={k} type="button" role="radio" aria-checked={v === k} className={v === k ? "on" : ""} onClick={() => set(k)}>{n}</button>)}</div></div>;

export function Ladder({ x, ch, set, done, lite }) {
  const p = x.plan, box = useRef(null), pick = (k) => (v) => set({ ...ch, [k]: v, ...(k === "risk" ? {} : { prices: [], stop: null }) });
  useEffect(() => { const el = box.current, hold = (e) => { if (e.target.style && e.target.style.touchAction === "none") e.preventDefault(); }; el.addEventListener("touchstart", hold, { passive: false }); return () => el.removeEventListener("touchstart", hold); }, []);
  return <><div ref={box}><TicketChart ctx={CTX[x.id]} p={p} onMove={done ? undefined : (k, i, v) => set(k === "order" ? { ...ch, prices: Object.assign(p.rows.map((r) => r.price), { [i]: v }) } : { ...ch, [k]: v })} /></div>
    {!lite && <div className="g-picks" inert={done ? "" : undefined} style={done ? { opacity: .45 } : undefined}><Pick label="Place the orders" v={ch.place} set={pick("place")} o={[["moves", x.style === "long" ? "Weekly move" : "Daily move"], ["fib", "Fibonacci"], ["single", "One price"]]} />{ch.place !== "single" && <Pick label="Orders" v={ch.orders} set={pick("orders")} o={[[2, "2"], [3, "3"], [4, "4"], [5, "5"]]} />}<Pick label="Risk" v={ch.risk} set={pick("risk")} o={[["cautious", "0.5%"], ["balanced", "1%"], ["bold", "2%"]]} /></div>}
    <div className="g-figs p-figs"><div><span className="m">Total if all fill</span><b>{$(p.total)}</b></div><div><span className="m">Average price</span><b>{pf(p.avg)}</b></div><div><span className="m">If the safety exit is hit</span><b className="bad">{$(-p.loss)}</b></div><div><span className="m">Take profit</span><b>{x.style === "long" ? "None: the safety exit follows" : "A third at twice the risk"}</b></div></div></>;
}

// The money: cash and sales on the left, through each platform, into the ideas. Pale = planned, solid = done.
export function Flow({ src, dst, hot, setHot }) {
  const box = useRef(null), [W, setW] = useState(1100), [tip, setTip] = useState(null), key = [...src, ...dst].map((n) => n.id + n.done + Math.round(n.usd)).join();
  useLayoutEffect(() => { const ro = new ResizeObserver(() => box.current && setW(box.current.clientWidth)); ro.observe(box.current); setW(box.current.clientWidth); return () => ro.disconnect(); }, []);
  const light = (b) => { setTip(b ? b.tip : null); setHot(b ? b.key : null); };
  useEffect(() => { light(null); }, [key]);
  const wide = W > 700, P = [...new Set(src.map((n) => n.at))], H = wide ? 350 : 460, x0 = wide ? 190 : 98, x2 = W - (wide ? 200 : 104), xm = (x0 + x2) / 2, bw = 9, pw = wide ? 92 : 26, gap = wide ? 16 : 14, slot = 36, big = 16;
  const place = (l, k) => { let y = 8, pv = null; const o = l.map((n) => { if (pv && pv !== n.at) y += big; pv = n.at; const h = n.usd ? Math.max(4, n.usd * k) : 0, r = Math.max(h, slot), q = { ...n, y: y + (r - h) / 2, h }; y += r + gap; return q; }); return [o, y - gap + 8]; };
  let k = H / 9000; while (k > 0.001 && Math.max(place(src, k)[1], place(dst, k)[1]) > H) k *= 0.97;
  const S = place(src, k)[0], D = place(dst, k)[0], bands = [];
  const M = P.map((p) => { const s = S.filter((n) => n.at === p), h = s.reduce((a, n) => a + n.h, 0), c = (s[0].y + s[s.length - 1].y + s[s.length - 1].h) / 2; return { id: p, y: c - h / 2, h }; });
  const bd = (xa, ya, ha, xb, yb, hb) => { const m = (xa + xb) / 2; return `M${xa} ${ya} C${m} ${ya} ${m} ${yb} ${xb} ${yb} L${xb} ${yb + hb} C${m} ${yb + hb} ${m} ${ya + ha} ${xa} ${ya + ha}Z`; }, ln = (xa, ya, xb, yb) => { const m = (xa + xb) / 2; return `M${xa} ${ya} C${m} ${ya} ${m} ${yb} ${xb} ${yb}`; };
  for (const m of M) { let y = m.y; for (const n of S.filter((q) => q.at === m.id)) { bands.push({ key: n.id, side: "s", st: n.done ? "done" : n.style === "cash" ? "still" : "plan", d: bd(x0, n.y, n.h, xm - pw / 2, y, n.h), l: ln(x0, n.y + n.h / 2, xm - pw / 2, y + n.h / 2), c: STY[n.style][1], h: n.h, tip: `${n.name}: ${$(n.usd)}${n.style === "cash" ? "" : n.done ? ", done" : ", planned"}` }); y += n.h; }
    const ds = D.filter((q) => q.at === m.id), t = ds.reduce((a, n) => a + n.usd, 0) || 1; y = m.y; for (const n of ds) { const h = (n.usd / t) * m.h; bands.push({ key: n.id, side: "d", st: n.done ? "done" : n.style === "cash" ? "still" : "plan", d: bd(xm + pw / 2, y, h, x2, n.y, n.h), l: ln(xm + pw / 2, y + h / 2, x2, n.y + n.h / 2), c: STY[n.style][1], h: n.h, tip: n.style === "cash" ? `${$(n.usd)} stays as cash on ${m.id}` : `${$(n.usd)} from ${m.id} into ${n.name}${n.done ? ", orders sent" : ", planned"}` }); y += h; } }
  const lab = (n, x, end) => <text key={"t" + n.id} className={"g-lab" + (n.done ? " done" : "")} textAnchor={end ? "end" : "start"}><tspan x={x} y={n.y + n.h / 2 - 3}>{wide ? n.name : n.short || n.name}</tspan><tspan x={x} dy="16" className="v">{n.done ? "✓ " : ""}{$(n.usd)}</tspan></text>;
  return (
    <div ref={box}><svg className="g-svg" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="From your cash and what is sold, through each platform, into the ideas"><defs>{["s", "d"].flatMap((sd) => Object.values(STY).map(([, c]) => <linearGradient key={sd + c} id={`fl-${sd}-${c.replace(/\W/g, "")}`} x1="0" x2="1" y1="0" y2="0"><stop offset="0" stopColor={sd === "s" ? c : "var(--t-slate)"} /><stop offset="1" stopColor={sd === "s" ? "var(--t-slate)" : c} /></linearGradient>))}</defs>
      {bands.map((b) => b.h > 0 && <g key={b.key + b.side} className={"g-bd " + b.st + (hot && hot !== b.key ? " dim" : "")} tabIndex={0} role="button" aria-label={b.tip} onPointerEnter={(e) => e.pointerType === "mouse" && light(b)} onPointerLeave={(e) => e.pointerType === "mouse" && light(null)} onClick={() => light(b)}><path d={b.d} fill={`url(#fl-${b.side}-${b.c.replace(/\W/g, "")})`} />{b.st === "plan" && b.h > 7 && [0, 1].map((i) => <circle key={i} r="2.6" className="gk-dot" fill={b.c}><animateMotion dur="5.5s" begin={i * -2.7 + "s"} repeatCount="indefinite" path={b.l} /></circle>)}</g>)}
      {S.map((n) => <rect key={n.id} x={x0 - bw} y={n.y} width={bw} height={n.h} rx="3" fill={STY[n.style][1]} />)}{S.map((n) => lab(n, x0 - bw - 8, true))}
      {D.map((n) => <rect key={n.id} x={x2} y={n.y} width={bw} height={n.h} rx="3" fill={STY[n.style][1]} />)}{D.map((n) => lab(n, x2 + bw + 8, false))}
      {M.map((m) => <g key={m.id}><rect x={xm - pw / 2} y={m.y} width={pw} height={m.h} rx="9" className="gk-plat" /><text className="gk-pn" textAnchor="middle" transform={wide ? `translate(${xm} ${m.y + m.h / 2 + 5})` : `translate(${xm + 5} ${m.y + m.h / 2}) rotate(-90)`}>{m.id}</text></g>)}
    </svg><p className={"gk-tip" + (tip ? " told" : "")} role="status">{tip || (wide ? "Point at a band to see what it is." : "Tap a band to see what it is.")}</p></div>);
}
