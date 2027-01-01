import React, { useEffect, useRef, useState } from "react";
import { T, lang } from "../../lib/i18n.js";
import { call, whyFailed } from "../../lib/service.js";
import { logos as loadLogos } from "../../lib/assets.js";
import { usd, pct, dayMonth, moment, ago } from "../../lib/format.js";
import { Logo, assetHref } from "../../components/Search.jsx";
import Failed from "../../components/Failed.jsx";

// 🔻 The funnel view (5 Dec 2026): the picked funnel drawn as a funnel on the left, top to bottom (the pool, each stage
// reached, Candidates), with the assets' logos in each band. Click a band and its assets are charted on the right, as
// the classic app's "Open in chart" did: the first large with candles, a thin strip for each of the rest, with green
// bands on the days the funnel's daily Set said Yes. Click a strip, or a logo in the funnel, to put it on top.
// 🚦 News lights (7 Dec 2026, Fast funnels mock-up board 3): a ring round each logo with news in Ripples (green: the
// news agrees with the funnel's direction; amber: a caution; grey: a quiet move with no news behind it), ringed logos
// first, at most two rows of logos a stage (they shrink a little first; the rest go on +N), and the story on hover (a
// first tap on a phone).
const LIGHT_ORDER = { agrees: 0, caution: 1, quiet: 2 };
const LIGHT_WORD = () => ({ agrees: T("News agrees"), caution: T("Caution"), quiet: T("Quiet move") });

function fit(width, count, pool) {
  const inner = Math.max(120, width) - 28, gap = 10;
  const sizes = pool ? [28, 24] : [34, 30, 26, 24];
  for (const s of sizes) {
    const per = Math.max(1, Math.floor((inner + gap) / (s + gap)));
    if (count <= 2 * per) return { size: s, show: count };
  }
  const s = sizes[sizes.length - 1];
  const per = Math.max(1, Math.floor((inner + gap) / (s + gap)));
  const pill = Math.ceil((44 + gap) / (s + gap));            // the +N button is wider than a logo
  return { size: s, show: Math.max(1, 2 * per - pill) };
}

function newsFirst(assets, lights) {
  const rank = (a) => (lights[a.key] ? LIGHT_ORDER[lights[a.key].light] ?? 3 : 3);
  return assets.map((a, i) => [a, i]).sort((x, y) => rank(x[0]) - rank(y[0]) || x[1] - y[1]).map((x) => x[0]);
}

function Story({ g }) {
  return (
    <>
      <span className={"nlk nl-" + g.light}>{LIGHT_WORD()[g.light]}</span>
      <span>{g.why}</span>
      {g.title && <b>{g.title}</b>}
      {(g.outlets || g.hours_ago != null) && <span className="m">{[g.outlets ? T("{n} outlets", { n: g.outlets }) : null, g.hours_ago != null ? T("{h} hours ago", { h: g.hours_ago }) : null].filter(Boolean).join(" · ")}</span>}
    </>
  );
}

