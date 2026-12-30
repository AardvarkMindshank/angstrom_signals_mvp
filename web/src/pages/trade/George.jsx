// 🧭 George's page: Trade › Autopilot (design agreed by Angus 29 Dec 2026: docs/design/whole_trade.md, G; built against
// docs/design/george_page_build.md). New ideas, how the money moves, your positions, and what goes into your Journal. George
// suggests; you decide each one. What to do comes from the funnels, the sums from lib/george.js: no rule lives here.
import React, { useEffect, useMemo, useRef, useState } from "react";
import "./george.css";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { moment } from "../../lib/format.js";
import { call, whyFailed } from "../../lib/service.js";
import { names as platformNames } from "../tradelog/Connections.jsx";
import { currentSettings, saveSettings } from "../../lib/account.js";
import { bandsOf, book as makeBook, flow as makeFlow, monthOf, numbersOf, rateOf, releaseNear, rooms, ticksOf } from "../../lib/george.js";
import { BAND, Failed, Pop, Spark, useCall, useMany, usePop } from "./georgeCase.jsx";
import { ACT, Dismiss, Fold, price, reasonWord, sg, units, usd, uuid } from "./georgeKit.jsx";
import Ideas, { Buy, ctxUrl, dress, held, place, whyNot } from "./GeorgeIdeas.jsx";
import Flow from "./GeorgeFlow.jsx";
import GeorgeSettings, { SettingsButton, holdsIn, marketOf } from "./GeorgeSettings.jsx";
import { Card, Confirm, Detail, riskAt } from "./GeorgePosition.jsx";

const MIX = () => [["long", T("Long-term"), "var(--t-teal)"], ["swing", T("Swing"), "var(--t-blue)"], ["hold", T("HODL"), "var(--t-gold)"], ["none", T("Not said yet"), "color-mix(in srgb, var(--ang-muted) 38%, transparent)"], ["copied", T("Copied"), "var(--t-purple)"], ["cash", T("Cash"), "var(--t-slate)"]];
function Mix({ d }) {                                        // the money by how it is held
  const w = { cash: d.money.cash, copied: d.money.copied };
  for (const h of d.holdings) { const k = h.style || "none"; w[k] = (w[k] || 0) + (h.value || 0); }
  const all = Object.values(w).reduce((a, v) => a + Math.max(0, v), 0), rows = MIX().filter(([k]) => w[k] > 0);
  if (!(all > 0)) return null;
  return <div className="ge-mix"><div className="ge-bar" aria-hidden="true">{rows.map(([k, , c]) => <i key={k} style={{ width: `${(w[k] / all) * 100}%`, background: c }} />)}</div><ul>{rows.map(([k, n, c]) => <li key={k}><i style={{ background: c }} />{n} {w[k] / all < 0.01 ? "<1" : Math.round((w[k] / all) * 100)}%</li>)}</ul></div>;
}
const tight = (v) => usd(v).replace("−", "−\u2060");             // a minus never parts from its number
// If every safety exit is hit: today, and with what is planned. What can't be counted is named beside it
function Risk({ d, after, limit }) {
  const r = { ...d.risk, limit: limit.usd }, t = d.money.total, pc = (v) => `${(t > 0 ? (v / t) * 100 : 0).toFixed(1)}%`, over = after > r.limit, moved = Math.abs(after - r.exits) > 0.5;
  if (!r || !(t > 0)) return null;
  return <div className="ge-mix gk-risk"><div className="ge-bar track" aria-hidden="true"><i style={{ width: Math.min(100, (after / r.limit) * 100) + "%", background: over ? "var(--bad)" : "var(--gold)" }} /></div>
    <p>{r.unread > 0 ? T("With this plan, if every safety exit is hit: at least {v}, {p}. Your limit is {n}%.", { v: tight(-after), p: pc(after), n: limit.pct }) : T("With this plan, if every safety exit is hit: {v}, {p}. Your limit is {n}%.", { v: tight(-after), p: pc(after), n: limit.pct })}{moved && " " + T("Now: {v}.", { v: tight(-r.exits) })}</p>
    {<p className="ge-note">{[r.held > 0 && T("HODL, in a bad fall: about {v}.", { v: tight(-r.held) }), r.unread > 0 && T("{v} is on platforms that don't share safety exits.", { v: usd(r.unread) }), d.money.copied > 0 && T("Copied trades aren't counted.")].concat(T("A position with no safety exit counts in full.")).filter(Boolean).join(" ")}</p>}</div>;
}

