import { useUnread, seen, refresh } from "../../lib/unread.js";
import FIXES from "../../../../ops/self_heal.json";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { useFold } from "../../components/Fold.jsx";
import { supabase } from "../../lib/supabase.js";
import { call } from "../../lib/service.js";
import { useFounders, founderNo } from "../../lib/founders.js";
import Icon, { Tile } from "../../components/Icon.jsx";
import { BrandMark } from "../alerts/Alerts.jsx";
import DemoLab from "./DemoLab.jsx";

// 🛡️ Admin: the classic admin panel's lists (Members, Feedback, Reported comments, Beta requests, Blacklist), shown
// only to an account whose profile role is admin. English only, as in the classic app. Everything goes through the
// admin database functions with the admin's own sign-in, and each of them checks the admin role itself, so nobody
// else can read or change these lists even by opening #admin. The welcome and barred emails go from the background
// worker (beta_worker.py). The NDA tools, AI provider choice and page timings stay in the classic app.
export const ADMIN_ICONS = ["users", "message-square-text", "flag", "ticket", "ban", "shield", "check", "x", "trash", "image", "mail", "user-plus", "user-check", "pause", "play", "chevron-up", "chevron-down", "download", "eye", "server-cog", "external-link", "clapperboard", "link", "unlink", "send", "flask-conical", "refresh-cw", "search", "pencil", "lock"];

const SECTIONS = [["members", "users", "Members"], ["feedback", "message-square-text", "Feedback"], ["reports", "flag", "Reported comments"], ["beta", "ticket", "Beta requests"], ["blacklist", "ban", "Blacklist"], ["system", "server-cog", "System"], ["tiktok", "clapperboard", "TikTok"], ["bulletins", "megaphone", "Bulletins"], ["crew", "anchor", "Crew"], ["broadcast", "send", "Broadcast"], ["lab", "flask-conical", "Demo trading lab"]];

const FEEDBACK_STATUS = { submitted: "Submitted", under_review: "Under review", accepted: "Accepted", in_development: "In development", in_production: "In production", rejected: "Rejected", closed: "Closed" };
const FEEDBACK_NEXT = { submitted: ["under_review"], under_review: ["accepted", "rejected"], accepted: ["in_development"], in_development: ["in_production"], in_production: ["closed"], rejected: ["closed"] };
const REPORT_STATUS = { reported: "Reported", submitted: "Reported", under_review: "Under review", rejected: "Rejected", upheld: "Upheld" };
const REPORT_NEXT = { reported: ["under_review"], submitted: ["under_review"], under_review: ["rejected", "upheld"] };
const REPORT_REASONS = { promotion: "Promoting an asset", advice: "Presented as financial advice", harassment: "Harassment or a personal attack", spam: "Spam", other: "Something else" };
const CODES = { reason: "Write a short reason first.", step: "That status change is not the next step.", missing: "That item is no longer there.", forbidden: "This account cannot change that.", exists: "That email is already on the list.", self: "That is the admin account. It stays able to log in.", email: "Enter a valid email." };
const FAILED = "That could not be saved. Run the latest supabase_rls.sql in the Supabase SQL editor, then try again.";

// A rough AI cost at list prices ($ per million tokens in, out), as the classic panel works it out.
const AI_PRICES = [["claude-sonnet", 2, 10], ["claude-opus", 5, 25], ["claude-haiku", 1, 5], ["grok", 3, 15], ["gpt", 2.5, 10], ["gemini", 1.25, 10]];
function aiCost(r, s = "") {
  const p = AI_PRICES.find(([k]) => String(r.model || "").startsWith(k)) || ["", 3, 15];
  const n = (k) => Number(r[k + s] || 0);
  return (n("input") * p[1] + n("cache_read") * p[1] * 0.1 + n("cache_write") * p[1] * 1.25 + n("output") * p[2]) / 1e6;
}

