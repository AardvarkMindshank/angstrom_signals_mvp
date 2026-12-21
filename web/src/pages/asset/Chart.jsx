import React, { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { createChart, CrosshairMode, CandlestickSeries, HistogramSeries, LineSeries, createSeriesMarkers } from "lightweight-charts";
import { T } from "../../lib/i18n.js";
import { candles } from "../../lib/assets.js";
import { sonar as loadSonar } from "../../lib/service.js";
import { usd, pct, dayMonthYear, tone } from "../../lib/format.js";
import { sentimentHistory, stepAt } from "../../lib/sentimentHistory.js";
import { Busy } from "../../components/Switch.jsx";
import Icon from "../../components/Icon.jsx";
import { popOut } from "../../lib/screen.js";
import { preferences, saveSettings } from "../../lib/account.js";
import { trendTone, toneColour } from "../../lib/trend.js";
import { niceTicks, tickText } from "../../lib/axis.js";

const Pro = lazy(() => import("./pro/Pro.jsx"));      // loaded only when Pro is picked
const RANGES = [["1M", 22, 31], ["3M", 66, 92], ["6M", 130, 183], ["1Y", 252, 365], ["2Y", 504, 730]];

// Simple: the closing price as one clean line. Technical: candles with volume and the 50- and 200-candle averages, and
// for crypto the 1-hour, 4-hour and weekly candles from Binance.
// ✂️ A share split's word for the chart ("1-for-10 reverse split", "4-for-1 split"), 6 Dec 2026 (mock-up 10).
export const splitWord = (ratio) => (ratio >= 1 ? T("{a}-for-1 split", { a: +ratio.toFixed(2) }) : T("1-for-{b} reverse split", { b: +(1 / ratio).toFixed(2) }));

export default function Chart({ row, meta, crypto, who, assetKey, account, title, splits }) {
  // Simple to start with; whichever style a member picks is kept for their account (any device), with this browser's
  // copy used at once while the account's is fetched (Angus, 4 Dec 2026).
  const MODES = ["simple", "technical", "pro"];
  const [mode, setMode] = useState(() => { try { const m = localStorage.getItem("mn_chart_mode"); return MODES.includes(m) ? m : "simple"; } catch (e) { return "simple"; } });
  const picked = useRef(false);
  useEffect(() => {
    let live = true;
    preferences().then((p) => {
      const m = p && p.settings && p.settings.chart_mode;
      if (!live || picked.current || !MODES.includes(m)) return;
      setMode(m); try { localStorage.setItem("mn_chart_mode", m); } catch (e) { /* private window */ }
    }, () => {});
    return () => { live = false; };
  }, []);
  const pick = (m) => {
    picked.current = true; setMode(m);
    try { localStorage.setItem("mn_chart_mode", m); } catch (e) { /* private window */ }
    saveSettings({ chart_mode: m }).catch(() => {});
  };
  const bars = (row.prices || []).filter((b) => b && b.t && b.c != null);
  return (
    <section className="card">
      <div className="bar" style={{ marginBottom: 14 }}>
        <div className="seg" role="group" aria-label={T("Chart style")}>
          <button type="button" className={mode === "simple" ? "on" : ""} aria-pressed={mode === "simple"} onClick={() => pick("simple")}>{T("Simple")}</button>
          <button type="button" className={mode === "technical" ? "on" : ""} aria-pressed={mode === "technical"} onClick={() => pick("technical")}>{T("Technical")}</button>
          <button type="button" className={mode === "pro" ? "on" : ""} aria-pressed={mode === "pro"} onClick={() => pick("pro")} title={T("Every indicator, Sonar and its markers, chart shapes and the drawing tools")}>{T("Pro")}</button>
        </div>
        {mode === "pro" && assetKey && <button type="button" className="ghost icon bordered" onClick={() => popOut("chart", assetKey)}
          title={T("Open this chart in its own window, for another screen. It follows the asset you open here.")} aria-label={T("Open this chart in its own window, for another screen. It follows the asset you open here.")}><Icon n="external-link" size={16} /></button>}
        <span className="m">{mode === "simple" ? T("The closing price each day.") : mode === "pro" ? T("Every indicator, Sonar and its markers, chart shapes and the drawing tools") : T("Candles with volume; add indicators on the right.")}</span>
      </div>
      {bars.length < 3 ? <div className="empty">{T("No price history yet.")}</div>
        : mode === "simple" ? <Simple bars={bars} splits={splits} />
        : mode === "pro" && assetKey ? <Suspense fallback={<div className="empty" style={{ height: 520 }}>{T("Loading…")}</div>}><Pro assetKey={assetKey} who={who} title={title} account={account} /></Suspense>
        : <Technical bars={bars} pair={crypto && meta ? meta.pair : null} assetKey={assetKey} crypto={crypto} splits={splits} />}
    </section>
  );
}

export function Simple({ bars, splits }) {
  const [range, setRange] = useState("3M");
  const [hover, setHover] = useState(null);
  const box = useRef(null);
  const days = RANGES.find((r) => r[0] === range)[2];
  const since = new Date(Date.now() - days * 864e5).toISOString().slice(0, 10);
  const pts = bars.filter((b) => b.t >= since);
  const data = pts.length > 2 ? pts : bars.slice(-30);
  const vals = data.map((b) => b.c);
  const min = Math.min(...vals), max = Math.max(...vals), pad = (max - min) * 0.08 || max * 0.01 || 1;
  const W = 1000, H = 320;
  const X = (i) => (i / (data.length - 1)) * W;
  const Y = (v) => H - ((v - (min - pad)) / (max - min + 2 * pad)) * H;
  const first = data[0].c, lastc = data[data.length - 1].c, chg = (lastc / first - 1) * 100;
  const lineTone = toneColour(trendTone(chg));      // green up, red down, amber within ±2%: as every chart
  const line = data.map((b, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(b.c).toFixed(1)}`).join(" ");
  const area = `${line} L${W} ${H} L0 ${H} Z`;
  const hi = data.reduce((a, b) => (b.c > a.c ? b : a)), lo = data.reduce((a, b) => (b.c < a.c ? b : a));
  const all = bars.map((b) => b.c), sma50 = all.length >= 50 ? all.slice(-50).reduce((a, b) => a + b, 0) / 50 : null;
  const move = (e) => {
    const r = box.current.getBoundingClientRect();
    const i = Math.round(((e.clientX - r.left) / r.width) * (data.length - 1));
    setHover(Math.max(0, Math.min(data.length - 1, i)));
  };
  const h = hover != null ? data[hover] : null;
  const ticks = niceTicks(min - pad, max + pad, 4);       // the price axis on the right, with faint lines across
  return (
    <>
      <div className="bar" style={{ marginBottom: 6 }}>
        <div className="big-num">{usd(h ? h.c : lastc)} <span className={trendTone(chg)} style={{ fontSize: 15 }}>{h ? dayMonthYear(h.t) : `${pct(chg, 1)} · ${range}`}</span></div>
        <div className="chips right" role="group" aria-label={T("Period")}>
          {RANGES.map(([k]) => <button key={k} type="button" className={range === k ? "on" : ""} aria-pressed={range === k} onClick={() => setRange(k)}>{k}</button>)}
        </div>
      </div>
      <div className="chartaxis"><div className="chartbox" ref={box} onMouseMove={move} onMouseLeave={() => setHover(null)}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={T("Price chart")} style={{ width: "100%", height: H, display: "block" }}>
          {ticks.map((k) => <line key={k.v} x1="0" x2={W} y1={Y(k.v)} y2={Y(k.v)} stroke="var(--ang-border)" strokeWidth="1" vectorEffect="non-scaling-stroke" />)}
          <defs><linearGradient id="sfill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={lineTone} stopOpacity="0.16" /><stop offset="1" stopColor={lineTone} stopOpacity="0" />
          </linearGradient></defs>
          <path d={area} fill="url(#sfill)" />
          <path d={line} fill="none" stroke={lineTone} strokeWidth="2.2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
          {(splits || []).map((sp) => {
            const i = data.findIndex((b) => b.t >= sp.date);
            if (i <= 0) return null;
            return <g key={sp.date}><line x1={X(i)} x2={X(i)} y1="0" y2={H} stroke="var(--in-vio)" strokeWidth="1.5" strokeDasharray="5 4" vectorEffect="non-scaling-stroke"><title>{`${splitWord(sp.ratio)} · ${dayMonthYear(sp.date)}`}</title></line></g>;
          })}
          {h && <line x1={X(hover)} x2={X(hover)} y1="0" y2={H} stroke="var(--grey)" strokeDasharray="3 4" vectorEffect="non-scaling-stroke" />}
          {h && <circle cx={X(hover)} cy={Y(h.c)} r="5" fill={lineTone} />}
        </svg>
      </div>
      <div className="yaxisr" aria-hidden="true" style={{ width: Math.max(...ticks.map((k) => tickText(k.v, k.step).length), 3) * 7 + 2 }}>{ticks.map((k) => <span key={k.v} style={{ top: `${(Y(k.v) / H) * 100}%` }}>{tickText(k.v, k.step)}</span>)}</div></div>
      {(splits || []).filter((sp) => sp.date >= data[0].t).map((sp) => <p key={sp.date} className="splitnote"><i /> {T("{what} on {d}: the price changed because of the split, not trading.", { what: splitWord(sp.ratio), d: dayMonthYear(sp.date) })}</p>)}
      <div className="axis axisx"><span>{dayMonthYear(data[0].t)}</span><span>{dayMonthYear(data[data.length - 1].t)}</span></div>
      <div className="facts">
        <span>{T("High")} <b>{usd(hi.c)}</b> <span className="m">{dayMonthYear(hi.t)}</span></span>
        <span>{T("Low")} <b>{usd(lo.c)}</b> <span className="m">{dayMonthYear(lo.t)}</span></span>
        {sma50 && <span>{T("50-day average")} <b>{usd(sma50)}</b> <span className={trendTone((lastc / sma50 - 1) * 100)}>{T("price {p} from it", { p: pct((lastc / sma50 - 1) * 100, 0) })}</span></span>}
      </div>
    </>
  );
}

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || undefined;
const sma = (rows, n) => rows.map((r, i) => (i < n - 1 ? null : { time: r.time, value: rows.slice(i - n + 1, i + 1).reduce((a, b) => a + b.close, 0) / n })).filter(Boolean);
function weekly(rows) {
  const out = [];
  rows.forEach((r) => {
    const d = new Date(r.time * 1000); const monday = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - ((d.getUTCDay() + 6) % 7)));
    const t = Math.floor(monday.getTime() / 1000), w = out[out.length - 1];
    if (!w || w.time !== t) out.push({ ...r, time: t });
    else { w.high = Math.max(w.high, r.high); w.low = Math.min(w.low, r.low); w.close = r.close; w.volume += r.volume || 0; }
  });
  return out;
}

// Indicators worked out in the browser from the candles shown (the classic definitions: RSI 14, MACD 12/26/9,
// Bollinger 20 with 2 standard deviations).
function rsi(rows, n = 14) {
  const out = []; let g = 0, l = 0;
  for (let i = 1; i < rows.length; i++) {
    const d = rows[i].close - rows[i - 1].close, up = Math.max(d, 0), dn = Math.max(-d, 0);
    if (i <= n) { g += up / n; l += dn / n; if (i < n) continue; }
    else { g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n; }
    out.push({ time: rows[i].time, value: l === 0 ? 100 : 100 - 100 / (1 + g / l) });
  }
  return out;
}
const ema = (vals, n) => { const k = 2 / (n + 1); let e = null; return vals.map((v) => (e = e == null ? v : v * k + e * (1 - k))); };
function macd(rows) {
  const c = rows.map((r) => r.close), a = ema(c, 12), b = ema(c, 26), line = a.map((x, i) => x - b[i]), sig = ema(line, 9);
  return rows.map((r, i) => ({ time: r.time, line: line[i], signal: sig[i], hist: line[i] - sig[i] })).slice(26);
}
function bollinger(rows, n = 20, k = 2) {
  const out = [];
  for (let i = n - 1; i < rows.length; i++) {
    const w = rows.slice(i - n + 1, i + 1).map((r) => r.close), m = w.reduce((a, b) => a + b, 0) / n;
    const sd = Math.sqrt(w.reduce((a, b) => a + (b - m) ** 2, 0) / n);
    out.push({ time: rows[i].time, mid: m, up: m + k * sd, lo: m - k * sd });
  }
  return out;
}

const IND = () => [["ma", T("Moving averages")], ["bb", T("Bollinger bands")], ["rsi", "RSI"], ["macd", "MACD"], ["sonar", "Sonar"], ["sent", T("News sentiment")]];

function Technical({ bars, pair, assetKey, crypto, splits }) {
  const frames = pair ? [["1h", T("1 hour")], ["4h", T("4 hours")], ["1d", T("Daily")], ["1w", T("Weekly")]] : [["1d", T("Daily")], ["1w", T("Weekly")]];
  const [tf, setTf] = useState("1d");
  const [rows, setRows] = useState(null);
  const [err, setErr] = useState("");
  const [fetching, setFetching] = useState(false);
  const [on, setOn] = useState(() => { try { return JSON.parse(localStorage.getItem("mn_chart_ind")) || { ma: true, draw: true }; } catch (e) { return { ma: true, draw: true }; } });
  const flip = (k) => setOn((o) => { const n = { ...o, [k]: !o[k] }; try { localStorage.setItem("mn_chart_ind", JSON.stringify(n)); } catch (e) { /* private window */ } return n; });
  const box = useRef(null), btns = useRef(null), rbox = useRef(null), mbox = useRef(null), sbox = useRef(null), nbox = useRef(null), view = useRef(null);
  const market = crypto ? "crypto" : "stock";
  // 📰 The asset's and its market's news sentiment, read once when the pane is first switched on.
  const [sent, setSent] = useState(null);
  useEffect(() => {
    let live = true;
    if (on.sent && assetKey && !sent) sentimentHistory([assetKey, market]).then((h) => live && setSent(h)).catch(() => live && setSent({}));
    return () => { live = false; };
  }, [on.sent, assetKey]);
  const [son, setSon] = useState(null);
  useEffect(() => {
    let live = true; setSon(null);
    if (on.sonar && rows && rows.length >= 40) loadSonar(rows).then((d) => live && setSon(d)).catch(() => live && setSon({ error: true }));
    return () => { live = false; };
  }, [rows, on.sonar]);
  const daily = useMemo(() => bars.map((b) => ({ time: Math.floor(new Date(b.t + "T00:00:00Z").getTime() / 1000), open: b.o ?? b.c, high: b.h ?? b.c, low: b.l ?? b.c, close: b.c, volume: b.v || 0 })), [bars]);

  useEffect(() => {
    let live = true; setErr("");
    if (tf === "1d") { setRows(daily); return; }
    if (tf === "1w" && !pair) { setRows(weekly(daily)); return; }
    setFetching(true);         // ⚡ the old candles stay, dimmed, until the new size arrives
    candles(pair, tf).then((r) => { if (live) { setRows(r); setFetching(false); } })
      .catch(() => { if (live) { setFetching(false); setErr(T("Binance's candles couldn't load just now; showing daily candles.")); setRows(daily); } });
    return () => { live = false; setFetching(false); };
  }, [tf, pair, daily]);

  useEffect(() => {
    if (!rows || !box.current) return;
    const text = css("--ang-muted"), grid = css("--ang-border"), good = css("--good"), bad = css("--bad"), gold = css("--gold") || "#c69420", grey = css("--grey") || "#8a94a3";
    const base = (h, extra) => ({ height: h, layout: { background: { color: "transparent" }, textColor: text, fontFamily: "Inter, system-ui, sans-serif" },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } }, rightPriceScale: { borderColor: grid, minimumWidth: 0 },
      timeScale: { borderColor: grid, timeVisible: tf === "1h" || tf === "4h" }, crosshair: { mode: CrosshairMode.Normal }, autoSize: true, ...(extra || {}) });
    const charts = [];
    // Every chart can be dragged and zoomed, and all of them move together (Angus, 3 Dec 2026: a lower strip used to
    // move on its own). Up-and-down touches on the lower strips still scroll the page on a phone.
    const fixedX = { handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false } };
    // A lower strip with a blank point for every candle, so its candle count matches the main chart's and the charts
    // line up when they move together (3 Dec 2026: RSI and MACD start after their warm-up and sat shifted left).
    const strip = (el, h) => {
      const ch = createChart(el, base(h, { timeScale: { visible: false }, ...fixedX })); charts.push(ch);
      ch.addSeries(LineSeries, { visible: false, priceLineVisible: false, lastValueVisible: false }).setData(rows.map((r) => ({ time: r.time })));
      return ch;
    };
    const chart = createChart(box.current, base(420)); charts.push(chart);
    // Enough decimals for small prices (8 Dec 2026: a coin at 0.05 had every label read 0.05 or 0.04): about four
    // significant figures below 1, two decimals from 1 up.
    const last = rows.length ? Math.abs(rows[rows.length - 1].close) : 1;
    const dp = last >= 1 || !last ? 2 : Math.min(8, Math.ceil(-Math.log10(last)) + 3);
    const priceFormat = { type: "price", precision: dp, minMove: 10 ** -dp };
    const c = chart.addSeries(CandlestickSeries, { upColor: good, downColor: bad, borderVisible: false, wickUpColor: good, wickDownColor: bad, priceFormat });
    c.setData(rows);
    const v = chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceScaleId: "vol", color: grid });
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    v.setData(rows.map((r) => ({ time: r.time, value: r.volume || 0, color: r.close >= r.open ? "rgba(0,127,115,.28)" : "rgba(194,51,63,.28)" })));
    const line = (ch, color, data, w = 2, style = 0) => { const sr = ch.addSeries(LineSeries, { color, lineWidth: w, lineStyle: style, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, ...(ch === chart ? { priceFormat } : {}) }); sr.setData(data); return sr; };
    if (splits && splits.length && (tf === "1d" || tf === "1w")) {      // ✂️ share splits, marked on their candle
      const vio = css("--in-vio") || "#6d28d9";
      const marks = splits.map((sp) => { const at = Math.floor(new Date(sp.date + "T00:00:00Z").getTime() / 1000); const r = rows.find((x) => x.time >= at - (tf === "1w" ? 6 * 86400 : 0)); return r ? { time: r.time, position: "aboveBar", color: vio, shape: "arrowDown", text: splitWord(sp.ratio) } : null; }).filter(Boolean);
      if (marks.length) createSeriesMarkers(c, marks);
    }
    if (on.ma) { line(chart, gold, sma(rows, 50)); line(chart, grey, sma(rows, 200)); }
    if (on.bb) { const b = bollinger(rows); const col = "rgba(41,98,255,.65)"; line(chart, col, b.map((x) => ({ time: x.time, value: x.up })), 1); line(chart, col, b.map((x) => ({ time: x.time, value: x.lo })), 1); line(chart, col, b.map((x) => ({ time: x.time, value: x.mid })), 1, 2); }
    if (on.rsi && rbox.current) {
      const rc = strip(rbox.current, 130);
      const rs = line(rc, "#7e57c2", rsi(rows), 2);
      rs.createPriceLine({ price: 70, color: bad, lineWidth: 1, lineStyle: 2, axisLabelVisible: true });
      rs.createPriceLine({ price: 30, color: good, lineWidth: 1, lineStyle: 2, axisLabelVisible: true });
    }
    if (on.macd && mbox.current) {
      const mc = strip(mbox.current, 130);
      const m = macd(rows);
      const h = mc.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false });
      h.setData(m.map((x) => ({ time: x.time, value: x.hist, color: x.hist >= 0 ? "rgba(0,127,115,.5)" : "rgba(194,51,63,.5)" })));
      line(mc, "#2962ff", m.map((x) => ({ time: x.time, value: x.line })), 2); line(mc, "#ff9800", m.map((x) => ({ time: x.time, value: x.signal })), 2);
    }
    if (on.sonar && sbox.current && son && !son.error) {
      const sc = strip(sbox.current, 150);
      const pts = (k) => son.time.map((t, i) => (son[k][i] == null ? null : { time: t, value: son[k][i] })).filter(Boolean);
      const mf = sc.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false });
      mf.setData(pts("mf").map((x) => ({ ...x, color: x.value >= 0 ? "rgba(0,127,115,.35)" : "rgba(194,51,63,.35)" })));
      line(sc, "#7fd3f0", pts("wt1"), 2);
      const w2 = line(sc, "#2962ff", pts("wt2"), 2);
      w2.createPriceLine({ price: 53, color: bad, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
      w2.createPriceLine({ price: -53, color: good, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
      createSeriesMarkers(w2, son.time.flatMap((t, i) => son.buy[i] ? [{ time: t, position: "belowBar", color: good, shape: "circle", size: 1.4 }]
        : son.sell[i] ? [{ time: t, position: "aboveBar", color: bad, shape: "circle", size: 1.4 }] : []));
    }
    if (on.sent && nbox.current && sent) {
      const nc = strip(nbox.current, 140);
      const times = rows.map((r) => r.time);
      const pts = (vals) => rows.map((r, i) => (vals[i] == null ? { time: r.time } : { time: r.time, value: vals[i] }));
      const fixed = { autoscaleInfoProvider: () => ({ priceRange: { minValue: -100, maxValue: 100 } }) };
      const a = nc.addSeries(LineSeries, { color: gold, lineWidth: 2, priceLineVisible: false, lastValueVisible: true, ...fixed });
      a.setData(pts(stepAt(sent[assetKey] || [], times)));
      const m = nc.addSeries(LineSeries, { color: "#5b8def", lineWidth: 2, lineStyle: 2, priceLineVisible: false, lastValueVisible: true, ...fixed });
      m.setData(pts(stepAt(sent[market] || [], times)));
      a.createPriceLine({ price: 0, color: grey, lineWidth: 1, lineStyle: 1, axisLabelVisible: false });
    }
    // Whichever chart is dragged or zoomed, the others follow it.
    let moving = false;
    const follows = charts.map((src) => {
      const fn = (r) => {
        if (!r || moving) return;
        moving = true;
        charts.forEach((ch) => { if (ch !== src) ch.timeScale().setVisibleLogicalRange(r); });
        moving = false;
      };
      src.timeScale().subscribeVisibleLogicalRangeChange(fn);
      return [src, fn];
    });
    // The price scale only as wide as its labels need, the same on every strip so they line up (8 Dec 2026, Angus: a
    // fixed 64px left a gap at the right on a phone, so the chart stopped short of the page's margin).
    let fitting = 0;
    const widen = () => {              // the widest strip's labels set every strip's width
      const w = Math.max(0, ...charts.map((ch) => ch.priceScale("right").width()));
      charts.forEach((ch) => ch.applyOptions({ rightPriceScale: { minimumWidth: w } }));
      if (btns.current) btns.current.style.right = `${w + 8}px`;
    };
    const fit = () => { cancelAnimationFrame(fitting); fitting = requestAnimationFrame(widen); };
    charts.forEach((ch) => ch.timeScale().subscribeVisibleLogicalRangeChange(fit));
    const shown = tf === "1w" ? 104 : 160;
    const start = () => chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, rows.length - shown), to: rows.length + 2 });
    if (rows.length > shown) start();
    // ⟳ back to how the chart opened; → the latest candle at the right, keeping the zoom (Angus, 3 Dec 2026)
    view.current = { reset: start, latest: () => {     // the same width of view, slid so the newest candle sits at the right
      const r = chart.timeScale().getVisibleLogicalRange(); const w = r ? r.to - r.from : shown;
      chart.timeScale().setVisibleLogicalRange({ from: rows.length + 2 - w, to: rows.length + 2 });
    } };
    fitting = requestAnimationFrame(() => requestAnimationFrame(widen));
    return () => {
      cancelAnimationFrame(fitting);
      follows.forEach(([ch, fn]) => ch.timeScale().unsubscribeVisibleLogicalRangeChange(fn));
      charts.forEach((ch) => { ch.timeScale().unsubscribeVisibleLogicalRangeChange(fit); ch.remove(); });
    };
  }, [rows, on, son, sent]);

  return (
    <>
      <div className="bar" style={{ marginBottom: 8 }}>
        <div className="chips" role="group" aria-label={T("Candle size")}>
          {frames.map(([k, l]) => <button key={k} type="button" className={tf === k ? "on" : ""} aria-pressed={tf === k} onClick={() => setTf(k)}>{l}</button>)}
          <Busy on={fetching} />
        </div>
        <div className="chips right ind" role="group" aria-label={T("Indicators")}>
          {IND().map(([k, l]) => <button key={k} type="button" className={on[k] ? "on" : ""} aria-pressed={!!on[k]} onClick={() => flip(k)}>{l}</button>)}
        </div>
      </div>
      {err && <p className="sub">{err}</p>}
      {!rows ? <div className="empty" style={{ height: 420 }}>{T("Loading…")}</div> : (
        <>
          <div className="chwrap">
            <div ref={box} style={{ height: 420 }} className={fetching ? "switching" : ""} />
            <div className="chbtns" ref={btns}>
              <button type="button" className="ghost icon" onClick={() => view.current && view.current.reset()} title={T("Reset the chart's view")} aria-label={T("Reset the chart's view")}><Icon n="refresh-cw" size={15} /></button>
              <button type="button" className="ghost icon" onClick={() => view.current && view.current.latest()} title={T("Go to the latest candle")} aria-label={T("Go to the latest candle")}><Icon n="arrow-right" size={15} /></button>
            </div>
          </div>
          {on.rsi && <><div className="sublabel">RSI (14)</div><div ref={rbox} style={{ height: 130 }} /></>}
          {on.macd && <><div className="sublabel">MACD (12, 26, 9)</div><div ref={mbox} style={{ height: 130 }} /></>}
          {on.sent && <><div className="sublabel">{T("News sentiment, −100 to +100")} <span className="sentleg"><i style={{ background: "var(--gold)" }} />{T("This asset")} <i className="dash" />{crypto ? T("Crypto market") : T("Stock market")}</span></div>
            {!sent ? <p className="sub" style={{ height: 140 }}>{T("Loading…")}</p> : <div ref={nbox} style={{ height: 140 }} />}</>}
          {on.sonar && <><div className="sublabel">{T("Sonar: the two waves, candle pressure, and big dots where the waves cross at an extreme")}</div>
            {son && son.error ? <p className="sub">{T("Sonar couldn't be worked out just now.")}</p> : !son ? <p className="sub" style={{ height: 150 }}>{T("Working out Sonar…")}</p> : <div ref={sbox} style={{ height: 150 }} />}</>}
        </>
      )}
      <div className="legend" style={{ marginTop: 8 }}>
        {on.ma && <><span><i style={{ background: "var(--gold)" }} />{T("Average of 50 candles")}</span><span><i style={{ background: "var(--grey)" }} />{T("Average of 200 candles")}</span></>}
        {on.bb && <span><i style={{ background: "rgba(41,98,255,.65)" }} />{T("Bollinger bands (20, 2)")}</span>}
      </div>
    </>
  );
}
