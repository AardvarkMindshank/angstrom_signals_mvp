import React, { useEffect, useMemo, useRef, useState } from "react";
import DragList from "../../components/DragList.jsx";
import { sentStep } from "../../lib/sentiment.js";
import { trendTone, toneColour } from "../../lib/trend.js";
import Icon, { Glyphs, Lead, plain, Tile } from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";
import { call, whyFailed, ServiceError } from "../../lib/service.js";
import { saveSettings, watchSet, keepChoice, notSaved } from "../../lib/account.js";
import { ConfirmPop } from "../../components/Confirm.jsx";
import PriceAlertSheet, { AlertBell, TicketLink } from "../../components/PriceAlert.jsx";
import { stopTone, LOCKS_TIP, STOP_TIP, RISK_TIP, PNL_TIP } from "../../lib/positions.js";
import { watchlists, watchName } from "../../lib/assets.js";
import { usd, signed, compact, moment, dateWeekday } from "../../lib/format.js";
import { assetHref } from "../../components/Search.jsx";
import { useFold, FoldName } from "../../components/Fold.jsx";
import Pill from "../../components/Pill.jsx";
import SentSpark from "../../components/SentSpark.jsx";
import { sentimentHistory } from "../../lib/sentimentHistory.js";
import { useSwitch, linkProps, Busy } from "../../components/Switch.jsx";
import FunnelShape from "./FunnelShape.jsx";
import { keyOf, kept, keep, fresh, warm, savedView } from "../../lib/signalsCache.js";
import { MARKETS, marketLabel, marketTitle, marketIcon, GROUPS, groupsOf, cfPrice, unitHint, sessionsOpen, sessionNames } from "../../lib/markets.js";
import { useLiveTick } from "../../lib/live.js";
import Failed from "../../components/Failed.jsx";

// ₿ Crypto Signals and 📈 Equity Signals: your watchlist (or a funnel's assets at one stage) with the readings you
// choose as columns. The data service works every column out as the classic tables do (service/signals.py).
const rtone = (v) => (v == null ? "" : v >= 20 ? "good" : v <= -20 ? "bad" : "");
const pctTone = (v) => (v == null ? "" : v > 0.05 ? "good" : v < -0.05 ? "bad" : "");
const MARK = { yes: "✓", no: "✕", unknown: "?" };

function Bar({ v }) {
  const size = v == null ? 0 : Math.max(1, Math.min(50, Math.round(Math.abs(v) / 2)));
  return <span className="mbar" aria-hidden="true">{v != null && <i className={rtone(v) || "mid"} style={v >= 0 ? { left: "50%", width: size + "%" } : { right: "50%", width: size + "%" }} />}</span>;
}

function Spark({ values, tone }) {
  const pts = (values || []).filter((v) => v != null && isFinite(v));
  if (pts.length < 2) return <span className="m">—</span>;
  const W = 84, H = 24, lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1, last = pts.length - 1;
  const path = pts.map((v, i) => `${(2 + (W - 4) * i / last).toFixed(1)},${(2 + (H - 4) * (1 - (v - lo) / span)).toFixed(1)}`).join(" ");
  return <svg className="spark" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true"><polyline fill="none" stroke={toneColour(tone)} strokeWidth="1.5" vectorEffect="non-scaling-stroke" points={path} /></svg>;
}

