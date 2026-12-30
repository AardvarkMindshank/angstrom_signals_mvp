// Drawing for Angus: George's settings, on the page they belong to. Invented ideas and money.
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import "@web/style.css";
import "@web/pages/trade/george.css";
import "./set.css";
import { applyTheme } from "@web/lib/theme.js";
import Icon from "@web/components/Icon.jsx";
import { DATA, PRESETS, RANGE, SAME, fit, fix, nameOf } from "./rules.js";

const $ = (v) => "$" + Math.round(v).toLocaleString("en-US"), pc = (v) => `${v}%`, NAME = { cautious: "Cautious", balanced: "Balanced", bold: "Bold" };
const COL = { cautious: "var(--t-teal, #0f8a80)", balanced: "var(--t-blue, #1d4ed8)", bold: "var(--t-violet, #7c3aed)" };
const SAY = { cautious: "Smaller ideas, steadiest first.", balanced: "Room for a winner to matter.", bold: "Big ideas, big swings both ways." };
const FIRST = [["steady", "Steadiest", "Nearest safety exit first"], ["strong", "Strongest case", "Highest score first"]];
const ROCKS = [["wait", "Wait", "No new swing ideas in the 24 hours before a Fed, inflation or jobs release"], ["half", "Half size", "New swing ideas at half size in the 24 hours before one"], ["carry", "Carry on", "No change"]];
const BUYS = [["one", "One price", "All at the price now"], ["moves", "Daily moves", "Orders a daily move apart, below the price"], ["fib", "Fibonacci", "Orders at the Fibonacci levels below the price"]];
const SELL = [["third", "Sell a third", "A third is sold at twice the risk, the rest trails"], ["trail", "Trail only", "Nothing is sold early: the safety exit follows the price"]];

function Pick({ label, value, options, onPick, pic }) {
  const o = options.find((x) => x[0] === value);
  return <div className="gs-pick"><h4>{label}</h4><div className={"gs-opts n" + options.length} role="radiogroup" aria-label={label}>{options.map(([k, n]) => <button key={k} type="button" role="radio" aria-checked={k === value} className={k === value ? "on" : ""} onClick={() => onPick(k)}>{pic && pic(k)}<b>{n}</b></button>)}</div><p className="ge-note">{o[2]}</p></div>;
}
function Slide({ k, s, name, say, put, note }) {
  const [a, b, step] = RANGE[k](s), v = s[k], full = { loss: 2, total: 10, group: 6, hold: 30, brake: 10 }[k], x = (n) => `${n / full * 100}%`;
  return <label className="gs-slide"><span><b>{name}</b><output>{pc(v)} <small>{$(v / 100 * DATA.money)}</small></output></span>
    <span className="gs-rail" style={{ "--x": x(v), "--a": x(a), "--b": x(b) }}><i className="no" /><i className="fill" />{Object.entries(PRESETS).map(([q, p]) => <i key={q} className="tick" style={{ left: x(p[k]), "--c": COL[q] }} title={`${NAME[q]}: ${pc(p[k])}`} />)}
      <input type="range" min={0} max={full} step={step} value={v} aria-label={name} aria-valuetext={`${pc(v)}, ${$(v / 100 * DATA.money)}`} onChange={(e) => put(k, Math.min(b, Math.max(a, Number(e.target.value))), Number(e.target.value) < a ? "low" : Number(e.target.value) > b ? "high" : null)} /></span><small className={note ? "gs-no" : "ge-note"} role={note ? "status" : undefined}>{note || say}</small></label>;
}
function Fold({ id, icon, title, sum, custom, open, onOpen, onReset, children }) {
  return <section className={"gs-sec" + (open ? " open" : "")}><button type="button" className="gs-h" aria-expanded={open} onClick={() => onOpen(open ? null : id)}><Icon n={icon} size={20} tone={false} /><span><b>{title}{custom && <em>Changed</em>}</b><small>{sum}</small></span><Icon n={open ? "chevron-up" : "chevron-down"} size={18} tone={false} /></button>{open && <div className="gs-b">{children}{onReset && <button type="button" className={"linkish gs-re" + (custom ? "" : " hid")} disabled={!custom} onClick={onReset}>Put this section back</button>}</div>}</section>;
}
const Down = ({ k }) => <svg viewBox="0 0 60 26" aria-hidden="true">{k === "one" ? <path d="M6 13H54" /> : (k === "moves" ? [5, 13, 21] : [4, 10, 22]).map((y, i) => <path key={y} d={`M${6 + i * 9} ${y}H54`} />)}</svg>;
const Up = ({ k }) => <svg viewBox="0 0 60 26" aria-hidden="true"><path d="M3 23 16 13 24 17 38 6 46 10 57 3" className="p" />{k === "third" && <circle cx="38" cy="6" r="4" />}<path d="M3 25 18 21 30 19 44 14 57 9" className="t" /></svg>;

