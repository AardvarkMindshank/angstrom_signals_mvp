import LongPressTip from "./components/LongPressTip.jsx";
import React, { Suspense, lazy, useEffect, useState, useTransition } from "react";
import Copyright from "./components/Copyright.jsx";
import PageError from "./components/PageError.jsx";
import { supabase, configured, arrival, arrived, me } from "./lib/supabase.js";
import { T, loadWords, pickLanguage } from "./lib/i18n.js";
import { applyTheme } from "./lib/theme.js";
import * as api from "./lib/api.js";
import SignIn, { SetPassword } from "./pages/SignIn.jsx";
import { TwoStepSignIn, codeNeeded } from "./components/TwoStep.jsx";
import Search from "./components/Search.jsx";
import SidePanel from "./components/SidePanel.jsx";
import { MemberCardHost } from "./components/MemberCard.jsx";
import { VideoHost } from "./components/VideoPlayer.jsx";
import Icon, { TONE } from "./components/Icon.jsx";
import Snapshot from "./pages/snapshot/Snapshot.jsx";
import Nda, { Signed } from "./components/Nda.jsx";
import { call, whyFailed } from "./lib/service.js";
import { settleZone, preferences, shareSettings, currentSettings, keepChoice } from "./lib/account.js";
import { play as playSound, soundFor } from "./lib/sound.js";
import { useUnread, seen, adminCount } from "./lib/unread.js";
import { warmAll } from "./lib/signalsCache.js";
import Failed from "./components/Failed.jsx";

// 🔴 The dot on a page's button (8 Dec 2026): Snapshot when "What changed" has a Trend crossing since you last
// looked; Journal when new trades or a weekly review came in (amber when an exchange connection stopped syncing).
function NavDot({ k }) {
  const m = useUnread();
  if (k === "snapshot" && m.snapshot > 0) return <i className="ndot general" title={T("A Trend reading crossed a colour border you alert on since you last looked")} />;
  if (k === "journal" && m.broken_connections > 0) return <i className="ndot warn" title={T("An exchange connection has stopped syncing. Open the Journal to fix it.")} />;
  if (k === "journal" && (m.journal_trades > 0 || m.journal_review > 0)) return <i className="ndot general" title={T("New trades or a new weekly review")} />;
  return null;
}
function AdminDot() {
  const m = useUnread();
  const n = adminCount(m);
  return n > 0 ? <b className="lamp direct" title={`${n} waiting: reports, feedback, beta requests, crew posts or new bulletins`}>{n > 99 ? "99+" : n}</b> : null;
}
// Opening a page marks it as seen.
function SeenPage({ page }) {
  useEffect(() => { if (["snapshot", "journal"].includes(page)) { const t = setTimeout(() => seen(page), 2000); return () => clearTimeout(t); } }, [page]);
  return null;
}
// Each page loads when first opened (the Snapshot, the usual first page, comes with the app).
// Each page's code, fetched ahead once the app has opened (so moving between pages never waits on a download).
const LOAD = {};
const Journal = lazy(LOAD.Journal = () => import("./pages/journal/Journal.jsx"));
LOAD.TradeLog = () => import("./pages/tradelog/TradeLog.jsx");
// ❓ The help icon opens the Help topic and tab for the page you're on (10 Dec 2026, Angus): #help/<topic>/<tab>.
function helpFor(route) {
  const [p, a, b] = route;
  const sub = (b || "").toLowerCase();
  if (p === "help") return route.join("/");
  if (p === "asset") return sub === "readings" ? "help/asset/readings" : sub === "news" || sub === "community" ? "help/asset/news"
    : sub === "derivatives" || sub === "earnings" || sub === "conditions" || sub === "drivers" ? "help/asset/derivatives" : "help/asset/page";
  if (p === "canvas") return `help/lattice/${{ groups: "groups", sets: "sets", radar: "radar", funnels: "funnels", soundings: "soundings" }[a] || "groups"}`;
  if (p === "journal") return `help/journal/${a === "day" ? "day" : a === "trades" ? "trades" : "review"}`;
  if (p === "settings") return a === "alerts" ? "help/alerts/settings" : a === "about" ? "help/start" : "help/start/settings";
  return { snapshot: "help/snapshot", signals: "help/signals", mood: "help/sentiment", tides: "help/tides", ripples: "help/ripples",
    alerts: "help/alerts", trade: "help/trade" }[p] || "help/start";
}
const Asset = lazy(LOAD.Asset = () => import("./pages/asset/Asset.jsx"));
const FeedbackTab = lazy(() => import("./components/FeedbackTab.jsx"));
const Settings = lazy(LOAD.Settings = () => import("./pages/settings/Settings.jsx"));
const SearchPage = lazy(LOAD.SearchPage = () => import("./pages/SearchPage.jsx"));
const Signals = lazy(LOAD.Signals = () => import("./pages/signals/Signals.jsx"));
const Tides = lazy(LOAD.Tides = () => import("./pages/tides/Tides.jsx"));
const Mood = lazy(LOAD.Mood = () => import("./pages/mood/Mood.jsx"));
const Alerts = lazy(LOAD.Alerts = () => import("./pages/alerts/Alerts.jsx"));
const Lattice = lazy(LOAD.Lattice = () => import("./pages/lattice/Lattice.jsx"));
const Help = lazy(LOAD.Help = () => import("./pages/help/Help.jsx"));
const Ripples = lazy(LOAD.Ripples = () => import("./pages/ripples/Ripples.jsx"));
const Screen = lazy(() => import("./pages/screen/Screen.jsx"));
const Admin = lazy(LOAD.Admin = () => import("./pages/admin/Admin.jsx"));
const Trade = lazy(LOAD.Trade = () => import("./pages/trade/Trade.jsx"));
const TradeTicket = lazy(LOAD.TradeTicket = () => import("./pages/trade/TradeTicket.jsx"));
const TradeGeorge = lazy(() => import("./pages/trade/Trade.jsx").then((m) => ({ default: m.George })));

