import React, { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { T, lang } from "../../lib/i18n.js";
import { price, moment, dayOf, when as whenOf } from "../../lib/format.js";
import { call } from "../../lib/service.js";
import Icon from "../../components/Icon.jsx";
import { Logo } from "../../components/Search.jsx";
import { useLogos } from "../../components/Fold.jsx";
import { supabase } from "../../lib/supabase.js";
import { universe, watchlists, keyFor, match } from "../../lib/assets.js";
import { connections } from "../../lib/api.js";
import { saveSettings, currentSettings } from "../../lib/account.js";
import { modeChoice, pageMode } from "../../lib/trademode.js";
import { PURPOSE, PurposeIcon } from "../journal/Purpose.jsx";
import OpenNow from "../tradelog/OpenNow.jsx";
import { names } from "../tradelog/Connections.jsx";

const GeorgePage = lazy(() => import("./George.jsx"));

// ⛵ Trade › George, the autopilot (10 Dec 2026, Angus and Drew; mock-up "AI Analyst mock-up", desktop
// "Opportunities"). "Beautiful and simple": George and his one-paragraph read of the markets at the top, a storm
// warning when a big release is near, then the possible trades on the left and the chosen one on the right: why it is
// here, what else agrees or disagrees, a laddered entry, where the idea is wrong and the targets. Members check the
// chart and decide; nothing here places an order.

const MARKET = () => ({ crypto: T("Crypto"), equity: T("Stocks"), commodity: T("Commodities"), forex: T("Forex") });
const STATE = () => ({ uptrend: [T("Uptrend"), "low"], downtrend: [T("Downtrend"), "high"], mixed: [T("Mixed"), "flat"] });
const PF = () => ({ etoro: "eToro", binance: "Binance", coinbase: "Coinbase", kraken: "Kraken", etoro_demo: T("eToro demo") });
const WHY = () => ({
  "the near edge of the Sonar zone": T("the near edge of the Sonar zone"),
  "the far edge of the Sonar zone": T("the far edge of the Sonar zone"),
  "around today's price": T("around today's price"),
  "half a daily range away": T("half a daily range away"),
  "the middle of the entry zone": T("the middle of the entry zone"),
  "options max pain": T("options max pain"),
  "just before the biggest long-liquidation cluster": T("just before the biggest long-liquidation cluster"),
  "just before the nearest long-liquidation cluster": T("just before the nearest long-liquidation cluster"),
  "just before the biggest short-liquidation cluster": T("just before the biggest short-liquidation cluster"),
  "just before the nearest short-liquidation cluster": T("just before the nearest short-liquidation cluster"),
});
const FROM = () => ({ zone: T("the next Sonar zone"), liquidation: T("the liquidation cluster"), atr: T("one daily range") });
const LABEL = () => ({
  "News mood": T("News mood"), "Time of year": T("Time of year"), "Futures crowding": T("Futures crowding"), Funding: T("Funding"),
  Analysts: T("Analysts"), "Room to the analysts' target": T("Room to the analysts' target"), "Earnings drift": T("Earnings drift"),
  Speculators: T("Speculators"), "US stocks": T("US stocks"), "Rate gap": T("Rate gap"), Earnings: T("Earnings"),
});
const LEAN = () => ({ with: ["✓", T("with the idea"), "good"], against: ["✗", T("against it"), "bad"], neutral: ["•", T("neutral"), "m"], caution: ["!", T("take care"), "warn"] });
const dir = (o) => (o.direction === "long" ? [T("Long"), "low"] : [T("Short"), "high"]);

export function GeorgeBot({ size = 56 }) {
  // George: a small original robot with a sailor's cap (drawn here; artwork for the videos comes later)
  return (
    <svg className="george" width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={T("George, the autopilot")}>
      <line x1="32" y1="6" x2="32" y2="13" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="32" cy="5" r="3" fill="var(--t-gold, #f0b93c)" />
      <rect x="12" y="13" width="40" height="32" rx="11" fill="var(--ang-surface, #fff)" stroke="currentColor" strokeWidth="2.5" />
      <rect x="17" y="10" width="30" height="7" rx="3.5" fill="currentColor" />
      <circle cx="24.5" cy="28" r="4.5" fill="var(--t-blue, #1d4ed8)" /><circle cx="39.5" cy="28" r="4.5" fill="var(--t-blue, #1d4ed8)" />
      <circle cx="26" cy="26.5" r="1.4" fill="#fff" /><circle cx="41" cy="26.5" r="1.4" fill="#fff" />
      <path d="M24 37 Q32 42 41 36" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="20" y="47" width="24" height="12" rx="5" fill="currentColor" opacity=".85" />
      <circle cx="32" cy="53" r="3" fill="none" stroke="var(--ang-surface, #fff)" strokeWidth="1.6" />
      <path d="M32 50v6M29 53h6" stroke="var(--ang-surface, #fff)" strokeWidth="1.2" />
    </svg>
  );
}

// ⛵ The Trade page's front door (Angus, 21 Dec 2026; approved mock-up "trade-front"): the four ways of sailing (only
// Bareboat open yet), start a trade, what you hold (the Trade Log's own Open now, real accounts or the eToro demo, each
// row with the ticket), plans saved but not placed, then George's latest watch. George's list is at #trade/george.
const LINK_DAYS = { swing: 3, long: 14 };              // a saved plan expires (tradelog_purpose.py LINK_SWING / LINK_DAYS)
// ⛵ The ways of sailing (Angus, 21 Dec 2026): on your own, with help at the side, George proposing and you deciding,
// then George deciding inside your limits. Bareboat and Flotilla are open; the choice is saved per member.
const MODES = () => [
  ["bareboat", T("Bareboat"), "sailboat", null, T("On your own: you type every number. Nothing is suggested. Every trade goes in your Journal.")],
  ["flotilla", T("Flotilla"), "ship", null, T("The ticket is filled in from MarketNavi's standard set-ups; you change any number and place it.")],
  ["autopilot", T("Autopilot"), "bot", null, T("George's page: what you own, how strong the case for each is, and his new ideas. You decide what to trade.")],
  ["ffs", T("Fully Fledged Skipper (FFS)"), "ship-wheel", T("Comes last: George trades inside your limits and tells you after each order."), null],
];

function Modes({ mode, onPick }) {
  // an option that can't be picked yet stays in place, greyed with the ban icon, and says why on tap; the line under
  // it keeps two lines' room, so a reason never moves the page
  const [why, setWhy] = useState(null);
  const now = MODES().find((m) => m[0] === mode);
  return (
    <div className="segwrap trmodewrap">
      <div className="seg trmodes" role="radiogroup" aria-label={T("How you sail")}>
        {MODES().map(([k, text, icon, off, about]) => <button key={k} type="button" role="radio" aria-checked={k === mode} aria-disabled={off ? "true" : undefined} title={off || about}
          className={(k === mode ? "on" : "") + (off ? " off" : "")} onClick={() => (off ? setWhy(why === off ? null : off) : (setWhy(null), onPick(k)))}><Icon n={off ? "ban" : icon} size={15} /> {text}</button>)}
      </div>
      <div className={"reason trmodewhy" + (why ? " bad" : "")} role="status">{why || (now && now[4])}</div>
    </div>
  );
}

function StartTrade({ list, watched, logos }) {
  const [q, setQ] = useState(""), [sel, setSel] = useState(0);
  const hits = useMemo(() => (q.trim() ? match(list || [], q, watched, 8) : []), [q, list]);
  const go = (a) => { window.location.hash = `trade/ticket/${encodeURIComponent(a.key)}/new`; };
  const quick = (list || []).filter((a) => watched.has(a.key)).slice(0, 12);
  const found = useLogos(hits.map((a) => a.key));
  return (
    <div className="tk-sec">
      <h3><Icon n="ticket" size={16} /> {T("Start a trade")}</h3>
      <div className="trfindwrap">
        <div className="sfield trfind"><Icon n="search" size={16} />
          <input type="search" value={q} placeholder={T("Which asset? Type a name or symbol")} aria-label={T("Which asset to trade")}
            onChange={(e) => { setQ(e.target.value); setSel(0); }}
            onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setSel(Math.min(sel + 1, hits.length - 1)); } else if (e.key === "ArrowUp") { e.preventDefault(); setSel(Math.max(sel - 1, 0)); } else if (e.key === "Enter" && hits[sel]) go(hits[sel]); else if (e.key === "Escape") setQ(""); }} /></div>
        {q.trim() && <ul className="trres" role="listbox">
          {!hits.length ? <li className="m">{T("No asset matches.")}</li> : hits.map((a, i) => (
            <li key={a.key}><a href={`#trade/ticket/${encodeURIComponent(a.key)}/new`} className={i === sel ? "sel" : ""} role="option" aria-selected={i === sel} onMouseEnter={() => setSel(i)}>
              <Logo a={a} src={logos[a.key] || found[a.key]} size={24} /><b>{a.symbol}</b> <span className="m">{a.name}</span><span className="sgo">{T("Plan a trade")} ›</span></a></li>))}
        </ul>}
      </div>
      {quick.length > 0 && <div className="trquick"><span className="m">{T("Your watchlist")}</span>
        {quick.map((a) => <a key={a.key} className="trq" href={`#trade/ticket/${encodeURIComponent(a.key)}/new`} title={T("Plan a trade in {symbol}", { symbol: a.symbol })}><Logo a={a} src={logos[a.key]} size={22} /> {a.symbol}</a>)}</div>}
    </div>
  );
}