const posUrl = (h) => `/george/position?id=${encodeURIComponent(h.id)}`, RANK = { close: 1, part: 2, raise: 3, hold: 5 };
const Plain = ({ h, x, label, onOpen }) => <button type="button" className="gi-mini tap gk-plain" onClick={onOpen}><span><b>{h.name}</b><small>{label}</small></span><span className="gk-mv"><b>{usd(h.value)}</b><small className={h.pnl_pct < 0 ? "bad" : h.pnl_pct > 0 ? "good" : ""}>{h.pnl_pct == null ? "" : `${h.pnl_pct > 0 ? "+" : h.pnl_pct < 0 ? "−" : ""}${Math.abs(h.pnl_pct).toFixed(0)}%`}</small></span><Spark d={x && x.pictures && x.pictures.three_months} days={90} name={h.name + "p"} bare /><strong style={{ "--c": x && x.case && x.case.score != null ? BAND[x.case.band] : undefined }}>{x && x.case && x.case.score != null ? sg(x.case.score) : "–"}</strong></button>;

function Journal({ said, onUndo, label }) {
  const today = said.filter((x) => !x.undone_at && new Date(x.created_at).toDateString() === new Date().toDateString());
  const did = (x) => (x.what === "dismissed" ? (x.subject === "idea" ? T("Not taken") : T("Advice dismissed")) : x.what === "snoozed" ? T("Snoozed until {when}", { when: moment(x.snooze_until) }) : { buy: x.usd ? T("Plan saved: buy {v}", { v: usd(x.usd) }) : T("Plan saved"), close: x.side === "short" ? T("Buying back {n}", { n: units(x.units) }) : T("Selling {n}", { n: units(x.units) }), part: x.side === "short" ? T("Buying back {n}", { n: units(x.units) }) : T("Selling {n}", { n: units(x.units) }), raise: T("Safety exit to {p}", { p: price(x.exit, x) }) }[x.action]) + (x.what === "acted" ? `, ${x.done_at ? T("done") : T("waiting to see it on {platform}", { platform: label[x.connection_id] || "" })}` : "");
  return <Fold name="journal" icon="notebook-pen" title={T("Into your Journal")} note={today.length === 0 ? T("Nothing yet today") : T("{n} today", { n: today.length })}>
    <div className="gk-log">{today.length > 0 && <ul>{today.map((x) => <li key={x.id}><b>{x.name}</b><span>{did(x)}{reasonWord(x.reason) ? `. ${reasonWord(x.reason)}` : ""}{x.agree ? `. ${T("George's reason:")} ${{ yes: T("Yes"), partly: T("Partly"), no: T("No, my own reason") }[x.agree]}` : ""}{x.words && <em>“{x.words}”</em>}</span><span className="ge-note">{[moment(x.created_at), x.price && T("price {p}", { p: price(x.price, x) }), x.score != null && T("score {n}", { n: sg(x.score) })].filter(Boolean).join(", ")}</span>{!x.done_at && <button type="button" className="linkish ge-again" onClick={() => onUndo(x)}>{T("Undo")}</button>}</li>)}</ul>}
      <p className="ge-note">{T("What you go ahead with goes into the Journal by itself, with the plan, the score, the six answers and what you said. Ideas you dismiss are kept there too, as trades not taken, so the two can be compared later.")}</p>
      <a className="ghost bordered" href="#journal/review">{T("Open the Journal")}</a></div></Fold>;
}

