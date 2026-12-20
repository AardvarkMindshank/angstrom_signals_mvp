// 🔗 A message with its mentions drawn as live pills (8 Dec 2026; lib/mentions.js says what is picked up).
// Assets: logo, name in bold, today's move (or the move since posting, for a post more than a day old).
// Tides: the latest reading and the week's change. Calendar: when, in Bangkok time. App words: the one-line meaning.
import React, { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";
import { catalog, parse, assetFigures, tideFigures, marketFigures, nextEvent, sinceMove, TERM_LINE, nameOf } from "../lib/mentions.js";
import { lang } from "../lib/i18n.js";
import { assetHref, CfIcon } from "./Search.jsx";
import { cfOf, cfPrice } from "../lib/markets.js";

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
  const name = nameOf(a);
  const cf = cfOf(a.key);
  const tip = [a.name === a.symbol ? a.name : `${a.name} (${a.symbol})`, row && row.price ? (cf ? cfPrice(cf, row.price) : money(row.price)) : "",
    since != null ? T("{move} since {day}, today {today}", { move: pctTxt(since), day: day(at), today: pctTxt(row && row.change) }) : row && row.change != null ? T("today {move}", { move: pctTxt(row.change) }) : ""].filter(Boolean).join(" · ");
  return (
    <a className="mention asset" href={assetHref(a.key)} title={tip}>
      {cf ? <CfIcon icon={cf.icon} size={16} className="mlogo" /> : row && row.logo && !bad ? <img src={row.logo} alt="" width="16" height="16" onError={() => setBad(true)} /> : <span className="mlogo">{(a.symbol || "?").slice(0, 1)}</span>}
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

// A market from Snapshot's overview: the words as written, today's move (the move since, for an older post).
const MARKET_NAME = { spx: "S&P 500", ndx: "Nasdaq 100", dji: "Dow Jones", ftse: "FTSE 100", dax: "DAX", n225: "Nikkei 225", hsi: "Hang Seng",
  gold: "Gold", oil: "Oil (WTI)", dxy: "US dollar", vix: "VIX", us10y: "US 10-year" };
function MarketPill({ m, mk, at }) {
  const it = (mk && mk.items && mk.items[m.id]) || null;
  const readAt = (it && it.at) || (mk && mk.at) || null;   // a reading kept from an earlier refresh has its own time
  const yieldy = m.id === "us10y";
  const old = at && Date.now() - Date.parse(at) > 24 * 3600e3;
  const since = old && it && !yieldy ? sinceMove({ closes: it.spark, price: it.value, closesAt: readAt ? readAt * 1000 : null }, at, false) : null;
  const move = since != null ? since : it ? it.change : null;
  const txt = move == null ? "" : yieldy ? `${move > 0 ? "+" : move < 0 ? "−" : ""}${Math.abs(move).toFixed(2)} ${T("pts")}` : pctTxt(move);
  const val = !it ? "" : m.id === "us10y" ? `${it.value.toFixed(2)}%` : m.id === "gold" || m.id === "oil" ? money(it.value) : Math.round(it.value).toLocaleString("en-US");
  const tip = [MARKET_NAME[m.id], val, since != null ? T("{move} since {day}, today {today}", { move: pctTxt(since), day: day(at), today: pctTxt(it.change) }) : it && it.change != null ? T("today {move}", { move: txt }) : "",
    readAt ? T("as of {day}", { day: when(new Date(readAt * 1000).toISOString()) }) : ""].filter(Boolean).join(" · ");
  return (
    <a className="mention market" href="#snapshot" title={tip}>
      <Icon n="chart-line" size={14} /><b>{m.text}</b>{txt && <span className={"mv " + tone(m.id === "vix" ? -move : move)}>{txt}{since != null ? ` ${T("since")}` : ""}</span>}
    </a>
  );
}

function EventPill({ m, ev }) {
  return (
    <a className="mention event" href="#tides" title={ev ? `${ev.reference || ""} · ${when(ev.at)} ${T("Bangkok time")}` : T("Rocks ahead")}>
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
  const [rows, setRows] = useState({}), [tides, setTides] = useState({}), [evs, setEvs] = useState({}), [mk, setMk] = useState(null);
  useEffect(() => {
    let live = true;
    if (keys.length) assetFigures(keys).then((r) => live && setRows(r));
    if (parts.some((p) => p.kind === "tide")) tideFigures().then((t) => live && setTides(t));
    if (parts.some((p) => p.kind === "market")) marketFigures().then((x) => live && setMk(x));
    parts.filter((p) => p.kind === "event").forEach((p) => nextEvent(p.id).then((e) => live && setEvs((x) => ({ ...x, [p.id]: e }))));
    return () => { live = false; };
  }, [parts]);
  if (parts.length === 1 && typeof parts[0] === "string") return parts[0];
  return parts.map((p, i) => (typeof p === "string" ? <React.Fragment key={i}>{p}</React.Fragment>
    : p.kind === "asset" ? <AssetPill key={i} m={p} row={rows[p.id]} at={at} />
      : p.kind === "tide" ? <TidePill key={i} m={p} cur={tides[p.id]} />
        : p.kind === "market" ? <MarketPill key={i} m={p} mk={mk} at={at} />
        : p.kind === "event" ? <EventPill key={i} m={p} ev={evs[p.id]} />
          : <TermPill key={i} m={p} />));
}
