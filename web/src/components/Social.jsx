import React, { useEffect, useMemo, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { ConfirmButton } from "./Confirm.jsx";
import { ReportButton, ReportBox } from "./Report.jsx";
import { InviteBox } from "./Communities.jsx";
import Score from "./Score.jsx";
import Mic from "./Mic.jsx";
import { T } from "../lib/i18n.js";
import * as social from "../lib/social.js";
import { watchlists, keyFor, universe } from "../lib/assets.js";
import { voteNote, deleteNote, postReply, replies } from "../lib/assets.js";
import { signed } from "../lib/format.js";
import { assetHref } from "./Search.jsx";
import * as acct from "../lib/account.js";
import { useCrew, useIsAdmin, removeCrewPost } from "../lib/crew.js";
import { useFounders, founderNo } from "../lib/founders.js";
import { openMemberCard } from "./MemberCard.jsx";
import { useUnread, seen, lastLooked, since } from "../lib/unread.js";
import { CF, marketOfKey } from "../lib/markets.js";
import Rich from "./Rich.jsx";
import { TradeLine } from "./TradeShare.jsx";
import { useLogos } from "./Fold.jsx";
import { Suggest, Preview } from "./MentionHelp.jsx";
import { extra } from "../lib/store.js";

// 🔴 A count on a tab or filter, coloured by the most personal thing in it: red private, gold community, teal general.
const Count = ({ n, kind, tip }) => (n > 0 ? <b className={"ucount " + kind} title={tip}>{n > 99 ? "99+" : n}</b> : null);
const LANE = { public: "chat:public", group: "chat:group", direct: "chat:direct" };
const TONE = { public: "general", group: "group", direct: "direct" };
const hhmm = (iso) => { try { return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); } catch (e) { return ""; } };
// "New since you last looked" over the fresh ones and "Read" where the older ones start.
function Divider({ read, at }) {
  return <li className={"udiv" + (read ? " read" : "")} aria-hidden={read ? "true" : undefined}><span>{read ? T("Read") : at ? T("New since you last looked, {t}", { t: at }) : T("New since you last looked")}</span></li>;
}

const ago = (iso) => {
  if (!iso) return "";
  const m = (Date.now() - new Date(iso).getTime()) / 6e4;
  return m < 90 ? T("{n} min ago", { n: Math.max(1, Math.round(m)) }) : m < 2880 ? T("{n} hours ago", { n: Math.round(m / 60) }) : T("{n} days ago", { n: Math.round(m / 1440) });
};

// 💬 Social: members' comments on what you follow, and the chat. Lives in the side panel.
export default function Social({ visible }) {
  const [view, setView] = useState(() => { try { return localStorage.getItem("mn_social_view") || "comments"; } catch (e) { return "comments"; } });
  const pick = (v) => { setView(v); try { localStorage.setItem("mn_social_view", v); } catch (e) { /* private window */ } };
  const m = useUnread();
  // 🪪 "Message" on a member card opens the chat with them (9 Dec 2026).
  useEffect(() => { const f = () => pick("chat"); window.addEventListener("mn:message", f); return () => window.removeEventListener("mn:message", f); }, []);
  const chatN = (m.public || 0) + (m.group || 0) + (m.direct || 0);
  const chatKind = m.direct ? "direct" : m.group ? "group" : "general";
  return (
    <div className="social">
      <div className="seg full" role="tablist" aria-label={T("Social")}>
        <button type="button" role="tab" aria-selected={view === "comments"} className={view === "comments" ? "on" : ""} title={T("Members' comments, the crew's posts and shared trades on the assets you follow.")} onClick={() => pick("comments")}>{T("Comments")}<Count n={m.comments} kind="general" /></button>
        <button type="button" role="tab" aria-selected={view === "chat"} className={view === "chat" ? "on" : ""} title={T("The members' chat, your communities and private messages.")} onClick={() => pick("chat")}>{T("Chat")}<Count n={chatN} kind={chatKind} /></button>
      </div>
      {view === "comments" ? <Comments visible={visible} /> : <Chat visible={visible} />}
    </div>
  );
}