export default function Signals({ market: wanted, mode: asked, account }) {
  const MODES = ["watchlist", "positions", "funnel"];
  const first = MODES.includes(asked) ? { mode: asked } : {};      // #signals/crypto/positions opens that view
  const settings = (account && account.settings) || {};
  // 🛢️💱 Four markets (9 Dec 2026): Commodities and Forex beside Crypto and Equities, each on unless switched off in Settings.
  const trades = { crypto: settings.trade_crypto !== false, equity: settings.trade_equities !== false,
    commodity: settings.trade_commodities !== false, forex: settings.trade_forex !== false };
  const traded = MARKETS.filter((m) => trades[m]);
  const market = MARKETS.includes(wanted) && trades[wanted] ? wanted : (traded[0] || "equity");
  const onSlide = useFold();          // the asset column folds as the table scrolls sideways (components/Fold.jsx)
  const [got, setGot] = useState(null);
  const [busy, setBusy] = useState(true);
  const [err, setErr] = useState(null);
  const [view, setView] = useState(first);         // mode, pick, stage asked for (else the saved ones)
  const [sort, setSort] = useState({ by: "trend", dir: -1 });
  const [fold, setFold] = useState(() => { try { return JSON.parse(localStorage.getItem("mn_sig_fold")) || {}; } catch (e) { return {}; } });
  const [chooser, setChooser] = useState(false);
  const [round, setRound] = useState(0);
  // The table filter, kept for this market while the app is open (sessionStorage): the typed names and the quick toggles.
  const memo = (m) => { try { return JSON.parse(sessionStorage.getItem(`mn_sig_filter_${m}`)) || {}; } catch (e) { return {}; } };
  const [draft, setDraft] = useState(() => memo(market).q || "");
  const [quick, setQuick] = useState(() => memo(market).quick || {});
  const box = useRef(null);

  // The last table seen opens at once (kept in this browser), then the fresh one replaces it.
  const memoKey = keyOf(market, view.mode, view.pick, view.stage);
  useEffect(() => { setView(first); const m = memo(market); setDraft(m.q || ""); setQuick(m.quick || {}); setGot(kept(keyOf(market))); }, [market]);
  const tick = useLiveTick();                         // ⟳ fetched again every 5 minutes while on screen (11 Dec 2026)
  const lastTick = useRef(0), lastKey = useRef(memoKey);
  useEffect(() => {
    let live = true;
    if (lastKey.current !== memoKey) { setErr(null); lastKey.current = memoKey; }      // the same table asked again: the line stays until an answer comes
    const have = kept(memoKey);
    const quiet = tick !== lastTick.current && !!have; // a live refresh: keep showing what's there, no spinner
    lastTick.current = tick;
    if (have) setGot(have);
    // ⚡ Under two minutes old: shown as it is, nothing to wait for (8 Dec 2026). A watchlist change (round) always refetches.
    if (have && fresh(have) && !round) { setBusy(false); return undefined; }
    setBusy(!quiet);
    const asked = view.mode ? view : savedView(market);
    const q = new URLSearchParams({ market, lang, ...(asked.mode ? { mode: asked.mode } : {}), ...(asked.pick ? { pick: asked.pick } : {}), ...(asked.stage ? { stage: asked.stage } : {}), ...(round ? { fresh: "true" } : {}) });
    call(`/signals?${q}`, { timeout: 60000 }).then((g) => {
      if (!live) return;
      if (!g || !Array.isArray(g.rows) || !Array.isArray(g.columns)) throw new ServiceError(502, "table incomplete");      // never kept: it would fail on every visit
      setGot({ ...g, _at: Date.now() }); setErr(null); setBusy(false); keep(memoKey, g);
      // every view you pick is saved as the one this market opens on, so it is also the table kept for the next visit
      // (20 Dec 2026: Equities opened on the funnel again after choosing My Watchlist)
      keep(keyOf(market), g);
      // The other market, ready for the switch.
      traded.filter((m) => m !== market).forEach((other, i) => setTimeout(() => warm(other), 1500 + 1500 * i));
    })
      .catch((e) => { if (live) { setBusy(false); whyFailed(e).then((w) => live && setErr(w)); } });
    return () => { live = false; };
  }, [market, view.mode, view.pick, view.stage, round, tick]);

  const keys = { crypto: ["funnel_pick", "funnel_stage", "crypto_table"], equity: ["eq_funnel_pick", "eq_funnel_stage", "equity_table"],
    commodity: ["co_funnel_pick", "co_funnel_stage", "commodity_table"], forex: ["fx_funnel_pick", "fx_funnel_stage", "forex_table"] }[market];
  // 🔻 A funnel as a table, or drawn as a funnel with its charts (FunnelShape.jsx); remembered for each market.
  const lookKey = `${market}_funnel_look`;
  const [looks, setLooks] = useState({});
  const look = looks[lookKey] || settings[lookKey] || "table";
  const setLook = (v) => { setLooks((x) => ({ ...x, [lookKey]: v })); keepChoice({ [lookKey]: v }); };
  // A new choice: the table kept for this market's next visit is the old view, so it is dropped until the new one comes
  const forget = () => { try { localStorage.removeItem(keyOf(market)); } catch (e) { /* private window */ } };
  const setMode = (mode) => { forget(); setView({ mode }); keepChoice({ [keys[2]]: mode }); };
  const setPick = (pick, stage) => { forget(); setView({ mode: "funnel", pick, stage }); keepChoice({ [keys[0]]: pick, [keys[1]]: stage }); };
  const toggleFold = (part) => setFold((f) => { const n = { ...f, [part]: !f[part] }; try { localStorage.setItem("mn_sig_fold", JSON.stringify(n)); } catch (e) { /* private window */ } return n; });
  // ⚡ The switch shows what was pressed straight away (the table follows when it arrives).
  const mode = view.mode || (got && got.mode) || "watchlist";
  const cols = got ? got.columns : [];
  // The rows on screen belong to the table they came with: a view just picked never borrows another view's rows (1 Jan 2027: watchlist assets
  // were listed as "Long" under My positions until its own table came).
  const ours = !!got && (got.mode || "watchlist") === mode;
  const pos = mode === "positions";
  // How many assets each view holds in this market (Angus, 20 Dec 2026: "Positions (8)"). The server sends all three
  // with every answer; the one on screen is the table's own count, so they can never disagree.
  // Always the server's counts (the funnel's is every asset at its stage, even past the 30 the table shows), so a
  // button never shows another view's row count while a new view loads.
  const count = (m) => { const c = got && got.counts ? got.counts[m] : null;
    return c == null ? null : <span className="segn"> ({c})</span>; };
  // 🔔 Price alerts: the bell on each row opens the sheet (components/PriceAlert.jsx), which saves to price_alerts;
  // the bell turns gold at once and the next fresh table confirms it.
  const [sheet, setSheet] = useState(null);
  const [alerts, setAlerts] = useState({});
  useEffect(() => { if (got && got.price_alerts) setAlerts(got.price_alerts); }, [got]);
  const fx = market === "forex", cf = fx || market === "commodity";
  // Currencies have no real trading volume: Forex leaves Flow out (it would only ever say Unknown).
  const groups = cols.filter((c) => c.part === "groups" && !(fx && c.cluster === "flow")), sets = cols.filter((c) => c.part === "sets");
  const flags = (got && got.flags) || { period: true, extra: true };
  const crypto = market === "crypto";
  const [mk, goMarket] = useSwitch(market);
  const staged = got && got.rows.some((r) => r.stage);
  // 🚦 News lights beside a funnel's assets (service/funnel_news.py): green agrees, amber a caution, grey a quiet move.
  const lightPick = mode === "funnel" && got && got.funnel ? (view.pick || got.funnel.picked) : null;
  const [lights, setLights] = useState({});
  useEffect(() => {
    if (!lightPick) { setLights({}); return undefined; }
    let live = true;
    call(`/funnels/news?market=${market}&lang=${lang}&pick=${encodeURIComponent(lightPick)}`, { timeout: 90000 })
      .then((n) => live && setLights((n && n.lights) || {})).catch(() => {});
    return () => { live = false; };
  }, [market, lightPick, round]);
  const lit = staged && Object.keys(lights).length > 0;
  const showComments = got && got.rows.some((r) => r.comments);

  const value = (r, by) => {
    if (by === "name") return String(r.symbol).toLowerCase();
    const c = cols.find((x) => x.key === by || x.cluster === by);
    if (c && c.cluster) return (r.clusters[c.cluster] || {}).value;
    if (c && c.part === "groups") return (r.cells[c.key] || {}).value;
    if (c && c.part === "sets") return { yes: 2, unknown: 1, no: 0 }[(r.cells[c.key] || {}).answer];
    if (by === "stage") return r.stage ? r.stage.sort : null;
    if (["side", "pnl_pct", "risk_pct", "stop_atr"].includes(by)) { const v = (r.pos || {})[by]; return by === "risk_pct" && v == null && r.pos ? 999 : v; }
    if (by === "community") return (r.crowd.up || 0) - (r.crowd.down || 0);
    if (by === "groups") { const v = groups.map((g) => (g.cluster ? (r.clusters[g.cluster] || {}).value : (r.cells[g.key] || {}).value)).filter((x) => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; }
    if (by === "sets") return sets.filter((s) => (r.cells[s.key] || {}).answer === "yes").length;
    return r[by];
  };
  const rows = useMemo(() => !ours ? [] : [...got.rows].sort((a, b) => {
    const x = value(a, sort.by), y = value(b, sort.by);
    if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
    return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
  }), [got, sort]);
  // The filter narrows as you type (Enter works too). Names or tickers, anywhere in them, ignoring capitals and
  // accents ("eth" finds Ethereum and Ethena); several at once with commas ("btc, eth, sol"). The quick toggles narrow
  // by reading, on the same lines as the readings' words (±20 a trend, ±50 a strong one) and the sentiment pills (±6).
  const bare = (x) => String(x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const terms = draft.split(",").map((x) => bare(x).trim()).filter(Boolean);
  const cv = (r, k) => (r.clusters[k] || {}).value;
  const QUICK = [
    ["up", T("Uptrend"), T("Trend +20 or more"), (r) => cv(r, "trend") >= 20, "down"],
    ["down", T("Downtrend"), T("Trend −20 or less"), (r) => cv(r, "trend") <= -20, "up"],
    ["stretched", T("Stretched"), T("Stretch beyond ±20: run up or down a long way lately"), (r) => Math.abs(cv(r, "stretch") ?? 0) >= 20 && cv(r, "stretch") != null],
    ...(fx ? [] : [["volume", T("Volume backing rises"), T("Flow +20 or more"), (r) => cv(r, "flow") >= 20]]),
    ["pos", T("Positive news"), T("News sentiment +6 or more"), (r) => r.mood != null && r.mood >= 6, "neg"],
    ["neg", T("Negative news"), T("News sentiment −7 or less"), (r) => r.mood != null && r.mood < -6, "pos"],
  ];
  const active = QUICK.filter((x) => quick[x[0]]);
  const filtering = terms.length > 0 || active.length > 0;
  // 📰 Each asset's last 7 days of news sentiment, as a small line beside its pill (one request for the table).
  const [sentHist, setSentHist] = useState({});
  const sentKeys = got ? got.rows.map((r) => r.key).join(",") : "";
  useEffect(() => { let live = true; if (sentKeys) sentimentHistory(sentKeys.split(","), 8).then((h) => live && setSentHist(h)).catch(() => {}); return () => { live = false; }; }, [sentKeys]);
  // 🛢️💱 Commodities and Forex add their groups (Precious metals, Energy … Majors, Crosses) as one-at-a-time chips.
  const [grp, setGrp] = useState("");
  useEffect(() => setGrp(""), [market]);
  const inGroup = (r) => !grp || (r.cf && r.cf.group === grp);
  const shown = !filtering && !grp ? rows : rows.filter((r) => inGroup(r) && (!terms.length || terms.some((t) => bare(r.symbol + " " + r.id).includes(t))) && active.every((x) => x[3](r)));
  const [now, setNow] = useState(() => new Date());
  useEffect(() => { if (!fx) return undefined; const t = setInterval(() => setNow(new Date()), 60000); return () => clearInterval(t); }, [fx]);
  const open = fx ? sessionsOpen(now) : [];
  const remember = (q, qk) => { try { sessionStorage.setItem(`mn_sig_filter_${market}`, JSON.stringify({ q, quick: qk })); } catch (e) { /* private mode */ } };
  const type = (q) => { setDraft(q); remember(q, quick); };
  const toggle = (k, other) => { const next = { ...quick, [k]: !quick[k] }; if (other) next[other] = false; setQuick(next); remember(draft, next); };
  const clearFilter = () => { setDraft(""); setQuick({}); remember("", {}); };
  // "/" jumps to the filter on a computer (unless you are already typing somewhere).
  useEffect(() => {
    const key = (e) => {
      if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target; if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
      if (box.current) { e.preventDefault(); box.current.focus(); box.current.select(); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const Th = ({ by, children, title, cls }) => (
    <th className={cls} title={title} aria-sort={sort.by === by ? (sort.dir > 0 ? "ascending" : "descending") : undefined}>
      <button type="button" onClick={() => setSort({ by, dir: sort.by === by ? -sort.dir : by === "name" ? 1 : -1 })}>{children}{sort.by === by ? (sort.dir > 0 ? " ↑" : " ↓") : ""}</button>
    </th>
  );
  // The counts on the view buttons change at once (Angus, 20 Dec 2026: "change live"): the row and the watchlist count
  // move as soon as the change is saved, then the fresh answer from the server confirms them.
  // The changed table is also what the browser keeps, so the refetch's first look shows the new count, not the old.
  const bump = (r, by) => {
    if (!got) return;
    const g = { ...got, counts: { ...(got.counts || {}), watchlist: Math.max(0, ((got.counts || {}).watchlist || 0) + by) },
      rows: by < 0 && mode === "watchlist" ? got.rows.filter((x) => x.key !== r.key) : got.rows.map((x) => (x.key === r.key ? { ...x, own: by > 0 } : x)) };
    setGot(g); keep(memoKey, g); keep(keyOf(market), g);
  };
  const drop = async (r) => {
    try { await watchSet(crypto ? "crypto" : "equity", r.id, null); bump(r, -1); watchlists.reset(); setRound((n) => n + 1); } catch (e) { notSaved(); }
  };
  const add = async (r) => {
    try { const kind = crypto ? "crypto" : "equity"; await watchSet(kind, r.id, await watchName(kind, r.id, r.symbol)); bump(r, 1); watchlists.reset(); setRound((n) => n + 1); } catch (e) { notSaved(); }
  };

  return (
    <div className="page sigs">
      <div className="bar">
        <h1 className="ptitle"><Tile n={marketIcon(market)} size={22} /> {marketTitle(market)}</h1>
        <div className="right">
          {traded.length > 1 && (
            <div className="seg" role="tablist" aria-label={T("Market")}>
              {traded.map((m) => <a key={m} role="tab" aria-selected={mk === m} className={"segl" + (mk === m ? " on" : "")} {...linkProps(m, `signals/${m}`, goMarket)}>{marketLabel(m)}</a>)}
            </div>
          )}
        </div>
      </div>
      <div className="bar">
        <div className="seg" role="radiogroup" aria-label={T("Show")}>
          <button type="button" role="radio" aria-checked={mode === "watchlist"} className={mode === "watchlist" ? "on" : ""} onClick={() => setMode("watchlist")} title={T("My Watchlist")} aria-label={T("My Watchlist")}><Icon n="star" size={16} /> <span className="segt">{T("My Watchlist")}</span>{count("watchlist")}</button>
          <button type="button" role="radio" aria-checked={mode === "positions"} className={mode === "positions" ? "on" : ""} onClick={() => setMode("positions")} aria-label={T("My positions")}
            title={T("The assets you hold on your connected platforms in this market, with how each position stands")}><Icon n="briefcase" size={16} /> <span className="segt">{T("My positions")}</span>{count("positions")}</button>
          <button type="button" role="radio" aria-checked={mode === "funnel"} className={mode === "funnel" ? "on" : ""} onClick={() => setMode("funnel")} title={T("Dynamic funnel")} aria-label={T("Dynamic funnel")}><Icon n="funnel" size={16} /> <span className="segt">{T("Dynamic funnel")}</span>{count("funnel")}</button>
        </div>
        {mode === "funnel" && (
          <div className="seg" role="radiogroup" aria-label={T("Funnel view")}>
            <button type="button" role="radio" aria-checked={look === "table"} className={look === "table" ? "on" : ""} onClick={() => setLook("table")} title={T("The funnel's assets at one stage, as a table")}><Icon n="table" size={16} /> {T("Table")}</button>
            <button type="button" role="radio" aria-checked={look === "funnel"} className={look === "funnel" ? "on" : ""} onClick={() => setLook("funnel")} title={T("The funnel drawn top to bottom, with charts of each stage's assets")}><Icon n="funnel" size={16} /> {T("Funnel")}</button>
          </div>
        )}
        <Busy on={busy && !!got} />
        <div className="right">
          <button type="button" className="ghost" onClick={() => setChooser(true)} title={T("Choose which Signal Groups and Signal Sets the tables show")}>
            <Icon n="columns-3" size={16} /> {T("Columns")}
          </button>
          <button type="button" className="ghost icon" onClick={() => setRound((n) => n + 1)} title={T("Refresh")} aria-label={T("Refresh")}><Icon n="refresh-cw" size={16} /></button>
        </div>
      </div>
      {mode === "funnel" && look === "funnel" && <FunnelShape market={market} pick={view.pick || (got && got.funnel && got.funnel.picked) || null}
        onPick={(id) => setPick(id, view.pick === id ? view.stage : undefined)} />}
      {!(mode === "funnel" && look === "funnel") && <>
      {mode === "funnel" && got && got.funnel && <FunnelBar f={{ ...got.funnel, picked: view.pick || got.funnel.picked, stage: view.pick ? view.stage : got.funnel.stage }} onPick={setPick} />}
      {err && <Failed what={ours && got._at ? T("The newest table couldn't be read. This one is from {when}.", { when: moment(got._at) }) : T("The table couldn't be read.")} why={err} again={() => setRound((n) => n + 1)} />}
      {!ours && busy && <div className="empty" style={{ height: 300 }}>{T("Loading…")}</div>}
      {ours && !rows.length && !(mode === "funnel" && got.funnel && !got.funnel.funnels.length) && <p className="sub">{mode === "funnel" ? T("No assets hold this stage right now.") : mode === "positions" ? <>{T("No open positions in this market on your connected platforms.")} <a className="linkish" href="#tradelog/connections">{T("Trade Log › Connections")}</a></> : T("This watchlist is empty. Add assets in ⚙️ Settings.")}</p>}
      {ours && rows.length > 0 && (
        <>
          <p className="sub">{T("Click a column title to sort. 📈 Trend, 🎯 Stretch and 🔊 Flow each run from -100 to +100 (positive means up); they describe the market and are not forecasts. Hover a reading for what it means, click it for the breakdown. Click a name to open the asset.")}
            {cf && <> {fx ? T("Forex has no Flow: currencies have no central trading volume. Prices come from Yahoo; each daily candle closes at midnight London time.") : T("Prices are the front futures contracts from Yahoo, with their exchange volume; each daily candle closes when the exchange closes in New York.")}</>}</p>
          {pos && got.positions_at && <p className="sub posnote"><Icon n="briefcase" size={15} /> {T("Your open positions in this market, as at the last sync {when}. The money view of all your positions is in", { when: moment(got.positions_at) })} <a className="linkish" href="#tradelog/open">{T("Trade Log › Open now")}</a>.
            {got.unmatched > 0 && <> {T("{n} positions aren't shown here because MarketNavi doesn't follow those assets; they're in Open now.", { n: got.unmatched })}</>}</p>}
          <form className="tfilter" role="search" onSubmit={(e) => { e.preventDefault(); box.current && box.current.blur(); }}>
            <span className="tfbox"><Icon n="search" size={16} />
              <input ref={box} type="search" value={draft} onChange={(e) => type(e.target.value)} placeholder={T("Filter: name or ticker, several with commas")}
                aria-label={T("Filter: name or ticker, several with commas")} enterKeyHint="search" autoComplete="off" />
              <kbd className="tfkey" title={T("Press / to jump here")}>/</kbd>
            </span>
            {filtering && <button type="button" className="ghost sm" onClick={clearFilter}><Icon n="x" size={14} /> {T("Reset")}</button>}
            {filtering && <span className="m">{T("{n} of {total} assets", { n: shown.length, total: rows.length })}</span>}
            {cf && <div className="chips tfchips" role="radiogroup" aria-label={T("Groups")}>
              <button type="button" role="radio" aria-checked={!grp} className={!grp ? "on" : ""} onClick={() => setGrp("")}>{T("All")}</button>
              {groupsOf(market).map((g) => <button key={g} type="button" role="radio" aria-checked={grp === g} className={grp === g ? "on" : ""} onClick={() => setGrp(grp === g ? "" : g)}>{GROUPS()[g]}</button>)}
            </div>}
            <div className="chips tfchips" role="group" aria-label={T("Quick filters")}>
              {QUICK.map(([k, name, tip, , other]) => <button key={k} type="button" className={quick[k] ? "on" : ""} aria-pressed={!!quick[k]} title={tip} onClick={() => toggle(k, other)}>{name}</button>)}
            </div>
          </form>
          {(filtering || grp) && !shown.length && <p className="sub">{T("No asset matches this filter.")}</p>}
          <div className={"tscroll" + (account && account.admin ? " two" : "")} style={{ opacity: busy ? 0.6 : 1 }} onScroll={onSlide}>
            <table className="t sig foldt">
              <thead>
                <tr>
                  <Th by="name" cls="sticky">{T("Asset")}</Th>
                  <Th by="price" cls="r">{T("Price")}</Th>
                  {pos && <>
                    <Th by="side" title={T("Long: you gain if the price rises. Short: you gain if it falls.")}>{T("Side")}</Th>
                    <Th by="pnl_pct" cls="r" title={PNL_TIP()}>{T("Profit or loss")}</Th>
                    <Th by="risk_pct" cls="r" title={RISK_TIP()}>{T("At risk")}</Th>
                    <Th by="stop_atr" cls="r" title={STOP_TIP()}>{T("To safety exit (daily ranges)")}</Th>
                  </>}
                  {staged && <Th by="stage">{T("Stage")}</Th>}
                  {lit && <th title={T("News from Ripples beside each asset: green when the news agrees with the funnel's direction, amber for a caution, a grey ring for a quiet move with no news behind it. Shown, never used to drop an asset.")}>{T("News")}</th>}
                  <Th by="holders" cls="phhide" title={T("How many members watch this asset")}>{T("Watching")}</Th>
                  {crypto && <Th by="rank" cls="phhide">{T("Rank")}</Th>}
                  {groups.length > 0 && (fold.g ? <th className="fold"><button type="button" onClick={() => toggleFold("g")} title={T("Show the {name} columns", { name: "Signal Groups" })}>▸ {T("Groups")}</button></th>
                    : groups.map((c, i) => <Th key={c.key} by={c.cluster || c.key} title={c.hint} cls={i === 0 ? "secfirst" : ""}>{i === 0 && <span className="foldbtn" role="button" tabIndex={0} onClick={(e) => { e.stopPropagation(); toggleFold("g"); }} title={T("Fold the {name} columns", { name: "Signal Groups" })}>◂ </span>}{c.icon ? <><Glyphs text={c.icon} size={14} /> </> : ""}{c.name}</Th>))}
                  {sets.length > 0 && (fold.s ? <th className="fold"><button type="button" onClick={() => toggleFold("s")} title={T("Show the {name} columns", { name: "Signal Sets" })}>▸ {T("Sets")}</button></th>
                    : sets.map((c, i) => <Th key={c.key} by={c.key} title={c.hint} cls={"c" + (i === 0 ? " secfirst" : "")}>{i === 0 && <span className="foldbtn" role="button" tabIndex={0} onClick={(e) => { e.stopPropagation(); toggleFold("s"); }} title={T("Fold the {name} columns", { name: "Signal Sets" })}>◂ </span>}{c.name}</Th>))}
                  {fx && <th className="c" title={T("Trading sessions open now: Asia, London and New York. Forex trades 24 hours a day, Sunday evening to Friday evening (UTC).")}><Icon n="clock" size={14} /> {T("Sessions open")}</th>}
                  {rows.some((r) => r.line) && <Th by="change_1d" cls="r" title={crypto ? T("Price over the last 24 hours") : T("Price in the latest session")}>{crypto ? T("24h") : T("Latest session")}</Th>}
                  <Th by="change_30d" cls="r">{T("30-day trend")}</Th>
                  <Th by="rsi" cls="r">RSI</Th>
                  {!crypto && !cf && <Th by="next_earnings">{T("Earnings")}</Th>}
                  {flags.period && <Th by="change_1d" cls="r" title={T("Shares: change since the previous close. Crypto: the last 24 hours.")}>{crypto ? "24h %" : "1d %"}</Th>}
                  {flags.extra && <Th by="change_7d" cls="r">7d %</Th>}
                  {flags.period && <Th by="change_30d" cls="r">30d %</Th>}
                  {flags.extra && <>{!cf && <Th by="market_cap" cls="r">{T("Market Cap")}</Th>}<Th by="atr_pct" cls="r" title={T("Average daily range as a share of the price")}>{T("Daily range")}</Th>{!fx && <Th by="volume_ratio" cls="r" title={T("Volume against its usual level")}>{T("Volume")}</Th>}</>}
                  <Th by="mood" cls="sentth">{T("Sentiment")}</Th>
                  <Th by="community">{T("Community")}</Th>
                  {showComments && <Th by="comments" cls="c">{T("Comments")}</Th>}
                  <th className={"bellc pinr pinl" + (account && account.admin ? " pinr2" : "")} title={T("Price alerts: tap a bell to set one")}><Icon n="bell" size={14} tone={false} /></th>
                  {account && account.admin && <th className="bellc pinr" title={T("Open the trade ticket")}><Icon n="ticket" size={14} tone={false} /></th>}
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.key}>
                    <td className="sticky">
                      <FoldName name={r.symbol} logo={r.logo} icon={r.cf && r.cf.icon} href={assetHref(r.key, "chart")}
                        held={r.held && !pos ? T("You hold {symbol} ({where})", { symbol: r.symbol, where: r.held }) : ""}
                        rock={r.rock ? r.rock.names.map((n, i) => n === "Earnings" ? ((r.rock.day || [])[i]
                          ? T("Rocks ahead: earnings, {d}", { d: dateWeekday(r.rock.day[i].date) + (r.rock.day[i].time === "during_session" ? `, ${T("during the US session")}` : "") })
                          : T("Rocks ahead: earnings, {time} your time", { time: moment(r.rock.at[i]) })) : T("Rocks ahead: {bank} decision, {time} your time", { bank: n, time: moment(r.rock.at[i]) })).join("\n") : ""}>
                        {!r.own && <button type="button" className="ghost icon addw" title={T("Add {symbol} to My Watchlist", { symbol: r.symbol })} aria-label={T("Add {symbol} to My Watchlist", { symbol: r.symbol })} onClick={() => add(r)}><Icon n="circle-plus" size={17} /></button>}
                        {r.own && <ConfirmPop className="ghost icon addw" title={T("Remove {symbol} from My Watchlist", { symbol: r.symbol })}
                          ask={T("Remove {symbol} from My Watchlist?", { symbol: r.symbol })} yes={T("Remove")} onYes={() => drop(r)}><Icon n="circle-minus" size={17} /></ConfirmPop>}</FoldName>
                      {r.cf && <div className="m cfgrp">{GROUPS()[r.cf.group]}</div>}
                      {r.problem && <div className="m">{r.problem}</div>}
                    </td>
                    <td className="r num" title={r.cf ? unitHint(r.cf) : undefined}>{r.price == null ? "—" : r.cf ? cfPrice(r.cf, r.price) : usd(r.price)}</td>
                    {pos && <PosCells p={r.pos || {}} r={r} />}
                    {staged && <td title={r.stage ? r.stage.tip : ""} className="help">{r.stage ? <Glyphs text={r.stage.icon} /> : "—"}</td>}
                    {lit && <td className="nlcell" title={lights[r.key] ? [lights[r.key].why, lights[r.key].title].filter(Boolean).join(" · ") : ""}>
                      {lights[r.key] ? <span className={"nlk nl-" + lights[r.key].light}><i className={"nldot nl-" + lights[r.key].light} /> {({ agrees: T("News agrees"), caution: T("Caution"), quiet: T("Quiet move") })[lights[r.key].light]}</span> : <span className="m">—</span>}</td>}
                    <td className="phhide">{r.holders ? <><Icon n="users" size={14} /> {r.holders}</> : <span className="m">—</span>}</td>
                    {crypto && <td className="phhide">{r.rank ? `#${r.rank}` : <span className="m">—</span>}</td>}
                    {groups.length > 0 && (fold.g ? <td className="c" title={groups.map((g) => { const v = g.cluster ? (r.clusters[g.cluster] || {}).value : (r.cells[g.key] || {}).value; return `${g.name}: ${v == null ? "—" : signed(v)}`; }).join("\n")}>
                      <span className="dots">{groups.map((g) => { const v = g.cluster ? (r.clusters[g.cluster] || {}).value : (r.cells[g.key] || {}).value; return <i key={g.key} className={rtone(v) || (v == null ? "none" : "mid")} />; })}</span></td>
                      : groups.map((g) => <GroupCell key={g.key} r={r} g={g} />))}
                    {sets.length > 0 && (fold.s ? <td className="c"><b className={sets.some((s) => (r.cells[s.key] || {}).answer === "yes") ? "good" : "m"} title={T("{n} of {total} Sets say Yes", { n: sets.filter((s) => (r.cells[s.key] || {}).answer === "yes").length, total: sets.length })}>{sets.filter((s) => (r.cells[s.key] || {}).answer === "yes").length}✓</b></td>
                      : sets.map((s) => <SetCell key={s.key} r={r} s={s} />))}
                    {fx && <td className="c" title={open.map(([k, on]) => `${sessionNames()[k]}: ${on ? T("open") : T("closed")}`).join("\n")}>
                      <span className="sessions">{open.map(([k, on]) => <i key={k} className={on ? "on" : ""} />)}</span></td>}
                    {rows.some((x) => x.line) && <td className="r" title={r.line ? (r.line_span === "24h" ? T("Price over the last 24 hours") : T("Price in the latest session")) + (r.line_at ? " · " + T("as of") + " " + new Date(r.line_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "") : undefined}>{r.line ? <Spark values={r.line} tone={pctTone(r.change_1d) === "good" ? 1 : pctTone(r.change_1d) === "bad" ? -1 : 0} /> : <span className="m">—</span>}</td>}
                    <td className="r"><Spark values={r.closes} tone={trendTone(r.change_30d)} /></td>
                    <td className="r num">{r.rsi == null ? "—" : r.rsi.toFixed(1)}</td>
                    {!crypto && !cf && <td>{r.next_earnings || <span className="m">—</span>}</td>}
                    {flags.period && <td className={"r num " + pctTone(r.change_1d)}>{r.change_1d == null ? "—" : `${r.change_1d > 0 ? "+" : ""}${r.change_1d.toFixed(1)}%`}</td>}
                    {flags.extra && <td className={"r num " + pctTone(r.change_7d)}>{r.change_7d == null ? "—" : `${r.change_7d > 0 ? "+" : ""}${r.change_7d.toFixed(1)}%`}</td>}
                    {flags.period && <td className={"r num " + trendTone(r.change_30d)}>{r.change_30d == null ? "—" : `${r.change_30d > 0 ? "+" : ""}${r.change_30d.toFixed(1)}%`}</td>}
                    {flags.extra && <>{!cf && <td className="r num">{r.market_cap ? compact(r.market_cap) : "—"}</td>}<td className="r num">{r.atr_pct == null ? "—" : r.atr_pct.toFixed(2)}</td>{!fx && <td className="r num">{r.volume_ratio == null ? "—" : r.volume_ratio.toFixed(2)}</td>}</>}
                    <td className="r">{r.mood == null ? <span className="m">—</span> : <span className="sentcell">{sentHist[r.key] && <SentSpark points={sentHist[r.key]} />}<Pill v={r.mood} kind="sent" href={assetHref(r.key, "news")} title={T("Headline sentiment for this asset, -100 to +100")} /></span>}</td>
                    <td><a className="crowdc" href={assetHref(r.key, "community")} title={T("Members who agree and disagree with this reading")}><Icon n="thumbs-up" size={14} /> {r.crowd.up || 0} · <Icon n="thumbs-down" size={14} /> {r.crowd.down || 0}{r.crowd.alt_count ? <Pill v={r.crowd.alt_avg} kind="sent" style={{ marginLeft: 6 }} title={T("members' own score {s} (from {n} members)", { s: signed(r.crowd.alt_avg), n: r.crowd.alt_count })} /> : null}</a></td>
                    {showComments && <td className="c">{r.comments ? <a href={assetHref(r.key, "community")} title={T("Open the comments")}><Icon n="message-circle" size={14} /> {r.comments}</a> : ""}</td>}
                    <td className={"bellc pinr pinl" + (account && account.admin ? " pinr2" : "")}><AlertBell a={r} set={!!alerts[r.key]} onOpen={setSheet} /></td>
                    {account && account.admin && <td className="bellc pinr"><TicketLink a={r} held={pos || !!r.held} /></td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {got.funnel && got.funnel.more > 0 && <p className="sub">{T("Showing the largest {n} by market cap; {more} more hold this stage.", { n: rows.length, more: got.funnel.more })}</p>}
        </>
      )}
      </>}
      {sheet && <PriceAlertSheet a={sheet} existing={alerts[sheet.key]} onClose={() => setSheet(null)}
        onSave={(x) => { setAlerts((m) => { const n = { ...m }; if (x) n[sheet.key] = x; else delete n[sheet.key]; return n; }); setSheet(null); setRound((k) => k + 1); }} />}
      {chooser && <ColumnChooser onClose={(changed) => { setChooser(false); if (changed) setRound((n) => n + 1); }} />}
    </div>
  );
}

// 💼 A position's own columns (My positions): its side, open profit or loss, what a stop hit would cost the account,
// and how far the stop is in the asset's usual daily moves (ATR). No stop: a red "No stop" in At risk.
// Readings keep their own colours (direction, not judgement); a tag says when Trend or Flow points against the side
// held (beyond ±20, the colour border). Never Stretch: a stretch your way is a snap-back risk, not "against you".
function PosCells({ p, r }) {
  const side = p.side === "short" ? <>↘ {T("Short")}</> : p.side === "mixed" ? T("Both") : <>↗ {T("Long")}</>;
  const far = stopTone(p.stop_atr);
  const sign = p.side === "short" ? -1 : p.side === "mixed" ? 0 : 1;
  const against = [["trend", T("Trend")], ["flow", T("Flow")]].filter(([k]) => { const v = (r.clusters[k] || {}).value; return v != null && v * sign <= -20; }).map((x) => x[1]);
  return (
    <>
      <td><span className="sidepill" title={p.side === "short" ? T("Short: you gain if the price falls") : T("Long: you gain if the price rises")}>{side}</span>
        {p.count > 1 && <span className="m"> ×{p.count}</span>}
        {against.length > 0 && <div className="against" title={T("These readings point the other way to your position")}>{T("{what} against you", { what: against.join(" + ") })}</div>}</td>
      <td className={"r num b " + (p.pnl_pct > 0 ? "good" : p.pnl_pct < 0 ? "bad" : "")}>{p.pnl_pct == null ? "—" : `${p.pnl_pct > 0 ? "+" : ""}${p.pnl_pct.toFixed(1)}%`}</td>
      <td className="r num">{p.past ? <span className="bad b" title={T("The price is already past the safety exit: it may not have filled yet, or the price gapped through it. Check your platform.")}>{T("Past safety exit")}</span>
        : p.risk_pct == null ? (p.no_stop ? <span className="bad b" title={T("No safety exit (stop-loss) is set on the platform: the whole position is at risk")}>{T("No safety exit")}</span> : <span className="m">—</span>)
        : <>{`${p.risk_pct.toFixed(1)}%`}
          {p.locks && <div className="m" title={LOCKS_TIP()}>{T("Locks in profit")}</div>}
          {p.no_stop > 0 && <div className="bad" title={T("Some of these positions have no safety exit: their whole value is at risk")}>{T("{n} of {all} without a safety exit", { n: p.no_stop, all: p.count })}</div>}</>}</td>
      <td className={"r num " + (far || "")} title={STOP_TIP()}>{p.stop_atr == null ? <span className="m">—</span> : `${p.stop_atr.toFixed(1)}×`}</td>
    </>
  );
}

function GroupCell({ r, g }) {
  if (g.cluster) {
    const c = r.clusters[g.cluster] || {};
    return <td><a className="rcell" href={assetHref(r.key, "readings")} title={c.tip}><Bar v={c.value} /><Pill v={c.value} /></a></td>;
  }
  const c = r.cells[g.key];
  if (!c) return <td><span className="m">—</span></td>;
  if (c.waiting) return <td title={c.tip}><span className="m">—</span></td>;
  return <td><a className="rcell" href={assetHref(r.key, "sets")} title={c.tip}><Bar v={c.value} />{c.label ? <b className="glabel">{c.label}</b> : <Pill v={c.value} />}{c.stale && <sup>⏳</sup>}</a></td>;
}

function SetCell({ r, s }) {
  const c = r.cells[s.key];
  if (!c) return <td className="c"><span className="m">—</span></td>;
  if (c.waiting) return <td className="c" title={c.tip}><span className="m">—</span></td>;
  return <td className="c"><a className={"ans " + c.answer} href={assetHref(r.key, "sets")} title={c.tip} aria-label={c.answer}>{MARK[c.answer]}</a>{c.stale && <sup>⏳</sup>}</td>;
}

function FunnelBar({ f, onPick }) {
  if (!f.funnels.length) return <p className="sub">{T("You have no funnels in this market yet.")} <a className="linkish" href="#canvas/funnels">{T("Make one in Canvas ›")}</a></p>;
  return (
    <div className="funnelbar">
      <div className="fpick">
        {f.funnels.map((x) => (
          <div key={x.id} className={"frow" + (x.id === f.picked ? " on" : "")}>
            <div className="fhead"><b>{x.dir_icon} {x.name}</b>{x.paused && <span className="m"> · <Icon n="pause" size={14} /> {T("paused")}</span>}<span className="m"> · {x.checked}</span></div>
            <div className="chips fchips">
              {x.chips.map((c) => (
                <button key={c.key} type="button" className={x.id === f.picked && f.stage === c.key ? "on" : ""} title={c.hover || c.label} onClick={() => onPick(x.id, c.key)}>
                  <Glyphs text={c.icon} /> {c.count}{c.new ? <span className="good"> ＋{c.new}</span> : null} <span className="clabel">{c.label}</span>
                </button>
              ))}
            </div>
            {/* each funnel's own flow: the pool, then how many hold each stage, ending in Candidates / Flagged */}
            {(x.line || (x.id === f.picked && f.line)) && <p className="m fline"><Glyphs text={x.line || f.line} size={14} /></p>}
            {x.id === f.picked && f.health && <p className={"note " + (f.health.startsWith("⏳") ? "warn" : "bad")}>{plain(f.health)}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}

function ColumnChooser({ onClose }) {
  const [o, setO] = useState(null), [turn, setTurn] = useState(0), [unsaved, setUnsaved] = useState(false);
  const [pick, setPick] = useState(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { call(`/signals/columns?lang=${lang}`).then((x) => { setO(x); setPick(x.chosen); }).catch(async (e) => setO({ down: await whyFailed(e) })); }, [turn]);
  useEffect(() => { const k = (e) => { if (e.key === "Escape") onClose(false); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  const flip = (part, key) => setPick((p) => { const has = p[part].includes(key); if (!has && p[part].length >= o.max) return p; return { ...p, [part]: has ? p[part].filter((k) => k !== key) : [...p[part], key] }; });
  const save = async () => { setSaving(true); try { await saveSettings({ table_columns: pick }, { table_columns: o.chosen }); onClose(true); } catch (e) { setSaving(false); setUnsaved(true); } };
  return (
    <div className="dvpop" role="dialog" aria-modal="true" aria-label={T("Choose table columns")} onClick={(e) => { if (e.target === e.currentTarget) onClose(false); }}>
      <div className="modal">
        <div className="bar"><h2 style={{ margin: 0 }}>{T("Choose table columns")}</h2><button type="button" className="ghost icon" style={{ marginLeft: "auto" }} onClick={() => onClose(false)} aria-label={T("Close")}>✕</button></div>
        <p className="sub">{T("Pick up to {n} Signal Groups and {n} Signal Sets. Both tables show the same columns.", { n: o && o.max ? o.max : 12 })} {T("Drag ⠿ to put your columns in order.")}</p>
        {!o ? <p className="sub">{T("Loading…")}</p> : o.down ? <Failed what={T("The choices couldn't be read.")} why={o.down} again={() => { setO(null); setTurn((n) => n + 1); }} /> : (
          <div className="choose">
            {[["groups", T("Signal Groups")], ["sets", T("Signal Sets")]].map(([part, title]) => (
              <div key={part}>
                <div className="rowtitle">{title} <span className="m">{pick[part].length}/{o.max}</span></div>
                {pick[part].length > 0 && <DragList name={T("Column order")} items={pick[part].map((k) => ({ key: k, label: (o[part].find((x) => x[0] === k) || [k, k])[1] }))}
                  onMove={(a, b) => setPick((p) => { const l = [...p[part]]; l.splice(b, 0, l.splice(a, 1)[0]); return { ...p, [part]: l }; })}
                  extra={(it) => <button type="button" className="ghost icon dlx" title={T("Remove this column")} aria-label={T("Remove this column")} onClick={() => flip(part, it.key)}>✕</button>} />}
                <div className="chklist">
                  {o[part].map(([k, l]) => <label key={k} className="ptog"><input type="checkbox" checked={pick[part].includes(k)} onChange={() => flip(part, k)} /><span>{l}</span></label>)}
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="bar" style={{ marginTop: 14 }}>{unsaved && <span className="bad" role="status">{T("That didn't save. Please try again.")}</span>}<div className="right"><button type="button" className="ghost" onClick={() => onClose(false)}>{T("Cancel")}</button><button type="button" className="primary" disabled={!pick || saving} onClick={save}>{T("Save")}</button></div></div>
      </div>
    </div>
  );
}
