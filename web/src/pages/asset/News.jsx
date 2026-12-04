import React, { useEffect, useRef, useState } from "react";
import { sentStep } from "../../lib/sentiment.js";
import { T, lang } from "../../lib/i18n.js";
import { signed, tone, stamp, dayMonthYear } from "../../lib/format.js";
import { COVERAGE } from "./words.js";
import Pill from "../../components/Pill.jsx";
import { pillColours } from "../../lib/sentiment.js";
import SentimentChart from "../../components/SentimentChart.jsx";
import Icon from "../../components/Icon.jsx";

const sc = (s) => (s == null ? null : Math.round((Number(s) - 50) * 2));
const tr = (obj, field) => (obj && obj.tr && obj.tr[lang] && obj.tr[lang][field]) || null;

// The asset's news, as scored by MarketNavi: the mood, the spread of the articles, what drove it, and each story.
// The strip and the stories are linked: hover a dot for its story, click it to open "Why this score" and bring the
// story into view, highlighted; hover or click a story (its score badge) to light up its dot on the strip.
const keyOf = (h) => h.id || h.link;

export default function News({ rep, score, at, subject, bars, priceName, ripplesQ }) {
  const [open, setOpen] = useState(null);
  const [sel, setSel] = useState(null);      // the story chosen on the strip or in the list
  const [hot, setHot] = useState(null);      // the story under the pointer, in either place
  const rows = useRef({});
  const strip = useRef(null);
  const history = subject ? <SentimentChart subject={subject} bars={bars} priceName={priceName} /> : null;
  if (!rep || !rep.ok) return <><div className="empty">{T("No news has been scored for this asset in the last 12 hours.")}</div>{history && <section className="card">{history}</section>}</>;
  const heads = (rep.headlines || []).slice().sort((a, b) => String(b.published_at || "").localeCompare(String(a.published_at || "")));
  const local = (rep.tr && rep.tr[lang]) || {};
  const ago = (iso) => {
    if (!iso) return "";
    const h = (Date.now() - new Date(iso).getTime()) / 36e5;
    return h < 1 ? T("within the hour") : h < 48 ? T("{n} hours ago", { n: Math.round(h) }) : T("{n} days ago", { n: Math.round(h / 24) });
  };
  const fromStrip = (k) => {
    setSel(k); setOpen(k);
    // Only when the story isn't already on screen (29 Nov 2026: the page jumped even when it was in view); measured
    // after it opens, so its "why" fits too.
    requestAnimationFrame(() => {
      const el = rows.current[k];
      if (!el) return;
      const r = el.getBoundingClientRect();
      if (r.top < 70 || r.bottom > window.innerHeight) el.scrollIntoView({ behavior: "smooth", block: r.height > window.innerHeight - 90 ? "start" : "nearest" });
    });
  };
  const fromList = (k) => {
    setSel(sel === k ? null : k);
    const el = strip.current;
    if (el && sel !== k) { const r = el.getBoundingClientRect(); if (r.bottom < 70 || r.top > window.innerHeight) el.scrollIntoView({ behavior: "smooth", block: "center" }); }
  };
  // 🌍 a market's score: its headlines and its public readings (liquidity, the dollar, yields, flows…), each scored,
  // all averaged, as in the classic app; the readings weren't shown in the new app until 5 Dec 2026 (Angus)
  const parts = rep.score_parts || {};
  const groups = (rep.gauges || []).filter((g) => g && ((g.items || []).length || g.note));
  const lead = rep.lead && rep.lead.why ? rep.lead : null;
  const scoredLine = parts.readings
    ? T("Average of all {parts_readings_parts_new} scores below: {parts_readings} public readings and {parts_news} news articles", { parts_readings_parts_new: parts.readings + parts.news, parts_readings: parts.readings, parts_news: parts.news }) + " · " + stamp(at)
    : T("{n} articles, scored {when}", { n: rep.scored || heads.length, when: stamp(at) });
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      {lead && (
        <section className="card leadstory" title={T("The most widely reported story of the last 24 hours that explains the market's latest move, picked by AI from the articles below. Not advice.")}>
          <div className="rpkicker gold">{lead.quiet || !lead.title ? T("No single story drove the market") : T("Story of the day")}</div>
          {!lead.quiet && lead.title && <h2 style={{ margin: "4px 0 2px" }}>{lead.link ? <a href={lead.link} target="_blank" rel="noopener noreferrer">{lead.title}</a> : lead.title}{lead.source ? <span className="m" style={{ fontWeight: 500, fontSize: 14 }}> · {lead.source}</span> : null}</h2>}
          <p style={{ margin: "6px 0 0" }}>{lead.why}</p>
          {(lead.moves || []).some((m) => m.change_1d != null) && <p className="m" style={{ margin: "6px 0 0" }}>{lead.moves.filter((m) => m.change_1d != null).map((m) => `${T(String(m.name))} ${+m.change_1d > 0 ? "+" : ""}${(+m.change_1d).toFixed(1)}%`).join(" · ")}</p>}
        </section>
      )}
      <section className="card">
        <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
          <Pill v={score} kind="sent" size="huge" />
          <div><b>{COVERAGE(score)}</b><div className="m">{scoredLine}</div></div>
        </div>
        <div ref={strip}><Spread heads={heads} score={score} sel={sel} hot={hot} setHot={setHot} pick={fromStrip} ago={ago} /></div>
        <p style={{ marginTop: 14 }}>{local.summary || rep.summary}</p>
        <div className="notes">
          {(local.positive || rep.positive) && <span className="note good">{local.positive || rep.positive}</span>}
          {(local.negative || rep.negative) && <span className="note bad">{local.negative || rep.negative}</span>}
        </div>
        {(rep.drivers || []).length > 0 && <p className="sub" style={{ marginTop: 12 }}>{T("What drove it")}: {(local.drivers || rep.drivers).join(" · ")}</p>}
        {history}
      </section>
      {groups.map((g) => (
        <section key={g.title} className="card">
          <h2>{T(String(g.title))}</h2>
          <ol className="stories readings">
            {(g.items || []).map((it) => {
              const stale = !!it.stale, s2 = stale ? null : sc(it.score), note = stale ? T("Out of date, so not scored") : ((it.tr && it.tr[lang]) || it.note || (it.detail ? T(String(it.detail)) : ""));
              return (
                <li key={it.name}>
                  <span className={"sbadge spill " + (pillColours(s2, "sent") ? "cont" : "s-none")} style={pillColours(s2, "sent") || undefined}>{s2 == null ? "—" : signed(s2)}</span>
                  <div>
                    {it.href ? <a href={it.href} target="_blank" rel="noopener noreferrer" className="b">{T(String(it.name))}{it.value ? `, ${it.value}` : ""}</a> : <b>{T(String(it.name))}{it.value ? `, ${it.value}` : ""}</b>}
                    <div className="m">{it.source || ""}{it.published ? ` · ${/^\d{4}-\d{2}-\d{2}/.test(String(it.published)) ? dayMonthYear(it.published) : it.published}` : ""}</div>
                    {note && <p className="sub" style={{ margin: "4px 0 0" }}>{stale ? "⏳ " : ""}{note}</p>}
                  </div>
                </li>
              );
            })}
          </ol>
          {g.note && <p className="sub" style={{ marginTop: 10 }}>{T(String(g.note))}</p>}
        </section>
      ))}
      <section className="card">
        <h2>{groups.length ? T("General News") : T("The stories")}</h2>
        <p className="sub">{T("Newest first. Each score is the AI's reading of that article, from −100 to +100.")}</p>
        <ol className="stories">
          {heads.map((h) => {
            const s = sc(h.score), k = keyOf(h);
            return (
              <li key={k} ref={(el) => { rows.current[k] = el; }} className={(sel === k ? "sel" : "") + (hot === k ? " hot" : "")}
                onMouseEnter={() => setHot(k)} onMouseLeave={() => setHot(null)}>
                <button type="button" className={"sbadge spill " + (pillColours(s, "sent") ? "cont" : "s-none")} style={pillColours(s, "sent") || undefined} onClick={() => fromList(k)} aria-pressed={sel === k}
                  title={T("Show this story on the strip above")}>{signed(s)}</button>
                <div>
                  <a href={h.link} target="_blank" rel="noopener noreferrer" className="b">{h.title}</a>
                  <div className="m">{h.source}{(h.also_sources || []).length ? " " + T("and {n} more", { n: h.also_sources.length }) : ""} · {ago(h.published_at)}
                    {h.ripples && h.outlets ? <> · <a className="ripmark" href={"#ripples" + (ripplesQ ? "/" + encodeURIComponent(ripplesQ) : "")}
                      title={T("A big story spreading on Ripples. Open Ripples to see it.")}><Icon n="radio" size={13} /> {T("{n} outlets", { n: h.outlets })}</a></> : null}</div>
                  {h.note && (open === k ? <p className="sub" style={{ margin: "4px 0 0" }}>{(h.tr && h.tr[lang]) || h.note}</p>
                    : <button type="button" className="linkish" onClick={() => { setOpen(k); setSel(k); }}>{T("Why this score")}</button>)}
                </div>
              </li>
            );
          })}
        </ol>
        {rep.model && <p className="sub">{T("Scored by {model}.", { model: rep.model })}</p>}
        {groups.length > 0 && <p className="sub">{T("The rows above the Google headlines are public readings, each scored on its own. The score at the top is the average of every scored row, readings and news articles alike (scores made before 30 Oct counted the news articles only). This is not a technical reading, and it is not advice.")}</p>}
      </section>
    </div>
  );
}

