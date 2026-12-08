import React, { Suspense, lazy, useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { universe, parseKey } from "../../lib/assets.js";
import { listen } from "../../lib/screen.js";

const Pro = lazy(() => import("../asset/pro/Pro.jsx"));
const Ripples = lazy(() => import("../ripples/Ripples.jsx"));

// 🖥️ A pop-out screen: the Pro chart or Ripples alone, with no menus, for a second monitor. A chart screen follows the
// asset opened in the main window unless its link button is switched off (see lib/screen.js).
export default function Screen({ kind, start, account }) {
  const [key, setKey] = useState(start || "");
  const [follow, setFollow] = useState(true);
  const [meta, setMeta] = useState(null);
  const [full, setFull] = useState(!!document.fullscreenElement);

  useEffect(() => { if (start) setKey(start); }, [start]);
  useEffect(() => {
    if (kind !== "chart" || !follow) return undefined;
    return listen((k) => {
      if (!parseKey(k)) return;
      setKey(k);
      try { window.history.replaceState(null, "", `#screen/chart/${encodeURIComponent(k)}`); } catch (e) { /* older browser */ }
    });
  }, [kind, follow]);
  useEffect(() => { if (kind === "chart" && key) universe().then((u) => setMeta(u.find((a) => a.key === key) || null)).catch(() => setMeta(null)); }, [kind, key]);
  useEffect(() => {
    const f = () => setFull(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", f); return () => document.removeEventListener("fullscreenchange", f);
  }, []);

  const who = kind === "chart" ? parseKey(key) : null;
  const crypto = who && who.kind === "crypto";
  const name = (meta && meta.name) || (who ? who.id : "");
  const symbol = (meta && meta.symbol) || (who ? who.id.toUpperCase() : "");
  const title = crypto ? name : `${name} (${symbol})`;
  useEffect(() => { document.title = kind === "chart" ? `${symbol} · MarketNavi` : `${T("Ripples")} · MarketNavi`; }, [kind, symbol]);
  const toggleFull = () => {
    try { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen(); } catch (e) { /* not allowed here */ }
  };

  return (
    <div className={"screen" + (kind === "ripples" ? " dark" : "")}>
      <header className="screenbar">
        <img src={`${import.meta.env.BASE_URL}logo.png?v=b2`} alt="MarketNavi" width="24" height="24" />
        <b>{kind === "chart" ? title : T("Ripples")}</b>
        {kind === "chart" && <span className="m">{T("Pro")}</span>}
        <span className="grow" />
        {kind === "chart" && (
          <button type="button" className={"ghost bordered" + (follow ? " on" : "")} aria-pressed={follow} onClick={() => setFollow(!follow)}
            title={T("When this is on, the chart switches to whichever asset you open in the main window.")}>
            <Icon n="link" size={15} /> {T("Follow the main window")}</button>
        )}
        <button type="button" className="ghost icon" onClick={toggleFull} title={full ? T("Exit full screen") : T("Full screen")} aria-label={full ? T("Exit full screen") : T("Full screen")}>
          <Icon n={full ? "minimize-2" : "maximize-2"} size={17} /></button>
      </header>
      <main className="screenmain">
        <Suspense fallback={<div className="empty" style={{ height: 520 }}>{T("Loading…")}</div>}>
          {kind === "chart" ? (who ? <Pro key={key} assetKey={key} who={who} title={title} account={account} />
            : <div className="empty">{T("That asset isn't one MarketNavi follows.")}</div>)
            : kind === "ripples" ? <Ripples screen q={start} /> : <div className="empty">{T("That asset isn't one MarketNavi follows.")}</div>}
        </Suspense>
      </main>
    </div>
  );
}
