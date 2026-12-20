// 🔗 While typing (8 Dec 2026): suggestions for the word being typed (assets the app tracks, Tides topics, calendar
// dates, app words), each with its live figure, and a preview of the message as it will post.
import React, { useEffect, useMemo, useState } from "react";
import Icon from "./Icon.jsx";
import Rich from "./Rich.jsx";
import { T } from "../lib/i18n.js";
import { universe, match } from "../lib/assets.js";
import { catalog, parse, assetFigures, nameOf } from "../lib/mentions.js";

let list = null;
const OTHER = [["S&P 500", "market"], ["Nasdaq 100", "market"], ["Dow Jones", "market"], ["FTSE 100", "market"], ["DAX", "market"],
  ["Nikkei 225", "market"], ["Hang Seng", "market"], ["gold", "market"], ["oil", "market"], ["the dollar", "market"], ["VIX", "market"],
  ["bond yields", "market"], ["inflation", "tide"], ["yield curve", "tide"], ["Fed decision", "event"], ["CPI day", "event"], ["PPI", "event"], ["jobs report", "event"],
  ["Trend", "term"], ["Stretch", "term"], ["Flow", "term"], ["Sonar", "term"], ["Funnel", "term"]];

// The word at the end of what's typed, and what it could be.
export function Suggest({ value, onPick }) {
  const [all, setAll] = useState(list || []);
  useEffect(() => { if (!list) universe().then((l) => { list = l; setAll(l); }).catch(() => {}); }, []);
  const word = (/(^|\s)(\$?[\w.&-]{2,})$/.exec(value || "") || [])[2] || "";
  const q = word.replace(/^\$/, "");
  const assets = useMemo(() => (q.length >= 2 ? match(all, q, new Set(), word.startsWith("$") ? 5 : 3) : []), [all, q]);
  const others = useMemo(() => (q.length >= 2 && !word.startsWith("$") ? OTHER.filter(([w]) => w.toLowerCase().startsWith(q.toLowerCase())).slice(0, 2) : []), [q]);
  const [moves, setMoves] = useState({});
  useEffect(() => { let live = true; if (assets.length) assetFigures(assets.map((a) => a.key)).then((r) => live && setMoves(r)); return () => { live = false; }; }, [assets]);
  if (!assets.length && !others.length) return null;
  const put = (text) => onPick(value.slice(0, value.length - word.length) + text + " ");
  const pct = (v) => (v == null ? "" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}%`);
  return (
    <div className="msuggest" role="listbox" aria-label={T("Suggested")}>
      {assets.map((a) => { const r = moves[a.key]; return (
        <button key={a.key} type="button" role="option" aria-selected="false" onMouseDown={(e) => e.preventDefault()} onClick={() => put("$" + String(a.symbol).toUpperCase())}>
          {r && r.logo ? <img src={r.logo} alt="" width="22" height="22" /> : <span className="mlogo big">{String(a.symbol || "?").slice(0, 1)}</span>}
          <span className="mname"><b>{nameOf(a)}</b> <span className="m">{String(a.symbol).toUpperCase()} · {a.kind === "crypto" ? T("crypto") : a.kind === "commodity" ? T("Commodity") : a.kind === "forex" ? T("Forex") : T("share")}</span></span>
          {r && r.change != null && <span className={"mv " + (r.change > 0 ? "up" : r.change < 0 ? "down" : "")}>{pct(r.change)}</span>}
        </button>); })}
      {others.map(([w, kind]) => (
        <button key={w} type="button" role="option" aria-selected="false" onMouseDown={(e) => e.preventDefault()} onClick={() => put(w)}>
          <span className="mlogo big"><Icon n={kind === "market" ? "chart-line" : kind === "tide" ? "waves-horizontal" : kind === "event" ? "calendar-days" : "circle-question-mark"} size={14} /></span>
          <span className="mname"><b>{w}</b> <span className="m">{kind === "market" ? T("Snapshot") : kind === "tide" ? T("Tides") : kind === "event" ? T("Rocks ahead") : T("Help")}</span></span>
        </button>))}
    </div>
  );
}

// How the message will look, shown only when it names something.
export function Preview({ value }) {
  const [cat, setCat] = useState(null);
  useEffect(() => { catalog().then(setCat); }, []);
  const has = cat && value && parse(value, cat).some((p) => typeof p !== "string");
  if (!has) return null;
  return (
    <div className="mpreview"><span className="m">{T("Preview, as it will post")}</span><div><Rich text={value} /></div></div>
  );
}
