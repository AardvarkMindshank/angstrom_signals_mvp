import React, { useEffect, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T, lang } from "../../lib/i18n.js";

// ⛈️ Storm warnings as a timeline (approved design, 2 Dec 2026): a line across the next three weeks, each scheduled
// event a dot at its date and time (the member's own time zone), joined to a box above or below the line. Boxes that
// would overlap slide along (or out a lane) and an angled connector keeps each tied to its true date. A gold band shows
// each warning's storm window (24 hours either side); a box inside its window turns red. On a phone the line runs down
// the page. Data: service/tides_page.py (timeline), from macro_calendar.py.

const DAY = 86400000;
const SPAN = 22;                       // days shown after the start (yesterday at midnight)
const KIND_ICON = { fomc: "landmark", cpi: "shopping-cart", jobs: "hard-hat", ppi: "factory",
  deadline: "triangle-exclamation-point", market: "calendar-clock", holiday: "lock", early: "alarm-clock" };

function Pennant({ tone }) {
  return <svg width="10" height="14" viewBox="0 0 10 14" aria-hidden="true" className={"stpen " + tone}><path d="M1.5 1v12" /><path d="M1.5 1.5 9 4.5 1.5 7.5z" /></svg>;
}

export function Pennants({ tier }) {
  if (tier === 2) return <span className="stpens" title={T("Major")}><Pennant tone="major" /><Pennant tone="major" /></span>;
  if (tier === 1) return <span className="stpens" title={T("Notable")}><Pennant tone="notable" /></span>;
  if (tier === "flag") return <span className="stpens" title={T("Extreme")}><svg width="12" height="14" viewBox="0 0 12 14" aria-hidden="true" className="stpen extreme"><path d="M1.5 1v12" /><rect x="1.5" y="1.5" width="9" height="6" /></svg></span>;
  return null;
}

function Legend() {
  return (
    <div className="stlegend">
      <span><Pennants tier={2} /> {T("Major")}</span>
      <span><Pennants tier={1} /> {T("Notable")}</span>
      <span><Pennants tier="flag" /> {T("Extreme")}</span>
      <span><i className="sthollow" /> {T("Market dates")}</span>
      <span><i className="stband" /> {T("Storm window (24 hours either side)")}</span>
    </div>
  );
}

function Box({ e, style, when, stack }) {
  return (
    <div className={"stbox" + (e.storm ? " storm" : "") + (e.tier === 0 ? " market" : "") + (e.past ? " past" : "")} style={style} title={e.tip}>
      <div className="sthead">
        <span className="sticon"><Icon n={KIND_ICON[e.kind] || "calendar-clock"} size={15} /></span>
        <b>{e.name}</b>
        <Pennants tier={e.tier} />
      </div>
      {e.ref ? <span className="stline">{e.ref}</span> : null}
      {stack
        ? <><span className="stline">{when}</span><span className={"stline " + (e.storm ? "stnow" : "m")}>{e.storm ? `${T("Storm warning:")} ${e.when}` : e.when}</span></>
        : <span className="stline">{when} · <span className={e.storm ? "stnow" : "m"}>{e.storm ? `${T("Storm warning:")} ${e.when}` : e.when}</span></span>}
      {e.link
        ? <a className="stlink" href={e.link} target="_blank" rel="noopener noreferrer">{e.source} <Icon n="external-link" size={12} /></a>
        : <span className="m stlinkless">{T("No official schedule")}</span>}
    </div>
  );
}

const line = (l, t, w, h) => ({ left: l, top: t, width: w, height: h });

