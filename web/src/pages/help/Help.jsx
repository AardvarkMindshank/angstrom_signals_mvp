import React, { useEffect, useState } from "react";
import { T, lang, noEmoji } from "../../lib/i18n.js";
import Icon, { Tile } from "../../components/Icon.jsx";
import Markdown from "../../components/Markdown.jsx";
import { showAgain } from "../../components/GettingStarted.jsx";
import Feedback from "./Feedback.jsx";
import { Player, helpData } from "../../components/VideoPlayer.jsx";
import { useSwitch, linkProps } from "../../components/Switch.jsx";
import { SUPABASE_URL } from "../../lib/supabase.js";

// 📖 Help and guides: the topics down the left (as Settings), each the same explanation the classic app gives, in
// the member's language (web/scripts/help.py writes them at build time), and the training videos.
// The topics' icons (named in web/scripts/help.py), listed so web/scripts/icons.py copies them.
export const HELP_ICONS = ["mail", "life-buoy", "info", "file-text", "lock", "triangle-exclamation-point", "receipt", "external-link", "message-square-text", "lightbulb", "image", "rocket", "trending-up", "chart-column", "newspaper", "waves-horizontal", "puzzle", "funnel", "bell", "message-circle", "clapperboard", "radio", "camera", "search", "play", "sparkles"];
const load = helpData;

export default function Help({ topic, account }) {
  const [d, setD] = useState(null);
  const [video, setVideo] = useState(null);
  const [shown, go, pending] = useSwitch(topic || "start");     // ⚡ the topic lights up at once (before the early return)
  useEffect(() => { load().then(setD); }, []);
  // About moved to Settings › About & release notes (10 Dec 2026); old #help/about links go there
  useEffect(() => { if (topic === "about") window.location.replace("#settings/about"); }, [topic]);
  if (!d) return <div className="page"><div className="empty" style={{ height: 300 }}>{T("Loading…")}</div></div>;
  const all = [...d.topics, { key: "videos", title: T("Training videos"), icon: "clapperboard" }, { key: "feedback", title: T("Feedback"), icon: "message-square-text" }];
  const on = all.some((x) => x.key === topic) ? topic : "start";
  const cur = all.find((x) => x.key === on);
  return (
    <div className="settings help">
      <nav className="snav" aria-label={T("Help and guides")}>
        <h1>{T("Help and guides")}</h1>
        {/* Feedback: on desktop and tablet the tab on the left edge; on a phone, first here (10 Dec 2026) */}
        <a {...linkProps("feedback", "help/feedback", go)} className={"fbfirst" + (on === "feedback" ? " on" : "")}>
          <Tile n="message-square-text" size={17} /> {T("Send feedback")}
        </a>
        {all.filter((x) => x.key !== "feedback").map((x) => (
          <a key={x.key} {...linkProps(x.key, `help/${x.key}`, go)} className={(all.some((y) => y.key === shown) ? shown : on) === x.key ? "on" : ""} aria-current={on === x.key ? "page" : undefined}>
            <Tile n={x.icon} size={17} /> {noEmoji(x.title)}
          </a>
        ))}
      </nav>
      <div className={"sbody" + (pending ? " switching" : "")}>
        {!cur.tabs && <h2 className="helph"><Tile n={cur.icon} size={18} /> {noEmoji(cur.title)}</h2>}
        {on === "feedback" ? <Feedback /> : on === "videos" ? <Videos series={d.videos} play={setVideo} />
          : cur.tabs ? <Topic key={on} t={cur} series={d.videos} play={setVideo} />
          : cur.blocks.map((b, i) => <Markdown key={i} text={b} />)}
        {on === "start" && (
          <button type="button" className="ghost bordered" onClick={async () => { await showAgain(account); window.location.hash = "snapshot"; window.location.reload(); }}
            title={T("Brings back the checklist at the top of the page.")}><Icon n="rocket" size={16} /> {T("🚀 Show the getting-started checklist")}</button>
        )}
        {on !== "feedback" && <p className="sub">{T("Descriptive readings, not financial advice.")}</p>}
      </div>
      {video && <Player video={video} series={d.videos} onClose={() => setVideo(null)} onPick={setVideo} />}
    </div>
  );
}

// 📖 Help v2 (10 Dec 2026; mock-up "Help rework mock-up", approved): one line on what it is and its video, then tabs of
// three short points, a screenshot of that part of the app (taken by video/help_shots.js, day or night, desktop or
// phone) and a little more under "More detail"; the old long text under "The full guide".
const SHOT = (id, night, phone) => `${SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/public/briefings/help/shots/${id}_${night ? "night" : "day"}_${phone ? "phone" : "desktop"}.jpg`;
const findVideo = (series, slug) => { for (const s of series || []) { const v = s.videos.find((x) => x.slug === slug); if (v) return { ...v, series: s.key }; } return null; };

