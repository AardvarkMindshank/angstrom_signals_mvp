// 🔗 A message with its mentions drawn as live pills (8 Dec 2026; lib/mentions.js says what is picked up).
// Assets: logo, name in bold, today's move (or the move since posting, for a post more than a day old).
// Tides: the latest reading and the week's change. Calendar: when, in Bangkok time. App words: the one-line meaning.
import React, { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";
import { catalog, parse, assetFigures, tideFigures, nextEvent, sinceMove, TERM_LINE, nameOf } from "../lib/mentions.js";
import { lang } from "../lib/i18n.js";
import { assetHref } from "./Search.jsx";

let cat = null;
const useCatalog = () => {
  const [c, setC] = useState(cat);
  useEffect(() => { if (!cat) catalog().then((x) => { cat = x; setC(x); }); }, []);
  return c;
};

const BKK = { timeZone: "Asia/Bangkok" };
const day = (iso) => { try { return new Date(iso).toLocaleDateString(lang || undefined, { ...BKK, weekday: "short", day: "numeric", month: "short" }); } catch (e) { return ""; } };
const when = (iso) => { try { return `${day(iso)}, ${new Date(iso).toLocaleTimeString(lang || undefined, { ...BKK, hour: "2-digit", minute: "2-digit", hour12: false })}`; } catch (e) { return ""; } };
const pctTxt = (v) => (v == null || !isFinite(v) ? "" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v) >= 10 ? Math.abs(v).toFixed(0) : Math.abs(v).toFixed(1)}%`);
const tone = (v) => (v > 0 ? "up" : v < 0 ? "down" : "");
const money = (v) => (v == null ? "" : `$${v >= 1000 ? Math.round(v).toLocaleString("en-US") : v >= 1 ? v.toFixed(2) : v.toPrecision(3)}`);

function AssetPill({ m, row, at }) {
  const a = m.asset || {};
  const old = at && Date.now() - Date.parse(at) > 24 * 3600e3;
  const since = old ? sinceMove(row, at, a.kind === "crypto") : null;
  const move = since != null ? since : row ? row.change : null;
  const [bad, setBad] = useState(false);
  const name = m.index ? m.text : nameOf(a);     // "S&P 500" stays as written; its figures come from SPY
  const tip = [m.index ? T("{name}, followed through the {fund} fund", { name: m.text, fund: a.symbol }) : `${a.name} (${a.symbol})`, row && row.price ? money(row.price) : "",
    since != null ? T("{move} since {day}, today {today}", { move: pctTxt(since), day: day(at), today: pctTxt(row && row.change) }) : row && row.change != null ? T("today {move}", { move: pctTxt(row.change) }) : ""].filter(Boolean).join(" · ");
  return (
    <a className="mention asset" href={assetHref(a.key)} title={tip}>
      {row && row.logo && !bad ? <img src={row.logo} alt="" width="16" height="16" onError={() => setBad(true)} /> : <span className="mlogo">{(a.symbol || "?").slice(0, 1)}</span>}
      <b>{name || m.text}</b>
      {move != null && <span className={"mv " + tone(move)}>{pctTxt(move)}{since != null ? ` ${T("since")}` : ""}</span>}
    </a>
  );
}

const TIDE_VALUE = (k, c) => {
  if (!c || c.value == null) return "";
  if (k === "inflation") return T("{v}% a year", { v: c.value.toFixed(1) });
  if (k === "curve") return `${c.value > 0 ? "+" : ""}${c.value.toFixed(2)} ${T("pts")}`;
  if (k === "long_rates" || k === "short_rates") return `${c.value.toFixed(2)}%`;
  if (k === "gold" || k === "oil") return money(c.value);
  return c.value.toFixed(1);
};

function TidePill({ m, cur }) {
  const c = cur || {};
  const wk = c.unit === "%" ? c.change_7 : null;
  const tip = [c.name, TIDE_VALUE(m.id, c), wk != null ? T("{move} over the past week", { move: pctTxt(wk) }) : "", c.as_of ? T("as of {day}", { day: day(c.as_of) }) : ""].filter(Boolean).join(" · ");
  return (
    <a className="mention tide" href="#tides" title={tip || T("Tides")}>
      <Icon n="waves-horizontal" size={14} /><b>{m.text}</b>
      {wk != null ? <span className={"mv " + tone(wk)}>{pctTxt(wk)} {T("wk")}</span> : c.value != null && <span className="mv">{TIDE_VALUE(m.id, c)}</span>}
    </a>
  );
}

function EventPill({ m, ev }) {
  return (
    <a className="mention event" href="#tides" title={ev ? `${ev.reference || ""} · ${when(ev.at)} ${T("Bangkok time")}` : T("Storm warnings")}>
      <Icon n="calendar-days" size={14} /><b>{m.text}</b>{ev && <span className="mv">{when(ev.at)}</span>}
    </a>
  );
}

function TermPill({ m }) {
  const line = TERM_LINE()[m.id] || "";
  const topic = { Trend: "signals", Stretch: "signals", Flow: "signals", Sonar: "chart", Funnel: "funnels", Funnels: "funnels" }[m.id] || "start";
  return <a className="mention term" href={`#help/${topic}`} title={line}><b>{m.text}</b><Icon n="circle-question-mark" size={13} /></a>;
}

export default function Rich({ text, at }) {
  const c = useCatalog();
  const parts = React.useMemo(() => (c ? parse(String(text || ""), c) : [String(text || "")]), [c, text]);
  const keys = parts.filter((p) => p.kind === "asset").map((p) => p.id);
  const [rows, setRows] = useState({}), [tides, setTides] = useState({}), [evs, setEvs] = useState({});
  useEffect(() => {
    let live = true;
    if (keys.length) assetFigures(keys).then((r) => live && setRows(r));
    if (parts.some((p) => p.kind === "tide")) tideFigures().then((t) => live && setTides(t));
    parts.filter((p) => p.kind === "event").forEach((p) => nextEvent(p.id).then((e) => live && setEvs((x) => ({ ...x, [p.id]: e }))));
    return () => { live = false; };
  }, [parts]);
  if (parts.length === 1 && typeof parts[0] === "string") return parts[0];
  return parts.map((p, i) => (typeof p === "string" ? <React.Fragment key={i}>{p}</React.Fragment>
    : p.kind === "asset" ? <AssetPill key={i} m={p} row={rows[p.id]} at={at} />
      : p.kind === "tide" ? <TidePill key={i} m={p} cur={tides[p.id]} />
        : p.kind === "event" ? <EventPill key={i} m={p} ev={evs[p.id]} />
          : <TermPill key={i} m={p} />));
}
