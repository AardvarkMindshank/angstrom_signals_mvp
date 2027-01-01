import React, { useEffect, useState } from "react";
import { sentStep } from "../../lib/sentiment.js";
import { T } from "../../lib/i18n.js";
import { readingsPast, whyFailed } from "../../lib/service.js";
import { asset, universe, watchlists, readingsHistory, tide, parseKey, setWatched as saveWatch, insightsOf, dividendOf } from "../../lib/assets.js";
import { HeadLinks, StockStrip, CoinStrip, coinMeta } from "./InsightsHead.jsx";
import { usd, pct, signed, tone, dayMonthYear, stamp } from "../../lib/format.js";
import { Logo, assetHref } from "../../components/Search.jsx";
import { label, WIND, COVERAGE } from "./words.js";
import Chart from "./Chart.jsx";
import { announce } from "../../lib/screen.js";
import { useDelayed, UndoButton } from "../../components/Confirm.jsx";
import Readings from "./Readings.jsx";
import News from "./News.jsx";
import Derivatives, { DividendNote } from "./Derivatives.jsx";
import Conditions from "./Conditions.jsx";
import Activity from "./Activity.jsx";
import Community from "./Community.jsx";
import { assetUnread, seen } from "../../lib/unread.js";
import Sets from "./Sets.jsx";
import Drivers from "./Drivers.jsx";
import Pill from "../../components/Pill.jsx";
import { AssetAlertButton } from "../../components/PriceAlert.jsx";
import Icon from "../../components/Icon.jsx";
import { useSwitch, linkProps, Busy } from "../../components/Switch.jsx";
import { cfOf, kindLine, cfPrice, unitHint, sessionsOpen, sessionNames } from "../../lib/markets.js";
import { Range52, RateChip } from "./InsightsHead.jsx";
import { useLiveTick } from "../../lib/live.js";
import Failed from "../../components/Failed.jsx";

// One page per asset: everything MarketNavi knows about it, reached from the search (and later from any table).
export const mood = (s) => (s == null ? null : Math.round((Number(s) - 50) * 2));   // stored 0..100, shown −100..+100