export default function StormTimeline({ events, now }) {
  const host = useRef(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const el = host.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    setWidth(el.clientWidth);
    return () => ro.disconnect();
  }, []);

  const start = new Date(now); start.setHours(0, 0, 0, 0); start.setDate(start.getDate() - 1);
  const t0 = start.getTime();
  const at = (ms) => (ms - t0) / DAY;                                   // days from the start (DST-safe enough)
  const shown = (events || []).filter((e) => at(e.at) >= 0 && at(e.at) <= SPAN)
    .map((e) => ({ ...e, d: at(e.at), past: e.at < now }));
  const fmtWhen = new Intl.DateTimeFormat(lang, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const fmtStrong = new Intl.DateTimeFormat(lang, { weekday: "short", day: "numeric", month: "short" });
  const fmtDay = new Intl.DateTimeFormat(lang, { day: "numeric" });
  const fmtWeekday = new Intl.DateTimeFormat(lang, { weekday: "short" });
  const days = Array.from({ length: SPAN + 1 }, (_, i) => {
    const day = new Date(t0); day.setDate(day.getDate() + i);
    const strong = i === 0 || day.getDay() === 1;
    return { i, strong, label: strong ? fmtStrong.format(day) : fmtDay.format(day), short: strong ? `${fmtWeekday.format(day)} ${fmtDay.format(day)}` : fmtDay.format(day) };
  });
  const tNow = at(now);
  const ink = (e) => (e.past || e.tier === 0 ? "var(--grey)" : e.storm ? "var(--bad)" : "var(--ang-text)");
  const dotClass = (e) => "stdot" + (e.tier === 2 ? " major" : e.tier === "flag" ? " extreme" : e.tier === 0 ? " market" : "") + (e.storm ? " storm" : "") + (e.past ? " past" : "");

  const wide = width >= 640;
  let body = null;
  if (width && wide) {
    const X0 = 16, X1 = width - 16, BW = 204, BH = 136, GAP = 10, LANE_GAP = 12, NEAR = 60;
    const px = (d) => X0 + (d / SPAN) * (X1 - X0);
    // On a narrower screen (an iPad mini, a phone on its side) the days sit closer: the week starts get their short
    // name ("Mon 7"), and the plain day numbers right beside a week start are left out, so no labels overlap.
    const step = (X1 - X0) / SPAN;
    const dayShown = (d) => d.strong || step >= 52 || !days.some((o) => o.strong && Math.abs(o.i - d.i) * step < (step < 40 ? 44 : 34));
    const lanes = { up: [], down: [] };
    let side = "up";
    const placed = shown.map((e) => {
      const x = px(e.d);
      const s = side; side = side === "up" ? "down" : "up";
      let lane = 0, left = 0;
      for (; ; lane += 1) {
        const last = lanes[s][lane] ?? -1e9;
        left = Math.max(0, Math.min(width - BW, x - BW / 2));
        if (left < last + GAP) left = last + GAP;
        if ((left + BW <= width && left - x <= BW - 18) || lane >= 3) break;
      }
      lanes[s][lane] = left + BW;
      return { e, x, s, lane, left };
    });
    const up = Math.max(1, lanes.up.length), down = Math.max(1, lanes.down.length);
    const LINE = up * (BH + LANE_GAP) + NEAR + 18;
    const height = LINE + NEAR + 30 + down * (BH + LANE_GAP);
    body = (
      <div className="sttrack" style={{ height }}>
        <div className="stpast" style={{ left: X0, top: LINE - 14, width: Math.max(0, px(tNow) - X0) }} />
        <div className="staxis" style={line(X0, LINE - 1, X1 - X0, 2)} />
        {shown.filter((e) => e.tier === 2 || e.tier === "flag").map((e) => {
          const l = px(Math.max(0, e.d - 1)), r = px(Math.min(SPAN, e.d + 1));
          return <div key={"b" + e.at + e.kind} className="stwindow" style={line(l, LINE - 5, r - l, 10)} />;
        })}
        {days.map((d) => (
          <React.Fragment key={d.i}>
            <div className={"sttick" + (d.strong ? " strong" : "")} style={line(px(d.i) - 0.5, LINE + 4, 1, d.strong ? 12 : 6)} />
            {dayShown(d) && <span className={"stday" + (d.strong ? " strong" : "")} style={{ left: px(d.i) - 45, top: LINE + 18, width: 90 }}>{step < 52 ? d.short : d.label}</span>}
          </React.Fragment>
        ))}
        <div className="sttoday" style={line(px(tNow) - 1, LINE - 28, 2, 46)} />
        <span className="sttodaypill" style={{ left: px(tNow) - 32, top: LINE - 48 }}>{T("Today")}</span>
        {placed.map(({ e, x, s, lane, left }) => {
          const top = s === "up" ? LINE - NEAR - (lane + 1) * BH - lane * LANE_GAP : LINE + NEAR + 30 + lane * (BH + LANE_GAP);
          const edge = s === "up" ? top + BH : top;
          const bend = s === "up" ? LINE - NEAR + 20 : LINE + NEAR + 10;
          const ax = Math.max(left + 18, Math.min(left + BW - 18, x));
          const c = { background: ink(e) };
          const yA = Math.min(LINE, bend), yB = Math.max(LINE, bend);
          return (
            <React.Fragment key={e.at + e.kind}>
              <div className="stseg" style={{ ...line(x - 0.75, yA, 1.5, yB - yA), ...c }} />
              <div className="stseg" style={{ ...line(Math.min(x, ax), bend - 0.75, Math.abs(ax - x), 1.5), ...c }} />
              <div className="stseg" style={{ ...line(ax - 0.75, Math.min(bend, edge), 1.5, Math.abs(edge - bend)), ...c }} />
              <div className={dotClass(e)} style={{ left: x, top: LINE }} />
              <Box e={e} stack when={fmtWhen.format(new Date(e.at))} style={{ left, top, width: BW, height: BH }} />
            </React.Fragment>
          );
        })}
      </div>
    );
  } else if (width) {
    const Y0 = 34, PER = 46, LX = 62, BL = 96, BH = 112, GAP = 10;
    const BW = width - BL;
    const py = (d) => Y0 + d * PER;
    let lastBottom = -1e9;
    const RIGHT = BL - 12, STEP = 8;
    const placed = [];
    shown.forEach((e) => {
      const y = py(e.d);
      let top = y - 22;
      if (top < lastBottom + GAP) top = lastBottom + GAP;
      lastBottom = top + BH;
      const ay = Math.max(top + 16, Math.min(top + BH - 16, y));
      const a = Math.min(y, ay) - 4, b = Math.max(y, ay) + 4;
      // Connectors that run alongside an earlier one step to its left, so they never share a line or cross
      // (Angus, 3 Dec 2026: two events close together had their links on top of each other).
      const beside = placed.filter((p) => p.a < b && a < p.b).map((p) => p.mid);
      const mid = beside.length ? Math.max(LX + 6, Math.min(...beside) - STEP) : RIGHT;
      placed.push({ e, y, top, ay, a, b, mid });
    });
    const height = Math.max(py(SPAN) + 20, lastBottom + 10);
    body = (
      <div className="sttrack" style={{ height }}>
        <div className="stpast v" style={{ left: LX - 14, top: Y0, height: Math.max(0, py(tNow) - Y0) }} />
        <div className="staxis" style={line(LX - 1, Y0, 2, SPAN * PER)} />
        {shown.filter((e) => e.tier === 2 || e.tier === "flag").map((e) => {
          const a = py(Math.max(0, e.d - 1)), b = py(Math.min(SPAN, e.d + 1));
          return <div key={"b" + e.at + e.kind} className="stwindow" style={line(LX - 5, a, 10, b - a)} />;
        })}
        {days.map((d) => (
          <React.Fragment key={d.i}>
            <div className={"sttick" + (d.strong ? " strong" : "")} style={line(LX - (d.strong ? 12 : 6) - 3, py(d.i) - 0.5, d.strong ? 12 : 6, 1)} />
            <span className={"stday v" + (d.strong ? " strong" : "")} style={{ left: 0, top: py(d.i) - 8, width: LX - 20 }}>{d.short}</span>
          </React.Fragment>
        ))}
        <div className="sttoday" style={line(LX - 16, py(tNow) - 1, 32, 2)} />
        <span className="sttodaypill" style={{ left: LX + 4, top: py(tNow) - 22 }}>{T("Today")}</span>
        {placed.map(({ e, y, top, ay, mid }) => {
          const c = { background: ink(e) };
          return (
            <React.Fragment key={e.at + e.kind}>
              <div className="stseg" style={{ ...line(LX, y - 0.75, mid - LX, 1.5), ...c }} />
              <div className="stseg" style={{ ...line(mid - 0.75, Math.min(y, ay), 1.5, Math.abs(ay - y)), ...c }} />
              <div className="stseg" style={{ ...line(mid, ay - 0.75, BL - mid, 1.5), ...c }} />
              <div className={dotClass(e)} style={{ left: LX, top: y }} />
              <Box e={e} when={fmtWhen.format(new Date(e.at))} style={{ left: BL, top, width: BW, height: BH }} />
            </React.Fragment>
          );
        })}
      </div>
    );
  }
  return (
    <div className="stl">
      <Legend />
      <div ref={host} className="sthost">{body}</div>
      <p className="m stfoot">{wide || !width
        ? T("Scheduled events, not forecasts. Hover a box for what the event is and why it matters; the link opens its official schedule. A box turns red inside its storm window.")
        : T("Scheduled events, not forecasts. Each link opens the event's official schedule. A box turns red inside its storm window.")}</p>
    </div>
  );
}
