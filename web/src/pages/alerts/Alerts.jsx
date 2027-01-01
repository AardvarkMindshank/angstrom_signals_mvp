import React, { useEffect, useState } from "react";
import { useDelayed, UndoButton } from "../../components/Confirm.jsx";
import Icon, { Tile } from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { supabase, me } from "../../lib/supabase.js";
import { watchlists } from "../../lib/assets.js";
import { stamp } from "../../lib/format.js";
import { assetHref } from "../../components/Search.jsx";
import { alertText } from "../asset/words.js";
import PriceAlertSheet from "../../components/PriceAlert.jsx";
import { myPriceAlerts, deletePriceAlert, sheetAsset } from "../../lib/priceAlerts.js";
import { ConfirmPop } from "../../components/Confirm.jsx";
import { usd, dayMonth } from "../../lib/format.js";
import { read, rows } from "../../lib/store.js";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";

// 🔔 Your alerts: unread first, then newest. A click opens what it is about (an asset on its chart, a market's
// sentiment, a funnel's Candidates). Read alerts can be cleared; a reading still past its line stays latched, so it
// does not alert again until it comes back (alerts.dismiss_read_alerts), exactly as in the classic app.
const OPEN = ["BULLISH_THRESHOLD", "BEARISH_THRESHOLD", "TREND_UP", "TREND_DOWN", "STRETCH_UP", "STRETCH_DOWN", "FLOW_UP", "FLOW_DOWN"];
const HELD = OPEN.map((k) => k + "_HELD");
const QUIET = ["invite_joined", "group_invite", "group_joined", "moderation_warning", "report_update"];
const ICON = { TREND_UP: "trending-up", TREND_DOWN: "trending-down", STRETCH_UP: "target", STRETCH_DOWN: "target", FLOW_UP: "audio-lines", FLOW_DOWN: "audio-lines", BULLISH_THRESHOLD: "globe", BEARISH_THRESHOLD: "globe",
  funnel: "funnel", study: "microscope", chart_share: "share", group_invite: "users", invite_joined: "users", group_joined: "users", moderation_warning: "triangle-exclamation-point", report_update: "shield", autowatch: "star", price_health: "triangle-exclamation-point", bulletin: "megaphone", breaking: "megaphone",
  // 🌊 news alerts (news_alerts.py)
  news_mine: "newspaper", news_spike: "flame", news_tone: "activity", news_big: "megaphone", news_topic: "layers", news_quiet: "circle-question-mark",
  news_search: "search", news_digest: "radio", journal_review: "notebook-pen", prism: "radar",
  // 🔔 company events and positioning (dividend_alerts.py, insight_alerts.py)
  dividend: "calendar", analyst: "user-check", insider: "users", crowding: "gauge", split: "arrow-up-down",
  // 🔔 price alerts you set, and the automatic ones for your positions (stop hit, nearing a ladder order or the forced close)
  price: "bell-ring", position_stop: "shield", position_ladder: "layers", position_margin: "triangle-exclamation-point",
  // 🎫 trades: an order filled or a position closed, on the eToro demo for now (service/demo_watch.py)
  trade: "ticket" };

// The kinds of alert, each with its icon: a row of them at the top filters the list, as the icon filters of the Set
// lists do (tap one to show only that kind, tap it again to show all). Only kinds with alerts in the list show.
const CATS = [
  ["price", "bell-ring", () => T("Price alerts"), (t) => t === "price" || t.startsWith("position_")],
  ["trade", "ticket", () => T("Trades: orders filled and positions closed"), (t) => t === "trade"],
  ["readings", "activity", () => T("Readings: Trend, Stretch or Flow crossed a colour border"), (t) => /^(TREND|STRETCH|FLOW)_/.test(t)],
  ["market", "globe", () => T("Market sentiment crossed a colour border"), (t) => /^(BULLISH|BEARISH)_THRESHOLD$/.test(t)],
  ["news", "radio", () => T("News, from Ripples"), (t) => t.startsWith("news_")],
  ["radar", "radar", () => T("Radar scans"), (t) => t === "prism"],
  ["funnel", "funnel", () => T("Funnels: new Candidates"), (t) => t === "funnel"],
  ["study", "microscope", () => T("Studies"), (t) => t === "study"],
  ["events", "calendar", () => T("Company events: ex-dividend dates, analysts, insiders, splits and crowded futures"), (t) => ["dividend", "analyst", "insider", "split", "crowding"].includes(t)],
  ["journal", "notebook-pen", () => T("Journal and watchlist"), (t) => t === "journal_review" || t === "autowatch"],
  ["community", "users", () => T("Community"), (t) => [...QUIET, "chart_share"].includes(t)],
  ["us", "megaphone", () => T("From MarketNavi"), (t) => ["broadcast", "bulletin", "breaking", "price_health"].includes(t)],
];
const catOf = (t) => (CATS.find((c) => c[3](String(t || ""))) || [""])[0];