// The MarketNavi app. Every page has moved across from the classic (Streamlit) app, which is being retired.
const PAGES = [["snapshot", () => T("Snapshot"), "camera"], ["signals", () => T("Watchlists"), "activity"], ["tides", () => T("Tides"), "waves-horizontal"], ["ripples", () => T("Ripples"), "radio"], ["canvas", () => T("Canvas"), "sailboat"], ["trade", () => T("Trade"), "ship"], ["journal", () => T("Journal"), "book-open"]];
// what each page is for: the hover note, and on a phone a long press (21 Dec 2026)
const PAGE_TIP = () => ({ snapshot: T("Your day at a glance: getting started, the daily videos and the tide."), signals: T("The assets you follow, with their readings."),
  tides: T("The big forces moving every market: money and rates, growth and credit, safe havens and rotation."), ripples: T("Every story we read, as it lands, and which assets it touches."),
  canvas: T("Build your own scans from signals: Groups, Sets and Radar Scan."), trade: T("Plan, place and manage your trades, with George's insights at the side."),
  journal: T("Your daily log and your Trade Log.") });

// The address after # picks the page: #journal/day, or #asset/<asset key>/<tab>.
// The Logbook and the Trade Log moved into the Journal (29 Nov 2026): their old addresses (in alerts, emails, guides and
// bookmarks) are turned into the new ones in place.
export function moved(hash) {
  const h = String(hash || "").replace(/^#/, "");
  if (h === "logbook" || h.startsWith("logbook/")) return "journal/day";
  if (h === "tradelog" || h.startsWith("tradelog/")) return "journal/trades" + h.slice("tradelog".length);
  // Lattice became Canvas and Prism became Radar (29 Nov 2026): old links and bookmarks still land
  if (h === "lattice" || h.startsWith("lattice/")) return ("canvas" + h.slice("lattice".length)).replace(/^canvas\/prism(?=\/|$)/, "canvas/radar");
  if (h === "canvas/prism" || h.startsWith("canvas/prism/")) return "canvas/radar" + h.slice("canvas/prism".length);
  if (h === "settings/lattice") return "settings/canvas";
  return null;
}
// Watchlists remembers Crypto or Equities (this browser): the menu's plain #signals opens the one last chosen.
function watchMarket(asked) {
  const ok = (m) => ["crypto", "equity", "commodity", "forex"].includes(m);
  // the market last opened: on this account (every device), and in this browser for a quick first draw
  if (ok(asked)) {
    try { localStorage.setItem("mn_watch_market", asked); } catch (e) { /* private mode */ }
    if (currentSettings().watch_market !== asked && Object.keys(currentSettings()).length) keepChoice({ watch_market: asked });
    return asked;
  }
  if (ok(currentSettings().watch_market)) return currentSettings().watch_market;
  try { const m = localStorage.getItem("mn_watch_market"); if (ok(m)) return m; } catch (e) { /* private mode */ }
  return "crypto";
}
function readRoute() {
  const to = moved(window.location.hash);
  if (to) { try { window.history.replaceState(null, "", "#" + to); } catch (e) { /* old browser */ } }
  const parts = (to || window.location.hash.replace(/^#/, "")).split("/").map((p) => { try { return decodeURIComponent(p); } catch (e) { return p; } });
  return parts[0] ? parts : ["snapshot"];
}

export default function App() {
  const [session, setSession] = useState(undefined);
  const [account, setAccount] = useState(null);
  const [ready, setReady] = useState(false), [noStart, setNoStart] = useState(null);
  const [route, setRoute] = useState(readRoute);
  // ⚡ The menu answers first: the pressed page is highlighted at once, with a thin bar under the menu, while its code
  // and content are on their way (the old page stays on screen until then).
  const [routing, startRoute] = useTransition();
  const [askedPage, setAskedPage] = useState(null);
  const [signed, setSigned] = useState(null);
  // 🔑 Arrived from a welcome or Forgot password link: choose a password first.
  const [needPassword, setNeedPassword] = useState(() => !!(arrival && arrival.access_token && ["invite", "recovery", "magiclink"].includes(arrival.type)));
  const [needCode, setNeedCode] = useState(false), [stepDone, setStepDone] = useState(0);
  const page = route[0];
  const shownPage = askedPage || page;
  useEffect(() => { setAskedPage(null); }, [route]);

  useEffect(() => {
    applyTheme({});
    if (!configured) { setSession(null); return; }
    arrived.then(() => supabase.auth.getSession()).then(({ data }) => setSession(data.session || null));
    const { data } = supabase.auth.onAuthStateChange((_event, s) => setSession(s || null));
    return () => data.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    let live = true;
    if (session === undefined) return;
    (async () => {
      if (!session) { await loadWords(pickLanguage(null)); if (live) setReady(true); return; }
      const user = session.user;
      // 🔐 Two-step sign-in on this account and not yet given for this sign-in: the code comes first.
      if (await codeNeeded()) { await loadWords(pickLanguage(null)); if (live) { setNeedCode(true); setReady(true); } return; }
      if (live) setNeedCode(false);
      // A barred account is signed out here too, as in the classic app.
      try { if (await api.rpc("account_barred")) { await supabase.auth.signOut(); return; } } catch (e) { /* no check function: carry on */ }
      // ✍️ Whether this tester still has to sign the beta NDA (checked on the data service, nda.py's own rules).
      // Asked at every start; a device where this account was last told "nothing to sign" opens without waiting for the answer, and shows the NDA
      // if it has changed (1 Jan 2027: one slow answer kept the whole app waiting 16 to 21 seconds).
      const ask = call("/nda", { timeout: 45000 }).catch(() => null), known = `mn_nda_clear_${user.id}`;
      const clear = (() => { try { return localStorage.getItem(known) === "1"; } catch (e) { return false; } })();
      const note = (n) => { try { if (n && !n.needed && !n.unknown) localStorage.setItem(known, "1"); else if (n) localStorage.removeItem(known); } catch (e) { /* private window */ } };
      let settings, plan, nda, late = null;
      try { [settings, plan, nda] = await Promise.all([api.settings(user.id), api.plan(user.id), clear ? null : ask]); }
      catch (e) { const why = await whyFailed(e); if (live) { setNoStart(why); setReady(true); } return; }
      ask.then((n) => { note(n); if (clear && live && n) { late = n; setAccount((a) => (a && a.user.id === user.id ? { ...a, nda: n } : a)); } });
      if (live) setNoStart(null);
      applyTheme(settings);
      shareSettings(settings);                        // saves update it in place (lib/account.js)
      await loadWords(pickLanguage(settings.language));
      // The admin role only shows the Admin link; the admin lists themselves are checked by the database.
      let admin = false;
      try { admin = (await api.rpc("is_admin")) === true; } catch (e) { /* no check function: not an admin */ }
      if (live) { setAccount({ user, settings, plan, admin, nda: nda || late, zone: settings.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone }); setReady(true); }
      settleZone().catch(() => { /* tried again next sign-in */ });
    })();
    return () => { live = false; };
  }, [session && session.user && session.user.id, session === null, stepDone]);

  // A new page keeps the one on screen until its code is ready (no flash of "Loading…"), and opens at the top.
  useEffect(() => {
    const f = () => {
      const next = readRoute();
      setAskedPage(next[0]);
      startRoute(() => setRoute((cur) => { if (cur[0] !== next[0]) window.scrollTo(0, 0); return next; }));
    };
    window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f);
  }, []);
  // Tell the database this account has the app open (the admin Members list: last seen, visits, time in the app), at
  // most once a minute while the tab is in view, as the classic app does.
  useEffect(() => {
    if (!account) return;
    let last = 0;
    const touch = () => { if (document.visibilityState !== "visible" || Date.now() - last < 60000) return; last = Date.now(); supabase.rpc("touch_activity").then(() => {}, () => {}); };
    touch();
    const t = setInterval(touch, 120000);
    document.addEventListener("visibilitychange", touch);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", touch); };
  }, [!!account]);
  // 👋 A new account that was invited: the inviter gets their 100 social points (once; the database checks).
  useEffect(() => { if (account) supabase.rpc("claim_invite_points").then(() => {}, () => {}); }, [!!account]);
  useEffect(() => {
    if (!account) return;
    const idle = window.requestIdleCallback || ((fn) => setTimeout(fn, 1500));
    idle(() => Object.values(LOAD).forEach((load) => load().catch(() => {})));
    // ⚡ The Watchlists tables, a few seconds after the app opens, so they open fresh (8 Dec 2026).
    const t = setTimeout(() => idle(() => warmAll(account.settings)), 4000);
    return () => clearTimeout(t);
  }, [!!account]);

  if (!ready) return <Boot />;
  if (noStart && session) return <div className="boot"><div className="bootin"><Failed what={T("MarketNavi couldn't open.")} why={noStart} again={() => { setReady(false); setNoStart(null); setStepDone((n) => n + 1); }} /></div></div>;
  if (!configured) return <div className="boot">{T("The new app isn't set up yet.")}</div>;
  if (!session) return <SignIn />;
  if (needCode && session) return <TwoStepSignIn onDone={() => { setNeedCode(false); setReady(false); setStepDone((n) => n + 1); }} />;
  if (needPassword) return <SetPassword type={arrival.type} email={session.user.email || ""} onDone={() => setNeedPassword(false)} />;
  if (account && account.nda && account.nda.needed && !signed) {
    return <div className="shell"><header className="top"><a className="brand" href="#snapshot" aria-label="MarketNavi"><img src={`${import.meta.env.BASE_URL}logo.png?v=b2`} alt="" width="28" height="28" /><span>MarketNavi</span></a></header>
      <main className="main"><Nda info={account.nda} onDone={(copy) => { setSigned(copy); setAccount({ ...account, nda: { ...account.nda, needed: false } }); }} /></main><Copyright /></div>;
  }
  if (page === "ndapreview" && account && account.admin && account.nda && account.nda.title) {
    return <div className="shell"><main className="main"><Nda info={account.nda} preview onClose={() => { window.location.hash = "admin/beta"; }} /></main></div>;
  }

  // 🖥️ A pop-out screen: the chart or Ripples alone in its own window (signed in already: same site, same session)
  if (page === "screen" && account) {
    return <Suspense fallback={<div className="boot" />}><PageError place={route.join("/")}><Screen kind={route[1]} start={route[2]} account={account} /></PageError></Suspense>;
  }

  return (
    <div className="shell">
      <NotSaved />
      <LongPressTip />{/* a long press shows a control's explanation on a phone (21 Dec 2026) */}
      <SeenPage page={page} />{/* opening Snapshot or Journal clears its dot (21 Dec 2026: this sat in the NDA screen only, so the dots never cleared) */}
      {routing && <div className="navbusy" aria-hidden="true" />}
      <header className="top">
        <a className="brand" href="#snapshot" aria-label="MarketNavi">
          <img src={`${import.meta.env.BASE_URL}logo.png?v=b2`} alt="" width="28" height="28" />
          <span>MarketNavi</span>
          <span className="beta" title={T("MarketNavi is in closed beta while we build it with experienced traders.")}>{T("Beta")}</span>
        </a>
        <Search />
        <nav className="pages" aria-label={T("Pages")}>
          {PAGES.filter(([k]) => k !== "trade" || (account && account.admin)).map(([k, label, icon]) => <a key={k} href={`#${k}`} className={shownPage === k ? "on" : ""} aria-current={shownPage === k ? "page" : undefined} title={PAGE_TIP()[k]}
            onClick={(e) => { if (e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey) setAskedPage(k); }} style={{ "--pc": `var(--t-${TONE[icon] || "gold"})` }}><Icon n={icon} size={20} /><span>{label()}</span><NavDot k={k} /></a>)}
        </nav>
        <div className="right">
          <MemberCardHost />
          <SidePanel onScreen={page === "asset" ? `The person is looking at the asset page for ${route[1]} (${route[2] || "chart"} tab).` : page === "search" ? `The person searched for “${route[1]}”.` : `The person is on the ${page} page.`} />
          <VideoHost />
          {account && <Suspense fallback={null}><FeedbackTab /></Suspense>}
          <Bell on={page === "alerts"} />
          {account && account.admin && <a className={"ghost icon" + (page === "admin" ? " on" : "")} href="#admin" title="Admin" aria-label="Admin" aria-current={page === "admin" ? "page" : undefined} style={{ position: "relative" }}><Icon n="shield" /><AdminDot /></a>}
          <a className={"ghost icon" + (page === "help" ? " on" : "")} href={`#${helpFor(route)}`} title={T("Help and guides")} aria-label={T("Help and guides")} aria-current={page === "help" ? "page" : undefined}><Icon n="circle-question-mark" /></a>
          <a className={"ghost icon" + (page === "settings" ? " on" : "")} href="#settings" title={T("Settings")} aria-label={T("Settings")} aria-current={page === "settings" ? "page" : undefined}>
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></svg>
          </a>
        </div>
      </header>
      <main className="main">
        {signed && <Signed copy={signed} onClose={() => setSigned(null)} />}
        <PageError place={route.join("/")}>
        <Suspense fallback={<div className="page"><div className="empty" style={{ height: 300 }}>{T("Loading…")}</div></div>}>
        {page === "snapshot" && account && <Snapshot account={account} />}
        {page === "signals" && account && <Signals key={watchMarket(route[1])} market={watchMarket(route[1])} mode={route[2]} account={account} />}
        {page === "tides" && account && <Tides account={account} />}
        {page === "alerts" && account && <Alerts />}
        {page === "mood" && account && <Mood key={route[1] || "crypto"} market={route[1] || "crypto"} account={account} />}
        {page === "journal" && account && <Journal account={account} route={route} />}
        {page === "asset" && account && <Asset key={route[1]} assetKey={route[1]} tab={route[2]} account={account} />}
        {page === "search" && account && <SearchPage key={route[1]} q={route[1] || ""} />}
        {page === "settings" && account && <Settings account={account} section={route[1]} />}
        {page === "ripples" && account && <Ripples key={route[2] || "r"} q={route[1]} story={route[2]} />}
        {page === "canvas" && account && <Lattice section={route[1]} start={route[2]} />}
        {page === "help" && account && <Help topic={route[1]} tab={route[2]} account={account} />}
        {page === "trade" && account && (!account.admin ? <Snapshot account={account} />
          : route[1] === "ticket" && route[2] ? <TradeTicket key={route[2] + (route[3] || "")} assetKey={route[2]} view={route[3]} /> : route[1] === "george" ? <TradeGeorge /> : <Trade />)}     {/* admins only until the wizard (10 Dec 2026) */}
        {page === "admin" && account && (account.admin ? <Admin section={route[1]} account={account} /> : <Snapshot account={account} />)}
        </Suspense>
        </PageError>
      </main>
      <Copyright />
    </div>
  );
}

// 🔔 Alerts, with how many are unread (checked when the app opens and every minute). A new alert plays its sound
// when the member has sounds on (Settings → Alerts → Sounds; lib/sound.js).
function Bell({ on }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true, since = new Date().toISOString(), prefs = null, prefsAt = 0;
    const count = async () => {
      try {
        const u = await me();
        const { count: c } = await supabase.from("user_notifications").select("id", { count: "exact", head: true })
          .eq("user_id", u.user.id).eq("is_read", false).neq("alert_type", "group_invite").not("alert_type", "like", "%_HELD");
        if (live) setN(c || 0);
        if (Date.now() - prefsAt > 5 * 60000) { prefs = ((await preferences()).settings || {}).alert_sound || null; prefsAt = Date.now(); }
        if (prefs && prefs.on && document.visibilityState === "visible") {
          const { data } = await supabase.from("user_notifications").select("alert_type,created_at").eq("user_id", u.user.id)
            .gt("created_at", since).neq("alert_type", "test").not("alert_type", "like", "%_HELD").order("created_at", { ascending: false }).limit(5);
          if (data && data.length) { since = data[0].created_at; const s = soundFor(prefs, data[0].alert_type); if (s) playSound(s); }
        }
      } catch (e) { /* no count */ }
    };
    count();
    const t = setInterval(count, 60000);
    const fresh = () => { prefsAt = 0; };
    window.addEventListener("mn-settings", fresh);
    const f = () => count();
    window.addEventListener("hashchange", f);
    return () => { live = false; clearInterval(t); window.removeEventListener("hashchange", f); window.removeEventListener("mn-settings", fresh); };
  }, []);
  return (
    <a className={"ghost icon bell" + (on ? " on" : "")} href="#alerts" title={n ? T("{n} unread alerts", { n }) : T("Alerts")} aria-label={n ? T("{n} unread alerts", { n }) : T("Alerts")}>
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10 21a2 2 0 0 0 4 0" /></svg>
      {n > 0 && <span className="badge">{n > 99 ? "99+" : n}</span>}
    </a>
  );
}

