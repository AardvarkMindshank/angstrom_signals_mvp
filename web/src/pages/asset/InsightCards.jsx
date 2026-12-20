import React, { useEffect, useRef, useState } from "react";
import { T } from "../../lib/i18n.js";
import { usd, pct, compact, dayMonth, dayMonthYear, dateWeekday, monthNames, num } from "../../lib/format.js";
import { assetCrowding, assetDvol } from "../../lib/service.js";
import { RATING } from "./InsightsHead.jsx";
import { reportsDone, typicalMove, ratingSplit, analystMoves, insiderCluster, squeezeWord, volMove, dvolWord, median } from "../../lib/insights.js";
import { trendTone, toneColour, lineChange } from "../../lib/trend.js";

// 🔎 Cards on the Earnings & options tab (stocks) and the Derivatives tab (coins), 6 Dec 2026, mock-ups 4 to 9 of
// "New asset insights": what analysts say, how the price moves on earnings, the move the options market expects,
// director dealings, ownership and short interest, and how the futures crowd is leaning. Every card is hidden
// when its data isn't there yet, rather than showing an empty frame.

const signedTone = (v) => (v == null ? "" : v > 0 ? "good" : v < 0 ? "bad" : "");
const DAY = 864e5;
const daysUntil = (d) => (d ? Math.round((new Date(String(d).slice(0, 10) + "T12:00:00Z") - Date.now()) / DAY) : null);

// The violet box under a card: one of the new readings, recorded daily for the signal library.
export function NewReading({ name, value, scale, tone, children }) {
  if (value == null) return null;
  return (
    <div className="inread">
      <div className="inrow"><b>{T("New reading: {name}", { name })}</b><span className={"inrv " + (tone || signedTone(value))}>{scale === "0-100" ? `${value} / 100` : (value > 0 ? "+" : value < 0 ? "−" : "") + Math.abs(value)}</span></div>
      <span>{children}</span>
    </div>
  );
}

// ---- 4 · What analysts say ----------------------------------------------------------------------------------------

