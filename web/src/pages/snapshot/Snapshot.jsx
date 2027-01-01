import React, { useEffect, useRef, useState } from "react";
import { sentStep } from "../../lib/sentiment.js";
import { trendTone, toneColour, lineChange } from "../../lib/trend.js";
import { T, lang } from "../../lib/i18n.js";
import { call, whyFailed, ServiceError } from "../../lib/service.js";
import { SUPABASE_URL, supabase } from "../../lib/supabase.js";
import { keepChoice } from "../../lib/account.js";
import { usd, signed, weekday, moment } from "../../lib/format.js";
import { assetHref, Logo } from "../../components/Search.jsx";
import Icon, { Arrow, Emo, Glyphs, Lead, plain, Tile } from "../../components/Icon.jsx";
import GettingStarted from "../../components/GettingStarted.jsx";
import Pill from "../../components/Pill.jsx";
import SentSpark from "../../components/SentSpark.jsx";
import { sentimentHistory } from "../../lib/sentimentHistory.js";
import { insightsOf, universe, watchlists } from "../../lib/assets.js";
import { compact } from "../../lib/format.js";
import { marketIcon } from "../../lib/markets.js";
import Failed from "../../components/Failed.jsx";
import { useRead } from "../../lib/store.js";

// 📸 Snapshot: where a member starts the day. The daily video and the two spoken briefings, the Tides card, what
// changed since the last visit, the two market moods, the highest and lowest Trend in your watchlist, your funnels and
// the markets strip. The data service works each part out as the classic page does (service/snapshot.py).
const MEDIA = (path) => `${SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/public/briefings/${path}`;
// What has been made so far ({} when nothing yet); a read that failed is thrown, never "on its way"
const made = (path) => fresh(path).then((r) => { if (r.ok) return r.json(); if (r.status === 400 || r.status === 404) return {}; throw new ServiceError(r.status, "media list"); }, () => { throw new ServiceError(0, "unreachable"); });
export const fresh = (path) => fetch(`${MEDIA(path)}?fresh=${Math.floor(Date.now() / 60000)}`, { cache: "no-store" });
export const versioned = (path, madeAt) => { const v = String(madeAt || "").replace(/\D/g, "").slice(0, 14); return v ? `${MEDIA(path)}?v=${v}` : MEDIA(path); };
export const clock = (s) => { s = Math.round(+s || 0); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
const rtone = (v) => (v == null ? "" : v >= 20 ? "good" : v <= -20 ? "bad" : "");
const newest = (meta) => Object.entries(meta || {}).filter(([, m]) => m && typeof m === "object").sort((a, b) => String(b[1].made_at || "").localeCompare(String(a[1].made_at || "")))[0];
const read = (k) => { try { return JSON.parse(sessionStorage.getItem(k)); } catch (e) { return null; } };
const keep = (k, v) => { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private window */ } };

export default function Snapshot({ account }) {
  const [snap, setSnap] = useState(() => { try { return JSON.parse(localStorage.getItem("mn_snap_last")); } catch (e) { return null; } });   // the last one seen, at once
  const [err, setErr] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    // The first look of a browser session keeps this visit as the "last visit" for next time, as the classic page
    // does; what changed is worked out once, against the visit before, and kept for the rest of the session.
    const first = !read("mn_snap_saved");
    const load = () => call(`/snapshot?lang=${lang}&save=${first ? "true" : "false"}`, { timeout: 45000 }).then((s) => {
      if (!live) return;
      if (first) { keep("mn_snap_saved", true); keep("mn_snap_changes", s.changes); }
      else { const c = read("mn_snap_changes"); if (c) s.changes = c; }
      setSnap(s);
      try { localStorage.setItem("mn_snap_last", JSON.stringify(s)); } catch (e) { /* full or private */ }
    }).then(() => live && setErr(null)).catch(async (e) => { const w = await whyFailed(e); if (live) setErr(w); });
    load();
    const timer = setInterval(() => { if (document.visibilityState === "visible") call(`/snapshot?lang=${lang}`).then((s) => { if (!live) return; const c = read("mn_snap_changes"); if (c) s.changes = c; setSnap(s); setErr(null); }).catch((e) => console.warn("Snapshot kept as it was:", e.message)); }, 5 * 60000);
    return () => { live = false; clearInterval(timer); };
  }, [round]);

  // ↘️ The daily video's size, dragged from its corner and kept on this device (6 Dec 2026): a share of the row's
  // width. Up to 60% the other two columns share what's left; beyond that the video takes the row and they sit below.
  const [vf, setVf] = useState(() => { try { const v = Number(localStorage.getItem("mn_snap_video")); return v >= 0.25 && v <= 1 ? v : null; } catch (e) { return null; } });
  const top = useRef(null);
  const sizeVideo = (f) => { setVf(f); try { if (f == null) localStorage.removeItem("mn_snap_video"); else localStorage.setItem("mn_snap_video", String(f)); } catch (e) { /* private window */ } };
  const wide = vf != null && vf > 0.6;
  const topStyle = vf == null ? undefined : wide ? { "--vidmax": `${Math.round(vf * 100)}%` }
    : { gridTemplateColumns: `minmax(0, ${vf}fr) minmax(0, ${(1 - vf) / 2}fr) minmax(0, ${(1 - vf) / 2}fr)` };

  return (
    <div className="page qsnap">
      <h1 className="ptitle"><Tile n="camera" size={22} /> {T("Snapshot")}</h1>
      <Bulletin />
      <GettingStarted account={account} />
      <div className={"snaptop" + (wide ? " vidwide" : "")} ref={top} style={topStyle}>
        <Video account={account} size={{ box: top, f: vf, set: sizeVideo }} />
        <div className="snapcol">
          <Outlook />
          <Passage account={account} />
        </div>
        {snap ? <Tides card={snap.tides} /> : <div className="empty" style={{ minHeight: 240 }}>{err ? "" : T("Loading…")}</div>}
      </div>
      {err && <Failed what={snap ? T("Snapshot couldn't be read again, so this is the last one.") : T("Snapshot couldn't be read.")} why={err} again={() => setRound((n) => n + 1)} />}
      {snap && (
        <>
          <Changes c={snap.changes} />
          {snap.moods && snap.moods.length > 0 && <div className="snapgrid">{snap.moods.map((m) => <Mood key={m.key} m={m} />)}</div>}
          <Extremes x={snap.extremes} trade={snap.trade} />
          <Funnels tiles={snap.funnels} />
          <Markets m={snap.markets} />
          {(!snap.trade || snap.trade.crypto) && <Sectors />}
        </>
      )}
    </div>
  );
}

