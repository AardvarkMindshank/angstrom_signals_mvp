import React, { useEffect, useState } from "react";
import { T, lang, noEmoji } from "../../lib/i18n.js";
import Icon, { Tile } from "../../components/Icon.jsx";
import Markdown from "../../components/Markdown.jsx";
import { showAgain } from "../../components/GettingStarted.jsx";
import Feedback from "./Feedback.jsx";
import About from "./About.jsx";
import { Player, helpData } from "../../components/VideoPlayer.jsx";
import { useSwitch, linkProps } from "../../components/Switch.jsx";

// 📖 Help and guides: the topics down the left (as Settings), each the same explanation the classic app gives, in
// the member's language (web/scripts/help.py writes them at build time), and the training videos.
// The topics' icons (named in web/scripts/help.py), listed so web/scripts/icons.py copies them.
export const HELP_ICONS = ["mail", "life-buoy", "info", "file-text", "lock", "triangle-exclamation-point", "receipt", "external-link", "message-square-text", "lightbulb", "image", "rocket", "trending-up", "chart-column", "newspaper", "waves-horizontal", "puzzle", "funnel", "bell", "message-circle", "clapperboard", "radio"];
const load = helpData;

export default function Help({ topic, account }) {
  const [d, setD] = useState(null);
  const [video, setVideo] = useState(null);
  const [shown, go, pending] = useSwitch(topic || "start");     // ⚡ the topic lights up at once (before the early return)
  useEffect(() => { load().then(setD); }, []);
  if (!d) return <div className="page"><div className="empty" style={{ height: 300 }}>{T("Loading…")}</div></div>;
  const all = [...d.topics, { key: "videos", title: T("Training videos"), icon: "clapperboard" }, { key: "feedback", title: T("Feedback"), icon: "message-square-text" }, { key: "about", title: T("About"), icon: "info" }];
  const on = all.some((x) => x.key === topic) ? topic : "start";
  const cur = all.find((x) => x.key === on);
  return (
    <div className="settings help">
      <nav className="snav" aria-label={T("Help and guides")}>
        <h1>{T("Help and guides")}</h1>
        {all.map((x) => (
          <a key={x.key} {...linkProps(x.key, `help/${x.key}`, go)} className={(all.some((y) => y.key === shown) ? shown : on) === x.key ? "on" : ""} aria-current={on === x.key ? "page" : undefined}>
            <Tile n={x.icon} size={17} /> {noEmoji(x.title)}
          </a>
        ))}
      </nav>
      <div className={"sbody" + (pending ? " switching" : "")}>
        <h2 className="helph"><Tile n={cur.icon} size={18} /> {noEmoji(cur.title)}</h2>
        {on === "about" ? <About /> : on === "feedback" ? <Feedback /> : on === "videos" ? <Videos series={d.videos} play={setVideo} />
          : cur.blocks.map((b, i) => <Markdown key={i} text={b} />)}
        {on === "start" && (
          <button type="button" className="ghost bordered" onClick={async () => { await showAgain(account); window.location.hash = "snapshot"; window.location.reload(); }}
            title={T("Brings back the checklist at the top of the page.")}><Icon n="rocket" size={16} /> {T("🚀 Show the getting-started checklist")}</button>
        )}
        {!["feedback", "about"].includes(on) && <p className="sub">{T("Descriptive readings, not financial advice.")}</p>}
      </div>
      {video && <Player video={video} series={d.videos} onClose={() => setVideo(null)} onPick={setVideo} />}
    </div>
  );
}

function Videos({ series, play }) {
  return (
    <>
      <p className="sub">{T("Short videos with captions, about a minute or two each. Recorded in the classic app, so some screens look different, but the ideas are the same.")}</p>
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