export default function FunnelShape({ market, pick, onPick }) {
  const [shape, setShape] = useState(null);
  const [lights, setLights] = useState({});
  const [hover, setHover] = useState(null);
  const [armed, setArmed] = useState(null);
  const [width, setWidth] = useState(420);
  const box = useRef(null);
  const [stage, setStage] = useState(null), [round, setRound] = useState(0);
  const [charts, setCharts] = useState({});
  const [top, setTop] = useState(null);
  const [pics, setPics] = useState({});
  const right = useRef(null);

  useEffect(() => {
    let live = true;
    setShape(null); setStage(null); setTop(null); setCharts({}); setLights({}); setArmed(null);
    call(`/funnels/shape?market=${market}${pick ? `&pick=${encodeURIComponent(pick)}` : ""}`).then((s) => {
      if (!live) return;
      setShape(s);
      const bands = s.bands || [];
      // opens on the narrowest band that holds anything (Candidates when there are some)
      const first = [...bands].reverse().find((b) => b.count > 0 && b.key !== "pool") || bands[0];
      if (first) setStage(first.key);
      const keys = [...new Set(bands.flatMap((b) => b.assets.map((a) => a.key)))];
      loadLogos(keys).then((l) => live && setPics(l || {})).catch(() => {});
      call(`/funnels/news?market=${market}&lang=${lang}${s.picked ? `&pick=${encodeURIComponent(s.picked)}` : ""}`, { timeout: 90000 })
        .then((n) => live && setLights((n && n.lights) || {})).catch(() => {});
    }).catch(async (e) => { const error = await whyFailed(e); if (live) setShape({ error }); });
    return () => { live = false; };
  }, [market, pick, round]);

  useEffect(() => {
    if (!box.current || typeof ResizeObserver === "undefined") return undefined;
    const ro = new ResizeObserver(() => box.current && setWidth(box.current.clientWidth));
    ro.observe(box.current);
    setWidth(box.current.clientWidth);
    return () => ro.disconnect();
  }, [shape]);

  useEffect(() => {
    if (!stage || !shape || !shape.picked || charts[stage]) return undefined;
    let live = true;
    call(`/funnels/charts?market=${market}&pick=${encodeURIComponent(shape.picked)}&stage=${encodeURIComponent(stage)}`, { timeout: 120000 })
      .then((c) => live && setCharts((x) => ({ ...x, [stage]: c })))
      .catch(async (e) => { const error = await whyFailed(e); if (live) setCharts((x) => ({ ...x, [stage]: { error } })); });
    return () => { live = false; };
  }, [stage, shape, !!charts[stage]]);

  if (!shape) return <div className="empty" style={{ height: 300 }}>{T("Loading…")}</div>;
  if (shape.error) return <Failed what={T("The funnel couldn't be read.")} why={shape.error} again={() => setRound((n) => n + 1)} />;
  if (!shape.bands || !shape.bands.length) return <p className="sub">{T("You have no funnels in this market yet.")} <a className="linkish" href="#canvas/funnels">{T("Make one in Canvas ›")}</a></p>;

  const bands = shape.bands;
  const n = bands.length;
  const title = (b) => (b.key === "pool" ? T("Pool") : b.key === "candidate" ? T("Candidates") : b.label);
  const choose = (key, asset) => {
    setStage(key); setTop(asset || null);
    if (window.innerWidth <= 760 && right.current) setTimeout(() => right.current && right.current.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  };
  const band = bands.find((b) => b.key === stage) || bands[0];
  const got = charts[band.key];

  return (
    <div className="fshape">
      {shape.funnels.length > 1 && (
        <div className="chips fspick" role="radiogroup" aria-label={T("Funnel")}>
          {shape.funnels.map((x) => (
            <button key={x.id} type="button" role="radio" aria-checked={x.id === shape.picked} className={x.id === shape.picked ? "on" : ""} onClick={() => onPick(x.id)}>
              {x.direction === "short" ? "▼" : "▲"} {x.name}{x.paused ? ` · ${T("paused")}` : ""}
            </button>
          ))}
        </div>
      )}
      <p className="m fasof">
        {shape.checked_close ? T("Last checked at the {when} close.", { when: moment(shape.checked_close) }) : T("Not checked yet.")}{" "}
        {shape.paused ? T("The funnel is paused, so nothing here is being checked.")
          : shape.next_close ? (shape.market_closed
            ? T("The market is closed: the next check is after the {when} close.", { when: moment(shape.next_close) })
            : T("Next check after the {when} close.", { when: moment(shape.next_close) })) : ""}
      </p>
      <div className="fsgrid">
        <div className="fsfunnel" role="radiogroup" aria-label={T("Funnel stages")} ref={box}>
          {bands.map((b, i) => {
            const narrow = window.innerWidth <= 760;          // a phone: every stage full width, as in the mock-up
            const pct = narrow ? 100 : 100 - (i * 60) / Math.max(1, n - 1);
            const pool = b.key === "pool";
            const ordered = pool ? b.assets : newsFirst(b.assets, lights);
            const { size, show } = fit(Math.max(150, (width * pct) / 100), b.count, pool);
            const shown = ordered.slice(0, Math.min(show, ordered.length));
            const more = b.count - shown.length;
            const counts = pool ? {} : b.assets.reduce((m, a) => { const g = lights[a.key]; if (g) m[g.light] = (m[g.light] || 0) + 1; return m; }, {});
            const told = armed && armed.band === b.key ? lights[armed.key] : null;
            const tip = hover && hover.band === b.key ? lights[hover.key] : null;
            return (
              <div key={b.key} role="radio" tabIndex={0} aria-checked={b.key === band.key} className={"fsband" + (b.key === band.key ? " on" : "") + (b.count ? "" : " empty")}
                style={{ width: `${pct}%` }}
                onClick={() => choose(b.key)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(b.key); } }}
                title={b.key === "candidate" ? T("Passed every stage, ending with {stage}", { stage: b.label }) : b.timeframe ? T("Passed this stage ({tf} candles)", { tf: b.timeframe }) : T("Every asset the funnel starts from")}>
                <div className="fshead"><b>{title(b)}</b>
                  <span className="m fscount">
                    {Object.keys(counts).length > 0 && (
                      <span className="nlcount" title={T("Assets with news in this stage: green agrees, amber a caution, grey a quiet move")}>
                        {["agrees", "caution", "quiet"].filter((k) => counts[k]).map((k) => <span key={k}><i className={"nldot nl-" + k} />{counts[k]}</span>)}
                      </span>
                    )}
                    {pool ? T("{n} assets", { n: b.count }) : b.count}
                  </span>
                </div>
                {b.count > 0 && (
                  <div className="fslogos">
                    {shown.map((a) => {
                      const g = pool ? null : lights[a.key];
                      return (
                        <button key={a.key} type="button" className={"fscoin" + (g ? " nl-" + g.light : "") + (b.key === band.key && top === a.key ? " top" : "")}
                          title={g ? undefined : `${a.name} (${a.symbol})`} aria-label={g ? `${a.name}: ${LIGHT_WORD()[g.light]}` : a.name}
                          onMouseEnter={() => g && setHover({ band: b.key, key: a.key })} onMouseLeave={() => setHover(null)}
                          onFocus={() => g && setHover({ band: b.key, key: a.key })} onBlur={() => setHover(null)}
                          onClick={(e) => {
                            e.stopPropagation();
                            const touch = window.matchMedia && window.matchMedia("(hover: none)").matches;
                            if (g && touch && !(armed && armed.key === a.key)) { setArmed({ band: b.key, key: a.key }); return; }
                            setArmed(null); choose(b.key, a.key);
                          }}>
                          <Logo a={a} src={pics[a.key]} size={size} />
                        </button>
                      );
                    })}
                    {more > 0 && <button type="button" className="fsmore" style={{ height: size }} onClick={(e) => { e.stopPropagation(); choose(b.key); }}
                      title={T("Show all {n} assets at this stage on the right", { n: b.count })}>+{more}</button>}
                  </div>
                )}
                {tip && <div className="nltip" role="tooltip"><Story g={tip} /><span className="m">{(b.assets.find((a) => a.key === hover.key) || {}).name}</span></div>}
                {told && <div className="nlstrip" onClick={(e) => e.stopPropagation()}><i className={"nldot nl-" + told.light} /><span><Story g={told} /></span></div>}
              </div>
            );
          })}
          <p className="m fshint">{T("Click a stage to chart its assets. Click an asset to put it on top.")}</p>
        </div>
        <section className="card fscharts" ref={right}>
          <div className="fstitle">
            <h2>{band.key === "pool" ? T("The {n} assets in the pool", { n: band.count }) : band.count === 1 ? T("The one asset at {stage}", { stage: title(band) }) : T("The {n} assets at {stage}", { n: band.count, stage: title(band) })}</h2>
            {got && got.bands_from && <span className="m">{T("Green bands: days {stage} said Yes", { stage: got.bands_from })}</span>}
          </div>
          {band.key !== "pool" && band.assets.length > 6 && (
                <div className="nlall" aria-label={T("Every asset at this stage, news first")}>
                  {newsFirst(band.assets, lights).map((a) => {
                    const g = lights[a.key];
                    return <button key={a.key} type="button" className={"fscoin" + (g ? " nl-" + g.light : "") + (top === a.key ? " top" : "")}
                      title={g ? `${a.name}: ${LIGHT_WORD()[g.light]}. ${g.why}${g.title ? ` · ${g.title}` : ""}` : `${a.name} (${a.symbol})`}
                      onClick={() => setTop(a.key)}><Logo a={a} src={pics[a.key]} size={24} /></button>;
                  })}
                  {band.count > band.assets.length && <span className="m fsmore">+{band.count - band.assets.length}</span>}
                </div>
              )}
          {!band.count ? <p className="sub">{T("No assets hold this stage right now.")}</p>
            : !got ? <p className="sub">{T("Working out the charts… The first look each day can take up to half a minute.")}</p>
            : got.error ? <Failed what={T("The charts couldn't be read.")} why={got.error} again={() => setCharts((x) => { const n = { ...x }; delete n[stage]; return n; })} />
            : <Charts rows={got.rows} count={got.count} top={top} setTop={setTop} pics={pics} />}
        </section>
      </div>
    </div>
  );
}