// ---- 🎬 the daily video, and the once-a-day pop-up ---------------------------------------------------------------

export function Video({ account, day: chosen, size }) {
  const [text, setText] = useState(null);
  const [pop, setPop] = useState(false);
  // 🏮 Shore Leave, the Sunday video on commodities and currencies (27 Dec 2026): a second tab in the same box, there all
  // week until the next one. The tab picked is kept for the member. tubes: each day's YouTube ids.
  const [shores, setShores] = useState(undefined);        // {Sunday: its Shore Leave}; undefined until known
  const [tubes, setTubes] = useState({});
  const [tab, setTab] = useState(() => ((account && account.settings) || {}).video_tab === "shore" ? "shore" : "daily");
  const pick = (k) => { setTab(k); if (!chosen) keepChoice({ video_tab: k }); };
  useEffect(() => {
    // the daily video never waits more than 2 seconds for it; a late answer still brings the tabs
    const late = setTimeout(() => setShores((s) => s || {}), 2000);
    fresh("video/shore.json").then((r) => (r.ok ? r.json() : null)).then((s) => setShores(s || {})).catch(() => setShores({})).finally(() => clearTimeout(late));
    fresh("video/youtube.json").then((r) => (r.ok ? r.json() : {})).then((y) => setTubes(y || {})).catch(() => {});
  }, []);
  const { data: meta, why, again } = useRead(() => made("video/videos.json"), []);
  const top = meta ? (chosen ? (meta[chosen] && typeof meta[chosen] === "object" ? [chosen, meta[chosen]] : null) : newest(meta)) : null;
  const day = top ? top[0] : "", m = top ? top[1] : {};
  const urls = day ? { land: versioned(`video/${day}_land.mp4`, m.made_at), port: versioned(`video/${day}_port.mp4`, m.made_at),
    lp: versioned(`video/${day}_land.jpg`, m.made_at), pp: versioned(`video/${day}_port.jpg`, m.made_at) } : null;
  // Once a day, the first time the app opens after the new video is out (switch it off in ⚙️ Settings).
  useEffect(() => {
    if (!day || chosen || navigator.webdriver) return;
    const settings = (account && account.settings) || {};
    if (settings.daily_video_auto === false) return;
    let seen = ""; try { seen = localStorage.getItem("mn_dv_seen") || ""; } catch (e) { /* private window */ }
    if (seen === day || settings.daily_video_seen === day) return;
    setPop(true);
    try { localStorage.setItem("mn_dv_seen", day); } catch (e) { /* private window */ }
    keepChoice({ daily_video_seen: day });
  }, [day]);
  const isDay = (d) => /^\d{4}-\d\d-\d\d$/.test(d || "") && !isNaN(new Date(d));
  const whole = (s, d) => s && s.day === d && isDay(s.day) && isDay(s.end);
  const sundays = Object.keys(shores || {}).filter((d) => whole(shores[d], d)).sort();
  const sunday = chosen || sundays[sundays.length - 1], shore = sundays.includes(sunday) ? shores[sunday] : null;
  const popup = pop && urls && <VideoPop urls={urls} onClose={() => setPop(false)} />;
  if (shore && tab === "shore") return <ShoreLeave key={shore.day} shore={shore} size={size} tabs={<VideoTabs tab={tab} pick={pick} />} popup={popup} />;
  const tip = T("Today's markets in about two minutes, presented by the crew. It plays when you first open the app each day; switch that off in ⚙️ Settings. A summary of the app's readings, not advice.");
  return (
    <section className="media">
      <div className="mhead" title={tip}><b><Icon n="clapperboard" /> {T("Daily video")}</b>{day && <span className="m">{T("{day} · {who} · {length}", { day: weekday(day), who: T(String(m.presenter || "")), length: clock(m.seconds) })}</span>}{!day && meta === undefined && <span className="m">&nbsp;</span>}</div>
      {(shore || (shores === undefined && !chosen)) && <VideoTabs tab={tab} pick={pick} waiting={!shore} />}
      {meta === undefined && why ? <Failed what={T("The daily video couldn't be read.")} why={why} again={again} /> : meta === undefined || shores === undefined ? <><div className="empty dvwait">{T("Loading…")}</div><div className="dvfoot" style={{ visibility: "hidden" }}><ReadIt text="" load={() => {}} /></div></>
        : !urls ? <p className="sub">{chosen ? T("None for this day.") : T("The first video is on its way.")}</p> : (
          <>
            <div className="dv">
              <video className="land" controls playsInline preload="none" poster={urls.lp}><source src={urls.land} type="video/mp4" /></video>
              <video className="port" controls playsInline preload="none" poster={urls.pp}><source src={urls.port} type="video/mp4" /></video>
              {size && <Grip size={size} />}
            </div>
            <div className="dvfoot">
              <ReadIt text={text} load={() => fresh(`video/${day}.txt`).then((r) => (r.ok ? r.text() : "")).then(setText).catch(() => setText(""))} />
              <OnYouTube ids={tubes[day]} />
            </div>
          </>
        )}
      {popup}
    </section>
  );
}