function Comments({ visible }) {
  const [rows, setRows] = useState(null);
  // The kinds shown: any mix of them, each switched on or off by its chip (10 Dec 2026); "All" switches every kind on.
  const KINDS = ["crypto", "equity", "commodity", "forex", "mood", "tides", "trades", "crew"];
  const [picked, setPicked] = useState(KINDS);
  const [names, setNames] = useState({});
  const [keys, setKeys] = useState([]);
  useEffect(() => {
    watchlists().then((w) => setKeys([...Object.keys(w.crypto || {}).map((id) => keyFor("crypto", id)), ...Object.keys(w.equity || {}).map((id) => keyFor("equity", id)),
      ...CF.map((a) => "Stock|" + a.ticker), "Mood|crypto", "Mood|stock", "Tides|macro"])).catch(() => {});
    universe().then((u) => setNames(Object.fromEntries(u.map((a) => [a.key, a.symbol])))).catch(() => {});
  }, []);
  const [reps, setReps] = useState({});
  const crew = useCrew();
  const [hideCrew, setHideCrew] = useState(false);
  useEffect(() => {
    const prefs = () => extra(acct.preferences().then((p) => setHideCrew(!!(p.settings || {}).hide_crew)));
    prefs();
    window.addEventListener("mn:prefs", prefs);             // changed on a member card (9 Dec 2026)
    return () => window.removeEventListener("mn:prefs", prefs);
  }, []);
  // 📣 shared trades show whatever the asset (QA: not only your watchlist's): the last 12 hours of every asset, trades only
  const load = () => keys.length && Promise.all([social.stream(keys), replies(), social.trades()]).then(([mine, rs, everyone]) => {
    const seenIds = new Set(mine.map((x) => x.id));
    const r = [...mine, ...(everyone || []).filter((x) => x.trade && !seenIds.has(x.id))];
    const by = {}; rs.forEach((x) => { (by[x.comment_id] = by[x.comment_id] || []).push(x); });
    Object.values(by).forEach((l) => l.sort((a, b) => String(a.created_at).localeCompare(String(b.created_at))));
    setReps(by);
    // the last 12 hours (Tides: until the Tide changes); earlier comments stay on each asset's Community tab
    const since = Date.now() - 12 * 3600e3;
    setRows(r.filter((x) => x.asset_key === "Tides|macro" || new Date(x.created_at).getTime() > since).sort((a, b) => String(b.created_at).localeCompare(String(a.created_at))));
  });
  useEffect(() => { if (visible && keys.length) { load(); return social.realtime(load); } }, [visible, keys.join(",")]);
  const [looked, setLooked] = useState(null);
  useEffect(() => { if (visible) lastLooked().then((p) => setLooked({ ...p })); else setLooked(null); }, [visible]);
  useEffect(() => { if (visible && rows && looked) { const t = setTimeout(() => seen("comments"), 1500); return () => clearTimeout(t); } }, [visible, !!rows, !!looked]);
  const fresh = (n) => !!looked && [n, ...(reps[n.id] || [])].some((x) => !x.mine && x.created_at > since(looked, "comments"));
  const label = (k) => (k === "Mood|crypto" ? T("Crypto market") : k === "Mood|stock" ? T("Stock market") : k === "Tides|macro" ? T("Tides") : names[k] || k.split("|")[1]);
  // What a comment is about: one of the four markets, the two market moods (the Market sentiment page) or the Tides.
  const topicOf = (k, r) => (r && r.trade ? "trades" : /^Mood\|/.test(k) ? "mood" : /^Tides\|/.test(k) ? "tides" : marketOfKey(k));
  const isCrew = (r) => !!crew[String(r.author_id)];
  // A comment shows when its topic's chip is on; a crew post also needs Crew on. Crew alone (no topic on) shows just
  // the crew's posts. With every chip on, the setting to hide the crew still applies.
  const topics = picked.filter((k) => k !== "crew");
  const all = picked.length === KINDS.length;
  const shown = (rows || []).filter((r) => {
    if (all) return !(hideCrew && isCrew(r));
    if (!topics.length) return picked.includes("crew") && isCrew(r);
    return topics.includes(topicOf(r.asset_key, r)) && (!isCrew(r) || picked.includes("crew"));
  });
  const CHIPS = [["crypto", T("Crypto")], ["equity", T("Equities")], ["commodity", T("Commodities")], ["forex", T("Forex")], ["mood", T("Market sentiment")], ["tides", T("Tides")], ["trades", T("Trades")], ["crew", T("Crew")]];
  const flip = (k) => setPicked((p) => (p.includes(k) ? (p.length > 1 ? p.filter((x) => x !== k) : p) : [...p, k]));   // one stays on
  const act = async (fn) => { try { await fn(); } catch (e) { /* the row rules said no */ } load(); };
  const logos = useLogos(shown.filter((r) => r.trade).map((r) => r.trade.key));   // 📣 shared trades show the asset's logo
  const [groups, setGroups] = useState([]);
  useEffect(() => { if (visible) social.communities().then(setGroups); }, [visible]);
  const person = { groups, regroup: () => social.communities().then(setGroups) };
  return (
    <>
      <div className="chips" role="group" aria-label={T("Show")} style={{ margin: "10px 0 4px", flexWrap: "wrap" }}>
        <button type="button" className={all ? "on" : ""} aria-pressed={all} onClick={() => setPicked(KINDS)}>{T("All")}</button>
        {CHIPS.map(([k, l]) => <button key={k} type="button" className={picked.includes(k) ? "on" : ""} aria-pressed={picked.includes(k)} onClick={() => flip(k)}>{l}</button>)}
      </div>
      <p className="sub" style={{ margin: "4px 0 10px" }}>{T("Members' comments on your watchlist, the markets and the Tides from the last 12 hours. Earlier ones stay on each asset's Community tab, marked with the reading they were about. Open an asset's Community tab to add yours.")} {T("Crew posts are written by AI from the app's readings; hide them, or show them again, in Settings › Chat & communities.")}
        {" "}{T("Trades: shared automatically, % only. Not advice.")}{hideCrew && <> <ShowCrew /></>}</p>
      {rows === null ? <p className="sub">{T("Loading…")}</p> : !shown.length ? <p className="sub">{T("No comments on the current readings.")}</p> : (
        <ol className="comments compact">
          {shown.map((n) => (
            <li key={n.id}>
              <Note n={n} kind="comment" act={act} person={person} logos={logos} onReply={(t) => act(() => postReply(n.id, t))} fresh={fresh(n) ? "general" : ""}
                head={n.asset_key.includes("|") && /^(Crypto|Stock)/.test(n.asset_key) ? <a className="tag" href={assetHref(n.asset_key, "community")}>{label(n.asset_key)}</a> : /^Tides\|/.test(n.asset_key) ? <a className="tag" href="#tides">{label(n.asset_key)}</a> : <span className="tag">{label(n.asset_key)}</span>} />
              {(reps[n.id] || []).map((r) => <div key={r.id} className="reply"><Note n={r} kind="reply" act={act} person={person} reply /></div>)}
            </li>
          ))}
        </ol>
      )}
    </>
  );
}