function Charts({ rows, count, top, setTop, pics }) {
  const usable = rows.filter((r) => r.candles && r.candles.length > 1);
  if (!usable.length) return <p className="sub">{T("No daily prices for these assets yet.")}</p>;
  const first = usable.find((r) => r.key === top) || usable[0];
  const rest = usable.filter((r) => r !== first);
  const change = (r) => { const c = r.candles; const a = c[c.length - 2][4], b = c[c.length - 1][4]; return a ? ((b - a) / a) * 100 : null; };
  const ch = change(first);
  return (
    <>
      <div className="fsfirst">
        <span className="fsname"><Logo a={first} src={pics[first.key]} size={24} /><b>{first.symbol}</b><span className="m">{first.name}</span></span>
        <span className="m">{usd(first.candles[first.candles.length - 1][4])}{ch != null && <> · <span className={ch >= 0 ? "good" : "bad"}>{T("{pct} on {day}", { pct: pct(ch, 1), day: dayMonth(first.candles[first.candles.length - 1][0]) })}</span></>} · <a className="linkish" href={assetHref(first.key, "chart")}>{T("Open")} ›</a></span>
      </div>
      <Candles r={first} />
      <Axis days={first.candles.map((c) => c[0])} />
      {first.since && <SinceNote r={first} />}
      {rest.map((r) => {
        const c = change(r);
        return (
          <button key={r.key} type="button" className="fsstrip" onClick={() => setTop(r.key)} title={T("Put {name} on top", { name: r.name })}>
            <span className="fsname"><Logo a={r} src={pics[r.key]} size={18} /><b>{r.symbol}</b></span>
            <Strip r={r} />
            <span className={"fschg " + (c == null ? "m" : c >= 0 ? "good" : "bad")} title={T("Change on the last finished day")}>{c == null ? "—" : pct(c, 1)}</span>
          </button>
        );
      })}
      {rest.length > 0 && <div className="fsstripaxis"><span /><Axis days={rest[0].candles.map((c) => c[0])} /><span /></div>}
      <p className="m fsfoot">{count > usable.length ? T("Largest by market cap first: showing {n} of {total}.", { n: usable.length, total: count }) : T("Largest by market cap first.")} {T("Each chart shows the last four months of daily candles.")}</p>
    </>
  );
}