function OpenBoth() {
  // one tab per connected platform, as the Trade Log lists them (Angus, 21 Dec 2026: "just list all the connected
  // platforms"); the choice is saved per member
  const [conns, setConns] = useState(null), [hasDemo, setHasDemo] = useState(null);
  const [which, setWhich] = useState(() => currentSettings().trade_open_view || null);
  const [docs, setDocs] = useState({});
  useEffect(() => {
    connections().then(setConns).catch(() => setConns([]));
    supabase.from("demo_trade_keys").select("user_id").limit(1).then(({ data }) => setHasDemo(!!(data && data.length)), () => setHasDemo(false));
  }, []);
  const label = names(conns || []);
  // the Trade Log's order (Angus, 21 Dec 2026: "the Journal is correct"): platforms A to Z, then the eToro demo
  const tabs = [
    ...(conns || []).map((c) => [c.id, label[c.id]]).sort((x, y) => String(x[1]).localeCompare(String(y[1]), undefined, { numeric: true })),
    ...(hasDemo ? [["demo", T("eToro demo")]] : []),
  ];
  const ready = conns !== null && hasDemo !== null;     // both known before the tabs are drawn (QA: no jump)
  const on = tabs.some((t) => t[0] === which) ? which : (tabs[0] || [])[0];
  const pick = (v) => { setWhich(v); saveSettings({ trade_open_view: v }).catch(() => {}); };
  useEffect(() => {
    if (!ready || !on || docs[on] !== undefined) return;
    const put = (v) => setDocs((d) => ({ ...d, [on]: v }));
    if (on === "demo") call("/trade/demo/open").then((x) => put(x.open || null)).catch((e) => put({ error: String((e && e.message) || "") }));
    // with one platform the Trade Log keeps only its "all" summary (tradelog_insights.py), so read that (QA)
    else supabase.from("trade_insights").select("data").eq("scope", (conns || []).length === 1 ? "all" : on).eq("whose", "own").limit(1)
      .then(({ data }) => put(((data || [])[0] || {}).data ? data[0].data.open || null : null), () => put(null));
  }, [on, ready]);
  const d = on ? docs[on] : null;
  return (
    <div className="tk-sec">
      <h3><Icon n="layers" size={16} /> {T("Open now")}</h3>
      {!ready ? <p className="sub">{T("Loading…")}</p>
        : !tabs.length ? <p className="sub">{T("Connect a platform in the Trade Log to see what you hold here.")} <a className="linkish trlink" href="#journal/trades">{T("Open the Trade Log")} ›</a></p>
        : <>
          {tabs.length > 1 && <nav className="tabs" aria-label={T("Platforms")}>
            {tabs.map(([k, l]) => <button key={k} type="button" className={on === k ? "on" : ""} aria-current={on === k ? "page" : undefined} onClick={() => pick(k)}>{l}</button>)}
          </nav>}
          {d === undefined ? <p className="sub">{T("Loading…")}</p>
            : d && d.error ? <p className="sub">{d.error.includes("two_step") ? T("The eToro demo needs a sign-in that passed two-step: sign out and in again with your code.")
              : d.error.includes("no_key") ? T("Connect your eToro demo key first: Admin › eToro demo lab.")
              : d.error.includes("refused") ? T("eToro refused the demo key. Check it in Admin › eToro demo lab.")
              : T("The eToro demo couldn't be read just now. Please try again in a minute.")}</p>
            : <OpenNow d={{ open: d }} admin />}
        </>}
    </div>
  );
}