export default function Asset({ assetKey, tab, account }) {
  const who = parseKey(assetKey);
  const [row, setRow] = useState(undefined);
  const [meta, setMeta] = useState(null);
  const [hist, setHist] = useState([]);
  const [sea, setSea] = useState(null);
  const [watched, setWatched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [ins, setIns] = useState(null);      // 🔎 asset insights (asset_insights.py), null until looked up
  const [div, setDiv] = useState(null);
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  const later = useDelayed(), [note, setNote] = useState("");

  useEffect(() => {
    let live = true;
    setRow(undefined); setHist([]); setIns(null); setDiv(null);
    // 🛢️💱 Commodities and Forex have no company insights or dividends to look up.
    if (!cfOf(assetKey)) insightsOf(assetKey).then((x) => live && setIns(x));
    // The dividend comes with the page (or a second later at most), so its note never pushes the tabs down.
    const paid = assetKey.startsWith("Stock|") && !cfOf(assetKey) ? dividendOf(assetKey).then((x) => { if (live) setDiv(x); }) : null;
    asset(assetKey).then((r) => (paid ? Promise.race([paid, new Promise((ok) => setTimeout(ok, 1000))]).then(() => r) : r))
      .then((r) => { if (live) { setRow(r); setBad(null); } }).catch(async (e) => { const w = await whyFailed(e); if (live) setBad(w); });
    universe().then((u) => live && setMeta(u.find((a) => a.key === assetKey) || null)).catch(() => {});
    // The four-month line: the daily record (readings_daily, kept since 1 Dec 2026), and before it began, each day
    // worked out from the prices up to that day (the data service's replay), so the line always covers four months.
    readingsHistory(assetKey).then((h) => {
      if (!live) return;
      setHist(h);
      if (h.length >= 100) return;
      readingsPast(assetKey).then((p) => {
        if (!live || !p || !p.days) return;
        const have = new Set(h.map((x) => x.day));
        setHist([...p.days.filter((x) => !have.has(x.day)), ...h].sort((a, b) => (a.day < b.day ? -1 : 1)));
      }).catch(() => {});
    }).catch(() => {});
    tide().then((t) => live && setSea(t)).catch(() => {});
    watchlists().then((w) => live && who && setWatched(!!(who.kind === "crypto" ? w.crypto : w.equity)[who.id])).catch(() => {});
    window.scrollTo(0, 0);
    announce(assetKey);              // 🖥️ a chart screen in another window follows this asset
    return () => { live = false; };
  }, [assetKey, round]);

  // ⟳ Kept live while open: the price, today's change and readings come again every 5 minutes, quietly.
  const tick = useLiveTick();
  useEffect(() => {
    if (!tick) return undefined;
    let live = true;
    asset(assetKey, { fresh: true }).then((r) => live && r && setRow(r)).catch(() => {});
    return () => { live = false; };
  }, [tick]);

  const [askedTab, goTab, tabWaiting] = useSwitch(tab || "chart");    // ⚡ the tab answers first (before any early return)
  // 🔴 New comments on this asset since you last opened its Community tab (8 Dec 2026); opening the tab clears it.
  const [fresh, setFresh] = useState(0);
  useEffect(() => { let live = true; assetUnread(assetKey).then((n) => live && setFresh(n)); return () => { live = false; }; }, [assetKey]);
  useEffect(() => { if (askedTab === "community") { setFresh(0); seen(`asset:${assetKey}`); } }, [askedTab, assetKey]);
  if (!who) return <div className="empty">{T("That asset isn't one MarketNavi follows.")}</div>;
  if (row === undefined && bad) return <Failed what={T("This asset couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} />;
  if (row === undefined) return <div className="empty">{T("Loading…")}</div>;
  if (row === null) return <div className="empty">{T("MarketNavi has no data for this asset yet.")}</div>;

  const crypto = who.kind === "crypto";
  const cf = cfOf(assetKey), fx = cf && cf.market === "forex";
  const f = (row.readings && row.readings.fields) || {};
  const sig = f.signals || {};
  const cl = sig.clusters || {};
  const bars = row.prices || [];
  const last = bars[bars.length - 1] || {};
  const name = (meta && meta.name) || (sig.name) || who.id;
  const symbol = (meta && meta.symbol) || who.id.toUpperCase();
  const a = { symbol, name, icon: cf && cf.icon };
  const weekAgo = hist.length > 5 ? hist[Math.max(0, hist.length - 8)] : null;
  const delta = (k) => (weekAgo && weekAgo[k] != null && f[k] != null ? f[k] - weekAgo[k] : null);
  const m = mood(row.sentiment_score);
  const rep = row.sentiment_report || {};
  const wind = sea ? sea[crypto ? "wind_crypto" : "wind_equity"] : null;
  const tabs = [["chart", T("Chart")], ["readings", T("Readings")], ["sets", T("Sets & funnels")], ["news", T("News")],
    ...(cf ? [["drivers", T("Drivers")]] : [[crypto ? "derivatives" : "earnings", crypto ? T("Derivatives") : T("Earnings & options")], ["conditions", T("Conditions")]]),
    ["activity", T("Your activity")], ["community", T("Community")]];
  const on = tabs.some((x) => x[0] === tab) ? tab : "chart";
  // what each tab holds: the hover note, and on a phone a long press (21 Dec 2026)
  const TAB_TIP = { chart: T("The price chart, from a simple line to candles, indicators and drawing tools."), readings: T("Trend, Stretch and Flow for this asset, and what each one means."),
    sets: T("Where this asset stands in your funnels and Sets, and why."), news: T("News about this asset from the last 12 hours, and its tone."),
    drivers: T("The forces behind this market's price."), derivatives: T("Futures for this coin: funding, open interest and where leveraged positions would be closed, plus options where they exist."),
    earnings: T("Earnings dates and results, and what the options market expects."), conditions: T("The Tide and the sea for this asset's market: the conditions it trades in."),
    activity: T("Your trades and alerts in this asset."), community: T("Members' comments and shared trades in this asset.") };
  const shownTab = tabs.some((x) => x[0] === askedTab) ? askedTab : on, tabPending = tabWaiting && shownTab !== on;

  // Adding saves at once; removing shows "Undo" beside the button for a few seconds before it is saved.
  const toggle = async () => {
    if (watched) {
      setWatched(false);
      later.run("watch", () => saveWatch(who.kind, who.id, name, false).catch((e) => { setWatched(true); setNote(T("That didn't save. Please try again.")); throw e; }), () => saveWatch(who.kind, who.id, name, true).catch((e) => { setWatched(false); throw e; }));
      return;
    }
    if (later.held("watch")) { later.undo("watch"); setWatched(true); return; }
    setBusy(true);
    try { await saveWatch(who.kind, who.id, name, true); setWatched(true); setNote(""); } catch (e) { setNote(T("That didn't save. Please try again.")); }
    setBusy(false);
  };
  const arrow = (d) => (d == null || Math.round(d) === 0 ? "" : (d > 0 ? "▲ " : "▼ ") + Math.abs(Math.round(d)) + " " + T("in a week"));

  return (
    <div className="page asset">
      <div className="ahead">
        <Logo a={a} src={row.logo_url} size={48} />
        <div>
          <h1>{name} <span className="m">{symbol}</span></h1>
          {cf ? <div className="m">{kindLine(cf)}{cf.unit ? ` · ${unitHint(cf)}` : ""} · {T("Prices updated {when}", { when: stamp(row.prices_updated_at) })}</div>
          : <div className="m">{crypto ? T("Crypto") : T("Equity")}{meta && meta.pair ? ` · Binance ${meta.pair}` : ""}{meta && meta.sector ? ` · ${meta.sector}` : ""}{!crypto && ins && ins.profile && ins.profile.industry ? ` · ${ins.profile.industry}` : ""}{crypto && coinMeta(ins) ? ` · ${coinMeta(ins)}` : ""}
            {row.market_rank ? ` · #${row.market_rank}` : ""} · {T("Prices updated {when}", { when: stamp(row.prices_updated_at) })}</div>}
          {!cf && <HeadLinks ins={ins} crypto={crypto} symbol={symbol} />}
        </div>
        <div className="right">
          <button type="button" className={"watch" + (watched ? " on" : "")} aria-pressed={watched} disabled={busy}
            title={watched ? T("Remove from your watchlist") : T("Add to your watchlist")} onClick={toggle}>
            <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill={watched ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinejoin="round"><path d="M6 3h12v18l-6-4-6 4z" /></svg>
            {watched ? T("On your watchlist") : T("Add to watchlist")}
          </button>
          {note && <span className="m" role="status">{note}</span>}
          {later.held("watch") && <UndoButton onUndo={() => { later.undo("watch"); setWatched(true); }} />}
          {account && account.admin && <a className="watch" href={`#trade/ticket/${encodeURIComponent(assetKey)}`} title={T("Plan a trade in this asset: size, safety exit and orders")}>
            <Icon n="ticket" size={16} /> {T("Trade now")}</a>}
          <AssetAlertButton a={{ key: assetKey, symbol, price: f.latest_price ?? last.c, price_at: row.prices_updated_at, atr_pct: f.atr_pct,
            closes: (row.closes || []).filter((x) => x != null).slice(-30), cf, prev_close: (bars[bars.length - 2] || {}).c }} />
        </div>
      </div>

      <section className="tiles hero" aria-label={T("Key figures")}>
        <Tile l={T("Price")} v={<span title={row.prices_updated_at ? T("as of") + " " + new Date(row.prices_updated_at).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" }) : undefined}>{cf ? cfPrice(cf, f.latest_price ?? last.c) : usd(f.latest_price ?? last.c)}</span>} s={<><span className={tone(f.change_1d)}>{pct(f.change_1d, 1)}</span> {f.change_1d_span === "24h" ? T("24h") : T("today")} · <span className={tone(f.change_7d)}>{pct(f.change_7d, 1)}</span> {T("week")}</>} />
        <Tile l={T("Trend")} v={<Pill v={f.trend} size="big" href={assetHref(assetKey, "readings")} />} s={label((cl.trend || {}).label)} s2={arrow(delta("trend"))}
          tip={T("Direction and firmness of the move, from −100 (strong downtrend) to +100 (strong uptrend). Horizon: weeks to months.")} />
        <Tile l={T("Stretch")} v={<Pill v={f.stretch} size="big" href={assetHref(assetKey, "readings")} />} s={label((cl.stretch || {}).label)} s2={arrow(delta("stretch"))}
          tip={T("How far the price has run from its usual range: near −100 very stretched down (oversold), near +100 very stretched up.")} />
        {!fx && <Tile l={T("Flow")} v={<Pill v={f.flow} size="big" href={assetHref(assetKey, "readings")} />} s={label((cl.flow || {}).label)} s2={arrow(delta("flow"))}
          tip={T("Whether volume is backing rises (+) or falls (−).")} />}
        <Tile l={T("News sentiment")} v={<Pill v={m} kind="sent" size="big" href={assetHref(assetKey, "news")} />} s={rep.ok ? T("{n} articles", { n: rep.scored || (rep.headlines || []).length }) : T("Not scored yet")} />
        {fx && <Tile l={T("Sessions open")} v={<span className="sessions big">{sessionsOpen().map(([k, o]) => <i key={k} className={o ? "on" : ""} title={`${sessionNames()[k]}: ${o ? T("open") : T("closed")}`} />)}</span>}
          s={sessionsOpen().filter(([, o]) => o).map(([k]) => sessionNames()[k]).join(" · ") || T("Closed for the weekend")} tip={T("Trading sessions open now: Asia, London and New York. Forex trades 24 hours a day, Sunday evening to Friday evening (UTC).")} />}
        {!cf && <Tile l={crypto ? T("Tide for crypto") : T("Tide for equities")} v={wind ? WIND()[wind] || wind : "—"} cls={wind === "headwind" ? "bad" : wind === "tailwind" ? "good" : ""}
          s={sea ? T("held {n} trading days", { n: sea.tide_held }) : ""} />}
      </section>

      {cf ? <section className="instrip" aria-label={T("The year's range")}><Range52 bars={row.prices} price={f.latest_price ?? last.c} fmt={(v) => cfPrice(cf, v)} />
          {fx && <div className="inchips one"><RateChip assetKey={assetKey} /></div>}</section>
        : crypto ? <CoinStrip ins={ins} price={f.latest_price ?? last.c} /> : <StockStrip row={row} ins={ins} div={div} price={f.latest_price ?? last.c} assetKey={assetKey} />}

      <p className="lede">
        {[label((cl.trend || {}).label), label((cl.stretch || {}).label), label((cl.flow || {}).label)].filter(Boolean).join(" · ")}
        {m != null ? " · " + T("news: {mood}", { mood: COVERAGE(m) }) : ""}
        {!cf && wind && wind !== "neither" ? " · " + (wind === "headwind" ? T("the Tide is a headwind") : T("the Tide is a tailwind")) : ""}
        {!crypto && row.next_earnings ? " · " + T("next earnings {d}", { d: dayMonthYear(row.next_earnings) }) : ""}
      </p>

      {!crypto && !cf && <DividendNote div={div} price={f.latest_price ?? last.c} />}

      <nav className="tabs" aria-label={T("Asset sections")}>
        {tabs.map(([k, l]) => <a key={k} className={shownTab === k ? "on" : ""} aria-current={shownTab === k ? "page" : undefined} title={TAB_TIP[k]} {...linkProps(k, assetHref(assetKey, k).slice(1), goTab)}>{l}{k === "community" && fresh > 0 && <b className="ucount general" title={T("{n} new since you last looked", { n: fresh })}>{fresh > 99 ? "99+" : fresh}</b>}</a>)}
        <Busy on={tabPending} />
      </nav>
      <div className={tabPending ? "switching" : ""}>
        {on === "chart" && <Chart row={row} meta={meta} crypto={crypto} who={who} assetKey={assetKey} account={account} splits={ins && ins.splits} title={crypto ? name : `${name} (${symbol})`} />}
        {on === "readings" && <Readings f={f} hist={hist} paysDividends={!!(div && div.pays)} assetKey={assetKey} name={name} />}
        {on === "news" && <News rep={rep} score={m} at={row.sentiment_updated_at} subject={assetKey} bars={row.prices} ripplesQ={symbol} />}
        {(on === "derivatives" || on === "earnings") && <Derivatives row={row} crypto={crypto} who={who} price={f.latest_price ?? last.c} symbol={symbol} ins={ins} div={div} />}
        {on === "conditions" && <Conditions sea={sea} crypto={crypto} row={row} />}
        {on === "drivers" && <Drivers assetKey={assetKey} />}
        {on === "activity" && <Activity assetKey={assetKey} who={who} account={account} />}
        {on === "sets" && <Sets assetKey={assetKey} />}
        {on === "community" && <Community row={row} score={m} />}
      </div>
      <p className="sub" style={{ marginTop: 8 }}>{crypto && meta && !meta.pair ? T("Prices from Yahoo Finance.") : crypto ? T("Prices from Binance; derivatives from Coinalyze.") : fx ? T("Prices from Yahoo Finance.") : cf ? T("Prices from Yahoo Finance: the front futures contract.") : T("Prices from Yahoo Finance.")} {T("Readings, news sentiment and Tides from MarketNavi, the same numbers as the rest of the app. Descriptive readings, not financial advice.")}</p>
    </div>
  );
}

function Tile({ l, v, s, s2, cls, tip }) {
  return (
    <div className="tile" title={tip || ""}>
      <div className="l">{l}</div>
      <div className={"v " + (cls || "")}>{v}</div>
      <div className="s">{s}</div>
      {s2 ? <div className="s">{s2}</div> : null}
    </div>
  );
}
