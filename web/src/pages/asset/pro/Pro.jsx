import React, { useEffect, useMemo, useRef, useState } from "react";
import Icon, { Lead, watchIcons } from "../../../components/Icon.jsx";
import Ladder from "./Ladder.jsx";
import { T, lang } from "../../../lib/i18n.js";
import { call, whyFailed } from "../../../lib/service.js";
import { supabase, me, mineKey } from "../../../lib/supabase.js";
import { keepChoice } from "../../../lib/account.js";
import { drawingKey } from "../../../lib/assets.js";
import { mount, startResize, forgetPriceHeight } from "./engine.js";
import { Busy } from "../../../components/Switch.jsx";
import { one, save } from "../../../lib/store.js";
import Failed from "../../../components/Failed.jsx";

// ⭐ Pro: the full classic chart. Every candle size from 5 minutes to a month, every indicator, Sonar and its
// markers, chart shapes, fair value gaps, single prints, liquidation levels, Fed/CPI/jobs days, earnings days,
// a Set's answer as bands, and the drawing tools. The choices belong to the account and are the same ones the
// classic chart keeps (settings.chart_*), so both apps open the chart the same way.
const IV_WORDS = () => ({ "5m": T("5 minutes"), "15m": T("15 minutes"), "30m": T("30 minutes"), "1h": T("1 hour"), "4h": T("4 hours"),
  "12h": T("12 hours"), "1D": T("1 day"), "1W": T("1 week"), "1Mo": T("1 month") });
const IV_SHORT = { "1Mo": "1M" };
const RANGE_WORDS = () => ({ "7D": T("7 days"), "1M": T("1 month"), "3M": T("3 months"), "1Y": T("1 year"), All: T("All") });
const SONAR_WORDS = () => ({ trend_turn_up: T("🔺 Trend turn up"), trend_turn_down: T("🔻 Trend turn down"), long_cross: T("🟢 Green dot"),
  short_cross: T("🔴 Red dot"), red_cross: T("❌ Red cross"), red_diamond: T("♦️ Red diamond"), blood_diamond: T("🩸 Blood diamond"),
  yellow_cross: T("⚠️ Yellow cross"), strength_candle: T("🔶 Strength") });
const PRICE_MIN = 220, PRICE_MAX = 1100, PRICE_DEFAULT = 460;
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// 6 Dec 2026 (the tour video showed 1-day candles over 7 days: seven giant candles and an empty half): a period that
// would give fewer than 20 candles of the chosen size is greyed out, and picking such a candle size moves the period
// on to the first one that gives a proper chart. Stocks trade about 6.5 hours, 5 days a week.
const DAYS = { "7D": 7, "1M": 30, "3M": 91, "1Y": 365, All: 1e9 };
const perDay = (iv, crypto) => ({ "15m": crypto ? 96 : 26, "1h": crypto ? 24 : 7, "4h": crypto ? 6 : 2, "1D": crypto ? 1 : 5 / 7, "1W": 1 / 7 }[iv] || 1);
export const rangeFits = (iv, r, crypto) => (DAYS[r] || 1e9) * perDay(iv, crypto) >= 20;
const fitRange = (iv, r, crypto, list = ["7D", "1M", "3M", "1Y", "All"]) => (rangeFits(iv, r, crypto) ? r : list.find((k) => rangeFits(iv, k, crypto)) || r);

