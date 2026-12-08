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
import { useUnread, seen, lastLooked, since } from "../lib/unread.js";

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
  const chatN = (m.public || 0) + (m.group || 0) + (m.direct || 0);
  const chatKind = m.direct ? "direct" : m.group ? "group" : "general";
  return (
    <div className="social">
      <div className="seg full" role="tablist" aria-label={T("Social")}>
        <button type="button" role="tab" aria-selected={view === "comments"} className={view === "comments" ? "on" : ""} onClick={() => pick("comments")}>{T("Comments")}<Count n={m.comments} kind="general" /></button>
        <button type="button" role="tab" aria-selected={view === "chat"} className={view === "chat" ? "on" : ""} onClick={() => pick("chat")}>{T("Chat")}<Count n={chatN} kind={chatKind} /></button>
      </div>
      {view === "comments" ? <Comments visible={visible} /> : <Chat visible={visible} />}
    </div>
  );
}

function Comments({ visible }) {
  const [rows, setRows] = useState(null);
  const [scope, setScope] = useState("all");
  const [names, setNames] = useState({});
  const [keys, setKeys] = useState([]);
  useEffect(() => {
    watchlists().then((w) => setKeys([...Object.keys(w.crypto || {}).map((id) => keyFor("crypto", id)), ...Object.keys(w.equity || {}).map((id) => keyFor("equity", id)), "Mood|crypto", "Mood|stock", "Tides|macro"])).catch(() => {});
    universe().then((u) => setNames(Object.fromEntries(u.map((a) => [a.key, a.symbol])))).catch(() => {});
  }, []);
  const [reps, setReps] = useState({});
  const crew = useCrew();
  const [hideCrew, setHideCrew] = useState(false);
  useEffect(() => { acct.preferences().then((p) => setHideCrew(!!(p.settings || {}).hide_crew)).catch(() => {}); }, []);
  const load = () => keys.length && Promise.all([social.stream(keys), replies()]).then(([r, rs]) => {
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
  // Five kinds: crypto assets, stocks, the two market moods (the Market sentiment page) and the Tides.
  const KIND = { crypto: /^Crypto\|/, equity: /^Stock\|/, mood: /^Mood\|/, tides: /^Tides\|/ };
  const isCrew = (r) => !!crew[String(r.author_id)];
  const shown = (rows || []).filter((r) => (scope === "crew" ? isCrew(r) : (scope === "all" || KIND[scope].test(r.asset_key)) && !(hideCrew && isCrew(r))));
  const act = async (fn) => { try { await fn(); } catch (e) { /* the row rules said no */ } load(); };
  const [groups, setGroups] = useState([]);
  useEffect(() => { if (visible) social.communities().then(setGroups); }, [visible]);
  const person = { groups, regroup: () => social.communities().then(setGroups) };
  return (
    <>
      <div className="chips" role="group" aria-label={T("Show")} style={{ margin: "10px 0 4px", flexWrap: "wrap" }}>
        {[["all", T("All")], ["crypto", T("Crypto")], ["equity", T("Equities")], ["mood", T("Market sentiment")], ["tides", T("Tides")], ["crew", T("Crew")]].map(([k, l]) => <button key={k} type="button" className={scope === k ? "on" : ""} aria-pressed={scope === k} onClick={() => setScope(k)}>{l}</button>)}
      </div>
      <p className="sub" style={{ margin: "4px 0 10px" }}>{T("Members' comments on your watchlist, the markets and the Tides from the last 12 hours. Earlier ones stay on each asset's Community tab, marked with the reading they were about. Open an asset's Community tab to add yours.")} {T("Crew posts are written by AI from the app's readings; hide them in Settings › Chat & privacy.")}</p>
      {rows === null ? <p className="sub">{T("Loading…")}</p> : !shown.length ? <p className="sub">{T("No comments on the current readings.")}</p> : (
        <ol className="comments compact">
          {shown.map((n) => (
            <li key={n.id}>
              <Note n={n} kind="comment" act={act} person={person} onReply={(t) => act(() => postReply(n.id, t))} fresh={fresh(n) ? "general" : ""}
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
  const [to, setTo] = useState({ kind: "public" });
  const [text, setText] = useState("");
  const [who, setWho] = useState(""), [people, setPeople] = useState([]);
  const [err, setErr] = useState("");
  const [mine, setMine] = useState({ favourites: [], blocked: [], blocked_names: {} });
  const crew = useCrew();
  const [hideCrew, setHideCrew] = useState(false);
  const [q, setQ] = useState(""), [find, setFind] = useState("");
  const [more, setMore] = useState(false), [busy, setBusy] = useState(false);
  const end = useRef(null);
  const [lane, setLane] = useState("all");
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
    acct.preferences().then((p) => { const s = p.settings || {}; setHideCrew(!!s.hide_crew); setMine({ favourites: (s.favourites || []).map(String), blocked: (s.blocked || []).map(String), blocked_names: s.blocked_names || {} }); }).catch(() => {});
  }, []);
  // ⭐ a favourite (they can message you when "Only my favourites" is chosen) or 🚫 block (their messages disappear).
  const person = {
    groups, regroup: () => social.communities().then(setGroups),
    fav: (id) => mine.favourites.includes(String(id)),
    star: (id) => act(async () => { const f = mine.favourites.includes(String(id)) ? mine.favourites.filter((x) => x !== String(id)) : [...mine.favourites, String(id)]; setMine({ ...mine, favourites: f }); await acct.saveSettings({ favourites: f }); }),
    block: (id, name) => act(async () => { const b = [...new Set([...mine.blocked, String(id)])], n = { ...mine.blocked_names, [id]: name }; setMine({ ...mine, blocked: b, blocked_names: n }); await acct.saveSettings({ blocked: b, blocked_names: n }); }),
  };
  useEffect(() => { if (visible) { load(); return social.realtime(load); } }, [visible]);
  useEffect(() => { let live = true; social.findPeople(who).then((p) => live && setPeople(p)); return () => { live = false; }; }, [who]);
  const act = async (fn, deleted) => {
    setErr("");
    try { await fn(); if (deleted) { gone.current.add(deleted); setRows((r) => (r || []).filter((x) => x.id !== deleted)); } }
    catch (e) { setErr(T("That didn't send. Please try again.")); }
    load();
  };
  useEffect(() => {
    if (!visible || !rows || !looked) return undefined;
    const t = setTimeout(() => seen(...(lane === "all" ? Object.values(LANE) : [LANE[lane]])), 1500);
    return () => clearTimeout(t);
  }, [visible, !!rows, !!looked, lane]);
  const fresh = (n) => !!looked && [n, ...(n.replies || [])].some((x) => !x.mine && x.created_at > since(looked, LANE[n.audience] || "chat:public"));
  const lanes = lane === "all" ? Object.values(LANE) : [LANE[lane]];
  const newSince = looked && lanes.every((p) => looked[p]) ? hhmm(lanes.map((p) => looked[p]).sort()[0]) : "";
  const listed = (rows || []).filter((n) => !(hideCrew && crew[String(n.author_id)]) && (lane === "all" || n.audience === lane));
  const audience = to.kind === "group" ? (groups.find((g) => +g.id === +to.id) || {}).name : to.kind === "direct" ? to.name : T("Everyone");
  return (
    <>
      <form className="chatform" onSubmit={(e) => { e.preventDefault(); if (text.trim()) act(async () => { await social.post(text, to); setText(""); }); }}>
        <div className="chatto">
          <span className="m">{T("To")}</span>
          <select value={to.kind === "group" ? `g${to.id}` : to.kind === "direct" ? "d" : "public"} aria-label={T("Who it's for")}
            onChange={(e) => { const v = e.target.value; setTo(v === "public" ? { kind: "public" } : v === "d" ? { kind: "direct", id: "", name: "" } : { kind: "group", id: v.slice(1) }); }}>
            <option value="public">{T("Everyone")}</option>
            {groups.map((g) => <option key={g.id} value={`g${g.id}`}>{g.name}</option>)}
            <option value="d">{T("One person (private)")}</option>
          </select>
        </div>
        {to.kind === "direct" && !to.id && (
          <div className="wladd" style={{ margin: "6px 0" }}>
            <input type="search" value={who} onChange={(e) => setWho(e.target.value)} placeholder={T("Find a member by name")} aria-label={T("Find a member by name")} />
            {who.trim().length >= 2 && <div className="wlhits">{people.map((p) => <button key={p.id} type="button" onClick={() => { setTo({ kind: "direct", id: p.id, name: p.name }); setWho(""); }}><b>{p.name}</b></button>)}
              {!people.length && <span className="m" style={{ padding: "8px 12px" }}>{T("No match.")}</span>}</div>}
          </div>
        )}
        <div className="cform" style={{ margin: "6px 0 0" }}>
          <input type="text" maxLength={social.LIMIT} value={text} onChange={(e) => setText(e.target.value)} placeholder={T("Message {who}…", { who: audience || "" })} aria-label={T("Your message")} disabled={to.kind === "direct" && !to.id} />
          <Mic value={text} onChange={setText} max={social.LIMIT} disabled={to.kind === "direct" && !to.id} />
          <button type="submit" className="primary" disabled={!text.trim() || (to.kind === "direct" && !to.id)}>{T("Send")}</button>
        </div>
      </form>
      {err && <p className="note bad">{err}</p>}
      <div className="chips lanes" role="group" aria-label={T("Show")} style={{ margin: "8px 0 2px", flexWrap: "wrap" }}>
        {[["all", T("All")], ["public", T("Everyone")], ["group", T("Communities")], ["direct", T("Private")]].map(([k, l]) => (
          <button key={k} type="button" className={lane === k ? "on" : ""} aria-pressed={lane === k} onClick={() => setLane(k)}>{l}{k !== "all" && <Count n={m[k]} kind={TONE[k]} />}</button>))}
      </div>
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

function Note({ n, kind, act, head, person: who, reply, onReply, fresh }) {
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
      <span className="cav" aria-hidden="true">{n.avatar_url ? <img src={n.avatar_url} alt="" /> : String(n.author_name || "M").slice(0, 1)}</span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="chead"><b>{n.author_name || T("Member")}</b>{crewKey ? <CrewBadge /> : n.social_score != null && <Score n={n.social_score} />}{head}{fresh && <i className={"udot " + fresh} title={T("New since you last looked")} />}<span className="m">{ago(n.created_at)}</span></div>
        <div className="cbody">{n.body}</div>
        <div className="cacts">
          <button type="button" className={"linkish" + (v === 1 ? " on" : "")} onClick={() => act(() => thumb(v === 1 ? 0 : 1))} aria-label={T("Thumbs up")}><Icon n="thumbs-up" size={15} /> {+n.thumbs_up || 0}</button>
          <button type="button" className={"linkish" + (v === -1 ? " on" : "")} onClick={() => act(() => thumb(v === -1 ? 0 : -1))} aria-label={T("Thumbs down")}><Icon n="thumbs-down" size={15} /> {+n.thumbs_down || 0}</button>
          {n.responded_score != null && kind === "comment" && <span className="m">{T("at a sentiment of {s}", { s: signed(n.responded_score) })}</span>}
          {onReply && <button type="button" className={"linkish" + (replying ? " on" : "")} onClick={() => setReplying(!replying)} title={T("Reply")} aria-label={T("Reply")} aria-expanded={replying}><Icon n="reply" size={15} /></button>}
          {n.mine && <ConfirmButton title={T("Delete")} onYes={() => act(del, n.id)}><Icon n="trash" size={15} /></ConfirmButton>}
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

// ⚓ The crew badge: a MarketNavi character, written by AI from the app's readings.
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
