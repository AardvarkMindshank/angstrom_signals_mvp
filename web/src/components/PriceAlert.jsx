import React, { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";
import { usd, moment } from "../lib/format.js";

// 🔔 Price alerts (backlog, Angus 19 Dec 2026: "Yes to all"; trader-checked). A bell on each table row (Signals tables,
// Trade Log › Open now) and on the asset page opens this sheet. A level, with "rises to" or "falls to" worked out from
// the price when it is set; fires once then switches off, or repeats once the price has moved back; an optional note.
// Or "moves more than X% today". One tap fills a suggested level: nearest support or resistance, 1 or 2 daily moves.
// Not instant and not protection: the stop resting on the platform protects the money, and the sheet says so.
// MOCK-UP (20 Dec 2026): saving is not wired yet (onSave receives the alert).
export function AlertBell({ a, set, onOpen }) {
  const label = set ? T("{symbol}: price alert set (tap to change)", { symbol: a.symbol }) : T("Set a price alert for {symbol}", { symbol: a.symbol });
  return (
    <button type="button" className={"ghost icon addw bellb" + (set ? " on" : "")} title={label} aria-label={label} onClick={() => onOpen(a)}>
      <Icon n={set ? "bell-ring" : "bell"} size={14} />
    </button>
  );
}

const pctOf = (p, level) => (p ? (level / p - 1) * 100 : 0);

export default function PriceAlertSheet({ a, existing, onClose, onSave }) {
  const [kind, setKind] = useState((existing && existing.kind) || "level");
  const [level, setLevel] = useState(existing && existing.level != null ? String(existing.level) : "");
  // A big move: about twice the usual daily range by default (trader review, 20 Dec 2026), never a flat 5%.
  const [move, setMove] = useState(existing && existing.move != null ? String(existing.move) : String(a.atr_pct ? Math.max(1, Math.round(a.atr_pct * 2)) : 5));
  const [repeat, setRepeat] = useState(!!(existing && existing.repeat));
  const [note, setNote] = useState((existing && existing.note) || "");
  useEffect(() => { const k = (e) => { if (e.key === "Escape") onClose(); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  const p = a.price, n = Number(String(level).replace(/[^0-9.]/g, ""));
  const ok = kind === "move" ? Number(move) > 0 : n > 0 && Math.abs(n - p) / p > 0.0005;
  const up = n > p;
  const atr = a.atr_pct ? (p * a.atr_pct) / 100 : null;
  const round = (v) => (v >= 1000 ? Math.round(v / 10) * 10 : v >= 10 ? Math.round(v * 10) / 10 : Math.round(v * 1000) / 1000);
  // One-tap levels: the nearest support and resistance (Sonar zones) and 1 and 2 daily moves either way.
  const picks = [
    ...(a.resistance ? [[T("Resistance"), a.resistance]] : []), ...(a.support ? [[T("Support"), a.support]] : []),
    ...(atr ? [[T("+1 daily range"), round(p + atr)], [T("−1 daily range"), round(p - atr)], [T("+2 daily ranges"), round(p + 2 * atr)], [T("−2 daily ranges"), round(p - 2 * atr)]] : []),
  ];
  return (
    <div className="dvpop" role="dialog" aria-modal="true" aria-label={T("Price alert")} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal pasheet">
        <div className="bar"><h2 style={{ margin: 0 }}><Icon n="bell" size={20} /> {T("Price alert: {symbol}", { symbol: a.symbol })}</h2>
          <button type="button" className="ghost icon" style={{ marginLeft: "auto" }} onClick={onClose} aria-label={T("Close")}>✕</button></div>
        <p className="panow"><span className="m">{T("Price now")}</span> <b>{usd(p)}</b>
          <span className="m"> · {T("MarketNavi's price, as of {when}. Your platform's price can differ a little.", { when: moment(a.price_at) })}</span></p>
        <div className="seg" role="radiogroup" aria-label={T("Alert me when")}>
          <button type="button" role="radio" aria-checked={kind === "level"} className={kind === "level" ? "on" : ""} onClick={() => setKind("level")}><Icon n="target" size={16} /> {T("It reaches a price")}</button>
          <button type="button" role="radio" aria-checked={kind === "move"} className={kind === "move" ? "on" : ""} onClick={() => setKind("move")}><Icon n="activity" size={16} /> {T("It makes a big move")}</button>
        </div>
        {kind === "level" ? (
          <>
            <label className="pafield"><span>{T("Price")}</span>
              <input type="text" inputMode="decimal" value={level} onChange={(e) => setLevel(e.target.value)} placeholder={usd(p)} aria-label={T("Alert price")} /></label>
            <p className={"pawhen " + (!ok ? "m" : up ? "good" : "bad")}>
              {!ok ? T("Type a price, or tap one below.") : up
                ? T("Alerts when the price rises to {level} ({pct} from now).", { level: usd(n), pct: `+${pctOf(p, n).toFixed(1)}%` })
                : T("Alerts when the price falls to {level} ({pct} from now).", { level: usd(n), pct: `${pctOf(p, n).toFixed(1)}%` })}</p>
            {picks.length > 0 && <div className="chips pachips" role="group" aria-label={T("Suggested levels")}>
              {picks.map(([name, v]) => <button key={name} type="button" className={n === v ? "on" : ""} onClick={() => setLevel(String(v))}><span>{name}</span> <b>{usd(v)}</b></button>)}
            </div>}
            <div className="seg paseg" role="radiogroup" aria-label={T("How often")}>
              <button type="button" role="radio" aria-checked={!repeat} className={!repeat ? "on" : ""} onClick={() => setRepeat(false)}>{T("Once, then off")}</button>
              <button type="button" role="radio" aria-checked={repeat} className={repeat ? "on" : ""} onClick={() => setRepeat(true)}
                title={T("Alerts again only after the price has moved back by half a usual daily range, so small wiggles across the level don't repeat it")}>{T("Every time")}</button>
            </div>
          </>
        ) : (
          <>
            <label className="pafield"><span>{T("Moves more than")}</span>
              <input type="text" inputMode="decimal" value={move} onChange={(e) => setMove(e.target.value)} aria-label={T("Move in percent")} /><span className="m">%</span></label>
            <p className="pawhen m">{a.span === "24h" ? T("Up or down within 24 hours (crypto trades all day). At most one alert a day.")
              : a.cf ? T("Up or down since the daily close MarketNavi uses for it. At most one alert a day.") : T("Up or down since the previous close. At most one alert a day.")}
              {atr ? " " + T("Its usual daily range is about {pct}.", { pct: `${a.atr_pct.toFixed(1)}%` }) : ""}</p>
          </>
        )}
        <label className="pafield"><span>{T("Note")}</span>
          <input type="text" value={note} onChange={(e) => setNote(e.target.value)} placeholder={T("Optional")} maxLength={140} aria-label={T("Note")} /></label>
        <p className="note">{T("Checked each time MarketNavi updates the price, against the high and low since the last check, so a quick spike still counts. Shares can open past a level overnight: the alert then says \"opened below\" or \"opened above\". Not instant, and not protection: the stop on your platform protects the money.")}</p>
        <div className="bar" style={{ marginTop: 14 }}>
          {existing && <button type="button" className="ghost danger" onClick={() => onSave(null)}><Icon n="trash" size={16} /> {T("Delete")}</button>}
          <div className="right"><button type="button" className="ghost" onClick={onClose}>{T("Cancel")}</button>
            <button type="button" className="primary" disabled={!ok} onClick={() => onSave({ kind, level: kind === "level" ? n : null, dir: up ? "up" : "down", move: kind === "move" ? Number(move) : null, repeat, note, set_price: p })}>{existing ? T("Save") : T("Set alert")}</button></div>
        </div>
      </div>
    </div>
  );
}