export function Analysts({ ins, price }) {
  const a = (ins && ins.analysts) || {};
  const split = ratingSplit(a.trend);
  const tg = a.target || {};
  if (!a.count && !split) return null;
  const moves = analystMoves(a.actions, 30);
  const months = monthNames(), now = new Date();
  const trend = ["-3m", "-2m", "-1m", "0m"].map((p) => {
    const r = (a.trend || []).find((x) => x.period === p);
    const m = (now.getMonth() + 12 + Number(p.replace("m", ""))) % 12;
    return r ? { m: months[m], sb: r.sb, b: r.b, h: r.h, s: (r.s || 0) + (r.ss || 0), t: r.sb + r.b + r.h + r.s + r.ss } : null;
  }).filter(Boolean);
  const top = Math.max(1, ...trend.map((x) => x.t));
  const share = (x) => (x && x.t ? (x.sb + x.b) / x.t : null);
  const first = trend[0], last = trend[trend.length - 1];
  const drift = first && last && share(first) != null ? share(last) - share(first) : null;
  const word = drift == null ? null : drift > 0.04 ? "up" : drift < -0.04 ? "down" : "flat";
  const lo = tg.low, hi = tg.high, mean = tg.mean;
  const scaleLo = Math.min(lo || Infinity, price || Infinity), scaleHi = Math.max(hi || 0, price || 0);
  const at = (v) => 4 + 92 * (scaleHi > scaleLo ? (v - scaleLo) / (scaleHi - scaleLo) : 0.5);
  const room = mean && price ? (mean / price - 1) * 100 : null;
  const colours = ["sb", "b", "h", "s", "ss"];
  const names = [T("Strong buy"), T("Buy"), T("Hold"), T("Sell"), T("Strong sell")];
  return (
    <section className="card incards">
      <h2>{T("What analysts say")}</h2>
      <div className="incard">
        <div className="inrow"><span className="m">{T("Consensus of {n} analysts", { n: (split && split.total) || a.count })}</span><b className={"inbig " + ({ strong_buy: "good", buy: "good", underperform: "bad", sell: "bad" }[a.key] || "")}>{RATING()[a.key] || "—"}</b></div>
        {split && (<>
          <div className="instack" role="img" aria-label={names.map((n, i) => `${n} ${split.parts[i]}`).join(", ")}>
            {split.parts.map((v, i) => v ? <i key={i} className={colours[i]} style={{ width: (v / split.total) * 100 + "%" }} title={`${names[i]}: ${v}`}>{v / split.total >= 0.07 ? v : ""}</i> : null)}
          </div>
          <div className="inrow lbl"><span>{names[0]}</span><span>{names[1]}</span><span>{names[2]}</span><span>{names[3]}</span></div>
        </>)}
      </div>
      {mean && price && lo && hi ? (
        <div className="incard">
          <div className="inrow"><b>{T("Price targets, 12 months")}</b></div>
          <div className="intgt" role="img" aria-label={T("Targets from {lo} to {hi}, average {avg}; the price is {now}.", { lo: usd(lo), hi: usd(hi), avg: usd(mean), now: usd(price) })}>
            <i className="intrack" style={{ left: at(lo) + "%", width: at(hi) - at(lo) + "%" }} />
            <i className={"inroom " + (room >= 0 ? "good" : "bad")} style={{ left: Math.min(at(price), at(mean)) + "%", width: Math.abs(at(mean) - at(price)) + "%" }} />
            <i className="inwhisk" style={{ left: at(lo) + "%" }} /><i className="inwhisk" style={{ left: at(hi) + "%" }} />
            <i className={"inavg " + (room >= 0 ? "good" : "bad")} style={{ left: at(mean) + "%" }} />
            <span className={"inavgl " + (room >= 0 ? "good" : "bad")} style={{ left: Math.max(12, Math.min(88, at(mean))) + "%" }}>{T("average {p}", { p: usd(mean) })}</span>
            <i className="indot" style={{ left: at(price) + "%" }} />
            <span className="innowb" style={{ left: Math.max(12, Math.min(88, at(price))) + "%" }}>{T("now {p}", { p: usd(price) })}</span>
            <span className="inlo">{T("low {p}", { p: usd(lo) })}</span><span className="inhi">{T("high {p}", { p: usd(hi) })}</span>
          </div>
          <span className="inp">{room >= 0 ? T("The average target is {p} above today's price.", { p: pct(room, 1, false) }) : T("The average target is {p} below today's price.", { p: pct(-room, 1, false) })}{" "}{T("The shading runs from the price to the average target; the whiskers mark the lowest and highest.")}</span>
        </div>
      ) : null}
      {trend.length >= 2 && (
        <div className="incard">
          <div className="inrow"><b>{T("Which way they're moving")}</b>{word && <span className={"inpill " + (word === "up" ? "low" : word === "down" ? "high" : "flat")}>{word === "up" ? T("Improving") : word === "down" ? T("Weakening") : T("Steady")}</span>}</div>
          <div className="inmonths" aria-hidden="true">
            {trend.map((x) => (
              <div key={x.m}>
                <div className="inmcol" style={{ height: 76 * (x.t / top) }}>
                  {x.s ? <i className="s" style={{ flex: x.s }} /> : null}<i className="h" style={{ flex: x.h }} /><i className="b" style={{ flex: x.b }} /><i className="sb" style={{ flex: x.sb }} />
                </div>
                <span className="lbl">{x.m}</span>
              </div>
            ))}
          </div>
          <div className="intiles three">
            <div className="good"><b>{moves.up}</b><span>{T("upgrades, 30 days")}</span></div>
            <div className="bad"><b>{moves.down}</b><span>{T("downgrades, 30 days")}</span></div>
            <div className={moves.target == null ? "" : moves.target >= 0 ? "good" : "bad"}><b>{moves.target == null ? "—" : pct(moves.target, 1)}</b><span>{T("average target change, 30 days")}</span></div>
          </div>
          {first && last && <span className="inp">{T("Buy and strong-buy ratings went from {a} to {b} of {n} over four months.", { a: first.sb + first.b, b: last.sb + last.b, n: last.t })} {T("Changes in views tend to matter more than the views themselves.")}</span>}
        </div>
      )}
      <NewReading name={T("Analyst momentum")} value={ins.readings && ins.readings.analyst_momentum}>
        {T("Upgrades minus downgrades and the change in the average target over 30 days, scored −100 to +100 like Trend and Flow. Recorded daily, and usable in Groups and Sets.")}
      </NewReading>
      <p className="sub">{T("What analysts publish, from Yahoo Finance, checked daily. Not a recommendation.")}</p>
    </section>
  );
}

// ---- 5 · How it moves on earnings ----------------------------------------------------------------------------------

const quarterLabel = (at) => { const d = new Date(String(at).slice(0, 10) + "T12:00:00Z"); return `${monthNames()[d.getUTCMonth()]} ${String(d.getUTCFullYear()).slice(2)}`; };
// Yahoo stamps a report in New York time: from 16:00 there it is after the close, before 09:30 before the open.
const sessionWord = (at) => {
  if (!String(at).includes("T")) return "";
  const d = new Date(at);
  if (isNaN(d)) return "";
  const [h, m] = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hour12: false }).format(d).split(":").map(Number);
  return h >= 16 ? T("after the close") : h * 60 + m < 570 ? T("before the open") : "";
};

