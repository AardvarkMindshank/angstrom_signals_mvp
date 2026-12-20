import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { call } from "../../lib/service.js";
import { usd, moment, dayMonthOf } from "../../lib/format.js";
import { saveSettings, currentSettings } from "../../lib/account.js";
import { plan as makePlan, checks as makeChecks } from "../../lib/ticket.js";

// 🎫 The trade ticket (docs/design/trade.md; mock-up approved by Angus, 21 Dec 2026). One ticket for every way in:
// the Pro chart's "Take to Trade" (carrying its ladder), the asset page's "Trade now", the Watchlists rows, and each
// position in Watchlists › My positions and Trade Log › Open now (which open it on Manage / Close). The plan is worked
// out in lib/ticket.js from the server's context (service/trade_ticket.py) as the member changes it. This first
// version plans only: sending orders comes next, through one executor on the eToro demo first (trade.md section 7).

const priceText = (v) => { if (v == null || !isFinite(v)) return "—"; const a = Math.abs(v); const d = a >= 1000 ? 0 : a >= 100 ? 2 : a >= 1 ? 3 : 6;
  return v.toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d }); };
const num = (s) => { const t = String(s).trim().replace(/^\$/, ""); return /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(t) ? Number(t.replace(/,/g, "")) : /^\d*\.?\d+$/.test(t) ? Number(t) : NaN; };
// 🎫 The plan the Pro chart's ladder handed over: read once, then gone; ignored when older than 10 minutes, and every
// value checked (it sits in the browser, so it is never trusted as it is).
const stored = (key, price) => {
  let s = null;
  try { s = JSON.parse(sessionStorage.getItem(`mn_ticket_${key}`) || "null"); sessionStorage.removeItem(`mn_ticket_${key}`); } catch (e) { return null; }
  if (!s || typeof s !== "object" || !(Date.now() - Number(s.at) < 600000)) return null;
  const ok = (v) => typeof v === "number" && isFinite(v) && v > 0;
  const orders = Number.isInteger(s.orders) && s.orders >= 2 && s.orders <= 5 ? s.orders : null;
  const prices = Array.isArray(s.prices) && s.prices.length === orders && s.prices.every((v) => ok(v) && Math.abs(v / price - 1) <= 0.5) ? s.prices : null;
  return { side: ["long", "short"].includes(s.side) ? s.side : null, market: ["trending", "consolidating"].includes(s.market) ? s.market : null,
    place: ["moves", "fib"].includes(s.place) ? (prices ? "moves" : s.place) : null, orders, deepest: ok(s.deepest) && s.deepest <= 3 ? s.deepest : null, prices };
};

// A price box that keeps what is typed until it's a number, then hands it up
function PriceBox({ value, onChange, label }) {
  const [txt, setTxt] = useState(value == null ? "" : priceText(value));
  const focused = useRef(false);
  useEffect(() => { if (!focused.current) setTxt(value == null ? "" : priceText(value)); }, [value]);
  return <input type="text" inputMode="decimal" value={txt} aria-label={label} onFocus={() => { focused.current = true; }}
    onBlur={() => { focused.current = false; const n = num(txt); setTxt(n > 0 ? priceText(n) : value == null ? "" : priceText(value)); }}
    onChange={(e) => { setTxt(e.target.value); const n = num(e.target.value); if (n > 0) onChange(n); }} />;
}

