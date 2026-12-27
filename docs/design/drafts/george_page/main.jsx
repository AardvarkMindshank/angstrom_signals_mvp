import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "../src/style.css";
import "./mock.css";
import { applyTheme } from "../src/lib/theme.js";
import Icon from "../src/components/Icon.jsx";
import { GeorgeBot } from "../src/pages/trade/Trade.jsx";

applyTheme({ ui_mode: new URLSearchParams(location.search).get("mode") || "auto" });
const $ = (n) => (n < 0 ? "−$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
const pc = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n) + "%";

// ---------------------------------------------------------------- example data
const IDEAS = [
  { id: "world", lane: "hold", name: "World share fund", mark: "W", usd: 2000, at: "etoro", why: "Your split puts 25% of your money in Hold. You have 17%.", exit: "No exit: it is never sold because of a fall." },
  { id: "spx", lane: "trend", name: "US share fund", mark: "US", usd: 1600, at: "etoro", why: "Closed last week above its 10-month average, and still above it at Monday's close.", exit: "Sold if a week closes below that average, 9% lower: about $144 at risk." },
  { id: "jpm", lane: "strong", name: "JPMorgan", mark: "JP", usd: 800, at: "paper", rank: 9, why: "Ranked 9th of 232. New in the top 20 this month.", exit: "Leaves when it drops out of the top 40." },
  { id: "cat", lane: "strong", name: "Caterpillar", mark: "CA", usd: 800, at: "paper", rank: 14, why: "Ranked 14th of 232. New in the top 20 this month.", exit: "Leaves when it drops out of the top 40." },
  { id: "wmt", lane: "strong", name: "Walmart", mark: "WM", usd: 800, at: "paper", rank: 18, why: "Ranked 18th of 232. New in the top 20 this month.", exit: "Leaves when it drops out of the top 40." },
  { id: "dis", lane: "over", name: "Disney", mark: "DI", usd: 400, at: "paper", fall: "−14% in 4 days", why: "Fell 4.1 usual daily moves more than its sector. No real news found.", exit: "Out after 20 trading days, or at −25%: $100 at risk." },
  { id: "nke", lane: "over", name: "Nike", mark: "NK", usd: 400, at: "paper", fall: "−11% in 3 days", why: "Fell 3.3 usual daily moves more than its sector. No real news found.", exit: "Out after 20 trading days, or at −25%: $100 at risk." },
];
const LANES = {
  hold: { icon: "globe", name: "Hold", money: "real", dest: "World share fund", line: "Own the whole market and leave it alone." },
  trend: { icon: "trending-up", name: "Trend", money: "real", dest: "US share fund", line: "Own a broad market only while it is rising. Checked weekly." },
  strong: { icon: "medal", name: "Strongest shares", money: "paper", dest: "Strongest shares", line: "The leaders of a rising market. Ranked again each month." },
  over: { icon: "undo-2", name: "Overreaction", money: "paper", dest: "Overreaction", line: "Big companies that fell hard, with no real news found." },
};
const FUNNELS = {
  strong: { check: ["The US market is above its 10-month average", "New buys are allowed. When this switches off, nothing new is bought; shares already held follow their own exits."],
    steps: [["All US large companies", 495], ["Outperforming the market", 232], ["Keep the strongest", 16, "rank"]] },
  over: { check: null, steps: [["All US large companies", 495], ["The 100 biggest", 100], ["Was rising before the fall", 61], ["Fell far more than its sector", 5], ["No real news behind it", 2], ["Biggest falls first, 3 at most", 2, "rank"]] },
};
const PLATFORMS = [
  { id: "etoro", name: "eToro", can: "Orders on", cash: 3900, rows: [
    ["World share fund", 6200, 8, "Hold", "Keep", "Never sold because of a fall."],
    ["Gold", 8600, 14, null, "Trim $1,200", "It has grown to 23% of all your money. Your limit for one holding is 20%; broad funds don't count.", 1200, "gold"],
    ["Nvidia", 2100, -6, null, "Keep", "No exit rule has been met."],
    ["Microsoft", 1900, 5, null, "Keep", "No exit rule has been met."],
    ["Intel", 1400, -12, null, "Set a safety exit", "It has none. A further fall has no floor.", 0, "stop"]] },
  { id: "binance", name: "Binance", can: "Orders on", cash: 920, rows: [
    ["XRP", 3600, 41, null, "Sell half, $1,800", "It has given back a third of its best gain, your trailing rule.", 1800, "xrp"],
    ["Bitcoin", 3480, -9, null, "Keep", "You marked it as core, so George never suggests selling it."],
    ["Ethereum", 1800, -14, null, "Keep", "Its safety exit is 8% below today's price."]] },
  { id: "coinbase", name: "Coinbase", can: "Read-only", cash: 1100, rows: [["Solana", 2000, -22, null, "Keep", "George can see this account but can't trade in it."]] },
  { id: "paper", name: "Paper account", can: "Pretend money", cash: 3230, more: 11, rows: [
    ["Boeing", 770, -4, "Strongest shares", "Sell, $770", "Dropped to 44th. A share leaves once it falls out of the top 40.", 770, "ba"],
    ["Newmont", 976, 22, "Strongest shares", "Keep", "Ranked 1st."],
    ["Goldman Sachs", 896, 12, "Strongest shares", "Keep", "Ranked 27th. It stays until it drops out of the top 40."],
    ["Pfizer", 412, 3, "Overreaction", "Keep", "Day 6 of 20."]], value: 16770 },
];
const SRC = [
  { id: "c-etoro", at: "etoro", name: "Cash", usd: 3900 }, { id: "gold", at: "etoro", name: "Trim Gold", usd: 1200, act: true },
  { id: "xrp", at: "binance", name: "Half of XRP", usd: 1800, act: true }, { id: "c-binance", at: "binance", name: "Cash", usd: 920 },
  { id: "ba", at: "paper", name: "Sell Boeing", usd: 770, act: true }, { id: "c-paper", at: "paper", name: "Cash", usd: 3230 },
];
const TONE = { hold: "var(--t-blue)", trend: "var(--t-teal)", strong: "var(--t-purple)", over: "var(--t-orange)", cash: "var(--t-slate)" };
const MODES = [["flotilla", "Flotilla", "ship", "George suggests at the side. You open the ticket, change any number and place it."],
  ["autopilot", "Autopilot", "bot", "George proposes each trade and each change. You accept or reject every one."],
  ["ffs", "FFS", "ship-wheel", "Fully Fledged Skipper: George trades inside your limits and tells you after each order."]];