export default function Pro({ assetKey, who, title, account }) {
  const crypto = assetKey.startsWith("Crypto|");
  const saved = (account && account.settings) || {};
  const [opts, setOpts] = useState(null);
  const [pick, setPick] = useState(() => {
    const inds = Array.isArray(saved.chart_indicators) ? saved.chart_indicators.slice() : ["cipher", "sonar_marks"];
    if (saved.chart_fvg) inds.push("fvg");
    if (saved.chart_single_prints) inds.push("single_prints");
    if (saved.chart_liq) inds.push("liq");
    return {
      interval: saved.chart_interval || "1D", range: fitRange(saved.chart_interval || "1D", saved.chart_range || "3M", crypto), indicators: inds,
      overlay: !!saved.chart_overlay, earnings: saved.chart_earnings !== false, events: saved.chart_events !== false,
      sonar_marks: Array.isArray(saved.chart_sonar_marks) ? saved.chart_sonar_marks : null, dot_buildup: !!saved.chart_dot_buildup,
      band: "", band_no: false,
    };
  });
  const [px, setPx] = useState(() => Math.max(PRICE_MIN, Math.min(PRICE_MAX, Number(saved.chart_price_px) || PRICE_DEFAULT)));
  const [got, setGot] = useState(null);
  const [busy, setBusy] = useState(true);
  const [err, setErr] = useState(""), [chartRound, setChartRound] = useState(0);     // err: the service's own words, or why the read failed
  const [more, setMore] = useState(false);
  const [ink, setInk] = useState(0);              // bumps when day/night changes, to redraw in the new colours
  const host = useRef(null);
  const drawRec = useRef(null);
  const [drawBad, setDrawBad] = useState(null), [drawRound, setDrawRound] = useState(0);
  const [drawReady, setDrawReady] = useState(0);
  const [ladderLines, setLadderLines] = useState([]);       // 🪜 the ladder helper's lines, when "Show on chart" is on

  useEffect(() => { call(`/chart/options?key=${encodeURIComponent(assetKey)}&lang=${lang}`).then(setOpts).catch(() => setOpts({ down: true })); }, [assetKey]);
  useEffect(() => {
    const m = new MutationObserver(() => setInk((n) => n + 1));
    m.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "data-theme", "style"] });
    return () => m.disconnect();
  }, []);

  // The member's drawings on this asset, read once per asset (the chart keeps unsaved work while the page is open).
  useEffect(() => {
    drawRec.current = null;
    (async () => {
      try {
        const u = await me(), row = await one(supabase.from("chart_drawings").select("items, updated_at").eq("user_id", u.user.id).eq("asset_key", drawingKey(who.kind, who.id)).limit(1));
        drawRec.current = { items: (row && row.items) || [], updated: row ? row.updated_at : null, user: u.user.id };
        setDrawBad(null);
      } catch (e) { drawRec.current = { items: [], updated: null, user: null }; setDrawBad(await whyFailed(e)); }
      setDrawReady((n) => n + 1);
    })();
  }, [assetKey, drawRound]);

  const ask = useMemo(() => ({ ...pick, band: pick.band || null }), [pick]);
  useEffect(() => {
    let live = true;
    setBusy(true); setErr("");
    const t = setTimeout(async () => {
      try {
        const dark = document.documentElement.classList.contains("night");
        const body = { key: assetKey, ...ask, dark, price_px: px, lang, title: title || "" };
        // A cold chart takes a second or two; a request caught by the service restarting can hang, so give up after
        // 25 seconds and ask once more before saying so.
        let out;
        try { out = await call("/chart", { method: "POST", timeout: 25000, body }); }
        catch (e) { if (!live || e.status !== 0) throw e; out = await call("/chart", { method: "POST", timeout: 25000, body }); }
        if (!live) return;
        if (out.error) { setErr(out.error); setGot(null); if (out.nearest) setPick((p) => ({ ...p, range: out.nearest })); }
        else setGot(out);
      } catch (e) {
        const w = await whyFailed(e); if (live) setErr(w);
      }
      if (live) setBusy(false);
    }, 120);
    return () => { live = false; clearTimeout(t); };
  }, [assetKey, ask, px, ink, chartRound]);

  // Draw it (again) when the data, the colours or the drawings change.
  useEffect(() => {
    if (!got || !got.payload || !host.current || !drawRec.current) return;
    const data = { ...got.payload, price_lines: [...(got.payload.price_lines || []), ...ladderLines], fresh_view: fresh.current };
    fresh.current = false;
    data.theme = { ...data.theme, bg: css("--ang-page") || data.theme.bg, ink: css("--ang-text") || data.theme.ink,
      muted: css("--ang-muted") || data.theme.muted, grid: css("--ang-border") || data.theme.grid };
    const rec = drawRec.current;
    const key = drawingKey(who.kind, who.id);
    data.draw = { asset: mineKey(key), items: rec ? rec.items : [], updated: rec ? rec.updated : null, share: false,
      save: async (items, was) => {                          // drawing by drawing; the chart keeps what it was made from (engine.js)
        const row = await save("chart_drawings", { asset_key: key }, { items: was }, { items }, { cols: "items,updated_at" });
        rec.items = row.items || []; rec.updated = row.updated_at;
        return row;
      } };
    const stop = mount(host.current, data), unwatch = watchIcons(host.current);
    return () => { unwatch(); if (stop) stop(); };
  }, [got, drawReady, JSON.stringify(ladderLines)]);

  // A candle size or range picked from the pills opens the chart on that range, not on a zoom kept from before.
  const fresh = useRef(false);
  const set = (patch, store, shown) => {
    if ("interval" in patch || "range" in patch) fresh.current = true;
    setPick((p) => ({ ...p, ...patch })); if (store) keepChoice(store, shown);
  };
  const has = (k) => pick.indicators.includes(k);
  const flip = (k) => {
    const next = has(k) ? pick.indicators.filter((x) => x !== k) : [...pick.indicators, k];
    set({ indicators: next }, {
      chart_indicators: next.filter((x) => !["fvg", "single_prints", "liq"].includes(x)),
      chart_fvg: next.includes("fvg"), chart_single_prints: next.includes("single_prints"), ...(crypto ? { chart_liq: next.includes("liq") } : {}),
    }, { chart_indicators: pick.indicators.filter((x) => !["fvg", "single_prints", "liq"].includes(x)), chart_fvg: has("fvg"), chart_single_prints: has("single_prints"), chart_liq: has("liq") });
  };
  const iv = IV_WORDS(), rw = RANGE_WORDS(), sw = SONAR_WORDS();
  const inds = (opts && opts.indicators ? opts.indicators : []).filter(([k]) => k !== "single_prints" || (opts.single_print_intervals || []).includes(pick.interval));
  const marks = pick.sonar_marks || (opts && opts.sonar_default) || [];

  // Drag the bar under the chart to make the price chart taller or shorter (kept for the account, as in classic).
  const drag = (e) => {
    e.preventDefault();
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (err) { /* older browser */ }
    const y0 = e.clientY, h0 = px, live = host.current ? startResize(host.current) : null;
    let last = h0;
    // The chart itself grows or shrinks as the bar moves (the whole chart, not just a line), then it is drawn again
    // at the new size when the bar is let go.
    const move = (ev) => { last = Math.max(PRICE_MIN, Math.min(PRICE_MAX, Math.round(h0 + ev.clientY - y0))); if (live) live(last - h0); else setPxLive(last); };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up); setPxLive(null); if (last !== h0) { forgetPriceHeight(); setPx(last); keepChoice({ chart_price_px: last }); } };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
  };
  const [pxLive, setPxLive] = useState(null);

  return (
    <div className="pro">
      <div className="bar" style={{ marginBottom: 8, flexWrap: "wrap", gap: 10 }}>
        <div className="chips" role="group" aria-label={T("Candle size")}>
          {(opts && opts.intervals ? opts.intervals : ["15m", "1h", "4h", "1D", "1W"]).map((k) => (
            <button key={k} type="button" className={pick.interval === k ? "on" : ""} aria-pressed={pick.interval === k} title={iv[k]}
              onClick={() => { const r = fitRange(k, pick.range, crypto, opts && opts.ranges); set({ interval: k, range: r }, { chart_interval: k, chart_range: r }); }}>{IV_SHORT[k] || k}</button>
          ))}
          <Busy on={busy && !!got} label={T("Drawing the chart…")} />
        </div>
        <div className="chips right" role="group" aria-label={T("Period")}>
          {(opts && opts.ranges ? opts.ranges : ["7D", "1M", "3M", "1Y", "All"]).map((k) => (
            <button key={k} type="button" className={pick.range === k ? "on" : ""} aria-pressed={pick.range === k} disabled={!rangeFits(pick.interval, k, crypto)}
              title={rangeFits(pick.interval, k, crypto) ? rw[k] : T("{p}: too few candles of this size for a proper chart. Pick smaller candles to see it.", { p: rw[k] })}
              onClick={() => set({ range: k }, { chart_range: k })}>{k === "All" ? rw.All : k}</button>
          ))}
        </div>
      </div>
      {opts && !opts.down && (
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 4, marginBottom: 6 }}>
          <div className="chips ind" role="group" aria-label={T("Indicators")}>
            {inds.map(([k, l]) => <button key={k} type="button" className={has(k) ? "on" : ""} aria-pressed={has(k)} onClick={() => flip(k)}><Lead text={l} size={15} /></button>)}
          </div>
          <button type="button" className="linkish promorebtn" aria-expanded={more} onClick={() => setMore(!more)}>
            {more ? T("Fewer options") : T("More options")} {more ? "▴" : "▾"}
          </button>
        </div>
      )}
      {more && opts && !opts.down && (
        <div className="promore">
          <label className="ptog"><input type="checkbox" checked={pick.overlay} onChange={(e) => set({ overlay: e.target.checked }, { chart_overlay: e.target.checked })} />
            <span>{T("Overlay RSI, Stochastic, Stoch RSI and ADX on the price chart")}</span></label>
          <label className="ptog"><input type="checkbox" checked={pick.events} onChange={(e) => set({ events: e.target.checked }, { chart_events: e.target.checked })} />
            <span>{T("Show rate decisions, CPI and jobs days")}</span></label>
          {!crypto && <label className="ptog"><input type="checkbox" checked={pick.earnings} onChange={(e) => set({ earnings: e.target.checked }, { chart_earnings: e.target.checked })} />
            <span>{T("Show earnings report dates")}</span></label>}
          {has("cipher") && <label className="ptog"><input type="checkbox" checked={pick.dot_buildup} onChange={(e) => set({ dot_buildup: e.target.checked }, { chart_dot_buildup: e.target.checked })} />
            <span>{T("Dot build-up")}</span></label>}
          {has("sonar_marks") && (
            <div className="psub">
              <span className="m">{T("🛰️ Markers shown")}</span>
              <div className="chips ind">
                {(opts.sonar_marks || []).map(([k, _l, words]) => {
                  const on = marks.includes(k);
                  return <button key={k} type="button" className={on ? "on" : ""} aria-pressed={on} title={words}
                    onClick={() => { const next = on ? marks.filter((x) => x !== k) : [...marks, k]; set({ sonar_marks: next }, { chart_sonar_marks: next }); }}><i className={"mk " + k} aria-hidden="true" />{sw[k] || k}</button>;
                })}
                {/* All and Clear at the row's end, as the classic app had (5 Dec 2026): each sets the whole row at once */}
                <span className="chipsep" aria-hidden="true" />
                <button type="button" title={T("Show every marker")} onClick={() => { const all = (opts.sonar_marks || []).map(([k]) => k); set({ sonar_marks: all }, { chart_sonar_marks: all }); }}>{T("All")}</button>
                <button type="button" title={T("Hide every marker")} onClick={() => set({ sonar_marks: [] }, { chart_sonar_marks: [] })}>{T("Clear")}</button>
              </div>
            </div>
          )}
          <div className="psub">
            <span className="m">{T("Show a Set on the chart")}</span>
            <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
              <select value={pick.band} onChange={(e) => set({ band: e.target.value })} aria-label={T("Show a Set on the chart")} style={{ maxWidth: 360 }}>
                <option value="">{T("⊘ No Set")}</option>
                {(opts.sets || []).map((s) => <option key={s.key} value={s.key}>{s.name}</option>)}
              </select>
              {pick.band && <label className="ptog" style={{ margin: 0 }}><input type="checkbox" checked={pick.band_no} onChange={(e) => set({ band_no: e.target.checked })} /><span>{T("Show No as faint red")}</span></label>}
            </div>
          </div>
        </div>
      )}
      {err && (err.kind ? <Failed what={T("The chart couldn't be read.")} why={err} again={() => setChartRound((n) => n + 1)} /> : <p className="sub">{err}</p>)}
      {drawBad && <Failed what={T("Your drawings couldn't be read, so they aren't shown. They are safe, and anything you draw now is added to them.")} why={drawBad} again={() => setDrawRound((n) => n + 1)} />}
      {got && got.note && <p className="sub">{got.note}</p>}
      <div className="prochart" style={{ opacity: busy && got ? 0.55 : 1 }}>
        {!got && !err && <div className="empty" style={{ height: px + 120 }}>{busy ? T("Loading…") : ""}</div>}
        <div ref={host} />
        {pxLive != null && <div className="proguide" style={{ top: pxLive }} />}
      </div>
      {got && <div className="prodrag" onPointerDown={drag} title={T("Drag to make the price chart taller or shorter")} role="separator" aria-orientation="horizontal" />}
      {got && drawReady > 0 && <Ladder assetKey={assetKey} interval={pick.interval} range={pick.range} drawings={drawRec.current ? drawRec.current.items : []} onLines={setLadderLines} trade={!!(account && account.admin)} />}
    </div>
  );
}
