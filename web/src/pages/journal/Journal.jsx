import React, { Suspense, lazy, useEffect, useState } from "react";
import { Tile } from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { supabase } from "../../lib/supabase.js";
import Overview, { OverviewBar } from "./Overview.jsx";
import DailyLog from "./DailyLog.jsx";
import { latestReviewAt } from "../../lib/journal.js";
import Review from "./Review.jsx";
import { useSwitch, linkProps, Busy } from "../../components/Switch.jsx";

const TradeLog = lazy(() => import("../tradelog/TradeLog.jsx"));
const TradeDetail = lazy(() => import("../tradelog/TradeDetail.jsx"));

// 📔 The Journal (29 Nov 2026, approved mock-ups): one place for the whole trading day, in order. Overview (the month at
// a glance) · Daily log (the morning's video, Outlook and Passage Plan and your plan points, then the market and your
// trades that day, then the check-in; the old Logbook lives here) · Trade log (the whole Trade Log, as before)
// · Review. Addresses: #journal, #journal/overview/<month>, #journal/day/<date>, #journal/trades[/manage], #journal/review.
// The old #logbook and #tradelog addresses come here (App.jsx).
export const JOURNAL_TABS = () => [["overview", T("Overview"), "#journal"], ["day", T("Daily log"), "#journal/day"],
  ["trades", T("Trade log"), "#journal/trades"], ["review", T("Review"), "#journal/review"]];

const JOURNAL_TIP = () => ({ overview: T("Your week, month or quarter at a glance: days journaled, course kept and results."), day: T("Each day: the course you charted, your check-in and the trades you made."),
  trades: T("Every trade from your connected platforms, with what the market looked like at the time."), review: T("Your weekly and monthly written review: what your trading shows.") });

export default function Journal({ account, route }) {
  const tab = ["day", "trades", "review", "overview"].includes(route[1]) ? route[1] : "overview";
  const [shown, go, pending] = useSwitch(tab);
  // A gold dot on Review while there's a review written since you last opened that tab (remembered on this device).
  const [newRev, setNewRev] = useState(null);
  useEffect(() => { latestReviewAt().then(setNewRev).catch(() => {}); }, []);
  const seen = (() => { try { return localStorage.getItem("ang-review-seen") || ""; } catch { return ""; } })();
  useEffect(() => { if (tab === "review" && newRev) { try { localStorage.setItem("ang-review-seen", newRev); } catch { /* private mode */ } } }, [tab, newRev]);
  const dot = newRev && newRev > seen && tab !== "review";
  return (
    <div className="page">
      <div className="bar jhead">
        <h1 className="ptitle"><Tile n="book-open" size={22} /> {T("Journal")}</h1>
        <nav className="jtabs" aria-label={T("Journal")}>
          {JOURNAL_TABS().map(([k, label, href]) => <a key={k} className={shown === k ? "on" : ""} aria-current={shown === k ? "page" : undefined} title={JOURNAL_TIP()[k]} {...linkProps(k, href.slice(1), go)}>{label}{k === "review" && dot && <i className="jnewdot" title={T("New review ready")} aria-label={T("New review ready")} />}</a>)}
        </nav>
        <Busy on={pending} />
        {tab === "overview" && <OverviewBar account={account} route={route} />}
      </div>
      <div className={pending ? "switching" : ""}>
      {tab === "overview" && <Overview account={account} route={route} />}
      {tab === "day" && <DailyLog account={account} day={route[2]} />}
      {tab === "trades" && route[2] === "purpose" && <PurposeJump conn={route[3]} pid={route[4]} />}
      {tab === "trades" && route[2] !== "trade" && route[2] !== "purpose" && <Suspense fallback={<div className="empty">{T("Loading your Trade Log…")}</div>}><TradeLog account={account} view={route[2]} embedded /></Suspense>}
      {tab === "trades" && route[2] === "trade" && <Suspense fallback={<div className="empty">{T("Loading…")}</div>}><TradeDetail account={account} tref={route[3]} ask={route[4]} /></Suspense>}
      {tab === "review" && <Review account={account} />}
      </div>
    </div>
  );
}

// 🎫 The no-purpose reminder's link (tradelog_purpose.py): #journal/trades/purpose/<connection>/<position>. Positions
// get a new row id each time a platform is read, so the link names the platform's own position id; this finds the
// trade's page (open, or closed since) and opens its purpose sheet.
function PurposeJump({ conn, pid }) {
  const [miss, setMiss] = useState(false);
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const id = decodeURIComponent(String(pid || "")), c = decodeURIComponent(String(conn || ""));
        const open = await supabase.from("trade_open_positions").select("id").eq("connection_id", c).eq("position_id", id).limit(1);
        if (open.data && open.data[0]) { if (live) window.location.replace(`#journal/trades/trade/p${open.data[0].id}/purpose`); return; }
        const shut = await supabase.from("trade_round_trips").select("id").eq("connection_id", c).eq("position_id", id).limit(1);
        if (shut.data && shut.data[0]) { if (live) window.location.replace(`#journal/trades/trade/t${shut.data[0].id}/purpose`); return; }
      } catch (e) { /* shown below */ }
      if (live) setMiss(true);
    })();
    return () => { live = false; };
  }, [conn, pid]);
  return <div className="empty">{miss ? <>{T("That trade isn't in your Trade log.")} <a className="linkish" href="#journal/trades">{T("Back to the Trade log")} ›</a></> : T("Loading…")}</div>;
}