export default function George({ onMode }) {
  const [d, setD] = useState(undefined), [at, setAt] = useState(currentSettings().george_platform || "all"), [pop] = usePop(), [storm, setStorm] = useState(null);
  const [bad, setBad] = useState({}), [said, setSaid] = useState(undefined), [counted, setCounted] = useState(currentSettings().george_counted || {}), [chs, setChs] = useState(place.ch), [exits, setExits] = useState({}), [ask, setAsk] = useState(null), [filter, setFilter] = useState(currentSettings().george_act || "all"), [open, setOpen] = useState(null), [target, setTarget] = useState({}), [toast, setToast] = useState(""), drop = useRef(null), rids = useRef({}), prow = useRef(null);
  // George's settings: what was just picked counts at once; the server's reading of it follows
  const [picked, setPicked] = useState(null), [board, setBoard] = useState(!!(currentSettings().george_open || {}).settings), S = picked || (d && d.settings);
  const load = () => call("/george/positions", { timeout: 60000 }).then(setD, async (e) => { const w = await whyFailed(e); setBad((b) => ({ ...b, d: w })); setD((x) => x || null); });
  const loadSaid = (now) => call(`/george/decisions${now ? "?fresh=1" : ""}`, { timeout: 60000 }).then((x) => setSaid(x.decisions || []), async (e) => { const w = await whyFailed(e); setBad((b) => ({ ...b, said: w })); setSaid((x) => x || null); });
  useEffect(() => { load(); loadSaid(true); call(`/trade/george?lang=${lang}`, { timeout: 30000 }).then((x) => setStorm((x.context || {}).storm || null), () => {}); const t = setInterval(() => { if (document.visibilityState === "visible") { load(); loadSaid(true); } }, 300000); return () => clearInterval(t); }, []);
  useEffect(() => { if (!toast) return undefined; const t = setTimeout(() => setToast(""), 5000); return () => clearTimeout(t); }, [toast]);
  const [I, againI] = useCall("/george/ideas", true), byId = useMemo(() => Object.fromEntries(((d && d.platforms) || []).map((p) => [p.id, p])), [d]);
  const holdings = (d && d.holdings) || [], raw = useMemo(() => (I && I.markets ? [I.markets.equity, I.markets.crypto].filter((b) => !S || S.markets[b.market] !== false).flatMap((b) => b.ideas.filter((x) => x.case && x.case.score != null && x.case.score >= I.min_score)).sort((a, b) => b.case.score - a.case.score) : []), [I, S && JSON.stringify(S.markets)]);
  const readable = holdings.filter((h) => h.key && (byId[h.connection] || {}).state === "fresh");
  const [ctx, againC] = useMany(raw.map((x) => ctxUrl(x.key))), [pos, againP] = useMany(readable.map(posUrl)), stands = (said || []).filter((x) => x.stands);
  useEffect(() => { if (open) { const t = setTimeout(() => { const card = prow.current && [...prow.current.children].find((e) => e.dataset.id === open); if (card) prow.current.scrollTo({ left: card.offsetLeft - prow.current.offsetLeft - 16 }); const el = drop.current || card; if (el) el.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); }, 30); return () => clearTimeout(t); } return undefined; }, [open]);
  // back from an asset's page: to the same position, once it is here again (the row's order settles as the answers arrive)
  useEffect(() => { if (!place.pos.back) return undefined; let n = 0, still = 0, was = null;
    const t = setInterval(() => { const id = place.pos.back, card = id && prow.current && [...prow.current.children].find((e) => e.dataset.id === id), bar = document.querySelector(".top"); n += 1;
      if (card) { prow.current.scrollTo({ left: card.offsetLeft - prow.current.offsetLeft - 16 }); window.scrollTo(0, card.getBoundingClientRect().top + window.scrollY - (bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0) - 12); still = was === card.offsetLeft + window.scrollY ? still + 1 : 0; was = card.offsetLeft + window.scrollY; }
      if (still >= 4 || n > 40) { place.pos.back = false; clearInterval(t); } }, 100);
    const stop = () => { place.pos.back = false; clearInterval(t); }; for (const e of ["wheel", "touchstart", "keydown"]) window.addEventListener(e, stop, { once: true, passive: true });
    return () => { clearInterval(t); for (const e of ["wheel", "touchstart", "keydown"]) window.removeEventListener(e, stop); }; }, []);
  if (d === undefined) return <p className="sub">{T("Loading…")}</p>;
  if (!d) return <Failed what={T("Your positions couldn't be read.")} why={bad.d} again={() => { setD(undefined); load(); }} />;
  if (!d.platforms.length) return <p className="sub">{T("Connect a platform in the Trade Log to see what you hold here.")} <a className="linkish trlink" href="#journal/trades">{T("Open the Trade Log")} ›</a></p>;
  if (!d.settings || !d.board) return <p className="sub">{T("George is being updated. Please try again in a few minutes.")} <button type="button" className="linkish" onClick={load}>{T("Try again")}</button></p>;
  const label = platformNames(d.platforms), xOf = (h) => pos[posUrl(h)], fresh = (h) => (byId[h.connection] || {}).state === "fresh";
  const BD = d.board, n = numbersOf(S, BD), holds = holdsIn(d), use = { s: S, B: BD, n, near: releaseNear(d.releases, BD), on: ticksOf(S, d.platforms, holds) };
  // the ideas, dressed with their plan and what was decided about them
  const list = raw.map((x) => { const s = stands.find((q) => q.subject === "idea" && q.asset_key === x.key); return { ...dress({ ...x, mine: held(x, holdings) }, ctx[ctxUrl(x.key)], chs[x.key], d.platforms, use), standing: s ? { ...s, what: s.what, done: !!s.done_at } : null }; });
  const state = (s) => (!s ? null : s.done_at || s.done ? "done" : s.what === "acted" ? "waiting" : "out");
  const buys = list.filter((x) => !(x.mine && x.mine.out) || (x.standing && x.standing.what === "acted")).map((x) => ({ key: x.key, name: x.name, held: !!x.mine, conn: x.standing ? x.standing.connection_id || x.conn : x.conn, total: x.standing && x.standing.usd ? x.standing.usd : x.total, loss: x.standing && x.standing.loss ? x.standing.loss : x.loss, crypto: x.crypto, score: x.case.score, style: x.style, market: x.market, rate: x.rate, release: x.release, state: state(x.standing) }));
  // a plan saved for an idea that has left the list still has its money, its risk and its place
  for (const q of stands) if (q.subject === "idea" && q.what === "acted" && !q.done_at && !buys.some((b) => b.key === q.asset_key)) buys.push({ key: q.asset_key, name: q.name, held: holdings.some((h) => h.key === q.asset_key), conn: q.connection_id, total: q.usd || 0, loss: q.loss || 0, crypto: marketOf(q.asset_key) === "crypto", score: q.score, style: q.style, market: marketOf(q.asset_key), rate: q.rate || "high", state: "waiting" });
  // the changes to positions: sales bring money, a raised exit lowers the risk
  const acts = holdings.map((h) => ({ h, x: xOf(h) })).filter(({ h, x }) => x && x.advice && h.style && fresh(h) && x.advice.act !== "hold").map(({ h, x }) => { const a = x.advice, own = exits[h.id] && !x.standing && (a.act === "raise" || a.amount.exit); return { id: h.id, conn: h.connection, name: h.name, short: h.side === "short", part: a.act === "part" || a.amount.share < 0.999, usd: a.act === "raise" ? 0 : a.amount.usd, risk: x.risk && x.risk.after != null && x.risk.line === "exits" ? Math.max(0, x.risk.now - (own ? riskAt(h, x, exits[h.id]) : x.risk.after)) : 0, crypto: h.key.startsWith("Crypto|"), style: h.style, size: a.act === "raise" ? 0 : (h.controls || h.value || 0) * (a.amount.share || 0), market: h.fund && !(h.leverage > 1) ? null : marketOf(h.key), rate: h.style === "hold" ? null : rateOf(x.day_range, marketOf(h.key), BD), state: state(x.standing), on: counted[h.id] !== false }; });
  const gone = stands.filter((q) => q.subject === "position" && q.done_at && ["close", "part"].includes(q.action) && q.usd > 0).map((q) => ({ id: "d" + q.id, conn: q.connection_id, name: q.name, part: q.action === "part", usd: q.usd, risk: 0, style: q.style || "none", state: "done", on: true }));
  const plats = d.platforms.map((p) => ({ id: p.id, cash: p.cash })), sales = [...acts.filter((a) => a.state !== "done"), ...gone];
  // what the settings leave room for: every open holding by market, style and risk; George's own ideas still held; this month's result
  const today = new Date().toDateString(), ideasDone = (said || []).filter((q) => q.subject === "idea" && q.what === "acted" && !q.undone_at), month = monthOf(d.month, d.month_open, d.money.total);
  const trades = [...holdings.map((h) => { const x = xOf(h), m = marketOf(h.key); return { market: m, style: h.style, size: h.controls || h.value || 0, worth: h.value || 0, fund: h.fund && !(h.leverage > 1), rate: x && !x.error ? rateOf(x.day_range, m, BD) : x || !h.key || !fresh(h) ? "high" : null }; }), ...Object.entries(d.copied_in || {}).map(([m, v]) => ({ market: m, size: v[0], worth: v[1], copied: true }))];
  const gates = rooms({ s: S, B: BD, total: d.money.total, cash: d.money.cash, trades, month, sea: d.sea, today: ideasDone.filter((q) => new Date(q.created_at).toDateString() === today).length,
    open: new Set(ideasDone.filter((q) => q.done_at && holdings.some((h) => h.key === q.asset_key && h.connection === q.connection_id && h.side === "long")).map((q) => q.connection_id + q.asset_key)).size });
  gates.unread = !said || !d.month; gates.reading = trades.some((t) => t.rate === null && t.style !== "hold" && !t.copied);
  const bands = bandsOf(S, BD, d.sea), limit = (n.total / 100) * d.money.total, risk = { now: d.risk.exits, limit, crypto: d.risk.crypto, cryptoLimit: limit * BD.crypto_of_total };
  const B = makeBook({ platforms: plats, sales, ideas: buys, ticks: counted, risk, gates });
  B.most = { ...n, crypto: n.total * BD.crypto_of_total, month, swing: bands.swing[1], long: bands.long[1], cash: bands.cash[0] };
  const bare = d.risk.exits - acts.filter((a) => a.on && a.state !== "out" && a.state !== "done").reduce((s, a) => s + a.risk, 0), bareC = d.risk.crypto - acts.filter((a) => a.crypto && a.on && a.state !== "out" && a.state !== "done").reduce((s, a) => s + a.risk, 0);
  B.full = bare > risk.limit; B.fullCrypto = bareC > risk.cryptoLimit;
  const F = makeFlow({ platforms: plats, sales, ideas: buys, on: B.on });
  const count = (k, v) => { const live = new Set([...raw.map((x) => x.key), ...holdings.map((h) => h.id)]), next = Object.fromEntries([...Object.entries(counted).filter(([q]) => live.has(q)), [k, v]]); setCounted(next); saveSettings({ george_counted: next }).catch(() => {});
    if (acts.some((a) => a.id === k) && !v) { const after = makeBook({ platforms: plats, sales: sales.map((s) => (s.id === k ? { ...s, on: false } : s)), ideas: buys, ticks: counted, risk, gates }), lost = buys.filter((b) => B.on[b.key] && !after.on[b.key]).map((b) => b.name); if (lost.length) setToast(lost.length === 1 ? T("{name} is no longer counted: the money came from that sale.", { name: lost[0] }) : T("{names} are no longer counted: the money came from that sale.", { names: lost.join(", ") })); } };
  const exitsOf = (s) => `${s.ladder.tp}${s.ladder.trail}`;
  const settle = async (next) => {                                   // saved at once, like every setting; how swings are sold changes what is said of positions
    const was = S; setPicked(next);
    try { await saveSettings({ george: { risk: next.risk, mix: next.mix, markets: next.markets, releases: next.releases, platforms: next.platforms, ladder: next.ladder } }); } catch (e) { setPicked(was); setToast(T("That couldn't be saved. Please try again.")); return; }
    if (exitsOf(was) !== exitsOf(next)) { await load(); againP(); }
  };
  const openBoard = (v) => { setBoard(v); saveSettings({ george_open: { ...(currentSettings().george_open || {}), settings: v } }).catch(() => {}); };
  const setPlan = (k, c) => { const next = { ...chs, [k]: c || undefined }; place.ch = next; setChs(next); };
  const style = async (h, k) => {
    const was = currentSettings().george_styles || {}, all = Object.fromEntries(Object.entries({ ...was, [h.id]: { s: k, p: h.positions } }).slice(-300));
    try { await saveSettings({ george_styles: all }); } catch (e) { Object.assign(currentSettings(), { george_styles: was }); throw e; }
    await call(`${posUrl(h)}&fresh=1`, { timeout: 120000 }).catch(() => {}); await load(); againP(posUrl(h));
  };
  const say = async (body) => { await call("/george/decide", { method: "POST", timeout: 120000, body }); if (body.id) againP(`/george/position?id=${encodeURIComponent(body.id)}`); await loadSaid(true); };
  const undo = async (s) => { const r = await call(`/george/undo/${s.id}`, { method: "POST" }); const h = holdings.find((q) => { const x = xOf(q); return x && x.standing && x.standing.id === s.id; }); if (h) againP(posUrl(h)); await loadSaid(true); return r.ok; };
  const onIdea = (x, w) => { if (w === "show") { setTarget({ ...target, ideas: { key: x.key, n: Date.now() } }); return; }
    if (w === "ticket") { place.back = x.key; try { sessionStorage.setItem(`mn_ticket_${x.key}`, JSON.stringify({ at: Date.now(), side: "long", style: x.style, market: x.ch.market, place: x.ch.place, risk: x.ch.risk, smaller: false, half: !!x.ch.half, notp: !!x.ch.notp, per: x.ch.per, exits: { tp: !x.ch.notp, trail: x.ch.trails !== false }, platform: x.ch.platform, stop: x.ch.stop, tp1: x.ch.tp1, ...(x.ch.place === "single" ? (x.ch.prices.length ? { orders: 1, prices: x.ch.prices } : {}) : { orders: x.ch.orders, ...(x.ch.prices.length ? { prices: x.ch.prices } : {}) }), idea: true })); } catch (e) { /* private window: the ticket opens with its own choices */ } window.location.hash = `trade/ticket/${encodeURIComponent(x.key)}/new`; return; }
    setAsk({ k: w, idea: x.key }); };
  const onPos = (h) => (w, days) => { if (w === "snooze") { const k = h.id + days; rids.current[k] = rids.current[k] || uuid(); say({ request_id: rids.current[k], what: "snoozed", id: h.id, days }).then(() => { delete rids.current[k]; }).catch(() => setToast(T("That couldn't be saved. Please try again."))); return; } setAsk({ k: w, pos: h.id }); };
  // positions in order: what needs doing first, the riskiest of each first; then warnings, then what needs an answer, then the quiet ones
  const tabs = [["all", T("All")], ...d.platforms.map((p) => [p.id, label[p.id]])], on = tabs.some((t) => t[0] === at) ? at : "all", mine = holdings.filter((h) => on === "all" || h.connection === on);
  const actOf = (h) => { const x = xOf(h); return x && x.advice && h.style && fresh(h) ? x.advice.act : null; }, waiting = (h) => { const x = xOf(h); return x && x.standing; };
  const rank = (h) => { const a = actOf(h), x = xOf(h); if (a && a !== "hold") return (x.advice.reasons.includes("no_exit") ? 0 : RANK[a]) + (x.standing ? 3.5 : 0); if (a === "hold" && x.advice.warnings.length && !x.standing) return 4; return !h.key ? 9 : !h.style ? 4.5 : a ? 8 : 5; };
  const sorted = [...mine].sort((a, b) => rank(a) - rank(b) || ((b.risk || {}).now || 0) - ((a.risk || {}).now || 0)), by = (k) => mine.filter((h) => actOf(h) === k), show = sorted.filter((h) => filter === "all" || actOf(h) === filter);
  const quiet = (h) => filter === "all" && rank(h) >= 8 && h.key, loud = show.filter((h) => !quiet(h) || open === h.id), rest = show.filter((h) => quiet(h) && open !== h.id);
  const act = holdings.filter((h) => actOf(h) && actOf(h) !== "hold" && !waiting(h)).length, checked = readable.filter((h) => { const x = xOf(h); return x && !x.error; }).length, fits = buys.filter((b) => B.on[b.key] && b.state == null), fit = fits.length, later = fits.filter((b) => B.why[b.key]).length;
  const po = loud.find((h) => h.id === open && h.style && xOf(h) && xOf(h).advice && xOf(h).case), pick = (k) => { setFilter(k); saveSettings({ george_act: k }).catch(() => {}); };
  const asked = ask && (ask.idea ? list.find((x) => x.key === ask.idea) : holdings.find((h) => h.id === ask.pos)), askX = ask && ask.pos && asked && xOf(asked);
  const news = readable.map((h) => (xOf(h) || {}).at).filter(Boolean).sort()[0];
  return (
    <div className="ge">
      <div className="gk-hero"><p><b>{checked < readable.length ? T("Checking your positions: {a} of {b} done.", { a: checked, b: readable.length }) : [act === 0 ? T("Nothing to do on your positions.") : act === 1 ? T("1 position to act on.") : T("{n} positions to act on.", { n: act }), (I && I.error) || (raw.length > 0 && raw.every((x) => { const c = ctx[ctxUrl(x.key)]; return c && (c.error || !c.ok); })) ? T("The new ideas couldn't be priced just now.") : !I || raw.some((x) => !ctx[ctxUrl(x.key)]) ? T("Pricing the new ideas…") : fit === 0 ? T("No new idea fits your money just now.") : fit === 1 ? T("1 new idea fits your money.") : T("{n} new ideas fit your money.", { n: fit }), fit > 0 && later > 0 && T("{n} of them after a sale.", { n: later })].filter(Boolean).join(" ")}</b> <span className="ge-note">{news ? T("Signals read from {when}. Checked again while this page is open.", { when: moment(news) }) : ""}</span></p>
        {storm && <p className="gk-rocks"><Icon n="triangle-exclamation-point" size={16} tone={false} /><span>{T("Rocks ahead: {name}, {when}", { name: storm.name, when: moment(storm.at) })}</span></p>}
        <SettingsButton s={S} B={BD} open={board} onClick={() => openBoard(!board)} /></div>
      {board && <GeorgeSettings s={S} d={d} on={use.on} label={label} month={month} onSet={settle} onMode={onMode} onClose={() => openBoard(false)} />}
      <section className="ge-top" aria-label={T("Your money")}>
        <div><small>{T("Your money")}</small><b>{usd(d.money.total)}</b></div><div><small>{T("In positions")}</small><b>{usd(d.money.invested)}</b></div><div><small>{T("Cash")}</small><b>{usd(d.money.cash)}</b></div>
        <Mix d={d} /><Risk d={d} after={B.risk} limit={{ usd: limit, pct: n.total }} />
        <p>{d.platforms.map((p) => <span key={p.id} className={p.state === "fresh" ? "" : "ge-warn"}>{label[p.id]}: {p.at ? T("read {when}", { when: moment(p.at) }) : T("not read yet")}</span>)}{d.updating && <span>{T("Updating now…")}</span>}{d.money.partial && <span className="ge-warn">{T("Some values aren't known, so these totals are too low.")}</span>}</p>
      </section>
      <Ideas d={I} again={againI} list={list} book={B} total={d.money.total} pop={pop} set={setPlan} onFlip={count} onAsk={onIdea} onUndo={undo} againCtx={(k) => againC(ctxUrl(k))} target={target.ideas} />

      <Fold name="flow" icon="arrow-left-right" title={T("How the money moves")} note={F.selling + F.buying > 0 ? T("{a} done of {b} planned", { a: usd(F.sold + F.bought), b: usd(F.selling + F.buying) }) : T("Nothing planned")}
        summary={<div className="gk-sumf"><div><small>{T("Selling")}</small><b>{usd(F.selling)}</b></div><Icon n="arrow-right" size={18} tone={false} /><div><small>{T("Buying")}</small><b>{usd(F.buying)}</b></div><div><small>{T("Cash left")}</small><b>{usd(F.left)}</b></div><div className="gk-prog"><small>{T("{a} of {b} done", { a: usd(F.sold + F.bought), b: usd(F.selling + F.buying) })}</small><i><u style={{ width: (F.selling + F.buying ? ((F.sold + F.bought) / (F.selling + F.buying)) * 100 : 0) + "%" }} /></i></div></div>}>
        <div className="gk-chips">{acts.some((a) => a.usd > 0) && <div><span>{acts.some((a) => a.short && a.usd > 0) ? T("Selling and closing") : T("Selling")}</span>{acts.filter((a) => a.usd > 0).map((a) => <Chip key={a.id} name={a.name} on={a.on && a.state !== "out"} style={a.style} off={!!a.state} onClick={() => count(a.id, !a.on)} />)}</div>}
          {buys.length > 0 && <div><span>{T("Buying")}</span>{buys.map((b) => <Chip key={b.key} name={b.name} on={!!B.on[b.key] || b.state === "done"} style={b.style} off={!!b.state || B.blocked[b.key] || !(b.total > 0)} onClick={() => count(b.key, !B.on[b.key])} />)}</div>}</div>
        {F.src.some((n) => n.usd > 0) ? <Flow src={F.src} dst={F.dst} names={label} /> : <p className="ge-note">{T("No cash and no sales to show yet.")}</p>}
        <p className="gk-leg"><span><i className="pl" />{T("Planned")}</span><span><i />{T("Done")}</span><span>{T("{v} in positions isn't touched", { v: usd(Math.max(0, d.money.invested - (F.selling - F.sold))) })}</span></p>
      </Fold>

      <Fold name="positions" icon="briefcase" title={T("Your positions")} force={target.positions} note={`${holdings.length === 1 ? T("1 holding") : T("{n} holdings", { n: holdings.length })}${act ? `, ${T("{n} to act on", { n: act })}` : ""}`} summary={holdings.length > 0 && <div className="gi-sum">{sorted.slice(0, 8).map((h) => { const x = xOf(h), a = actOf(h), A = a && ACT(h.side)[a]; return <button type="button" key={h.id} className={"gi-mini tap" + (x && x.standing ? " past" : "")} onClick={() => { pick("all"); setOpen(h.id); setTarget({ ...target, positions: { n: Date.now() } }); }}><span><b>{h.name}</b><small className="act" style={A ? { "--c": A[2] } : undefined}>{A ? (x.standing ? T("Decided") : a === "raise" ? (h.side === "short" ? T("Lower safety exit") : T("Raise safety exit")) : A[0]) : !h.style ? T("Say how you hold it") : "…"}</small></span><span className="gk-mv"><b>{usd(h.value)}</b><small className={h.pnl_pct < 0 ? "bad" : h.pnl_pct > 0 ? "good" : ""}>{h.pnl_pct == null ? "" : `${h.pnl_pct > 0 ? "+" : h.pnl_pct < 0 ? "−" : ""}${Math.abs(h.pnl_pct).toFixed(0)}%`}</small></span><Spark d={x && x.pictures && x.pictures.three_months} days={90} name={h.name + "m"} bare /><strong style={{ "--c": x && x.case && x.case.score != null && h.style ? BAND[x.case.band] : undefined }}>{x && x.case && x.case.score != null && h.style ? sg(x.case.score) : "–"}</strong></button>; })}{holdings.length > 8 && <span className="gi-mini gi-more">{T("{n} more", { n: holdings.length - 8 })}</span>}</div>}>
        <div className="gi-pipe gk-acts"><button type="button" className={"gi-pool" + (filter === "all" ? " on" : "")} aria-pressed={filter === "all"} onClick={() => pick("all")}><b>{mine.filter((h) => actOf(h)).length}</b><span>{T("positions checked")}<small>{mine.length > mine.filter((h) => actOf(h)).length ? T("of {n}", { n: mine.length }) : T("all of them")}</small></span></button><Icon n="chevron-right" size={20} className="gi-arr" />
          {["close", "part", "raise", "hold"].map((k) => { const l = by(k), A = ACT()[k], done = l.filter(waiting).length, w = l.filter((h) => xOf(h).advice.warnings.length).length; return <button key={k} type="button" style={{ "--c": A[2] }} className={filter === k ? "on" : ""} aria-pressed={filter === k} onClick={() => pick(filter === k ? "all" : k)}><b>{k === "hold" ? l.length : l.length - done}</b><span>{A[0]}<small>{k === "hold" ? (w ? (w === 1 ? T("1 with a warning") : T("{n} with a warning", { n: w })) : T("nothing to do")) : done ? T("{n} decided", { n: done }) : T("to do")}</small></span><Icon n={A[1]} size={18} tone={false} /></button>; })}</div>
        {tabs.length > 2 && <nav className="tabs" aria-label={T("Platforms")}>{tabs.map(([k, n]) => <button key={k} type="button" className={on === k ? "on" : ""} aria-current={on === k ? "page" : undefined} onClick={() => { setAt(k); saveSettings({ george_platform: k }).catch(() => {}); }}>{n}</button>)}</nav>}
        {loud.length > 0 ? <div className="gi-row gk-row" ref={prow}>{loud.map((h) => <Card key={h.id} exit={exits[h.id]} onGo={() => { place.pos.back = h.id; }} h={h} x={xOf(h)} platform={byId[h.connection]} label={label[h.connection]} pop={pop} open={open === h.id} onOpen={() => setOpen(open === h.id ? null : h.id)} onStyle={style} again={() => againP(posUrl(h))} onAsk={onPos(h)} onUndo={undo} />)}</div>
          : !rest.length && <p className="sub">{filter !== "all" ? T("None just now.") : d.platforms.some((p) => (on === "all" || p.id === on) && p.state !== "never") ? T("Nothing open here.") : T("Not read yet.")}</p>}
        {po && <Detail key={po.id} innerRef={drop} h={po} x={xOf(po)} label={label[po.connection]} exit={exits[po.id]} setExit={(v) => setExits((o) => ({ ...o, [po.id]: v }))} onGo={() => { place.pos.back = po.id; }} onAsk={onPos(po)} onUndo={undo} />}
        {rest.length > 0 && <div className="gk-rest"><p className="ge-note">{rest.length === 1 ? T("1 more needs nothing") : T("{n} more need nothing", { n: rest.length })}</p><div className="gi-sum">{rest.map((h) => <Plain key={h.id} h={h} x={xOf(h)} label={label[h.connection]} onOpen={() => setOpen(h.id)} />)}</div></div>}
        {d.money.copied_n > 0 && <p className="ge-note">{T("Copied trades, {v} in {n} positions, are counted in your money but not judged: they are the copied trader's to manage.", { v: usd(d.money.copied), n: d.money.copied_n })}</p>}
      </Fold>

      {said ? <Journal said={said} onUndo={undo} label={label} /> : said === null && <Failed what={T("Your decisions couldn't be read, so some of this may already be decided.")} why={bad.said} again={() => loadSaid(true)} />}
      <p className="ge-note ge-foot">{T("The score says how far the signals agree. It isn't a chance of winning. A low score on its own is not a reason to sell. George only checks while this page is open: he doesn't watch in between. This isn't financial advice.")}</p>
      {pop.pop && <Pop key={pop.pop.h.id + (pop.pop.pin ? "" : pop.pop.q)} pop={pop.pop} setPop={pop.setPop} stay={pop.stay} leave={pop.leave} />}
      {toast && <div className="gk-toast" role="status">{toast}</div>}
      {asked && ask.k === "dismiss" && <Dismiss kind={ask.idea ? "idea" : "position"} name={asked.name} onClose={() => setAsk(null)} onSave={(v) => say({ what: "dismissed", ...v, ...(ask.idea ? { key: ask.idea } : { id: ask.pos }) })} />}
      {asked && ask.k === "buy" && asked.plan && <Buy x={asked} no={whyNot(asked, B)} set={(c) => setPlan(asked.key, c)} onClose={() => setAsk(null)} onDone={(v) => say({ what: "acted", key: asked.key, ...v })} />}
      {askX && ask.k === "act" && askX.advice && <Confirm h={asked} x={askX} label={label[asked.connection]} exit={exits[asked.id]} setExit={(v) => setExits((o) => ({ ...o, [asked.id]: v }))} onClose={() => setAsk(null)} onSave={(v) => say({ what: "acted", id: asked.id, ...v })} />}
    </div>);
}
const COLOR = { long: "var(--t-teal)", swing: "var(--t-blue)", hold: "var(--t-gold)" };
const Chip = ({ name, on, style, off, onClick }) => <button type="button" className={"gk-chip" + (on ? " on" : "")} style={{ "--c": COLOR[style] || "var(--t-slate)" }} aria-pressed={on} disabled={off} onClick={onClick}><i>{on && <Icon n="check" size={12} tone={false} />}</i>{name}</button>;