const LINKS = () => ({ [T("Snapshot")]: "#snapshot", [T("Watchlists")]: "#signals/crypto", [T("Tides")]: "#tides", [T("Ripples")]: "#ripples",
  [T("Canvas")]: "#canvas", [T("Journal")]: "#journal", [T("Settings")]: "#settings", [T("Signal Groups")]: "#canvas/groups",
  [T("Signal Sets")]: "#canvas/sets", [T("Radar Scan")]: "#canvas/radar", [T("Funnels")]: "#canvas/funnels", [T("Soundings")]: "#canvas/soundings",
  [T("Daily log")]: "#journal/day", [T("Trade log")]: "#journal/trades", [T("Review")]: "#journal/review", [T("Market sentiment")]: "#mood/crypto",
  [T("Alerts & email")]: "#settings/alerts", [T("Training videos")]: "#help/videos" });

function Topic({ t, series, play }) {
  const [tab, setTab] = useState(0);
  const [noShot, setNoShot] = useState({});
  const cur = t.tabs[Math.min(tab, t.tabs.length - 1)];
  const video = findVideo(series, t.video);
  const tabVideo = cur.video && cur.video !== t.video ? findVideo(series, cur.video) : null;
  const night = document.documentElement.classList.contains("night");
  const phone = window.innerWidth < 700;
  return (
    <div className="hv2">
      <div className="hv2top">
        <div className="hv2lead">
          <h2><Tile n={t.icon} size={20} /> {noEmoji(t.title)}</h2>
          <p>{t.lead}</p>
          {t.open && <a className="linkish" href={`#${t.open}`}>{T("Open {name} →", { name: noEmoji(t.title) })}</a>}
        </div>
        {video && (
          <button type="button" className="hv2vid" onClick={() => play(video)} aria-label={T("Play the video: {title}", { title: video.title })}>
            <video src={`${video.url}#t=4`} preload="metadata" muted playsInline tabIndex={-1} aria-hidden="true" />
            <span className="hv2play" aria-hidden="true"><Icon n="play" size={22} /></span>
            <span className="hv2vt">{T("Watch: {title}", { title: video.title })} · {video.length}</span>
          </button>
        )}
      </div>
      <div className="hv2tabs" role="tablist">
        {t.tabs.map((x, i) => (
          <button key={x.key} type="button" role="tab" aria-selected={i === tab} className={i === tab ? "on" : ""} onClick={() => setTab(i)}>{x.title}</button>
        ))}
      </div>
      <div className="hv2body" role="tabpanel">
        <div className="hv2text">
          <ol className="hv2pts">{cur.points.map((p, i) => <li key={i}>{p}</li>)}</ol>
          {cur.more && <div className="hv2note"><Markdown text={cur.more} links={LINKS()} /></div>}
          {tabVideo && <button type="button" className="linkish hv2watch" onClick={() => play(tabVideo)}><Icon n="play" size={15} /> {T("Watch: {title}", { title: tabVideo.title })} · {tabVideo.length}</button>}
        </div>
        {!noShot[cur.shot] && (
          // Every tab's picture loads when the topic opens and stays in the page; a tab click only swaps which one shows,
          // so nothing reloads (10 Dec 2026).
          <figure className="hv2shot">
            {t.tabs.map((x) => x.shot && !noShot[x.shot] && (
              <img key={x.shot} src={SHOT(x.shot, night, phone)} alt={T("{tab}: a screenshot", { tab: x.title })}
                className={x.shot === cur.shot ? "on" : ""} aria-hidden={x.shot !== cur.shot}
                onError={() => setNoShot((m) => ({ ...m, [x.shot]: true }))} />
            ))}
          </figure>
        )}
      </div>
      {t.blocks && t.blocks.length > 0 && (
        <details className="hv2full"><summary>{T("The full guide")}</summary>{t.blocks.map((b, i) => <Markdown key={i} text={b} links={LINKS()} />)}</details>
      )}
    </div>
  );
}

function Videos({ series, play }) {
  return (
    <>
      <p className="sub">{T("Short videos with captions, a minute or two each, recorded in this app. Start with Getting started, then pick any series.")}</p>
      <div className="vgrid">
        {series.map((s) => (
          <section key={s.key} className="vseries">
            <div className="rowtitle">{s.name}</div>
            {s.videos.map((v) => (
              <button key={v.slug} type="button" className="vlink" onClick={() => play({ ...v, series: s.key })}>
                <Icon n="play" size={15} /> <span>{v.title}</span> <span className="m">{v.length}</span>
              </button>
            ))}
          </section>
        ))}
      </div>
    </>
  );
}

