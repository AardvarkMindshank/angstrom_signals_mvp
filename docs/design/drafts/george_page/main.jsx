import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import "./mock.css";
import { applyTheme } from "../src/lib/theme.js";
import Icon from "../src/components/Icon.jsx";
import { GeorgeBot } from "../src/pages/trade/Trade.jsx";
const Q = new URLSearchParams(location.search);
applyTheme({ ui_mode: Q.get("mode") || "auto" });
const $ = (n) => (n < 0 ? "−$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
const TOTAL = 37000, LIMIT = 0.06, RISK0 = 1590;
const STYLE = { day: ["Day", "x", "var(--t-purple)"], swing: ["Swing", "waves", "var(--t-blue)"], long: ["Position", "x", "var(--t-teal)"], cash: ["Cash", "wallet", "var(--t-slate)"] };

// The provided funnels, their Sets and how many passed on 27 Dec 2026 (the app's own check). "keep" is the proposed new step.
const FUN = {
  leaders: { name: "Shares market leaders ▲", pool: 495, steps: [["Market above its 10-month average", 495], ["Outperforming its market", 232], ["No earnings due", 220]], keep: 20 },
  high: { name: "Shares 52-week high ▲", pool: 495, steps: [["Market above its 10-month average", 495], ["Near its 52-week high", 116], ["No earnings due", 111]], keep: 20 },
  forex: { name: "Forex trend ▲", pool: 16, steps: [["Long-term uptrend", 6], ["Interest rates favour the trade", 3], ["Volatility not in its top fifth", 3]] },
  squeeze: { name: "Crypto squeeze ▼", pool: 174, steps: [["Trend down", 131], ["Crypto squeeze, faded", 2]] },
};
const IDEAS = [
  { id: "cat", name: "Caterpillar", dir: "BUY", style: "long", fun: "leaders", rank: 1, at: "etoro", usd: 2590, s: 0.12, px: 640, risk: 2 },
  { id: "cost", name: "Costco", dir: "BUY", style: "long", fun: "high", rank: 1, at: "etoro", usd: 2220, s: 0.08, px: 980, risk: 1 },
  { id: "doge", name: "Dogecoin", dir: "SHORT", style: "day", fun: "squeeze", of: 2, at: "binance", usd: 1480, s: 0.03, rr: 2.25, px: 0.142, risk: 3, need: "Needs Binance futures: a coin can't be shorted on its ordinary market." },
  { id: "jpy", name: "USD/JPY", dir: "BUY", style: "long", fun: "forex", of: 3, at: "etoro", usd: 1850, s: 0.05, px: 161.9, risk: 1 },
  { id: "wmt", name: "Walmart", dir: "BUY", style: "long", fun: "leaders", rank: 2, at: "etoro", usd: 1850, s: 0.09, px: 118, risk: 1 },
];
const HELD = [
  { id: "xrp", name: "XRP", at: "binance", usd: 3600, pl: 41, style: "long", act: "SELL HALF?", from: "Crypto trend follower ▲", why: "Two of the three Sets that got it in no longer pass.",
    sets: [["Market above its 10-month average", 0], ["Long-term uptrend", 0], ["Outperforming its market", 1]], plan: "Sell half in two steps and raise the safety exit on the rest to just above what you paid. If the third Set stops passing too, sell the rest.", steps: [["$2.31", "25% · $900", "now"], ["$2.38", "25% · $900", "on the next bounce, or in 3 days"]] },
  { id: "gold", name: "Gold", at: "etoro", usd: 8600, pl: 14, style: "long", act: "TRIM?", from: "Commodities trend ▲", why: "Now 23% of your money. Your limit for one holding is 20%.",
    sets: [["Long-term uptrend", 1], ["Fresh breakout", 2, "only needed at entry"], ["Speculators not crowded long", 1]], plan: "Its Sets still pass, so this is only about size. Trimming $1,200 brings it back to 20% and pays for most of an idea on eToro.", steps: [["At market", "14% · $1,200", "back to your 20% limit"]] },
  { id: "nvda", name: "Nvidia", at: "etoro", usd: 2100, pl: -6, style: "long", act: "RAISE EXIT?", from: "Shares market leaders ▲", why: "It no longer passes “Outperforming its market”.",
    sets: [["Market above its 10-month average", 1], ["Outperforming its market", 0], ["No earnings due", 1]], plan: "Keep it, but move the safety exit up to three usual weekly moves below its highest close.", steps: [["11% lower", "All of it", "new safety exit"]] },
  { id: "intc", name: "Intel", at: "etoro", usd: 1400, pl: -12, style: "swing", act: "SET AN EXIT?", from: "Your own trade", why: "It has no safety exit, and “Trend down” now passes.",
    sets: [["Trend down", 1, "passes: against you"]], plan: "Set a safety exit first. George suggests 8% below today's price, under the last low.", steps: [["8% lower", "All of it", "safety exit"]] },
];
const PLAT = [
  { id: "etoro", name: "eToro", can: "Orders on", cash: 3900, rows: [["Gold", 8600, 14, "gold"], ["World share fund", 6200, 8], ["Nvidia", 2100, -6, "nvda"], ["Microsoft", 1900, 5], ["Intel", 1400, -12, "intc"]] },
  { id: "binance", name: "Binance", can: "Orders on", cash: 920, rows: [["XRP", 3600, 41, "xrp"], ["Bitcoin", 3480, -9], ["Ethereum", 1800, -14]] },
  { id: "coinbase", name: "Coinbase", can: "Read-only", cash: 1100, rows: [["Solana", 2000, -22]] },
];
const SRC = [{ id: "c-etoro", at: "etoro", name: "Cash on eToro", usd: 3900, style: "cash" }, { id: "gold", at: "etoro", name: "Trim Gold", usd: 1200, style: "long" },
  { id: "c-binance", at: "binance", name: "Cash on Binance", usd: 920, style: "cash" }, { id: "xrp", at: "binance", name: "Sell half of XRP", usd: 1800, style: "long" }];
const HAVE = { etoro: 5100, binance: 2720 }, PN = { etoro: "eToro", binance: "Binance", coinbase: "Coinbase" };
const MODES = [["flotilla", "Flotilla", "ship", "George suggests. You open the ticket, change any number and place it."], ["autopilot", "Autopilot", "bot", "George fills in each trade and each change. You accept or reject every one."], ["ffs", "FFS", "ship-wheel", "Fully Fledged Skipper: George trades inside your limits and tells you after each order."]];
const loss = (x) => x.usd * x.s, sgn = (x) => (x.dir === "SHORT" ? -1 : 1);
const fmt = (v) => (v < 1 ? "$" + v.toFixed(4) : (v > 150 && v < 200 ? "" : "$") + v.toFixed(v < 200 ? 2 : 0));

const Chip = ({ s }) => <span className="g-sty" style={{ "--c": STYLE[s][2] }}>{STYLE[s][0]}</span>;
const Meter = ({ n }) => <span className="g-meter">{["Low", "Medium", "High"][n - 1]} risk <i className={"on" + n} /><i className={n > 1 ? "on" + n : ""} /><i className={n > 2 ? "on" + n : ""} /></span>;

function Row({ children, note, label }) {      // scrolls sideways; the mouse wheel moves it and hands back to the page at the ends
  const ref = useRef(null);
  useEffect(() => { const el = ref.current, w = (e) => { const max = el.scrollWidth - el.clientWidth; if (max <= 0 || Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return; if ((e.deltaY < 0 && el.scrollLeft <= 0) || (e.deltaY > 0 && el.scrollLeft >= max - 1)) return; el.scrollBy({ left: e.deltaY * 1.5 }); e.preventDefault(); };
    el.addEventListener("wheel", w, { passive: false }); return () => el.removeEventListener("wheel", w); }, []);
  const go = (d) => ref.current.scrollBy({ left: d * (ref.current.firstElementChild.offsetWidth + 12), behavior: "smooth" });
  return <><div className="g-rowh"><span className="m">{note}</span><span className="g-arrows"><button type="button" onClick={() => go(-1)} aria-label={"Earlier " + label}><Icon n="chevron-left" size={18} /></button><button type="button" onClick={() => go(1)} aria-label={"More " + label}><Icon n="chevron-right" size={18} /></button></span></div>
    <div className="g-row" ref={ref}>{children}</div></>;
}

function Idea({ x, on, open, pick, hot }) {
  const f = FUN[x.fun];
  return (
    <button type="button" className={"g-card" + (open ? " open" : "") + (hot === x.id ? " hot" : "")} style={{ "--c": STYLE[x.style][2] }} aria-expanded={open} onClick={pick}>
      <span className="g-band" />
      <span className="g-top"><b>{x.name}</b><Chip s={x.style} /></span>
      <span className="g-from"><Icon n="funnel" size={14} tone={false} /> <span>{f.name.replace(/ [▲▼]$/, "")}</span><em>{x.rank ? `${ord(x.rank)} of ${f.steps[2][1]}` : `1 of ${x.of}`}</em></span>
      <span className="g-big"><span><b>{$(x.usd)}</b><small className={x.dir === "SHORT" ? "bad" : "good"}>{x.dir}</small></span><span className="m">{((x.usd / TOTAL) * 100).toFixed(0)}% of total</span></span>
      <span className="g-rr"><i style={{ flex: 1 }} className="l"><u>{$(-loss(x))} if wrong</u></i><i style={{ flex: x.rr || 2.4 }} className={"w" + (x.rr ? "" : " open")}><u>{x.rr ? "+" + $(loss(x) * x.rr) + " if right" : "runs while it rises"}</u></i></span>
      <span className="g-foot"><Meter n={x.risk} /><span className={on ? "good" : "m"}>{on ? <><Icon n="check" size={14} tone={false} /> In the plan</> : "Not in the plan"}</span></span>
    </button>);
}
const ord = (n) => n + (["th", "st", "nd", "rd"][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || "th");

function Funnel({ x }) {
  const f = FUN[x.fun], all = [["All " + (x.at === "binance" ? "coins" : x.fun === "forex" ? "forex" : "US large companies"), f.pool], ...f.steps, ...(f.keep ? [["Keep the strongest", f.keep, 1]] : [])];
  return <div className="g-fun"><h4><Icon n="funnel" size={15} tone={false} /> {f.name}</h4>
    {all.map(([n, v, k], i) => <div key={n} className={"g-fs" + (k ? " new" : "")} style={{ width: `${Math.max(56, 100 - i * 11)}%` }}><span>{n}{k ? <em>new step: ranks what's left</em> : null}</span><b>{v}</b></div>)}
    <p className="m">{x.rank ? `${x.name} ranked ${ord(x.rank)}: its gain over the last 12 months, leaving out the latest month, against how much it usually swings.` : `${x.name} is one of ${x.of} left, so there's nothing to rank.`}</p></div>;
}
function Buttons({ mode, open, done }) {
  return mode === "ffs" ? <span className="g-done">{done}</span> : mode === "autopilot" ? <><button type="button" className="ghost bordered">Reject</button><button type="button" className="primary">Accept</button></> : <><button type="button" className="ghost bordered">Open the chart</button><button type="button" className="primary">{open}</button></>;
}
function Plan({ x, mode, on, can, why, flip }) {
  const g = sgn(x), q = x.style === "day" ? 0.005 : 0.02, st = [[0, 40, "at today's price"], [q, 35, "first support"], [q * 2, 25, "deeper support"]], avg = st.reduce((a, [d, w]) => a + x.px * (1 - g * d) * w / 100, 0), short = x.dir === "SHORT";
  if (short) { st[1][2] = "first resistance"; st[2][2] = "higher resistance"; }
  return (
    <div className="g-drop" style={{ "--c": STYLE[x.style][2] }}>
      <div className="g-dh"><h3>{x.name}: the plan</h3><label className={"g-inc" + (!on && !can ? " no" : "")}><input type="checkbox" checked={on} disabled={!on && !can} onChange={flip} /> Include in the plan</label><div className="g-btns"><Buttons mode={mode} open={`Open the ticket on ${PN[x.at]}`} done={!on ? "Not taken: it would go over your limits" : x.at === "binance" ? "First step placed 07:32" : "Set for tonight's US open, 21:30"} /></div></div>
      {!on && !can && <p className="g-why">{why}</p>}
      <div className="g-dgrid">
        <div className="g-lad">
          {x.rr ? <><div className="g-lr t"><b>{fmt(avg * (1 + g * x.s * 3))}</b><span>Take profit 2 · half, or at the end of the day</span></div><div className="g-lr t"><b>{fmt(avg * (1 + g * x.s * 1.5))}</b><span>Take profit 1 · half</span></div></>
            : <div className="g-lr t"><b>No target</b><span>The safety exit follows the price up, about three usual weekly moves below its highest close.</span></div>}
          {(short ? [...st].reverse() : st).map(([d, w, n]) => <div key={n} className="g-lr e"><b>{fmt(x.px * (1 - g * d))}</b><span>{short ? "Sell" : "Buy"} {w}% · {$(x.usd * w / 100)} · {n}</span></div>)}
          <div className="g-lr s"><b>{fmt(avg * (1 - g * x.s))}</b><span>Safety exit · if all three steps fill, it loses {$(loss(x))} ({((loss(x) / TOTAL) * 100).toFixed(1)}% of your money)</span></div>
          {x.need && <p className="m">{x.need}</p>}
        </div>
        <Funnel x={x} />
      </div>
    </div>);
}
function Pos({ x, open, pick, hot }) {
  return (
    <button type="button" className={"g-card" + (open ? " open" : "") + (hot === x.id ? " hot" : "")} style={{ "--c": STYLE[x.style][2] }} aria-expanded={open} onClick={pick}>
      <span className="g-band" />
      <span className="g-top"><b>{x.name}</b><Chip s={x.style} /></span>
      <span className="g-from"><Icon n={x.from === "Your own trade" ? "user" : "funnel"} size={14} tone={false} /> <span>{x.from.replace(/ [▲▼]$/, "")}</span><em>{PN[x.at]}</em></span>
      <span className="g-big"><span><b>{$(x.usd)}</b><small className={x.pl < 0 ? "bad" : "good"}>{x.pl > 0 ? "+" : "−"}{Math.abs(x.pl)}%</small></span><span className="g-act">{x.act}</span></span>
      <span className="g-why2">{x.why}</span>
      <span className="g-sets">{x.sets.filter((q) => q[1] !== 2).map(([n, ok]) => <i key={n} className={x.id === "intc" ? "no" : ok ? "ok" : "no"} title={n} />)}<span className="m">{x.id === "intc" ? "1 Set against you" : `${x.sets.filter((q) => q[1] === 1).length} of ${x.sets.filter((q) => q[1] !== 2).length} Sets still pass`}</span></span>
    </button>);
}
function PosPlan({ x, mode }) {
  return (
    <div className="g-drop" style={{ "--c": STYLE[x.style][2] }}>
      <div className="g-dh"><h3>{x.name}: {x.act.toLowerCase().replace("?", "")}</h3><div className="g-btns"><Buttons mode={mode} open="Open the ticket" done={x.id === "xrp" ? "First $900 sold 07:32, the second is waiting" : "Set for tonight's US open, 21:30"} /></div></div>
      <div className="g-dgrid">
        <div><p className="g-say">{x.plan}</p><div className="g-lad">{x.steps.map((s) => <div key={s[0]} className="g-lr s"><b>{s[0]}</b><span>{s[1]} · {s[2]}</span></div>)}</div></div>
        <div className="g-fun"><h4><Icon n={x.from === "Your own trade" ? "user" : "funnel"} size={15} tone={false} /> {x.from}</h4>{x.sets.map(([n, ok, note]) => <div key={n} className={"g-ck " + (x.id === "intc" ? "no" : ok ? "ok" : "no")}><Icon n={ok && x.id !== "intc" ? "check" : "x"} size={16} tone={false} /><span>{n}</span><em>{note || (ok ? "still passes" : "no longer passes")}</em></div>)}<p className="m">Checked on Monday's closing prices.</p></div>
      </div>
    </div>);
}

function Flow({ on, hot, setHot }) {
  const box = useRef(null), [W, setW] = useState(1100), [tip, setTip] = useState(null);
  useLayoutEffect(() => { const ro = new ResizeObserver(() => box.current && setW(box.current.clientWidth)); ro.observe(box.current); setW(box.current.clientWidth); return () => ro.disconnect(); }, []);
  const light = (b) => { setTip(b ? b.tip : null); setHot(b ? b.key : null); };
  useEffect(() => { light(null); }, [on]);
  const wide = W > 700, H = wide ? 330 : 430, x0 = wide ? 178 : 94, x2 = W - (wide ? 200 : 106), xm = (x0 + x2) / 2, bw = 9, pw = wide ? 92 : 26, gap = wide ? 16 : 14, slot = 34, big = 16;
  const dst = []; for (const p of ["etoro", "binance"]) { let u = 0; for (const x of IDEAS.filter((i) => i.at === p && on[i.id])) { dst.push({ ...x, name: (x.dir === "SHORT" ? "Short " : "") + x.name }); u += x.usd; } dst.push({ id: "s-" + p, at: p, name: "Stays as cash", usd: HAVE[p] - u, style: "cash" }); }
  const place = (l, k) => { let y = 8, pv = null; const o = l.map((n) => { if (pv && pv !== n.at) y += big; pv = n.at; const h = n.usd ? Math.max(4, n.usd * k) : 0, r = Math.max(h, slot), q = { ...n, y: y + (r - h) / 2, h }; y += r + gap; return q; }); return [o, y - gap + 8]; };
  let k = H / 7820; while (k > 0.002 && Math.max(place(SRC, k)[1], place(dst, k)[1]) > H) k *= 0.97;
  const S = place(SRC, k)[0], D = place(dst, k)[0], bands = [];
  const M = ["etoro", "binance"].map((p) => { const s = S.filter((n) => n.at === p), h = s.reduce((a, n) => a + n.h, 0), c = (s[0].y + s[s.length - 1].y + s[s.length - 1].h) / 2; return { id: p, y: c - h / 2, h }; });
  const bd = (xa, ya, ha, xb, yb, hb) => { const m = (xa + xb) / 2; return `M${xa} ${ya} C${m} ${ya} ${m} ${yb} ${xb} ${yb} L${xb} ${yb + hb} C${m} ${yb + hb} ${m} ${ya + ha} ${xa} ${ya + ha}Z`; }, ln = (xa, ya, xb, yb) => { const m = (xa + xb) / 2; return `M${xa} ${ya} C${m} ${ya} ${m} ${yb} ${xb} ${yb}`; };
  for (const m of M) { let y = m.y; for (const n of S.filter((q) => q.at === m.id)) { bands.push({ key: n.id, d: bd(x0, n.y, n.h, xm - pw / 2, y, n.h), l: ln(x0, n.y + n.h / 2, xm - pw / 2, y + n.h / 2), c: STYLE[n.style][2], h: n.h, tip: `${$(n.usd)}: ${n.name}` }); y += n.h; }
    const ds = D.filter((q) => q.at === m.id), t = ds.reduce((a, n) => a + n.usd, 0); y = m.y; for (const n of ds) { const h = (n.usd / t) * m.h; bands.push({ key: n.id, d: bd(xm + pw / 2, y, h, x2, n.y, n.h), l: ln(xm + pw / 2, y + h / 2, x2, n.y + n.h / 2), c: STYLE[n.style][2], h: n.h, tip: n.style === "cash" ? `${$(n.usd)} stays as cash on ${PN[m.id]}` : `${$(n.usd)} from ${PN[m.id]} into ${n.name}` }); y += h; } }
  const lab = (n, x, end) => <text key={"t" + n.id} className="g-lab" textAnchor={end ? "end" : "start"}><tspan x={x} y={n.y + n.h / 2 - 3}>{wide ? n.name : n.name.replace(/Cash on .*/, "Cash").replace("Sell half of", "Half of").replace("Short ", "")}</tspan><tspan x={x} dy="16" className="v">{$(n.usd)}</tspan></text>;
  return (
    <div ref={box}><svg className="g-svg" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="From what is sold and your cash, through each platform, into the ideas">
      {bands.map((b) => b.h > 0 && <g key={b.key} className={"g-bd" + (hot && hot !== b.key ? " dim" : "")} tabIndex={0} role="button" aria-label={b.tip} onPointerEnter={(e) => e.pointerType === "mouse" && light(b)} onPointerLeave={(e) => e.pointerType === "mouse" && light(null)} onClick={() => light(b)}><path d={b.d} fill={b.c} />{b.h > 7 && [0, 1].map((i) => <circle key={i} r="2.6" className="gk-dot" fill={b.c}><animateMotion dur="5.5s" begin={i * -2.7 + "s"} repeatCount="indefinite" path={b.l} /></circle>)}</g>)}
      {S.map((n) => <rect key={n.id} x={x0 - bw} y={n.y} width={bw} height={n.h} rx="3" fill={STYLE[n.style][2]} />)}{S.map((n) => lab(n, x0 - bw - 8, true))}
      {D.map((n) => <rect key={n.id} x={x2} y={n.y} width={bw} height={n.h} rx="3" fill={STYLE[n.style][2]} />)}{D.map((n) => lab(n, x2 + bw + 8, false))}
      {M.map((m) => <g key={m.id}><rect x={xm - pw / 2} y={m.y} width={pw} height={m.h} rx="9" className="gk-plat" /><text className="gk-pn" textAnchor="middle" transform={wide ? `translate(${xm} ${m.y + m.h / 2 + 5})` : `translate(${xm + 5} ${m.y + m.h / 2}) rotate(-90)`}>{PN[m.id]}</text></g>)}
    </svg><p className={"gk-tip" + (tip ? " told" : "")} role="status">{tip || (wide ? "Point at a band to see what it is." : "Tap a band to see what it is.")}</p></div>);
}
const Head = ({ icon, t, sub, open, flip }) => <button type="button" className="gk-sec" aria-expanded={open} onClick={flip}><Icon n={icon} size={18} /><h2>{t}</h2><span className="m">{sub}</span><Icon n={open ? "chevron-up" : "chevron-down"} size={18} /></button>;

function Page() {
  const [mode, setMode] = useState("flotilla"), [on, setOn] = useState({ cat: true, cost: true, doge: true }), [idea, setIdea] = useState(Q.get("idea")), [pos, setPos] = useState(Q.get("pos")), [hot, setHot] = useState(null);
  const [show, setShow] = useState("all"), [sec, setSec] = useState({ a: true, b: true, c: true }), [pf, setPf] = useState({}), t = (k) => () => setSec((s) => ({ ...s, [k]: !s[k] }));
  const inn = IDEAS.filter((x) => on[x.id]), into = inn.reduce((a, x) => a + x.usd, 0), risk = RISK0 + inn.reduce((a, x) => a + loss(x), 0), used = (p) => inn.filter((x) => x.at === p).reduce((a, x) => a + x.usd, 0);
  const block = (x) => { const short = used(x.at) + x.usd - HAVE[x.at]; if (short > 0) return `Needs ${$(short)} more on ${PN[x.at]}. Leave another idea out first.`; if (risk + loss(x) > TOTAL * LIMIT) return "This would take you over your 6% risk limit. Leave another idea out first."; return ""; };
  const flip = (x) => (on[x.id] || !block(x)) && setOn((o) => ({ ...o, [x.id]: !o[x.id] })), fit = (x) => show === "all" || x.style === show;
  const I = IDEAS.filter(fit), P = HELD.filter(fit), io = I.find((x) => x.id === idea), po = P.find((x) => x.id === pos);
  return (
    <div className="page trade gk">
      <p className="gk-eg">Mock-up. The funnels, their Sets and how many passed are real (27 Dec check). The assets chosen, prices and positions are examples.</p>
      <div className="trtop"><h1>George</h1><div className="segwrap trmodewrap"><div className="seg trmodes" role="radiogroup" aria-label="How you sail">{MODES.map(([k, n, ic]) => <button key={k} type="button" role="radio" aria-checked={k === mode} className={k === mode ? "on" : ""} onClick={() => setMode(k)}><Icon n={ic} size={15} /> {n}</button>)}</div><div className="reason trmodewhy">{MODES.find((m) => m[0] === mode)[3]}</div></div></div>
      <div className="trhero"><GeorgeBot /><div className="trhero-t"><b>5 ideas from your funnels, and 4 positions worth a look.</b><p>US shares are rising. Coins are falling, so the crypto funnels that look for rises found nothing.</p><span className="lbl">Last look Tue, Jan 5, 07:30, on Monday's closing prices · next Wed, Jan 6, 07:30 · Bangkok time</span></div></div>
      <div className="gk-now"><div className="trmarkets">{[["US shares", "Rising", "low"], ["Coins", "Falling", "high"], ["Commodities", "Mixed", "flat"], ["Forex", "Mixed", "flat"]].map(([a, b, c]) => <span key={a} className="trchip">{a} <span className={"inpill " + c}>{b}</span></span>)}</div><div className="gk-rocks"><span><b>Rocks ahead:</b> US jobs report, Fri, Jan 8, 20:30</span></div></div>
      <div className="g-money"><div><span className="m">Your money</span><b>$37,000</b></div>
        <div className="g-mix"><div className="g-bar">{[["long", 25880], ["swing", 5200], ["cash", 5920]].map(([s, v]) => <i key={s} style={{ width: (v / TOTAL) * 100 + "%", background: STYLE[s][2] }} />)}</div><div className="g-key">{[["long", 70], ["swing", 14], ["day", 0], ["cash", 16]].map(([s, v]) => <span key={s}><i style={{ background: STYLE[s][2] }} />{STYLE[s][0]} {v}%</span>)}</div></div>
        <div className="g-mix"><div className="g-bar r"><i style={{ width: (RISK0 / (TOTAL * LIMIT)) * 100 + "%", background: "var(--ang-muted)" }} /><i style={{ width: ((risk - RISK0) / (TOTAL * LIMIT)) * 100 + "%", background: "var(--gold)" }} /></div><div className="g-key"><span>If every safety exit is hit: <b>{$(-risk)}</b>, {((risk / TOTAL) * 100).toFixed(1)}%. Your limit is 6%. <span className="warn">Intel has no safety exit, so it isn't counted.</span></span></div></div></div>
      <div className="g-filter"><div className="seg" role="radiogroup" aria-label="Trading style">{[["all", "All"], ["day", "Day"], ["swing", "Swing"], ["long", "Position"]].map(([k, n]) => <button key={k} type="button" role="radio" aria-checked={show === k} className={show === k ? "on" : ""} onClick={() => setShow(k)}>{n}</button>)}</div></div>

      <Head icon="lightbulb" t="New ideas" sub={`${IDEAS.length} from your funnels · ${inn.length} in the plan`} open={sec.a} flip={t("a")} />
      {sec.a && <section>{I.length ? <Row note="The strongest from each funnel first. Tap one for its plan and how it got here." label="ideas">{I.map((x) => <Idea key={x.id} x={x} on={!!on[x.id]} open={idea === x.id} pick={() => setIdea(idea === x.id ? null : x.id)} hot={hot} />)}</Row> : <p className="m g-none">No {STYLE[show][0].toLowerCase()} ideas today. No funnel of that kind had anything left after its last Set.</p>}{io && <Plan x={io} mode={mode} on={!!on[io.id]} can={!block(io)} why={block(io)} flip={() => flip(io)} />}</section>}

      <Head icon="arrow-left-right" t="How the money moves" sub={`$3,000 to sell · ${$(into)} into ${inn.length} idea${inn.length === 1 ? "" : "s"} · 79% not touched`} open={sec.b} flip={t("b")} />
      {sec.b && <section className="g-flow"><div className="g-chips">{IDEAS.map((x) => { const w = !on[x.id] && block(x); return <button key={x.id} type="button" className={"g-chip" + (on[x.id] ? " on" : "")} style={{ "--c": STYLE[x.style][2] }} aria-pressed={!!on[x.id]} disabled={!!w} title={w || ""} onClick={() => flip(x)}><i>{on[x.id] && <Icon n="check" size={12} tone={false} />}</i>{x.name}</button>; })}</div>
        <p className="m g-block">{IDEAS.some((x) => !on[x.id] && block(x)) ? (() => { const x = IDEAS.find((q) => !on[q.id] && block(q)); return `${x.name}: ${block(x).charAt(0).toLowerCase() + block(x).slice(1)}`; })() : "Untick an idea and its money goes back to cash."}</p>
        <Flow on={on} hot={hot} setHot={setHot} />
        <div className="g-rest"><b>Not traded now</b><span>$29,180 · 79% of your money</span></div></section>}

      <Head icon="briefcase" t="Your positions" sub={`${HELD.length} worth a look · 9 in all, on 3 platforms`} open={sec.c} flip={t("c")} />
      {sec.c && <section>{P.length ? <Row note="Only the ones that need something. Tap one to see why." label="positions">{P.map((x) => <Pos key={x.id} x={x} open={pos === x.id} pick={() => setPos(pos === x.id ? null : x.id)} hot={hot} />)}</Row> : <p className="m g-none">No {STYLE[show][0].toLowerCase()} positions need anything today.</p>}{po && <PosPlan x={po} mode={mode} />}
        <div className="g-threads">{PLAT.map((p) => { const v = p.rows.reduce((a, r) => a + r[1], 0), g = p.rows.reduce((a, r) => a + r[1] - r[1] / (1 + r[2] / 100), 0), n = p.rows.filter((r) => r[3]).length, o = !!pf[p.id]; return (
          <div key={p.id}><button type="button" className="gk-pfh" aria-expanded={o} onClick={() => setPf((q) => ({ ...q, [p.id]: !o }))}><Icon n={o ? "chevron-down" : "chevron-right"} size={18} /><span className="gk-pfn"><b>{p.name}</b><span className="m">{p.can}</span></span><span className="gk-pfv"><b>{$(v + p.cash)}</b><span className="m">{p.rows.length} position{p.rows.length > 1 ? "s" : ""} · {$(p.cash)} cash</span></span><span className={"gk-pfp " + (g < 0 ? "bad" : "good")}>{g > 0 ? "+" : ""}{$(g)}</span><span className={"gk-pfa" + (n ? " some" : "")}>{n ? `${n} worth a look` : "Nothing to do"}</span></button>
            {o && <ul className="g-all">{p.rows.map((r) => <li key={r[0]}><b>{r[0]}</b><span>{$(r[1])}</span><span className={r[2] < 0 ? "bad" : "good"}>{r[2] > 0 ? "+" : "−"}{Math.abs(r[2])}%</span>{r[3] ? <button type="button" className="linkish" onClick={() => { setShow("all"); setPos(r[3]); }}>{HELD.find((h) => h.id === r[3]).act.charAt(0) + HELD.find((h) => h.id === r[3]).act.slice(1).toLowerCase()}</button> : <span className="m">Keep</span>}</li>)}</ul>}</div>); })}</div></section>}
      <p className="m gk-note">Funnels find assets that fit their Sets. No Set has shown that it makes money. Ideas, not advice.{mode === "ffs" ? "" : " Nothing is sent until you confirm."}</p>
    </div>);
}
createRoot(document.getElementById("root")).render(<Page />);