// waiting: the row keeps its place, unseen, until it is known whether there is a Shore Leave, so nothing jumps.
function VideoTabs({ tab, pick, waiting }) {
  return (
    <div className="seg dvtabs" style={waiting ? { visibility: "hidden" } : undefined} role="tablist" aria-label={T("Videos")}>
      {[["daily", T("Daily video"), T("Today's markets, every morning")], ["shore", T("Shore Leave"), T("Commodities and currencies, every Sunday")]].map(([k, l, about]) => (
        <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} title={about} onClick={() => pick(k)}>{l}</button>))}
    </div>
  );
}

// The video on YouTube: the tall Short on a phone, the wide one elsewhere.
function OnYouTube({ ids }) {
  const ok = (v) => /^[A-Za-z0-9_-]{11}$/.test(v || "");
  if (!ids || !ok(ids.wide) || !ok(ids.tall)) return null;
  const phone = window.matchMedia("(max-width: 640px)").matches;
  return <a className="linkish ontube" target="_blank" rel="noopener noreferrer"
    href={phone ? `https://www.youtube.com/shorts/${ids.tall}` : `https://www.youtube.com/watch?v=${ids.wide}`}>{T("Watch on YouTube")}</a>;
}

function ShoreLeave({ shore: s, size, tabs, popup }) {
  const [text, setText] = useState(null);
  const file = (end) => versioned(`video/shore-${s.day}_${end}`, s.made_at);
  const tip = T("The week in commodities and currencies, presented by the crew on Sundays. A summary of prices and headlines, not advice.");
  return (
    <section className="media">
      <div className="mhead" title={tip}><b><Icon n="clapperboard" /> {T("Shore Leave")}</b><span className="m">{T("{day} · prices from {end} · {length}",
        { day: weekday(s.day), end: weekday(s.end), length: clock(s.seconds) })}</span></div>
      {tabs}
      <div className="dv">
        <video className="land" controls playsInline preload="none" poster={file("land.jpg")}><source src={file("land.mp4")} type="video/mp4" /></video>
        <video className="port" controls playsInline preload="none" poster={file("port.jpg")}><source src={file("port.mp4")} type="video/mp4" /></video>
        {size && <Grip size={size} />}
      </div>
      <div className="dvfoot">
        <ReadIt text={text} load={() => fresh(`video/shore-${s.day}.json`).then((r) => (r.ok ? r.json() : {}))
          .then((j) => setText(Object.entries(j.texts || {}).filter(([k]) => k !== "intro" && k !== "close").map(([, v]) => v).join("\n\n"))).catch(() => setText(""))} />
        <OnYouTube ids={s.youtube} />
      </div>
      {popup}
    </section>
  );
}

export function VideoPop({ urls, onClose }) {
  const v = useRef(null);
  const phone = window.matchMedia("(max-width: 640px)").matches;
  useEffect(() => {
    const k = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    const el = v.current; if (el) el.play().catch(() => { /* the browser wants a tap first: the controls are there */ });
    return () => window.removeEventListener("keydown", k);
  }, []);
  return (
    <div className="dvpop" role="dialog" aria-modal="true" aria-label={T("Daily video")} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="dvbox">
        <button type="button" className="ghost icon dvclose" onClick={onClose} aria-label={T("Close")}><Icon n="x" /></button>
        <video ref={v} controls playsInline autoPlay poster={phone ? urls.pp : urls.lp} onEnded={onClose}><source src={phone ? urls.port : urls.land} type="video/mp4" /></video>
      </div>
    </div>
  );
}

// The corner grip: drag to make the video bigger or smaller; double-click for the usual size.
function Grip({ size }) {
  const down = (e) => {
    const box = size.box.current, video = e.currentTarget.parentElement;
    if (!box || !video) return;
    e.preventDefault();
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (err) { /* older browser */ }
    const W = box.clientWidth - (size.f != null && size.f > 0.6 ? 0 : 2 * (parseFloat(getComputedStyle(box).columnGap) || 0)), x0 = e.clientX, w0 = video.getBoundingClientRect().width;
    let f = size.f;
    const move = (ev) => { f = Math.max(0.25, Math.min(1, (w0 + ev.clientX - x0) / W)); size.set(Math.round(f * 100) / 100); };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
  };
  return <span className="dvgrip" onPointerDown={down} onDoubleClick={() => size.set(null)} role="separator" aria-orientation="vertical"
    title={T("Drag to make the video bigger or smaller (double-click for the usual size)")} aria-label={T("Drag to make the video bigger or smaller (double-click for the usual size)")} />;
}

function ReadIt({ text, load, start = false }) {
  const [open, setOpen] = useState(start);
  return (
    <div className={"readit" + (open ? " open" : "")}>
      <button type="button" className="linkish" aria-expanded={open} onClick={() => { if (!open && text == null) load(); setOpen(!open); }}><Icon n="scroll-text" size={16} /> {T("Read it")} <Icon n={open ? "chevron-up" : "chevron-down"} size={14} /></button>
      {open && <div className="readtext">{text == null ? T("Loading…") : text || T("Not available.")}</div>}
    </div>
  );
}

// ---- 🌍 the Morning Outlook and 🧭 your Passage Plan --------------------------------------------------------------

const EDITION = () => ({ east: T("Asia & Europe edition"), west: T("Americas edition") });

