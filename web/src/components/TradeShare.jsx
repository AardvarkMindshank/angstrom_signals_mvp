import React, { useEffect, useState } from "react";
import Icon from "./Icon.jsx";
import { Logo } from "./Search.jsx";
import { useLogos } from "./Fold.jsx";
import { T } from "../lib/i18n.js";
import { when, dayOf } from "../lib/format.js";
import { supabase, me } from "../lib/supabase.js";
import { PURPOSE, PurposeIcon, outLabel } from "../pages/journal/Purpose.jsx";

// 📣 Share my trades (Angus, 21 Dec 2026; approved mock-up). A shared trade is a card with the asset's logo and, on a
// close, a big result coloured by sign. A % only, never an amount. The trade sync runs daily, so each card says when
// the trade happened (trader review); each card carries the fixed "not advice" line (compliance review). The posts are
// written by the server (tradelog_share.py) into the comments, so thumbs, replies and reports work as for a comment;
// a member can't delete one post (only hide them all, in Settings).
const SIDE = (t) => (t.side === "short" ? T("a short") : T("a long"));
const plainBuy = (t) => t.side !== "short" && !(t.lev > 1);          // shares or spot crypto: bought and sold
const flat = (v) => Math.abs(v) < 0.05;
const pctText = (v) => (flat(v) ? T("flat") : `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`);
const toneOf = (v) => (flat(v) ? "" : v >= 0 ? "good" : "bad");
const held = (t) => (t.hours != null ? (t.hours <= 1 ? T("held 1 hour") : T("held {n} hours", { n: t.hours })) : t.days === 1 ? T("held 1 day") : t.days >= 21 ? T("held {n} weeks", { n: Math.round(t.days / 7) }) : T("held {n} days", { n: t.days }));
const HOW = () => ({ tp: T("hit take profit"), stop: T("stopped out"), trail: T("trailing stop") });
// roughly how much of a position was closed (the server's words, tradelog_share.share_words)
const SHARE = () => ({ "about a quarter": T("about a quarter"), "about a third": T("about a third"), "about half": T("about half"),
  "about two thirds": T("about two thirds"), "most of it": T("most of it") });
function verb(t) {
  const p = plainBuy(t), s = { side: SIDE(t) };
  if (t.action === "open") return p ? T("Bought") : T("Opened {side}", s);
  if (t.action === "add") return p ? T("Bought more") : T("Added to {side}", s);
  if (t.action === "trim") return p ? T("Sold part ({share})", { share: SHARE()[t.share] || t.share }) : T("Trimmed {side} ({share})", { ...s, share: SHARE()[t.share] || t.share });
  if (t.action === "roundtrip") return p ? T("Bought and sold") : T("Opened and closed {side}", s);
  if (t.action === "rest") return p ? T("Sold the rest") : T("Closed the rest of {side}", s);
  return p ? T("Sold") : T("Closed {side}", s);
}
const isClose = (t) => ["trim", "close", "rest", "roundtrip"].includes(t.action);

// the price's own direction (a short gains when it falls), with an arrow, not a sign that could read as the result
const priceMove = (t) => { const real = t.side === "short" ? -t.move : t.move; return flat(real) ? T("price flat") : T("price {a}{p}", { a: real > 0 ? "↑" : "↓", p: Math.abs(real).toFixed(1) + "%" }); };
const LEV_WHY = (n) => T("{n}× leverage (CFD): gains and losses move {n} times as far as the price, and you can lose all the money in the trade.", { n });
const ACCT_WHY = () => T("The result as a share of their account on that platform just before it.");
const PCT_WHY = (t) => (t.lev > 1 ? T("The result on the money put into the trade, after {n}× leverage.", { n: t.lev }) : T("The result on the money put into the trade."));