const heldOf = (now) => DATA.holds.map((h) => ({ ...h, usd: h.share / 100 * DATA.money - ((now.sales.find((x) => x.name === h.name) || {}).usd || 0) }));
const Bar = (now) => <>{heldOf(now).map((h) => <i key={h.name} className="have" style={{ flexGrow: h.usd }}><span>{h.name}</span></i>)}{now.on.map((i) => <i key={i.name} className={i.market} style={{ flexGrow: i.usd }}><span>{i.name}</span></i>)}<i className="cash" style={{ flexGrow: Math.max(1, now.free) }}><span>Cash</span></i></>;
// The same ideas under the new settings: each block is money, and what doesn't fit stays in the row, pale
function Preview({ now, was, s }) {
  const used = now.on.reduce((a, i) => a + i.usd, 0), lim = s.total / 100 * DATA.money;
  return <div className="gs-pre" aria-live="polite">
    <div className="gs-nums"><div><small>Ideas that fit</small><b>{now.on.length}<em> of {now.list.length}</em></b><small>{was.on.length === now.on.length ? "same as now" : `was ${was.on.length}`}</small></div><div><small>Money in new ideas</small><b>{$(used)}</b><small>{Math.round(used / DATA.money * 100)}% of your money</small></div><div><small>If every safety exit is hit</small><b className="bad">−{$(now.at)}</b><small>limit {$(lim)}</small></div></div>
    <p className="gs-gap">A sudden jump past an exit can cost more.</p>
    <div className="gs-money" role="img" aria-label="Where your money would be">{Bar(now)}</div>
    <p className="gs-key"><i className="have" />You hold <i className="equity" />Equity ideas <i className="crypto" />Crypto ideas <i className="cash" />Cash</p>
    <p className="gs-say">{now.sales.length ? <><Icon n="briefcase" size={16} tone={false} /><span><b>Adds a part sale:</b> {now.sales.map((h) => `${h.name} from ${h.share}% to ${s.hold}% of your money, about ${$(h.usd)}`).join("; ")}.</span></> : <><Icon n="circle-check" size={16} tone={false} /><span>Nothing you hold is over your largest holding.</span></>}</p>
  </div>;
}

