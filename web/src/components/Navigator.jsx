import React, { lazy, Suspense, useEffect, useRef, useState } from "react";
import Icon, { Glyphs } from "./Icon.jsx";
import { playVideo } from "./VideoPlayer.jsx";
import { T, lang } from "../lib/i18n.js";
import { askStream } from "../lib/service.js";
import Mic from "./Mic.jsx";
import { openDraft } from "../lib/draftset.js";
// Pictures in answers (NavVisuals.jsx): loaded only when an answer has one. The tag pattern is NavVisuals.TAG.
const Visual = lazy(() => import("./NavVisuals.jsx").then((m) => ({ default: m.Visual })));
const TAG = /^\s*\[\[(asset|chart|compare|history|sets|tide)\b([^\]]*)\]\]\s*$/i;

// ✨ The AI Navigator. Ask about the app, a reading, an asset or an idea; it can look things up in MarketNavi
// (readings, your Sets) but never trades or saves anything for you. Opened from the top bar, or from anywhere with
// openNavigator({question, onScreen}), which opens the side panel on its Navigator tab.
const KEY = "mn_nav_chat";
const load = () => { try { return JSON.parse(sessionStorage.getItem(KEY)) || []; } catch (e) { return []; } };
const keep = (c) => { try { sessionStorage.setItem(KEY, JSON.stringify(c.slice(-30))); } catch (e) { /* private window */ } };

// Your earlier chats (29 Nov 2026): kept on this device only (localStorage), the newest 20, each under its first
// question, so the start screen can list them and one tap opens a chat again where it was left.
const PAST = "mn_nav_past";
export const pastChats = () => { try { const l = JSON.parse(localStorage.getItem(PAST)); return Array.isArray(l) ? l : []; } catch (e) { return []; } };
const keepPast = (l) => { try { localStorage.setItem(PAST, JSON.stringify(l.slice(0, 20))); } catch (e) { /* private window or full */ } };
// The chat as it stands, filed under its id (new chats first); an empty chat is not filed.
export function filePast(id, msgs) {
  if (!id || !msgs || !msgs.some((m) => m.role === "user")) return;
  const first = msgs.find((m) => m.role === "user").content;
  keepPast([{ id, title: String(first).slice(0, 140), at: Date.now(), msgs: msgs.slice(-30).map(({ role, content, draft }) => ({ role, content: String(content).slice(0, 6000), ...(draft ? { draft } : {}) })) },
    ...pastChats().filter((c) => c.id !== id)]);
}
const newId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
const IDKEY = "mn_nav_chat_id";
const loadId = () => { try { return sessionStorage.getItem(IDKEY) || ""; } catch (e) { return ""; } };
const keepId = (id) => { try { sessionStorage.setItem(IDKEY, id); } catch (e) { /* private window */ } };
const ago = (ms) => {
  const m = Math.round((Date.now() - ms) / 60000);
  if (m < 1) return T("just now"); if (m < 60) return T("{n} min ago", { n: m });
  const h = Math.round(m / 60); if (h < 24) return T("{n} h ago", { n: h });
  const d = Math.round(h / 24); return d === 1 ? T("yesterday") : T("{n} days ago", { n: d });
};

export function openNavigator(detail) { window.dispatchEvent(new CustomEvent("mn-navigator", { detail: detail || {} })); }

// What the Navigator is looking up while it writes (advisor.LOOKING, by tool).
const LOOKING = { find_asset: () => T("Finding the asset…"), asset_readings: () => T("Reading the asset's readings…"),
  set_answer: () => T("Checking what the Set says…"), soundings_results: () => T("Reading the Soundings results…"),
  draft_set: () => T("Drafting a Set…"), other: () => T("Looking things up…") };