async function rows(fn) {
  const { data, error } = await supabase.rpc(fn);
  if (error) return null;
  const d = typeof data === "string" ? JSON.parse(data) : data;
  return Array.isArray(d) ? d.filter((r) => r && typeof r === "object") : [];
}
async function code(fn, args) {
  const { data, error } = await supabase.rpc(fn, args);
  if (error) return "failed";
  return String(data || "").replace(/"/g, "").trim() || "failed";
}
const since = (v) => (v ? (Date.now() - new Date(v).getTime()) / 1000 : null);
const validEmail = (s) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(s);

export default function Admin({ section, account }) {
  const on = SECTIONS.some(([k]) => k === section) ? section : "members";
  const waiting = useUnread().admin || {};        // what needs you in each section (8 Dec 2026)
  // Bulletins counts what was published since you last looked, so opening Bulletins (and only Bulletins) clears its
  // marker (20 Dec 2026). The other sections count what waits for you to act on: each load of their rows, on opening
  // and after every action, asks for the counts again, so a dealt-with item's marker goes at once.
  useEffect(() => { if (on === "bulletins") seen("admin"); }, [on]);
  const cur = SECTIONS.find(([k]) => k === on);
  const zone = (account && account.zone) || "UTC";
  const when = (v) => {
    if (!v) return "—";
    try { return new Intl.DateTimeFormat("en-GB", { timeZone: zone, day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(v)); } catch (e) { return String(v).replace("T", " ").slice(0, 16); }
  };
  return (
    <div className="settings admin">
      <nav className="snav" aria-label="Admin">
        <h1>Admin</h1>
        {SECTIONS.map(([k, ic, l]) => <a key={k} href={`#admin/${k}`} className={on === k ? "on" : ""} aria-current={on === k ? "page" : undefined}><Tile n={ic} size={17} /> {l}
          {waiting[k] > 0 && <b className="ucount direct" title={`${waiting[k]} waiting`}>{waiting[k]}</b>}</a>)}
      </nav>
      <div className="sbody">
        <h2 className="helph"><Tile n={cur[1]} size={18} /> {cur[2]}</h2>
        {on === "members" && <Members when={when} />}
        {on === "feedback" && <Feedback when={when} />}
        {on === "reports" && <Reports when={when} />}
        {on === "beta" && <Beta when={when} nda={account && account.nda} />}
        {on === "blacklist" && <Blacklist when={when} />}
        {on === "system" && <System when={when} />}
        {on === "tiktok" && <TikTok />}
        {on === "bulletins" && <Bulletins when={when} />}
        {on === "crew" && <Crew when={when} />}
        {on === "broadcast" && <Broadcast when={when} />}
        {on === "lab" && <DemoLab when={when} />}
      </div>
    </div>
  );
}

// One table you sort by clicking a column title (again to reverse). cols: [key, title, value(row), cell(row), num].
function SortTable({ cols, list, first, desc = true, rowKey = (r) => r.id, extra, lead, fold }) {
  const [sort, setSort] = useState([first, desc]);
  const slide = useFold();
  const col = cols.find((c) => c[0] === sort[0]) || cols[0];
  const sorted = useMemo(() => {
    const v = col[2];
    return [...list].sort((a, b) => {
      const x = v(a), y = v(b);
      const nx = x == null || x === "", ny = y == null || y === "";
      if (nx || ny) return nx === ny ? 0 : nx ? 1 : -1;                         // blanks last either way
      const c = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
      return sort[1] ? -c : c;
    });
  }, [list, sort[0], sort[1]]);
  return (
    <div className="admscroll" onScroll={slide}>
      <table className={"t sig adm pin1" + (fold ? " fold1" : "")}>
        <thead><tr>{lead && <th>{lead}</th>}{cols.map(([k, l, , , num]) => (
          <th key={k} className={num ? "r" : ""} aria-sort={sort[0] === k ? (sort[1] ? "descending" : "ascending") : undefined}>
            <button type="button" onClick={() => setSort([k, sort[0] === k ? !sort[1] : !!num])} title={`Sort by ${l}`}>
              {l}{sort[0] === k && <Icon n={sort[1] ? "chevron-down" : "chevron-up"} size={13} />}
            </button>
          </th>))}{extra && !lead && <th />}</tr></thead>
        <tbody>{sorted.map((r) => (
          <tr key={rowKey(r)}>{lead && <td>{extra(r)}</td>}{cols.map(([k, , v, cell, num]) => <td key={k} className={num ? "r" : ""}>{cell ? cell(r) : (v(r) ?? "—")}</td>)}{extra && !lead && <td className="r">{extra(r)}</td>}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function Face({ name, avatar, extra }) {
  const ok = /^https:\/\/[^\s"'<>\\]+$/.test(String(avatar || ""));
  const label = String(name || "Member").trim() || "Member";
  return <span className="admface">{ok ? <img src={avatar} alt="" /> : <i>{label[0].toUpperCase()}</i>}<span className="fname">{label}</span>{extra && <span className="m">{extra}</span>}</span>;
}

function Find({ value, set, place, children }) {
  return (
    <div className="admtools">
      <label className="admfind"><Icon n="search" size={15} /><input type="search" value={value} onChange={(e) => set(e.target.value)} placeholder={place} aria-label={place} /></label>
      {children}
    </div>
  );
}

function Note({ note }) {
  if (!note) return null;
  return <p className={"note " + (note[0] === "ok" ? "good" : "bad")}>{note[1]}</p>;
}

function useRows(fn) {
  const [list, setList] = useState(undefined);
  const load = () => rows(fn).then((x) => { setList(x); refresh(); });
  useEffect(() => { load(); }, [fn]);
  return [list, load];
}

function Loading({ list, missing }) {
  if (list === undefined) return <div className="empty" style={{ height: 200 }}>Loading…</div>;
  if (list === null) return <p className="sub">{missing}</p>;
  return null;
}

// 👥 Every account: when it joined and was last seen, how much it uses the app, and its AI use.
function Members({ when }) {
  const [list, load] = useRows("admin_members");
  const [note, setNote] = useState(null);
  const [q, setQ] = useState("");
  const [plan, setPlan] = useState("");
  if (!list) return <Loading list={list} missing="The Members list isn't switched on yet: run sql/2026-12-06_member_activity.sql in the Supabase SQL editor." />;
  const seen = list.map((r) => since(r.last_seen_at));
  const within = (s) => seen.filter((x) => x != null && x < s).length;
  const cost30 = list.reduce((a, r) => a + (r.ai || []).reduce((b, x) => b + aiCost(x, "_30d"), 0), 0);
  const find = q.trim().toLowerCase();
  const shown = list.filter((r) => (!find || `${r.name || ""} ${r.email || ""}`.toLowerCase().includes(find)) && (!plan || (r.plan || "pro") === plan));
  const state = (r) => { const s = since(r.last_seen_at); return s == null ? ["off", "Not seen yet"] : s < 300 ? ["now", "Active now"] : s < 86400 ? ["day", "Last 24 hours"] : s < 7 * 86400 ? ["week", "Last 7 days"] : ["off", "Earlier"]; };
  const ai = (r, s) => (r.ai || []).reduce((a, x) => a + aiCost(x, s), 0);
  const calls = (r, s) => (r.ai || []).reduce((a, x) => a + Number(x["calls" + s] || 0), 0);
  const num = (k) => (r) => Number(r[k] || 0);
  return (
    <>
      <div className="tiles admtiles">
        <div className="tile"><div className="l">Accounts</div><div className="v">{list.length}</div></div>
        <div className="tile" title="The app open in the last 5 minutes"><div className="l">Active now</div><div className="v">{within(300)}</div></div>
        <div className="tile"><div className="l">Last 24 hours</div><div className="v">{within(86400)}</div></div>
        <div className="tile"><div className="l">Last 7 days</div><div className="v">{within(7 * 86400)}</div></div>
        <div className="tile" title="A rough cost at list prices; the bill is on each AI maker's console"><div className="l">AI, 30 days</div><div className="v">${cost30.toFixed(2)}</div></div>
      </div>
      <Find value={q} set={setQ} place="Name or email">
        <select value={plan} onChange={(e) => setPlan(e.target.value)} aria-label="Plan">
          <option value="">All plans</option>{["free", "plus", "pro", "elite"].map((p) => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}
        </select>
      </Find>
      <p className="sub">Click a column title to sort. Times are in your own time zone. AI cost is a rough figure at list prices. The buttons on the right of each row: beta approval, plan, pause, ban and delete.</p>
      <Note note={note} />
      <SortTable list={shown} first="seen" fold extra={(r) => <MemberActions r={r} reload={load} say={setNote} />} cols={[
        ["name", "Member", (r) => String(r.name || "").toLowerCase(), (r) => <span className="admwho"><i className={"dot " + state(r)[0]} title={state(r)[1]} /><Face name={r.name} avatar={r.avatar} />{r.role === "admin" && <span title="Admin"><Icon n="shield" size={14} /></span>}{r.banned ? <span className="admstat bad" title="On the blacklist: see ⛔ Barred emails">Banned</span> : r.paused ? <span className="admstat warn" title="Can't sign in until resumed">Paused</span> : null}</span>],
        ["beta", "Beta", (r) => r.beta || "", (r) => ({ approved: <span className="admstat good">Approved</span>, pending: <span className="admstat warn">Pending</span>, declined: <span className="admstat bad">Declined</span> })[r.beta] || <span className="m">—</span>],
        ["email", "Email", (r) => r.email || ""],
        ["plan", "Plan", (r) => r.plan || "pro", (r) => <span className={"plan " + (r.plan || "pro")}>{(r.plan || "pro")[0].toUpperCase() + (r.plan || "pro").slice(1)}</span>],
        ["joined", "Joined", (r) => r.created_at || "", (r) => when(r.created_at)],
        ["signin", "Last sign-in", (r) => r.last_sign_in_at || "", (r) => when(r.last_sign_in_at)],
        ["seen", "Last seen", (r) => r.last_seen_at || "", (r) => when(r.last_seen_at)],
        ["hours", "Hours", (r) => Number(r.seconds || 0) / 3600, (r) => (Number(r.seconds || 0) / 3600).toFixed(1), true],
        ["visits", "Visits", num("visits"), null, true],
        ["days", "Days", num("active_days"), null, true],
        ["sets", "Sets", num("sets"), null, true],
        ["scans", "Scans", num("scans"), null, true],
        ["funnels", "Funnels", num("funnels"), null, true],
        ["points", "Points", num("social_points"), null, true],
        ["chat", "Chat", num("chat_messages"), null, true],
        ["comments", "Comments", num("comments"), null, true],
        ["feedback", "Feedback", num("feedback"), null, true],
        ["ai30", "AI calls, 30 d", (r) => calls(r, "_30d"), null, true],
        ["ai", "AI calls", (r) => calls(r, ""), null, true],
        ["cost30", "AI $, 30 d", (r) => ai(r, "_30d"), (r) => ai(r, "_30d").toFixed(2), true],
        ["cost", "AI $", (r) => ai(r, ""), (r) => ai(r, "").toFixed(2), true],
        ["via", "Sign-in", (r) => ({ google: "Google", email: "Email" })[r.sign_in] || r.sign_in || ""],
      ]} />
    </>
  );
}

// ⚙️ Actions on one account (1 Dec 2026): beta approval, plan, pause or resume, ban, delete. Ban and delete ask first;
// delete wants the account's email typed. Admins (and you) can't be paused, banned or deleted here.
const PLANS = ["free", "plus", "pro", "elite"];
const ACTION_WHY = { forbidden: "This account can't do that.", self: "Not on your own account.", admin: "Not on another admin's account.",
  missing: "That account is no longer there.", confirm: "The email typed doesn't match.", linked: "Something still points at this account, so it can't be deleted yet.",
  plan: "That plan isn't one we offer.", taken: "Another founding member already has that number.", number: "Founding numbers run from 1 to 999.", exists: "Already approved.", failed: "That didn't work. Run sql/2026-12-30_admin_member_actions.sql in Supabase, then try again." };
function MemberActions({ r, reload, say }) {
  const [ask, setAsk] = useState("");                         // "", "ban", "delete", "unbeta"
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const locked = r.role === "admin";
  const founder = useFounders()[String(r.id)];
  const [fno, setFno] = useState("");
  const run = async (fn, args, done) => {
    setBusy(true);
    const c = await code(fn, args);
    setBusy(false); setAsk(""); setTyped("");
    say(c === "ok" ? ["ok", done] : ["bad", `${r.email}: ${ACTION_WHY[c] || ACTION_WHY.failed}`]);
    if (c === "ok") { reload(); if (fn === "admin_set_founder") window.dispatchEvent(new Event("mn:founders")); }
  };
  const approve = () => (r.beta_request && r.beta !== "approved"
    ? run("review_beta_request", { request_id: Number(r.beta_request), decision: "approved" }, `${r.email} is approved for the beta.`)
    : run("add_beta_email", { address: r.email }, `${r.email} is approved for the beta.`));
  const unapprove = () => (r.beta_request
    ? run("review_beta_request", { request_id: Number(r.beta_request), decision: "declined" }, `${r.email}'s beta approval is taken back. Their account stays; pause it to stop them signing in.`)
    : run("remove_beta_email", { address: r.email }, `${r.email}'s beta approval is taken back. Their account stays; pause it to stop them signing in.`));
  if (ask === "ban") return (
    <span className="admrow nowrap"><span className="m">Ban {r.email}? They're emailed and can't sign in or sign up again.</span>
      <button type="button" className="danger-btn sm" disabled={busy} onClick={() => run("add_blacklist_email", { address: r.email }, `${r.email} is banned. The email goes out within about five minutes.`)}>Ban</button>
      <button type="button" className="ghost sm" onClick={() => setAsk("")}>Cancel</button></span>);
  if (ask === "delete") return (
    <span className="admrow nowrap"><span className="m">Delete for good, with all its data? Type the email:</span>
      <input type="email" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={r.email} aria-label="Type the account's email to confirm" style={{ width: 200 }} />
      <button type="button" className="danger-btn sm" disabled={busy || typed.trim().toLowerCase() !== String(r.email || "").toLowerCase()} onClick={() => run("admin_delete_member", { p_user: r.id, p_confirm: typed.trim() }, `${r.email} is deleted.`)}>Delete</button>
      <button type="button" className="ghost sm" onClick={() => { setAsk(""); setTyped(""); }}>Cancel</button></span>);
  if (ask === "founder") return (
    <span className="admrow nowrap"><span className="m">Founding member number for {r.email}:</span>
      <input type="number" min="1" max="999" value={fno} onChange={(e) => setFno(e.target.value)} placeholder={founder ? String(founder) : "e.g. 3"} aria-label="Founding member number" style={{ width: 80 }} />
      <button type="button" className="primary sm" disabled={busy || !(Number(fno) >= 1)} onClick={() => run("admin_set_founder", { p_user: r.id, p_number: Number(fno) }, `${r.email} is founding member ${founderNo(Number(fno))}.`)}>Save</button>
      {founder && <button type="button" className="ghost sm" disabled={busy} onClick={() => run("admin_set_founder", { p_user: r.id, p_number: null }, `${r.email} is no longer a founding member.`)}>Remove</button>}
      <button type="button" className="ghost sm" onClick={() => { setAsk(""); setFno(""); }}>Cancel</button></span>);
  if (ask === "unbeta") return (
    <span className="admrow nowrap"><span className="m">Take back {r.email}'s beta approval?</span>
      <button type="button" className="primary sm" disabled={busy} onClick={unapprove}>Take back</button>
      <button type="button" className="ghost sm" onClick={() => setAsk("")}>Cancel</button></span>);
  return (
    <span className="admrow nowrap admacts">
      {r.beta === "approved"
        ? <button type="button" className="ghost icon on good" disabled={busy} onClick={() => setAsk("unbeta")} title="Approved for the beta. Click to take approval back." aria-label="Beta approved"><Icon n="user-check" /></button>
        : <button type="button" className="ghost icon" disabled={busy} onClick={approve} title={r.beta === "pending" ? "Beta request pending: approve" : r.beta === "declined" ? "Beta declined: approve after all" : "Approve for the beta"} aria-label="Approve for the beta"><Icon n="user-plus" /></button>}
      <select value={r.plan || "pro"} disabled={busy} onChange={(e) => run("admin_set_plan", { p_user: r.id, p_plan: e.target.value }, `${r.email} is now on ${e.target.value[0].toUpperCase() + e.target.value.slice(1)}.`)} aria-label="Plan" title="Change the plan">
        {PLANS.map((p) => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}
      </select>
      <button type="button" className={"ghost icon" + (founder ? " on good" : "")} disabled={busy} onClick={() => { setFno(founder ? String(founder) : ""); setAsk("founder"); }}
        title={founder ? `Founding member ${founderNo(founder)}. Click to change.` : "Make a founding member (numbered badge)"} aria-label="Founding member"><Icon n="crown" /></button>
      {locked && <><i className="admslot" /><i className="admslot" /><i className="admslot" /></>}
      {!locked && (r.paused
        ? <button type="button" className="ghost icon on warn" disabled={busy} onClick={() => run("admin_pause_member", { p_user: r.id, p_pause: false }, `${r.email} can sign in again.`)} title="Paused. Click to resume access." aria-label="Resume"><Icon n="play" /></button>
        : <button type="button" className="ghost icon" disabled={busy || r.banned} onClick={() => run("admin_pause_member", { p_user: r.id, p_pause: true }, `${r.email} is paused: signed out and can't sign in until resumed. Nothing is deleted and no email goes.`)} title="Pause access (signs them out; nothing deleted, no email)" aria-label="Pause"><Icon n="pause" /></button>)}
      {!locked && r.banned && <i className="admslot" />}
      {!locked && !r.banned && <button type="button" className="ghost icon" disabled={busy} onClick={() => setAsk("ban")} title="Ban (asks first)" aria-label="Ban"><Icon n="ban" /></button>}
      {!locked && <button type="button" className="ghost icon" disabled={busy} onClick={() => setAsk("delete")} title="Delete the account for good (asks first)" aria-label="Delete"><Icon n="trash" /></button>}
    </span>
  );
}

// A status you move one step at a time: pick the next step, then Save (a rejection needs a short reason).
function Step({ status, labels, next, onSave, confirmWord, needsReason }) {
  const [pick, setPick] = useState(status);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const opts = [status, ...(next[status] || [])];
  const save = async () => { setBusy(true); const ok = await onSave(pick, reason.trim()); setBusy(false); if (!ok) setPick(status); };
  return (
    <div className="admstep">
      <select value={pick} onChange={(e) => setPick(e.target.value)} disabled={opts.length < 2} aria-label="Status">
        {opts.map((s) => <option key={s} value={s}>{labels[s] || s}</option>)}
      </select>
      {pick !== status && (
        <>
          {needsReason === pick && <input type="text" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason (shown to the member)" aria-label="Rejection reason" />}
          <span className="admrow">
            <button type="button" className="primary sm" disabled={busy || (needsReason === pick && reason.trim().length < 4)} onClick={save}>{(confirmWord && confirmWord[pick]) || "Save"}</button>
            <button type="button" className="ghost sm" onClick={() => setPick(status)}>Cancel</button>
          </span>
        </>
      )}
    </div>
  );
}

const why = (c) => CODES[c] || FAILED;

// 💬 Feedback from the Feedback box, moved through its steps (the member is told at each step).
function Feedback({ when }) {
  const [list, load] = useRows("admin_feedback");
  const [q, setQ] = useState("");
  const [closed, setClosed] = useState(false);
  const [note, setNote] = useState(null);
  const [shots, setShots] = useState({});
  useEffect(() => {
    const paths = (list || []).flatMap((r) => r.images || []).filter((p) => p && !shots[p]);
    if (!paths.length) return;
    supabase.storage.from("feedback").createSignedUrls(paths, 3600).then(({ data }) => {
      const m = {}; (data || []).forEach((x) => { if (x.signedUrl) m[x.path] = x.signedUrl; });
      setShots((s) => ({ ...s, ...m }));
    }).catch(() => {});
  }, [list]);
  if (!list) return <Loading list={list} missing="Feedback isn't ready yet. Run the latest supabase_rls.sql in the Supabase SQL editor." />;
  const user = (r) => String(r.username || "").trim() || String(r.email || "").split("@")[0] || "Member";
  const find = q.trim().toLowerCase();
  const shown = list.filter((r) => (closed || r.status !== "closed") && (!find || [r.kind === "enhancement" ? "enhancement" : "issue", r.body, user(r), r.email, FEEDBACK_STATUS[r.status]].join(" ").toLowerCase().includes(find)));
  const open = list.filter((r) => r.status !== "closed").length;
  const waiting = list.filter((r) => ["submitted", "under_review"].includes(r.status)).length;   // what the Admin marker counts
  const save = (r) => async (next, reason) => {
    const c = await code("review_feedback", { note_id: Number(r.id), next_status: next, reason });
    if (c !== "ok") { setNote(["bad", why(c)]); return false; }
    setNote(["ok", `Moved to ${FEEDBACK_STATUS[next]}.`]); load(); return true;
  };
  return (
    <>
      <p className="sub">{open} open, {waiting} waiting for your decision (Submitted or Under review: the count on the Feedback tab). Move each note one step at a time; the member is told at each step. A rejection needs a short reason.</p>
      <Find value={q} set={setQ} place="Search feedback"><label className="ptog"><input type="checkbox" checked={closed} onChange={(e) => setClosed(e.target.checked)} /> <span>Show closed</span></label></Find>
      <Note note={note} />
      {!shown.length ? <p className="sub">{find ? "No feedback matches that search." : "No open feedback."}</p> : (
        <SortTable list={shown} first="date" rowKey={(r) => `${r.id}-${r.status}`} cols={[
          ["type", "Type", (r) => (r.kind === "enhancement" ? "Enhancement" : "Issue")],
          ["comment", "Comment", (r) => String(r.body || "").toLowerCase(), (r) => (
            <div className="admtext">{String(r.body || "").trim() || "—"}
              {(r.images || []).length > 0 && <div className="admshots">{r.images.map((p, i) => shots[p] ? <a key={p} href={shots[p]} target="_blank" rel="noopener noreferrer" title="Open full size"><img src={shots[p]} alt="" /></a> : <span key={p} className="m"><Icon n="image" size={14} /> {i + 1}</span>)}</div>}
            </div>)],
          ["date", "Submitted", (r) => r.created_at || "", (r) => when(r.created_at)],
          ["user", "Member", (r) => user(r).toLowerCase(), (r) => <Face name={user(r)} avatar={r.avatar} />],
          ["email", "Email", (r) => r.email || ""],
          ["status", "Status", (r) => FEEDBACK_STATUS[r.status] || "", (r) => <Step status={FEEDBACK_STATUS[r.status] ? r.status : "submitted"} labels={FEEDBACK_STATUS} next={FEEDBACK_NEXT} needsReason="rejected" onSave={save(r)} />],
        ]} />
      )}
    </>
  );
}

// 🚩 Comments members reported: review, then reject the report or uphold it (which removes the comment).
function Reports({ when }) {
  const [list, load] = useRows("admin_reports");
  const [q, setQ] = useState("");
  const [decided, setDecided] = useState(false);
  const [note, setNote] = useState(null);
  if (!list) return <Loading list={list} missing="Reports aren't ready yet. Run the latest supabase_rls.sql in the Supabase SQL editor." />;
  const where = (r) => `${r.place === "chat" ? "General chat" : "Social signals"} ${r.message_kind === "reply" ? "reply" : "comment"}${r.asset_key ? ` · ${String(r.asset_key).trim().replace("|", " · ")}` : ""}`;
  const person = (name, email) => String(name || "").trim() || String(email || "").split("@")[0] || "Member";
  const reason = (r) => REPORT_REASONS[r.reason] || r.reason || "";
  const find = q.trim().toLowerCase();
  const shown = list.filter((r) => (decided || !["rejected", "upheld"].includes(r.status)) && (!find || [r.comment_body, where(r), reason(r), r.note, person(r.author_name), person(r.reporter_name, r.reporter_email), r.reporter_email, REPORT_STATUS[r.status]].join(" ").toLowerCase().includes(find)));
  const open = list.filter((r) => !["rejected", "upheld"].includes(r.status)).length;
  const save = (r) => async (next) => {
    const c = await code("review_comment_report", { report_id: Number(r.id), next_status: next });
    if (c !== "ok") { setNote(["bad", why(c)]); return false; }
    setNote(["ok", next === "upheld" ? "Report upheld: the comment was removed." : `Moved to ${REPORT_STATUS[next]}.`]); load(); return true;
  };
  return (
    <>
      <p className="sub">{open} open. Mark a report under review, then reject it or uphold it. Upholding removes the comment and counts a warning against its author.</p>
      <Find value={q} set={setQ} place="Search reports"><label className="ptog"><input type="checkbox" checked={decided} onChange={(e) => setDecided(e.target.checked)} /> <span>Show decided</span></label></Find>
      <Note note={note} />
      {!shown.length ? <p className="sub">{find ? "No reports match that search." : "No open reports."}</p> : (
        <SortTable list={shown} first="date" rowKey={(r) => `${r.id}-${r.status}`} cols={[
          ["comment", "Comment", (r) => String(r.comment_body || "").toLowerCase(), (r) => <div className="admtext">{String(r.comment_body || "").trim() || "—"}<div className="m">{where(r)}</div></div>],
          ["reason", "Reason", (r) => reason(r).toLowerCase(), (r) => <div className="admtext">{reason(r) || "—"}{r.note && <div className="m">{r.note}</div>}</div>],
          ["date", "Reported", (r) => r.created_at || "", (r) => when(r.created_at)],
          ["author", "Author", (r) => person(r.author_name).toLowerCase(), (r) => <Face name={person(r.author_name)} avatar={r.author_avatar} extra={Number(r.warnings || 0) ? ` · ${r.warnings} warning${Number(r.warnings) === 1 ? "" : "s"}` : ""} />],
          ["reporter", "Reporter", (r) => person(r.reporter_name, r.reporter_email).toLowerCase(), (r) => <Face name={person(r.reporter_name, r.reporter_email)} avatar={r.reporter_avatar} />],
          ["status", "Status", (r) => REPORT_STATUS[r.status] || "", (r) => <Step status={REPORT_STATUS[r.status] ? r.status : "reported"} labels={{ ...REPORT_STATUS, rejected: "Reject the report", upheld: "Uphold and remove the comment" }} next={REPORT_NEXT} confirmWord={{ upheld: "Remove comment" }} onSave={save(r)} />],
        ]} />
      )}
    </>
  );
}

// 🎟️ Beta requests from the website form. Choose Approve or Decline on any rows, then Apply: nothing changes (and
// no email goes) until Apply. Approving lets that email create an account and sends the welcome email.
// The NDA column (nda.admin_cell): whether an approved tester has signed the current version.
// A quiet tester (8 Dec 2026): approved, but no sign-in 3 days after the welcome, or no visit for 10 days.
const daysAgo = (t) => (t ? (Date.now() - new Date(t).getTime()) / 864e5 : null);
function betaQuiet(r) {
  if (!r || r.status !== "approved") return false;
  if (r.last_seen_at) return daysAgo(r.last_seen_at) >= 10;
  return r.welcomed_at ? daysAgo(r.welcomed_at) >= 3 : false;
}
function betaQuietWhy(r, when) {
  if (r.last_seen_at) return `First seen ${when(r.first_seen_at)}, last seen ${when(r.last_seen_at)}, on ${r.active_days || 0} days.`;
  return r.welcomed_at ? `Welcomed ${when(r.welcomed_at)}; not signed in yet. A reminder email goes on day 3.` : "Not welcomed yet.";
}

function ndaCell(r, nda) {
  if (!nda || !nda.version) return ["—", "No NDA is set up yet.", ""];
  if (r.account_admin) return ["Admin", "Admins don't sign the NDA.", ""];
  if (r.status !== "approved") return ["—", "Asked to sign after approval.", ""];
  const from = String(nda.applies_from || "").slice(0, 10);
  if ((nda.exempt || []).includes(String(r.email || "").trim().toLowerCase()) || (from && r.created_at && String(r.created_at).slice(0, 10) < from))
    return ["Not asked", `Not asked: on the exempt list, or joined before ${from} when version ${nda.version} began to apply.`, ""];
  if (r.nda_version === nda.version && r.nda_signed_at) return [`Signed ${String(r.nda_signed_at).slice(0, 10)}`, `Signed version ${nda.version}.`, "good"];
  if (r.nda_version) return ["Older version", `Signed version ${r.nda_version}; asked to sign ${nda.version} at next sign-in.`, "warn"];
  if (!r.has_account) return ["No account yet", "Approved; signs when they first sign in.", "warn"];
  return ["Waiting", "Has an account but has not signed yet; asked at every sign-in.", "warn"];
}

async function ndaCopy(id) {
  const { data, error } = await supabase.rpc("admin_nda_copy", { p_id: Number(id) });
  if (error || !data || !data.pdf) return false;
  const bytes = Uint8Array.from(atob(data.pdf), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  const a = document.createElement("a"); a.href = url; a.download = `NDA-signed-${data.email || "tester"}-v${data.nda_version}.pdf`;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000);
  return true;
}

function Beta({ when, nda }) {
  const [list, load] = useRows("admin_beta_requests");
  const [open, setOpen] = useState(null);
  const [asking, setAsking] = useState(false);
  const [email, setEmail] = useState("");
  const [q, setQ] = useState("");
  const [decided, setDecided] = useState(false);
  const [quiet, setQuiet] = useState(false);
  const [picks, setPicks] = useState({});
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { supabase.rpc("admin_signup_open").then(({ data }) => setOpen(data === true || data === "true")).catch(() => setOpen(false)); }, []);
  if (!list) return <Loading list={list} missing="Beta access is not ready yet. Run the latest supabase_rls.sql in the Supabase SQL editor." />;
  const setSignup = async (v) => {
    setAsking(false);
    const { error } = await supabase.rpc("set_signup_open", { open_now: v });
    if (error) { setNote(["bad", FAILED]); return; }
    setOpen(v); setNote(["ok", v ? "Sign-up is open to everyone." : "Sign-up is closed: the closed beta is back."]);
  };
  // The welcome, with the person's own link to set a password, goes from the background worker (beta_worker.py).
  const welcome = async (address, name, lead) => `${lead} The welcome email, with their own link to set a password, goes out within about five minutes.`;
  const approveEmail = async () => {
    const clean = email.trim().toLowerCase();
    if (!validEmail(clean)) { setNote(["bad", "Enter a valid email."]); return; }
    setBusy(true);
    const c = await code("add_beta_email", { address: clean });
    if (c !== "ok") { setBusy(false); setNote(["bad", c === "exists" ? "That email is already approved." : why(c)]); return; }
    const text = await welcome(clean, "", `${clean} is approved.`);
    setBusy(false); setEmail(""); setNote([text.includes("not sent") ? "bad" : "ok", text]);
  };
  const apply = async () => {
    setBusy(true);
    const notes = []; let bad = false;
    for (const [id, decision] of Object.entries(picks)) {
      const r = list.find((x) => String(x.id) === id);
      if (!r) continue;
      const c = await code("review_beta_request", { request_id: Number(id), decision });
      if (c !== "ok") { bad = true; notes.push(`${r.email}: ${c === "missing" ? "That request is no longer there." : why(c)}`); continue; }
      if (decision === "approved") { const t = await welcome(r.email, r.name, `${r.email} is approved.`); bad = bad || t.includes("not sent"); notes.push(t); }
      else notes.push(`${r.email} is declined. No email was sent, and they cannot create an account.`);
    }
    setPicks({}); setBusy(false); setNote([bad ? "bad" : "ok", notes.join(" ")]); load();
  };
  const find = q.trim().toLowerCase();
  const shown = list.filter((r) => (quiet ? betaQuiet(r) : decided || r.status === "pending") && (!find || ["name", "email", "phone", "markets", "years_trading", "activity", "tools", "why", "country", "conflict", "heard"].map((k) => r[k] || "").join(" ").toLowerCase().includes(find)));
  const pending = list.filter((r) => r.status === "pending").length;
  const quietCount = list.filter(betaQuiet).length;
  const choose = (r, d) => setPicks((p) => { const n = { ...p }; if (n[r.id] === d || r.status === d) delete n[r.id]; else n[r.id] = d; return n; });
  const count = Object.keys(picks).length;
  const STATUS = { pending: "Pending", approved: "Approved", declined: "Declined" };
  return (
    <>
      <p className="sub">{pending} pending. Requests arrive from the website form. Approve lets that email create an account and sends a welcome email; Decline (or taking approval back) sends none. People who already have an account keep it either way.</p>
      <div className="admsignup">
        <label className="ptog"><input type="checkbox" checked={!!open} disabled={open === null} onChange={() => setAsking(true)} /> <span>Open sign-up to everyone (public launch)</span></label>
        {asking && (
          <span className="admrow">
            <span className="m">{open ? "Close sign-up and go back to the closed beta?" : "Let anyone create an account?"}</span>
            <button type="button" className="primary sm" onClick={() => setSignup(!open)}>{open ? "Close sign-up" : "Open sign-up"}</button>
            <button type="button" className="ghost sm" onClick={() => setAsking(false)}>Cancel</button>
          </span>
        )}
      </div>
      <div className="admtools">
        <label className="admfind"><Icon n="user-plus" size={15} /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} onKeyDown={(e) => e.key === "Enter" && approveEmail()} placeholder="Approve an email directly: name@example.com" aria-label="Email to approve" /></label>
        <button type="button" className="primary" disabled={busy || !email.trim()} onClick={approveEmail}>Approve email</button>
      </div>
      {nda && nda.version && (
        <div className="admsignup">
          <span className="m">{nda.enforce ? `NDA version ${nda.version}: ${list.filter((r) => r.nda_version === nda.version && r.nda_signed_at).length} signed. Testers sign at their first sign-in after approval; a signed copy is emailed to them and to admins.` : `NDA version ${nda.version} is set up but switched off: testers are not asked to sign yet.`}</span>
          <a className="ghost bordered btnlink" href="#ndapreview" title="See and try the signing page testers get. Nothing is recorded."><Icon n="eye" size={15} /> Preview the NDA page</a>
        </div>
      )}
      <Find value={q} set={setQ} place="Search names, emails, tools or reasons"><label className="ptog"><input type="checkbox" checked={decided} onChange={(e) => setDecided(e.target.checked)} /> <span>Show decided</span></label><label className="ptog" title="Approved testers who never signed in within 3 days of their welcome, or haven't been back for 10 days or more"><input type="checkbox" checked={quiet} onChange={(e) => setQuiet(e.target.checked)} /> <span>Quiet testers ({quietCount})</span></label></Find>
      <Note note={note} />
      {count > 0 && <div className="admapply"><button type="button" className="primary" disabled={busy} onClick={apply}>{busy ? "Applying…" : `Apply ${count} decision${count === 1 ? "" : "s"}`}</button><button type="button" className="ghost" onClick={() => setPicks({})}>Clear</button></div>}
      {!shown.length ? <p className="sub">{quiet ? "No quiet testers: everyone approved has been in recently." : decided || find ? "No request matches that search." : "Nothing pending."}</p> : (
        <SortTable list={shown} first="date" lead="Decide" cols={[
          ["date", "Applied", (r) => r.created_at || "", (r) => when(r.created_at)],
          ["name", "Name", (r) => r.name || ""],
          ["email", "Email", (r) => r.email || ""],
          ["phone", "Phone", (r) => r.phone || ""],
          ["country", "Country", (r) => r.country || ""],
          ["markets", "Markets", (r) => r.markets || ""],
          ["years", "Years", (r) => r.years_trading || ""],
          ["active", "Active", (r) => r.activity || ""],
          ["tools", "Tools", (r) => r.tools || "", (r) => <div className="admtext">{r.tools || "—"}</div>],
          ["heard", "Heard via", (r) => r.heard || "", (r) => r.heard || <span className="m">—</span>],
          ["why", "Why", (r) => r.why || "", (r) => <div className="admtext wide">{r.why || "—"}</div>],
          // ⚠️ The form's competing-products answer (1 Dec 2026): "Yes" is flagged here for you to decide; it doesn't rule anyone out.
          ["conflict", "Competing work", (r) => r.conflict || "", (r) => !r.conflict ? <span className="m" title="Applied before the form asked">—</span>
            : String(r.conflict).startsWith("Yes") ? <span className="admstat warn" title="Works for, advises or owns part of a company making competing products. Read before approving.">⚠️ {r.conflict}</span>
            : <span className="admstat good">No</span>],
          ["nda", "NDA", (r) => ndaCell(r, nda)[0], (r) => { const [t, tip, tone] = ndaCell(r, nda); return (
            <span className={"admstat " + tone} title={tip}>{t}{r.nda_id ? <button type="button" className="ghost icon sm" onClick={async () => { if (!(await ndaCopy(r.nda_id))) setNote(["bad", "The signed copy could not be read."]); }} title="Download the signed copy" aria-label="Download the signed copy"><Icon n="download" size={15} /></button> : null}</span>); }],
          ["status", "Status", (r) => r.status || "", (r) => <span className={"admstat " + r.status}>{STATUS[r.status] || r.status}{r.has_account ? <span className="m"> · has an account</span> : null}</span>],
          // Activity after approval (8 Dec 2026): who is using it, and who has gone quiet and might need a personal note.
          ["seen", "Last seen", (r) => r.last_seen_at || "", (r) => r.status !== "approved" ? <span className="m">—</span>
            : <span className={"admstat " + (betaQuiet(r) ? "warn" : r.last_seen_at ? "good" : "")} title={betaQuietWhy(r, when)}>{r.last_seen_at ? when(r.last_seen_at) : "Not yet"}{betaQuiet(r) ? " · quiet" : ""}</span>],
          ["days", "Active days", (r) => Number(r.active_days) || 0, (r) => r.active_days ? String(r.active_days) : <span className="m">—</span>],
          ["invited", "Invited by", (r) => r.invited_by || "", (r) => r.invited_by || <span className="m">—</span>],
        ]} extra={(r) => (
          <span className="admrow nowrap">
            <button type="button" className={"ghost icon" + (picks[r.id] === "approved" ? " on good" : "")} disabled={r.status === "approved"} aria-pressed={picks[r.id] === "approved"} onClick={() => choose(r, "approved")} title="Approve (sends the welcome email when you press Apply)" aria-label="Approve"><Icon n="check" /></button>
            <button type="button" className={"ghost icon" + (picks[r.id] === "declined" ? " on bad" : "")} disabled={r.status === "declined"} aria-pressed={picks[r.id] === "declined"} onClick={() => choose(r, "declined")} title={r.status === "approved" ? "Take approval back (no email) when you press Apply" : "Decline (no email) when you press Apply"} aria-label="Decline"><Icon n="x" /></button>
          </span>
        )} />
      )}
    </>
  );
}

// ⛔ Barred emails: a barred email can't log in or sign up, an open session is closed, and that address is emailed.
function Blacklist({ when }) {
  const [list, load] = useRows("admin_blacklist");
  const [email, setEmail] = useState("");
  const [q, setQ] = useState("");
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState("");
  if (!list) return <Loading list={list} missing="The blacklist is not ready yet. Run the latest supabase_rls.sql in the Supabase SQL editor." />;
  const add = async () => {
    const clean = email.trim().toLowerCase();
    if (!validEmail(clean)) { setNote(["bad", "Enter a valid email."]); return; }
    setBusy(true);
    const c = await code("add_blacklist_email", { address: clean });
    if (c !== "ok") { setBusy(false); setNote(["bad", c === "forbidden" ? "This account cannot change the blacklist." : why(c)]); return; }
    setBusy(false); setEmail(""); load();
    setNote(["ok", `${clean} is barred. The email goes out within about five minutes.`]);
  };
  const remove = async (address) => {
    setRemoving("");
    const c = await code("remove_blacklist_email", { address });
    setNote(c === "ok" ? ["ok", `${address} was removed.`] : ["bad", c === "missing" ? "That email is no longer on the list." : "That could not be removed."]);
    load();
  };
  const find = q.trim().toLowerCase();
  const shown = list.filter((r) => !find || String(r.email || "").toLowerCase().includes(find));
  return (
    <>
      <p className="sub">A barred email cannot log in or sign up. An open session is closed, and that address is emailed. Removing an email lets that person log in again.</p>
      <div className="admtools">
        <label className="admfind"><Icon n="ban" size={15} /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} placeholder="Email to bar: name@example.com" aria-label="Email to bar" /></label>
        <button type="button" className="primary" disabled={busy || !email.trim()} onClick={add}>Add to blacklist</button>
      </div>
      <Find value={q} set={setQ} place="Search the blacklist" />
      <Note note={note} />
      {!shown.length ? <p className="sub">{find ? "No email matches that search." : "Nobody is barred."}</p> : (
        <SortTable list={shown} first="date" rowKey={(r) => r.email} cols={[
          ["email", "Email", (r) => String(r.email || "").toLowerCase(), (r) => r.email],
          ["date", "Barred", (r) => r.created_at || "", (r) => when(r.created_at)],
        ]} extra={(r) => removing === r.email ? (
          <span className="admrow nowrap"><button type="button" className="primary sm" onClick={() => remove(r.email)}>Remove</button><button type="button" className="ghost sm" onClick={() => setRemoving("")}>Cancel</button></span>
        ) : <button type="button" className="ghost icon" onClick={() => setRemoving(r.email)} title="Remove from the blacklist (lets this person log in again)" aria-label="Remove"><Icon n="trash" /></button>} />
      )}
    </>
  );
}

// 🛠️ System: which AI writes the shared news scores and the spoken briefings (for everyone), where each AI key goes,
// and whether the background lookups (earnings dates, the market overview strip) are working. Page timings and the
// push-key maker stay in the classic app: they are about the classic server itself.
const PROVIDERS = [["claude", "Claude (Anthropic)", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "https://console.anthropic.com/settings/keys"],
  ["grok", "Grok (xAI)", "XAI_API_KEY", "XAI_CHAT_MODEL", "https://console.x.ai"],
  ["chatgpt", "ChatGPT (OpenAI)", "OPENAI_API_KEY", "OPENAI_MODEL", "https://platform.openai.com/api-keys"],
  ["gemini", "Gemini (Google)", "GEMINI_API_KEY", "GEMINI_MODEL", "https://aistudio.google.com/apikey"]];
const USES = [["sentiment", "News sentiment scores", "Scores the headlines for every asset and both markets. Shared by everyone, so an admin picks it for the whole app; new scores use it from their next refresh (every 12 hours)."],
  ["news", "Ripples news tagging", "Tags each story two or more outlets carry with its sentiment, assets, topics and event, and writes a two-line summary of the bigger ones. Shared by everyone; runs on the background worker every 10 minutes. Claude uses its light model, Haiku (secret NEWS_AI_MODEL to change it)."],
  ["briefing", "Spoken briefing scripts", "Writes the shared Morning Outlook, and the Passage Plans the background worker writes for the spoken plan when the member hasn't written one yet. Runs on the background worker, which has the Claude, Grok, ChatGPT and Gemini keys."]];
const ago = (s) => (s == null ? "never" : s < 90 ? "just now" : s < 5400 ? `${Math.round(s / 60)} min ago` : s < 129600 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`);

// The daily price health check (price_health.py): the last run, and any price history still with a problem.
function PriceHealth() {
  const [run, setRun] = useState(undefined);
  useEffect(() => {
    supabase.from("price_health_runs").select("at,checked,mended,problems").order("at", { ascending: false }).limit(1)
      .then(({ data, error }) => setRun(error ? null : (data && data[0]) || false)).catch(() => setRun(null));
  }, []);
  return (
    <section className="admsec">
      <h3>Price health</h3>
      {run === undefined ? <p className="sub">Loading…</p> : run === null ? <p className="sub">Not set up yet: run sql/2026-12-21_price_health.sql in the Supabase SQL editor.</p>
        : run === false ? <p className="sub">The first daily check runs after 02:20 UTC (or start "price-health" by hand in GitHub Actions).</p> : (
          <>
            <p className={"note " + (run.problems.length ? "bad" : "good")}>Checked {run.checked} price histories {ago((Date.now() - new Date(run.at)) / 1000)}: {run.mended} fetched again; {run.problems.length ? `${run.problems.length} still with a problem.` : "all healthy."}</p>
            {run.problems.length > 0 && <SortTable list={run.problems} first="asset" desc={false} rowKey={(r) => r.asset_key} cols={[
              ["asset", "Asset", (r) => r.asset_key],
              ["issues", "What is wrong", (r) => r.issues.join("; ")],
            ]} />}
            <p className="sub">Every day: crypto must have every calendar day, stocks every New York trading day (weekends and holidays excluded), over the last 30 days; readings must be dated on the last finished day; prices saved within a day. Problems are fetched again (Binance first for crypto) before anything is listed here; what is left is fixed by the daily admin check and noted under Self-healing fixes.</p>
          </>
        )}
    </section>
  );
}

// 🚦 The freshness watch (freshness.watch, every 15 minutes): each kind of shared data against how old it may be.
function FreshnessWatch() {
  const [v, setV] = useState(undefined);
  useEffect(() => {
    supabase.from("app_settings").select("value").eq("key", "freshness_watch").limit(1)
      .then(({ data }) => setV((data && data[0] && data[0].value) || null)).catch(() => setV(null));
  }, []);
  const probs = (v && v.problems) || [];
  return (
    <section className="admsec">
      <h3>Freshness</h3>
      {v === undefined ? <p className="sub">Loading…</p> : v === null ? <p className="sub">The first check runs within 15 minutes.</p> : (
        <>
          <p className={"note " + (probs.length ? "bad" : "good")}>Checked {ago((Date.now() - new Date(v.at)) / 1000)}: {probs.length ? `${probs.length} stale.` : "everything fresh."}</p>
          {probs.length > 0 && <ul>{probs.map((p) => <li key={p}>{p}</li>)}</ul>}
          <p className="sub">Prices within 15 minutes, news within 30, the markets strip within 75, market sentiment within 13 hours, the Tides after the last US close. Stale data is refreshed straight away; what stays stale is fixed by the daily admin check and noted under Self-healing fixes.</p>
        </>
      )}
    </section>
  );
}

// 🩹 Self-healing fixes (ops/self_heal.json): what the automatic repairs couldn't fix, fixed in the code by the daily
// admin check, one note each, for Angus to look over now and then (no emails).
function Fixes() {
  const list = (FIXES.fixes || []);
  return (
    <section className="admsec">
      <h3>Self-healing fixes</h3>
      <p className="sub">Problems the automatic repairs couldn't fix, found by the daily check and fixed in the code. Nothing here needs you.</p>
      {!list.length ? <p className="sub">None yet.</p> : <SortTable list={list} first="date" desc={true} rowKey={(r) => r.date + r.what} cols={[
        ["date", "Fixed", (r) => r.date],
        ["area", "Area", (r) => r.area],
        ["what", "What was wrong", (r) => r.what],
        ["cause", "Why", (r) => r.cause],
        ["fix", "Fix", (r) => r.fix],
      ]} />}
    </section>
  );
}

function System() {
  const slide = useFold();
  const [ai, setAi] = useState(null);
  const [st, setSt] = useState(undefined);
  const [note, setNote] = useState(null);
  useEffect(() => {
    supabase.from("app_settings").select("value").eq("key", "ai").limit(1).then(({ data }) => setAi((data && data[0] && data[0].value) || {})).catch(() => setAi({}));
    call("/admin/status", { timeout: 60000 }).then((r) => setSt(r.ok ? r : null)).catch(() => setSt(null));
  }, []);
  const pick = async (use, p) => {
    const { error } = await supabase.rpc("app_setting_set", { p_key: "ai", p_patch: { [use]: p } });
    if (error) { setNote(["bad", /not allowed/.test(error.message || "") ? "Only an admin can change this." : "Could not save it. Run sql/2026-11-25_app_settings.sql in the Supabase SQL editor if it hasn't been run."]); return; }
    setAi({ ...ai, [use]: p });
    const name = (PROVIDERS.find((x) => x[0] === p) || [, p])[1];
    setNote(["ok", use === "sentiment" ? `News sentiment will be scored by ${name} from its next refresh.` : use === "news" ? `Ripples' stories will be tagged by ${name} from the next round (within 10 minutes).` : `Morning briefings will be written by ${name} from the next one.`]);
  };
  const e = st && st.earnings, o = st && st.overview;
  return (
    <>
      <section className="admsec">
        <h3>AI, for everyone</h3>
        {ai === null ? <p className="sub">Loading…</p> : USES.map(([use, label, tip]) => (
          <label key={use} className="admai" title={tip}>
            <span><b>{label}</b><span className="m">{tip}</span></span>
            <select value={ai[use] || (use === "news" ? "claude" : "grok")} onChange={(ev) => pick(use, ev.target.value)} aria-label={label}>
              {PROVIDERS.map(([k, n]) => <option key={k} value={k}>{n}</option>)}
            </select>
          </label>
        ))}
        <Note note={note} />
        <p className="sub">Each AI needs its key where it runs: in Render (Environment) for the app and data service, and in GitHub (Settings › Secrets and variables › Actions) for the background worker. Add keys there yourself; never paste a key into a chat or a file.</p>
        <div className="admscroll" onScroll={slide}><table className="t adm pin1" style={{ minWidth: 640 }}>
          <thead><tr><th>AI</th><th>Secret name</th><th>Model (secret to change it)</th><th>Get a key</th></tr></thead>
          <tbody>{PROVIDERS.map(([k, n, env, menv, at]) => <tr key={k}><td>{n}</td><td><code>{env}</code></td><td><code>{menv}</code></td><td><a href={at} target="_blank" rel="noopener noreferrer">{at.replace("https://", "")} <Icon n="external-link" size={13} /></a></td></tr>)}</tbody>
        </table></div>
      </section>
      <PriceHealth />
      <FreshnessWatch />
      <Fixes />
      <section className="admsec">
        <h3>Market overview strip</h3>
        {st === undefined ? <p className="sub">Loading…</p> : !o ? <p className="sub">The status could not be read just now.</p> : (
          <>
            <p className={"note " + (o.ago != null && o.ago < o.stale ? "good" : "bad")}>{o.readings ? `${o.readings} readings, saved by the background worker ${ago(o.ago)}.` : "Nothing saved yet."} The worker refreshes it about every {Math.round(o.refresh / 60)} minutes{o.ago != null && o.ago >= o.stale ? "; it looks stale, so check the worker's runs in GitHub Actions." : "."}</p>
            {o.errors.map((x, i) => <p key={i} className="m">{x}</p>)}
          </>
        )}
      </section>
      <section className="admsec">
        <h3>Earnings dates</h3>
        {st === undefined ? <p className="sub">Loading…</p> : !e ? <p className="sub">The saved earnings dates could not be read.</p> : !e.stocks ? <p className="sub">No stocks have been saved yet.</p> : (
          <>
            <p className="sub">{e.stocks} stocks: {e.with_date} with a date, {e.none_known} with none known, {e.never_checked} never checked. Last check: {ago(e.newest_check_ago)}. Oldest check: {ago(e.oldest_check_ago)}. A lookup runs about every 12 hours.</p>
            {e.with_date === 0 && e.stocks >= 3 && <p className="note bad">No stock has a date. The lookups may be failing, so check the Finnhub key and the worker's log.</p>}
            <SortTable list={e.lines} first="state" desc={false} rowKey={(r) => r.ticker} cols={[
              ["ticker", "Stock", (r) => r.ticker],
              ["next", "Next report", (r) => r.next_earnings || ""],
              ["state", "State", (r) => ({ "never checked": "0", "no date known": "1" })[r.state] || `2${r.state}`, (r) => r.state],
              ["checked", "Checked", (r) => r.checked_ago, (r) => ago(r.checked_ago), true],
            ]} />
          </>
        )}
      </section>
    </>
  );
}

// 🎵 TikTok: post the daily video to MarketNavi's own TikTok account (29 Nov 2026; tiktok_post.py on the data service).
// Built to TikTok's content sharing guidelines for Direct Post: TikTok's own sign-in page, the creator's nickname shown,
// the audience chosen by the admin from TikTok's own options (none picked for them), comment / duet / stitch off until
// ticked (and greyed where the account switched them off), the content disclosure, the declaration above Post, a
// preview, and the post's progress afterwards. Nothing is posted until Post is pressed.
const TT_AUDIENCE = { PUBLIC_TO_EVERYONE: "Everyone", MUTUAL_FOLLOW_FRIENDS: "Friends (followers you follow back)", FOLLOWER_OF_CREATOR: "Followers", SELF_ONLY: "Only me" };
const TT_STATUS = { PROCESSING_UPLOAD: "Uploading to TikTok…", PROCESSING_DOWNLOAD: "TikTok is fetching the video…", SEND_TO_USER_INBOX: "Sent to the TikTok inbox.",
  PUBLISH_COMPLETE: "Posted. It can take a few minutes to appear on the profile.", FAILED: "TikTok could not post it." };
const ttMsg = (e) => (e && e.detail) || "Something went wrong. Please try again.";

function TikTok() {
  const [st, setSt] = useState(undefined);
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState(false);
  const [f, setF] = useState({ title: "", privacy_level: "", allow_comment: false, allow_duet: false, allow_stitch: false, disclose: false, brand_organic: false, brand_content: false, aigc: true });
  const [pub, setPub] = useState(null);           // { id, status, fail_reason }
  const load = () => call("/tiktok/account", { timeout: 60000 }).then((r) => { setSt(r); if (r.video) setF((x) => ({ ...x, title: x.title || r.video.caption })); }).catch((e) => { setSt(null); setNote(["bad", ttMsg(e)]); });
  useEffect(() => {
    // Back from TikTok's sign-in page (tiktok-callback.html): check the state we sent, then hand the code to the service.
    let cb = null;
    try { cb = JSON.parse(sessionStorage.getItem("mn_tiktok_cb") || "null"); sessionStorage.removeItem("mn_tiktok_cb"); } catch (e) { /* none */ }
    let sent = ""; try { sent = sessionStorage.getItem("mn_tiktok_state") || ""; sessionStorage.removeItem("mn_tiktok_state"); } catch (e) { /* none */ }
    if (cb && cb.error) { setNote(["bad", `TikTok didn't connect: ${cb.error_description || cb.error}`]); load(); return; }
    if (cb && cb.code) {
      if (!sent || cb.state !== sent) { setNote(["bad", "That sign-in didn't come from this page. Press Connect TikTok again."]); load(); return; }
      setNote(["ok", "Connecting…"]);
      call("/tiktok/connect", { method: "POST", body: { code: cb.code } }).then(() => { setNote(["ok", "TikTok connected."]); load(); }).catch((e) => { setNote(["bad", ttMsg(e)]); load(); });
      return;
    }
    load();
  }, []);
  useEffect(() => {
    if (!pub || !pub.id || ["PUBLISH_COMPLETE", "FAILED", "SEND_TO_USER_INBOX"].includes(pub.status)) return;
    const t = setTimeout(() => call(`/tiktok/status?publish_id=${encodeURIComponent(pub.id)}`).then((r) => setPub({ id: pub.id, ...r })).catch(() => setPub({ ...pub })), 5000);
    return () => clearTimeout(t);
  }, [pub]);
  const connect = async () => {
    const a = new Uint8Array(24); crypto.getRandomValues(a);
    const state = Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
    try { sessionStorage.setItem("mn_tiktok_state", state); } catch (e) { setNote(["bad", "This browser window can't keep the sign-in check (private window?)."]); return; }
    try { const r = await call(`/tiktok/start?state=${state}`); window.location.href = r.url; } catch (e) { setNote(["bad", ttMsg(e)]); }
  };
  const disconnect = async () => {
    if (!window.confirm("Disconnect MarketNavi from this TikTok account? You can connect it again any time.")) return;
    try { await call("/tiktok/disconnect", { method: "POST" }); setNote(["ok", "Disconnected."]); load(); } catch (e) { setNote(["bad", ttMsg(e)]); }
  };
  if (st === undefined) return <p className="sub">Loading…</p>;
  if (st === null) return <><Note note={note} /><p className="sub">The TikTok page could not load just now.</p></>;
  const c = st.creator, v = st.video;
  const set = (k, val) => setF((x) => ({ ...x, [k]: val }));
  const tooLong = !!(c && v && c.max_seconds && v.seconds > c.max_seconds);
  const discloseMissing = f.disclose && !f.brand_organic && !f.brand_content;
  const ready = c && v && f.privacy_level && !discloseMissing && !tooLong && !busy;
  const post = async () => {
    setBusy(true); setNote(null); setPub(null);
    try {
      const r = await call("/tiktok/post", { method: "POST", timeout: 300000, body: { day: v.day, title: f.title, privacy_level: f.privacy_level,
        allow_comment: f.allow_comment, allow_duet: f.allow_duet, allow_stitch: f.allow_stitch,
        brand_organic: f.disclose && f.brand_organic, brand_content: f.disclose && f.brand_content, aigc: f.aigc } });
      setPub({ id: r.publish_id, status: "PROCESSING_UPLOAD" });
    } catch (e) { setNote(["bad", ttMsg(e)]); }
    setBusy(false);
  };
  return (
    <>
      <Note note={note} />
      {!st.configured && <section className="admsec"><p>TikTok isn't set up yet. In Render (the data service › Environment), add <b>TIKTOK_CLIENT_KEY</b> and <b>TIKTOK_CLIENT_SECRET</b> from the TikTok developer portal (the Sandbox ones while testing). Add them yourself; never paste a key into a chat or a file.</p>
        <p className="sub">In the TikTok portal, the redirect address is https://app.marketnavi.ai/tiktok-callback.html</p></section>}
      {st.configured && !st.connected && (
        <section className="admsec">
          <h3>Connect the MarketNavi TikTok account</h3>
          <p className="sub">You sign in on TikTok's own page. MarketNavi asks only to see the account's name and picture, and to post videos you choose to post.</p>
          <button type="button" className="primary" onClick={connect}><Icon n="link" size={16} /> Connect TikTok</button>
        </section>
      )}
      {st.connected && (
        <section className="admsec ttacct">
          {st.account && st.account.avatar_url ? <img src={st.account.avatar_url} alt="" width="40" height="40" /> : <Tile n="clapperboard" size={20} />}
          <span><b>{(st.account && st.account.display_name) || "Connected"}</b><span className="m">Connected to MarketNavi</span></span>
          <button type="button" className="ghost" onClick={disconnect}><Icon n="unlink" size={16} /> Disconnect</button>
        </section>
      )}
      {st.connected && st.creator_error && <p className="sub bad">{st.creator_error}</p>}
      {st.connected && c && (
        <section className="admsec ttpost">
          <h3>Post the daily video</h3>
          {!v ? <p className="sub">No daily video yet.</p> : (
            <div className="ttgrid">
              <video className="ttprev" src={v.url} poster={v.poster} controls playsInline preload="metadata" />
              <div className="ttform">
                <div className="ttwho">{c.avatar_url && <img src={c.avatar_url} alt="" width="32" height="32" />}<span>Posting to <b>{c.nickname || c.username}</b>{c.username ? ` (@${c.username})` : ""}</span></div>
                <p className="sub" style={{ margin: 0 }}>Video of {v.day} · {Math.floor(v.seconds / 60)}:{String(v.seconds % 60).padStart(2, "0")}{tooLong ? ` · longer than this account may post (${c.max_seconds} s)` : ""}</p>
                <label>Caption <span className="m">({f.title.length}/2200)</span>
                  <textarea rows={4} maxLength={2200} value={f.title} onChange={(e) => set("title", e.target.value)} /></label>
                <label>Who can see this video
                  <select value={f.privacy_level} onChange={(e) => set("privacy_level", e.target.value)}>
                    <option value="" disabled>Choose…</option>
                    {c.privacy_options.map((p) => <option key={p} value={p} disabled={p === "SELF_ONLY" && f.disclose && f.brand_content}>{TT_AUDIENCE[p] || p}{p === "SELF_ONLY" && f.disclose && f.brand_content ? " (not for branded content)" : ""}</option>)}
                  </select></label>
                <fieldset className="ttchecks"><legend>Allow people to</legend>
                  {[["allow_comment", "Comment", c.comment_disabled], ["allow_duet", "Duet", c.duet_disabled], ["allow_stitch", "Stitch", c.stitch_disabled]].map(([k, l, off]) => (
                    <label key={k} className={off ? "off" : ""} title={off ? "Switched off in this account's TikTok settings" : ""}><input type="checkbox" disabled={off} checked={!off && f[k]} onChange={(e) => set(k, e.target.checked)} /> {l}</label>
                  ))}
                </fieldset>
                <label className="ttswitch"><input type="checkbox" checked={f.disclose} onChange={(e) => set("disclose", e.target.checked)} /> <b>Disclose video content</b> <span className="m">Turn on if this video promotes yourself, a third party, or both.</span></label>
                {f.disclose && (
                  <div className="ttdisclose">
                    <label><input type="checkbox" checked={f.brand_organic} onChange={(e) => set("brand_organic", e.target.checked)} /> <b>Your brand</b> <span className="m">You are promoting yourself or your own business. The video will be labelled "Promotional content".</span></label>
                    <label><input type="checkbox" checked={f.brand_content} onChange={(e) => { set("brand_content", e.target.checked); if (e.target.checked && f.privacy_level === "SELF_ONLY") set("privacy_level", ""); }} /> <b>Branded content</b> <span className="m">You are promoting another brand or a third party. The video will be labelled "Paid partnership".</span></label>
                    {discloseMissing && <p className="sub bad" style={{ margin: 0 }}>You need to say whether the video promotes yourself, a third party, or both.</p>}
                  </div>
                )}
                <label className="ttswitch"><input type="checkbox" checked={f.aigc} onChange={(e) => set("aigc", e.target.checked)} /> <b>AI-generated content</b> <span className="m">The presenters are animated; TikTok labels the video as AI-generated.</span></label>
                <p className="sub ttdecl">By posting, you agree to TikTok's <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noreferrer">Music Usage Confirmation</a>
                  {f.disclose && f.brand_content && <> and <a href="https://www.tiktok.com/legal/page/global/bc-policy/en" target="_blank" rel="noreferrer">Branded Content Policy</a></>}.</p>
                <div className="bar">
                  <button type="button" className="primary" disabled={!ready} onClick={post}><Icon n="send" size={16} /> {busy ? "Posting…" : "Post"}</button>
                  {!f.privacy_level && <span className="m">Choose who can see the video first.</span>}
                </div>
                {pub && <div className={"note plain " + (pub.status === "FAILED" ? "bad" : "")} role="status">{TT_STATUS[pub.status] || "Working…"}{pub.fail_reason ? ` (${pub.fail_reason})` : ""}</div>}
              </div>
            </div>
          )}
        </section>
      )}
    </>
  );
}

// ⚓ The crew (crew_posts.py, 8 Dec 2026): the posts the crew wrote for Comments and Chat. "Check first" keeps new
// ones waiting here for Publish or Remove; "Automatic" sends them out as they are written. Removing a published one
// hides it from the list only: delete it in the chat or comments too if needed.
const CREW_NAMES = { cap: "The Captain", mate: "The First Mate", nav: "The Navigator", deck: "The Deckhand", admiral: "The Admiral", cook: "The Ship's Cook", cat: "The Ship's Cat", rat: "The Ship's Rat" };
// 🎲 Who presents the videos (23 Dec 2026, Angus: "video views are higher for the girls"): each crew member's chance of
// presenting a day's video, saved as app_settings "crew_chances" {weights: {key: %}} and read by daily_video.py (and the
// weekly Shore Leave). Moving one slider rescales the others so the total stays 100%. The defaults mirror
// daily_video.CHANCES: keep the two in step.
const DEFAULT_CHANCES = { cap: 34, mate: 20, nav: 12, deck: 12, cook: 8, cat: 6, rat: 5, admiral: 3 };
const CHANCE_ORDER = ["cap", "mate", "nav", "deck", "cook", "admiral", "cat", "rat"];
const CHANCE_HUES = { cap: "#2dd4bf", mate: "#f472b6", nav: "#a78bfa", deck: "#60a5fa", cook: "#f59e0b", admiral: "#94a3b8", cat: "#475569", rat: "#a16207" };
// `base` is the shares as they were when this slider was picked up: rescaling always from those (never from the last
// step) means dragging up and back returns everyone to where they were (QA: rounding drift moved shares to the Mate).
export function rescale(base, k, v) {
  const val = Math.max(0, Math.min(100, Math.round(v)));
  const others = CHANCE_ORDER.filter((x) => x !== k);
  const left = 100 - val, was = others.reduce((a, x) => a + (base[x] || 0), 0);
  const raw = others.map((x) => [x, was > 0 ? ((base[x] || 0) * left) / was : left / others.length]);
  const out = { [k]: val };
  raw.forEach(([x, r]) => { out[x] = Math.floor(r); });
  let short = 100 - Object.values(out).reduce((a, b) => a + b, 0);         // the rounding: largest remainder first,
  raw.slice().sort((a, b) => (b[1] % 1) - (a[1] % 1) || (base[b[0]] || 0) - (base[a[0]] || 0))   // ties to the larger share
    .forEach(([x]) => { if (short > 0) { out[x] += 1; short -= 1; } });
  return out;
}
const perMonth = (p) => { const n = (p / 100) * 30; return n === 0 ? "never" : n < 1 ? "under 1 a month" : `≈ ${Math.round(n)} a month`; };
export function CrewChances() {
  const [w, setW] = useState(null), [saved, setSaved] = useState(null), [note, setNote] = useState("");
  const base = useRef(null);                                   // the shares when the current slider was picked up
  useEffect(() => {
    if (!supabase) { setW(DEFAULT_CHANCES); setSaved(DEFAULT_CHANCES); return; }     // the design preview
    supabase.from("app_settings").select("value").eq("key", "crew_chances").limit(1)
      .then(({ data }) => { const v = data && data[0] && data[0].value && data[0].value.weights;
        const got = v && Object.values(v).reduce((a, b) => a + (Number(b) || 0), 0) > 0 ? { ...DEFAULT_CHANCES, ...Object.fromEntries(CHANCE_ORDER.map((k) => [k, 0])), ...v } : DEFAULT_CHANCES;
        setW(got); setSaved(got); })
      .catch(() => { setW(DEFAULT_CHANCES); setSaved(DEFAULT_CHANCES); });
  }, []);
  if (!w) return <section className="admsec"><h3>Who presents the videos</h3><p className="m">Loading…</p></section>;
  const total = CHANCE_ORDER.reduce((a, k) => a + (w[k] || 0), 0);
  const changed = CHANCE_ORDER.some((k) => (w[k] || 0) !== (saved[k] || 0));
  const isDefault = CHANCE_ORDER.every((k) => (w[k] || 0) === DEFAULT_CHANCES[k]);
  const save = async () => {
    if (total !== 100) { setNote("✕ The chances must add up to 100%."); return; }
    const { error } = await supabase.rpc("app_setting_set", { p_key: "crew_chances", p_patch: { weights: w } });
    if (error) { setNote("That couldn't be saved. Only an admin can change it."); return; }
    setSaved(w); setNote("Saved: the next video's presenter is drawn with these chances.");
  };
  return (
    <section className="admsec crewch">
      <h3>Who presents the videos</h3>
      <p className="m">Each daily video's presenter is a draw with these chances, and the weekly Shore Leave will use the same ones once it's running. Moving one rescales the others so they always add up to 100%. Special days keep their own rules: the Admiral is likelier on inflation and jobs-report days, and the guests have their days. A crew member whose clips aren't made yet is skipped, and the Captain stands in if nobody chosen has clips.</p>
      <div className="crewbar" aria-hidden="true">
        {CHANCE_ORDER.filter((k) => w[k] > 0).map((k) => (
          <span key={k} style={{ width: `${w[k]}%`, background: CHANCE_HUES[k] }} title={`${CREW_NAMES[k]} ${w[k]}%`}>
            {w[k] >= 7 && <img src={`${import.meta.env.BASE_URL}crew/${k}.jpg`} alt="" />}
          </span>))}
      </div>
      {CHANCE_ORDER.map((k) => (
        <div key={k} className="crewrow">
          <img src={`${import.meta.env.BASE_URL}crew/${k}.jpg`} alt="" width="40" height="40" />
          <label htmlFor={`ch-${k}`}>{CREW_NAMES[k]}</label>
          <input id={`ch-${k}`} type="range" min="0" max="100" step="1" value={w[k] || 0}
            title={`${CREW_NAMES[k]}'s chance of presenting a video. The others rescale to keep the total at 100%.`}
            style={{ "--c": CHANCE_HUES[k], "--p": `${w[k] || 0}%` }}
            onPointerDown={() => { base.current = { key: k, w }; }} onFocus={() => { base.current = { key: k, w }; }}
            onBlur={() => { base.current = null; }}
            onChange={(e) => { const b = base.current && base.current.key === k ? base.current.w : w;
              if (!base.current || base.current.key !== k) base.current = { key: k, w };
              setW(rescale(b, k, Number(e.target.value))); setNote(""); }} />
          <b className="pct">{w[k] || 0}%</b>
          <span className="m per">{perMonth(w[k] || 0)}</span>
        </div>))}
      <div className="row" style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginTop: 8 }}>
        <button type="button" className="primary" disabled={!changed} onClick={save} title="Save these chances: the next video's presenter is drawn with them.">Save</button>
        <button type="button" className="ghost bordered" disabled={!changed} onClick={() => { setW(saved); setNote(""); }} title="Go back to the saved chances.">Undo</button>
        <button type="button" className="ghost" disabled={isDefault} onClick={() => { setW(DEFAULT_CHANCES); setNote(""); }} title="Set the chances back to the original ones (save to keep them).">Back to the defaults</button>
        <span className="m">Total {total}%</span>
      </div>
      {note && <p className={`m${note.startsWith("✕") ? " bad" : ""}`} role="status">{note}</p>}
    </section>
  );
}

function Crew({ when }) {
  const [rows, setRows] = useState(null);
  const [modeOn, setModeOn] = useState("check");
  const [note, setNote] = useState("");
  const load = () => supabase.from("crew_posts").select("*").order("created_at", { ascending: false }).limit(60)
    .then(({ data, error }) => { setRows(error ? { error: true } : data || []); refresh(); });
  useEffect(() => {
    load();
    supabase.from("app_settings").select("value").eq("key", "crew_mode").limit(1)
      .then(({ data }) => { const v = data && data[0] && data[0].value; setModeOn(v === "auto" || (v && v.mode === "auto") ? "auto" : "check"); });
  }, []);
  const setMode = async (m) => {
    const { error } = await supabase.rpc("app_setting_set", { p_key: "crew_mode", p_patch: { mode: m } });
    if (!error) setModeOn(m);
    setNote(error ? "That could not be saved." : m === "auto" ? "Automatic: new crew posts go out as they are written." : "Check first: new crew posts wait here.");
  };
  const decide = async (r, status) => {
    const { error } = await supabase.from("crew_posts").update({ status }).eq("id", r.id);
    setNote(error ? "That could not be saved." : status === "published" ? "Published: it goes out within 5 minutes." : "Removed.");
    load();
  };
  const pending = (rows || []).filter && (rows || []).filter((r) => r.status === "pending");
  if (rows === null) return <p className="m">Loading…</p>;
  if (rows.error) return <p className="m">The crew isn't set up yet. Run sql/2027-01-14_crew_posts.sql in the Supabase SQL editor.</p>;
  return (
    <>
      <CrewChances />
      <p className="m">The crew write a few posts a day (06:00, 09:00, 12:00, 15:00, 18:00 and 21:00 Bangkok) from the app's readings: the Morning Outlook, Ripples' busiest stories, the market sentiment and any breaking news. The Captain announces breaking news straight away.</p>
      <div className="row" style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        <b>New posts:</b>
        <button type="button" className={modeOn === "check" ? "primary" : "ghost"} aria-pressed={modeOn === "check"} onClick={() => setMode("check")}>Check first</button>
        <button type="button" className={modeOn === "auto" ? "primary" : "ghost"} aria-pressed={modeOn === "auto"} onClick={() => setMode("auto")}>Automatic</button>
        {pending.length > 1 && <button type="button" className="ghost" onClick={async () => { for (const r of pending) await supabase.from("crew_posts").update({ status: "published" }).eq("id", r.id); setNote("All published: they go out within 5 minutes."); load(); }}>Publish all {pending.length}</button>}
      </div>
      {note && <p className="m" role="status">{note}</p>}
      {!rows.length && <p className="m">No crew posts yet. The first are written at the next slot.</p>}
      {rows.map((r) => (
        <section key={r.id} className="admsec" style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
          <img src={`${import.meta.env.BASE_URL}crew/${r.crew}.jpg`} alt="" width="44" height="44" style={{ borderRadius: 999, flex: "none" }} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <p className="m">{CREW_NAMES[r.crew] || r.crew} · {r.kind === "comment" ? `comment on ${r.asset_key}` : r.kind === "reply" ? "reply to the crew" : "chat"} · {when(r.created_at)} · <b>{r.status === "published" ? (r.target_id ? "out" : "going out") : r.status}</b></p>
            <p style={{ margin: "4px 0" }}>{r.body}</p>
            {r.why && <p className="m">From: {r.why}</p>}
            {r.status === "pending" && <div className="row" style={{ display: "flex", gap: 8 }}>
              <button type="button" className="primary" onClick={() => decide(r, "published")}>Publish</button>
              <button type="button" className="ghost" onClick={() => decide(r, "removed")}>Remove</button>
            </div>}
          </div>
        </section>
      ))}
    </>
  );
}

// 📢 Breaking-news bulletins (breaking_news.py): written by the worker when a massive story broke. Since 8 Dec 2026 they
// publish themselves once their special video (special_video.py) is made, or after an hour without it: the app, an alert
// for every member, the social channels and an email to the owner. A draft can still be published early or skipped
// here, and a published one withdrawn (it leaves the app; posts already on the channels stay up).
const VIDEO_WORDS = { making: "The video is being made (about 15 minutes).", ready: "", failed: "The video couldn't be made; publishing posts the bulletin on its own.",
  remake: "A new video is being made with your words (it starts within 5 minutes)." };
function specialUrl(id, kind) {
  return supabase.storage.from("briefings").getPublicUrl(`video/special-${id}_${kind}`).data.publicUrl;
}
// 🎬 Today's daily video (backend audit, 2 Dec 2026): it posts to the social channels at 08:00 Bangkok unless held
// here; the owner gets an email when it's ready (daily_video.ready_to_post). Hold writes app_settings "video_hold".
function TodayVideo() {
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Bangkok" }).format(new Date());
  const url = (f) => supabase.storage.from("briefings").getPublicUrl(`video/${f}`).data.publicUrl;
  const [meta, setMeta] = useState(undefined);
  const [posted, setPosted] = useState(false);
  const [held, setHeld] = useState(false);
  const [note, setNote] = useState("");
  useEffect(() => {
    fetch(`${url("videos.json")}?x=${Date.now()}`).then((r) => (r.ok ? r.json() : {})).then((m) => setMeta(m[day] || null)).catch(() => setMeta(null));
    fetch(`${url(`${day}.posted`)}?x=${Date.now()}`, { method: "HEAD" }).then((r) => setPosted(r.ok)).catch(() => {});
    supabase.from("app_settings").select("value").eq("key", "video_hold").limit(1)
      .then(({ data }) => setHeld(!!(data && data[0] && data[0].value && data[0].value[day]))).catch(() => {});
  }, [day]);
  const hold = async (on) => {
    const { error } = await supabase.rpc("app_setting_set", { p_key: "video_hold", p_patch: { [day]: on } });
    if (error) { setNote("That couldn't be saved. Only an admin can hold the post."); return; }
    setHeld(on); setNote(on ? "Held: it won't be posted. Release it to post within 5 minutes." : "Released: it posts within 5 minutes (from 08:00).");
  };
  return (
    <section className="admsec">
      <h3>Today's video</h3>
      {meta === undefined ? <p className="m">Loading…</p> : !meta ? <p className="m">Today's video isn't made yet (it follows the Asia & Europe Outlook, about 05:15 Bangkok).</p> : (
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "flex-start" }}>
          <video controls playsInline preload="none" poster={`${url(`${day}_port.jpg`)}?v=${meta.made_at || ""}`} src={`${url(`${day}_port.mp4`)}?v=${meta.made_at || ""}`}
            style={{ width: 240, maxWidth: "100%", borderRadius: 12, background: "#000" }} />
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <p className="m">{meta.presenter}, {meta.weather} weather, {Math.round(meta.seconds || 0)} s. <b>{posted ? "Posted." : held ? "Held: not posted." : "Posts at 08:00 Bangkok."}</b></p>
            {!posted && <button type="button" className={held ? "primary" : "ghost bordered"} onClick={() => hold(!held)}>{held ? "Release the post" : "Hold the post"}</button>}
            {note && <p className="m" role="status">{note}</p>}
          </div>
        </div>
      )}
    </section>
  );
}

// 📋 Every big story the breaking-news check rated (app_settings "breaking_log", newest first): near misses show how
// close a story came, so the bar can be tuned.
function BreakingLog({ when }) {
  const [checks, setChecks] = useState(null);
  useEffect(() => {
    supabase.from("app_settings").select("value").eq("key", "breaking_log").limit(1)
      .then(({ data }) => setChecks(((data && data[0] && data[0].value && data[0].value.checks) || []).slice().reverse())).catch(() => setChecks([]));
  }, []);
  if (!checks) return null;
  return (
    <section className="admsec">
      <h3>Big stories rated</h3>
      {!checks.length ? <p className="m">None yet: the log starts with the first story on 8 or more outlets.</p> : (
        <ul className="m" style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 4 }}>
          {checks.slice(0, 25).map((c, i) => (
            <li key={i}><b style={{ color: c.importance >= c.bar ? "var(--gold)" : undefined }}>{c.importance} of 10</b> (bar {c.bar}) · {c.title} · {c.outlets} outlets · {when(c.at)}{c.why ? ` · ${c.why}` : ""}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

// 🌊 Early re-reads (early_reread.py): each time a big Ripples story made an asset's or a market's sentiment be read
// again before its 12-hour turn. Admin only; members just see the newer reading.
function RereadLog({ when }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    supabase.from("app_settings").select("value").eq("key", "reread_log").limit(1)
      .then(({ data }) => setRows(((data && data[0] && data[0].value && data[0].value.rereads) || []).slice().reverse())).catch(() => setRows([]));
  }, []);
  if (!rows) return null;
  const today = rows.filter((r) => Date.now() - new Date(r.at).getTime() < 864e5).length;
  return (
    <section className="admsec">
      <h3>Early sentiment re-reads</h3>
      <p className="m">When a news event spreads fast (its outlets counted across every story in the event; an asset: 6+ outlets, a market: 10+, or 12+ for macro news, all within 6 hours of its first report), that asset's or market's sentiment is read again at once, then every 12 hours from there. At most 2 a day each, once per event. {today} in the last 24 hours.</p>
      {!rows.length ? <p className="m">None yet.</p> : (
        <ul className="m" style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 4 }}>
          {rows.slice(0, 25).map((r, i) => (
            <li key={i}><b style={{ color: r.ok ? "var(--gold)" : undefined }}>{r.name || r.target}</b>{r.ok ? "" : " (not saved)"} · {(r.titles || [])[0]} · {r.outlets} outlets · {when(r.at)}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Bulletins({ when }) {
  const [rows, setRows] = useState(null);
  const [edit, setEdit] = useState({});
  const [msg, setMsg] = useState({});
  const load = () => supabase.from("bulletins").select("*").order("created_at", { ascending: false }).limit(30)
    .then(({ data, error }) => setRows(error ? { error: true } : data || []));
  useEffect(() => { load(); }, []);
  if (rows === null) return <p className="m">Loading…</p>;
  if (rows.error) return <p className="m">The bulletins table isn't there yet. Run sql/2026-12-27_bulletins.sql in the Supabase SQL editor.</p>;
  const decide = async (r, status) => {
    const e = edit[r.id] || {};
    const { data: who } = await supabase.auth.getUser();
    const { error } = await supabase.from("bulletins").update({ status, decided_at: new Date().toISOString(), decided_by: who && who.user ? who.user.id : null,
      title: e.title ?? r.title, summary: e.summary ?? r.summary, readings: e.readings ?? r.readings }).eq("id", r.id);
    setMsg({ ...msg, [r.id]: error ? "That could not be saved. Run the latest bulletins SQL, then try again." : status === "published"
      ? (r.video_status === "ready" ? "Published. The video goes to the social channels within 5 minutes." : "Published.")
      : r.status === "published" ? "Withdrawn from the app. Posts already on the social channels stay up: delete them there if needed." : "Skipped." });
    if (!error) { seen("admin"); load(); }          // a bulletin you published or withdrew yourself isn't news to you
  };
  const remake = async (r) => {
    const e = edit[r.id] || {};
    const { error } = await supabase.from("bulletins").update({ video_status: "remake",
      title: e.title ?? r.title, summary: e.summary ?? r.summary, readings: e.readings ?? r.readings }).eq("id", r.id);
    setMsg({ ...msg, [r.id]: error ? "That could not be saved. Run sql/2026-12-28_bulletin_videos.sql, then try again." : "A new video will be made with these words." });
    if (!error) load();
  };
  const field = (r, k, rowsN) => <textarea rows={rowsN} value={(edit[r.id] || {})[k] ?? r[k] ?? ""} disabled={r.status !== "draft"}
    onChange={(ev) => setEdit({ ...edit, [r.id]: { ...(edit[r.id] || {}), [k]: ev.target.value } })} style={{ width: "100%" }} />;
  return (
    <>
      <TodayVideo />
      <p className="m">Every 10 minutes the worker looks at Ripples' new stories carried by 8 or more outlets, and at threads (one event told in many stories) carried by 20 or more in three hours, and an AI rates each for crypto and stock investors. A bulletin is written only when one is rated 9 of 10 or more (7 when Bitcoin has moved 5% in an hour or 7% in a day): at most one a day and six a month. Its special video is made straight away, then it publishes itself (or after an hour if the video doesn't come): into the app, an alert for every member, the video to the social channels, and an email to you. Withdraw one here if anything in it is wrong.</p>
      <BreakingLog when={when} />
      <RereadLog when={when} />
      {!rows.length && <p className="m">No bulletins yet.</p>}
      {rows.map((r) => (
        <section key={r.id} className="admsec">
          <p className="m">{when(r.created_at)} · {r.market} · rated {r.importance} of 10 · <b>{r.status}</b>{r.decided_at ? ` (${when(r.decided_at)})` : ""}{r.move ? ` · ${r.move}` : ""}</p>
          <label>Title{field(r, "title", 1)}</label>
          <label>What happened{field(r, "summary", 4)}</label>
          <label>What MarketNavi's readings show{field(r, "readings", 2)}</label>
          <ul className="m">{(r.sources || []).map((x, i) => <li key={i}><a href={x.link} target="_blank" rel="noopener noreferrer">{x.title}</a> ({x.source})</li>)}</ul>
          {r.video_status === "ready" ? <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "flex-start" }}>
            <video controls playsInline preload="none" poster={`${specialUrl(r.id, "port.jpg")}?v=${r.video_at || ""}`} src={`${specialUrl(r.id, "port.mp4")}?v=${r.video_at || ""}`}
              style={{ width: 240, maxWidth: "100%", borderRadius: 12, background: "#000" }} />
            <p className="m">Special video, {Math.round(r.video_seconds || 0)} s. <a href={`${specialUrl(r.id, "land.mp4")}?v=${r.video_at || ""}`} target="_blank" rel="noopener noreferrer">Wide version</a></p>
          </div> : r.video_status ? <p className="m">{VIDEO_WORDS[r.video_status] || ""}</p> : r.status === "draft" ? <p className="m">{VIDEO_WORDS.making}</p> : null}
          {r.status === "draft" && <div className="row" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="primary" onClick={() => decide(r, "published")}>{r.video_status === "ready" ? "Publish and post the video" : "Publish"}</button>
            <button type="button" className="ghost" onClick={() => decide(r, "skipped")}>Skip</button>
            {["ready", "failed"].includes(r.video_status) && <button type="button" className="ghost" onClick={() => remake(r)}>Make the video again with my words</button>}
          </div>}
          {r.status === "published" && <div className="row" style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="ghost" onClick={() => decide(r, "skipped")}>Withdraw from the app</button>
          </div>}
          {msg[r.id] && <p className="m" role="status">{msg[r.id]}</p>}
        </section>
      ))}
    </>
  );
}

// 📣 Broadcast (3 Dec 2026): an alert from MarketNavi.ai to everyone, one plan's members or one member (found by name
// or email). It arrives in each member's Alerts with the logo, on the logo's gold, and on their phone if they turned
// notifications on. Paused and barred accounts are skipped (sql/2027-01-02_broadcasts.sql). Every broadcast is listed
// below the form.
const AUDIENCES = [["all", "Everyone"], ["free", "Free"], ["plus", "Plus"], ["pro", "Pro"], ["elite", "Elite"], ["member", "One member"]];
const BROADCAST_MAX = 500;
const BROADCAST_CODES = { forbidden: "This account cannot send broadcasts.", audience: "Choose who gets it.", member: "Choose the member first.",
  empty: "Type the message first.", long: `Keep it to ${BROADCAST_MAX} characters.`, nobody: "Nobody is in that group yet, so nothing was sent." };
const MISSING_BROADCAST = "Broadcasts aren't switched on yet: run sql/2027-01-02_broadcasts.sql in the Supabase SQL editor.";

function Broadcast({ when }) {
  const [members] = useRows("admin_members");
  const [aud, setAud] = useState("all");
  const [member, setMember] = useState(null);
  const [q, setQ] = useState("");
  const [text, setText] = useState("");
  const [count, setCount] = useState(undefined);
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);
  const [past, setPast] = useState(undefined);
  const loadPast = () => supabase.from("broadcasts").select("*").order("sent_at", { ascending: false }).limit(30)
    .then(({ data, error }) => setPast(error ? null : data || []));
  useEffect(() => { loadPast(); }, []);
  useEffect(() => {
    setSure(false);
    if (aud === "member" && !member) { setCount(0); return; }
    setCount(undefined);
    supabase.rpc("admin_broadcast_count", { p_audience: aud, p_user: aud === "member" ? member.id : null })
      .then(({ data, error }) => setCount(error ? null : Number(data || 0)));
  }, [aud, member]);
  const byId = useMemo(() => Object.fromEntries((members || []).map((r) => [r.id, r])), [members]);
  const find = q.trim().toLowerCase();
  const found = find ? (members || []).filter((r) => `${r.name || ""} ${r.email || ""}`.toLowerCase().includes(find)).slice(0, 8) : [];
  const msg = text.trim();
  const who = aud === "member" ? (member ? (member.name || member.email) : "") : aud === "all" ? "everyone" : `${aud[0].toUpperCase() + aud.slice(1)} members`;
  const people = (n) => `${n} ${n === 1 ? "member" : "members"}`;
  const ready = msg && count > 0 && !busy;
  const send = async () => {
    if (!sure) { setSure(true); return; }
    setBusy(true); setNote(null);
    const { data, error } = await supabase.rpc("admin_broadcast", { p_audience: aud, p_message: msg, p_user: aud === "member" ? member.id : null });
    const res = error ? "failed" : String(data || "").replace(/"/g, "").trim() || "failed";
    setBusy(false); setSure(false);
    if (error) {                // the database's own words go to the browser's console, not the page
      console.warn("Broadcast failed:", error.code, error.message);
      setNote(["bad", ["PGRST202", "42883", "42P01"].includes(error.code) ? MISSING_BROADCAST : "That couldn't be sent. Please try again."]); return;
    }
    if (res.startsWith("sent:")) {
      setNote(["ok", `Sent to ${people(Number(res.slice(5)))}. It's in their Alerts now, and on their phones within 5 minutes if they turned notifications on.`]);
      setText(""); loadPast();
    } else setNote(["bad", BROADCAST_CODES[res] || (res === "failed" ? MISSING_BROADCAST : "That couldn't be sent.")]);
  };
  const audLabel = (r) => r.audience === "member" ? ((byId[r.member] && (byId[r.member].name || byId[r.member].email)) || "One member")
    : r.audience === "all" ? "Everyone" : r.audience[0].toUpperCase() + r.audience.slice(1);
  return (
    <>
      <p className="sub">An alert from MarketNavi.ai. It arrives in each member's Alerts with our logo, on gold so it stands apart from their other alerts, and on their phone if they turned notifications on. Paused and barred accounts are skipped. It is sent as you type it (not translated).</p>
      <section className="admsec">
        <h3>Who gets it</h3>
        <div className="seg bcaud" role="group" aria-label="Who gets it">
          {AUDIENCES.map(([k, l]) => <button key={k} type="button" className={aud === k ? "on" : ""} aria-pressed={aud === k} onClick={() => { setAud(k); setNote(null); }}>{l}</button>)}
        </div>
        {aud === "member" && (member ? (
          <div className="bcpick"><Face name={member.name || member.email} avatar={member.avatar} extra={member.name ? member.email : null} />
            <button type="button" className="ghost" onClick={() => { setMember(null); setQ(""); }} title="Choose someone else" aria-label="Choose someone else"><Icon n="x" size={16} /></button></div>
        ) : (
          <>
            <Find value={q} set={setQ} place="Search by name or email" />
            {members === null && <p className="sub">The Members list isn't switched on yet: run sql/2026-12-06_member_activity.sql.</p>}
            {find && members && !found.length && <p className="sub">No member matches “{q.trim()}”.</p>}
            {found.length > 0 && <ul className="bcfound">{found.map((r) => (
              <li key={r.id}><button type="button" className="ghost" onClick={() => { setMember(r); setQ(""); }}>
                <Face name={r.name || r.email} avatar={r.avatar} extra={r.name ? r.email : null} /></button></li>))}</ul>}
          </>
        ))}
        <p className="m">{count === undefined ? "Counting…" : count === null ? MISSING_BROADCAST : aud === "member" && !member ? "Search for the member above." : `Reaches ${people(count)}.`}</p>
      </section>
      <section className="admsec">
        <h3>Message</h3>
        <textarea rows={4} value={text} maxLength={BROADCAST_MAX} onChange={(e) => { setText(e.target.value); setSure(false); setNote(null); }}
          placeholder="What would you like to tell them?" aria-label="Message" style={{ width: "100%" }} />
        <p className="m" style={{ textAlign: "right" }}>{text.length} / {BROADCAST_MAX}</p>
        <h3>How it looks in their Alerts</h3>
        <ol className="alist bcprev"><li className="bcast"><div className="arow">
          <span className="aicon" aria-hidden="true"><BrandMark /></span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="ahead"><b>MarketNavi.ai</b><span className="m">just now</span></div>
            <div className="abody">{msg || "Your message appears here."}</div>
          </div></div></li></ol>
        <div className="row" style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginTop: 12 }}>
          <button type="button" className="primary" disabled={!ready} onClick={send}><Icon n="send" size={16} /> {sure ? `Yes, send to ${people(count)}` : "Send"}</button>
          {sure && <><span className="m">Send this to {who} ({people(count)})? It can't be taken back.</span>
            <button type="button" className="ghost bordered" onClick={() => setSure(false)}>Cancel</button></>}
        </div>
        <Note note={note} />
      </section>
      <section className="admsec">
        <h3>Sent</h3>
        {past === undefined ? <p className="m">Loading…</p> : past === null ? <p className="m">{MISSING_BROADCAST}</p> : !past.length ? <p className="m">Nothing sent yet.</p> : (
          <ul className="bcpast">{past.map((r) => (
            <li key={r.id}><p className="m">{when(r.sent_at)} · {audLabel(r)} · {people(r.recipients)}</p><p className="bcmsg">{r.message}</p></li>))}</ul>
        )}
      </section>
    </>
  );
}