export function TradeLine({ t, logo }) {
  const close = isClose(t);
  const [why, setWhy] = useState(null);                      // a chip's explanation, shown on tap (no hover on a phone)
  const tip = (k, text, cls, label) => <button type="button" className={"tscchip tsctip" + (cls ? " " + cls : "") + (why === k ? " on" : "")} aria-expanded={why === k} onClick={() => setWhy(why === k ? null : k)}>{label} <Icon n="info" size={12} /></button>;
  const levWord = t.side === "short" ? T("Short") : plainBuy(t) ? T("Buy") : T("Long");
  return (
    <div className={"tsc " + (close ? toneOf(t.pct) : "open")}>
      <div className="tscverb">{verb(t)}</div>
      <div className="tsctop">
        <Logo a={{ symbol: t.symbol, key: t.key }} src={logo} size={44} />
        <div className="tscname">{t.name}</div>
        {close ? (
          <div className="tscbig" title={PCT_WHY(t)}><b className={toneOf(t.pct)}>{pctText(t.pct)}</b><span>{T("on money in")}</span></div>
        ) : (
          <div className="tscside"><Icon n={t.side === "short" ? "trending-down" : "trending-up"} size={20} tone={false} /><b>{levWord}{t.lev > 1 ? ` ${t.lev}×` : ""}</b></div>
        )}
      </div>
      <div className="tscchips">
        {close ? <>
          <span className="tscchip">{priceMove(t)}</span>
          {t.acct != null && tip("acct", ACCT_WHY(), toneOf(t.acct), T("{p} of account", { p: pctText(t.acct) }))}
          <span className="tscchip">{held(t)}</span>
          {t.how && HOW()[t.how] && <span className="tscchip">{HOW()[t.how]}</span>}
          {t.lev > 1 && tip("lev", LEV_WHY(t.lev), "", `${t.lev}×`)}
        </> : <>
          {t.stop != null && <span className={"tscchip" + (!t.stop && t.lev > 1 ? " bad" : "")}>{t.stop ? T("stop set") : T("no stop")}</span>}
          {t.purpose && PURPOSE()[t.purpose.kind] && <span className="tscchip"><PurposeIcon kind={t.purpose.kind} size={13} /> {PURPOSE()[t.purpose.kind][0]}{t.purpose.out != null ? " · " + T("expects {d}", { d: outLabel(t.purpose.out) }) : ""}</span>}
          {t.parts > 1 && <span className="tscchip">{T("{n} parts", { n: t.parts })}</span>}
          {t.lev > 1 && tip("lev", LEV_WHY(t.lev), "", T("leverage"))}
        </>}
      </div>
      {why && <p className="tscwhy">{why === "lev" ? LEV_WHY(t.lev) : ACCT_WHY()}</p>}
      <div className="tscfoot">{T("Traded {when}", { when: when(t.at) })} · {T("Member's own trade, shared automatically. Not advice.")}</div>
    </div>
  );
}