function Chat({ visible }) {
  const [rows, setRows] = useState(undefined);
  const [groups, setGroups] = useState([]);
  const [text, setText] = useState("");
  const [who, setWho] = useState(""), [people, setPeople] = useState([]);
  const [err, setErr] = useState("");
  const [mine, setMine] = useState(() => { const s = acct.currentSettings(); return { favourites: (s.favourites || []).map(String), blocked: (s.blocked || []).map(String), blocked_names: s.blocked_names || {} }; });
  const crew = useCrew();
  const [hideCrew, setHideCrew] = useState(false);
  const [q, setQ] = useState(""), [find, setFind] = useState("");
  const [more, setMore] = useState(false), [busy, setBusy] = useState(false);
  const end = useRef(null);
  // One picker, as in the classic app: what you choose both filters the chat and is who your next message goes to.
  // "all" · "public" · "g<community id>" · "d" (private, nobody picked yet) · "u<person id>" (one conversation).
  const [lane, setLane] = useState("all");
  const [pal, setPal] = useState({});           // {person id: name} for people picked by search
  // 🪪 A member card's Message button (9 Dec 2026): that conversation, picked and ready to type in.
  useEffect(() => {
    const take = () => { const x = window.__mnMessage; if (!x || !x.id) return; window.__mnMessage = null; setPal((p) => ({ ...p, [String(x.id)]: x.name })); setLane(`u${x.id}`); };
    take();
    window.addEventListener("mn:message", take);
    return () => window.removeEventListener("mn:message", take);
  }, []);
  const m = useUnread();
  const [looked, setLooked] = useState(null);
  useEffect(() => { if (visible) lastLooked().then((p) => setLooked({ ...p })); else setLooked(null); }, [visible]);
  const gone = useRef(new Set());            // messages deleted here, never brought back from an older page
  // The newest page, keeping any older pages already loaded below it (refreshes come every minute and on new posts).
  const load = () => social.chat(null, find).then((page) => {
    if (page === null) { setRows(null); return; }
    setRows((prev) => {
      const ids = new Set(page.map((r) => r.id)), oldest = page.length ? page[page.length - 1].created_at : null;
      // A short page is the whole history: nothing older to keep (a message just deleted must not linger).
      const rest = page.length < social.CHAT_PAGE ? [] : (prev || []).filter((r) => !ids.has(r.id) && !gone.current.has(r.id) && oldest && r.created_at < oldest);
      if (!rest.length) setMore(page.length >= social.CHAT_PAGE);
      return [...page, ...rest];
    });
  });
  const earlier = async () => {
    if (busy || !rows || !rows.length) return;
    setBusy(true);
    const page = await social.chat(rows[rows.length - 1].created_at, find);
    setBusy(false);
    if (!page) return;
    setRows((prev) => [...(prev || []), ...page.filter((r) => !(prev || []).some((x) => x.id === r.id))]);
    setMore(page.length >= social.CHAT_PAGE);
  };
  useEffect(() => { const t = setTimeout(() => setFind(q.trim().length >= 2 ? q.trim() : ""), 400); return () => clearTimeout(t); }, [q]);
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } if (visible) { setRows(undefined); load(); } }, [find]);
  // Scrolling to the end of the list loads the conversations before.
  useEffect(() => {
    const el = end.current;
    if (!el || !more || !window.IntersectionObserver) return;
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) earlier(); });
    io.observe(el);
    return () => io.disconnect();
  });
  useEffect(() => {
    social.communities().then(setGroups);
    const prefs = () => extra(acct.preferences().then((p) => { const s = p.settings || {}; setHideCrew(!!s.hide_crew); setMine({ favourites: (s.favourites || []).map(String), blocked: (s.blocked || []).map(String), blocked_names: s.blocked_names || {} }); }));
    prefs();
    window.addEventListener("mn:prefs", prefs);             // changed on a member card (9 Dec 2026)
    return () => window.removeEventListener("mn:prefs", prefs);
  }, []);
  // ⭐ a favourite (they can message you when "Only my favourites" is chosen) or 🚫 block (their messages disappear).
  const person = {
    groups, regroup: () => social.communities().then(setGroups),
    fav: (id) => mine.favourites.includes(String(id)),
    star: (id) => act(async () => { const f = mine.favourites.includes(String(id)) ? mine.favourites.filter((x) => x !== String(id)) : [...mine.favourites, String(id)]; setMine({ ...mine, favourites: f }); await acct.saveSettings({ favourites: f }, mine); }),
    block: (id, name) => act(async () => { const b = [...new Set([...mine.blocked, String(id)])], n = { ...mine.blocked_names, [id]: name }; setMine({ ...mine, blocked: b, blocked_names: n }); await acct.saveSettings({ blocked: b, blocked_names: n }, mine); }),
  };
  useEffect(() => { if (visible) { load(); return social.realtime(load); } }, [visible]);
  useEffect(() => { let live = true; social.findPeople(who).then((p) => live && setPeople(p)); return () => { live = false; }; }, [who]);
  const act = async (fn, deleted) => {
    setErr("");
    try { await fn(); if (deleted) { gone.current.add(deleted); setRows((r) => (r || []).filter((x) => x.id !== deleted)); } }
    catch (e) { setErr(T("That didn't send. Please try again.")); }
    load();
  };
  const kindOf = (l) => (l === "all" ? "all" : l === "public" ? "public" : l[0] === "g" ? "group" : "direct");
  const lanes = kindOf(lane) === "all" ? Object.values(LANE) : [LANE[kindOf(lane)]];
  useEffect(() => {
    if (!visible || !rows || !looked) return undefined;
    const t = setTimeout(() => seen(...lanes), 1500);
    return () => clearTimeout(t);
  }, [visible, !!rows, !!looked, lane]);
  const fresh = (n) => !!looked && [n, ...(n.replies || [])].some((x) => !x.mine && x.created_at > since(looked, LANE[n.audience] || "chat:public"));
  const newSince = looked && lanes.every((p) => looked[p]) ? hhmm(lanes.map((p) => looked[p]).sort()[0]) : "";
  const other = (n) => (n.mine ? { id: String(n.recipient_id), name: n.recipient_name } : { id: String(n.author_id), name: n.author_name });
  // People you have a private conversation with (newest first), and anyone just picked by search.
  const partners = [];
  (rows || []).forEach((n) => { if (n.audience === "direct") { const o = other(n); if (o.id && !partners.some((x) => x.id === o.id)) partners.push(o); } });
  Object.entries(pal).forEach(([id, name]) => { if (!partners.some((x) => x.id === id)) partners.unshift({ id, name }); });
  const fits = (n) => (lane === "all" ? true : lane === "public" ? n.audience === "public" : lane[0] === "g" ? n.audience === "group" && String(n.group_id) === lane.slice(1)
    : n.audience === "direct" && (lane === "d" || other(n).id === lane.slice(1)));
  const listedAll = (rows || []).filter((n) => !(hideCrew && crew[String(n.author_id)]));
  const listed = listedAll.filter(fits);
  const groupFresh = (id) => listedAll.filter((n) => n.audience === "group" && String(n.group_id) === String(id) && fresh(n)).length;
  const personFresh = (id) => listedAll.filter((n) => n.audience === "direct" && other(n).id === id && fresh(n)).length;
  const group = lane[0] === "g" ? groups.find((g) => String(g.id) === lane.slice(1)) : null;
  const pickedPerson = lane[0] === "u" ? partners.find((x) => x.id === lane.slice(1)) : null;
  const to = group ? { kind: "group", id: group.id } : lane[0] === "u" ? { kind: "direct", id: lane.slice(1), name: (pickedPerson || {}).name || "" }
    : lane === "d" ? { kind: "direct", id: "", name: "" } : { kind: "public" };
  const audience = to.kind === "group" ? (group || {}).name : to.kind === "direct" ? to.name : T("Everyone");
  const toLine = to.kind === "group" ? T("To {name} (community members only)", { name: (group || {}).name || "" })
    : to.kind === "direct" ? (to.id ? T("To {name} (private, just the two of you)", { name: to.name || T("Member") }) : T("One person (private)"))
    : T("To everyone (public)");
  return (
    <>
      <div className="chips lanes" role="group" aria-label={T("Who it's for")} style={{ margin: "10px 0 2px", flexWrap: "wrap" }}>
        <button type="button" className={lane === "all" ? "on" : ""} aria-pressed={lane === "all"} onClick={() => setLane("all")}>{T("All")}</button>
        <button type="button" className={lane === "public" ? "on" : ""} aria-pressed={lane === "public"} onClick={() => setLane("public")} title={T("The public conversation every member sees")}><Icon n="globe" size={13} /> {T("Public")}<Count n={m.public} kind="general" /></button>
        {groups.map((g) => <button key={g.id} type="button" className={lane === `g${g.id}` ? "on" : ""} aria-pressed={lane === `g${g.id}`} onClick={() => setLane(`g${g.id}`)}>
          <Icon n="users" size={13} /> {g.name}<Count n={groupFresh(g.id)} kind="group" /></button>)}
        <button type="button" className={kindOf(lane) === "direct" ? "on" : ""} aria-pressed={kindOf(lane) === "direct"} onClick={() => setLane("d")}><Icon n="lock" size={13} /> {T("Private")}<Count n={m.direct} kind="direct" /></button>
        {/* ⚓ Crew on or off (10 Dec 2026): a switch, not a lane, so it sits apart at the end; it is the same setting
            as Settings › Chat & communities, so the choice holds everywhere */}
        <button type="button" className={"crewtoggle" + (hideCrew ? "" : " on")} aria-pressed={!hideCrew}
          title={hideCrew ? T("Show the crew's posts") : T("Hide the crew's posts")}
          onClick={() => { const v = !hideCrew; setHideCrew(v); acct.saveSettings({ hide_crew: v }).then(() => window.dispatchEvent(new Event("mn:prefs"))).catch(() => setHideCrew(!v)); }}>
          <Icon n="anchor" size={13} /> {T("Crew")}</button>
      </div>
      {kindOf(lane) === "direct" && (
        <div className="chips lanes" role="group" aria-label={T("One person (private)")} style={{ margin: "4px 0 2px", flexWrap: "wrap" }}>
          {partners.map((x) => <button key={x.id} type="button" className={lane === `u${x.id}` ? "on" : ""} aria-pressed={lane === `u${x.id}`} onClick={() => setLane(lane === `u${x.id}` ? "d" : `u${x.id}`)}>
            {x.name || T("Member")}<Count n={personFresh(x.id)} kind="direct" /></button>)}
          <div className="wladd" style={{ margin: "2px 0", flex: "1 1 180px" }}>
            <input type="search" value={who} onChange={(e) => setWho(e.target.value)} placeholder={T("Find a member by name")} aria-label={T("Find a member by name")} />
            {who.trim().length >= 2 && <div className="wlhits">{people.map((x) => <button key={x.id} type="button" onClick={() => { setPal({ ...pal, [String(x.id)]: x.name }); setLane(`u${x.id}`); setWho(""); }}><b>{x.name}</b></button>)}
              {!people.length && <span className="m" style={{ padding: "8px 12px" }}>{T("No match.")}</span>}</div>}
          </div>
        </div>
      )}
      <form className="chatform" onSubmit={(e) => { e.preventDefault(); if (text.trim()) act(async () => { await social.post(text, to); setText(""); }); }}>
        <p className="chatto m" aria-live="polite">{toLine}</p>
        <Suggest value={text} onPick={setText} />
        <div className="cform" style={{ margin: "6px 0 0" }}>
          <input type="text" maxLength={social.LIMIT} value={text} onChange={(e) => setText(e.target.value)} placeholder={T("Message {who}…", { who: audience || "" })} aria-label={T("Your message")} disabled={to.kind === "direct" && !to.id} />
          <Mic value={text} onChange={setText} max={social.LIMIT} disabled={to.kind === "direct" && !to.id} />
          <button type="submit" className="primary" disabled={!text.trim() || (to.kind === "direct" && !to.id)}>{T("Send")}</button>
        </div>
        <Preview value={text} />
      </form>
      {err && <p className="note bad">{err}</p>}
      <div className="wladd chatfind">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={T("Search the chat")} aria-label={T("Search the chat")} />
      </div>
      {find && rows && <p className="m" role="status">{rows.length ? T("Conversations with “{q}”, newest first.", { q: find }) : T("Nothing in the chat mentions “{q}”.", { q: find })}</p>}
      {rows === undefined ? <p className="sub">{T("Loading…")}</p> : rows === null ? <p className="sub">{T("The chat isn't available just now.")}</p> : !rows.length ? (find ? null : <p className="sub">{T("No messages yet. Say hello.")}</p>) : (
        !listed.length ? <p className="sub">{T("Nothing here yet.")}</p> : <ol className="comments compact">
          {listed.map((n, i) => (
            <React.Fragment key={n.id}>
            {i === 0 && fresh(n) && !find && <Divider at={newSince} />}
            {i > 0 && !fresh(n) && fresh(listed[i - 1]) && !find && <Divider read />}
            <li>
              <Note n={n} fresh={fresh(n) ? TONE[n.audience] || "general" : ""} kind="chat" act={act} person={person} onReply={(t) => act(() => social.post(t, null, n.id))} head={n.audience === "group" ? <span className="tag"><Icon n="users" size={13} /> {n.group_name}</span> : n.audience === "direct" ? <span className="tag"><Icon n="lock" size={13} /> {n.mine ? T("to {name}", { name: n.recipient_name || T("Member") }) : T("private")}</span> : null} />
              {n.replies.map((r) => <div key={r.id} className="reply"><Note n={r} kind="chat" act={act} person={person} reply /></div>)}
            </li>
            </React.Fragment>
          ))}
        </ol>
      )}
      {rows && rows.length > 0 && (more
        ? <div ref={end} className="chatmore"><button type="button" className="linkish" onClick={earlier} disabled={busy}>{busy ? T("Loading…") : T("Show earlier messages")}</button></div>
        : <p className="m chatmore">{find ? T("That's every match.") : T("That's the start of the chat.")}</p>)}
    </>
  );
}