function Bars({ values, unit, colours, height }) {
  const top = Math.max(1, ...values.map((v) => Math.abs(v || 0)));
  const half = height / 2 - 14;
  return (
    <div className="inbars" style={{ height }} aria-hidden="true">
      <i className="inzero" style={{ top: height / 2 }} />
      {values.map((v, i) => {
        const h = v == null ? 0 : Math.max(2, (Math.abs(v) / top) * half);
        const up = (v || 0) >= 0;
        return (
          <div key={i} className="inbarc">
            {v != null && <i className={up ? colours[0] : colours[1]} style={up ? { bottom: height / 2, height: h } : { top: height / 2, height: h }} />}
            {v != null && <span className={up ? colours[0] : colours[1]} style={up ? { bottom: height / 2 + h + 1 } : { top: height / 2 + h + 1 }}>{(v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(unit === "%" ? 0 : 1) + (unit === "%" ? "%" : "")}</span>}
          </div>
        );
      })}
    </div>
  );
}

export function EarningsReaction({ ins, row }) {
  const done = reportsDone(ins);
  if (done.length < 3) return null;
  const next = ((ins && ins.earnings) || []).find((r) => r.actual == null && String(r.at).slice(0, 10) >= new Date().toISOString().slice(0, 10));
  const nextDay = row.next_earnings || (next && String(next.at).slice(0, 10));
  const days = daysUntil(nextDay);
  const beats = done.filter((r) => (r.surprise || 0) > 0);
  const moved = done.filter((r) => r.move != null);
  const usual = typicalMove(ins);
  const worst = moved.length ? Math.min(...moved.map((r) => r.move)) : null;
  const best = moved.length ? Math.max(...moved.map((r) => r.move)) : null;
  const beatUp = beats.filter((r) => (r.move || 0) > 0).length, beatDown = beats.filter((r) => r.move != null && r.move < 0).length;
  const em = ins.expected_move;
  return (
    <section className="card incards">
      <h2>{T("How it moves on earnings")}</h2>
      <p className="sub">{T("The last {n} reports.", { n: done.length })}{nextDay ? <> {T("Next:")} <b className="inco">{dateWeekday(nextDay)}{next && sessionWord(next.at) ? `, ${sessionWord(next.at)}` : ""}</b>{days != null && days >= 0 ? ` · ${days === 0 ? T("today") : days === 1 ? T("tomorrow") : T("in {n} days", { n: days })}` : ""}</> : null}</p>
      <div className="intiles three">
        <div className="ind"><b>{T("{a} of {b}", { a: beats.length, b: done.length })}</b><span>{T("beat forecasts")}</span></div>
        <div><b>{usual != null ? `±${usual.toFixed(1)}%` : "—"}</b><span>{T("typical move next day")}</span></div>
        {worst != null && worst < 0 ? <div className="bad"><b>{pct(worst, 1)}</b><span>{T("biggest drop")}</span></div> : <div className="good"><b>{best != null ? pct(best, 1) : "—"}</b><span>{T("biggest rise")}</span></div>}
      </div>
      <div className="incard">
        <div className="inrow"><b>{T("Earnings vs forecast")}</b><span className="lbl"><span className="ind">■</span> {T("beat")} <span className="inmiss">■</span> {T("miss")}</span></div>
        <Bars values={done.map((r) => r.surprise)} unit="%" colours={["ind", "inmiss"]} height={104} />
        <div className="inrow"><b>{T("Price the next day")}</b><span className="lbl"><span className="good">■</span> {T("up")} <span className="bad">■</span> {T("down")}</span></div>
        <Bars values={done.map((r) => r.move)} unit="" colours={["good", "bad"]} height={124} />
        <div className="inqs">{done.map((r) => <span key={r.at}>{quarterLabel(r.at)}</span>)}</div>
      </div>
      <div className="innote plain">
        <b>{T("What this shows")}</b>
        <span>
          {beats.length ? T("A beat doesn't promise a rise: after {n} beats the price rose {u} times and fell {d}.", { n: beats.length, u: beatUp, d: beatDown }) + " " : ""}
          {usual != null ? T("The move is usually about {p}%, so a safety exit closer than that is likely to be hit on the day.", { p: usual.toFixed(1) }) : ""}
          {em && usual != null ? " " + (em.pct > usual * 1.1 ? T("Options price in ±{p}% this time, more than usual.", { p: em.pct.toFixed(1) }) : em.pct < usual * 0.9 ? T("Options price in ±{p}% this time, less than usual.", { p: em.pct.toFixed(1) }) : T("Options price in ±{p}% this time, about the usual.", { p: em.pct.toFixed(1) })) : ""}
        </span>
      </div>
      <NewReading name={T("Earnings drift")} value={ins.readings && ins.readings.earnings_drift}>
        {T("After a clear beat or miss and a first-day move the same way, prices often keep drifting that way for weeks. Fades to 0 over 60 days.")}
      </NewReading>
      <p className="sub">{T("Forecasts and results from Yahoo Finance; the next-day move from the closing prices.")}</p>
    </section>
  );
}

// ---- 6 · Expected move ---------------------------------------------------------------------------------------------

export function ExpectedMove({ ins, row, price, symbol }) {
  const [ref, Wm] = useWidth();
  const em = ins && ins.expected_move;
  if (!em || !price) return null;
  const bars = (row.prices || []).slice(-44);
  const report = row.next_earnings || ins.next_report;       // the same report date as the rest of the page
  const days = Math.max(1, daysUntil(em.expiry) || 1);
  const W = Wm || 378, H = W < 500 ? 190 : 230, X0 = 4, XN = Math.round(W * 0.58), XE = W - 56;
  const cl = bars.map((b) => b.c);
  const up = price * (1 + em.pct / 100), dn = price * (1 - em.pct / 100);
  const lo = Math.min(dn, ...cl) * 0.99, hi = Math.max(up, ...cl) * 1.01;
  const y = (v) => 14 + (H - 34) * (1 - (v - lo) / (hi - lo));
  const pts = cl.map((c, i) => `${(X0 + (XN - X0) * i / Math.max(1, cl.length - 1)).toFixed(1)},${y(c).toFixed(1)}`).join(" ");
  const usual = typicalMove(ins);
  return (
    <section className="card incards">
      <h2>{T("Expected move")}</h2>
      <p className="sub">{T("The range the options market is paying for. About two times in three the price ends inside it.")}</p>
      <div className="incard">
        <div className="inrow"><b>{T("{s} into earnings", { s: symbol })}</b><b className="inbig ind">±{em.pct.toFixed(1)}%</b></div>
        <div ref={ref} className="indeals">{Wm > 0 && <svg width={W} height={H} style={{ display: "block" }} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={T("The price over the last two months and a cone to {d}, from {lo} to {hi}.", { d: dayMonth(em.expiry), lo: usd(dn), hi: usd(up) })}>
          <path d={`M${XN} ${y(price)} L${XE} ${y(up)} L${XE} ${y(dn)} Z`} className="incone" />
          <line x1={XN} y1={y(price)} x2={XE} y2={y(price)} className="inmid" />
          <line x1={XN} y1="8" x2={XN} y2={H - 14} className="ingrid" />
          <line x1={XE} y1="8" x2={XE} y2={H - 14} className="inevt" />
          <polyline points={pts} className="inline2" style={{ stroke: toneColour(trendTone(lineChange(cl))) }} />
          <circle cx={XN} cy={y(price)} r="4.5" className="inpt" />
          <text x={XE - 4} y="18" textAnchor="end" className="intx co">{report ? T("Earnings {d}", { d: dayMonth(report) }) : dayMonth(em.expiry)}</text>
          <text x={XE + 4} y={y(up) + 4} className="intx ind">{usd(up)}</text>
          <text x={XE + 4} y={y(dn) + 4} className="intx ind">{usd(dn)}</text>
          <text x={X0} y={H - 2} className="intx m">{bars.length ? dayMonth(bars[0].t) : ""}</text>
          <text x={XN} y={H - 2} textAnchor="middle" className="intx m">{T("now")}</text>
        </svg>}</div>
        <span className="inp">{T("Options price a move of about {a} either way by {d} ({n} days).", { a: usd(price * em.pct / 100), d: dateWeekday(em.expiry), n: days })}{usual != null ? " " + (em.pct > usual * 1.1 ? T("That is more than its usual earnings move of ±{p}%, so the market expects a bigger reaction than normal.", { p: usual.toFixed(1) }) : em.pct < usual * 0.9 ? T("That is less than its usual earnings move of ±{p}%.", { p: usual.toFixed(1) }) : T("That is about its usual earnings move of ±{p}%.", { p: usual.toFixed(1) })) : ""} {T("A safety exit inside the range can be hit by the report alone.")}</span>
      </div>
      <p className="sub">{T("From the at-the-money call and put of the first expiry after the report (Yahoo Finance), checked daily.")}</p>
    </section>
  );
}

// Bitcoin and Ethereum: Deribit's volatility index.
export function DvolCard({ assetKey, name, data }) {
  const [d, setD] = useState(data);
  useEffect(() => { if (data) return undefined; let live = true; assetDvol(assetKey).then((x) => live && setD(x)).catch(() => live && setD(null)); return () => { live = false; }; }, [assetKey]);
  if (!d || !d.available || !d.value) return null;
  const v = d.value, w = dvolWord(v);
  const m30 = volMove(v, 30), m1 = volMove(v, 1);
  const hist = (d.days || []).map((x) => x[1]);
  const usual = median(hist);
  const at = Math.max(0, Math.min(100, ((v - 20) / 80) * 100));
  return (
    <section className="card incards">
      <h2>{T("Expected move")}</h2>
      <p className="sub">{T("The range the options market is paying for. About two times in three the price ends inside it.")}</p>
      <div className="incard">
        <div className="inrow"><b>{T("{name}, next 30 days", { name })}</b><span className={"inpill " + (w === "stormy" ? "high" : w === "lively" ? "some" : w === "calm" ? "low" : "flat")}>{{ stormy: T("Stormy"), lively: T("Lively"), usual: T("Usual"), calm: T("Calm") }[w]}</span></div>
        <div className="intiles three">
          <div><b>{v.toFixed(0)}</b><span>{T("DVOL, Deribit")}</span></div>
          <div className="ind"><b>±{m30.toFixed(1)}%</b><span>{T("in 30 days")}</span></div>
          <div className="ind"><b>±{m1.toFixed(1)}%</b><span>{T("on a typical day")}</span></div>
        </div>
        <div className="ingauge vol" role="img" aria-label={T("DVOL {v} on a scale from calm to stormy", { v: v.toFixed(0) })}><i style={{ left: at + "%" }} /></div>
        <div className="inticks lbl"><span style={{ left: "18.75%" }}>{T("calm {v}", { v: 35 })}</span><span style={{ left: "37.5%" }}>{T("usual {v}", { v: 50 })}</span><span style={{ left: "75%" }}>{T("stormy {v}+", { v: 80 })}</span></div>
        <span className="inp">{usual ? (v > usual * 1.1 ? T("Options expect wider swings than over the last three months (usually {u}).", { u: usual.toFixed(0) }) : v < usual * 0.9 ? T("Options expect calmer swings than over the last three months (usually {u}).", { u: usual.toFixed(0) }) : T("About the same as over the last three months (usually {u}).", { u: usual.toFixed(0) })) + " " : ""}{T("A safety exit {p}% away would be within an ordinary day's noise.", { p: m1.toFixed(1) })}</span>
      </div>
      <p className="sub">{T("DVOL is Deribit's 30-day implied volatility for the coin, a yearly figure: the 30-day move is DVOL × √(30/365), a day's move DVOL ÷ √365.")}</p>
    </section>
  );
}

// ---- 7 · Director dealings -----------------------------------------------------------------------------------------

const ROLE = (r) => {
  const s = String(r || "").toLowerCase();
  if (/chief executive|\bceo\b/.test(s)) return T("Chief executive");
  if (/chief financial|\bcfo\b/.test(s)) return T("Finance chief");
  if (/chief operating|\bcoo\b/.test(s)) return T("Operations chief");
  if (/president/.test(s)) return T("President");
  if (/director/.test(s)) return T("Director");
  if (/officer/.test(s)) return T("Senior officer");
  if (/10%|beneficial/.test(s)) return T("Large shareholder");
  return r || T("Insider");
};

// The width a box has on screen, kept up to date as the window changes, so a chart can be drawn at its real size
// (6 Dec 2026, Angus: the dealings chart stopped at 560px on a wide screen).
function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver((e) => setW(Math.round(e[0].contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

// The year's price as the asset's Simple chart draws it (a shaded line coloured by the year's change, as every chart),
// with each dealing marked: buys below the line, sales above it, sized by value, on a faint line down to the day.
function DealingsChart({ bars, deals, label }) {
  const [ref, W] = useWidth();
  const H = W < 500 ? 190 : 230;
  const cl = bars.map((b) => b.c);
  const lo = Math.min(...cl), hi = Math.max(...cl);
  const X = (i) => 8 + (W - 16) * (i / Math.max(1, cl.length - 1));
  const Y = (v) => 34 + (H - 74) * (1 - (v - lo) / Math.max(1e-9, hi - lo));
  const at = (d) => { const i = bars.findIndex((b) => b.t >= d); return i < 0 ? cl.length - 1 : i; };
  const big = Math.max(1, ...deals.map((i) => i.value || 0));
  const size = (v) => 5 + 8 * Math.sqrt((v || 0) / big);
  const line = cl.map((c, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(c).toFixed(1)}`).join(" ");
  const tone = toneColour(trendTone(lineChange(cl)));      // green up, red down, amber within ±2%: as every chart
  return (
    <div ref={ref} className="indeals">
      {W > 0 && (
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} style={{ display: "block" }}>
          <defs><linearGradient id="dealfill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={tone} stopOpacity="0.18" /><stop offset="1" stopColor={tone} stopOpacity="0" />
          </linearGradient></defs>
          <path d={`${line} L${X(cl.length - 1)} ${H - 22} L${X(0)} ${H - 22} Z`} fill="url(#dealfill)" />
          {deals.map((i, k) => { const cx = X(at(i.date)); return <line key={"g" + k} x1={cx} x2={cx} y1={i.kind === "buy" ? Y(cl[at(i.date)]) : 22} y2={i.kind === "buy" ? H - 30 : Y(cl[at(i.date)])} className="indealguide" />; })}
          <path d={line} fill="none" stroke={tone} strokeWidth="2.2" strokeLinejoin="round" />
          {deals.map((i, k) => {
            const cx = X(at(i.date)), s = size(i.value);
            const tip = `${ROLE(i.role)} · ${dayMonthYear(i.date)} · ${compact(i.value)}${i.kind === "planned" ? " · " + T("planned") : ""}`;
            return i.kind === "buy"
              ? <path key={k} d={`M${cx - s} ${H - 24} l${s} ${-s * 1.6} l${s} ${s * 1.6} z`} className="intri good"><title>{tip}</title></path>
              : <path key={k} d={`M${cx - s} 8 l${s} ${s * 1.6} l${s} ${-s * 1.6} z`} className={"intri bad" + (i.kind === "planned" ? " faint" : "")}><title>{tip}</title></path>;
          })}
          <text x="8" y={H - 4} className="intx m">{dayMonthYear(bars[0].t)}</text>
          <text x={W - 8} y={H - 4} textAnchor="end" className="intx m">{T("now")}</text>
        </svg>
      )}
    </div>
  );
}

export function Insiders({ ins, row }) {
  const list = ((ins && ins.insiders) || []).filter((i) => i.kind);
  if (!list.length) return null;
  const since = new Date(Date.now() - 365 * DAY).toISOString().slice(0, 10);
  const bars = (row.prices || []).filter((b) => b.t >= since);
  const yr = list.filter((i) => i.date >= since);
  const cluster = insiderCluster(list);
  const planned = yr.filter((i) => i.kind === "planned").length, sells = yr.filter((i) => i.kind === "sell").length, buys = yr.filter((i) => i.kind === "buy").length;
  return (
    <section className="card incards">
      <h2>{T("Director dealings")}</h2>
      <p className="sub">{T("Directors and senior staff buying or selling their own company's shares on the open market, from their filings, over the last 12 months.")}</p>
      {cluster && (
        <div className="incallout good">
          <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
          <div><b>{T("Cluster buy: {n} insiders in {d} days", { n: cluster.people, d: cluster.span })}</b><span>{T("{who} bought {v} on the open market, {a} to {b}.", { who: cluster.roles.map(ROLE).join(", "), v: compact(cluster.value), a: dayMonth(cluster.from), b: dayMonth(cluster.to) })}</span></div>
        </div>
      )}
      {bars.length > 30 && yr.length > 0 && (
        <div className="incard">
          <div className="inrow"><b>{T("Dealings against the price")}</b><span className="lbl"><span className="good">▲</span> {T("buy")} <span className="bad">▼</span> {T("sell")} · {T("size = value")}</span></div>
          <DealingsChart bars={bars} deals={yr} label={T("The price over 12 months with {b} buys and {s} sales marked.", { b: buys, s: sells + planned })} />
          <span className="inp">{planned ? T("Planned sales are set up months in advance, so they say little.") + " " : ""}{buys ? T("Buying with their own money is rarer, and the stronger sign.") : T("No open-market buys in the last 12 months.")}</span>
        </div>
      )}
      <div className="inlist">
        <div className="inrow"><b>{T("Latest filings")}</b><span className="lbl">{T("open-market only")}</span></div>
        {list.slice(0, 6).map((i, k) => (
          <div key={k} className="inli">
            <span className={i.kind === "buy" ? "good" : "bad"}>{i.kind === "buy" ? T("Buy") : T("Sell")}</span>
            <span><b>{ROLE(i.role)}</b> <span className="m">· {dayMonthYear(i.date)}{i.shares ? ` · ${T("{n} shares", { n: num(i.shares) })}` : ""}{i.kind === "planned" ? ` · ${T("planned")}` : ""}{i.routine ? ` · ${T("routine")}` : ""}</span>{i.routine === false ? <span className="inotab" title={T("Out of this insider's usual pattern: the kind of buy research finds most telling")}> ★</span> : null}</span>
            <b>{i.value ? compact(i.value) : "—"}</b>
          </div>
        ))}
      </div>
      <NewReading name={T("Insider buying")} value={ins.readings && ins.readings.insider_buying} scale="0-100">
        {T("Open-market buys in the last 90 days, weighted by how many insiders and how much. Selling alone never counts against it.")}
      </NewReading>
      <p className="sub">{T("From company filings (Form 4) via Yahoo Finance, checked daily. US-listed stocks only.")}</p>
    </section>
  );
}

// ---- 8 · Ownership and short interest -------------------------------------------------------------------------

export function Ownership({ ins }) {
  const h = (ins && ins.holders) || {}, sh = (ins && ins.short) || {};
  const inst = h.institutions, insd = h.insiders;
  const hasOwn = inst != null || insd != null;
  const hasShort = sh.pct_float != null || sh.days_to_cover != null;
  if (!hasOwn && !hasShort) return null;
  const pub = Math.max(0, 1 - (inst || 0) - (insd || 0));
  const change = sh.shares && sh.prior ? (sh.shares / sh.prior - 1) * 100 : null;
  const sq = ins.readings && ins.readings.squeeze;
  const w = squeezeWord(sq);
  return (
    <section className="card incards">
      <h2>{T("Who owns it, who's betting against it")}</h2>
      {hasOwn && (
        <div className="incard">
          <b>{T("Ownership")}</b>
          <div className="inown" role="img" aria-label={T("Institutions {a}, insiders {b}, everyone else {c}", { a: pct((inst || 0) * 100, 0, false), b: pct((insd || 0) * 100, 0, false), c: pct(pub * 100, 0, false) })}>
            <i className="fund" style={{ width: (inst || 0) * 100 + "%" }}>{(inst || 0) >= 0.2 ? T("Funds {p}", { p: pct((inst || 0) * 100, 0, false) }) : ""}</i>
            <i className="insd" style={{ width: (insd || 0) * 100 + "%" }}>{(insd || 0) >= 0.06 ? pct(insd * 100, 0, false) : ""}</i>
            <i className="pub" style={{ width: pub * 100 + "%" }}>{pub >= 0.2 ? T("Public {p}", { p: pct(pub * 100, 0, false) }) : ""}</i>
          </div>
          <div className="inkey"><span><i className="fund" /> {T("Institutions")}</span><span><i className="insd" /> {T("Insiders")}</span><span><i className="pub" /> {T("Everyone else")}</span></div>
          <span className="inp">{(insd || 0) >= 0.05 ? T("Insiders own {p}: their own money moves with the share price.", { p: pct(insd * 100, 1, false) }) + " " : ""}{(inst || 0) >= 0.5 ? T("Big funds own most of the shares, so their buying and selling sets the trend.") : T("Funds own less than half, so ordinary investors carry more weight than usual.")}</span>
        </div>
      )}
      {hasShort && (
        <div className="incard">
          <div className="inrow"><b>{T("Short interest")}</b>{w && <span className={"inpill " + (w === "high" ? "high" : w === "elevated" ? "some" : "flat")}>{{ high: T("High"), elevated: T("Elevated"), low: T("Low") }[w]}</span>}</div>
          {sq != null && (<>
            <div className="ingauge squeeze" role="img" aria-label={T("Short interest {v} out of 100", { v: sq })}><i style={{ left: sq + "%" }} /></div>
            <div className="inticks lbl"><span style={{ left: "20%" }}>{T("low")}</span><span style={{ left: "55%" }}>{T("elevated")}</span><span style={{ left: "85%" }}>{T("high")}</span></div>
          </>)}
          <div className="intiles three">
            <div><b>{sh.pct_float != null ? (sh.pct_float * 100).toFixed(1) + "%" : "—"}</b><span>{T("of free shares sold short")}</span></div>
            <div><b>{sh.days_to_cover != null ? T("{n} days", { n: sh.days_to_cover.toFixed(1) }) : "—"}</b><span>{T("for shorts to buy back")}</span></div>
            <div className={change == null ? "" : change > 0 ? "warn" : "good"}><b>{change == null ? "—" : pct(change, 0)}</b><span>{T("shorts since last month")}</span></div>
          </div>
          <span className="inp">{T("Traders betting on a fall must buy the shares back one day. If good news lifts the price, their forced buying can push it up much faster: a short squeeze. But in published research on US stocks, heavily shorted shares have on average done worse afterwards.")}</span>
        </div>
      )}
      <NewReading name={T("Short interest score")} value={sq} scale="0-100" tone={w === "high" || w === "elevated" ? "warn" : "flat"}>
        {T("A 0–100 score combining short interest, days to cover and the rise since last month.")}
      </NewReading>
      <p className="sub">{T("Short interest is reported twice a month, about two weeks late.")}{sh.as_of ? " " + T("These figures were true on {d}.", { d: dayMonthYear(sh.as_of) }) : ""} {T("From Yahoo Finance.")}</p>
    </section>
  );
}

// ---- 9 · How the futures crowd is leaning (coins) ------------------------------------------------------------------

export function Crowd({ assetKey, data }) {
  const [c, setC] = useState(data);
  useEffect(() => { if (data) return undefined; let live = true; assetCrowding(assetKey).then((x) => live && setC(x)).catch(() => live && setC(null)); return () => { live = false; }; }, [assetKey]);
  if (!c || !c.available || !(c.hours || []).length) return null;
  const hrs = c.hours;
  const last = [...hrs].reverse().find((h) => h.all_long != null) || {};
  const all = Number(last.all_long), top = last.top_position_long != null ? Number(last.top_position_long) : null;
  const flows = hrs.slice(-12).map((h) => (h.taker_buy && h.taker_sell ? (h.taker_buy - h.taker_sell) / (Number(h.taker_buy) + Number(h.taker_sell)) : null));
  const peak = Math.max(0.01, ...flows.map((v) => Math.abs(v || 0)));
  const selling = flows.slice(-7).filter((v) => v != null && v < 0).length;
  const gap = top != null ? all - top : 0;
  const score = last.crowding != null ? -Number(last.crowding) + 0 : null;   // shown as the signal reads it: + = longs crowded (13 Dec 2026)
  const P = (v) => Math.round(v * 100);
  return (
    <section className="card incards">
      <h2>{T("How the futures crowd is leaning")}</h2>
      <p className="sub">{T("Binance futures, the latest hour.")}</p>
      <div className="incard">
        <div className="incrowd">
          <div className="inrow"><b>{T("All traders")}</b><span className="m">{T("accounts long vs short")}</span></div>
          <div className="inls"><i className="good" style={{ width: P(all) + "%" }}>{T("{p}% long", { p: P(all) })}</i><i className="bad" style={{ width: 100 - P(all) + "%" }}>{100 - P(all)}%</i></div>
        </div>
        {top != null && (
          <div className="incrowd">
            <div className="inrow"><b>{T("Top traders")}</b><span className="m">{T("the money of the biggest 20% of accounts")}</span></div>
            <div className="inls"><i className="good" style={{ width: P(top) + "%" }}>{T("{p}% long", { p: P(top) })}</i><i className="bad" style={{ width: 100 - P(top) + "%" }}>{T("{p}% short", { p: 100 - P(top) })}</i></div>
          </div>
        )}
        {Math.abs(gap) >= 0.1 && (
          <div className={"innote " + (gap > 0 ? "some" : "plain")}>
            {gap > 0
              ? <><b>{T("Crowd and big money disagree.")}</b> {T("Most accounts are betting on a rise while the largest lean less long. When the crowd is this one-sided, a drop can force many of them out at once.")}</>
              : <><b>{T("Crowd and big money disagree.")}</b> {T("The largest accounts are more long than the crowd. When many small accounts are short, a rise can force them out at once.")}</>}
          </div>
        )}
      </div>
      {flows.some((v) => v != null) && (
        <div className="incard">
          <div className="inrow"><b>{T("Buyers vs sellers hitting the market")}</b><span className="lbl">{T("each hour")}</span></div>
          <div className="intaker" aria-hidden="true">
            <i className="inzero" />
            {flows.map((v, i) => <div key={i}>{v != null && <i className={v >= 0 ? "good" : "bad"} style={v >= 0 ? { bottom: "50%", height: Math.max(2, (v / peak) * 42) } : { top: "50%", height: Math.max(2, (-v / peak) * 42) }} />}</div>)}
          </div>
          <div className="inrow lbl"><span>{T("{n} hours ago", { n: flows.length })}</span><span>{T("now")}</span></div>
          <span className="inp">{selling >= 5 ? T("Sellers have been the aggressive side for {n} of the last 7 hours.", { n: selling }) : selling <= 2 ? T("Buyers have been the aggressive side for {n} of the last 7 hours.", { n: 7 - selling }) : T("Buyers and sellers have taken turns over the last 7 hours.")}</span>
        </div>
      )}
      <NewReading name={T("Crowding")} value={score} tone={score != null && Math.abs(score) >= 60 ? "warn" : "flat"}>
        {T("How one-sided the futures crowd is, with the top traders' split, funding and aggressive buying and selling. Strongly positive warns that longs are crowded, strongly negative that shorts are.")}
      </NewReading>
    </section>
  );
}
