import React, { useEffect, useRef, useState, useDeferredValue } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { insights, connections, forgetInsights, rpc } from "../../lib/api.js";
import { money, pct, tone, monthYear, stamp } from "../../lib/format.js";
import { Connect, Manage, names, LIMIT } from "./Connections.jsx";
import Performance from "./Performance.jsx";
import Edge from "./Edge.jsx";
import Risk from "./Risk.jsx";
import Behaviour from "./Behaviour.jsx";
import OpenNow from "./OpenNow.jsx";
import TradesD from "./TradesD.jsx";
import Review from "./Review.jsx";
import DemoLog from "./DemoLog.jsx";
import { supabase } from "../../lib/supabase.js";
import { Busy } from "../../components/Switch.jsx";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";

const TABS = [["perf", () => T("Performance")], ["edge", () => T("Edge")], ["risk", () => T("Risk & exits")],
  ["behav", () => T("Behaviour")], ["open", () => T("Open now")], ["trades", () => T("Trades")]];
const PERIODS = { "1y": () => T("1Y"), "3y": () => T("3Y"), "5y": () => T("5Y"), all: () => T("All") };
const HISTORY_DAYS = { plus: 90 };          // as the classic Trade Log: Plus keeps the most recent history only

function remembered(key, fallback, allowed) {
  try { const v = window.localStorage.getItem("tl2_" + key); return allowed.includes(v) ? v : fallback; } catch (e) { return fallback; }
}
function remember(key, value) { try { window.localStorage.setItem("tl2_" + key, value); } catch (e) { /* private window */ } }