// When the asset on top reached its place, and how its price has moved since (the dashed line on the chart).
function SinceNote({ r }) {
  const status = r.status === "candidate" ? T("Candidate") : T("Flagged");
  const day = r.since.slice(0, 10);
  const c = r.candles;
  let i = -1; for (let j = c.length - 1; j >= 0; j--) if (c[j][0].slice(0, 10) <= day) { i = j; break; }
  const then = i >= 0 ? c[i][4] : null, now = c[c.length - 1][4];
  const ch = then ? ((now - then) / then) * 100 : null;
  return (
    <p className="fsincenote">
      <span className="fsflag"><span className="fsmarkkey" aria-hidden="true" />{r.since_floor ? T("{status} since at least {when}", { status, when: moment(r.since) }) : T("{status} since {when}", { status, when: moment(r.since) })} <span className="m">· {ago(r.since)}</span></span>
      {ch != null && <span>{T("Since then: {a} → {b}", { a: usd(then), b: usd(now) })} <b className={ch >= 0 ? "good" : "bad"}>({pct(ch, 1)})</b></span>}
    </p>
  );
}

// A date axis under the charts: a tick at the first day of each month (or each two weeks when the chart is short), placed
// where that day falls, so every chart reads against the same timeline.
function Axis({ days }) {
  const n = days.length;
  if (n < 2) return null;
  const ticks = [];
  days.forEach((d, i) => { if (i > 0 && d.slice(0, 7) !== days[i - 1].slice(0, 7) && i / n > 0.04 && i / n < 0.96) ticks.push(i); });
  return (
    <div className="fsaxis m" aria-hidden="true">
      {ticks.map((i) => (
        <span key={days[i]} style={{ left: `${((i + 0.5) / n) * 100}%` }}>{dayMonth(days[i])}</span>
      ))}
    </div>
  );
}