function Spread({ heads, score, sel, hot, setHot, pick, ago }) {
  const dots = heads.map((h) => ({ h, k: keyOf(h), v: sc(h.score) })).filter((d) => d.v != null);
  if (!dots.length) return null;
  const seen = {};
  const tipFor = hot;
  let tip = null;
  return (
    <div className="spread" aria-label={T("The articles' scores from −100 to +100")}>
      <span className="strack" /><span className="smid" />
      {dots.map(({ h, k, v }) => {
        const b = Math.round(v / 8); const row = (seen[b] = (seen[b] || 0) + 1) - 1;
        const left = 50 + v / 2, top = 16 - row * 11;
        if (k === tipFor) tip = { h, v, left, top };
        return <button key={k} type="button" className={"sdot " + (v > 10 ? "good" : v < -10 ? "bad" : "mid") + (sel === k ? " sel" : "") + (hot === k ? " hot" : "")}
          style={{ left: `${left}%`, top }} aria-label={`${signed(v)} · ${(h.tr && h.tr[lang]) || h.title}`}
          onMouseEnter={() => setHot(k)} onMouseLeave={() => setHot(null)} onFocus={() => setHot(k)} onBlur={() => setHot(null)} onClick={() => pick(k)} />;
      })}
      {score != null && <span className="smark" style={{ left: `${50 + score / 2}%` }} />}
      <span className="sl">−100</span><span className="sr2">+100</span>
      {tip && (
        <div className={"stip" + (tip.left > 70 ? " r" : tip.left < 30 ? " l" : "")} style={{ left: `${tip.left}%`, top: tip.top }} role="tooltip">
          <Pill v={tip.v} kind="sent" size="sm" /> {(tip.h.tr && tip.h.tr[lang]) || tip.h.title}
          <div className="m">{tip.h.source} · {ago(tip.h.published_at)}</div>
          {tip.h.note && <div className="m">{T("Click for why this score")}</div>}
        </div>
      )}
    </div>
  );
}