function Plans({ list, logos }) {
  const [rows, setRows] = useState(null), [conns, setConns] = useState({});
  useEffect(() => {
    supabase.from("trade_ticket_plans").select("id,asset_key,side,style,plan,created_at,connection_id").eq("status", "prepared")
      .order("created_at", { ascending: false }).limit(20).then(({ data }) => setRows(data || []), () => setRows([]));
    connections().then((cs) => setConns(Object.fromEntries(cs.map((c) => [c.id, c])))).catch(() => {});
  }, []);
  const byKey = Object.fromEntries((list || []).map((a) => [a.key, a]));
  const now = Date.now();
  const logos2 = useLogos((rows || []).map((p) => p.asset_key));
  // 🎫 the ticket opens as the plan was saved (side, style, risk, order prices, platform; the hand-off the Ladder uses), then works out the rest
  const open = (p) => { try { const pl = p.plan || {}, page = pl.page || {}, pr = (pl.orders || []).map((o) => o.price), c = conns[p.connection_id];
    // a safety exit the member set is kept (each order's may sit further out on a platform with a minimum: the nearest is the one set)
    const st = page.stop_why === "yours" ? (pl.orders || []).map((o) => o.stop).filter((v) => v > 0) : [];
    sessionStorage.setItem(`mn_ticket_${p.asset_key}`, JSON.stringify({ at: Date.now(), side: p.side, orders: pr.length, prices: pr, place: pr.length === 1 ? "single" : null,
      style: page.style, risk_pct: page.risk, ...(page.risk > 0 && ![0.5, 1, 2].includes(page.risk) && page.mode !== "bareboat" ? { risk: "custom", per: page.risk } : {}), half: page.half === true, exits: page.exits || null, notp: !!(page.exits && page.exits.tp === false), market: page.market, smaller: page.smaller, platform: c && c.platform, way: page.mode || (page.style ? "flotilla" : null), keep: true,
      stop: st.length ? (p.side === "short" ? Math.min(...st) : Math.max(...st)) : null, tp1: page.mode === "flotilla" ? page.tp1 : null })); } catch (e) { /* private mode */ } };
  const live = (rows || []).filter((p) => new Date(p.created_at).getTime() + (LINK_DAYS[p.style === "long" ? "long" : "swing"]) * 864e5 > now);
  if (!live.length) return null;
  return (
    <div className="tk-sec">
      <h3><Icon n="clipboard-list" size={16} /> {T("Saved plans waiting")} <span className="m">{T("not placed yet")}</span></h3>
      <ul className="trplans">{live.map((p) => {
        const a = byKey[p.asset_key] || { key: p.asset_key, symbol: String(p.asset_key || "").split("|")[1] || "?", name: String(p.asset_key || "").split("|")[1] || "" };
        const pl = p.plan || {}, pur = (pl.purpose || {}).kind;
        const ends = new Date(new Date(p.created_at).getTime() + LINK_DAYS[p.style === "long" ? "long" : "swing"] * 864e5).toISOString();
        const c = conns[p.connection_id];
        return (
          <li key={p.id}>
            <Logo a={a} src={logos[a.key] || logos2[a.key]} size={28} />
            <div className="trplan-t"><b>{a.name || a.symbol}</b> <span className="m">{p.side === "short" ? T("Short") : T("Long")} · {T("{n} orders", { n: (pl.orders || []).length })}{c ? " · " + (PF()[c.platform] || c.platform) : ""}</span>
              <span className="m block">{pur && PURPOSE()[pur] && <><PurposeIcon kind={pur} size={13} /> {PURPOSE()[pur][0]} · </>}{T("saved {when}", { when: dayOf(p.created_at) })} · {T("expires {when}", { when: whenOf(ends) })}</span></div>
            <a className="ghost bordered" href={`#trade/ticket/${encodeURIComponent(p.asset_key)}/new`} onClick={() => open(p)}>{T("Open")} ›</a>
          </li>);
      })}</ul>
      <p className="reason">{T("A plan saved for a real account waits here until its trade shows in your Trade Log, then it links up by itself.")}</p>
    </div>
  );
}