export function Outlook({ day: chosen }) {
  const { data: meta, why, again } = useRead(() => made("general/episodes.json"), []);
  const [text, setText] = useState(null);
  const [edition, setEdition] = useState(null);
  
  useEffect(() => { setText(null); setEdition(null); }, [chosen]);
  const ofDay = chosen && meta ? Object.entries(meta).filter(([k, m]) => m && typeof m === "object" && k.slice(0, 10) === chosen)
    .sort((a, b) => String(b[1].made_at || "").localeCompare(String(a[1].made_at || ""))) : [];
  const top = meta ? (chosen ? (ofDay.find(([k]) => k === edition) || ofDay[0] || null) : newest(meta)) : null;
  const tip = T("The same for everyone, twice a day: the Asia & Europe edition just after the US close, and the Americas edition before the New York morning. You always get the newest, which is the one made for your morning. The main markets, the top five coins, the Tide and the week's events. A summary of the app's readings, not advice.");
  return (
    <section className="media">
      <div className="mhead" title={tip}><b><Icon n="globe" /> {T("Morning Outlook")}</b>
        {top && <span className="m">{T("{day} · {edition} · {length}", { day: weekday(top[0].slice(0, 10)), edition: EDITION()[top[0].slice(11)] || "", length: clock(top[1].seconds) })}</span>}</div>
      {meta === undefined ? (why ? <Failed what={T("The Morning Outlook couldn't be read.")} why={why} again={again} /> : <p className="sub">{T("Loading…")}</p>) : !top ? <p className="sub">{chosen ? T("None for this day.") : T("The first edition is on its way.")}</p> : (
        <>
          {ofDay.length > 1 && <div className="seg" style={{ marginBottom: 8, width: "fit-content" }}>{ofDay.map(([k]) => <button key={k} type="button" className={top[0] === k ? "on" : ""} onClick={() => { setEdition(k); setText(null); }}>{EDITION()[k.slice(11)] || k.slice(11)}</button>)}</div>}
          <audio key={top[0]} controls preload="none" src={versioned(`general/${top[0]}.mp3`, top[1].made_at)} />
          <ReadIt text={text} load={() => fresh(`general/${top[0]}.txt`).then((r) => (r.ok ? r.text() : "")).then(setText).catch(() => setText(""))} />
        </>
      )}
    </section>
  );
}

export function Passage({ account, day: chosen, written }) {
  const pro = ["pro", "elite"].includes(account && account.plan);
  const b = ((account && account.settings) || {}).briefing || {};
  const { data: meta, why, again } = useRead(() => (pro && b.token ? made(`${b.token}/episodes.json`) : Promise.resolve({})), []);
  const [text, setText] = useState(null);
  useEffect(() => { setText(null); }, [chosen]);
  const top = meta ? (chosen ? (Object.entries(meta).filter(([k, m]) => m && typeof m === "object" && k.slice(0, 10) === chosen)
    .sort((a, b) => String(b[1].made_at || "").localeCompare(String(a[1].made_at || "")))[0] || null) : newest(meta)) : null;
  const tip = T("Today's AI Passage Plan for your own watchlist and funnels, read aloud: the same plan you can read in the 📓 Logbook. It is ready each day an hour before your daily summary's time; set the time, time zone and voice in 🔔 Notifications.");
  return (
    <section className="media">
      <div className="mhead" title={tip}><b><Icon n="compass" /> {T("Your Passage Plan")}</b>
        {top && <span className="m">{T("{day} · {length}", { day: weekday(top[0].slice(0, 10)), length: clock(top[1].seconds) })}</span>}</div>
      {!pro ? <p className="sub">{T("Written and spoken for your own watchlist and funnels each morning. Comes with Pro.")}</p>
        : meta === undefined && !written ? (why ? <Failed what={T("Your Passage Plan couldn't be read.")} why={why} again={again} /> : <p className="sub">{T("Loading…")}</p>)
        : !top && !written ? <p className="sub">{chosen ? T("None for this day.") : T("Not made yet today. It is made ready each morning.")}</p> : (
          <>
            {top && <audio key={top[0]} controls preload="none" src={versioned(`${b.token}/${top[0]}.mp3`, top[1].made_at)} />}
            {written ? <ReadIt text={written} load={() => {}} start={!window.matchMedia("(max-width: 640px)").matches} />
              : <ReadIt text={text} load={() => fresh(`${b.token}/${top[0]}.txt`).then((r) => (r.ok ? r.text() : "")).then(setText).catch(() => setText(""))} />}
          </>
        )}
    </section>
  );
}

// ---- 🌊 Tides ---------------------------------------------------------------------------------------------------------

function Tides({ card }) {
  if (!card) return <section className="tidecard"><div className="kick"><Icon n="waves-horizontal" size={16} /> {T("Tides")}</div><p className="sub">{T("Tides has not got enough data yet.")}</p></section>;
  const arrow = { in: "↗", out: "↘" }[card.label] || "↔";
  const tip = T("🌊 Tides: the macro picture (money and rates, safe havens, growth and credit, rotation), what it means for crypto and equity longs, and the next scheduled event. Click to open the Tides panel. A description, not a forecast.");
  return (
    <a className={"tidecard " + card.label} href="#tides" title={tip}>
      <div className="kick"><span><Icon n="waves-horizontal" size={16} /> {T("Tides")}</span><span className="topen">{T("Open Tides ›")}</span></div>
      <div className="tidehead"><span className="tarrow"><Arrow a={arrow} size={26} /></span><div><div className="tname">{plain(card.name)}</div><div className="m">{card.plain}{card.held ? ` · ${card.held}` : ""}</div></div></div>
      {card.tiles.length > 0 && <div className="ttiles">{card.tiles.map((x) => <div key={x.k}><div className="m"><Lead text={x.k} size={14} /></div><b>{x.v}</b><div className="m">{x.sub}</div></div>)}</div>}
      {card.winds.map((w) => <div key={w.name} className="twind"><Emo e={w.icon} /> {plain(w.name)}: <b className={w.wind === "tailwind" ? "good" : w.wind === "headwind" ? "bad" : ""}>{w.word}</b>{w.drivers && <span className="m"> · {w.drivers}</span>}</div>)}
      {card.event && <div className="tevent"><span><Emo e={card.event.icon} /></span><span><b>{plain(card.event.name)}</b><span className="m"> · {card.event.when}</span></span></div>}
    </a>
  );
}