function Note({ n, kind, act, head, person: who, reply, onReply, fresh, logos }) {
  let person = who;
  const v = n.my_vote == null ? 0 : +n.my_vote;
  const [reporting, setReporting] = useState(false);
  const [inviting, setInviting] = useState(false);
  const [replying, setReplying] = useState(false);
  const thumb = (x) => (kind === "chat" ? social.vote(n.id, x) : voteNote(n.id, kind, x));
  const del = () => (kind === "chat" ? social.remove(n.id) : deleteNote(n.id, kind));
  const crewKey = useCrew()[String(n.author_id)];
  const admin = useIsAdmin();
  if (crewKey) person = null;               // no invites, favourites or blocking for the crew
  return (
    <div className="cnote">
      {n.author_id
        ? <button type="button" className="cav cavbtn" onClick={() => openMemberCard(n.author_id, crewKey)} title={T("About {name}", { name: n.author_name || T("Member") })} aria-label={T("About {name}", { name: n.author_name || T("Member") })}>{n.avatar_url ? <img src={n.avatar_url} alt="" /> : String(n.author_name || "M").slice(0, 1)}</button>
        : <span className="cav" aria-hidden="true">{n.avatar_url ? <img src={n.avatar_url} alt="" /> : String(n.author_name || "M").slice(0, 1)}</span>}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="chead"><b>{n.author_name || T("Member")}</b>{crewKey ? <CrewBadge /> : <><FounderBadge id={n.author_id} />{n.social_score != null && <Score n={n.social_score} />}</>}{head}{fresh && <i className={"udot " + fresh} title={T("New since you last looked")} />}<span className="m">{ago(n.created_at)}</span></div>
        <div className="cbody">{n.trade ? <TradeLine t={n.trade} logo={logos && logos[n.trade.key]} /> : <Rich text={n.body} at={n.created_at} />}</div>
        <div className="cacts">
          <button type="button" className={"linkish" + (v === 1 ? " on" : "")} onClick={() => act(() => thumb(v === 1 ? 0 : 1))} aria-label={T("Thumbs up")}><Icon n="thumbs-up" size={15} /> {+n.thumbs_up || 0}</button>
          <button type="button" className={"linkish" + (v === -1 ? " on" : "")} onClick={() => act(() => thumb(v === -1 ? 0 : -1))} aria-label={T("Thumbs down")}><Icon n="thumbs-down" size={15} /> {+n.thumbs_down || 0}</button>
          {n.responded_score != null && kind === "comment" && <span className="m">{T("at a sentiment of {s}", { s: signed(n.responded_score) })}</span>}
          {onReply && <button type="button" className={"linkish" + (replying ? " on" : "")} onClick={() => setReplying(!replying)} title={T("Reply")} aria-label={T("Reply")} aria-expanded={replying}><Icon n="reply" size={15} /></button>}
          {n.mine && !n.trade && <ConfirmButton title={T("Delete")} onYes={() => act(del, n.id)}><Icon n="trash" size={15} /></ConfirmButton>}
          {!n.mine && crewKey && admin && <ConfirmButton title={T("Delete")} onYes={() => act(() => removeCrewPost(kind, n.id), n.id)}><Icon n="trash" size={15} /></ConfirmButton>}
          {!n.mine && <ReportButton onOpen={() => { setReporting(true); setInviting(false); }} />}
          {person && !n.mine && n.author_id && (
            <button type="button" className={"linkish" + (inviting ? " on" : "")} onClick={() => { setInviting(!inviting); setReporting(false); }}
              title={T("Invite to a community")} aria-label={T("Invite to a community")}><Icon n="user-plus" size={15} /></button>
          )}
          {person && person.fav && !n.mine && n.author_id && (
            <>
              <button type="button" className={"linkish" + (person.fav(n.author_id) ? " on" : "")} aria-pressed={person.fav(n.author_id)} onClick={() => person.star(n.author_id)}
                title={person.fav(n.author_id) ? T("Remove from favourites") : T("Add to favourites")}><Icon n="star" size={15} className={person.fav(n.author_id) ? "filled" : ""} /></button>
              <ConfirmButton title={T("Block: hide their messages and stop private messages both ways")} ask={T("Block {name}?", { name: n.author_name || T("Member") })} yes={T("Block")} onYes={() => person.block(n.author_id, n.author_name || "")}><Icon n="ban" size={15} /></ConfirmButton>
            </>
          )}
        </div>
        {inviting && <InviteBox person={{ id: n.author_id, name: n.author_name || T("Member") }} groups={person.groups} onClose={() => setInviting(false)} onSent={person.regroup} />}
        {replying && <ReplyBox onSend={onReply} onClose={() => setReplying(false)} />}
        {reporting && <ReportBox n={n} place={kind === "chat" ? "chat" : "signal"} kind={reply ? "reply" : "comment"} onClose={() => setReporting(false)} />}
      </div>
    </div>
  );
}