function GeorgeWatch() {
  const [d, setD] = useState(undefined);
  useEffect(() => { let live = true; call(`/trade/george?lang=${lang}`, { timeout: 60000 }).then((x) => live && setD(x)).catch(() => live && setD(null)); return () => { live = false; }; }, []);
  const st = STATE(), cx = (d && d.context) || {};
  const n = ((d && d.opportunities) || []).length;
  return (
    <div className="tk-sec">
      <h3><Icon n="compass" size={16} /> {T("George's ideas")}</h3>
      <div className="trhero">
        <GeorgeBot />
        <div className="trhero-t">
          <b>{T("George's latest watch")}</b>
          <p>{d === undefined ? T("Loading…") : !d ? T("George's list couldn't be loaded just now. Please try again in a minute.") : !d.available ? T("George hasn't finished his first watch yet. The list appears here within 4 hours.") : (d.summary || T("George, the autopilot, watches the markets for you and lists the possible trades that pass every stage of a ready-made funnel. You check the chart and decide."))}</p>
          {d && d.available && <span className="lbl">{T("Last watch {when} · next about {next}", { when: moment(d.generated_at), next: moment(d.next_at) })}</span>}
        </div>
      </div>
      {cx.storm && <div className="trstorm" role="status"><b>{T("Rocks ahead: {name}, {when}", { name: cx.storm.name, when: moment(cx.storm.at) })}</b>
        <span>{T("Big releases can move prices sharply in either direction, whatever the charts say. Many traders wait until it has passed, or trade smaller.")}</span></div>}
      {d && d.markets && <div className="trmarkets">{Object.entries(d.markets).map(([m, v]) => (
        <span key={m} className="trchip" title={v.share_up == null ? "" : T("{up} of {n} in a daily uptrend", { up: v.up, n: v.up + v.down })}>
          {MARKET()[m] || m} <span className={"inpill " + (st[v.state] || st.mixed)[1]}>{(st[v.state] || st.mixed)[0]}</span></span>))}</div>}
      {d && d.available && <p><a className="ghost bordered trgeorge" href="#trade/george">{T("See George's possible trades · {n}", { n })} ›</a></p>}
    </div>
  );
}