// ---------------------------------------------------------------- small parts
const Mark = ({ t, c }) => <span className="gk-mark" style={{ "--c": c }}>{t}</span>;
const Money = ({ kind }) => <span className={"gk-money " + kind}>{kind === "real" ? "Real money" : "Paper"}</span>;

function MiniFunnel({ id, open, onOpen }) {
  const f = FUNNELS[id], s = f.steps, W = 188, H = 54, n = s.length, w = W / n;
  const h = (v) => 10 + (H - 10) * Math.pow(Math.max(v, 1) / 495, 0.33);
  return (
    <button type="button" className="gk-mini" aria-expanded={open} onClick={onOpen} title="Open the funnel: every step, and who passed">
      <svg width={W} height={H + 18} viewBox={`0 0 ${W} ${H + 18}`} aria-hidden="true">
        {s.map(([, v], i) => { const a = h(v), b = h(s[Math.min(i + 1, n - 1)][1]);
          return <g key={i}><path d={`M${i * w + 1} ${(H - a) / 2} L${(i + 1) * w - 1} ${(H - b) / 2} V${(H + b) / 2} L${i * w + 1} ${(H + a) / 2}Z`} fill={TONE[id]} opacity={0.25 + 0.75 * (i / (n - 1))} />
            <text x={i * w + w / 2} y={H + 14} textAnchor="middle">{v}</text></g>; })}
      </svg>
      <span className="gk-link">{open ? "Close the funnel" : "Open the funnel"} <Icon n={open ? "chevron-up" : "chevron-down"} size={14} /></span>
    </button>
  );
}

