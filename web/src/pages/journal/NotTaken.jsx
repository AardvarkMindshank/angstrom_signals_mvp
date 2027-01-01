// 📓 Trades not taken (docs/design/whole_trade.md, G; 30 Dec 2026): George's ideas the member dismissed, with why, the price and
// the score then, so they can be compared with the trades taken. Read straight from their own rows.
import React, { useEffect, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { moment, usd } from "../../lib/format.js";
import { supabase } from "../../lib/supabase.js";
import { reasonWord, sg } from "../trade/georgeKit.jsx";
import { extra, rows as rows_ } from "../../lib/store.js";

export default function NotTaken() {
  const [rows, setRows] = useState([]);
  useEffect(() => { extra(rows_(supabase.from("george_decisions").select("id,asset_key,symbol,reason,words,score,price,created_at,advice").eq("subject", "idea").eq("what", "dismissed").is("undone_at", null).order("created_at", { ascending: false }).limit(50)).then(setRows)); }, []);
  if (!rows.length) return null;
  return <section className="rvpast nt"><span className="rvsect">{T("Trades not taken")}</span>
    <ul>{rows.map((x) => <li key={x.id}><a href={`#asset/${encodeURIComponent(x.asset_key)}`}>{(x.advice || {}).name || x.symbol}</a><span>{reasonWord(x.reason)}{x.words && <em>“{x.words}”</em>}</span><span className="m"><Icon n="calendar" size={13} tone={false} /> {[moment(x.created_at), x.price && T("price {p}", { p: usd(x.price) }), x.score != null && T("score {n}", { n: sg(x.score) })].filter(Boolean).join(", ")}</span></li>)}</ul></section>;
}