export default function Trade() {
  const [list, setList] = useState(null), [watched, setWatched] = useState(new Set());
  useEffect(() => {
    universe().then(setList).catch(() => setList([]));
    watchlists().then((w) => setWatched(new Set([...Object.keys(w.crypto || {}).map((id) => keyFor("crypto", id)), ...Object.keys(w.equity || {}).map((id) => keyFor("equity", id))]))).catch(() => {});
  }, []);
  const logos = useLogos([...watched]);
  const [mode, setMode] = useState(pageMode());
  const pick = (k) => { setMode(k); saveSettings(modeChoice(k)).catch(() => {}); };
  return (
    <div className="page trade"><div className="tk trfront">
      <div className="trtop"><h1>{T("Trade")}</h1><Modes mode={mode} onPick={pick} /></div>
      {mode === "autopilot" ? <Suspense fallback={<p className="sub">{T("Loading…")}</p>}><GeorgePage onMode={pick} /></Suspense> : <>
      <StartTrade list={list} watched={watched} logos={logos} />
      <OpenBoth />
      <Plans list={list} logos={logos} />
      {mode !== "bareboat" && <GeorgeWatch />}
      {mode !== "bareboat" && <p className="inp m">{T("George describes which assets fit the funnels' rules and where conditions change. It is not financial advice. New trades are only sent from the trade ticket, after you confirm them. On the eToro demo, MarketNavi can move safety exits and close positions for you (Settings › Trading).")}</p>}</>}
    </div></div>
  );
}