// ---- what changed since your last visit ------------------------------------------------------------------------------

function Changes({ c }) {
  if (!c) return null;
  return (
    <section className="card">
      <h2>{T("What changed")}</h2>
      {!c.seen ? <p className="sub">{T("Changes show here from your next visit.")}</p> : (
        <>
          {!c.crossings.length && <p className="sub">{T("No Trend reading crossed a colour border you alert on since your last visit.")}</p>}
          <div className="changes">{c.crossings.map((x) => <Change key={x.pick} x={x} />)}</div>
          {c.moves.length > 0 && <><div className="rowtitle" style={{ marginTop: 18 }}>{T("Largest moves")}</div><div className="changes">{c.moves.map((x) => <Change key={x.pick} x={x} />)}</div></>}
        </>
      )}
    </section>
  );
}

function Spark({ values, width = 84, height = 24, invert }) {
  const pts = (values || []).filter((v) => v != null && isFinite(v));
  if (pts.length < 2) return null;
  const lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1, last = pts.length - 1;
  const path = pts.map((v, i) => `${(2 + (width - 4) * i / last).toFixed(1)},${(2 + (height - 4) * (1 - (v - lo) / span)).toFixed(1)}`).join(" ");
  const tone = trendTone(lineChange(pts), invert) || (pts[last] >= pts[0] !== !!invert ? "good" : "bad");
  return <svg className="spark" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden="true"><polyline fill="none" stroke={toneColour(tone)} strokeWidth="1.5" strokeLinejoin="round" vectorEffect="non-scaling-stroke" points={path} /></svg>;
}

