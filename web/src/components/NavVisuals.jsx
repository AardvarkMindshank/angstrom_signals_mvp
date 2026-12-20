import React, { useEffect, useState } from "react";
import Icon, { Arrow, Emo, plain } from "./Icon.jsx";
import { T, lang } from "../lib/i18n.js";
import { asset, universe, readingsHistory } from "../lib/assets.js";
import { assetSets, call } from "../lib/service.js";
import { price, signed, dayMonth } from "../lib/format.js";
import { assetHref } from "./Search.jsx";
import Pill from "./Pill.jsx";
import { trendTone, toneColour, lineChange, scoreTone } from "../lib/trend.js";

// 📊 Pictures in the AI Navigator's answers (29 Nov 2026). The Navigator only chooses what to show, with a tag on a line
// of its own; the app draws it from its own stored data, so every number in a picture is the app's, never typed by the AI:
//   [[asset Crypto|bitcoin]]                     the asset's card: price, day's move, Trend, Stretch, Flow, news mood
//   [[chart Stock|AAPL 90]]                      the price over the last 90 days (30 to 500)
//   [[compare trend Crypto|bitcoin Stock|NVDA]]  one reading side by side (trend, stretch, flow or sentiment)
//   [[history flow Crypto|solana 120]]           a reading over the last days (30 to 365)
//   [[sets Crypto|bitcoin]]                      the person's own Sets on the asset, as on its Sets tab
//   [[tide]]                                     the Tides card
export const TAG = /^\s*\[\[(asset|chart|compare|history|sets|tide)\b([^\]]*)\]\]\s*$/i;
const READ = { trend: () => T("Trend"), stretch: () => T("Stretch"), flow: () => T("Flow"), sentiment: () => T("News sentiment") };

// "crypto|BTC" or "Stock|aapl" → "Crypto|BTC" / "Stock|AAPL" (stock tickers are upper case, coin ids lower case)
export function normKey(raw) {
  const m = /^(crypto|stock|equity)\|(.+)$/i.exec(String(raw || "").trim());
  if (!m) return null;
  return /^crypto$/i.test(m[1]) ? `Crypto|${m[2].toLowerCase()}` : `Stock|${m[2].toUpperCase()}`;
}
export function parseTag(line) {
  const m = TAG.exec(line || "");
  if (!m) return null;
  const words = m[2].trim().split(/\s+/).filter(Boolean);
  const kind = m[1].toLowerCase();
  const keys = words.map(normKey).filter(Boolean);
  const num = words.map(Number).find((n) => Number.isFinite(n) && n > 0);
  const reading = words.map((w) => w.toLowerCase()).find((w) => READ[w]);
  return { kind, keys, days: num, reading };
}

const mood = (s) => (s == null ? null : Math.round((Number(s) - 50) * 2));
const toneOf = (v) => (v == null ? "" : v >= 20 ? "good" : v <= -20 ? "bad" : "");
const nameOf = async (key) => { try { const u = await universe(); const a = u.find((x) => x.key === key); return a ? { symbol: a.symbol, name: a.name } : null; } catch (e) { return null; } };
const reading = (row, which) => {
  if (!row) return null;
  if (which === "sentiment") return mood(row.sentiment_score);
  const f = (row.readings && row.readings.fields) || {};
  return f[which] ?? null;
};

// A bar from −100 to +100, filled from the middle.
function Bar({ v }) {
  const w = v == null ? 0 : Math.min(50, Math.abs(v) / 2);
  return (
    <span className="nvbar" aria-hidden="true">
      <span className="nvmid" />
      {v != null && <span className={"nvfill " + (v >= 0 ? "up" : "down")} style={v >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />}
    </span>
  );
}

function useRows(keys) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    let live = true;
    Promise.all(keys.map((k) => Promise.all([asset(k).catch(() => null), nameOf(k)]))).then((got) => live && setRows(got.map(([row, nm], i) => ({ key: keys[i], row, nm }))));
    return () => { live = false; };
  }, [keys.join(",")]);
  return rows;
}

function Shell({ children, href, label }) {
  return (
    <div className="nvcard">
      {children}
      {href && <a className="linkish nvopen" href={href}>{label || T("Open")} ›</a>}
    </div>
  );
}
const Wait = () => <div className="nvcard m">{T("Loading…")}</div>;
const Gone = () => <div className="nvcard m">{T("MarketNavi has no data for this asset yet.")}</div>;