export default function Alerts() {
  const [got, setGot] = useState(null), [bad, setBad] = useState(null), [msg, setMsg] = useState("");
  const [wl, setWl] = useState({ crypto: {}, equity: {} });
  const [busy, setBusy] = useState(false);
  const load = async () => {
    try {
      const u = await me();
      try { await supabase.rpc("expire_my_group_invites"); } catch (e) { /* not installed */ }
      const l = await rows(supabase.from("user_notifications").select("*").eq("user_id", u.user.id)
        .not("alert_type", "in", `(${[...HELD, "test"].join(",")})`).order("created_at", { ascending: false }).limit(60));
      setGot(l); setBad(null);
    } catch (e) { setBad(await whyFailed(e)); }
  };
  useEffect(() => { load(); watchlists().then(setWl).catch(() => {}); }, []);
  const isAlert = (n) => n.alert_type !== "group_invite";
  const act = async (what) => {
    setBusy(true); setMsg("");
    try {
      const u = await me(), uid = u.user.id;
      if (what === "read" || what === "all") await read(supabase.from("user_notifications").update({ is_read: true }).eq("user_id", uid).neq("alert_type", "group_invite"));
      if (what === "clear" || what === "all") {
        for (const k of OPEN) await read(supabase.from("user_notifications").update({ alert_type: k + "_HELD", is_read: true }).eq("user_id", uid).eq("is_read", true).eq("alert_type", k));
        await read(supabase.from("user_notifications").delete().eq("user_id", uid).eq("is_read", true).neq("alert_type", "group_invite")
          .not("alert_type", "in", `(${[...HELD, "moderation_warning", "report_update"].join(",")})`));
      }
    } catch (e) { setMsg(T("That didn't save. Please try again.")); }
    await load(); setBusy(false);
  };
  const open = async (n) => {
    if (!n.is_read && isAlert(n)) { supabase.from("user_notifications").update({ is_read: true }).eq("id", n.id).then(() => {}, () => {}); }
  };
  // The name as the watchlist has it now ("Polkadot (DOT)"), not as an old alert stored it ("Dot").
  const shownName = (n) => {
    if (n.alert_type === "autowatch") return T("Watchlist");
    if (n.alert_type === "journal_review") return T("Journal review");
    if (n.alert_type === "price_health") return "Price health";      // admins only (Admin is English)
    if (n.alert_type === "bulletin") return "Breaking-news special";
    if (n.alert_type === "breaking") return T("Breaking news");        // a published bulletin, for every member
    if (n.alert_type === "broadcast") return "MarketNavi.ai";        // a message from us (Admin → Broadcast)
    if (String(n.alert_type).startsWith("news_")) return n.asset_name || T("Ripples");
    const s = String(n.asset_symbol || "").trim();
    const c = s && Object.keys(wl.crypto || {}).find((k) => k.toLowerCase() === s.toLowerCase());
    const v = c ? (wl.crypto || {})[c] : null;
    return (typeof v === "string" && v) || n.asset_name || T("Alert");
  };
  const target = (n) => {
    const s = String(n.asset_symbol || "").trim();
    if (s.toLowerCase().startsWith("market:")) return `#mood/${s.slice(7).toLowerCase() === "stock" ? "stock" : "crypto"}`;
    if (n.alert_type === "autowatch") return "#settings/markets";
    if (n.alert_type === "trade" && s.startsWith("purpose:")) {   // 🎫 "purpose:<connection>:<position>": its purpose sheet
      const [, c, pid] = s.split(":");
      return `#journal/trades/purpose/${encodeURIComponent(c || "")}/${encodeURIComponent(pid || "")}`;
    }
    if (n.alert_type === "trade") {                      // 🎫 "ticket:<asset key>:<view>": opens the ticket there
      const m = /^ticket:((?:Crypto|Stock)\|[^:]+):(.*)$/.exec(s);
      return m ? `#trade/ticket/${encodeURIComponent(m[1])}${m[2] ? "/" + encodeURIComponent(m[2]) : ""}` : "#journal/trades";
    }
    if (n.alert_type === "journal_review") return "#journal/review";
    if (n.alert_type === "price_health") return "#admin/system";
    if (n.alert_type === "bulletin") return "#admin/bulletins";
    if (n.alert_type === "breaking") return "#snapshot";
    if (n.alert_type === "broadcast") return null;
    if (["dividend", "analyst", "insider"].includes(n.alert_type)) {   // "div:SYM:date": the stock's Earnings & options tab
      const sym = String(n.asset_symbol || "").split(":")[1] || n.asset_name || "";
      return sym ? assetHref(`Stock|${sym.toUpperCase()}`, "earnings") : null;
    }
    if (n.alert_type === "split") {                        // the chart, where the split is marked
      const sym = String(n.asset_symbol || "").split(":")[1] || "";
      return sym ? assetHref(`Stock|${sym.toUpperCase()}`, "chart") : null;
    }
    if (n.alert_type === "crowding") {                     // the coin's Derivatives tab (asset_name holds the coin id)
      return n.asset_name ? assetHref(`Crypto|${String(n.asset_name).toLowerCase()}`, "derivatives") : null;
    }
    if (String(n.alert_type).startsWith("news_")) {        // a news alert opens Ripples, searched for what it is about
      // …and with the story it is about picked, when it names one (the key ends "@<story id>")
      const k = String(n.asset_symbol || ""), at = k.lastIndexOf("@"), id = at > 0 && /^\d+$/.test(k.slice(at + 1)) ? k.slice(at + 1) : "";
      const base = id ? k.slice(0, at) : k;
      const m = /^news:(mine|spike|tone|quiet|topic|search):([^:]+)/.exec(base);
      const big = /^news:big:(\d+)/.exec(base);
      // an alert from before stories were named by id: its headline, quoted in the message
      const quoted = /“([^”]{12,})”/.exec(String(n.message || ""));
      const story = id || (big ? big[1] : "") || (quoted ? "~" + quoted[1] : "");
      // the whole pond (a search would grey out everything else), with the story picked and, for an alert about an
      // asset, that asset selected so its links light up ("!SYM"; Angus, 5 Dec 2026). A topic or a saved search opens
      // Ripples searched for it.
      // a big move with no news behind it: nothing to see in Ripples, so it opens the asset (its chart) instead
      if (m && m[1] === "quiet") {
        const e = Object.keys(wl.equity || {}).find((k) => k.toUpperCase() === m[2].toUpperCase());
        return e ? assetHref(`Stock|${e}`, "chart") : "#search/" + encodeURIComponent(m[2]);
      }
      const sym = m && /^(mine|spike|tone)$/.test(m[1]) ? m[2] : "";
      if (story || sym) return "#ripples//" + encodeURIComponent(story) + (sym ? "!" + encodeURIComponent(sym) : "");
      return m ? "#ripples/" + encodeURIComponent(m[2]) : "#ripples";
    }
    if (n.alert_type === "funnel") return "#signals/" + (String(n.message || "").toLowerCase().includes("equit") ? "equity" : "crypto");
    if (!s) return null;
    const c = Object.keys(wl.crypto || {}).find((k) => k.toLowerCase() === s.toLowerCase());
    if (c) return assetHref(`Crypto|${c}`, "chart");
    const e = Object.keys(wl.equity || {}).find((k) => k.toUpperCase() === s.toUpperCase());
    if (e) return assetHref(`Stock|${e}`, "chart");
    return null;
  };
  const list = (got || []).slice().sort((a, b) => (Number(!!a.is_read && isAlert(a)) - Number(!!b.is_read && isAlert(b))) || String(b.created_at).localeCompare(String(a.created_at)));
  // Clearing hides those alerts at once and shows Undo where you pressed; they are cleared a few seconds later.
  const later = useDelayed();
  const [hold, setHold] = useState(null);
  const none = async () => {};                       // a deleted alert can't be put back, so these are deleted only when the Undo has gone
  const clear = (what) => { setHold(what); later.run("clear", none, none, async () => { await act(what); setHold(null); }); };
  const [cat, setCat] = useState(() => { try { return sessionStorage.getItem("mn_alert_cat") || ""; } catch (e) { return ""; } });
  const pickCat = (k) => { const v = cat === k ? "" : k; setCat(v); try { sessionStorage.setItem("mn_alert_cat", v); } catch (e) { /* private window */ } };
  const counts = {};
  list.forEach((n) => { const c = catOf(n.alert_type); if (c) counts[c] = (counts[c] || 0) + 1; });
  // every kind always shows, in the same place (a kind with no alerts now is greyed out), so the row never jumps
  const kinds = CATS.filter((c) => c[0] !== "us" || counts.us);
  const inCat = (n) => !cat || !counts[cat] || catOf(n.alert_type) === cat;
  const shown = (hold ? list.filter((n) => !isAlert(n) || (hold === "clear" && !n.is_read)) : list).filter(inCat);
  const unread = list.filter((n) => isAlert(n) && !n.is_read).length;
  return (
    <div className="page">
      <div className="bar">
        <h1 className="ptitle" style={{ marginRight: "auto" }}><Tile n="bell" size={22} /> {T("Alerts")}{unread ? <span className="pcount">{unread}</span> : null}</h1>
        <div className="right">
          <button type="button" className="ghost" disabled={busy || !unread} onClick={() => act("read")} title={T("Mark all as read")} aria-label={T("Mark all as read")}><Icon n="check-check" /></button>
          {hold ? <UndoButton onUndo={() => { later.undo("clear"); setHold(null); }} /> : <>
          <button type="button" className="ghost" disabled={busy || !list.some((n) => isAlert(n) && n.is_read)} onClick={() => clear("clear")} title={T("Clear read alerts")} aria-label={T("Clear read alerts")}><Icon n="brush-cleaning" /></button>
          <button type="button" className="ghost" disabled={busy || !list.some(isAlert)} onClick={() => clear("all")} title={T("Clear all alerts. Each one was already sent by email or in your digest.")} aria-label={T("Clear all")}><Icon n="trash" /></button>
          </>}
        </div>
      </div>
      <p className="sub">{T("Alerts arrive here when a price alert you set is reached, a reading of a watchlist asset or a market's sentiment crosses a colour border you ticked, a Radar scan finds a match, a funnel has new Candidates, or a study you started finishes. Choose them in")} <a className="linkish" href="#settings/alerts"><Icon n="settings" size={15} /> {T("Settings")}</a>.</p>
      {got !== null && (
        <div className="afilt" role="group" aria-label={T("Show")}>
          {kinds.map(([k, ic, label]) => (
            <button key={k} type="button" className={cat === k ? "on" : ""} aria-pressed={cat === k} disabled={!counts[k] && cat !== k}
              title={T("{what} (tap to filter)", { what: label() })} aria-label={label()} onClick={() => pickCat(k)}>
              <Icon n={ic} size={17} /><span className="n">{counts[k] || 0}</span>
            </button>
          ))}
        </div>
      )}
      <MyPriceAlerts />
      {bad && <Failed what={T("Your alerts couldn't be read.")} why={bad} again={load} />}
      {msg && <p className="note bad" role="status">{msg}</p>}
      {got === null ? (bad ? null : <div className="empty" style={{ height: 200 }}>{T("Loading…")}</div>) : !shown.length ? <p className="sub">{T("No alerts yet.")}</p> : (
        <ol className="alist">
          {shown.map((n) => {
            const href = target(n);
            const quiet = QUIET.includes(n.alert_type);
            const body = (
              <>
                <span className="aicon" aria-hidden="true">{n.alert_type === "broadcast" ? <BrandMark /> : <Icon n={ICON[n.alert_type] || "bell"} />}</span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div className="ahead"><b>{shownName(n)}</b><span className="m">{stamp(n.created_at)}</span></div>
                  <div className="abody">{alertText(n.message)}</div>
                  {quiet && n.alert_type === "group_invite" && <Invite n={n} onDone={load} />}
                </div>
              </>
            );
            return (
              <li key={n.id} className={[n.is_read && isAlert(n) ? "read" : "", n.alert_type === "broadcast" ? "bcast" : ""].join(" ").trim() || undefined}>
                {href ? <a className="arow" href={href} onClick={() => open(n)}>{body}</a> : <div className="arow" onClick={() => open(n)}>{body}</div>}
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}

// 📣 A message from MarketNavi.ai (Admin → Broadcast): the logo in place of an icon, on the logo's gold.
export function BrandMark() {
  return <img className="bmark" src={`${import.meta.env.BASE_URL}icons/icon-192.png?v=b2`} alt="" width="26" height="26" />;
}

// 👥 A community invitation: Accept or Dismiss (respond_group_invite, as the classic app).
function Invite({ n, onDone }) {
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const raw = String(n.asset_symbol || "");
  const id = raw.startsWith("group:") ? parseInt(raw.slice(6), 10) : NaN;
  if (!id) return null;
  const answer = async (accept) => {
    setBusy(true); setMsg("");
    try {
      const { data, error } = await supabase.rpc("respond_group_invite", { invite_id: id, accept });
      const code = String(data || "").replace(/"/g, "").trim();
      if (error || !["ok", "dismissed", "gone", "expired", "full"].includes(code)) setMsg(T("That invite could not be updated. Please try again."));
      else if (code === "expired") setMsg(T("That invite has expired."));
      else if (code === "full") setMsg(T("That community already has 50 members."));
      else { onDone(); return; }
    } catch (e) { setMsg(T("That invite could not be updated. Please try again.")); }
    setBusy(false);
  };
  return (
    <div className="bar" style={{ marginTop: 8 }} onClick={(e) => e.stopPropagation()}>
      <button type="button" className="primary" disabled={busy} onClick={() => answer(true)}><Icon n="check" size={16} /> {T("Accept")}</button>
      <button type="button" className="ghost bordered" disabled={busy} onClick={() => answer(false)}>{T("Dismiss")}</button>
      {msg && <span className="m">{msg}</span>}
    </div>
  );
}

// 🔔 The price alerts you have set (20 Dec 2026): each says when it was set and the price then, so an old one is easy
// to judge; one set over 60 days ago is flagged, and one that has gone off (once, then off) says when. Tap to change
// it (that re-arms it), or delete it.
function MyPriceAlerts() {
  const [list, setList] = useState(null);
  const [open, setOpen] = useState(null);
  const [bad, setBad] = useState(null);
  const load = () => myPriceAlerts().then((l) => { setList(l); setBad(null); }, async (e) => setBad(await whyFailed(e)));
  useEffect(() => { load(); }, []);
  if (!list) return bad ? <Failed what={T("Your price alerts couldn't be read.")} why={bad} again={load} /> : null;
  const old = (x) => (Date.now() - Date.parse(x.updated_at || x.created_at)) / 864e5 > 60;
  const what = (x) => (x.kind === "move" ? T("makes a move of more than {pct}", { pct: `${x.move}%` })
    : x.dir === "up" ? T("rises to {level}", { level: usd(x.level) }) : T("falls to {level}", { level: usd(x.level) }));
  const edit = async (x) => { try { setOpen({ x, a: await sheetAsset(x.asset_key, x.symbol) }); } catch (e) { setOpen({ x, a: { key: x.asset_key, symbol: x.symbol, price: x.set_price } }); } };
  const drop = async (x) => { try { await deletePriceAlert(x.id); setList((l) => l.filter((y) => y.id !== x.id)); } catch (e) { load(); } };
  return (
    <section className="card palist">
      <div className="bar"><h2 style={{ margin: 0 }}><Icon n="bell-ring" size={18} /> {T("Your price alerts")} <span className="m">{list.length}</span></h2></div>
      {!list.length ? <p className="sub">{T("None yet. Tap the bell beside an asset in a Watchlists table, Trade Log › Open now or on an asset's page.")}</p> : (
        <ul className="parows">
          {list.map((x) => (
            <li key={x.id} className={x.active ? "" : "off"}>
              <button type="button" className="parow" onClick={() => edit(x)} title={T("Change or delete this alert")}>
                <b>{x.symbol}</b><span>{what(x)}</span>
                <span className="pameta m">{T("set {when} at {price}", { when: stamp(x.updated_at || x.created_at), price: usd(x.set_price) })} · {x.kind === "move" ? T("at most once a day") : x.repeat ? T("every time") : T("once")}
                  {!x.active && <span className="tag" title={T("It went off and is now switched off. Tap to set it again.")}>{T("Went off {when}", { when: stamp(x.last_fired_at) })}</span>}
                  {x.active && old(x) && <span className="tag warn" title={T("Set over 60 days ago: is it still wanted?")}>{T("Old")}</span>}</span>
                {x.note && <span className="m panote">“{x.note}”</span>}
              </button>
              <ConfirmPop className="ghost icon padel" title={T("Delete this alert")} ask={T("Delete the {symbol} alert?", { symbol: x.symbol })} yes={T("Delete")}
                onYes={() => drop(x)}><Icon n="trash" size={16} /></ConfirmPop>
            </li>
          ))}
        </ul>
      )}
      {open && <PriceAlertSheet a={open.a} existing={open.x}
        onClose={() => setOpen(null)} onSave={() => { setOpen(null); load(); }} />}
    </section>
  );
}
