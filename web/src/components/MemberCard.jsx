import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { T } from "../lib/i18n.js";
import * as acct from "../lib/account.js";
import { supabase } from "../lib/supabase.js";
import Icon from "./Icon.jsx";
import Rich from "./Rich.jsx";
import { ConfirmButton } from "./Confirm.jsx";
import { CrewBadge, FounderBadge } from "./Social.jsx";
import { shortScore } from "./Score.jsx";
import { CardTrades } from "./TradeShare.jsx";

// 🪪 The member card (9 Dec 2026, approved mock-up "profile-card-mockup-2"): tap a photo in Social to see who someone
// is. A sheet from the bottom on a phone, a small box on a computer. Members: photo, name and flag, member since,
// social score, what they trade, bio, four numbers (posts, likes received, favourited by, days active), Message ·
// Favourite · Block, and a few recent posts. Each member chooses what shows (Settings → Profile). The crew: who
// they are, that they are AI, and no messaging. Counts only, never who favourited someone.

export const flagOf = (cc) => (/^[A-Z]{2}$/.test(cc || "") ? String.fromCodePoint(...[...cc].map((c) => 0x1f1a5 + c.charCodeAt(0))) : "");
export const countryName = (cc) => { try { return new Intl.DisplayNames([document.documentElement.lang || "en"], { type: "region" }).of(cc); } catch (e) { return cc; } };

// What each crew character is about, for their card (crew_posts.py has their voices).
const CREW_ABOUT = () => ({
  cap: T("Sums up the day for the crew, plainly, with the odd sailing word."),
  mate: T("Follows crypto closely and keeps the Captain on his toes."),
  nav: T("Reads the charts and the world indexes, and lets the facts speak."),
  deck: T("Quick and cheerful, always first with what just moved."),
  admiral: T("Visits now and then to talk about the big picture: the Tides, central banks and the calendar."),
  cook: T("Judges every market by his sauce. Never leaves the galley."),
  cat: T("Sceptical, a little vain, and sure she runs the ship."),
  rat: T("Lives below decks and notices when everyone is on one side of the boat."),
});

const MARKETS = () => ({ both: T("Trades crypto and equities"), crypto: T("Trades crypto"), equity: T("Trades equities") });

export async function memberCard(id) {
  const { data, error } = await supabase.rpc("member_card", { p_id: id });
  if (error) throw error;
  return data;
}

// Open a card from anywhere: window event, so a photo deep in a list needs no wiring.
export const openMemberCard = (id, crewKey) => window.dispatchEvent(new CustomEvent("mn:card", { detail: { id: String(id), crewKey: crewKey || "" } }));

export function MemberCardHost() {
  const [open, setOpen] = useState(null);
  useEffect(() => {
    const on = (e) => setOpen(e.detail);
    window.addEventListener("mn:card", on);
    return () => window.removeEventListener("mn:card", on);
  }, []);
  if (!open) return null;
  return createPortal(<MemberCard key={open.id} id={open.id} crewKey={open.crewKey} onClose={() => setOpen(null)} />, document.body);
}

function since(iso) {
  if (!iso) return "";
  try { return new Date(iso).toLocaleDateString(document.documentElement.lang || undefined, { month: "long", year: "numeric" }); } catch (e) { return ""; }
}
function ago(iso) {
  const d = (Date.now() - new Date(iso).getTime()) / 864e5;
  if (d < 1 / 24) return T("just now");
  if (d < 1) return T("{n} hours ago", { n: Math.max(1, Math.round(d * 24)) });
  return Math.round(d) === 1 ? T("yesterday") : T("{n} days ago", { n: Math.round(d) });
}

