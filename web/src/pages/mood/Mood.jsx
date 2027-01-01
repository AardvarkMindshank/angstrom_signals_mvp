import React, { useEffect, useState } from "react";
import Icon, { Tile } from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { supabase, me } from "../../lib/supabase.js";
import News from "../asset/News.jsx";
import { asset, crowdRow, altStored } from "../../lib/assets.js";
import Community from "../asset/Community.jsx";
import { useSwitch, linkProps } from "../../components/Switch.jsx";
import { one } from "../../lib/store.js";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";

// 🌤️ Market sentiment: the crypto market's and the stock market's news mood, read like an asset's news (the same
// report shape), with the members' take and comments. Shared by everyone, updated about every 12 hours.
const shown = (s) => (s == null ? null : Math.round((Number(s) - 50) * 2));     // stored 0..100, shown -100..+100

export default function Mood({ market: wanted, account }) {
  const settings = (account && account.settings) || {};
  const trades = { crypto: settings.trade_crypto !== false, stock: settings.trade_equities !== false };
  const market = wanted === "stock" ? "stock" : "crypto";
  const [mk, goMk] = useSwitch(market);
  // ⚡ Switching market keeps the one on screen, dimmed, until the other has loaded (then everything below changes together).
  const [got, setGot] = useState({ market: null, row: undefined });
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true;
    one(supabase.from("market_mood").select("market_key, sentiment_report, sentiment_updated_at").eq("market_key", market).limit(1))
      .then((row) => { if (live) { setGot({ market, row }); setBad(null); } }, async (e) => { const w = await whyFailed(e); if (live) setBad(w); });
    return () => { live = false; };
  }, [market, round]);
  const row = got.row, shownMarket = got.market || market, waiting = got.market !== market;
  // The price behind the market's sentiment chart: Bitcoin for crypto, the S&P 500 fund (SPY) for stocks.
  const [proxy, setProxy] = useState(null);
  useEffect(() => {
    let live = true; setProxy(null);
    asset(shownMarket === "crypto" ? "Crypto|bitcoin" : "Stock|SPY").then((r) => live && setProxy((r && r.prices) || null)).catch(() => {});
    return () => { live = false; };
  }, [shownMarket]);
  const rep = row && row.sentiment_report && typeof row.sentiment_report === "object" ? row.sentiment_report : null;
  const score = rep && rep.ok ? shown(rep.score) : null;
  const votes = {
    crowd: async () => {
      try { const { data } = await supabase.rpc("market_mood_crowd", { market_keys: [shownMarket] }); return crowdRow((data || [])[0]); }
      catch (e) { return { up: 0, down: 0, mine: null }; }
    },
    vote: async (v, alt = null) => {
      const u = await me();
      if (v !== 1 && v !== -1) { const { error } = await supabase.from("market_mood_votes").delete().eq("user_id", u.user.id).eq("market_key", shownMarket); if (error) throw error; return; }
      const { error } = await supabase.from("market_mood_votes").upsert({ user_id: u.user.id, market_key: shownMarket, sentiment_at: row.sentiment_updated_at, vote: v, alt_score: v === -1 ? altStored(alt) : null }, { onConflict: "user_id,market_key" });
      if (error) throw error;
    },
  };
  return (
    <div className="page">
      <div className="bar">
        <h1 className="ptitle" style={{ marginRight: "auto" }}><Tile n={market === "crypto" ? "coins" : "trending-up"} size={22} /> {T("Market sentiment")}</h1>
        {trades.crypto && trades.stock && (
          <div className="seg" role="tablist" aria-label={T("Market")}>
            <a role="tab" aria-selected={mk === "crypto"} className={"segl" + (mk === "crypto" ? " on" : "")} {...linkProps("crypto", "mood/crypto", goMk)}>{T("Crypto market")}</a>
            <a role="tab" aria-selected={mk === "stock"} className={"segl" + (mk === "stock" ? " on" : "")} {...linkProps("stock", "mood/stock", goMk)}>{T("Stock market")}</a>
          </div>
        )}
      </div>
      <p className="sub">{T("Market sentiment is shared by everyone and updated about every 12 hours, and straight away when big news breaks.")}</p>
      {row === undefined && bad ? <Failed what={T("Market sentiment couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} /> : row === undefined ? <div className="empty" style={{ height: 240 }}>{T("Loading…")}</div> : (
        <div className={waiting ? "switching" : ""}>
          <News rep={rep} score={score} at={row && row.sentiment_updated_at} subject={shownMarket} bars={proxy} priceName={shownMarket === "crypto" ? T("Bitcoin price") : T("S&P 500 price")} />
          {row && <Community key={shownMarket} row={{ asset_key: shownMarket === "crypto" ? "Mood|crypto" : "Mood|stock", sentiment_updated_at: row.sentiment_updated_at, sentiment_report: rep || {} }}
            score={score} votes={votes} about={T("This market's news hasn't been scored yet.")} />}
        </div>
      )}
    </div>
  );
}