function Spark({ closes, h = 54 }) {
  const c = closes.filter((x) => x != null);
  if (c.length < 2) return null;
  const lo = Math.min(...c), hi = Math.max(...c), span = hi - lo || 1;
  const pts = c.map((v, i) => `${((i / (c.length - 1)) * 300).toFixed(1)},${(h - 4 - ((v - lo) / span) * (h - 8)).toFixed(1)}`).join(" ");
  return <svg className="nvspark" viewBox={`0 0 300 ${h}`} preserveAspectRatio="none" aria-hidden="true"><polyline points={pts} fill="none" stroke={toneColour(trendTone(lineChange(c)))} strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" /></svg>;
}

function AssetCard({ k }) {
  const rows = useRows([k]);
  if (!rows) return <Wait />;
  const { row, nm } = rows[0];
  if (!row) return <Gone />;
  const f = (row.readings && row.readings.fields) || {};
  const bars = row.prices || [];
  const last = f.latest_price ?? (bars[bars.length - 1] || {}).c;
  const day = f.change_1d;
  const sym = (nm && nm.symbol) || k.split("|")[1];
  return (
    <Shell href={assetHref(k, "readings")} label={T("Open {symbol}", { symbol: sym })}>
      <div className="nvhead">
        {row.logo_url && <img src={row.logo_url} alt="" width="26" height="26" />}
        <span className="nvname"><b>{sym}</b>{nm && nm.name && <span className="m"> {nm.name}</span>}</span>
        <span className="nvprice"><b>{price(last)}</b>{day != null && <span className={day >= 0 ? "good" : "bad"}> {signed(day)}%</span>}</span>
      </div>
      <Spark closes={bars.slice(-60).map((b) => b.c)} h={40} />
      <div className="nvrows">
        {["trend", "stretch", "flow", "sentiment"].map((w) => {
          const v = reading(row, w);
          return <div key={w} className="nvrow"><span>{READ[w]()}</span><Bar v={v} /><Pill v={v} kind={w === "sentiment" ? "sent" : "read"} size="sm" /></div>;
        })}
      </div>
    </Shell>
  );
}

function PriceChart({ k, days }) {
  const rows = useRows([k]);
  if (!rows) return <Wait />;
  const { row, nm } = rows[0];
  if (!row || !(row.prices || []).length) return <Gone />;
  const n = Math.min(500, Math.max(30, days || 90));
  const bars = row.prices.slice(-n);
  const first = bars[0].c, last = bars[bars.length - 1].c, ch = first ? ((last - first) / first) * 100 : null;
  const sym = (nm && nm.symbol) || k.split("|")[1];
  return (
    <Shell href={assetHref(k, "chart")} label={T("Open the chart")}>
      <div className="nvhead"><span className="nvname"><b>{sym}</b> <span className="m">{T("last {n} days", { n: bars.length })}</span></span>
        <span className="nvprice"><b>{price(last)}</b>{ch != null && <span className={ch >= 0 ? "good" : "bad"}> {signed(ch)}%</span>}</span></div>
      <Spark closes={bars.map((b) => b.c)} h={90} />
      <div className="nvaxis m"><span>{dayMonth(bars[0].t)}</span><span>{dayMonth(bars[bars.length - 1].t)}</span></div>
    </Shell>
  );
}

function Compare({ keys, which }) {
  const rows = useRows(keys);
  const w = which || "trend";
  if (!rows) return <Wait />;
  return (
    <Shell>
      <div className="nvhead"><span className="nvname"><b>{READ[w]()}</b> <span className="m">{T("from −100 to +100")}</span></span></div>
      <div className="nvrows">
        {rows.map(({ key, row, nm }) => {
          const v = reading(row, w);
          return <a key={key} className="nvrow" href={assetHref(key, "readings")}><span>{(nm && nm.symbol) || key.split("|")[1]}</span><Bar v={v} /><Pill v={v} kind={w === "sentiment" ? "sent" : "read"} size="sm" /></a>;
        })}
      </div>
    </Shell>
  );
}