function Card({ x, on, flip, mode, hot, setHot, call, setCall, acc, setAcc }) {
  return (
    <article className={"gk-card" + (x.at === "paper" ? "" : " wide") + (on ? "" : " off") + (hot === x.lane ? " hot" : "")} style={{ "--c": TONE[x.lane] }} onPointerEnter={(e) => e.pointerType === "mouse" && setHot(x.lane)} onPointerLeave={(e) => e.pointerType === "mouse" && setHot(null)}>
      <div className="gk-card-h"><Mark t={x.mark} c={TONE[x.lane]} /><b>{x.name}</b>
        {x.at !== "paper" && mode !== "ffs" && <button type="button" role="switch" aria-checked={on} className={"gk-tick" + (on ? " on" : "")} onClick={() => flip(x.id)} title={on ? "Included in the money below. Tap to leave it out" : "Left out. Tap to include it"} aria-label={`Include ${x.name}`}><span><Icon n="check" size={14} /></span></button>}</div>
      <div className="gk-card-n"><b>{$(x.usd)}</b>{x.fall && <span className="bad">{x.fall}</span>}</div>
      <p>{x.why}<span className="gk-exit"><Icon n="flag" size={13} tone={false} /> {x.exit}</span></p>
      {x.fall ? (
        <div className="gk-call">{call ? <span className="gk-locked"><Icon n="lock" size={14} /> {call === "yes" ? "You expect a rebound" : "You passed"}. Locks at the US open, 21:30. <button type="button" className="linkish" onClick={() => setCall(null)}>Change</button></span>
          : <><button type="button" className="ghost bordered" onClick={() => setCall("yes")}>I expect a rebound</button><button type="button" className="ghost bordered" onClick={() => setCall("no")}>Pass</button></>}</div>
      ) : null}
      {x.at !== "paper" && <div className="gk-act">{mode === "flotilla" ? <button type="button" className="ghost bordered" disabled={!on}>Open the ticket</button>
        : mode === "autopilot" ? acc[x.id] ? <span className="gk-done"><Icon n="circle-check" size={15} /> Accepted, set for tonight's open <button type="button" className="linkish" onClick={() => setAcc((a) => ({ ...a, [x.id]: false }))}>Change</button></span> : <><button type="button" className="primary" disabled={!on} onClick={() => setAcc((a) => ({ ...a, [x.id]: true }))}>Accept</button><button type="button" className="ghost bordered" onClick={() => on && flip(x.id)}>Reject</button></>
        : <span className="gk-done"><Icon n="circle-check" size={15} /> Set for tonight's open, 21:30</span>}</div>}
    </article>
  );
}

// ---------------------------------------------------------------- the funnel, opened
const R = Array.from({ length: 60 }, (_, i) => ({ r: i + 1 }));
const HELD = new Set([1, 2, 3, 4, 5, 6, 7, 10, 12, 13, 16, 19, 27, 44]), FULL = new Set([8, 11, 17, 20, 23, 29, 34, 38]), WAIT = new Set([15]);
const NAMES = { 1: ["Newmont", "Materials"], 2: ["GE Vernova", "Industrials"], 3: ["Howmet", "Industrials"], 9: ["JPMorgan", "Financials"], 14: ["Caterpillar", "Industrials"], 15: ["Johnson & Johnson", "Health Care"], 17: ["Broadcom", "Technology"], 18: ["Walmart", "Consumer Staples"], 27: ["Goldman Sachs", "Financials"], 44: ["Boeing", "Industrials"] };
function status(r, join, stay, open = true) {
  if (HELD.has(r)) return r <= stay ? (r <= join ? "held" : "stays") : "leaves";
  if (r > join) return "none";
  return FULL.has(r) ? "full" : !open ? "shut" : WAIT.has(r) ? "wait" : "new";
}
const WORD = { held: ["On the list", "good"], stays: ["Stays: still inside the stay line", "good"], leaves: ["Leaves: past the stay line", "bad"], new: ["Joins", "good"], full: ["Skipped: 4 from this sector already", "m"], wait: ["Waits: results in 3 days", "warn"], none: ["Not on the list", "m"], shut: ["Not bought: market check is off", "m"] };
function RankStep({ open, join, setJoin, stay, setStay }) {
  const bar = useRef(null);
  const drag = (which) => (e) => {
    e.preventDefault(); const el = bar.current.getBoundingClientRect();
    const mv = (ev) => { const v = Math.round(((ev.clientX - el.left) / el.width) * 60); if (which === "j") setJoin(Math.max(5, Math.min(v, stay - 5))); else setStay(Math.max(join + 5, Math.min(v, 60))); };
    const up = () => { removeEventListener("pointermove", mv); removeEventListener("pointerup", up); }; addEventListener("pointermove", mv); addEventListener("pointerup", up);
  };
  const key = (which) => (e) => { const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (!d) return; e.preventDefault();
    if (which === "j") setJoin((v) => Math.max(5, Math.min(v + d, stay - 5))); else setStay((v) => Math.max(join + 5, Math.min(v + d, 60))); };
  const st = R.map((x) => status(x.r, join, stay, open)), n = (k) => st.filter((s) => s === k).length;
  const list = [1, 2, 3, 9, 14, 15, 17, 18, 27, 44];
  return (
    <div className="gk-rank">
      <p className="gk-say">Ranked by the last 12 months' gain, leaving out the latest month, divided by how much the share usually swings. Missing prices mean “not ranked”, never last.</p>
      <div className="gk-try"><span>Drag the two lines to try other numbers. George's own stay at 20 and 40.</span><button type="button" className="linkish" disabled={join === 20 && stay === 40} onClick={() => { setJoin(20); setStay(40); }}>Back to George's</button></div>
      <div className="gk-strip" ref={bar}>
        <div className="gk-dots">{R.map((x, i) => <i key={x.r} className={"s-" + st[i]} title={`${x.r}: ${WORD[st[i]][0]}`} />)}</div>
        <span className="gk-zone j" style={{ width: (join / 60) * 100 + "%" }} /><span className="gk-zone s" style={{ left: (join / 60) * 100 + "%", width: ((stay - join) / 60) * 100 + "%" }} />
        <button type="button" className="gk-handle" style={{ left: (join / 60) * 100 + "%", "--s": -(join / 60) * 100 + "%" }} onPointerDown={drag("j")} onKeyDown={key("j")} role="slider" aria-label="Join line" aria-valuenow={join} aria-valuemin={5} aria-valuemax={55}><b>Joins in the top {join}</b></button>
        <button type="button" className="gk-handle low" style={{ left: (stay / 60) * 100 + "%", "--s": -(stay / 60) * 100 + "%" }} onPointerDown={drag("s")} onKeyDown={key("s")} role="slider" aria-label="Stay line" aria-valuenow={stay} aria-valuemin={10} aria-valuemax={60}><b>Stays until {stay}</b></button>
      </div>
      <div className="gk-keys"><span><i className="s-new" /> {n("new")} join</span><span><i className="s-held" /> {n("held") + n("stays")} stay</span><span><i className="s-leaves" /> {n("leaves")} leaves</span><span><i className="s-wait" /> {n("wait")} waits for results</span><span><i className="s-full" /> {n("full")} skipped, sector full</span></div>
      <ol className="gk-list">{list.map((r) => { const s = status(r, join, stay, open), [nm, sec] = NAMES[r]; return (
        <li key={r}><span className="gk-pos">{r}</span><b>{nm}</b><span className="m gk-sect">{sec}</span><span className="gk-bar"><i style={{ width: 100 - r * 1.35 + "%" }} /></span><span className={"gk-st " + WORD[s][1]}>{WORD[s][0]}</span></li>); })}</ol>
    </div>
  );
}
function FunnelOpen({ id }) {
  const f = FUNNELS[id], [on, setOn] = useState(true), [join, setJoin] = useState(20), [stay, setStay] = useState(40), max = f.steps.length - 1;
  const kept = R.filter((x) => ["held", "stays", "new"].includes(status(x.r, join, stay, on))).length;
  return (
    <div className="gk-open" style={{ "--c": TONE[id] }}>
      {f.check && <div className="gk-check"><span className={"gk-lamp" + (on ? " on" : "")} /><div><b>Market check: {on ? "on" : "off"}</b><span className="m"> {f.check[0]}{on ? "." : ": no longer true."}</span><p>{f.check[1]}</p></div>
        <button type="button" className="ghost bordered" onClick={() => setOn(!on)}>{on ? "Show it switched off" : "Show it switched on"}</button></div>}
      <div className={"gk-steps" + (f.check && !on ? " shut" : "")}>
        {f.steps.map(([nm, v, k], i) => <div key={nm} className={"gk-step" + (k ? " rank" : "")} style={{ width: `${100 - (i / max) * 42}%` }}>
          <span className="gk-no">{i ? i : <Icon n="users" size={14} />}</span><span className="gk-nm">{nm}{k && <em>new kind of step</em>}</span><b>{k && id === "strong" ? kept : v}</b></div>)}
      </div>
      {id === "strong" ? <RankStep open={on} join={join} setJoin={setJoin} stay={stay} setStay={setStay} /> : (
        <div className="gk-rank"><p className="gk-say">AI answers one question here: was there real news behind the fall? It never says whether the price will recover. At most 1 per sector. Several on the same day count as one bet.</p>
          <ol className="gk-list">
            {[["1", "Disney", "Communication", "4.1 moves", "Joins", "good"], ["2", "Nike", "Consumer Discretionary", "3.3 moves", "Joins", "good"], ["", "UnitedHealth", "Health Care", "5.0 moves", "Stopped: cut its forecast", "m"], ["", "Adobe", "Technology", "3.8 moves", "Stopped: results", "m"], ["", "Tesla", "Consumer Discretionary", "3.2 moves", "Stopped: recall", "m"]].map((r) => (
              <li key={r[1]}><span className="gk-pos">{r[0] || "–"}</span><b>{r[1]}</b><span className="m gk-sect">{r[2]}</span><span className="gk-bar"><i style={{ width: parseFloat(r[3]) * 19 + "%" }} /></span><span className={"gk-st " + r[5]}>{r[4]}</span></li>))}
          </ol></div>)}
    </div>
  );
}

// ---------------------------------------------------------------- 💸 the money: positions below feed ideas above
function Flow({ on, hot, setHot, show }) {
  const box = useRef(null), [W, setW] = useState(1040), [tip, setTip] = useState(null);
  useLayoutEffect(() => { const ro = new ResizeObserver(() => box.current && setW(box.current.clientWidth)); ro.observe(box.current); setW(box.current.clientWidth); return () => ro.disconnect(); }, []);
  const light = (b) => { setTip(b ? b.tip : null); setHot(b ? (b.lane && b.lane !== "cash" ? b.lane : b.key) : null); };
  useEffect(() => { light(null); }, [on]);         // the amounts changed: the last explanation is out of date
  const tall = W < 720;                      // phones: from left to right, so every label has room
  const plan = useMemo(() => {
    const dst = [];
    for (const p of ["etoro", "binance", "paper"]) {
      const total = SRC.filter((s) => s.at === p).reduce((a, s) => a + s.usd, 0); let used = 0;
      for (const l of Object.keys(LANES)) { const usd = IDEAS.filter((x) => x.lane === l && x.at === p && on[x.id]).reduce((a, x) => a + x.usd, 0), has = IDEAS.some((x) => x.lane === l && x.at === p);
        if (has) { dst.push({ id: l, at: p, name: LANES[l].dest, usd, lane: l }); used += usd; } }
      dst.push({ id: "cash-" + p, at: p, name: "Stays as cash", usd: total - used, lane: "cash" });
    }
    return dst;
  }, [on]);
  const L = tall ? 560 : W, D = tall ? W : 330, gap = tall ? 22 : 20, pad = tall ? 14 : 8, big0 = tall ? 8 : 24;
  const sum = SRC.reduce((a, s) => a + s.usd, 0);
  // every end gets room for its label, however small its amount: the scale shrinks until all of them fit
  const slot = tall ? 28 : 92;
  const place = (list, big, k) => { let at = pad, prev = null; const out = list.map((n) => { if (prev && prev !== n.at) at += big; prev = n.at; const w = n.usd ? Math.max(n.usd * k, 6) : 0, room = Math.max(w, slot);
    const o = { ...n, a: at + (room - w) / 2, w }; at += room + gap; return o; }); return [out, at - gap + pad]; };
  let k = L / sum; while (k > 0.001 && Math.max(place(SRC, big0, k)[1], place(plan, big0, k)[1]) > L) k *= 0.97;
  const src = place(SRC, big0, k)[0], dst = place(plan, big0, k)[0];
  const mid = ["etoro", "binance", "paper"].map((p) => { const s = src.filter((x) => x.at === p), w = s.reduce((a, x) => a + x.w, 0), c = (s[0].a + s[s.length - 1].a + s[s.length - 1].w) / 2; return { id: p, a: c - w / 2, w, name: PLATFORMS.find((q) => q.id === p).name, usd: s.reduce((a, x) => a + x.usd, 0) }; });
  // d = depth: sources at the foot (or left), ideas at the head (or right)
  const y0 = tall ? 88 : D - 58, y1 = tall ? D * 0.5 - 7 : D / 2 + 9, y1b = tall ? D * 0.5 + 7 : D / 2 - 9, y2 = tall ? D - 118 : 62;
  const P = (a, d) => (tall ? `${d} ${a}` : `${a} ${d}`);
  const band = (a0, a1, w0, w1, d0, d1) => { const m = (d0 + d1) / 2; return `M${P(a0, d0)} C${P(a0, m)} ${P(a1, m)} ${P(a1, d1)} L${P(a1 + w1, d1)} C${P(a1 + w1, m)} ${P(a0 + w0, m)} ${P(a0 + w0, d0)}Z`; };
  const line = (a0, a1, d0, d1) => { const m = (d0 + d1) / 2; return `M${P(a0, d0)} C${P(a0, m)} ${P(a1, m)} ${P(a1, d1)}`; };
  const bands = [];
  for (const m of mid) {
    let q = m.a; for (const s of src.filter((x) => x.at === m.id)) { bands.push({ key: s.id, at: m.id, d: band(s.a, q, s.w, s.w, y0, y1), l: line(s.a + s.w / 2, q + s.w / 2, y0, y1), c: s.act ? "var(--gold)" : TONE.cash, w: s.w, paper: m.id === "paper", tip: `${$(s.usd)} from ${s.act ? s.name : "cash on " + m.name}` }); q += s.w; }
    const ds = dst.filter((x) => x.at === m.id), all = ds.reduce((a, x) => a + x.w, 0) || 1; q = m.a;
    for (const t of ds) { const w = (t.w / all) * m.w; bands.push({ key: t.id, at: m.id, lane: t.lane, d: band(q, t.a, w, t.w, y1b, y2), l: line(q + w / 2, t.a + t.w / 2, y1b, y2), c: TONE[t.lane], w: t.w, paper: m.id === "paper", tip: t.lane === "cash" ? `${$(t.usd)} stays as cash on ${m.name}` : `${$(t.usd)} from ${m.name} into ${t.name}` }); q += w; }
  }
  const label = (n, d, side) => { const c = n.a + n.w / 2;
    return tall ? <text key={"t" + n.id} x={side === "src" ? d - 8 : d + 8} y={c} textAnchor={side === "src" ? "end" : "start"} className={"gk-lab" + (n.usd ? "" : " none")}><tspan x={side === "src" ? d - 8 : d + 8} dy="-2">{n.name}</tspan><tspan x={side === "src" ? d - 8 : d + 8} dy="15" className="v">{$(n.usd)}</tspan></text>
      : <text key={"t" + n.id} x={c} y={side === "src" ? d + 22 : d - 28} textAnchor="middle" className={"gk-lab" + (n.usd ? "" : " none")}><tspan x={c}>{n.name}</tspan><tspan x={c} dy="17" className="v">{$(n.usd)}</tspan></text>; };
  const bar = (n, d, c, k) => <rect key={k} rx="3" {...(tall ? { x: d - 4, y: n.a, width: 8, height: n.w } : { x: n.a, y: d - 4, width: n.w, height: 8 })} fill={c} />;
  const last = [...src, ...dst].reduce((m, n) => Math.max(m, n.a + Math.max(n.w, 20)), 0), h = tall ? Math.max(L, last + 16) : D;
  return (
    <div className="gk-flow" ref={box}>
      <svg width={W} height={h} viewBox={`0 0 ${W} ${h}`} role="img" aria-label="How the money moves from your positions and cash, through each platform, into the ideas">
        <defs><pattern id="gkh" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fff" opacity=".28" /><rect width="3.4" height="7" fill="#fff" /></pattern><mask id="gkm" maskUnits="userSpaceOnUse" x="0" y="0" width={W} height={h}><rect width={W} height={h} fill="url(#gkh)" /></mask></defs>
        {bands.map((b) => b.w > 0 && <g key={b.key} className={"gk-band" + (hot && hot !== b.key && hot !== b.lane ? " dim" : "")} tabIndex={0} role="button" aria-label={b.tip} onPointerEnter={(e) => { if (e.pointerType === "mouse") light(b); }} onPointerLeave={(e) => { if (e.pointerType === "mouse") light(null); }} onFocus={() => light(b)} onClick={() => { light(b); show(b.at); }}>
          <path d={b.d} fill={b.c} mask={b.paper ? "url(#gkm)" : undefined} />
          {b.w > 9 && [0, 1].map((i) => <circle key={i} r="2.6" className="gk-dot" fill={b.c}><animateMotion dur={5.5 + (b.w % 3) + "s"} begin={i * -2.9 + "s"} repeatCount="indefinite" path={b.l} /></circle>)}
        </g>)}
        {src.map((n) => bar(n, y0, n.act ? "var(--gold)" : TONE.cash, "s" + n.id))}{src.map((n) => label(n, y0, "src"))}
        {dst.map((n) => n.w > 0 && bar(n, y2, TONE[n.lane], "d" + n.id))}{dst.map((n) => label(n, y2, "dst"))}
        {mid.map((m) => tall ? <g key={m.id}><rect x={D * 0.5 - 13} y={m.a} width="26" height={m.w} rx="8" className="gk-plat" /><text className="gk-pn" transform={`translate(${D * 0.5 + 4.5} ${m.a + m.w / 2}) rotate(-90)`} textAnchor="middle">{m.name.replace(" account", "")}</text></g>
          : <g key={m.id}><rect x={m.a} y={D / 2 - 14} width={m.w} height="28" rx="9" className="gk-plat" /><text className="gk-pn" x={m.a + m.w / 2} y={D / 2 + 5} textAnchor="middle">{m.name}</text></g>)}
      </svg>
      <p className={"gk-tip" + (tip ? " told" : "")} role="status">{tip || (tall ? "Tap a band to see what it is and open its platform below." : "Point at a band to see what it is. Click it to open its platform below.")}</p>
    </div>
  );
}

// ---------------------------------------------------------------- waiting strategies
function Gauge({ now, steps, label, unit }) {
  const max = steps[steps.length - 1] * 1.12;
  return <div className="gk-gauge"><span className="gk-gl">{label}</span><div className="gk-track"><i style={{ width: (now / max) * 100 + "%" }} /><b style={{ left: (now / max) * 100 + "%" }}>−{now}%</b>{steps.map((s, i) => <span key={s} style={{ left: (s / max) * 100 + "%" }}><em>−{s}%</em></span>)}</div></div>;
}

function Platform({ p, mode, open, flip, hot, setHot, acc, setAcc }) {
  const val = p.value || p.rows.reduce((a, r) => a + r[1], 0), n = p.rows.length + (p.more || 0), acts = p.rows.filter((r) => r[7]).length;
  const pl = p.id === "paper" ? 720 : p.rows.reduce((a, r) => a + (r[1] - r[1] / (1 + r[2] / 100)), 0);
  return (
    <section id={"pf-" + p.id} className={"gk-pf" + (open ? " open" : "") + (!open && p.rows.some((r) => r[7] && r[7] === hot) ? " hot" : "")}>
      <button type="button" className="gk-pfh" aria-expanded={open} onClick={flip}>
        <Icon n={open ? "chevron-down" : "chevron-right"} size={18} />
        <span className="gk-pfn"><b>{p.name}</b><span className="m">{p.can}</span></span>
        <span className="gk-pfv"><b>{$(val + p.cash)}</b><span className="m">{n} position{n > 1 ? "s" : ""} · {$(p.cash)} cash</span></span>
        <span className={"gk-pfp " + (pl < 0 ? "bad" : "good")}>{pl > 0 ? "+" : ""}{$(pl)}</span>
        <span className={"gk-pfa" + (acts ? " some" : "")}>{acts ? (p.id === "paper" ? "1 change by George" : `${acts} suggestion${acts > 1 ? "s" : ""}`) : "Nothing to do"}</span>
      </button>
      {open && <ul className="gk-rows">{[...p.rows].sort((a, b) => !!b[7] - !!a[7]).map((r) => (
        <li key={r[0]} className={(r[7] ? "act" : "") + (hot && hot === r[7] ? " hot" : "")} onPointerEnter={(e) => e.pointerType === "mouse" && r[6] && setHot(r[7])} onPointerLeave={(e) => e.pointerType === "mouse" && setHot(null)}>
          <Mark t={r[0].slice(0, 2)} c={r[7] ? "var(--gold)" : "var(--t-slate)"} />
          <span className="gk-rn"><b>{r[0]}</b><span className="m">{r[3] ? r[3] : "Your own trade"}</span></span>
          <span className="gk-rv">{$(r[1])}<span className={r[2] < 0 ? "bad" : "good"}>{pc(r[2])}</span></span>
          <span className="gk-rw"><b>{r[4]}{r[7] && mode !== "ffs" && p.id !== "paper" ? "?" : ""}</b><span>{r[5]}</span></span>
          <span className="gk-ra">{!r[7] ? null : p.id === "paper" ? <span className="gk-done">George does this himself</span> : mode === "flotilla" ? <button type="button" className="ghost bordered">Open the ticket</button> : mode === "autopilot" ? acc[r[7]] ? <span className="gk-done">{acc[r[7]]} <button type="button" className="linkish" onClick={() => setAcc((a) => ({ ...a, [r[7]]: null }))}>Change</button></span> : <><button type="button" className="primary" onClick={() => setAcc((a) => ({ ...a, [r[7]]: "Accepted" }))}>Accept</button><button type="button" className="ghost bordered" onClick={() => setAcc((a) => ({ ...a, [r[7]]: "Rejected" }))}>Reject</button></> : <span className="gk-done"><Icon n="circle-check" size={15} /> {p.id === "binance" ? "Done 07:32" : "Set for 21:30"}</span>}</span>
        </li>))}{p.more && <li className="gk-moreli m">and {p.more} more, all “Keep”</li>}</ul>}
    </section>
  );
}

const Head = ({ icon, t, sub, open, flip }) => <button type="button" className="gk-sec" aria-expanded={open} onClick={flip}><Icon n={icon} size={18} /><h2>{t}</h2><span className="m">{sub}</span><Icon n={open ? "chevron-up" : "chevron-down"} size={18} /></button>;

function Page() {
  const [mode, setMode0] = useState(() => { try { return localStorage.getItem("gk_mode") || "flotilla"; } catch (e) { return "flotilla"; } }), setMode = (m) => { setMode0(m); try { localStorage.setItem("gk_mode", m); } catch (e) { /* private window */ } }, [acc, setAcc] = useState({}), [on, setOn] = useState(Object.fromEntries(IDEAS.map((x) => [x.id, true])));
  const [fun, setFun] = useState(new URLSearchParams(location.search).get("funnel")), [hot, setHot] = useState(null), [calls, setCalls] = useState({});
  const [sec, setSec] = useState({ ideas: true, flow: true, pos: true }), [pf, setPf] = useState({ etoro: true });
  const flip = (id) => setOn((o) => ({ ...o, [id]: !o[id] })), t = (k) => () => setSec((s) => ({ ...s, [k]: !s[k] }));
  const real = IDEAS.filter((x) => x.at !== "paper" && on[x.id]), pap = IDEAS.filter((x) => x.at === "paper" && on[x.id]), add = (l) => l.reduce((a, x) => a + x.usd, 0);
  const cash = 3900 + 1200 + 1800 + 920 - add(real);
  return (
    <div className="page trade gk">
      <p className="gk-eg">Mock-up with example data. Not real prices, positions or advice.</p>
      <div className="trtop"><h1>George</h1><div className="segwrap trmodewrap"><div className="seg trmodes" role="radiogroup" aria-label="How you sail">{MODES.map(([k, n, ic]) => <button key={k} type="button" role="radio" aria-checked={k === mode} className={k === mode ? "on" : ""} onClick={() => setMode(k)}><Icon n={ic} size={15} /> {n}</button>)}</div><div className="reason trmodewhy">{MODES.find((m) => m[0] === mode)[3]}</div></div></div>
      <div className="trhero"><GeorgeBot /><div className="trhero-t"><b>{real.length ? `${real.length} real-money idea${real.length > 1 ? "s" : ""} today, and 3 positions worth a look.` : "No real-money ideas chosen, and 3 positions worth a look."}</b><p>US shares are still in a rising market. Coins are not, so I'm buying none.</p><span className="lbl">Last look Tue, Jan 5, 07:30, on Monday's closing prices · next Wed, Jan 6, 07:30 · Bangkok time</span></div></div>

      <div className="gk-now"><div className="trmarkets">{[["US shares", "Rising", "low"], ["Coins", "Falling", "high"], ["Commodities", "Mixed", "flat"], ["Forex", "Mixed", "flat"]].map(([a, b, c]) => <span key={a} className="trchip">{a} <span className={"inpill " + c}>{b}</span></span>)}</div>
        <div className="gk-rocks"><Icon n="triangle-alert" size={16} /> <span><b>Rocks ahead:</b> US jobs report, Fri, Jan 8, 20:30</span></div></div>

      <Head icon="lightbulb" t="New ideas" sub={`${real.length} with real money · ${pap.length} on paper`} open={sec.ideas} flip={t("ideas")} />
      {sec.ideas && <div className="gk-lanes">
        {Object.entries(LANES).map(([id, l]) => (
          <section key={id} className={"gk-lane" + (hot === id ? " hot" : "")} style={{ "--c": TONE[id] }}>
            <div className="gk-lh"><span className="gk-li"><Icon n={l.icon} size={18} tone={false} /></span><div><h3>{l.name} <Money kind={l.money} /></h3><p className="m">{l.line}</p>{FUNNELS[id] && <MiniFunnel id={id} open={fun === id} onOpen={() => setFun(fun === id ? null : id)} />}</div></div>
            <div className="gk-cards">{IDEAS.filter((x) => x.lane === id).map((x) => <Card key={x.id} x={x} on={on[x.id]} flip={flip} mode={mode} hot={hot} setHot={setHot} acc={acc} setAcc={setAcc} call={calls[x.id]} setCall={(v) => setCalls((c) => ({ ...c, [x.id]: v }))} />)}</div>
            {fun === id && <FunnelOpen id={id} />}
          </section>))}
        <button type="button" className="gk-waith" aria-expanded={!!sec.wait} onClick={t("wait")}><Icon n={sec.wait ? "chevron-up" : "chevron-down"} size={16} /> <b>2 waiting</b> <span className="m">Panic buying, Coin unlocks</span></button>
        <div className={"gk-waitb" + (sec.wait ? " open" : "")}><section className="gk-lane wait"><div className="gk-lh"><span className="gk-li"><Icon n="cloud-lightning" size={18} tone={false} /></span><div><h3>Panic buying <Money kind="real" /></h3><p className="m">Buys in steps when others are selling in fear. The first share step also waits for the fear to start easing.</p></div></div>
          <div className="gk-gauges"><Gauge label="US shares, below their high" now={4} steps={[15, 25, 35]} /><Gauge label="Bitcoin, below its high" now={38} steps={[50, 60, 70]} /></div></section>
        <section className="gk-lane wait"><div className="gk-lh"><span className="gk-li"><Icon n="lock" size={18} tone={false} /></span><div><h3>Coin unlocks <span className="gk-money paper">Warning only</span></h3><p className="m">Says “don't buy” when a tenth or more of a coin's supply is about to be released. None in the next 30 days.</p></div></div></section></div>
      </div>}

      <Head icon="arrow-up-down" t="How the money moves" sub={real.length ? `${$(add(real))} into ${real.length} idea${real.length > 1 ? "s" : ""}, ${$(cash)} stays as cash` : `${$(cash)} stays as cash`} open={sec.flow} flip={t("flow")} />
      {sec.flow && <div className="gk-fw">
        <Flow on={on} hot={hot} setHot={setHot} show={(p) => { setSec((x) => ({ ...x, pos: true })); setPf((o) => ({ ...o, [p]: true })); }} />
        <div className="gk-foot"><span><i className="solid" /> Real money</span><span><i className="hatch" /> Paper, pretend money</span><span><i className="gold" /> Sold or trimmed</span><span className="gk-rest">Not part of today's plan: <b>$29,180</b>, 79% of your real money</span></div>
        <p className="m gk-note">{mode === "ffs" ? "George places these himself, inside your limits, and tells you after each order." : "Untick a real-money idea above and its money goes back to cash. Nothing moves until you confirm an order."} Paper runs by itself, so George's record stays honest.</p>
      </div>}

      <Head icon="layers" t="Your positions" sub="$37,000 on 3 platforms · 3 suggestions · prices at 07:30 today" open={sec.pos} flip={t("pos")} />
      {sec.pos && <div className="gk-pfs">{PLATFORMS.map((p) => <Platform key={p.id} p={p} mode={mode} open={!!pf[p.id]} flip={() => setPf((o) => ({ ...o, [p.id]: !o[p.id] }))} hot={hot} setHot={setHot} acc={acc} setAcc={setAcc} />)}</div>}
      <p className="m gk-note">No strategy here is proven. Paper results start counting once its rules are fixed. George describes which assets fit the rules; it is not financial advice.</p>
    </div>
  );
}
createRoot(document.getElementById("root")).render(<Page />);
