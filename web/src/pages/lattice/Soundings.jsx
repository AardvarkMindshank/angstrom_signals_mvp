import React, { useEffect, useState } from "react";
import * as LightweightCharts from "lightweight-charts";
import { T, lang } from "../../lib/i18n.js";
import { call, whyFailed } from "../../lib/service.js";
import { reportFocus } from "../../lib/mapfocus.js";
import ClassicComponent from "../../components/ClassicComponent.jsx";
import Icon, { Glyphs } from "../../components/Icon.jsx";
import Markdown from "../../components/Markdown.jsx";
import soundingsChart from "../../generated/soundings_chart.js";
import Failed from "../../components/Failed.jsx";

// 🧭 Soundings (preview): what came before past rises and falls, found in the search years and checked on later years
// the search never saw (service/soundings_page.py, from the last checked run). The chart is the classic one, drawn
// with the app's own copy of the chart library. 🧩 Open as Set takes a result to the Set editor as a new Set.
if (typeof window !== "undefined" && !window.LightweightCharts) window.LightweightCharts = LightweightCharts;

const bold = (s) => String(s || "").split(/<\/?b>/).map((x, i) => (i % 2 ? <b key={i}>{x}</b> : <Glyphs key={i} text={x} />));

export default function Soundings() {
  useEffect(() => { reportFocus(null); }, []);   // 🗺️ nothing for the map strip to follow here
  const [market, setMarket] = useState("crypto");
  const [tab, setTab] = useState("chart");
  const [rep, setRep] = useState(null);
  const [err, setErr] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true; setRep(null); setErr(null);
    call(`/soundings/report?market=${market}&lang=${lang}`).then((r) => live && setRep(r)).catch(async (e) => { const w = await whyFailed(e); if (live) setErr(w); });
    return () => { live = false; };
  }, [market, round]);
  return (
    <div className="sndp">
      <p className="sub">{T("Start from past rises and falls, and look back at what came before them.")} {T("Readings at the close before each move, compared with the same coin's usual chance of a move that year. Anything found in the search years must also hold on later years the search never saw. This describes the past: it is not a forecast or advice.")}</p>
      {/* what Soundings shows and doesn't (Angus, 24 Dec 2026): after the Set tests found no Set with an edge */}
      <p className="note">{T("What this shows: readings that came before more rises or falls than usual, on the search years and again on later years (2023 to 29 Oct 2024). What it doesn't show: that a reading predicts the next move, beats a fair comparison, or makes money after costs. “Held up” means it stood out again on the later years, nothing more. When MarketNavi tested its Sets against fair comparisons (1 Jan 2021 to 29 Oct 2024), none of those tested showed an edge; some couldn't be judged on four years.")}</p>
      <div className="funrow">
        <div className="seg" role="radiogroup" aria-label={T("Market")}>
          {[["crypto", "coins", T("Crypto")], ["equity", "landmark", T("Equities")]].map(([k, ic, l]) => <button key={k} type="button" role="radio" aria-checked={market === k} className={market === k ? "on" : ""} onClick={() => setMarket(k)}><Icon n={ic} size={15} /> {l}</button>)}
        </div>
        <div className="chips" role="tablist">
          {[["chart", "map", T("Chart")], ["rise", "trending-up", T("📈 Before rises")], ["fall", "trending-down", T("📉 Before falls")]].map(([k, ic, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}><Icon n={ic} size={15} /> {l}</button>)}
        </div>
      </div>
      {err ? <Failed what={T("Soundings couldn't be read.")} why={err} again={() => setRound((n) => n + 1)} /> : !rep ? <div className="empty" style={{ height: 300 }}>{T("Loading…")}</div>
        : !rep.ready ? <p className="sub">{rep.message}</p> : (
          <>
            <details className="latdet"><summary>{T("How this run was done")}</summary><Markdown text={rep.how} /></details>
            {tab === "chart" ? <Chart key={market} rep={rep} /> : <Results part={rep.targets[tab]} target={tab} />}
          </>
        )}
    </div>
  );
}

