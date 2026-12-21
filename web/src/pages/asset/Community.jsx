import Rich from "../../components/Rich.jsx";
import { TradeLine, AssetTrades } from "../../components/TradeShare.jsx";
import { useLogos } from "../../components/Fold.jsx";
import { Suggest, Preview } from "../../components/MentionHelp.jsx";
import React, { useEffect, useState } from "react";
import { useCrew, useIsAdmin, removeCrewPost } from "../../lib/crew.js";
import { openMemberCard } from "../../components/MemberCard.jsx";
import { CrewBadge, FounderBadge } from "../../components/Social.jsx";
import { ConfirmButton } from "../../components/Confirm.jsx";
import Score from "../../components/Score.jsx";
import Pill from "../../components/Pill.jsx";
import { ReportButton, ReportBox } from "../../components/Report.jsx";
import Icon from "../../components/Icon.jsx";
import Mic from "../../components/Mic.jsx";
import { T } from "../../lib/i18n.js";
import { crowd, vote, comments, replies, postComment, deleteNote, voteNote, postReply, COMMENT_LIMIT } from "../../lib/assets.js";
import { signed, tone, moment, usd, pct } from "../../lib/format.js";
import { COVERAGE } from "./words.js";

const EARLIER = 10;      // earlier comments shown at first; Show more adds as many again
const ago = (iso) => {
  if (!iso) return "";
  const m = (Date.now() - new Date(iso).getTime()) / 6e4;
  return m < 90 ? T("{n} min ago", { n: Math.max(1, Math.round(m)) }) : m < 2880 ? T("{n} hours ago", { n: Math.round(m / 60) }) : T("{n} days ago", { n: Math.round(m / 1440) });
};

