import React, { useEffect, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import { moment, ago, usd, pct, dayMonthOf, weekdayOf } from "../../lib/format.js";
import { call, whyFailed } from "../../lib/service.js";
import Icon from "../../components/Icon.jsx";
import { trendTone, toneColour, lineChange } from "../../lib/trend.js";
import Failed from "../../components/Failed.jsx";

// 🔻 This asset in each of the member's funnels, with every moment spelled out (5 Dec 2026): when it reached its place,
// the close each stage was checked at, when each began holding, whether a check is late, and when it is next checked.
// A Candidate (or Flagged) gets a chart on the funnel's last timeframe with the moment it got there marked, so you can
// see what has happened since. All times are the member's own (service/funnel_asset.py sends UTC).
export default function FunnelPlace({ assetKey }) {
  const [got, setGot] = useState(null);
  const [round, setRound] = useState(0);
  useEffect(() => {
    let live = true; setGot(null);
    call(`/funnels/asset?key=${encodeURIComponent(assetKey)}`, { timeout: 60000 }).then((g) => live && setGot(g)).catch(async (e) => { const error = await whyFailed(e); if (live) setGot({ error }); });
    return () => { live = false; };
  }, [assetKey, round]);
  return (
    <section className="card">
      <h2>{T("Your funnels")}</h2>
      <p className="sub">{T("Each stage is a Set the asset has to pass, from the first filter to the final check.")}</p>
      {!got ? <p className="sub">{T("Loading…")}</p>
        : got.error ? <Failed what={T("Your funnels couldn't be read.")} why={got.error} again={() => setRound(round + 1)} />
        : !got.funnels.length ? <p className="sub">{T("This asset isn't in any of your funnels.")}</p>
        : got.funnels.map((f) => <Funnel key={f.id} f={f} now={got.now} />)}
    </section>
  );
}

function Funnel({ f, now }) {
  const n = f.stages.length;
  const ANSWER = { yes: T("Yes"), no: T("No"), unknown: T("Not known yet") };
  const STATUS = { pool: T("In the pool"), flagged: T("Flagged"), candidate: T("Candidate") };
  const status = f.status === "stage" ? T("Passing stage {n} of {m}", { n: f.depth, m: n }) : STATUS[f.status] || f.status;
  const at = (iso) => moment(iso);
  // When it reached its place, and how long ago
  const reached = f.since && f.status !== "pool" ? (f.since_floor
    ? T("{status} since at least {when}", { status, when: at(f.since) })
    : T("{status} since {when}", { status, when: at(f.since) })) : null;
  const lastChecked = f.stages.filter((s) => s.checked_at).map((s) => s.checked_at).sort().slice(-1)[0];
  const waitLong = !!f.market_closed;
  return (
    <div className="funnel">
      <div className="bar" style={{ alignItems: "baseline" }}>
        <b style={{ fontSize: 16 }}>{f.name}</b>
        <span className="m">{f.direction === "short" ? T("Shorts") : T("Longs")}</span>
        <span className={"fstatus " + f.status}>{status}</span>
        {f.paused && <span className="m"><Icon n="pause" size={14} /> {T("paused")}</span>}
      </div>
      {reached && <p className="fwhen"><b>{reached}</b> <span className="m">· {ago(f.since, new Date(now).getTime())}</span></p>}
      <p className="m fasof">
        {lastChecked ? T("Last checked at the {when} close.", { when: at(lastChecked) }) : T("Not checked yet.")}{" "}
        {f.paused ? T("The funnel is paused, so nothing here is being checked.")
          : f.next_close ? (waitLong ? T("The market is closed: the next check is after the {when} close.", { when: at(f.next_close) })
            : T("Next check after the {when} close.", { when: at(f.next_close) })) : ""}
      </p>
      {f.late && <p className="note bad"><Icon n="triangle-exclamation-point" size={14} /> {T("A check is overdue, so an answer below may be out of date. It is marked.")}</p>}
      <ol className="fsteps fsteps2">
        {f.stages.map((s, i) => (
          <li key={i} className={(s.answer || "none") + (s.late ? " late" : "")}>
            <span className="fdot" aria-hidden="true" />
            <span className="b">{s.label || T("Stage {n}", { n: i + 1 })}</span>
            <span className="m">{s.timeframe}</span>
            <span className="fans">{s.reachable ? ANSWER[s.answer] || "—" : <span className="m" title={T("Checked only once the stages before it hold")}>{T("not checked")}</span>}</span>
            {s.reachable && (
              <span className="m fline">
                {s.checked_at ? T("At the {when} close", { when: at(s.checked_at) }) : T("Not checked yet")}
                {s.held && s.since ? " · " + (s.since_floor ? T("holding since at least {when}", { when: at(s.since) }) : T("holding since {when}", { when: at(s.since) })) : ""}
                {s.late ? " · " + T("overdue: the {when} close hasn't been checked yet", { when: at(s.newest_close) }) : ""}
              </span>
            )}
            {s.line && <span className="m fline">{s.line}</span>}
          </li>
        ))}
      </ol>
      {f.chart && <SinceChart c={f.chart} since={f.since} floor={f.since_floor} status={status} stages={f.stages} tracked={f.tracked} />}
    </div>
  );
}

// The asset's Simple chart (the shaded line, as on its Chart tab) on the funnel's last timeframe, with the funnel
// across it: a lane per stage under the price, shaded where it held, and a numbered line where each qualified. Zoom
// with the mouse wheel (or the buttons, on a phone) and drag to move along; hover for a candle's time and price.
function SinceChart({ c, since, floor, status, stages, tracked }) {
  const k = c.candles || [];
  const n = k.length;
  const [win, setWin] = useState([0, Math.max(1, n - 1)]);
  const [hover, setHover] = useState(null);
  const box = useRef(null), drag = useRef(null), winRef = useRef(win);
  winRef.current = win;
  const MIN = Math.min(12, n - 1);
  const zoomAt = (frac, factor) => {
    const [a, b] = winRef.current, m = b - a;
    const len = Math.max(MIN, Math.min(n - 1, Math.round(m * factor)));
    const centre = a + frac * m;
    let na = Math.round(centre - frac * len);
    na = Math.max(0, Math.min(n - 1 - len, na));
    setWin([na, na + len]);
  };
  useEffect(() => {                               // the wheel zooms the chart, not the page
    const el = box.current;
    if (!el) return undefined;
    const wheel = (e) => {
      e.preventDefault();
      const r = el.getBoundingClientRect();
      zoomAt(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), e.deltaY < 0 ? 0.8 : 1.25);
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, [n]);
  if (n < 2) return null;
  const [a, b] = win, m = b - a;
  const W = 1000, H = 220;
  const X = (i) => ((i - a) / m) * W;
  const vis = k.slice(a, b + 1).map((x) => x[4]);
  const min = Math.min(...vis), max = Math.max(...vis), pad = (max - min) * 0.08 || max * 0.01 || 1;
  const Y = (v) => H - ((v - (min - pad)) / (max - min + 2 * pad)) * H;
  const first = vis[0], lastv = vis[vis.length - 1];
  const line = vis.map((v, j) => `${j ? "L" : "M"}${X(a + j).toFixed(1)} ${Y(v).toFixed(1)}`).join(" ");
  const area = `${line} L${W} ${H} L0 ${H} Z`;
  const tone = toneColour(trendTone(lineChange(vis)));      // green up, red down, amber within ±2%: as every chart
  const mi = c.mark ? k.findIndex((x) => x[0] === c.mark) : -1;
  // A moment on the chart: the candle that closed at it (the last one that started before it); before the chart: -1.
  const starts = k.map((x) => new Date(x[0]).getTime());
  const at = (iso) => { const v = new Date(iso).getTime(); let i = -1; for (let j = 0; j < n; j++) { if (starts[j] < v) i = j; else break; } return i; };
  const inView = (x) => x >= 0 && x <= W;
  const lanes = tracked && stages ? stages.map((s, si) => ({ s, si, parts: (s.track || []).map(([from, to]) => {
    const ia = at(from), ib = to ? at(to) : n - 1;
    if (to && ib < 0) return null;                          // ended before this chart
    const x0 = Math.max(0, ia < 0 ? 0 : X(ia)), x1 = Math.min(W, X(Math.max(ib, 0)));
    if (x1 < 0 || x0 > W) return null;                      // outside the part zoomed into
    return { x0, x1, ia, from, to, before: ia < 0 };
  }).filter(Boolean) })) : [];
  const lines = lanes.flatMap((l) => l.parts.filter((p) => !p.before && inView(X(p.ia))).map((p) => ({ x: X(p.ia), si: l.si })));
  const then = mi >= 0 ? k[mi][4] : null, last = k[n - 1][4];
  const change = then ? ((last - then) / then) * 100 : null;
  const days = k.map((x) => x[0]);
  const ticks = [];
  for (let i = a + 1; i <= b; i++) if (new Date(days[i]).toDateString() !== new Date(days[i - 1]).toDateString() && (i - a) / m > 0.04 && (i - a) / m < 0.96) ticks.push(i);
  const most = typeof window !== "undefined" && window.innerWidth <= 640 ? 4 : 7;
  const every = Math.ceil(ticks.length / most) || 1;
  const short = m < n * 0.25;                               // zoomed right in: the axis shows times too
  const lineStarts = lanes.flatMap((l) => l.parts.filter((p) => !p.before).map((p) => p.ia));
  const fit = () => {                                       // the stages' qualifying, with a little either side
    if (!lineStarts.length) return;
    const lo = Math.max(0, Math.min(...lineStarts) - 6);
    setWin([Math.min(lo, n - 1 - MIN), n - 1]);
  };
  const frac = (e) => { const r = box.current.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)); };
  const down = (e) => { drag.current = { x: e.clientX, a, m, w: box.current.getBoundingClientRect().width }; box.current.setPointerCapture?.(e.pointerId); };
  const move = (e) => {
    if (drag.current) {
      const d = drag.current, shift = Math.round(((d.x - e.clientX) / d.w) * d.m);
      const na = Math.max(0, Math.min(n - 1 - d.m, d.a + shift));
      if (na !== a) setWin([na, na + d.m]);
      return;
    }
    setHover(Math.max(a, Math.min(b, Math.round(a + frac(e) * m))));
  };
  const up_ = () => { drag.current = null; };
  const h = hover != null ? k[hover] : null;
  const zoomed = a > 0 || b < n - 1;
  return (
    <div className="fsince">
      <div className="fstools">
        <span className="m fsread">{h ? <>{moment(h[0])} · <b>{usd(h[4])}</b></> : (typeof window !== "undefined" && window.matchMedia && window.matchMedia("(hover: none)").matches ? T("Zoom with the buttons, drag to move along.") : T("Scroll to zoom, drag to move along."))}</span>
        <div className="chips" role="group" aria-label={T("Zoom")}>
          <button type="button" onClick={() => zoomAt(1, 0.6)} title={T("Zoom in")} aria-label={T("Zoom in")}><Icon n="zoom-in" size={16} /></button>
          <button type="button" onClick={() => zoomAt(1, 1.6)} disabled={!zoomed} title={T("Zoom out")} aria-label={T("Zoom out")}><Icon n="zoom-out" size={16} /></button>
          {lineStarts.length > 0 && <button type="button" onClick={fit} title={T("Zoom to where the stages qualified")} aria-label={T("Zoom to where the stages qualified")}><Icon n="focus" size={16} /></button>}
          <button type="button" onClick={() => setWin([0, n - 1])} disabled={!zoomed} title={T("Show the whole chart")} aria-label={T("Show the whole chart")}><Icon n="maximize-2" size={16} /></button>
        </div>
      </div>
      <div className="chartbox fsbox" ref={box} onPointerDown={down} onPointerMove={move} onPointerUp={up_} onPointerCancel={up_} onPointerLeave={() => { up_(); setHover(null); }}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={T("Price on the funnel's last timeframe, with the moment it became {status} marked", { status })}>
          <defs><linearGradient id="fsfill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={tone} stopOpacity="0.16" /><stop offset="1" stopColor={tone} stopOpacity="0" />
          </linearGradient></defs>
          {mi >= 0 && inView(X(mi)) && <rect x={X(mi)} y="0" width={W - X(mi)} height={H} className="fsshade" />}
          <path d={area} fill="url(#fsfill)" />
          <path d={line} fill="none" stroke={tone} strokeWidth="2.2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
          {lines.map((l, i) => <line key={i} x1={l.x} x2={l.x} y1="0" y2={H} className={"fsstage s" + Math.min(l.si, 3)} vectorEffect="non-scaling-stroke" />)}
          {mi >= 0 && inView(X(mi)) && <line x1={X(mi)} x2={X(mi)} y1="0" y2={H} className="fsmark" vectorEffect="non-scaling-stroke" />}
          {mi >= 0 && inView(X(mi)) && <circle cx={X(mi)} cy={Y(then)} r="5" className="fsdot" />}
          {h && <line x1={X(hover)} x2={X(hover)} y1="0" y2={H} stroke="var(--grey)" strokeDasharray="3 4" vectorEffect="non-scaling-stroke" />}
          {h && <circle cx={X(hover)} cy={Y(h[4])} r="4.5" fill={tone} />}
        </svg>
        {lines.length > 0 && (
          <div className="fsbadges" aria-hidden="true">
            {lines.map((l, i) => <span key={i} className={"fsbadge s" + Math.min(l.si, 3)} style={{ left: `${(l.x / W) * 100}%`, top: 6 + l.si * 18 }}>{l.si + 1}</span>)}
          </div>
        )}
      </div>
      {lanes.length > 0 && (
        <div className="fslanes">
          {lanes.map(({ s, si, parts }) => (
            <div key={si} className="fslane">
              <div className="fslname"><span className={"fsbadge static s" + Math.min(si, 3)}>{si + 1}</span><b>{s.label}</b>{s.set && s.set !== s.label ? <span className="m"> · {s.set}</span> : null}</div>
              <div className="fsltrack">
                {parts.map((p, i) => (
                  <span key={i} className={"fslpart s" + Math.min(si, 3) + (p.before || p.x0 <= 0 ? " before" : "")}
                    style={{ left: `${(p.x0 / W) * 100}%`, width: `${Math.max(0.6, ((p.x1 - p.x0) / W) * 100)}%` }}
                    title={(p.before ? T("Holding from before this chart, since {when}", { when: moment(p.from) }) : T("Holding from {when}", { when: moment(p.from) }))
                      + (p.to ? " · " + T("until {when}", { when: moment(p.to) }) : " · " + T("still holding"))} />
                ))}
                {!parts.length && <span className="m fslnone">{T("Not holding in this period")}</span>}
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="fsaxis m" aria-hidden="true">
        {ticks.filter((_, j) => j % every === 0).map((i) => <span key={days[i]} style={{ left: `${((i - a) / m) * 100}%` }}>{short ? weekdayOf(days[i]) : dayMonthOf(days[i])}</span>)}
      </div>
      {mi >= 0 ? (
        <p className="fsincenote">
          <span className="fsflag"><span className="fsmarkkey" aria-hidden="true" />{floor ? T("{status} since at least {when}", { status, when: moment(since) }) : T("{status} since {when}", { status, when: moment(since) })}</span>
          <span>{T("Since then: {a} → {b}", { a: usd(then), b: usd(last) })} <b className={change >= 0 ? "good" : "bad"}>({pct(change, 1)})</b></span>
        </p>
      ) : since ? <p className="m fsincenote">{T("It got there before the start of this chart.")}</p> : null}
    </div>
  );
}
