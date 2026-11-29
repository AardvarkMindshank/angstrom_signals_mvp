import React, { Suspense, lazy } from "react";
import { Tile } from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import Overview, { OverviewBar } from "./Overview.jsx";
import DailyLog from "./DailyLog.jsx";
import Review from "./Review.jsx";
import { useSwitch, linkProps, Busy } from "../../components/Switch.jsx";

const TradeLog = lazy(() => import("../tradelog/TradeLog.jsx"));
const TradeDetail = lazy(() => import("../tradelog/TradeDetail.jsx"));

// 📔 The Journal (29 Nov 2026, approved mock-ups): one place for the whole trading day, in order. Overview (the month at
// a glance) · Daily log (the morning's video, Outlook and Passage Plan and your plan points, then the market and your
// trades that day, then the evening check-in; the old Logbook lives here) · Trade log (the whole Trade Log, as before)
// · Review. Addresses: #journal, #journal/overview/<month>, #journal/day/<date>, #journal/trades[/manage], #journal/review.
// The old #logbook and #tradelog addresses come here (App.jsx).
export const JOURNAL_TABS = () => [["overview", T("Overview"), "#journal"], ["day", T("Daily log"), "#journal/day"],
  ["trades", T("Trade log"), "#journal/trades"], ["review", T("Review"), "#journal/review"]];

export default function Journal({ account, route }) {
  const tab = ["day", "trades", "review", "overview"].includes(route[1]) ? route[1] : "overview";
  const [shown, go, pending] = useSwitch(tab);
  return (
    <div className="page">
      <div className="bar jhead">
        <h1 className="ptitle"><Tile n="book-open" size={22} /> {T("Journal")}</h1>
        <nav className="jtabs" aria-label={T("Journal")}>
          {JOURNAL_TABS().map(([k, label, href]) => <a key={k} className={shown === k ? "on" : ""} aria-current={shown === k ? "page" : undefined} {...linkProps(k, href.slice(1), go)}>{label}</a>)}
        </nav>
        <Busy on={pending} />
        {tab === "overview" && <OverviewBar account={account} route={route} />}
      </div>
      <div className={pending ? "switching" : ""}>
      {tab === "overview" && <Overview account={account} route={route} />}
      {tab === "day" && <DailyLog account={account} day={route[2]} />}
      {tab === "trades" && route[2] !== "trade" && <Suspense fallback={<div className="empty">{T("Loading your Trade Log…")}</div>}><TradeLog account={account} view={route[2]} embedded /></Suspense>}
      {tab === "trades" && route[2] === "trade" && <Suspense fallback={<div className="empty">{T("Loading…")}</div>}><TradeDetail account={account} tref={route[3]} /></Suspense>}
      {tab === "review" && <Review account={account} />}
      </div>
    </div>
  );
}