function Settings({ saved, onSave, onClose }) {
  const [s, setS] = useState(saved), [open, setOpen] = useState(new URLSearchParams(location.search).get("open")), at = nameOf(s), [from, setFrom] = useState(nameOf(saved) || "balanced"), now = fit(s, DATA), was = fit(saved, DATA);
  const [note, setNote] = useState({}), put = (k, v, hit) => { const o = fix({ ...s, [k]: v }), n = {};
    if (hit === "low" && k === "total") n.total = `✕ Needs ${pc(o.total)}: three times the loss per idea`; if (hit && k === "group") n.group = hit === "low" ? `✕ Needs ${pc(o.group)}: the loss on one idea` : `✕ Can't be more than ${pc(o.group)}`;
    for (const q of ["total", "group"]) if (q !== k && o[q] !== s[q]) n[q] = `Moved from ${pc(s[q])} to ${pc(o[q])} to stay possible`;
    setNote(n); setS(o); }, pick = (k) => { setFrom(k); setNote({}); setS((o) => ({ ...o, ...PRESETS[k] })); }, undo = (...ks) => { setNote({}); setS((o) => fix({ ...o, ...Object.fromEntries(ks.map((k) => [k, PRESETS[from][k] ?? SAME[k]])) })); }, diff = (...ks) => ks.some((k) => (PRESETS[from][k] ?? SAME[k]) !== s[k]);
  const same = JSON.stringify(s) === JSON.stringify(saved), two = s.equity !== s.crypto, F = (id) => ({ id, open: open === id, onOpen: setOpen });
  return <section className="gk-drop gs" aria-label="George's settings">
    <div className="gk-top"><div><h3>George's settings</h3><p>What you choose here sets the size of George's ideas, which ones fit and when he sells some.</p></div><button type="button" className="gk-ib" aria-label="Close settings" onClick={onClose}><Icon n="x" size={20} tone={false} /></button></div>
    <div className="gs-two"><div>
      <div className="gs-cards" role="radiogroup" aria-label="Risk appetite">{Object.entries(PRESETS).map(([k, p]) => <button key={k} type="button" role="radio" aria-checked={at === k} className={at === k ? "on" : ""} style={{ "--c": COL[k] }} onClick={() => pick(k)}>
        <svg viewBox="0 0 90 44" preserveAspectRatio="xMinYMax meet" aria-hidden="true">{[0, 1, 2, 3, 4, 5].slice(0, k === "bold" ? 5 : 6).map((i) => { const h = p.loss * 20 + 2, w = 11; return <rect key={i} x={3 + i * 15} y={42 - h} width={w} height={h} rx="3" />; })}</svg>
        <b>{NAME[k]}</b><span>{pc(p.loss)} an idea</span><small>{SAY[k]}</small></button>)}</div>
      <p className="gs-at">{at ? <span className="ge-note">{SAME_AS(s) ? "A bar is what one idea can lose." : `${NAME[at]}, with your own markets or buying.`}</span> : <><span><b>Custom</b>, started from {NAME[from]}.</span> <button type="button" className="linkish" onClick={() => pick(from)}>Back to {NAME[from]}</button></>}</p>
      <Fold {...F("risk")} onReset={() => undo("loss", "total", "group", "hold", "brake")} icon="gauge" title="Risk appetite" custom={diff("loss", "total", "group", "hold", "brake")} sum={`${pc(s.loss)} an idea · ${pc(s.total)} in total · ${pc(s.group)} in one group · largest holding ${pc(s.hold)}`}>
        <Slide k="loss" s={s} put={put} name="Loss per idea" say="What you lose if one idea hits its safety exit." />
        <Slide k="total" s={s} put={put} note={note.total} name="Most at risk in total" say="What you lose if every safety exit is hit. At least three times the loss per idea." />
        <Slide k="group" s={s} put={put} note={note.group} name="Most at risk in one group" say="All crypto together, or one equity sector: they tend to fall together." />
        <Slide k="hold" s={s} put={put} name="Largest holding" say={`George suggests selling some once a holding reaches ${Math.round(s.hold * 11) / 10}%. He never buys past ${Math.min(20, s.hold)}%.`} />
        <Slide k="brake" s={s} put={put} name="Slow down after losses of" say="Once closed trades lose this much in 30 days, new ideas are half size." />
        <p className="gs-key">Marks: <i style={{ background: COL.cautious }} />Cautious <i style={{ background: COL.balanced }} />Balanced <i style={{ background: COL.bold }} />Bold</p></Fold>
      <Fold {...F("looks")} onReset={() => undo("equity", "crypto", "first", "rocks")} icon="telescope" title="What George looks at" custom={diff("equity", "crypto", "first", "rocks")} sum={`${s.equity && s.crypto ? "Equities and crypto" : s.equity ? "Equities" : "Crypto"} · ${FIRST.find((x) => x[0] === s.first)[1].toLowerCase()} first · big releases: ${ROCKS.find((x) => x[0] === s.rocks)[1].toLowerCase()}`}>
        <div className="gs-pick"><h4>New ideas from</h4><div className="gs-opts n2">{[["equity", "Equities", "landmark"], ["crypto", "Crypto", "bitcoin"]].map(([k, n, i]) => <button key={k} type="button" aria-pressed={s[k]} disabled={two && s[k]} title={two && s[k] ? "George needs at least one market" : undefined} className={s[k] ? "on" : ""} onClick={() => put(k, !s[k])}><Icon n={i} size={20} tone={false} /><b>{n}</b></button>)}</div><p className="ge-note">{two ? "George needs at least one market. " : ""}What you already hold is always checked.</p></div>
        <Pick label="Which ideas come first" value={s.first} options={FIRST} onPick={(v) => put("first", v)} />
        <Pick label="Before big releases" value={s.rocks} options={ROCKS} onPick={(v) => put("rocks", v)} /></Fold>
      <Fold {...F("trade")} onReset={() => undo("buys", "orders", "sell")} icon="chart-candlestick" title="How George trades" custom={diff("buys", "orders", "sell")} sum={`Buys: ${BUYS.find((x) => x[0] === s.buys)[1].replace(/^[OD]/, (c) => c.toLowerCase())}${s.buys === "one" ? "" : `, ${s.orders} orders`} · swings: ${SELL.find((x) => x[0] === s.sell)[1].toLowerCase()}`}>
        <Pick label="How George buys" value={s.buys} options={BUYS} onPick={(v) => put("buys", v)} pic={(k) => <Down k={k} />} />
        <div className={"gs-pick" + (s.buys === "one" ? " off" : "")}><h4>Orders</h4><div className="gs-opts n4 low">{[2, 3, 4, 5].map((n) => <button key={n} type="button" disabled={s.buys === "one"} aria-pressed={s.orders === n} className={s.orders === n && s.buys !== "one" ? "on" : ""} onClick={() => put("orders", n)}><b>{n}</b></button>)}</div></div>
        <Pick label="How swings are sold" value={s.sell} options={SELL} onPick={(v) => put("sell", v)} pic={(k) => <Up k={k} />} />
        <p className="ge-note gs-ap">Applies to trades bought after you change it. You can still change any plan yourself.</p></Fold>
      <Fold {...F("later")} icon="hourglass" title="Not yet" sum="Shorts, platforms, style split, alerts"><ul className="gs-later">
        <li><b>Shorts</b> no short funnel for George to read yet.</li><li><b>Where you trade</b> you decide after using the page.</li><li><b>Split between day, swing and long-term</b> needs more than one funnel for each style.</li><li><b>Alerts</b> George only checks while this page is open.</li><li><b>Daily and weekly loss limits</b> need George to send orders.</li></ul></Fold>
    </div><div className="gs-side"><h4>What it does to today's ideas</h4><Preview now={now} was={was} s={s} />
      <ul className="gs-list">{now.list.map((i) => <li key={i.name} className={i.why ? "off" : ""}><Icon n={i.why ? "minus" : "check"} size={16} tone={false} /><b>{i.name}</b><span>{i.why ? { total: "over your total", group: `over your ${i.group.toLowerCase()} limit`, cash: "not enough cash" }[i.why] : `${$(i.usd)}, could lose ${$(i.loss)}`}</span></li>)}</ul></div></div>
    <div className="gk-btns gs-do"><p aria-hidden="true"><span className="gs-strip">{Bar(now)}</span><b>{now.on.length} fit · −{$(now.at)}</b></p><button type="button" className="ghost bordered" onClick={onClose}>Cancel</button><button type="button" className="primary" disabled={same} onClick={() => onSave(s)}>Save</button></div>
  </section>;
}