export default function TradeLog({ account, view }) {
  const plan = account.plan;
  const limited = !!HISTORY_DAYS[plan];
  const periods = limited ? ["1y"] : ["1y", "3y", "5y", "all"];
  const [conns, setConns] = useState(null);
  const manage = view === "manage";        // its own page, #journal/trades/manage, apart from every platform's numbers
  const [scope, setScope] = useState("all");
  const [tab, setTab] = useState(() => remembered("tab", "perf", TABS.map((x) => x[0])));
  const [whose, setWhose] = useState(() => remembered("whose", "own", ["own", "copied", "all"]));
  // Yours / Copied / All only where copy trading exists: eToro (29 Nov 2026). Binance's and Coinbase's trades are all
  // the member's own, so there the switch is hidden and every trade shows.
  const copyable = (conns || []).some((c) => c.platform === "etoro" && (scope === "all" || c.id === scope));
  const who = copyable ? whose : "own";
  const [period, setPeriod] = useState(() => remembered("period", periods[periods.length - 1], periods));
  const [doc, setDoc] = useState(null);
  const [state, setState] = useState("loading");
  const [toast, setToast] = useState("");
  // ⚡ The buttons answer first: the numbers on screen stay, dimmed with a spinner, while new ones are worked out, and a
  // section's (sometimes heavy) content is drawn just after its pill lights up.
  const [fetching, setFetching] = useState(false);
  const tabShown = useDeferredValue(tab);

  const [bad, setBad] = useState(null);
  const loadConns = () => connections().then((c) => { setConns(c); setBad(null); }).catch(async (e) => setBad(await whyFailed(e)));
  useEffect(() => { loadConns(); }, []);
  // 🧪 The eToro demo account gets its own tab once a demo key is saved (Admin › eToro demo lab), 21 Dec 2026
  const [hasDemo, setHasDemo] = useState(false);
  useEffect(() => { supabase.from("demo_trade_keys").select("user_id").limit(1).then(({ data }) => setHasDemo(!!(data && data.length))).catch(() => {}); }, []);
  // After a refresh: the platforms are asked again every 30 seconds for up to 10 minutes; when one has fetched its trades,
  // the page takes the new numbers by itself (only then, so the summary isn't read again for nothing).
  const watch = useRef(null);
  useEffect(() => () => clearInterval(watch.current), []);
  const follow = (ids, before) => {
    clearInterval(watch.current);
    const until = Date.now() + 10 * 60000;
    watch.current = setInterval(async () => {
      if (Date.now() > until) { clearInterval(watch.current); setToast(""); return; }
      try {
        const now = await connections();
        if (now.some((c) => ids.includes(c.id) && c.last_sync_at && c.last_sync_at !== before[c.id])) {
          forgetInsights(); setConns(now);
          if (ids.every((id) => { const c = now.find((x) => x.id === id); return !c || (c.last_sync_at && c.last_sync_at !== before[id]); })) {
            clearInterval(watch.current); setToast(T("Up to date."));
            setTimeout(() => setToast(""), 5000);
          }
        }
      } catch (e) { /* tried again in 30 seconds */ }
    }, 30000);
  };
  useEffect(() => { if (conns && scope !== "all" && scope !== "demo" && !conns.some((c) => c.id === scope)) setScope("all"); }, [conns]);   // a platform just disconnected

  useEffect(() => {
    if (!conns || !conns.length || scope === "demo") return;
    let live = true;
    setState((s) => (s === "ready" ? "ready" : "loading")); setFetching(true);
    insights(scope, who, period).then((row) => {
      if (!live) return;
      setFetching(false);
      if (!row) { setDoc(null); setState("none"); return; }
      setDoc(row); setState("ready");
    }).catch(() => { if (live) { setFetching(false); setState("error"); } });
    return () => { live = false; };
  }, [conns, scope, who, period]);

  const pick = (setter, key) => (v) => { setter(v); if (key) remember(key, v); };

  if (conns === null && bad) return <Failed what={T("Your Trade log couldn't be read.")} why={bad} again={() => { setBad(null); loadConns(); }} />;
  if (conns === null) return <div className="empty">{T("Loading your Trade Log…")}</div>;
  if (!LIMIT[plan]) {
    return (
      <section className="card">
        <h2>{T("Trade Log")}</h2>
        <p>{T("Connect your trading platform to see how your trades went and what the market looked like at the time. The Trade Log is part of the Plus, Pro and Elite plans.")}</p>
      </section>
    );
  }
  if (!conns.length) return <div className="page"><Connect onDone={() => { forgetInsights(); loadConns(); }} /><Disclaimer /></div>;

  const label = names(conns);
  // One row across the top: All platforms (with more than one), each platform A to Z, then ⚙️ Manage at the end.
  const sorted = conns.slice().sort((a, b) => String(label[a.id]).localeCompare(String(label[b.id])));
  const show = (k) => { setScope(k); if (manage) window.location.hash = "journal/trades"; };
  const platforms = (
    <nav className="tabs" aria-label={T("Platforms")}>
      {[...(conns.length > 1 ? [["all", T("All platforms")]] : []), ...sorted.map((c) => [c.id, label[c.id]]), ...(hasDemo ? [["demo", T("eToro demo")]] : [])].map(([k, l]) => {
        const on = !manage && (scope === k || (conns.length === 1 && scope !== "demo" && k !== "demo"));
        return <button key={k} type="button" className={on ? "on" : ""} aria-current={on ? "page" : undefined} onClick={() => show(k)}>{l}</button>;
      })}
      <a href="#journal/trades/manage" className={"tabend" + (manage ? " on" : "")} aria-current={manage ? "page" : undefined} title={T("Add, rename or disconnect platforms")}><Icon n="settings" size={16} /> {T("Manage")}</a>
    </nav>
  );
  if (manage) {
    return (
      <div className="page">
        {platforms}
        <Manage conns={conns} plan={plan} onChange={() => { forgetInsights(); loadConns(); }} />
        <Disclaimer />
      </div>
    );
  }
  if (scope === "demo") return <div className="page">{platforms}<DemoLog account={account} conns={conns} /><Disclaimer /></div>;
  // What this tab covers: one platform, or all of them on All platforms. Refresh asks only those, and the times say when
  // each of them last fetched its trades.
  const here = scope === "all" || conns.length === 1 ? conns : conns.filter((c) => c.id === scope);
  const refresh = async () => {
    try {
      const before = Object.fromEntries(here.map((c) => [c.id, c.last_sync_at]));
      const asked = await Promise.all(here.map((c) => rpc("tradelog_request_refresh", { p_id: c.id })));
      const ids = here.filter((c, i) => asked[i]).map((c) => c.id);
      if (ids.length) { setToast(T("Refresh requested. This page updates by itself when it's done (usually a few minutes).")); follow(ids, before); }
      else { setToast(T("Synced recently. Try again in a few minutes.")); setTimeout(() => setToast(""), 5000); }
    } catch (e) { setToast(T("Could not ask for a refresh. Please try again.")); setTimeout(() => setToast(""), 5000); }
  };
  const d = doc && doc.data;
  const classRow = d && d.edge && (d.edge.rows || []).find((r) => r.dim === "asset_class");
  const classes = classRow ? classRow.cells.map((c) => c.label) : [];

  return (
    <div className="page">
      {platforms}
      <div className="bar">
        <span className="meta">
          <span title={T("When MarketNavi last fetched the trades and positions from the platform")}>
            {here.length === 1
              ? (here[0].last_sync_at ? T("Trades fetched {when}", { when: stamp(here[0].last_sync_at) }) : T("Importing"))
              : T("Trades fetched: {list}", { list: here.map((c) => `${label[c.id]} ${c.last_sync_at ? stamp(c.last_sync_at) : T("importing")}`).join(" · ") })}
          </span>
          {doc && <span title={T("When the numbers on this page were last worked out from those trades")}>{" · " + T("Figures updated {when}", { when: stamp(doc.computed_at) })}</span>}
        </span>
        <div className="right">
          {toast && <span className="m">{toast}</span>}
          <button type="button" className="ghost" onClick={refresh}>{T("Refresh")}</button>
        </div>
      </div>

      <div className="bar">
        {copyable && (
          <div className="seg" role="group" aria-label={T("Whose trades")}>
            {[["own", T("Yours")], ["copied", T("Copied")], ["all", T("All")]].map(([k, l]) => (
              <button key={k} type="button" className={whose === k ? "on" : ""} aria-pressed={whose === k} onClick={() => pick(setWhose, "whose")(k)}>{l}</button>
            ))}
          </div>
        )}
        {periods.length > 1
          ? (
            <div className="chips" role="group" aria-label={T("Period")}>
              {periods.map((p) => (
                <button key={p} type="button" className={period === p ? "on" : ""} aria-pressed={period === p} onClick={() => pick(setPeriod, "period")(p)}>{PERIODS[p]()}</button>
              ))}
            </div>
          )
          : <span className="m">{T("Your plan shows the last year. Pro and Elite show your whole history.")}</span>}
        <Busy on={fetching && !!d} />
      </div>

      {state === "loading" && !d && <div className="empty">{T("Loading your Trade Log…")}</div>}
      {state === "none" && <div className="empty">{T("Your Trade Log is being worked out after the first sync. Check back in about 10 minutes.")}</div>}
      {state === "error" && !d && <div className="empty">{T("The Trade Log could not load just now.")}</div>}

      <div className={fetching && d ? "switching" : ""}>
      {d && (
        <nav className="tlpills" aria-label={T("Trade Log sections")}>
          {TABS.map(([k, l]) => (
            <button key={k} type="button" className={tab === k ? "on" : ""} aria-current={tab === k} onClick={() => pick(setTab, "tab")(k)}>{l()}</button>
          ))}
          <Busy on={tab !== tabShown} />
        </nav>
      )}
      <div className={tab !== tabShown ? "switching" : ""}>
      {/* the Performance figures sit under the tabs, so the tab row stays put whichever tab is open (Angus, 3 Dec 2026) */}
      {d && tabShown === "perf" && <Scorecard d={d} />}
      {d && tabShown === "perf" && <ClosedRow d={d} whose={who} />}
      {d && tabShown === "perf" && <Performance d={d} whose={who} names={label} etoro={scope === "all" ? conns.some((c) => c.platform === "etoro") : (conns.find((c) => c.id === scope) || {}).platform === "etoro"} />}
      {d && tabShown === "edge" && <Edge d={d} />}
      {d && tabShown === "risk" && <Risk d={d} />}
      {d && tabShown === "behav" && <><Behaviour d={d} /><Review account={account} classes={classes} /></>}
      {d && tabShown === "open" && <OpenNow d={d} admin={!!(account && account.admin)} />}
      {d && tabShown === "trades" && <TradesD scope={scope} whose={who} since={d.start} hideRewards={!!(d.rewards && d.rewards.count)} zone={account.zone} conns={conns} />}
      </div>
      </div>
      <Disclaimer />
    </div>
  );
}