// The daily price with the plan drawn on it: orders (dashed blue), safety exit (red), take-profit 1 (green), the
// average if every order fills (dotted), the loss and gain zones shaded at the right
function TicketChart({ ctx, p, held }) {
  const ref = useRef(null);
  const [W, setW] = useState(600);
  useLayoutEffect(() => { const el = ref.current; if (!el) return undefined; const ro = new ResizeObserver(() => setW(el.clientWidth || 600)); ro.observe(el); setW(el.clientWidth || 600); return () => ro.disconnect(); }, []);
  const c = (ctx.chart || {}).c || [], t = (ctx.chart || {}).t || [];
  const H = W < 480 ? 190 : 220, gut = 92, pw = W - gut, hx = pw * 0.74;
  const lines = [p.stop != null ? p.realStop ?? p.stop : null, p.tp1, p.avg, ...(p.rows || []).map((r) => r.price)].filter((v) => v > 0);
  const lo = Math.min(...c.slice(-60), ...lines), hi = Math.max(...c.slice(-60), ...lines), pad = (hi - lo) * 0.06 || hi * 0.01;
  const y = (v) => 6 + (hi + pad - v) / (hi - lo + 2 * pad) * (H - 28);
  const closes = c.slice(-60), x = (i) => 4 + i / Math.max(1, closes.length - 1) * (hx - 4);
  const x0 = x(closes.length - 1);
  const path = closes.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const stop = p.realStop ?? p.stop;
  const labels = [
    ...(p.tp1 ? [{ v: p.tp1, t: priceText(p.tp1), c: "var(--good)" }] : []),
    { v: ctx.price, t: `${T("Now")} ${priceText(ctx.price)}`, c: "var(--ang-text)", b: 1 },
    ...(held ? (p.avg ? [{ v: p.avg, t: `${T("Avg")} ${priceText(p.avg)}`, c: "var(--t-blue)" }] : []) : (p.rows || []).map((r, i) => ({ v: r.price, t: `${i + 1} · ${priceText(r.price)}`, c: "var(--t-blue)" }))),
    ...(stop ? [{ v: stop, t: priceText(stop), c: "var(--bad)" }] : []),
  ].map((l) => ({ ...l, ly: y(l.v) })).sort((a, b) => a.ly - b.ly);
  for (let i = 1; i < labels.length; i++) labels[i].ly = Math.max(labels[i].ly, labels[i - 1].ly + 14);
  const tick = (i) => t[t.length - closes.length + i];
  const ticks = (pw < 360 ? [Math.round(closes.length * 0.1), Math.round(closes.length * 0.7)] : [Math.round(closes.length * 0.1), Math.round(closes.length * 0.45), Math.round(closes.length * 0.85)]);
  const line = (v, col, dash, w = 1.5) => <line x1={x0} x2={pw} y1={y(v)} y2={y(v)} stroke={col} strokeWidth={w} strokeDasharray={dash || undefined} />;
  return (
    <div className="tk-chart" ref={ref}>
      <svg role="img" aria-label={T("Daily price with the plan's orders, safety exit and take profit")} style={{ height: H }} viewBox={`0 0 ${W} ${H}`}>
        {stop && p.avg && <rect x={hx} width={pw - hx} y={Math.min(y(p.avg), y(stop))} height={Math.abs(y(stop) - y(p.avg))} fill="var(--bad-bg)" />}
        {p.tp1 && p.avg && <rect x={hx} width={pw - hx} y={Math.min(y(p.tp1), y(p.avg))} height={Math.abs(y(p.avg) - y(p.tp1))} fill="var(--good-bg)" />}
        <line x1={hx} x2={hx} y1="0" y2={H - 18} stroke="var(--ang-border)" strokeDasharray="2 3" />
        {p.tp1 && line(p.tp1, "var(--good)")}{stop && line(stop, "var(--bad)")}{p.avg && line(p.avg, held ? "var(--t-blue)" : "var(--grey)", "2 3", 1.25)}
        {(p.rows || []).map((r, i) => <React.Fragment key={i}>{line(r.price, "var(--t-blue)", held ? "" : "5 4", 1.25)}</React.Fragment>)}
        <path d={path} fill="none" stroke="var(--ang-text)" strokeWidth="1.75" strokeLinejoin="round" />
        <circle cx={x(closes.length - 1)} cy={y(closes[closes.length - 1])} r="3.5" fill="var(--ang-text)" />
        {p.tp1 && <text x={pw - 4} y={y(p.tp1) - 5} fontSize="11" fontWeight="600" fill="var(--good)" textAnchor="end">{T("Take profit 1")}</text>}
        {stop && <text x={pw - 4} y={y(stop) - 5} fontSize="11" fontWeight="600" fill="var(--bad)" textAnchor="end">{T("Safety exit")}</text>}
        {labels.map((l, i) => <g key={i}><path d={`M${pw},${y(l.v)} L${pw + 4},${y(l.v)} L${pw + 9},${l.ly}`} fill="none" stroke={l.c} strokeWidth="1" />
          <text x={pw + 12} y={l.ly + 4} fontSize="11.5" fontWeight={l.b ? 700 : 600} fill={l.c}>{l.t}</text></g>)}
        {ticks.map((i) => tick(i) && <text key={i} x={x(i)} y={H - 4} fontSize="11" fill="var(--ang-muted)" textAnchor="middle">{dayMonthOf(tick(i) + "T12:00:00Z")}</text>)}
        <text x={(hx + pw) / 2} y={H - 4} fontSize="11" fill="var(--ang-muted)" textAnchor="middle">{held ? T("position") : T("plan")}</text>
      </svg>
      <div className="cap">{!held && <span><i style={{ borderColor: "var(--t-blue)", borderTopStyle: "dashed" }} />{T("Orders")}</span>}
        {stop && <span><i style={{ borderColor: "var(--bad)" }} />{T("Safety exit")}</span>}
        {p.tp1 && <span><i style={{ borderColor: "var(--good)" }} />{T("Take profit 1")}</span>}
        <span><i style={{ borderColor: held ? "var(--t-blue)" : "var(--grey)", borderTopStyle: "dotted" }} />{held ? T("Your average") : T("Average if all fill")}</span></div>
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

export default function TradeTicket({ assetKey, view: askedView }) {
  const [ctx, setCtx] = useState(undefined);
  const [ch, setCh] = useState(null);
  const [review, setReview] = useState(false);
  const [viewNew, setViewNew] = useState(askedView === "new");
  useEffect(() => {
    let live = true; setCtx(undefined);
    call(`/trade/context?${new URLSearchParams({ key: assetKey, lang })}`, { timeout: 60000 })
      .then((c) => {
        if (!live) return;
        setCtx(c);
        if (!c || !c.ok) return;
        const from = stored(assetKey, c.price) || {};
        const trending = String(c.regime || "").startsWith("trending");
        const pfs = c.platforms || [];
        const platform = from.platform || c.settings.platform || (pfs.find((x) => x.connected && x.orders) || pfs.find((x) => x.connected) || pfs[0] || {}).code;
        setCh({ fromLadder: !!from.prices, side: from.side || "long", style: "swing", market: from.market || (trending ? "trending" : "consolidating"),
          orders: from.orders || 3, place: from.place || "moves", deepest: from.deepest ?? null, prices: from.prices || [], stop: null, tp1: null,
          risk: c.settings.risk || "balanced", capital: c.settings.capital || null, platform, smaller: true });
      }).catch(() => live && setCtx({ ok: false, why: T("The trade ticket couldn't load just now. Please try again in a minute.") }));
    return () => { live = false; };
  }, [assetKey]);
  const p = useMemo(() => (ctx && ctx.ok && ch ? makePlan(ctx, ch) : null), [ctx, ch]);

  if (ctx === undefined || (ctx && ctx.ok && !ch)) return <div className="page"><div className="empty" style={{ height: 300 }}>{T("Loading…")}</div></div>;
  if (!ctx.ok) return <div className="page"><section className="card"><p className="sub">{ctx.why}</p></section></div>;
  const set = (k) => (v) => setCh((c) => ({ ...c, [k]: v, ...(k === "place" || k === "orders" || k === "market" || k === "side" || k === "style" ? { prices: [], stop: null, tp1: null } : {}) }));
  const pf = (ctx.platforms || []).find((x) => x.code === ch.platform) || {};
  const holding = (ctx.account || {}).holding || [];
  const head = (sub) => (
    <div className="tk-head"><h2>{ctx.name} <span className="m">{ctx.symbol}</span></h2><span className="price">{usd(ctx.price)}</span>
      <Tap className="tkbadge demo" tip={T("This first version plans the trade; sending the orders comes next, to the eToro demo first.")}>{T("Plan only")}</Tap>
      <span className="m sub2">{sub || T("Price as of {when}", { when: moment(ctx.price_at) })}</span></div>
  );

  if (holding.length && !viewNew) return <Manage ctx={ctx} holding={holding} head={head} onNew={() => setViewNew(true)} />;
  if (!p || !p.ok) return <div className="page"><section className="card">{head()}<p className="sub">{p && p.reason === "past_levels"
    ? T("The price is already past every Fibonacci level of the last move on that side. Pick another way to place the orders.")
    : p && p.reason === "no_swing" ? T("No recent swing to measure Fibonacci levels on. Pick another way to place the orders.") : T("No plan can be worked out for this asset just now.")}</p>
    <Seg value={ch.place} label={T("Place the orders")} onPick={set("place")} options={[["moves", T("Daily move"), "ruler"], ["fib", T("Fibonacci"), "layers"], ["single", T("One price"), "target"]]} /></section></div>;

  const crypto = ctx.kind === "crypto";
  const cks = makeChecks(ctx, p);
  const riskOptions = Object.entries(ctx.risk_levels || {}).map(([k, v]) => [k, `${{ cautious: T("Cautious"), balanced: T("Balanced"), bold: T("Adventurous") }[k]} ${v}%`]);
  const events = p.events.slice(0, 2), major = p.events.find((e) => e.major);
  const cfd = p.side === "short" && pf.code === "etoro";
  const checkFirst = (
    <div className="grp"><div className="lbl">{T("Check first")}</div>
      {!cks.length && <Insight icon="circle-check" tone="good">{T("Nothing blocks this plan.")}</Insight>}
      {cks.map(([tone, icon, what]) => <Insight key={what} icon={icon} tone={tone}>{
              what === "short_spot" ? T("Short isn't possible on {platform}: it's a spot account.", { platform: pf.name })
              : what === "too_close" ? <>{(p.rows.length > 1 ? T("{platform} keeps safety exits at least {pct}% from each order's price, so they sit from {near} to {far}, and the size is worked out on those (to be confirmed on the demo).", { platform: pf.name, pct: p.minPct, near: priceText(p.rows[0].stop), far: priceText(p.realStop) })
                : T("{platform} keeps safety exits at least {pct}% from the order's price, so it sits at {price}, and the size is worked out on that (to be confirmed on the demo).", { platform: pf.name, pct: p.minPct, price: priceText(p.realStop) }))}</>
              : what === "event" ? <><b>{major.name}</b> {T("on {when}, inside this trade's holding time.", { when: moment(major.at) })} {p.halve ? T("Your setting: go smaller, so the size is halved.") : ""}</>
              : what === "bad_stop" ? T("Your safety exit sits between the orders or on the wrong side: an order further out could only fill after it is hit. Put it past the deepest order.")
              : what === "bad_tp" ? T("Take profit 1 sits on the wrong side of the average entry, so the plan uses {price} instead. Put it past the average entry.", { price: priceText(p.tp1) })
              : what === "ahead" ? T("Order {n} is past today's price: a limit order there fills straight away, at about the market price.", { n: p.ahead + 1 })
              : what === "cfd" ? T("A short on eToro is a CFD, not the coin itself: it pays an overnight fee every night, weekends included. That fee isn't counted in this plan yet.")
              : what === "limits" ? <>{p.overLimit ? `${T("Over your limit: lower the risk setting or close something first.")} ` : ""}{T("Total at risk {before} → {after} of {limit}", { before: `${p.before.toFixed(1)}%`, after: `${p.after.toFixed(1)}%`, limit: `${p.limits.total_risk}%` })}
                {p.cAfter != null ? <>; {T("crypto (moves together) {before} → {after} of {limit}", { before: `${p.cBefore.toFixed(1)}%`, after: `${p.cAfter.toFixed(1)}%`, limit: `${p.limits.cluster_risk}%` })}</> : null}.</>
              : what === "cash" ? T("More than your free cash on {platform}.", { platform: pf.name })
              : what === "capped" ? T("The size is capped at 20% of your capital in one position.") : null}</Insight>)}
          </div>
  );

  return (
    <div className="page">
      <div className="tk-wrap">
        <div className="tk">
          <a className="linkish tk-backtop" href={`#asset/${assetKey}/chart`}>← {T("Back to the chart")}</a>
          {head()}
          <TicketChart ctx={ctx} p={p} />
          <div className="ins tk-phonechecks">{checkFirst}</div>
          <div className="tk-row"><span className="m">{T("Style")}</span>
            <div><Seg value={p.style} label={T("Style")} onPick={set("style")} options={[["day", T("Day"), null, T("Day trades come later: no signal has been tested on intraday prices yet.")], ["swing", T("Swing")], ["long", T("Long-term")]]} />
              <div className="reason">{p.style === "long" ? T("Measured on the weekly chart; months. A trailing exit only.") : T("Measured on the daily chart; days to weeks.")}</div></div></div>
          <div className="tk-row"><span className="m">{T("Side")}</span>
            <div><Seg value={p.side} label={T("Side")} onPick={set("side")} options={[["long", T("Long"), "trending-up"], ["short", T("Short"), "trending-down", pf.can_short === false ? T("Short isn't possible on a spot account.") : null]]} />
              {pf.can_short === false && <div className="reason">{T("Short isn't possible on a spot account: pick a platform that allows it.")}</div>}</div></div>
          <div className="tk-row"><span className="m">{T("Platform")}</span>
            <div className="plats">{(ctx.platforms || []).map((x) => (
              <button key={x.code} type="button" className={"plat" + (x.code === ch.platform ? " on" : "")} aria-pressed={x.code === ch.platform}
                onClick={() => { set("platform")(x.code); saveSettings({ trade_platforms: { ...(currentSettings().trade_platforms || {}), [ctx.kind]: x.code } }).catch(() => {}); }}>
                {x.code === ch.platform && <Icon n="star" size={14} />} {x.name}
                <span className="why">{x.connected ? (x.cash != null ? T("{cash} free", { cash: usd(x.cash) }) : T("connected")) : T("not connected")}{x.orders ? "" : ` · ${T("read only for now")}`}</span></button>))}
              {pf.note && <div className="reason" style={{ flexBasis: "100%" }}>{pf.note}</div>}</div></div>

          <div className="tk-sec">
            <h3><Icon n="layers" size={16} /> {p.rows.length > 1 ? T("Entry: {n} limit orders", { n: p.rows.length }) : T("Entry: one order")} <span className="m">{ch.fromLadder ? T("from the Pro chart's ladder · change any price") : T("worked out by the ladder engine · change any price")}</span></h3>
            <div className="tk-pick">
              <Seg value={ch.place} label={T("Place the orders")} onPick={set("place")} options={[["moves", T("Daily move"), "ruler"], ["fib", T("Fibonacci"), "layers", (ctx.swings || {})[p.side] ? null : T("No recent swing to measure Fibonacci levels on.")], ["single", T("One price"), "target"]]} />
              {ch.place !== "single" && <Seg value={String(ch.orders)} label={T("Orders")} onPick={(v) => set("orders")(Number(v))} options={["2", "3", "4", "5"].map((n) => [n, n])} />}
            </div>
            <div className="latscroll"><table className="lattbl lad">
              <thead><tr><th>{T("Order")}</th><th className="r">{T("Price")}</th><th className="r">{T("Share")}</th><th className="r">{T("Amount")}</th>{p.tooClose && <th className="r">{T("Safety exit")}</th>}<th className="r">{p.style === "long" ? T("Weekly moves") : T("Daily moves")}</th></tr></thead>
              <tbody>{p.rows.map((r, i) => (
                <tr key={i}><td>{T("Order {n}", { n: i + 1 })}</td>
                  <td className="r" data-l={T("Price")}><PriceBox value={r.price} label={T("Order {n} price", { n: i + 1 })} onChange={(v) => setCh((c) => { const prices = p.rows.map((x) => x.price); prices[i] = v; return { ...c, prices }; })} /></td>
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
                <tr><td><b className="bad">{T("Safety exit")}</b><span className="why">{{ deepest: T("Just past the deepest order"), swing: T("Past the last swing point"), weekly: T("3 weekly moves past your average"), yours: T("Your price") }[p.why]
                  }{p.tooClose ? ` · ${T("Closer than {platform} allows: each order's safety exit sits {pct}% from its own price (shown in the orders above), and the size is worked out on those.", { platform: pf.name, pct: p.minPct })}` : ""}</span></td>
                  <td className="r" data-l={T("Price")}><PriceBox value={p.stop} label={T("Safety exit price")} onChange={(v) => setCh((c) => ({ ...c, stop: v }))} /></td><td className="r" data-l={T("Share")}>{T("all")}</td></tr>
                {p.tp1 && <tr><td><b>{T("Take profit 1")}</b><span className="why">{T("{r}R from the average entry (R = the amount at risk)", { r: p.rr.toFixed(1) })}</span></td>
                  <td className="r" data-l={T("Price")}><PriceBox value={p.tp1} label={T("Take profit 1 price")} onChange={(v) => setCh((c) => ({ ...c, tp1: v }))} /></td><td className="r" data-l={T("Share")}>{T("a third")}</td></tr>}
                <tr><td><b>{T("The rest")}</b><span className="why">{p.style === "long" ? T("A trailing exit, by hand for now: once a week, move the safety exit to about 3 weekly moves behind the best close so far, only ever closer.") : T("A trailing exit, by hand for now: after take profit 1, move the safety exit to your average entry. Then once a day after the close, move it to 2.5 daily moves behind the best close so far, only ever closer.")}</span></td>
                  <td className="r" data-l={T("Price")}>{T("trails")}</td><td className="r" data-l={T("Share")}>{p.tp1 ? T("two thirds") : T("all")}</td></tr>
              </tbody></table></div>
          </div>

          <div className="tk-sec">
            <h3><Icon n="shield" size={16} /> {T("Size")} <span className="m">{T("from your risk setting")}</span></h3>
            <Seg value={ch.risk} label={T("Risk per trade")} onPick={(v) => { set("risk")(v); saveSettings({ trade_risk: v }).catch(() => {}); }} options={riskOptions} />
            <div className="figs">
              <div className="fig"><span className="m">{T("Total if all fill")}</span><span className="v">{usd(p.total)}</span></div>
              <div className="fig"><span className="m">{T("Average entry")}</span><span className="v">{priceText(p.avg)}</span></div>
              <div className="fig"><span className="m">{T("Loss at the safety exit")}</span><span className="v bad">{p.loss != null ? `−${usd(p.loss)}` : "—"}</span></div>
              <div className="fig"><span className="m">{T("Take profit 1 (on the third sold)")}</span><span className="v good">{p.gain1 != null ? `+${usd(p.gain1)}` : "—"}</span></div>
            </div>
            <p className="reason">{p.capital ? T("Sized from the average entry down to the safety exit, after costs, on {capital} trading capital.", { capital: usd(p.capital) }) : T("Connect a platform or set your trading capital to size the trade.")}
              {p.halve ? ` ${T("Halved because {event} falls inside the holding time.", { event: major.name })}` : ""}{p.capped ? ` ${T("Capped at 20% of your capital in one position.")}` : ""}</p>
            <div className={"lev" + (p.needsMore > 0 ? " bad" : "")}><b><Icon n={p.needsMore > 0 ? "triangle-exclamation-point" : "check"} size={15} /> {p.needsMore > 0 ? T("More than your free cash") : cfd ? T("No leverage, but a CFD") : T("No leverage")}</b>
              <span className="reason">{p.cash == null ? T("Your free cash on {platform} isn't known yet: it shows after the next sync.", { platform: pf.name }) : p.needsMore > 0
                ? T("Needs {more} more than the {cash} free on {platform}. Lower the risk setting rather than add leverage.", { more: usd(p.needsMore), cash: usd(p.cash), platform: pf.name })
                : T("Uses {total} of your {cash} free on {platform}.", { total: usd(p.total), cash: usd(p.cash), platform: pf.name })}</span></div>
          </div>

          <div className="tk-go">
            <button type="button" className="primary" onClick={() => setReview(true)} disabled={!p.shortOk || !p.total || p.overLimit || p.badStop || p.badTp || p.needsMore > 0}><Icon n="check" size={16} /> {T("Review the order")}</button>
            <a className="ghost back" href={`#asset/${assetKey}/chart`} title={T("Back to the chart")} aria-label={T("Back to the chart")}><Icon n="chart-line" size={16} /> <span className="segt">{T("Back to the chart")}</span></a>
          </div>
        </div>

        <aside className="ins" aria-label={T("Insights")}>
          <h3><Icon n="sparkles" size={16} /> {T("Insights")}</h3>
          <div className="tk-deskchecks">{checkFirst}</div>
          <div className="grp"><div className="lbl">{T("The plan")}</div>
            {p.rr && p.breakEven != null && <Insight icon="target">{T("Take profit 1 is {rr} times the risk away, and a third sells there. After {platform}'s fees, a trade that ended fully at either take profit 1 or the safety exit would need to win {be} of the time to break even. The trailing rest is what pays for the losing trades.", { rr: p.rr.toFixed(1), platform: pf.name, be: `${Math.round(p.breakEven * 100)}%` })}</Insight>}
            <Insight icon="ruler">{T("Safety exit {n} from the average entry.", { n: `${p.stopMoves.toFixed(1)} ${p.style === "long" ? T("weekly moves") : T("daily moves")}` })}
              {p.stopMoves < 1 ? ` ${T("Inside ordinary daily noise: an ordinary day could reach it.")}` : ""}</Insight>
            {p.fees != null && (p.feesKnown ? <Insight icon="receipt">{T("Costs about {fees} in {platform} fees (in and out), already counted in the size: {r} of the amount at risk.", { fees: usd(p.fees), platform: pf.name, r: `${Math.round((p.costR || 0) * 100)}%` })}</Insight>
              : <Insight icon="receipt" tone="warn">{T("Spread and overnight fees on {platform} aren't counted in this plan yet.", { platform: pf.name })}</Insight>)}
            {crypto && <Insight icon="hourglass">{T("Weekends: crypto books are thin, and a price can jump through the safety exit. The loss could then be bigger than planned.")}</Insight>}
            {!crypto && ctx.kind === "equity" && <Insight icon="hourglass">{T("Shares can open past the safety exit after a night or a weekend, and fill there.")}</Insight>}
          </div>
          <div className="grp"><div className="lbl">{T("Background")}</div>
            {[["trend", "trending-up", T("Trend")], ["stretch", "target", T("Stretch")], ["flow", "audio-lines", T("Flow")]].map(([k, icon, name]) => {
              const v = (ctx.readings || {})[k];
              if (v == null) return null;
              const against = k !== "stretch" && v * (p.side === "long" ? 1 : -1) <= -20;
              return <Insight key={k} icon={icon} tone={against ? "warn" : undefined} tested={T("Shown, not tested")}><b>{name} {v > 0 ? "+" : ""}{Math.round(v)}</b> ({word(v)}){against ? ` · ${T("against this trade")}` : ""}</Insight>;
            })}
            {events.length > 1 && <Insight icon="calendar">{T("Next: {event} on {when}.", { event: events[1].name, when: moment(events[1].at) })}</Insight>}
          </div>
        </aside>
      </div>
      {review && <Review ctx={ctx} p={p} pf={pf} onClose={() => setReview(false)} />}
    </div>
  );
}

// The exact orders the plan would send, before anything is sent
function Review({ ctx, p, pf, onClose }) {
  useEffect(() => { const k = (e) => { if (e.key === "Escape") onClose(); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  const buy = p.side === "long" ? T("Buy") : T("Sell short");
  return (
    <div className="tk-dim" role="dialog" aria-modal="true" aria-label={T("Review the order")} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="tk-modal">
        <div className="bar"><h2 style={{ margin: 0 }}>{T("Review the order")}</h2><button type="button" className="ghost icon" style={{ marginLeft: "auto" }} onClick={onClose} aria-label={T("Close")}>✕</button></div>
        <p className="sub" style={{ margin: 0 }}>{T("{platform} · {asset} · {style}", { platform: pf.name, asset: `${ctx.name} (${ctx.symbol})`, style: p.style === "long" ? T("Long-term") : T("Swing") })}</p>
        <ol className="tk-orders">
          {p.rows.map((r, i) => <li key={i}>{T("{buy} {amount} at {price} (limit)", { buy, amount: usd(r.amount), price: priceText(r.price) })}</li>)}
          {p.tooClose ? p.rows.map((r, i) => <li key={"s" + i}>{T("Safety exit on order {n} at {price}", { n: i + 1, price: priceText(r.stop) })}</li>)
            : <li>{T("Safety exit at {price} on every order", { price: priceText(p.stop) })}</li>}
          {p.tp1 && <li>{p.rows.length > 1 ? T("Take profit 1 at {price}: {platform} can't sell part of a position at a price. Set it on order 2, or close a third by hand when it's reached.", { price: priceText(p.tp1), platform: pf.name })
            : T("Take profit 1 at {price}: close a third by hand when it's reached.", { price: priceText(p.tp1) })}</li>}
        </ol>
        <p className="reason">{T("If every order fills: {total} in all, average {avg}, at most {loss} lost at the safety exit after costs.", { total: usd(p.total), avg: priceText(p.avg), loss: usd(p.loss) })}</p>
        {pf.code === "etoro" && <p className="reason">{T("On eToro the safety exit is called Stop Loss.")}</p>}
        <p className="reason">{T("Check {platform}'s live price first: this plan uses the last daily close. If the price is already past order 1, that order fills straight away.", { platform: pf.name })}</p>
        <p className="note">{T("Sending orders comes next: first to the eToro demo, through one locked-down service that holds the trading key, with a two-step code for every order. Nothing is sent from this version.")}</p>
        <div className="tk-go"><button type="button" className="primary" disabled><Icon n="send" size={16} /> {T("Send to {platform}", { platform: pf.name })}</button>
          <button type="button" className="ghost" onClick={onClose}>{T("Back to the plan")}</button></div>
      </div>
    </div>
  );
}

// Manage and close a position you hold (one or more positions in this asset, on any connected platform)
function Manage({ ctx, holding, head, onNew }) {
  const value = holding.reduce((a, h) => a + (h.value || 0), 0), inv = holding.reduce((a, h) => a + (h.invested || 0), 0);
  const units = holding.reduce((a, h) => a + (h.units || 0), 0);
  const avg = units ? holding.reduce((a, h) => a + (h.entry || 0) * (h.units || 0), 0) / units : null;
  const stops = holding.map((h) => h.stop).filter(Boolean);
  const long = holding.every((h) => h.direction !== "short"), sign = long ? 1 : -1;
  const stop = stops.length ? (long ? Math.max(...stops) : Math.min(...stops)) : null;
  // per position: a position with no safety exit counts at its full value (as the server counts it)
  const risk = holding.reduce((a, h) => a + (h.stop ? Math.max(0, (h.direction === "short" ? h.stop - ctx.price : ctx.price - h.stop) * (h.units || 0)) : (h.value || 0)), 0);
  const firstRisk = holding.every((h) => h.stop && h.entry) ? holding.reduce((a, h) => a + Math.abs(h.entry - h.stop) * (h.units || 0), 0) : null;
  const pnl = holding.reduce((a, h) => a + (h.pnl ?? ((h.value || 0) - (h.invested || 0))), 0);
  const inR = firstRisk ? pnl / firstRisk : null;
  const missing = holding.filter((h) => !h.stop).length;
  const p = { rows: [], avg, stop: missing ? null : stop, realStop: missing ? null : stop, tp1: null };
  const first = holding.map((h) => h.opened_at).filter(Boolean).sort()[0];
  return (
    <div className="page"><div className="tk-wrap one"><div className="tk">
      {head(T("open since {when}", { when: moment(first) }))}
      <TicketChart ctx={ctx} p={p} held />
      <div className="figs">
        <div className="fig"><span className="m">{T("Holding")}</span><span className="v">{usd(value)}</span></div>
        <div className="fig"><span className="m">{T("Profit or loss")}</span><span className={"v " + (value - inv >= 0 ? "good" : "bad")}>{inv ? `${value - inv >= 0 ? "+" : ""}${((value / inv - 1) * 100).toFixed(1)}%` : "—"}</span></div>
        <div className="fig"><span className="m">{T("In R")}</span><span className="v">{inR != null ? `${inR >= 0 ? "+" : ""}${inR.toFixed(2)}R` : "—"}</span></div>
        <div className="fig"><span className="m">{T("At risk now")}</span><span className={"v " + (missing ? "bad" : "")}>{usd(risk)}</span>{missing > 0 && <span className="m bad">{T("No safety exit on {n} of {all}: counted at full value", { n: missing, all: holding.length })}</span>}</div>
      </div>
      <div className="tk-sec">
        <h3><Icon n="layers" size={16} /> {T("Your positions")}</h3>
        <div className="latscroll"><table className="lattbl cards">
          <thead><tr><th>{T("Position")}</th><th className="r">{T("Entry")}</th><th className="r">{T("Value")}</th><th className="r">{T("Safety exit")}</th><th>{T("Platform")}</th></tr></thead>
          <tbody>{holding.map((h, i) => <tr key={i}><td>{h.direction === "short" ? T("Short") : T("Long")}{h.leverage > 1 ? ` · ${h.leverage}×` : ""}</td>
            <td className="r" data-l={T("Entry")}>{priceText(h.entry)}</td><td className="r" data-l={T("Value")}>{usd(h.value)}</td>
            <td className="r" data-l={T("Safety exit")}><div className="tk-stopcell">{h.stop ? priceText(h.stop) : <span className="bad b">{T("No safety exit")}</span>}
              <button type="button" className="rowact" disabled title={T("Changing orders comes next, with sending orders.")}>{T("Move closer")}</button></div></td>
            <td data-l={T("Platform")}>{{ etoro: "eToro", binance: "Binance", coinbase: "Coinbase" }[h.platform] || h.platform}</td></tr>)}</tbody>
        </table></div>
        <p className="reason">{T("The safety exit only ever moves closer: further away would count as a new trade against your limits.")} {T("Changing orders comes next, with sending orders.")}</p>
      </div>
      <div className="tk-sec">
        <h3><Icon n="log-out" size={16} /> {T("Close")}</h3>
        <Seg value="all" label={T("Close")} onPick={() => {}} disabled={T("Closing and changing orders come next, with sending orders.")} options={[["all", T("All")], ["part", T("Part")], ["steps", T("In steps")]]} />
        <p className="reason">{(ctx.account || {}).at ? T("Closing and changing orders come next, with sending orders. For now, positions show as at the last sync {when}.", { when: moment(ctx.account.at) })
          : T("Closing and changing orders come next, with sending orders. These positions haven't synced from the platform yet.")}</p>
        <div className="tk-go"><button type="button" className="primary" disabled><Icon n="check" size={16} /> {T("Review the close")}</button>
          <button type="button" className="ghost" onClick={onNew}>{T("Plan a new trade in it")}</button></div>
      </div>
    </div></div></div>
  );
}