// George's list of possible trades (was the whole Trade page until 21 Dec 2026)
export function George() {
  const [d, setD] = useState(undefined);
  const [pick, setPick] = useState(null);
  useEffect(() => {
    let live = true;
    call(`/trade/george?lang=${lang}`, { timeout: 60000 })
      .then((x) => live && setD(x)).catch(() => live && setD({ available: false, error: true }));
    return () => { live = false; };
  }, []);
  const hero = (text, sub) => (<>
    <a className="linkish trback" href="#trade">‹ {T("Trade")}</a>
    <div className="trhero">
      <GeorgeBot />
      <div className="trhero-t">
        <h1>{T("George, your autopilot")}</h1>
        <p>{text}</p>
        {sub && <span className="lbl">{sub}</span>}
      </div>
    </div></>
  );
  if (d === undefined) return <div className="page trade">{hero(T("Loading…"))}</div>;
  if (!d.available) return <div className="page trade">{hero(d.error ? T("George's list couldn't be loaded just now. Please try again in a minute.") : T("George hasn't finished his first watch yet. The list appears here within 4 hours."))}</div>;
  const opps = d.opportunities || [];
  const ready = opps.filter((o) => !o.almost), almost = opps.filter((o) => o.almost);
  const sel = opps.find((o) => o.key + o.direction === pick) || opps[0];
  const cx = d.context || {};
  const st = STATE();
  return (
    <div className="page trade">
      {hero(d.summary || T("George, the autopilot, watches the markets for you and lists the possible trades that pass every stage of a ready-made funnel. You check the chart and decide."),
        T("Last watch {when} · next about {next}", { when: moment(d.generated_at), next: moment(d.next_at) }))}
      {cx.storm && (
        <div className="trstorm" role="status">
          <b>{T("Rocks ahead: {name}, {when}", { name: cx.storm.name, when: moment(cx.storm.at) })}</b>
          <span>{T("Big releases can move prices sharply in either direction, whatever the charts say. Many traders wait until it has passed, or trade smaller.")}</span>
        </div>
      )}
      <div className="trmarkets">
        {Object.entries(d.markets || {}).map(([m, v]) => (
          <span key={m} className="trchip" title={v.share_up == null ? "" : T("{up} of {n} in a daily uptrend", { up: v.up, n: v.up + v.down })}>
            {MARKET()[m] || m} <span className={"inpill " + (st[v.state] || st.mixed)[1]}>{(st[v.state] || st.mixed)[0]}</span>
          </span>
        ))}
      </div>
      {opps.length === 0 ? <p className="sub">{T("Nothing passed every stage on this watch. That is an answer too: no setup fits right now.")}</p> : (
        <div className="trgrid">
          <section className="trlist" aria-label={T("Possible trades · {n}", { n: opps.length })}>
            {ready.length > 0 && <b className="trh">{T("Ready now · {n}", { n: ready.length })}</b>}
            {ready.map((o) => <Opp key={o.key + o.direction} o={o} sel={sel} setPick={setPick} />)}
            {almost.length > 0 && <>
              <b className="trh">{T("Almost ready · {n}", { n: almost.length })}</b>
              <span className="lbl">{T("Passed every stage except the last one, the entry trigger. Worth watching; not ready yet.")}</span>
            </>}
            {almost.map((o) => <Opp key={o.key + o.direction} o={o} sel={sel} setPick={setPick} />)}
          </section>
          {sel && <Detail o={sel} />}
        </div>
      )}
      <p className="inp m">{T("George describes which assets fit the funnels' rules and where conditions change. It is not financial advice, and nothing here places an order.")}</p>
    </div>
  );
}