function Disclaimer() {
  return <p className="sub" style={{ marginTop: 18 }}>{T("Read-only connections. Descriptive readings, not financial advice.")}</p>;
}

function Tile({ label, value, sub, cls, tip }) {
  return (
    <div className="tile" title={tip || ""}>
      <div className="l">{label}</div>
      <div className={"v " + (cls || "")}>{value}</div>
      <div className="s">{sub}</div>
    </div>
  );
}

function Scorecard({ d }) {
  const a = d.account;
  if (!a) return null;
  const b = a.bench || {};
  return (
    <section className="tiles hero" aria-label={T("Scorecard")}>
      <Tile label={T("Total return")} value={pct(a.total_pct)} cls={tone(a.total_pct)} sub={T("since {when}", { when: monthYear(a.from) })}
        tip={T("eToro's own daily return for your whole account, chained together. Money paid in or taken out doesn't move it.")} />
      <Tile label={T("Yearly average")} value={pct(a.yearly_pct, 1)} cls={tone(a.yearly_pct)} sub={T("compounded")}
        tip={T("The steady yearly return that ends at the same place.")} />
      <Tile label={T("Deepest fall")} value={pct(a.deepest.pct)} cls="bad" sub={`${monthYear(a.deepest.from)} – ${monthYear(a.deepest.to)}`}
        tip={T("The largest drop from a high point to a low.")} />
      <Tile label={T("Best year")} value={pct(a.best_year.pct)} cls={tone(a.best_year.pct)} sub={a.best_year.year} />
      <Tile label={T("Worst year")} value={pct(a.worst_year.pct)} cls={tone(a.worst_year.pct)} sub={a.worst_year.year} />
      <Tile label={T("Bitcoin, same days")} value={b.btc ? pct(b.btc.total) : "—"}
        sub={b.spx ? T("S&P 500: {v}", { v: pct(b.spx.total) }) : ""}
        tip={T("What simply holding each would have returned over the same days, to set your return against.")} />
    </section>
  );
}