// What members make of this asset's news mood: agree or disagree, short comments and replies. Comments are kept with
// the reading they were about (5 Dec 2026): this reading's on top; earlier ones below, each group headed with that
// reading and what the price has done since, so an old comment can't pass for a current one.
// `votes` (optional): {crowd(), vote(v)} for a take kept somewhere else, as the market moods are (market_mood_votes).
export default function Community({ row, score, votes, about }) {
  const key = row.asset_key, at = row.sentiment_updated_at;
  const [c, setC] = useState(null);
  const [notes, setNotes] = useState(null);
  const [trades, setTrades] = useState([]);           // 📣 members' shared trades in this asset
  const [reps, setReps] = useState({});
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  const [shown, setShown] = useState(EARLIER);
  const load = async () => {
    const [cr, cs, rs] = await Promise.all([votes ? votes.crowd() : crowd(key), comments(key), replies()]);
    setC(cr);
    setTrades(cs.filter((n) => n.asset_key === key && n.trade).sort((a, b) => String(b.created_at).localeCompare(String(a.created_at))).slice(0, 30));
    setNotes(cs.filter((n) => n.asset_key === key && !n.trade).sort((a, b) => String(b.created_at).localeCompare(String(a.created_at))));
    setShown(EARLIER);
    const by = {}; rs.forEach((r) => { (by[r.comment_id] = by[r.comment_id] || []).push(r); });
    Object.values(by).forEach((l) => l.sort((a, b) => String(a.created_at).localeCompare(String(b.created_at))));
    setReps(by);
  };
  useEffect(() => { load(); }, [key]);
  const act = async (fn) => { setMsg(""); try { await fn(); await load(); } catch (e) { setMsg(T("That didn't save. Please try again.")); } };
  const sameReading = (n) => at && n.sentiment_at && new Date(n.sentiment_at).getTime() === new Date(at).getTime();
  const current = (notes || []).filter(sameReading), earlier = (notes || []).filter((n) => !sameReading(n));
  const mine = current.find((n) => n.mine);
  const market = String(key || "").startsWith("Mood|");
  // The price at a reading: the close of the last day bar at or before it (assets only).
  const bars = row.prices || [];
  const priceAt = (iso) => { if (!bars.length || !iso) return null; const day = String(iso).slice(0, 10); let p = null; for (const b of bars) { if (String(b.t).slice(0, 10) <= day) p = b.c; else break; } return p; };
  const nowPrice = bars.length ? bars[bars.length - 1].c : null;
  const report = row.sentiment_report || {};
  const logo = (useLogos([key]) || {})[key] || row.logo_url;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      <section className="card">
        <h2>{T("Your take on the news sentiment")}</h2>
        <p className="sub">{score == null ? (about || T("The news for this asset hasn't been scored yet.")) : T("MarketNavi's reading of the news: {mood} ({s}). Do you agree?", { mood: COVERAGE(score), s: signed(score) })}</p>
        {score != null && c && (
          <div className="bar">
            <button type="button" className={"ghost" + (c.mine === 1 ? " on" : "")} aria-pressed={c.mine === 1} onClick={() => act(() => (votes ? votes.vote(c.mine === 1 ? 0 : 1) : vote(key, at, c.mine === 1 ? 0 : 1)))}><Icon n="thumbs-up" size={16} /> {T("Agree")} · {c.up}</button>
            <button type="button" className={"ghost" + (c.mine === -1 ? " on" : "")} aria-pressed={c.mine === -1} onClick={() => act(() => (votes ? votes.vote(c.mine === -1 ? 0 : -1) : vote(key, at, c.mine === -1 ? 0 : -1)))}><Icon n="thumbs-down" size={16} /> {T("Disagree")} · {c.down}</button>
          </div>
        )}
        {score != null && c && c.mine === -1 && (
          <OwnScore key={c.my_alt ?? "none"} mine={c.my_alt} score={score}
            onSave={(alt) => act(() => (votes ? votes.vote(-1, alt) : vote(key, at, -1, alt)))} />
        )}
        {score != null && c && (
          <div className="ownsum">
            <div><span className="m">MarketNavi</span><Pill v={score} kind="sent" /></div>
            <span className="ownsep" aria-hidden="true" />
            <div><span className="m">{T("Members' own scores")}</span>
              {c.alt_count ? <span className="ownavg"><Pill v={c.alt_avg} kind="sent" /> <span className="m">{c.alt_count === 1 ? T("from 1 member") : T("from {n} members", { n: c.alt_count })}{c.alt_spread != null && c.alt_count > 1 ? " · " + T("their scores vary by ±{s}", { s: c.alt_spread }) : ""}</span></span>
                : <span className="m">{T("None yet: members who disagree can give their own.")}</span>}
            </div>
          </div>
        )}
      </section>

      <section className="card">
        <h2>{T("Comments")}</h2>
        <p className="sub">{market ? T("Short notes from members about this market's latest reading. Comments on earlier readings stay below, marked with the reading they were about.") : T("Short notes from members about this asset's latest reading. Comments on earlier readings stay below, marked with the reading they were about and what the price has done since.")}</p>
        {score != null && <Suggest value={text} onPick={setText} />}
        {score != null && (
          <form className="cform" onSubmit={(e) => { e.preventDefault(); if (text.trim()) act(async () => { await postComment(key, at, text, score, report.summary); setText(""); }); }}>
            <input type="text" maxLength={COMMENT_LIMIT} value={text} onChange={(e) => setText(e.target.value)}
              placeholder={mine ? T("Replace your comment…") : T("Add a comment…")} aria-label={T("Your comment")} />
            <Mic value={text} onChange={setText} max={COMMENT_LIMIT} />
            <button type="submit" className="primary" disabled={!text.trim()}>{T("Post")}</button>
          </form>
        )}
        {score != null && <Preview value={text} />}
        {msg && <p className="note bad">{msg}</p>}
        {notes === null ? <p className="sub">{T("Loading…")}</p> : !current.length ? <p className="sub">{T("No comments on this reading yet. Be the first.")}</p> : (
          <ol className="comments">
            {current.map((n) => (
              <li key={n.id}>
                <Note n={n} kind="comment" act={act} asset={key} onReply={(t) => act(() => postReply(n.id, t))} />
                {(reps[n.id] || []).map((r) => <div key={r.id} className="reply"><Note n={r} kind="reply" act={act} asset={key} /></div>)}
              </li>
            ))}
          </ol>
        )}
        {notes !== null && earlier.length > 0 && (
          <details className="cearlier">
            <summary><b>{T("Comments on earlier readings")}</b> <span className="m">({earlier.length})</span></summary>
            <ol className="comments">
              {earlier.slice(0, shown).map((n, i, list) => {
                const head = i === 0 || list[i - 1].sentiment_at !== n.sentiment_at;
                const then = priceAt(n.sentiment_at), ch = then && nowPrice ? ((nowPrice - then) / then) * 100 : null;
                return (
                  <li key={n.id} className="old">
                    {head && (
                      <div className="creading">
                        <span>{T("On the reading of {when}", { when: moment(n.sentiment_at) })}</span>
                        {n.responded_score != null && <Pill v={n.responded_score} kind="sent" />}
                        {score != null && <span className="m">{T("now {s}", { s: signed(score) })}</span>}
                        {ch != null && <span className="m">· {T("price then {a} → now {b}", { a: usd(then), b: usd(nowPrice) })} <b className={tone(ch)}>({pct(ch, 1)})</b></span>}
                      </div>
                    )}
                    <Note n={n} kind="comment" act={act} asset={key} />
                    {(reps[n.id] || []).map((r) => <div key={r.id} className="reply"><Note n={r} kind="reply" act={act} asset={key} /></div>)}
                  </li>
                );
              })}
            </ol>
            {earlier.length > shown && <button type="button" className="ghost" onClick={() => setShown(shown + EARLIER)}>{T("Show more")}</button>}
          </details>
        )}
      </section>
      {trades.length > 0 && <AssetTrades rows={trades} Note={(n) => <>
        <Note n={n} kind="comment" act={act} asset={key} logo={logo} onReply={(t) => act(() => postReply(n.id, t))} />
        {(reps[n.id] || []).map((r) => <div key={r.id} className="reply"><Note n={r} kind="reply" act={act} asset={key} /></div>)}</>} />}
    </div>
  );
}