// The Yes days as x positions: spans [first day, last day, answer] matched to the candles' days.
function yesBands(r, W) {
  const days = r.candles.map((c) => c[0]);
  const step = W / days.length;
  return (r.spans || []).filter((s) => s[2] === "yes").map((s) => {
    const a = days.findIndex((d) => d >= s[0]);
    let b = -1; for (let i = days.length - 1; i >= 0; i--) if (days[i] <= s[1]) { b = i; break; }
    return a < 0 || b < a ? null : { x: a * step, w: (b - a + 1) * step };
  }).filter(Boolean);
}

function Candles({ r }) {
  const W = 900, H = 230, c = r.candles, step = W / c.length;
  // the day it reached its place (Candidate or Flagged), in the candles' own days (UTC for crypto, New York for shares)
  const sinceDay = r.since ? r.since.slice(0, 10) : null;
  let mi = -1; if (sinceDay) { for (let i = c.length - 1; i >= 0; i--) if (c[i][0].slice(0, 10) <= sinceDay) { mi = i; break; } }
  const hi = Math.max(...c.map((x) => x[2])), lo = Math.min(...c.map((x) => x[3])), span = hi - lo || 1;
  const Y = (v) => 8 + ((hi - v) / span) * (H - 16);
  return (
    <svg className="fscandles" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={T("{name}: daily candles, with green bands on the days the stage said Yes", { name: r.name })}>
      {yesBands(r, W).map((b, i) => <rect key={i} x={b.x} y="0" width={b.w} height={H} className="fsyes" />)}
      {mi >= 0 && <line x1={mi * step + step / 2} x2={mi * step + step / 2} y1="0" y2={H} className="fsmark" vectorEffect="non-scaling-stroke" />}
      {c.map((k, i) => {
        const up = k[4] >= k[1], x = i * step;
        return (
          <g key={k[0]} className={up ? "up" : "down"}>
            <line x1={x + step / 2} x2={x + step / 2} y1={Y(k[2])} y2={Y(k[3])} vectorEffect="non-scaling-stroke" />
            <rect x={x + step * 0.15} width={step * 0.7} y={Math.min(Y(k[1]), Y(k[4]))} height={Math.max(1, Math.abs(Y(k[1]) - Y(k[4])))} />
          </g>
        );
      })}
    </svg>
  );
}

function Strip({ r }) {
  const W = 1000, H = 34, c = r.candles.map((x) => x[4]);
  const hi = Math.max(...c), lo = Math.min(...c), span = hi - lo || 1;
  const pts = c.map((v, i) => `${((i / (c.length - 1)) * W).toFixed(1)},${(3 + ((hi - v) / span) * (H - 6)).toFixed(1)}`).join(" ");
  return (
    <svg className="fsline" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">
      {yesBands(r, W).map((b, i) => <rect key={i} x={b.x} y="0" width={b.w} height={H} className="fsyes" />)}
      <polyline points={pts} fill="none" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