function Results({ part, target }) {
  const [msg, setMsg] = useState("");
  const open = async (c) => {
    try {
      const r = await call("/soundings/set", { method: "POST", body: { condition: c.condition, target, lift: c.search_lift, later: c.lift, lang } });
      if (!r.ok) { setMsg(r.message); return; }
      try { window.sessionStorage.setItem("mn_new_set", JSON.stringify({ model: r.model, message: r.message })); } catch (e) { /* private window */ }
      window.location.hash = "canvas/sets/fromsoundings";
    } catch (e) { setMsg(T("That didn't work just now. Please try again.")); }
  };
  return (
    <>
      <p className="sub">{part.caption}</p>
      {part.empty && <p>{part.empty}</p>}
      {part.why_none && <p className="sub">{part.why_none}</p>}
      {part.near && part.near.length > 0 && (
        <section className="sndgroup sndnear">
          <div className="rowtitle">{part.near_title}</div>
          {part.near.map((c, i) => (
            <div key={i} className="sndcard">
              <div className="sndcond">{c.condition.join(" + ")}</div>
              <div className="m">{bold(c.line)}</div>
            </div>
          ))}
          {part.near_note && <p className="m">{part.near_note}</p>}
        </section>
      )}
      {msg && <p className="note bad">{msg}</p>}
      {part.groups.map((g) => (
        <section key={g.key} className="sndgroup">
          <div className="rowtitle"><Glyphs text={g.icon} /> {g.word} ({g.count}) <span className="m">· {g.why}</span></div>
          {g.cards.map((c, i) => (
            <div key={i} className="sndcard">
              <div className="sndcond">{c.condition.join(" + ")}</div>
              <div className="m">{bold(c.search)}</div>
              <div className="m">{bold(c.later)}</div>
              {c.tides.length > 0 && <div className="m" title={c.tides_hint}>{c.tides_label}: {c.tides.map((x, j) => <span key={j}>{j ? " · " : ""}<Icon n={x.tide === "in" ? "arrow-up-right" : x.tide === "out" ? "arrow-down-right" : "arrow-left-right"} size={13} /> {x.word} <b>{x.lift == null ? "–" : `${x.lift.toFixed(1)}×`}</b> ({x.days})</span>)}</div>}
              {c.theme && <div className="m" title={c.theme_list.join("\n")}>{c.theme}</div>}
              {g.key !== "faded" && <button type="button" className="ghost bordered" onClick={() => open(c)}
                title={T("Opens this condition in Signal Sets as a new Set (daily candles), to save, scan in Radar, put in a funnel or get alerts from.")}><Icon n="puzzle" size={15} /> {T("🧩 Open as Set")}</button>}
            </div>
          ))}
        </section>
      ))}
    </>
  );
}

function Chart({ rep }) {
  const [coin, setCoin] = useState(rep.first_coin);
  const [period, setPeriod] = useState("12m");
  const [target, setTarget] = useState("rise");
  const [faded, setFaded] = useState(false);
  const [d, setD] = useState(null);
  useEffect(() => {
    if (!coin) return;
    let gone = false;
    const dark = document.documentElement.classList.contains("night");
    call(`/soundings/chart?market=${rep.market}&coin=${encodeURIComponent(coin)}&period=${period}&target=${target}&faded=${faded}&dark=${dark}&lang=${lang}`)
      .then((x) => !gone && setD(x)).catch(() => !gone && setD({ ready: false, message: T("That didn't work just now. Please try again.") }));
    return () => { gone = true; };
  }, [coin, period, target, faded]);
  if (!rep.coins.length) return <p className="sub">{T("The chart's data is not available yet.")}</p>;
  return (
    <>
      <div className="histbar">
        <label className="m">{T("Asset")}<select value={coin} onChange={(e) => setCoin(e.target.value)}>{rep.coins.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        <label className="m">{T("Period")}<select value={period} onChange={(e) => setPeriod(e.target.value)}>
          <option value="12m">{T("Last 12 months")}</option>
          {(d && d.years ? d.years : []).map((y) => <option key={y} value={y}>{y}</option>)}
          <option value="all">{T("All years")}</option>
        </select></label>
        <div className="seg" role="radiogroup" aria-label={T("Move")}>
          {[["rise", "trending-up", T("📈 Rises")], ["fall", "trending-down", T("📉 Falls")]].map(([k, ic, l]) => <button key={k} type="button" role="radio" aria-checked={target === k} className={target === k ? "on" : ""} onClick={() => setTarget(k)}><Icon n={ic} size={15} /> {l}</button>)}
        </div>
        <label className="ptog"><input type="checkbox" checked={faded} onChange={(e) => setFaded(e.target.checked)} /> <span>{T("Show faded too")}</span></label>
      </div>
      {!d ? <div className="empty" style={{ height: 360 }}>{T("Loading…")}</div> : !d.ready || !d.payload ? <p className="sub">{d.message}</p> : (
        <>
          <p className="sub">{d.caption}</p>
          {d.rule ? <p className="sub">{d.rule}</p> : null}
          <ClassicComponent fn={soundingsChart} css="" data={d.payload} onTrigger={() => {}} className="sndchart" />
          <p className="m">{d.zoom}</p>
          <Markdown text={d.summary} />
        </>
      )}
    </>
  );
}