// The crew is hidden: one tap brings them back (9 Dec 2026), here and in Settings › Chat & communities.
function ShowCrew() {
  return <button type="button" className="linkish" onClick={() => acct.saveSettings({ hide_crew: false }).then(() => window.dispatchEvent(new Event("mn:prefs"))).catch(() => {})}>
    <Icon n="anchor" size={13} /> {T("Show the crew's posts")}</button>;
}

// ⚓ The crew badge: a MarketNavi character, written by AI from the app's readings.
// 🏅 A founding member's numbered badge (10 Dec 2026, Angus): beside the name, before the social score.
export function FounderBadge({ id }) {
  const n = useFounders()[String(id)];
  if (!n) return null;
  return <span className="fndbadge" title={T("Founding member {no}", { no: founderNo(n) })} aria-label={T("Founding member {no}", { no: founderNo(n) })}>
    <Icon n="crown" size={12} tone={false} />{founderNo(n)}</span>;
}

export function CrewBadge() {
  return <span className="crewbadge" title={T("A MarketNavi crew character. Written by AI from the app's own readings. Not advice.")}><Icon n="anchor" size={12} />{T("Crew · AI")}</span>;
}

// The reply box opens right under the message whose reply arrow was pressed.
function ReplyBox({ onSend, onClose }) {
  const [t, setT] = useState("");
  return (
    <form className="cform reply" onSubmit={(e) => { e.preventDefault(); if (t.trim()) { onSend(t); setT(""); onClose(); } }}
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}>
      <input type="text" maxLength={social.LIMIT} value={t} onChange={(e) => setT(e.target.value)} placeholder={T("Write a reply…")} aria-label={T("Your reply")} autoFocus />
      <Mic value={t} onChange={setT} max={social.LIMIT} />
      <button type="submit" className="primary" disabled={!t.trim()}>{T("Reply")}</button>
    </form>
  );
}