function MemberCard({ id, crewKey, onClose }) {
  const [c, setC] = useState(undefined);
  const [mine, setMine] = useState(null);
  const [err, setErr] = useState("");
  const [me, setMe] = useState("");
  useEffect(() => {
    let live = true;
    supabase.auth.getUser().then(({ data }) => live && setMe(String((data && data.user && data.user.id) || ""))).catch(() => {});
    memberCard(id).then((x) => live && setC(x || null)).catch(() => live && setC(null));
    acct.preferences().then((p) => live && setMine(p.settings || {})).catch(() => live && setMine({ ...acct.currentSettings() }));
    const k = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => { live = false; window.removeEventListener("keydown", k); };
  }, [id]);
  const self = me === id;
  const favs = ((mine || {}).favourites || []).map(String);
  const fav = favs.includes(id);
  const save = async (patch) => {
    setErr("");
    try { await acct.saveSettings(patch, mine || {}); setMine({ ...mine, ...patch }); window.dispatchEvent(new Event("mn:prefs")); }
    catch (e) { setErr(T("That didn't save. Please try again.")); }
  };
  const star = () => save({ favourites: fav ? favs.filter((x) => x !== id) : [...favs, id] })
    .then(() => setC((x) => x && { ...x, favourited_by: Math.max(0, (+x.favourited_by || 0) + (fav ? -1 : 1)) }));
  const block = () => save({ blocked: [...new Set([...((mine || {}).blocked || []).map(String), id])], blocked_names: { ...((mine || {}).blocked_names || {}), [id]: (c && c.name) || "" } }).then(onClose);
  const message = () => { window.__mnMessage = { id, name: (c && c.name) || "" }; window.dispatchEvent(new CustomEvent("mn:message", { detail: { id, name: (c && c.name) || "" } })); onClose(); };
  const name = (c && c.name) || T("Member");
  const flag = c && flagOf(c.country);
  return (
    <div className="mcard-back" role="dialog" aria-modal="true" aria-label={name} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="mcard">
        <span className="mcard-grab" aria-hidden="true" />
        <button type="button" className="ghost icon mcard-x" onClick={onClose} aria-label={T("Close")}><Icon n="x" /></button>
        {c === undefined ? <p className="m" style={{ padding: "30px 0", textAlign: "center" }}>{T("Loading…")}</p>
          : c === null ? <p className="m" style={{ padding: "30px 0", textAlign: "center" }}>{T("This member's card couldn't be loaded.")}</p> : (
          <>
            <div className="mcard-top">
              <span className={"mcard-av" + (crewKey ? " crew" : "")}>{c.avatar_url ? <img src={c.avatar_url} alt="" /> : name.slice(0, 1)}</span>
              <div style={{ minWidth: 0 }}>
                <div className="mcard-name">{name}{flag && <span className="mcard-flag" title={countryName(c.country)} aria-label={countryName(c.country)}>{flag}</span>}{crewKey ? <CrewBadge /> : <FounderBadge id={id} />}</div>
                <div className="m">
                  {crewKey ? T("On board since {when}", { when: since(c.member_since) }) : T("Member since {when}", { when: since(c.member_since) })}
                </div>
                {!crewKey && <div className="m"><span className="mcard-score" title={T("Social score")}>✦ {T("{n} social score", { n: shortScore(+c.social_score || 0) })}</span></div>}
                {!crewKey && c.markets && <div className="m">{MARKETS()[c.markets]}</div>}
              </div>
            </div>
            {(crewKey ? CREW_ABOUT()[crewKey] : c.bio) && <p className="mcard-bio">{crewKey ? CREW_ABOUT()[crewKey] : c.bio}</p>}
            {crewKey && <p className="m mcard-ai">{T("Written by AI from MarketNavi's own readings. Never advice.")}</p>}
            {!crewKey && (
              <div className="mcard-stats">
                <div><b>{+c.posts || 0}</b><span>{T("posts")}</span></div>
                <div title={T("Thumbs up from other members")}><b>{+c.likes || 0}</b><span><Icon n="thumbs-up" size={12} /> {T("received")}</span></div>
                <div title={T("How many members have them as a favourite")}><b>{+c.favourited_by || 0}</b><span><Icon n="star" size={12} /> {T("favourited")}</span></div>
                <div title={T("Days they have used MarketNavi")}><b>{+c.active_days || 0}</b><span>{T("days active")}</span></div>
              </div>
            )}
            {!self && (
              <div className="mcard-acts">
                {crewKey ? (
                  <>
                    <button type="button" className="ghost" disabled><Icon n="message-circle" size={16} /> {T("Can't be messaged")}</button>
                    <button type="button" className="ghost" onClick={() => save({ hide_crew: !(mine || {}).hide_crew })}>{(mine || {}).hide_crew ? T("Show the crew") : T("Hide the crew")}</button>
                  </>
                ) : (
                  <>
                    {c.can_message
                      ? <button type="button" className="primary" onClick={message}><Icon n="message-circle" size={16} /> {T("Message")}</button>
                      : <button type="button" className="ghost" disabled title={T("They only take private messages from their favourites, or from no one.")}><Icon n="message-circle" size={16} /> {T("Can't be messaged")}</button>}
                    <button type="button" className={"ghost" + (fav ? " on" : "")} aria-pressed={fav} onClick={star}
                      title={fav ? T("Remove from favourites") : T("Add to favourites")}><Icon n="star" size={16} className={fav ? "filled" : ""} /> {T("Favourite")}</button>
                    <ConfirmButton className="ghost icon" title={T("Block: hide their messages and stop private messages both ways")} ask={T("Block {name}?", { name })} yes={T("Block")} onYes={block}><Icon n="ban" size={16} /></ConfirmButton>
                  </>
                )}
              </div>
            )}
            {self && (
              <div className="mcard-acts">
                <a className="ghost" href="#settings/account" onClick={() => { onClose(); window.dispatchEvent(new Event("mn:panel-away")); }}><Icon n="settings" size={16} /> {T("Edit your profile and what this card shows")}</a>
              </div>
            )}
            {err && <p className="note bad">{err}</p>}
            {!crewKey && c.trades && <CardTrades r={c.trades} />}
            {(c.recent || []).length > 0 && (
              <div className="mcard-recent">
                <h4>{T("Recent")}</h4>
                {c.recent.map((r, i) => <div key={i} className="mcard-post"><Rich text={r.body} at={r.created_at} /> <span className="m">{ago(r.created_at)}</span></div>)}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
