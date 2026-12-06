import React, { useEffect, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import { usd, compact, pct, clock, stamp } from "../../lib/format.js";
import { assetOrderBook } from "../../lib/service.js";

// 📚 The order-book heatmap (5 Dec 2026, from Drew's CoinGlass screens): the buy and sell orders waiting in Binance's
// futures order book at each price over the last day (recorded by the data service once a minute), as glowing
// streaks behind the 5-minute candles. Brighter means more money waiting; a long streak means it sat there a long
// time. Underneath: the nearest big buy wall below the price and sell wall above it.
const H = 420;

function colour(t) {                     // dark blue → blue → teal → green → yellow, as heatmaps are usually drawn
  const st = [[0, [22, 20, 80]], [0.3, [45, 70, 190]], [0.55, [35, 170, 175]], [0.78, [150, 220, 90]], [1, [255, 228, 60]]];
  for (let i = 1; i < st.length; i++) if (t <= st[i][0]) {
    const [a0, a] = st[i - 1], [b0, b] = st[i], k = (t - a0) / (b0 - a0);
    return `rgb(${a.map((v, j) => Math.round(v + (b[j] - v) * k)).join(",")})`;
  }
  return "rgb(255,228,60)";
}

export default function OrderBookHeat({ assetKey }) {
  const [d, setD] = useState(undefined);
  const box = useRef(null), cv = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    let live = true;
    const load = () => assetOrderBook(assetKey).then((x) => live && setD(x)).catch(() => live && setD(null));
    load();
    const id = setInterval(load, 60000);                   // a new picture every minute
    return () => { live = false; clearInterval(id); };
  }, [assetKey]);
  useEffect(() => {
    if (!box.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, [d && d.available]);
  const pics = (d && d.pictures) || [];
  // While the recording is younger than a day, show it with an hour of candles before it, so the streaks aren't a
  // sliver at the right-hand edge of a whole day.
  const from = pics.length && (d.minutes || 0) < 60 * 20 ? pics[0][0] - 3600 : 0;
  const candles = ((d && d.candles) || []).filter((k) => k[0] >= from);
  useEffect(() => {
    const c = cv.current;
    if (!c || !w || !pics.length) return;
    const dpr = window.devicePixelRatio || 1, R = w < 520 ? 58 : 72, BOT = 22, pw = w - R, ph = H - BOT;
    c.width = w * dpr; c.height = H * dpr; c.style.width = w + "px"; c.style.height = H + "px";
    const g = c.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = "#0b0c1f"; g.fillRect(0, 0, pw, ph);
    // the span shown: the candles' range with a margin, and the time from the first picture (or candle) to now
    const lows = candles.map((k) => k[3]), highs = candles.map((k) => k[2]);
    const mid = pics[pics.length - 1][1];
    let lo = lows.length ? Math.min(...lows) : mid * 0.96, hi = highs.length ? Math.max(...highs) : mid * 1.04;
    const pad = (hi - lo) * 0.25 || mid * 0.02; lo -= pad; hi += pad;
    const t0 = Math.min(pics[0][0], candles.length ? candles[0][0] : pics[0][0]), t1 = Math.max(Date.now() / 1000, pics[pics.length - 1][0] + 60);
    const X = (t) => ((t - t0) / (t1 - t0)) * pw, Y = (p) => ph - ((p - lo) / (hi - lo)) * ph;
    const all = pics.flatMap((p) => p[3].map((b) => b[1]));
    const top = Math.max(1, all.sort((a, b) => a - b)[Math.floor(all.length * 0.985)] || 1);
    pics.forEach(([t, m, step, bands], i) => {
      const x0 = X(t), x1 = i + 1 < pics.length ? X(pics[i + 1][0]) : X(t1);
      bands.forEach(([k, v]) => {
        const p = m + k * step;
        if (p < lo || p > hi) return;
        const s = Math.min(1, Math.sqrt(v / top));
        if (s < 0.08) return;
        g.globalAlpha = Math.min(1, 0.25 + s);
        g.fillStyle = colour(s);
        const y = Y(p + step / 2), hgt = Math.max(1.2, Y(p - step / 2) - y);
        g.fillRect(x0, y, Math.max(1, x1 - x0 + 0.5), hgt);
      });
    });
    g.globalAlpha = 1;
    const cw = candles.length > 1 ? (X(candles[1][0]) - X(candles[0][0])) : 3;
    candles.forEach(([t, o, h, l, c]) => {
      const x = X(t) + cw / 2, up = c >= o;
      g.strokeStyle = g.fillStyle = up ? "#22c39a" : "#ef5b6b";
      g.beginPath(); g.moveTo(x, Y(h)); g.lineTo(x, Y(l)); g.stroke();
      const y1 = Y(Math.max(o, c)), y2 = Y(Math.min(o, c));
      g.fillRect(x - cw * 0.35, y1, Math.max(1, cw * 0.7), Math.max(1, y2 - y1));
    });
    const last = candles.length ? candles[candles.length - 1][4] : mid;
    g.strokeStyle = "#f0b93c"; g.setLineDash([3, 4]); g.beginPath(); g.moveTo(0, Y(last)); g.lineTo(pw, Y(last)); g.stroke(); g.setLineDash([]);
    g.fillStyle = "#9ca3af"; g.font = "12px Inter, system-ui, sans-serif";
    for (let k = 0; k <= 5; k++) { const p = lo + ((hi - lo) * k) / 5; g.fillText(usd(p), pw + 6, Math.max(12, Math.min(ph - 2, Y(p) + 4))); }
    // times along the bottom: fewer on a phone, the first from the left edge and the last ending at the right edge
    const nT = w < 520 ? 2 : 4;
    for (let k = 0; k <= nT; k++) {
      const t = t0 + ((t1 - t0) * k) / nT;
      g.textAlign = k === 0 ? "left" : k === nT ? "right" : "center";
      g.fillText(clock(new Date(t * 1000).toISOString()), k === nT ? pw : X(t), H - 6);
    }
    g.textAlign = "left";
  }, [w, d]);
  if (d === undefined) return <p className="sub">{T("Loading…")}</p>;
  if (!d || !d.available) return null;
  const walls = d.walls || {};
  if (!pics.length) return <p className="sub">{T("The order book is being recorded from now on; the heatmap fills in over the next hours.")}</p>;
  const hours = Math.max(1, Math.round((d.minutes || 0) / 60));
  return (
    <div className="obheat">
      <div ref={box} className="obbox"><canvas ref={cv} role="img" aria-label={T("Waiting buy and sell orders by price over time, behind the 5-minute candles")} /></div>
      <div className="oblevels">
        <div>{walls.below ? <><span className="m">{T("Below · nearest buy wall")}</span><b className="good">{usd(walls.below.price)}</b> <span>{compact(walls.below.usd)}</span><span className="m">{pct(walls.below.gap, 2)}</span></> : <span className="m">{T("No big buy wall within 3% below")}</span>}</div>
        <div className="c"><span className="m">{T("Price {p}", { p: usd(walls.mid) })}</span><span className="m">{stamp(new Date(walls.at * 1000).toISOString())}</span></div>
        <div className="r">{walls.above ? <><span className="m">{T("Above · nearest sell wall")}</span><b className="bad">{usd(walls.above.price)}</b> <span>{compact(walls.above.usd)}</span><span className="m">{pct(walls.above.gap, 2)}</span></> : <span className="m">{T("No big sell wall within 3% above")}</span>}</div>
      </div>
      <p className="sub">{d.minutes < 60 * 20 ? (hours <= 1 ? T("Recorded for the last hour so far; it fills in to a full day.") : T("Recorded for the last {n} hours so far; it fills in to a full day.", { n: hours })) + " " : ""}{T("A wall is a price band with at least four times the money of the bands around it. Walls can be pulled at any moment: one that vanishes tells you as much as one that holds. Data: Binance futures order book, recorded by MarketNavi every minute.")}</p>
    </div>
  );
}
