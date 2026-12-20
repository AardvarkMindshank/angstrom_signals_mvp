import React, { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";
import { usd, moment } from "../lib/format.js";
import { trendTone, toneColour } from "../lib/trend.js";
import { savePriceAlert, deletePriceAlert, myPriceAlerts } from "../lib/priceAlerts.js";
import { ConfirmPop } from "./Confirm.jsx";

// 🔔 Price alerts (backlog, Angus 19 Dec 2026: "Yes to all"; trader-checked). A bell on each table row (Signals tables,
// Trade Log › Open now) and on the asset page opens this sheet. A level, with "rises to" or "falls to" worked out from
// the price when it is set; fires once then switches off, or repeats once the price has moved back; an optional note.
// Or "moves more than X% today". One tap fills a suggested level: nearest support or resistance, 1 or 2 daily moves.
// Not instant and not protection: the stop resting on the platform protects the money, and the sheet says so.
// Saved to price_alerts (lib/priceAlerts.js); onSave receives the saved alert, or null when it was deleted.
// 🎫 To the trade ticket (admins only until trading opens): Manage / Close for a holding, else a new plan.
export function TicketLink({ a, held = true }) {
  const label = held ? T("Manage {symbol} in the trade ticket", { symbol: a.symbol }) : T("Plan a trade in {symbol}", { symbol: a.symbol });
  return <a className="ghost icon addw bellb" href={`#trade/ticket/${encodeURIComponent(a.key)}`} title={label} aria-label={label}><Icon n="ticket" size={14} /></a>;
}
export function AlertBell({ a, set, onOpen }) {
  const label = set ? T("{symbol}: price alert set (tap to change)", { symbol: a.symbol }) : T("Set a price alert for {symbol}", { symbol: a.symbol });
  return (
    <button type="button" className={"ghost icon addw bellb" + (set ? " on" : "")} title={label} aria-label={label} onClick={() => onOpen(a)}>
      <Icon n={set ? "bell-ring" : "bell"} size={14} />
    </button>
  );
}

// The bell on an asset's page (20 Dec 2026): reads the member's alert for this asset, opens the same sheet.
export function AssetAlertButton({ a }) {
  const [mine, setMine] = useState(undefined);
  const [open, setOpen] = useState(false);
  useEffect(() => { let live = true;
    myPriceAlerts().then((l) => live && setMine(l.find((x) => x.asset_key === a.key && x.active) || null), () => live && setMine(null));
    return () => { live = false; }; }, [a.key]);
  if (!a.price) return null;
  const label = mine ? T("{symbol}: price alert set (tap to change)", { symbol: a.symbol }) : T("Set a price alert for {symbol}", { symbol: a.symbol });
  return (
    <>
      <button type="button" className={"watch" + (mine ? " on" : "")} title={label} aria-label={label} disabled={mine === undefined} onClick={() => setOpen(true)}>
        <Icon n={mine ? "bell-ring" : "bell"} size={16} tone={false} /> {mine ? T("Alert set") : T("Price alert")}</button>
      {open && <PriceAlertSheet a={a} existing={mine} onClose={() => setOpen(false)} onSave={(x) => { setMine(x); setOpen(false); }} />}
    </>
  );
}

const pctOf = (p, level) => (p ? (level / p - 1) * 100 : 0);

// 📈 The alert drawn on a small chart (Angus, 20 Dec 2026: "graphically showing the various options"): the last 30 days'
// closes (coloured by their change, as every chart), today's price, the suggested levels as faint lines, the usual daily
// range shaded 1 and 2 ranges either side, and the chosen alert in gold. For "a big move", the band it must leave.
function AlertChart({ a, kind, level, move, picks }) {
  const W = 320, H = 132, L = 6, R = 70, TOP = 8, BOT = 8;
  const p = a.price;
  const closes = [...(a.closes || []).filter((v) => v > 0), p];   // the line runs on to today's price, where the dot is
  if (!p || closes.length < 3) return null;
  const atr = a.atr_pct ? (p * a.atr_pct) / 100 : null;
  // the big move is measured from the previous close (00:00 UTC for crypto), so the band is drawn around it
  const ref = a.prev_close || p;
  const band = kind === "move" && move > 0 ? [ref * (1 - move / 100), ref * (1 + move / 100)] : null;
  const vals = [...closes, p, ...(atr ? [p - 2 * atr, p + 2 * atr] : []), ...(level > 0 && kind === "level" ? [level] : []), ...(band || []),
    ...picks.map(([, v]) => v)];
  let lo = Math.min(...vals), hi = Math.max(...vals);
  const pad = (hi - lo) * 0.06 || p * 0.01; lo -= pad; hi += pad;
  const y = (v) => TOP + (hi - v) / (hi - lo) * (H - TOP - BOT);
  const x = (i) => L + i / (closes.length - 1) * (W - L - R);
  const line = closes.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const tone = toneColour(trendTone(pctOf(closes[0], closes[closes.length - 1])));
  const end = x(closes.length - 1), lvl = kind === "level" && level > 0 && Math.abs(level - p) / p > 0.0005 ? level : null;
  const tag = (v, text, cls) => <g className={cls}><rect x={W - R + 4} y={y(v) - 9} width={R - 6} height={18} rx={9} /><text x={W - R / 2 + 1} y={y(v) + 4} textAnchor="middle">{text}</text></g>;
  return (
    <figure className="pachart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={T("Chart of the last 30 days with the alert level")}>
        {atr && kind === "level" && <>
          <rect className="paband2" x={L} width={W - L - R} y={y(p + 2 * atr)} height={y(p - 2 * atr) - y(p + 2 * atr)} />
          <rect className="paband1" x={L} width={W - L - R} y={y(p + atr)} height={y(p - atr) - y(p + atr)} /></>}
        {band && <rect className="pamove" x={L} width={W - L - R} y={y(band[1])} height={y(band[0]) - y(band[1])} />}
        {kind === "level" && picks.map(([name, v]) => <line key={name} className="papick" x1={L} x2={W - R} y1={y(v)} y2={y(v)} />)}
        <path d={line} fill="none" stroke={tone} strokeWidth="2" strokeLinejoin="round" />
        <circle cx={end} cy={y(p)} r="3.5" fill={tone} />
        {lvl && <line className="palvl" x1={L} x2={W - R} y1={y(lvl)} y2={y(lvl)} />}
        {lvl && <path className="palvl" d={`M${end},${y(p) + (lvl > p ? -6 : 6)} L${end},${y(lvl) + (lvl > p ? 7 : -7)}`} markerEnd="url(#pahead)" />}
        <defs><marker id="pahead" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" className="palvlhead" /></marker></defs>
        {tag(p, usd(p), "panowtag")}
        {lvl && tag(lvl, usd(lvl), "palvltag")}
        {band && tag(band[1], `+${move}%`, "pamovetag")}
        {band && tag(band[0], `−${move}%`, "pamovetag")}
      </svg>
      <figcaption className="m">{kind === "move" ? (String(a.key || "").startsWith("Crypto|") ? T("The alert fires if the price leaves the shaded band, measured from 00:00 UTC.") : T("The alert fires if the price leaves the shaded band, measured from the previous close."))
        : atr ? T("Shaded: 1 and 2 usual daily ranges from today's price. Faint lines: the suggested levels below.") : T("Faint lines: the suggested levels below.")}</figcaption>
    </figure>
  );
}

export default function PriceAlertSheet({ a, existing, onClose, onSave }) {
  const [kind, setKind] = useState((existing && existing.kind) || "level");
  const [level, setLevel] = useState(existing && existing.level != null ? String(existing.level) : "");
  // A big move: about twice the usual daily range by default (trader review, 20 Dec 2026), never a flat 5%.
  const [move, setMove] = useState(existing && existing.move != null ? String(existing.move) : String(a.atr_pct ? Math.max(1, Math.round(a.atr_pct * 2)) : 5));
  const [repeat, setRepeat] = useState(!!(existing && existing.repeat));
  const [note, setNote] = useState((existing && existing.note) || "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const save = async (v) => {
    setBusy(true); setErr("");
    try {
      if (v === null) { await deletePriceAlert(existing.id); onSave(null); }
      else onSave(await savePriceAlert(a, v, existing));
    } catch (e) {
      setErr(/100 price alerts/.test(String(e && e.message)) ? T("You can keep up to 100 price alerts. Delete some first.") : T("That didn't save. Please try again."));
      setBusy(false);
    }
  };
  useEffect(() => { const k = (e) => { if (e.key === "Escape") onClose(); }; window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, []);
  const p = a.price;
  // A price as typed: digits with one dot for decimals; commas only as thousands ("12,500.5"). Anything else (a comma
  // for decimals, a minus sign) is refused with a word, never guessed (QA, 20 Dec 2026).
  const typed = String(level).trim().replace(/^\$/, "");
  const n = /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(typed) ? Number(typed.replace(/,/g, "")) : /^\d*\.?\d+$/.test(typed) ? Number(typed) : NaN;
  const bad = typed !== "" && !(n > 0) ? T("Type the price with a dot for decimals, e.g. 85000 or 0.512.") : "";
  const mv = Number(String(move).replace(",", "."));
  const moveBad = String(move).trim() !== "" && !(mv > 0 && mv <= 100) ? T("A move between 0.1% and 100%.") : "";
  const ok = p > 0 && (kind === "move" ? mv > 0 && mv <= 100 : n > 0 && Math.abs(n - p) / p > 0.0005);
  const far = kind === "level" && n > 0 && p > 0 && Math.abs(n / p - 1) > 0.5;
  const up = n > p;
  const atr = a.atr_pct ? (p * a.atr_pct) / 100 : null;
  const round = (v) => (v >= 1000 ? Math.round(v / 10) * 10 : v >= 10 ? Math.round(v * 10) / 10 : Math.round(v * 1000) / 1000);
  // One-tap levels: the nearest support and resistance (Sonar zones) and 1 and 2 daily moves either way.
  const picks = [
    ...(a.resistance ? [[T("Resistance level"), a.resistance]] : []), ...(a.support ? [[T("Support level"), a.support]] : []),
    ...(atr ? [[T("+1 daily range"), round(p + atr)], [T("−1 daily range"), round(p - atr)], [T("+2 daily ranges"), round(p + 2 * atr)], [T("−2 daily ranges"), round(p - 2 * atr)]] : []),
  ];
  return (
    <div className="dvpop" role="dialog" aria-modal="true" aria-label={T("Price alert")} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal pasheet">
        <div className="bar"><h2 style={{ margin: 0 }}><Icon n="bell" size={20} /> {T("Price alert: {symbol}", { symbol: a.symbol })}</h2>
          <button type="button" className="ghost icon" style={{ marginLeft: "auto" }} onClick={onClose} aria-label={T("Close")}>✕</button></div>
        <p className="panow"><span className="m">{T("Price now")}</span> <b>{usd(p)}</b>
          <span className="m"> · {T("MarketNavi's price, as of {when}. Your platform's price can differ a little.", { when: moment(a.price_at) })}</span></p>
        <AlertChart a={a} kind={kind} level={n} move={mv} picks={picks} />
        <div className="seg" role="radiogroup" aria-label={T("Alert me when")}>
          <button type="button" role="radio" aria-checked={kind === "level"} className={kind === "level" ? "on" : ""} onClick={() => setKind("level")}><Icon n="target" size={16} /> {T("It reaches a price")}</button>
          <button type="button" role="radio" aria-checked={kind === "move"} className={kind === "move" ? "on" : ""} onClick={() => setKind("move")}><Icon n="activity" size={16} /> {T("It makes a big move")}</button>
        </div>
        {kind === "level" ? (
          <>
            <label className="pafield"><span>{T("Price")}</span>
              <input type="text" inputMode="decimal" value={level} onChange={(e) => setLevel(e.target.value)} placeholder={usd(p)} aria-label={T("Alert price")} /></label>
            <p className={"pawhen " + (bad || !p ? "bad" : !ok ? "m" : up ? "good" : "bad")}>
              {!p ? T("MarketNavi doesn't price this asset, so an alert can't be checked.") : bad || (!ok ? T("Type a price, or tap one below.") : up
                ? T("Alerts when the price rises to {level} ({pct} from now).", { level: usd(n), pct: `+${pctOf(p, n).toFixed(1)}%` })
                : T("Alerts when the price falls to {level} ({pct} from now).", { level: usd(n), pct: `−${Math.abs(pctOf(p, n)).toFixed(1)}%` }))}
              {far && <span className="warn"> {T("That's more than 50% from today's price: check it.")}</span>}</p>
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
            {moveBad && <p className="pawhen bad">{moveBad}</p>}
            <p className="pawhen m">{String(a.key || "").startsWith("Crypto|") ? T("Up or down since the start of today (00:00 UTC; crypto trades all day). At most one alert a day.")
              : a.cf ? T("Up or down since the daily close MarketNavi uses for it. At most one alert a day.") : T("Up or down since the previous close. At most one alert a day.")}
              {atr ? " " + T("Its usual daily range is about {pct}.", { pct: `${a.atr_pct.toFixed(1)}%` }) : ""}</p>
          </>
        )}
        <label className="pafield"><span>{T("Note")}</span>
          <input type="text" value={note} onChange={(e) => setNote(e.target.value)} placeholder={T("Optional")} maxLength={140} aria-label={T("Note")} /></label>
        <p className="note">{T("Checked about every 5 minutes against MarketNavi's prices (shares and futures can be about 15 minutes late), using the high and low since the last check, so a quick spike still counts. If the price is already past it when you set it, you get the alert at the next check. Shares can open past a level overnight: the alert then says \"opened below\" or \"opened above\". Not instant, and not protection: the stop on your platform protects the money.")}</p>
        {err && <p className="bad" role="alert" style={{ margin: "10px 0 0" }}>{err}</p>}
        <div className="bar" style={{ marginTop: 14 }}>
          {existing && existing.id && <ConfirmPop className="ghost danger" title={T("Delete this alert")} ask={T("Delete the {symbol} alert?", { symbol: a.symbol })} yes={T("Delete")}
            onYes={() => save(null)}><Icon n="trash" size={16} /> {T("Delete")}</ConfirmPop>}
          <div className="right"><button type="button" className="ghost" onClick={onClose}>{T("Cancel")}</button>
            <button type="button" className="primary" disabled={!ok || busy} onClick={() => save({ kind, level: kind === "level" ? n : null, dir: up ? "up" : "down", move: kind === "move" ? mv : null, repeat, note, set_price: p })}>{busy ? T("Saving…") : existing ? T("Save") : T("Set alert")}</button></div>
        </div>
      </div>
    </div>
  );
}