function History({ k, which, days }) {
  const [hist, setHist] = useState(null), [nm, setNm] = useState(null);
  const w = which || "trend", n = Math.min(365, Math.max(30, days || 120));
  useEffect(() => { let live = true; readingsHistory(k, n).then((h) => live && setHist(h)).catch(() => live && setHist([])); nameOf(k).then((x) => live && setNm(x)); return () => { live = false; }; }, [k, n]);
  if (!hist) return <Wait />;
  const pts = hist.filter((h) => h[w] != null);
  if (pts.length < 2) return <Gone />;
  const H = 90, y = (v) => (H / 2 - (v / 100) * (H / 2 - 4)).toFixed(1);
  const line = pts.map((p, i) => `${((i / (pts.length - 1)) * 300).toFixed(1)},${y(p[w])}`).join(" ");
  const now = pts[pts.length - 1][w];
  return (
    <Shell href={assetHref(k, "readings")} label={T("Open the readings")}>
      <div className="nvhead"><span className="nvname"><b>{(nm && nm.symbol) || k.split("|")[1]}</b> <span className="m">{READ[w]()} · {T("last {n} days", { n })}</span></span>
        <span className="nvprice"><b className={toneOf(now)}>{signed(now)}</b></span></div>
      <svg className="nvspark" viewBox={`0 0 300 ${H}`} preserveAspectRatio="none" aria-hidden="true">
        <line x1="0" x2="300" y1={H / 2} y2={H / 2} stroke="var(--ang-border)" vectorEffect="non-scaling-stroke" />
        <polyline points={line} fill="none" stroke={toneColour(scoreTone(pts.map((p) => p[w])))} strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      </svg>
      <div className="nvaxis m"><span>{dayMonth(pts[0].day)}</span><span>{dayMonth(pts[pts.length - 1].day)}</span></div>
    </Shell>
  );
}

function SetsOn({ k }) {
  const [got, setGot] = useState(null), [nm, setNm] = useState(null);
  useEffect(() => { let live = true; assetSets(k).then((g) => live && setGot(g)).catch(() => live && setGot({ sets: [], err: true })); nameOf(k).then((x) => live && setNm(x)); return () => { live = false; }; }, [k]);
  const ANSWER = { yes: T("Yes"), no: T("No"), unknown: T("Not known yet") };
  if (!got) return <div className="nvcard m">{T("Checking your Sets… this can take up to a minute the first time.")}</div>;
  return (
    <Shell href={assetHref(k, "sets")} label={T("Open")}>
      <div className="nvhead"><span className="nvname"><b>{(nm && nm.symbol) || k.split("|")[1]}</b> <span className="m">{T("Your Sets on this asset")}</span></span></div>
      {got.err ? <p className="m">{T("Your Sets couldn't be checked just now. Please try again in a minute.")}</p>
        : !got.sets.length ? <p className="m">{T("You haven't made any Sets yet. Build one in Canvas › Signal Sets.")}</p> : (
          <div className="nvrows">{got.sets.slice(0, 8).map((x) => (
            <div key={x.id} className="nvrow nvset"><span>{x.name}</span><b className={x.answer === "yes" ? "good" : x.answer === "no" ? "bad" : "m"}>{ANSWER[x.answer] || "—"}</b></div>
          ))}</div>
        )}
    </Shell>
  );
}

function TideCard() {
  const [card, setCard] = useState(() => { try { return (JSON.parse(localStorage.getItem("mn_snap_last")) || {}).tides || null; } catch (e) { return null; } });
  useEffect(() => { if (!card) call(`/snapshot?lang=${lang}&save=false`, { timeout: 45000 }).then((s) => setCard((s && s.tides) || false)).catch(() => setCard(false)); }, []);
  if (card === null) return <Wait />;
  if (!card) return <div className="nvcard m">{T("Tides has not got enough data yet.")}</div>;
  const arrow = { in: "↗", out: "↘" }[card.label] || "↔";
  return (
    <Shell href="#tides" label={T("Tides")}>
      <div className="nvhead"><span className="tarrow"><Arrow a={arrow} size={22} /></span><span className="nvname"><b>{plain(card.name)}</b><span className="m"> {card.plain}</span></span></div>
      {(card.winds || []).map((w) => <div key={w.name} className="nvrow nvset"><span><Emo e={w.icon} /> {plain(w.name)}</span><b className={w.wind === "tailwind" ? "good" : w.wind === "headwind" ? "bad" : ""}>{w.word}</b></div>)}
    </Shell>
  );
}

export function Visual({ tag }) {
  const v = parseTag(tag);
  if (!v) return null;
  if (v.kind === "tide") return <TideCard />;
  if (!v.keys.length) return null;
  if (v.kind === "asset") return <>{v.keys.slice(0, 3).map((k) => <AssetCard key={k} k={k} />)}</>;
  if (v.kind === "chart") return <PriceChart k={v.keys[0]} days={v.days} />;
  if (v.kind === "compare") return <Compare keys={v.keys.slice(0, 8)} which={v.reading} />;
  if (v.kind === "history") return <History k={v.keys[0]} which={v.reading} days={v.days} />;
  if (v.kind === "sets") return <SetsOn k={v.keys[0]} />;
  return null;
}