// Your own score, shown once you disagree: what you would have scored the news. Kept with this reading and cleared
// with it, like the thumbs. Save stays greyed until the slider moves.
function OwnScore({ mine, score, onSave }) {
  const [v, setV] = useState(mine ?? score);
  const changed = mine == null || v !== mine;
  return (
    <div className="ownbox">
      <label htmlFor="ownscore"><b>{T("What would you score it?")}</b> <span className="m">{T("Optional")}</span></label>
      <div className="ownrow">
        <span className="m bad">−100</span>
        <input id="ownscore" type="range" min="-100" max="100" step="5" value={v} onChange={(e) => setV(+e.target.value)} />
        <span className="m good">+100</span>
        <Pill v={v} kind="sent" className="ownval" />
        <button type="button" className="primary" disabled={!changed} onClick={() => onSave(v)}>{T("Save")}</button>
      </div>
      <p className="m">{mine == null ? T("Shown only when you disagree. Like the thumbs, it counts for this reading; the next reading starts afresh.") : T("Saved. Like the thumbs, it counts for this reading; the next reading starts afresh.")}</p>
    </div>
  );
}

function Note({ n, kind, act, asset, onReply, logo }) {
  const crewKey = useCrew()[String(n.author_id)];
  const admin = useIsAdmin();
  const v = n.my_vote == null ? 0 : +n.my_vote;
  const [reporting, setReporting] = useState(false);
  const [replying, setReplying] = useState(false);
  return (
    <div className="cnote">
      {n.author_id
        ? <button type="button" className="cav cavbtn" onClick={() => openMemberCard(n.author_id, crewKey)} title={T("About {name}", { name: n.author_name || T("Member") })} aria-label={T("About {name}", { name: n.author_name || T("Member") })}>{n.avatar_url ? <img src={n.avatar_url} alt="" /> : String(n.author_name || "M").slice(0, 1)}</button>
        : <span className="cav" aria-hidden="true">{n.avatar_url ? <img src={n.avatar_url} alt="" /> : String(n.author_name || "M").slice(0, 1)}</span>}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div><b>{n.author_name || T("Member")}</b>{crewKey ? <CrewBadge /> : <><FounderBadge id={n.author_id} />{n.social_score != null && <> <Score n={n.social_score} /></>}</>} <span className="m">· {ago(n.created_at)}</span>
          {n.responded_score != null && kind === "comment" && <span className="m"> · {T("at a sentiment of {s}", { s: signed(n.responded_score) })}</span>}</div>
        <div>{n.trade ? <TradeLine t={n.trade} logo={logo} /> : <Rich text={n.body} at={n.created_at} />}</div>
        <div className="cacts">
          <button type="button" className={"linkish" + (v === 1 ? " on" : "")} onClick={() => act(() => voteNote(n.id, kind, v === 1 ? 0 : 1))} aria-label={T("Thumbs up")}><Icon n="thumbs-up" size={15} /> {+n.thumbs_up || 0}</button>
          <button type="button" className={"linkish" + (v === -1 ? " on" : "")} onClick={() => act(() => voteNote(n.id, kind, v === -1 ? 0 : -1))} aria-label={T("Thumbs down")}><Icon n="thumbs-down" size={15} /> {+n.thumbs_down || 0}</button>
          {onReply && <button type="button" className={"linkish" + (replying ? " on" : "")} onClick={() => setReplying(!replying)} title={T("Reply")} aria-label={T("Reply")} aria-expanded={replying}><Icon n="reply" size={15} /></button>}
          {n.mine && !n.trade && <ConfirmButton title={T("Delete")} onYes={() => act(() => deleteNote(n.id, kind))}><Icon n="trash" size={15} /></ConfirmButton>}
          {!n.mine && crewKey && admin && <ConfirmButton title={T("Delete")} onYes={() => act(() => removeCrewPost(kind, n.id))}><Icon n="trash" size={15} /></ConfirmButton>}
          {!n.mine && <ReportButton onOpen={() => setReporting(true)} />}
        </div>
        {replying && <ReplyBox onSend={onReply} onClose={() => setReplying(false)} />}
        {reporting && <ReportBox n={n} place="signal" kind={kind === "reply" ? "reply" : "comment"} asset={asset} onClose={() => setReporting(false)} />}
      </div>
    </div>
  );
}

// The reply box opens right under the message whose reply arrow was pressed.
function ReplyBox({ onSend, onClose }) {
  const [t, setT] = useState("");
  return (
    <form className="cform reply" onSubmit={(e) => { e.preventDefault(); if (t.trim()) { onSend(t); setT(""); onClose(); } }}
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}>
      <input type="text" maxLength={COMMENT_LIMIT} value={t} onChange={(e) => setT(e.target.value)} placeholder={T("Write a reply…")} aria-label={T("Your reply")} autoFocus />
      <Mic value={t} onChange={setT} max={COMMENT_LIMIT} />
      <button type="submit" className="primary" disabled={!t.trim()}>{T("Reply")}</button>
    </form>
  );
}