const SAME_AS = (s) => Object.keys(SAME).every((k) => s[k] === SAME[k] || (k === "orders" && s.buys === "one"));
function Page() {
  const q = new URLSearchParams(location.search), [s, setS] = useState({ ...PRESETS.balanced, ...SAME }), [on, setOn] = useState(!q.get("shut")), r = fit(s, DATA);
  return <div className="shell"><main className="main"><div className="page trade"><div className="tk trfront ge"><div className="trtop"><h1>Trade</h1></div>
    <p className="gs-draw"><b>Drawing.</b> The ideas and money are made up. Everything on it can be tapped.</p>
    <div className="gk-hero"><p><b>{r.on.length} new ideas fit your money.</b><span className="ge-note">Signals read today at 04:10.</span></p>
      <button type="button" className="gs-open" aria-expanded={on} onClick={() => setOn(!on)}><Icon n="sliders-horizontal" size={20} tone={false} /><span><b>George's settings</b><small>{nameOf(s) ? NAME[nameOf(s)] : "Custom"} · {pc(s.loss)} an idea · {pc(s.total)} at most at risk</small></span><Icon n={on ? "chevron-up" : "chevron-down"} size={18} tone={false} /></button></div>
    {on && <Settings saved={s} onSave={(v) => { setS(v); setOn(false); }} onClose={() => setOn(false)} />}</div></div></main></div>;
}
if (new URLSearchParams(location.search).get("night")) applyTheme({ ui_mode: "night" });
createRoot(document.getElementById("root")).render(<Page />);