// The chosen trades (Yours / Copied / All), closed in this period: the row that changes with the switch. The tiles
// above are the whole account, which eToro's daily return can't split.
function ClosedRow({ d, whose }) {
  const c = d.closed;
  const r = d.rewards;
  if (!c) return null;
  const title = { own: T("Your own closed trades"), copied: T("Copied closed trades"), all: T("All closed trades") }[whose];
  return (
    <section aria-label={title}>
      <div className="rowtitle">{title}</div>
      <div className="tiles closed">
        <Tile label={T("Result")} value={money(c.net)} cls={tone(c.net)} sub={T("{n} closed trades", { n: c.trades.toLocaleString() })} />
        <Tile label={T("Win rate")} value={pct(c.win_rate, 0, false)} sub={T("{w} wins, {l} losses", { w: c.wins.toLocaleString(), l: c.losses.toLocaleString() })} />
        <Tile label={T("Profit factor")} value={c.profit_factor == null ? "—" : c.profit_factor.toFixed(2)} sub={T("Gross wins divided by gross losses.")} />
        <Tile label={T("Average trade")} value={money(c.average)} cls={tone(c.average)} sub={c.fees < 0 ? T("Overnight credits: {v}", { v: money(-c.fees, false) }) : T("Fees: {v}", { v: money(c.fees, false) })} />
        {r && r.count > 0 && whose !== "copied" && (
          <Tile label={T("Staking rewards")} value={money(r.credited + r.result, false)} sub={T("{n} rewards and airdrops, not counted as trades", { n: r.count.toLocaleString() })}
            tip={T("eToro pays crypto staking rewards as small new positions each month. They are kept out of the trade numbers; this is what they were worth when sold.")} />
        )}
      </div>
    </section>
  );
}