// The loading screen: the full logo (day or night), and a quiet word under it.
// A choice that couldn't be saved (lib/account.js keepChoice), said once at the foot of the screen
function NotSaved() {
  const [on, setOn] = useState(false);
  useEffect(() => {
    let t;
    const f = (e) => { setOn(e.detail && e.detail.shown ? "shown" : "back"); clearTimeout(t); t = setTimeout(() => setOn(false), 5000); };
    window.addEventListener("mn:notsaved", f);
    return () => { window.removeEventListener("mn:notsaved", f); clearTimeout(t); };
  }, []);
  return <div className={"toast" + (on ? " show" : "")} role="status" aria-live="polite">{on === "shown" ? T("Changed here, but not saved for next time.") : on ? T("That didn't save. Please try again.") : ""}</div>;
}

function Boot() {
  let night = false;
  try { const m = localStorage.getItem("mn_ui_mode") || "auto"; night = m === "night" || (m === "auto" && window.matchMedia("(prefers-color-scheme: dark)").matches); } catch (e) { /* day */ }
  return (
    <div className="boot">
      <div className="bootin">
        <img src={`${import.meta.env.BASE_URL}brand/full-${night ? "dark" : "light"}.png?v=b2`} alt="MarketNavi" width="300" />
        <span>{T("Loading…")}</span>
      </div>
    </div>
  );
}