// The chat itself, shown in the side panel's Navigator tab. `ask` (from the panel) is a question to send now.
export default function NavigatorChat({ onScreen, ask: incoming }) {
  const [chat, setChat] = useState(load);
  const [chatId, setChatId] = useState(() => loadId() || newId());
  const [past, setPast] = useState(pastChats);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [live, setLive] = useState({ text: "", status: "" });   // the answer as it is being written
  const [err, setErr] = useState("");
  const end = useRef(null), box = useRef(null);

  const send = async (question, extra) => {
    const text = String(question || "").trim();
    if (!text || busy) return;
    setErr(""); setBusy(true);
    const before = chat;
    const next = [...chat, { role: "user", content: text }];
    setChat(next); setQ(""); setLive({ text: "", status: "" });
    let words = "";
    const onEvent = (ev) => {
      if (ev.t === "text") { words += ev.d || ""; setLive({ text: words, status: "" }); }
      else if (ev.t === "reset") { words = ""; setLive({ text: "", status: "" }); }
      else if (ev.t === "status") setLive({ text: words, status: (LOOKING[ev.k] || LOOKING.other)() });
    };
    try {
      const got = await askStream(text, before.map(({ role, content }) => ({ role, content })), lang, [onScreen || "", extra || ""].filter(Boolean).join("\n"), onEvent);
      const done = [...next, { role: "assistant", content: got.answer, notes: got.notes || [], ...(got.draft ? { draft: got.draft } : {}) }];
      setChat(done); keep(done); keepId(chatId); filePast(chatId, done); setPast(pastChats());
    } catch (e) {
      setChat(before);
      setQ(text);
      setErr(e.status === 429 ? T("That's your Navigator questions for today. It's back tomorrow.") : e.status === 0
        ? T("The Navigator isn't reachable just now. Please try again in a minute.") : T("The Navigator couldn't answer just now. Please try again."));
    }
    setBusy(false); setLive({ text: "", status: "" });
  };

  useEffect(() => { if (incoming && incoming.question) send(incoming.question, incoming.onScreen); else if (box.current) box.current.focus(); }, [incoming]);
  useEffect(() => { if (end.current) end.current.scrollIntoView({ block: "end" }); }, [chat, busy, live.text.length > 0]);

  return (
    <div className="navchat">
      <div className="navbody">
        {!chat.length && (
          <div className="navhint">
            <p>{T("Ask anything about MarketNavi: what a reading means, where to find something, or how to test an idea. It explains; no buy or sell calls.")}</p>
            {past.length > 0 && (
              <div className="navpast">
                <span className="navpasth"><Icon n="clock" size={14} /> {T("Your recent questions")}
                  <button type="button" className="linkish" onClick={() => { keepPast([]); setPast([]); }} title={T("Forget them on this device")}>{T("Clear")}</button></span>
                {past.slice(0, 6).map((c) => (
                  <button key={c.id} type="button" className="navsug navold" onClick={() => { setChat(c.msgs); keep(c.msgs); setChatId(c.id); keepId(c.id); setErr(""); }}
                    title={T("Open this chat again")}>
                    <span>{c.title}</span><span className="m">{ago(c.at)}{c.msgs.length > 2 ? " · " + T("{n} questions", { n: c.msgs.filter((m) => m.role === "user").length }) : ""}</span>
                  </button>
                ))}
              </div>
            )}
            {past.length > 0 && <span className="navpasth">{T("Or try")}</span>}
            {[T("What does a Stretch of −40 mean?"), T("Why is the Tide going out?"), T("Which of my Sets say yes on this asset?")].map((s) => (
              <button key={s} type="button" className="navsug" onClick={() => send(s)}>{s}</button>
            ))}
          </div>
        )}
        {chat.map((m, i) => (
          <div key={i} className={"navmsg " + m.role}>
            {m.role === "assistant" ? <Rich text={m.content} /> : m.content}
            {m.draft && <button type="button" className="ghost bordered navdraft" title={T("Opens it in Canvas, not saved yet: check it, change it, then save it")} onClick={() => openDraft(m.draft, T("Drafted by the AI Navigator and not saved yet. Check each line, then save it."))}><Icon n="blocks" size={16} /> {T("Open the draft Set")}</button>}
            {(m.notes || []).map((n, j) => <div key={j} className="navnote">{n}</div>)}
          </div>
        ))}
        {busy && (live.text
          ? <div className="navmsg assistant"><Rich text={live.text} /></div>
          : <div className="navmsg assistant m">{live.status || T("Thinking…")}</div>)}
        {err && <div className="note bad">{err}</div>}
        <div ref={end} />
      </div>
      <form className="navform" onSubmit={(e) => { e.preventDefault(); send(q); }}>
        {chat.length > 0 && <button type="button" className="ghost" onClick={() => { filePast(chatId, chat); setPast(pastChats()); const id = newId(); setChatId(id); keepId(id); setChat([]); keep([]); setErr(""); }} title={T("New chat")} aria-label={T("New chat")}>＋</button>}
        <textarea ref={box} rows={2} value={q} maxLength={4000} placeholder={T("Ask about the app, an asset, a Set or an idea…")} aria-label={T("Your question")}
          onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(q); } }} />
        <Mic value={q} onChange={setQ} disabled={busy} max={4000} onDone={() => box.current && box.current.focus()} />
        <button type="submit" className="primary" disabled={busy || !q.trim()}>{T("Ask")}</button>
      </form>
    </div>
  );
}