function Opp({ o, sel, setPick }) {
  const on = sel && o.key === sel.key && o.direction === sel.direction;
  const [dw, dc] = dir(o);
  return (
    <button type="button" className={"tropp" + (on ? " on" : "") + (o.almost ? " almost" : "")} aria-pressed={on} onClick={() => setPick(o.key + o.direction)}>
      <span className="inrow"><b>{o.name}</b><span className={"inpill " + dc}>{dw}</span></span>
      <span className="lbl">{MARKET()[o.market]} · {T(o.setup)}</span>
      <span className="trlean"><span className="good">✓ {o.with || 0}</span> <span className="bad">✗ {o.against || 0}</span></span>
    </button>
  );
}

function Detail({ o }) {
  const lv = o.levels || {};
  const why = WHY(), from = FROM(), lab = LABEL(), lean = LEAN();
  const [dw, dc] = dir(o);
  return (
    <section className="incard trdetail">
      <div className="inrow"><b className="trh">{o.name}</b><span className={"inpill " + dc}>{dw}</span></div>
      {o.almost
        ? <p className="lbl">{T("Almost ready: passed {stages}; waiting for {last}.", { stages: (o.stages || []).map((s) => `${T(s.stage)} (${s.timeframe})`).join(" → "), last: T(o.waiting_for || "") })}</p>
        : <p className="lbl">{T("Passed every stage of {setup}:", { setup: T(o.setup) })} {(o.stages || []).map((s) => `${T(s.stage)} (${s.timeframe})`).join(" → ")}</p>}
      {(o.context || []).length > 0 && <>
        <b className="trsub">{T("What else the app sees")}</b>
        <div className="trctx">
          {o.context.map((c, i) => {
            const [mark, word, tone] = lean[c.lean] || lean.neutral;
            return <div key={i} className="inrow"><span><span className={tone} aria-hidden="true">{mark}</span> {lab[c.label] || c.label}</span><span className="lbl">{c.score != null ? (c.score > 0 ? "+" : "") + c.score + " · " : c.note ? (c.label === "Earnings" ? T("in {n} days", { n: c.days }) : T(c.note)) + " · " : ""}{word}</span></div>;
          })}
        </div>
      </>}
      {lv.note ? <p className="sub">{T("No levels for this one: not enough candles.")}</p> : <>
        <b className="trsub">{T("A laddered entry")}</b>
        <div className="trladder">
          {(lv.ladder || []).map((s, i) => (
            <div key={i} className="inrow"><span><b>{price(s.price)}</b> <span className="lbl">{Math.round(s.share * 100)}%</span></span><span className="lbl">{why[s.why] || s.why}</span></div>
          ))}
        </div>
        <div className="trlv">
          <div className="inrow"><span className="inpill high">{T("Wrong if")}</span><span>{o.direction === "long" ? T("a daily close below {p}", { p: price(lv.wrong_if && lv.wrong_if.price) }) : T("a daily close above {p}", { p: price(lv.wrong_if && lv.wrong_if.price) })}</span></div>
          <div className="inrow"><span className="inpill low">{T("Target 1")}</span><span><b>{price(lv.target_1 && lv.target_1.price)}</b> <span className="lbl">{from.atr}</span></span></div>
          {lv.target_2 && <div className="inrow"><span className="inpill low">{T("Target 2")}</span><span><b>{price(lv.target_2.price)}</b> <span className="lbl">{from[lv.target_2.from] || ""}</span></span></div>}
          {lv.max_pain != null && <div className="inrow"><span className="inpill flat">{T("Max pain")}</span><span><b>{price(lv.max_pain)}</b> <span className="lbl">{T("the next options expiry")}</span></span></div>}
          {lv.reward_risk != null && <div className="inrow"><span className="inpill flat">{T("Reward : risk")}</span><span>{T("about {r} : 1 to Target 1, from the average entry", { r: lv.reward_risk })}</span></div>}
        </div>
        <p className="lbl">{T("Price {p} when George looked. Levels come from the Sonar zones, the daily range, the liquidation clusters and options max pain.", { p: price(lv.price) })}</p>
      </>}
      <a className="btn" href={`#asset/${encodeURIComponent(o.key)}`}>{T("Open the chart")}</a>
    </section>
  );
}