// Settings › Chat & communities. Switching off is as easy as on (consent: compliance review), with a choice that
// keeps the record honest. When sharing started and what is still open come from the database (trade_share_state),
// which takes the start from the switch itself, so it can't be back-dated.
export function ShareTrades({ s, set }) {
  const on = !!s.share_trades;
  const [off, setOff] = useState(false), [st, setSt] = useState(null), [err, setErr] = useState("");
  const load = async () => { try { const u = await me(); const { data } = await supabase.from("trade_share_state").select("since,sharing,finishing,open_now").eq("user_id", u.user.id).limit(1); setSt((data || [])[0] || null); } catch (e) { setSt(null); } };
  useEffect(() => { load(); }, [on]);
  const n = (st && st.open_now) || 0;
  const turnOff = async (hide) => {
    setErr("");
    try {
      // hiding first (it also turns the switch off in the database), so a failure keeps this box and its error (QA)
      if (hide) { const { error } = await supabase.rpc("hide_my_trade_posts"); if (error) throw error; }
      await set({ share_trades: false, share_trades_finish: !hide && n > 0 });
      setOff(false); setTimeout(load, 800);
    } catch (e) { setErr(T("That didn't save. Please try again.")); }
  };
  return (
    <section className="sgroup"><h2>{T("Share my trades")}</h2>
      <p className="sub">{T("Post every trade you open or close on your connected accounts to the Social stream, the asset's Community tab and your member card: the asset, long or short, the leverage, whether a stop is set, your plan's purpose, how long you held it, how it closed, and the result as a % of the trade and of your account. Never amounts or prices. Demo trades and trades placed by MarketNavi are never shared.")}</p>
      <div className="srows">
        <div className="srow2"><div className="stext"><div className="stitle">{T("Share every trade I open and close")}</div>
          <div className="shelp">{T("All or nothing, so members see losses as well as wins: you can't pick trades. Trades opened before you turn it on are never shared.")}</div></div>
          <div className="sctl"><button type="button" role="switch" aria-checked={on} aria-label={T("Share my trades")} className={"switch" + (on ? " on" : "")}
            onClick={() => (on ? setOff(!off) : set({ share_trades: true, share_trades_finish: false }))}><span /></button></div></div>
        {on && !off && st && st.since && <p className="sub" style={{ margin: 0 }}>{T("Sharing since {day}.", { day: dayOf(st.since) })} {T("Trades are posted after each trade sync, so a post can come up to a day after the trade.")}</p>}
        {!on && st && st.finishing && <p className="sub" style={{ margin: 0 }}>{T("Finishing: the closes of your {n} shared trades still open will post, then sharing stops.", { n })}</p>}
        {on && off && (
          <div className="tsoff">
            <b>{T("Turn off sharing?")}</b>
            {n > 0 && <p className="sub">{T("You have {n} shared trades still open.", { n })}</p>}
            {n > 0 && <button type="button" className="tsopt" onClick={() => turnOff(false)}>{T("Finish them, then stop")}<span className="m">{T("Their closes still post, so the record stays complete. Nothing new is shared.")}</span></button>}
            {n === 0 && <button type="button" className="tsopt" onClick={() => turnOff(false)}>{T("Stop sharing")}<span className="m">{T("Nothing new is shared. Your trade posts stay.")}</span></button>}
            <button type="button" className="tsopt bad" onClick={() => turnOff(true)}>{T("Stop now and hide all my trade posts")}<span className="m">{T("Every trade post you've shared disappears, wins and losses alike.")}</span></button>
            <button type="button" className="ghost tsoffno" onClick={() => setOff(false)}>{T("Keep sharing")}</button>
            {err && <p className="note bad">{err}</p>}
          </div>
        )}
      </div>
    </section>
  );
}

// The asset page's Community tab: members' shared trades in this asset
export function AssetTrades({ rows, Note }) {
  return (
    <section className="card">
      <h2>{T("Members' trades")}</h2>
      <p className="sub">{T("Shared automatically by members who turned on Share my trades: every open and close, losses too, as a % only. Past results don't predict future ones. Not advice.")}</p>
      <ol className="comments">{rows.map((n) => <li key={n.id}>{Note(n)}</li>)}</ol>
    </section>
  );
}

// The member card: who shares, since when, and their recent trades (no win rates or totals: compliance review)
export function CardTrades({ r }) {
  const trades = r.recent || [];
  const logos = useLogos(trades.map((t) => t.key));
  return (
    <div className="mcard-recent">
      <h4>{T("Recent trades")}</h4>
      <p className="m" style={{ margin: "0 0 8px" }}>
        {r.sharing ? T("Shares every trade since {day}", { day: dayOf(r.since) }) : r.finishing ? T("Finishing their shared trades, then stopping") : T("Not sharing trades now")}
        {" · "}{T("{n} closed", { n: r.closed || 0 })} · {T("{n} open", { n: r.open || 0 })}{r.paused === 1 ? " · " + T("paused once") : r.paused > 1 ? " · " + T("paused {n} times", { n: r.paused }) : ""}</p>
      <div className="tsclist">{trades.map((t, i) => <TradeLine key={i} t={t} logo={logos[t.key]} />)}</div>
    </div>
  );
}