export function Sparkle() {
  return <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"><path d="M12 3l1.8 4.6L18 9l-4.2 1.4L12 15l-1.8-4.6L6 9l4.2-1.4z" /><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z" /></svg>;
}

// A small, safe Markdown subset: paragraphs, bullet and numbered lists, tables, **bold**, *italic*, `code` and headings.
// A markdown link: a training video (…?view=video&v=<name>) plays in the app's player; a page of the app (#…) opens
// in place; a web address opens in a new tab. Anything else shows as plain words.
function Link({ label, href }) {
  const vid = /[?&]v=([a-z0-9-]+)/i.exec(href || "");
  const text = <Glyphs text={label.replace(/^\s*🎬\s*/u, "")} />;
  if (vid && /view=video/.test(href)) return <button type="button" className="linkish navvid" onClick={() => playVideo(vid[1])}><Icon n="play" size={14} tone={false} /> {text}</button>;
  if (/^#[\w/-]*$/.test(href)) return <a className="linkish" href={href}>{text}</a>;
  if (/^https:\/\//.test(href)) return <a className="linkish" href={href} target="_blank" rel="noopener noreferrer">{text}</a>;
  return text;
}
function inline(s) {
  const out = []; const re = /(\[[^\]]+\]\([^)\s]+\)|\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/g; let last = 0, m, k = 0;
  while ((m = re.exec(s))) {
    if (m.index > last) out.push(<Glyphs key={k++} text={s.slice(last, m.index)} />);
    const t = m[0], link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(t);
    out.push(link ? <Link key={k++} label={link[1]} href={link[2]} /> : t.startsWith("**") ? <b key={k++}><Glyphs text={t.slice(2, -2)} /></b> : t.startsWith("`") ? <code key={k++}>{t.slice(1, -1)}</code> : <i key={k++}><Glyphs text={t.slice(1, -1)} /></i>);
    last = m.index + t.length;
  }
  if (last < s.length) out.push(<Glyphs key={k++} text={s.slice(last)} />);
  return out;
}
export function Rich({ text }) {
  const blocks = []; let list = null;
  String(text || "").split("\n").forEach((raw, i) => {
    const line = raw.trimEnd();
    const bullet = /^\s*[-*•]\s+(.*)/.exec(line), num = /^\s*\d+[.)]\s+(.*)/.exec(line), head = /^#{1,4}\s+(.*)/.exec(line);
    if (TAG.test(line)) { list = null; blocks.push({ kind: "vis", text: line }); return; }   // a picture the app draws (NavVisuals)
    if (/^\s*\[\[[a-z]*\b[^\]]*$/i.test(line)) return;    // a picture tag still being written: shown once it's whole
    const row = /^\s*\|(.*)\|\s*$/.exec(line);
    if (row) {                                   // "| a | b |" tables (28 Nov 2026: they showed as raw pipes)
      if (/^[\s|:-]+$/.test(row[1])) return;     // the |---|---| line
      if (!list || list.kind !== "table") { list = { kind: "table", rows: [] }; blocks.push(list); }
      list.rows.push(row[1].split("|").map((c) => c.trim()));
      return;
    }
    if (list && list.kind === "table" && !line.trim()) return;   // a blank line inside a table keeps it whole
    if (bullet || num) {
      const kind = bullet ? "ul" : "ol";
      if (!list || list.kind !== kind) { list = { kind, items: [] }; blocks.push(list); }
      list.items.push((bullet || num)[1]);
      return;
    }
    list = null;
    if (!line.trim()) return;
    blocks.push(head ? { kind: "h", text: head[1] } : { kind: "p", text: line });
  });
  return <>{blocks.map((b, i) => b.kind === "table" ? (
    <div key={i} className="navtable"><table><thead><tr>{b.rows[0].map((c, j) => <th key={j}>{inline(c)}</th>)}</tr></thead>
      <tbody>{b.rows.slice(1).map((r, j) => <tr key={j}>{r.map((c, k) => <td key={k}>{inline(c)}</td>)}</tr>)}</tbody></table></div>)
    : b.kind === "ul" ? <ul key={i}>{b.items.map((x, j) => <li key={j}>{inline(x)}</li>)}</ul>
    : b.kind === "ol" ? <ol key={i}>{b.items.map((x, j) => <li key={j}>{inline(x)}</li>)}</ol>
    : b.kind === "vis" ? <Suspense key={i} fallback={<div className="nvcard m">{T("Loading…")}</div>}><Visual tag={b.text} /></Suspense>
    : b.kind === "h" ? <p key={i}><b>{inline(b.text)}</b></p> : <p key={i}>{inline(b.text)}</p>)}</>;
}