function Change({ x }) {
  const days = x.next_earnings ? Math.round((new Date(x.next_earnings + "T00:00:00Z") - new Date(new Date().toISOString().slice(0, 10) + "T00:00:00Z")) / 864e5) : null;
  const near = !x.crossed && x.now > 0 && 20 - x.now > 0 && 20 - x.now <= 5 ? [20 - x.now, "+20"] : !x.crossed && x.now < 0 && x.now + 20 > 0 && x.now + 20 <= 5 ? [x.now + 20, "−20"] : null;
  const sym = { symbol: x.symbol };
  return (
    <a className="change" href={assetHref(x.pick, "chart")}>
      <div className="cname"><Logo a={sym} src={x.logo} size={24} /><div><b className={x.delta > 0 ? "good" : x.delta < 0 ? "bad" : ""}>{x.title}</b><div className="m">{x.detail}</div></div></div>
      <div className="cctx">
        <span className="rpair" title={T("📈 Trend reading at your last visit, and now (-100 to +100)")}><Pill v={x.was} /><span className="m">→</span><Pill v={x.now} /></span>
        {x.price != null && <span className="cprice">{usd(x.price)} {x.change_1d != null && <span className={x.change_1d > 0.05 ? "good" : x.change_1d < -0.05 ? "bad" : "m"} title={x.type === "Crypto" ? T("Change over the last 24 hours") : T("Change since the previous daily close")}>{x.change_1d > 0.05 ? "▲" : x.change_1d < -0.05 ? "▼" : ""} {Math.abs(x.change_1d).toFixed(1)}%</span>}</span>}
        <span title={x.line && x.line.length > 2 ? (x.line_span === "24h" ? T("Price over the last 24 hours") : T("Price in the latest session")) + (x.line_at ? " · " + T("as of") + " " + new Date(x.line_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "") : T("Price over the last 7 days")}><Spark values={x.line && x.line.length > 2 ? x.line : x.closes} width={64} height={20} /></span>
        {days != null && days >= 0 && days <= 14 && <span className="tag" title={T("Earnings report {when} ({date})", { when: days === 0 ? T("today") : days === 1 ? T("tomorrow") : T("in {n} days", { n: days }), date: x.next_earnings })}><Icon n="calendar" size={14} /> {days === 0 ? T("today") : days === 1 ? T("tomorrow") : T("in {n} days", { n: days })}</span>}
        {x.mood != null && <Pill v={x.mood} kind="sent" title={T("Headline sentiment for this asset, -100 to +100")} />}
        {near && <span className="tag" title={T("{gap} points from your Trend alert line ({line})", { gap: near[0].toFixed(1), line: near[1] })}><Icon n="target" size={14} /> {T("{gap} pts from your alert at {line}", { gap: Math.round(near[0]), line: near[1] })}</span>}
      </div>
    </a>
  );
}

// ---- the market moods ---------------------------------------------------------------------------------------------------

function Mood({ m }) {
  const c = m.crowd || {};
  const [hist, setHist] = useState(null);
  useEffect(() => { let live = true; sentimentHistory([m.key], 8).then((h) => live && setHist(h[m.key] || [])).catch(() => {}); return () => { live = false; }; }, [m.key]);
  return (
    <a className="card mood moodlink" href={`#mood/${m.key}`} title={T("Open {label} sentiment", { label: m.label })}>
      <div className="rowtitle"><Lead text={m.label} /></div>
      <div className="moodrow">
        <div className="moodfig"><div className="moodpill"><Pill v={m.score} kind="sent" size="huge" />{hist && <SentSpark points={hist} w={84} h={34} />}</div><div className={"m stext " + sentStep(m.score)}>{m.score == null ? T("Not scored yet") : m.coverage}</div></div>
        {m.summary && <p className="moodtext">{m.summary}</p>}
      </div>
      {(c.up || c.down || c.alt_count) ? <div className="m" style={{ marginTop: 8 }} title={T("Members who agree and disagree with this reading")}><Icon n="thumbs-up" size={14} /> {c.up || 0} · <Icon n="thumbs-down" size={14} /> {c.down || 0}{c.alt_count ? ` · ${T("members' own score {s} (from {n} members)", { s: signed(c.alt_avg), n: c.alt_count })}` : ""}</div> : null}
    </a>
  );
}

// ---- highest and lowest Trend --------------------------------------------------------------------------------------------

function Extremes({ x, trade }) {
  const cards = [["crypto", "coins", T("Crypto · highest and lowest Trend in your watchlist")], ["equity", "landmark", T("Equities · highest and lowest Trend in your watchlist")]]
    .filter(([k]) => trade && trade[k]);
  if (!cards.length) return null;
  const row = (icon, word, r) => !r ? null : (
    <a className="xrow" href={assetHref(r.pick, "chart")} title={T("Open {name} on the chart", { name: r.symbol })}>
      <span><Icon n={icon} size={16} /></span><span className="m xw">{word}</span><Logo a={{ symbol: r.symbol }} src={r.logo} size={22} /><b className="xn">{r.symbol}</b>
      <Pill v={r.trend} title={T("Trend reading, -100 to +100: where price sits against its longer averages. A description, not a forecast.")}>{r.trend >= 0 ? "▲" : "▼"} Trend {signed(r.trend)}</Pill>
    </a>
  );
  return (
    <div className="snapgrid">
      {cards.map(([k, ic, title]) => (
        <section key={k} className="card">
          <div className="rowtitle"><Icon n={ic} size={16} /> {title}</div>
          {!x[k] ? <p className="sub">{T("No readings yet: add assets to your watchlist in ⚙️ Settings.")}</p> : <>{row("trending-up", T("Highest"), x[k].top)}{row("trending-down", T("Lowest"), x[k].bottom)}</>}
        </section>
      ))}
    </div>
  );
}

// ---- 🔻 your funnels ----------------------------------------------------------------------------------------------------

function Funnels({ tiles }) {
  const [open, setOpen] = useState(null);
  if (!tiles) return null;
  const MARK = { crypto: <><Icon n="coins" size={14} /> {T("Crypto")}</>, equity: <><Icon n="landmark" size={14} /> {T("Equities")}</>,
    commodity: <><Icon n={marketIcon("commodity")} size={14} /> {T("Commodities")}</>, forex: <><Icon n={marketIcon("forex")} size={14} /> {T("Forex")}</> };
  const DIR = { long: T("longs"), short: T("shorts") };
  return (
    <section className="card">
      <h2><Icon n="funnel" /> {T("🔻 Your funnels")}</h2>
      {!tiles.length ? <p className="sub">{T("None yet: a funnel narrows the market down in stages by itself, to a short list of Candidates.")} <a className="linkish" href="#canvas/funnels">{T("Make one in Canvas ›")}</a></p> : (
        <div className="ftiles">
          {tiles.map((f) => (
            <div key={f.id} className="ftile">
              <div className="m">{MARK[f.market] || f.market} · {DIR[f.direction] || f.direction}{f.paused ? <> · <Icon n="pause" size={14} /> {T("paused")}</> : ""}</div>
              <div className="fname">{f.name}</div>
              <div className="fnums">
                <button type="button" className="linkish" onClick={() => setOpen(open === f.id ? null : f.id)} aria-expanded={open === f.id} title={f.candidate_names.length ? T("Candidates now: {names}.", { names: f.candidate_names.join(", ") }) : T("No Candidates right now.")}>
                  <Icon n="circle-check" size={16} /> <b>{f.candidates}</b> {f.candidates === 1 ? T("Candidate") : T("Candidates")}</button>
                <span><Icon n="flag" size={16} /> <b>{f.flagged}</b> <span className="m">{T("Flagged")}</span></span>
                {f.new.length > 0 && <span className="good" title={T("New Candidates since your last visit: {names}", { names: f.new.join(", ") })}>＋{T("{n} new", { n: f.new.length })}</span>}
                {f.gone.length > 0 && <span className="m" title={T("No longer Candidates since your last visit: {names}", { names: f.gone.join(", ") })}>{T("{n} dropped out", { n: f.gone.length })}</span>}
                {!f.new.length && !f.gone.length && f.seen && <span className="m">{T("no change")}</span>}
              </div>
              <div className="m" style={{ marginTop: 6 }}><Glyphs text={f.line} size={14} /></div>
              {f.checked_close && <div className="m fasof" title={f.next_close ? T("Next check after the {when} close.", { when: moment(f.next_close) }) : ""}>{T("As of the {when} close", { when: moment(f.checked_close) })}{f.market_closed ? " · " + T("market closed") : ""}</div>}
              {open === f.id && f.candidate_keys.length > 0 && <div className="fcands">{f.candidate_keys.map((k, i) => <a key={k} className="tag" href={assetHref(k, "chart")}>{f.candidate_names[i]}</a>)}</div>}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

// ---- 🌍 the markets strip ------------------------------------------------------------------------------------------------

// Cards that open an asset page (20 Dec 2026, agreed with Angus): Bitcoin, Ether, gold and oil open their own page;
// the three US indexes open the fund that tracks them (an index itself can't be traded). A card links only when
// MarketNavi has data for that asset, so a link never lands on an empty page; the rest look plainly not clickable.
const OPENS = { btc: "Crypto|bitcoin", eth: "Crypto|ethereum", gold: "Stock|GC=F", oil: "Stock|CL=F",
  spx: "Stock|SPY", ndx: "Stock|QQQ", dji: "Stock|DIA" };
const FUND = () => ({ spx: T("Opens SPY, a fund that tracks the S&P 500. Its price is about a tenth of the index level, but it moves with it."),
  ndx: T("Opens QQQ, a fund that tracks the Nasdaq 100. Its price is not the index level, but it moves with it."),
  dji: T("Opens DIA, a fund that tracks the Dow Jones Industrial Average. Its price is about a hundredth of the index level, but it moves with it.") });

// Which of those assets have data, checked once per visit (just the keys), so the links don't appear late on return.
let haveCache = null;
const haveAssets = () => (haveCache ||= supabase.from("asset_market").select("asset_key").in("asset_key", Object.values(OPENS))
  .then((r) => { if (r.error) throw r.error; return Object.fromEntries((r.data || []).map((x) => [x.asset_key, true])); }).catch(() => { haveCache = null; return {}; }));

function Markets({ m }) {
  const [have, setHave] = useState({});
  const [info, setInfo] = useState(null);
  useEffect(() => { let live = true; haveAssets().then((r) => live && setHave(r)); return () => { live = false; }; }, []);
  useEffect(() => { if (!info) return; const esc = (e) => { if (e.key === "Escape") setInfo(null); }; window.addEventListener("keydown", esc); return () => window.removeEventListener("keydown", esc); }, [info]);
  if (!m || !m.cards || !m.cards.length) return null;
  const fund = FUND();
  // Opening a card's explanation can close another group's panel above it; keep the tapped card still under the finger.
  const pick = (e, key) => {
    const el = e.currentTarget.closest(".mktc"), was = el.getBoundingClientRect().top;
    setInfo(info === key ? null : key);
    requestAnimationFrame(() => { const d = el.getBoundingClientRect().top - was; if (Math.abs(d) > 1) window.scrollBy(0, d); });
  };
  const shown = info && m.cards.find((c) => c.key === info);
  return (
    <section className="card">
      <h2><Icon n="globe" /> {T("Markets")}</h2>
      <p className="sub">{T("Tap ⓘ for what a card measures. Cards marked › open that asset. The same for everyone and refreshed about every 15 minutes. Stock and futures prices can be up to about 15 minutes late. Gold and oil are futures prices, so they can differ a little from your broker's price.")}</p>
      <div className="mkt">
        {m.groups.map(([g, heading]) => {
          const cards = m.cards.filter((c) => c.group === g);
          if (!cards.length) return null;
          return (
            <div key={g} className="mktg" style={{ flex: `${cards.length} 1 ${cards.length * 150}px` }}>
              <div className="rowtitle"><Lead text={heading} /></div>
              <div className="mktcards">
                {cards.map((c) => {
                  const to = OPENS[c.key] && have[OPENS[c.key]] ? OPENS[c.key] : null;
                  const tip = [c.hint, to && fund[c.key]].filter(Boolean).join(" ");
                  return (
                    <div key={c.key} className={"mktc" + (to ? " go" : "")}>
                      <div className="m mktl">
                        {c.open != null && <i className={"dot" + (c.open ? " on" : "")} title={c.place_state} />}
                        {to ? <a className="mkta" href={assetHref(to)} title={fund[c.key] || T("Open {label}", { label: c.label })}>{c.label}<span className="mktgo" aria-hidden="true">›</span></a> : <span className="mktn">{c.label}</span>}
                        {tip && <button type="button" className="mkti" aria-label={T("What {label} measures", { label: c.label })} aria-expanded={info === c.key} title={tip} onClick={(e) => pick(e, c.key)}>ⓘ</button>}
                      </div>
                      <div className="mktv"><b>{c.value}</b>{c.change && <span className={c.tone === "up" ? "good" : c.tone === "down" ? "bad" : "m"}>{c.rising == null ? "" : c.rising ? "▲ " : "▼ "}{c.change.replace(/^[+-]/, c.rising == null ? "$&" : "")}</span>}{c.change && c.span && <span className="m" title={T("Change over the last 24 hours")}> {T("24h")}</span>}</div>
                      {c.word && <div className="m">{c.word}</div>}
                      {c.spark && c.spark.length > 1 && <div className="mksp" title={c.spark.length >= 20 ? T("Daily closes over the last 30 days, coloured by the 30-day direction. The change shown above is since the previous close (the last 24 hours for crypto).") : undefined}><Spark values={c.spark} invert={c.invert} />{c.spark.length >= 20 && <span className="m">{T("30 days")}</span>}</div>}
                    </div>
                  );
                })}
              </div>
              {shown && shown.group === g && <div className="mktinfo" role="status"><span><b>{shown.label}</b> · {[shown.hint, OPENS[shown.key] && have[OPENS[shown.key]] && fund[shown.key]].filter(Boolean).join(" ")}</span><button type="button" className="ghost icon" onClick={() => setInfo(null)} aria-label={T("Close")}><Icon n="x" size={16} /></button></div>}
            </div>
          );
        })}
      </div>
    </section>
  );
}

// 🧭 Crypto sectors (6 Dec 2026, mock-up 3 of "New asset insights"): where crypto money moved today, sector by
// sector, against Bitcoin; which sectors led or lagged over the week; and the coins most searched for on CoinGecko.
// The worker refreshes it every 30 minutes (asset_insights.market, kept as "market:crypto").
const secTone = (v) => (v == null ? "flat" : v >= 5 ? "up3" : v >= 2 ? "up2" : v > 0.5 ? "up1" : v <= -8 ? "dn3" : v <= -4 ? "dn2" : v < -0.5 ? "dn1" : "flat");
const sgn = (v, d = 1) => { if (v == null) return "—"; const r = Number(v.toFixed(d)); return (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r).toFixed(d); };
export function Sectors({ data }) {
  const [m, setM] = useState(data || null);
  const [known, setKnown] = useState({});
  const [mine, setMine] = useState({});
  useEffect(() => {
    let live = true;
    if (!data) insightsOf("market:crypto").then((x) => live && setM(x));
    universe().then((u) => live && setKnown(Object.fromEntries(u.filter((a) => a.kind === "crypto").map((a) => [a.id, a.key])))).catch(() => {});
    watchlists().then((w) => live && setMine(w.crypto || {})).catch(() => {});
    return () => { live = false; };
  }, []);
  // A sector's value can jump when CoinGecko adds coins to it (6 Dec 2026: RWA "+76.9%" in a day): beyond ±25% in a
  // day (or ±40% in a week) the change is shown as not comparable rather than as a move.
  const odd = (v, lim) => v != null && Math.abs(v) > lim;
  const secs = ((m && m.sectors) || []).filter((x) => x.market_cap && x.change_24h != null).slice(0, 8);
  if (secs.length < 4) return null;
  const btc = m.btc_24h, btc7 = m.btc_7d;
  const lead = btc7 == null ? [] : secs.filter((x) => x.change_7d != null && !odd(x.change_7d, 40) && x.id !== "stablecoins")
    .map((x) => ({ ...x, vs: x.change_7d - btc7 })).sort((a, b) => b.vs - a.vs);
  const shown = lead.length > 4 ? [...lead.slice(0, 2), ...lead.slice(-2)] : lead;
  const peak = Math.max(1, ...shown.map((x) => Math.abs(x.vs)));
  const best = secs.filter((x) => x.id !== "stablecoins" && !odd(x.change_24h, 25)).sort((a, b) => b.change_24h - a.change_24h)[0];
  return (
    <section className="card">
      <h2><Icon n="coins" /> {T("Where crypto money moved today")}</h2>
      <p className="sub">{T("Each tile is a sector, the biggest first, coloured by its 24-hour change.")}{btc != null ? " " + T("Bitcoin {p}% over the same 24 hours.", { p: sgn(btc) }) : ""} {T("Updated {when}.", { when: moment(m.at || m.checked_at) })}</p>
      <div className="secgrid">
        {secs.map((x, i) => (
          <div key={x.id} className={"sectile " + (odd(x.change_24h, 25) ? "flat" : secTone(x.change_24h)) + (i === 0 ? " big" : i === 1 ? " wide" : "")}
            title={odd(x.change_24h, 25) ? T("{name}: market value {v}. Its list of coins changed in the last 24 hours, so the change isn't a like-for-like move.", { name: x.name, v: compact(x.market_cap) }) : T("{name}: market value {v}, {p}% in 24 hours", { name: x.name, v: compact(x.market_cap), p: sgn(x.change_24h) }) + (x === best && btc != null && x.change_24h - btc > 1 ? " " + T("The best sector today: {a}% against Bitcoin's {b}%, so {p} percentage points better.", { a: sgn(x.change_24h), b: sgn(btc), p: (x.change_24h - btc).toFixed(1) }) : "")}>
            <b>{x.name}</b><span>{odd(x.change_24h, 25) ? "—" : sgn(x.change_24h) + "%"}</span>
            <i>{compact(x.market_cap)}{x === best && btc != null && x.change_24h - btc > 1 ? " · " + T("{p} pts ahead of Bitcoin", { p: (x.change_24h - btc).toFixed(1) }) : ""}</i>
          </div>
        ))}
      </div>
      <div className="secsplit">
        {shown.length >= 2 && (
          <div className="incard">
            <div className="inrow"><b>{T("Leading and lagging, last 7 days")}</b><span className="lbl">{T("vs Bitcoin")}</span></div>
            <div className="seclead">
              {shown.map((x) => (
                <React.Fragment key={x.id}>
                  <span>{x.name}</span>
                  <div className="secbar"><i className={x.vs >= 0 ? "up" : "dn"} style={{ width: (Math.abs(x.vs) / peak) * 48 + "%" }} /></div>
                  <b className={x.vs >= 0 ? "good" : "bad"}>{sgn(x.vs)}</b>
                </React.Fragment>
              ))}
            </div>
            <span className="inp">{T("Points ahead of or behind Bitcoin over the week. A sector pulling ahead while Bitcoin falls is where money is rotating to.")}</span>
          </div>
        )}
        {(m.trending || []).length > 0 && (
          <div className="sectrend">
            <b>{T("Trending searches")}</b>
            <div>
              {m.trending.slice(0, 8).map((c) => {
                const body = <>{c.symbol} {c.change_24h != null && <span className={c.change_24h >= 0 ? "good" : "bad"}>{sgn(c.change_24h, 0)}%</span>}</>;
                const cls = "secchip" + (mine[c.id] ? " mine" : "");
                return known[c.id] ? <a key={c.id} className={cls} href={assetHref(known[c.id])} title={c.name}>{body}</a> : <span key={c.id} className={cls} title={c.name}>{body}</span>;
              })}
            </div>
            <span className="inp m">{T("The coins people search for most on CoinGecko right now. Coins MarketNavi follows open their page; one on your watchlist has a gold ring.")}</span>
          </div>
        )}
      </div>
    </section>
  );
}

// 📢 A breaking-news bulletin MarketNavi published in the last day (breaking_news.py; they publish themselves since 8 Dec 2026).
function Bulletin() {
  const [b, setB] = useState(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let live = true;
    const since = new Date(Date.now() - 864e5).toISOString();
    supabase.from("bulletins").select("id,title,summary,readings,sources,decided_at").eq("status", "published").gte("decided_at", since)
      .order("decided_at", { ascending: false }).limit(1).then(({ data }) => live && setB((data || [])[0] || null), () => {});
    return () => { live = false; };
  }, []);
  if (!b) return null;
  return (
    <section className="bulletin" aria-label={T("Breaking news")}>
      <div className="bulhead"><Icon n="megaphone" size={18} /><b>{T("Breaking news")}</b><span className="m">{T("A MarketNavi bulletin")}</span></div>
      <h2>{b.title}</h2>
      <p>{b.summary}</p>
      {b.readings && <p className="m">{b.readings}</p>}
      {(b.sources || []).length > 0 && <button type="button" className="linkish" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? T("Hide sources") : T("Sources ({n})", { n: b.sources.length })}</button>}
      {open && <ul className="m">{b.sources.map((x, i) => <li key={i}><a href={x.link} target="_blank" rel="noopener noreferrer">{x.title}</a> · {x.source}</li>)}</ul>}
    </section>
  );
}
