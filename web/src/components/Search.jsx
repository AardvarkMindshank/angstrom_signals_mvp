import React, { useEffect, useMemo, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";
import { universe, watchlists, match, brief, keyFor } from "../lib/assets.js";
import { usd as price, pct, tone } from "../lib/format.js";
import { openNavigator } from "./Navigator.jsx";
import { cfOf, marketLabel } from "../lib/markets.js";

export const assetHref = (key, tab) => `#asset/${encodeURIComponent(key)}${tab ? "/" + tab : ""}`;
const go = (href) => { window.location.hash = href.slice(1); };

const PAGES = () => [{ href: "#signals/crypto", icon: "bitcoin", label: T("Crypto Watchlist & Signals"), words: "crypto signals table watchlist coins trend stretch flow funnel" }, { href: "#signals/equity", icon: "trending-up", label: T("Equity Watchlist & Signals"), words: "equity stock signals table watchlist shares trend stretch flow funnel" }, { href: "#signals/commodity", icon: "flame", label: T("Commodities Watchlist & Signals"), words: "commodities commodity gold silver oil gas copper wheat coffee signals table watchlist" }, { href: "#signals/forex", icon: "arrow-left-right", label: T("Forex Watchlist & Signals"), words: "forex currencies currency fx dollar euro yen pound pairs signals table watchlist" }, { href: "#mood/crypto", icon: "coins", label: T("Market sentiment") + " · " + T("Crypto market"), words: "market sentiment mood crypto news headlines" }, { href: "#mood/stock", icon: "trending-up", label: T("Market sentiment") + " · " + T("Stock market"), words: "market sentiment mood stocks equities news headlines" }, { href: "#trade", icon: "ship", label: T("Trade") + " · George", words: "trade george autopilot opportunities possible trades long short entry ladder levels stop target max pain liquidation" }, { href: "#journal", icon: "book-open", label: T("Journal"), words: "journal overview calendar month days mood plan kept check-in streak trading days traded day off" }, { href: "#journal/day", icon: "notebook", label: T("Journal") + " · " + T("Daily log"), words: "daily log logbook day video morning outlook passage plan podcast diary check-in mood evening tags note" }, { href: "#alerts", icon: "bell", label: T("Alerts"), words: "alerts notifications inbox bell" }, { href: "#tides", icon: "waves-horizontal", label: T("Tides"), words: "tides macro tide sea wind currents rates dollar fed cpi jobs storm calendar" }, { href: "#snapshot", icon: "camera", label: T("Snapshot"), words: "snapshot home start today video briefing outlook passage plan tides funnels markets what changed" }, { href: "#canvas/groups", icon: "sailboat", label: T("Canvas") + " · " + T("Signal Groups"), words: "canvas lattice signal groups editor build reading labels bullish score" }, { href: "#canvas/sets", icon: "sailboat", label: T("Canvas") + " · " + T("Signal Sets"), words: "canvas lattice signal sets editor yes no decision study what followed" }, { href: "#canvas/radar", icon: "radar", label: T("Canvas") + " · " + T("Radar Scan"), words: "radar prism scan scans watchlist schedule alerts yes match" }, { href: "#help", icon: "circle-question-mark", label: T("Help and guides"), words: "help guides how to explain tutorial training videos faq manual start" }, { href: "#journal/trades", icon: "book-open", label: T("Journal") + " · " + T("Trade log"), words: "trade log trades etoro binance coinbase open positions performance edge risk behaviour" }, { href: "#journal/review", icon: "compass", label: T("Journal") + " · " + T("Review"), words: "review weekly review week ai coach pattern question" }];

// A currency pair's two flags, read from its icon ("🇪🇺🇺🇸" → eu, us). Drawn as pictures (web/public/flags/1x1), because
// Windows shows flag emoji as bare letters.
export function flagsOf(icon) {
  const cps = [...String(icon || "")].map((c) => c.codePointAt(0));
  if (cps.length < 2 || cps.length % 2 || !cps.every((c) => c >= 0x1f1e6 && c <= 0x1f1ff)) return null;
  const out = [];
  for (let i = 0; i < cps.length; i += 2) out.push(String.fromCharCode(97 + cps[i] - 0x1f1e6, 97 + cps[i + 1] - 0x1f1e6));
  return out;
}
const flagSrc = (cc) => `${import.meta.env.BASE_URL}flags/1x1/${cc}.svg`;
export function CfIcon({ icon, size = 24, className = "alogo" }) {
  const flags = flagsOf(icon);
  if (flags) return <span className={className + " cficon flags"} style={{ width: size, height: size }} aria-hidden="true">{flags.slice(0, 2).map((cc) => <img key={cc} src={flagSrc(cc)} alt="" />)}</span>;
  return <span className={className + " letter cficon"} style={{ width: size, height: size, fontSize: Math.round(size * (icon.length > 2 ? 0.36 : 0.58)) }} aria-hidden="true">{icon}</span>;
}

function Logo({ a, src, size = 36 }) {
  const [bad, setBad] = useState(false);
  const cf = a && (a.icon ? a : cfOf(a.key || a.id));        // 🛢️💱 commodities and forex show their own icon
  if (cf && cf.icon) return <CfIcon icon={cf.icon} size={size} />;
  if (src && !bad) return <img className="alogo" src={src} alt="" width={size} height={size} onError={() => setBad(true)} />;
  return <span className="alogo letter" style={{ width: size, height: size }}>{(a.symbol || a.name || "?").slice(0, 1)}</span>;
}
export { Logo };

// The search at the top of every page: type an asset (or a page) and go straight to it. Ctrl K (⌘K) from anywhere.
export default function Search() {
  const [q, setQ] = useState("");
  // A laptop-width top bar has room for a short hint only (the long one was cut off mid-word, 5 Dec 2026).
  const narrowAt = "(min-width: 1024px) and (max-width: 1420px)";
  const [narrow, setNarrow] = useState(() => typeof window !== "undefined" && window.matchMedia && window.matchMedia(narrowAt).matches);
  useEffect(() => { if (!window.matchMedia) return; const m = window.matchMedia(narrowAt), f = () => setNarrow(m.matches); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, []);
  const [open, setOpen] = useState(false);
  const [list, setList] = useState([]);
  const [watch, setWatch] = useState({ crypto: {}, equity: {} });
  const [info, setInfo] = useState({});
  const [sel, setSel] = useState(0);
  const box = useRef(null), input = useRef(null);

  useEffect(() => { universe().then(setList).catch(() => {}); watchlists().then(setWatch).catch(() => {}); }, []);
  useEffect(() => {
    const k = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); input.current && input.current.focus(); setOpen(true); } };
    const out = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    window.addEventListener("keydown", k); document.addEventListener("mousedown", out);
    return () => { window.removeEventListener("keydown", k); document.removeEventListener("mousedown", out); };
  }, []);

  const watched = useMemo(() => new Set([...Object.keys(watch.crypto || {}).map((id) => keyFor("crypto", id)),
    ...Object.keys(watch.equity || {}).map((id) => keyFor("equity", id))]), [watch]);
  const byKey = useMemo(() => Object.fromEntries(list.map((a) => [a.key, a])), [list]);
  const hits = useMemo(() => match(list, q, watched), [list, q, watched]);
  const watchRows = useMemo(() => [...watched].map((k) => byKey[k] || (() => {
    const [kind, id] = k.split("|"); const name = (kind === "Crypto" ? watch.crypto : watch.equity)[id];
    // not in the search list (a small coin): the ticker and name as stored, "Name (TICKER)"
    const saved = typeof name === "string" ? name : id, m = /^(.*?)\s*\(([^()]+)\)\s*$/.exec(saved);
    return { key: k, kind: kind === "Crypto" ? "crypto" : "equity", id, symbol: m ? m[2] : kind === "Crypto" ? saved : id.toUpperCase(), name: m ? m[1] : saved };
  })()), [watched, byKey, watch]);
  const pages = useMemo(() => { const w = q.trim().toLowerCase(); return w.length < 2 ? [] : PAGES().filter((p) => p.words.includes(w) || p.label.toLowerCase().includes(w)); }, [q]);
  const shown = q.trim() ? hits : watchRows.slice(0, 12);

  useEffect(() => {
    const need = shown.map((a) => a.key).filter((k) => !info[k]);
    if (open && need.length) brief(need).then((b) => setInfo((i) => ({ ...i, ...b }))).catch(() => {});
  }, [open, shown.map((a) => a.key).join(",")]);
  useEffect(() => setSel(0), [q]);

  const pick = (href) => { setOpen(false); setQ(""); input.current && input.current.blur(); go(href); };
  const topic = q.trim().length >= 2 ? `#search/${encodeURIComponent(q.trim())}` : null;
  const items = [...shown.map((a) => assetHref(a.key)), ...pages.map((p) => p.href), ...(topic ? [topic, "nav"] : [])];
  const pickAny = (href) => { if (href === "nav") { const text = q.trim(); setOpen(false); setQ(""); openNavigator({ question: text }); } else pick(href); };
  const key = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(items.length - 1, s + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
    else if (e.key === "Enter" && items[sel]) { e.preventDefault(); pickAny(items[sel]); }
    else if (e.key === "Escape") { setOpen(false); input.current.blur(); }
  };
  const cls = (a) => (a.kind === "crypto" ? T("crypto") : a.kind === "commodity" || a.kind === "forex" ? marketLabel(a.kind) : T("equity"));
  const top = q.trim() && hits[0];

  return (
    <div className="search" ref={box}>
      <label className="sr" htmlFor="mn-search">{T("Search MarketNavi")}</label>
      <div className={"sfield" + (open ? " on" : "")}>
        <svg width="17" height="17" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
        <input id="mn-search" ref={input} type="search" autoComplete="off" placeholder={narrow ? T("Search MarketNavi") : T("Search an asset, e.g. XRP or Apple")} value={q}
          onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onKeyDown={key}
          role="combobox" aria-expanded={open} aria-controls="mn-search-list" />
        <kbd>{/Mac|iPhone|iPad/.test(navigator.platform) ? "⌘K" : "Ctrl K"}</kbd>
      </div>
      {open && (
        <div className="sdrop" id="mn-search-list" role="listbox">
          {!q.trim() && <div className="shead">{watchRows.length ? T("Your watchlist") : T("Type a crypto or equity name or symbol.")}</div>}
          {top && (
            <a href={assetHref(top.key)} className={"stop" + (sel === 0 ? " sel" : "")} onClick={(e) => { e.preventDefault(); pick(assetHref(top.key)); }}>
              <Logo a={top} src={(info[top.key] || {}).logo} size={40} />
              <span className="sname"><b>{top.symbol}</b> <span className="m">{top.name} · {cls(top)}</span>
                <span className="m block">{T("Everything about {name} on one page", { name: top.name })}</span></span>
              <Quote i={info[top.key]} />
              <span className="sgo">{T("Open")} ›</span>
            </a>
          )}
          {top && (
            <div className="sjump">
              {[["chart", T("Chart")], ["readings", T("Readings")], ["news", T("News")], ["activity", T("Your activity")]].map(([tab, l]) => (
                <a key={tab} href={assetHref(top.key, tab)} onClick={(e) => { e.preventDefault(); pick(assetHref(top.key, tab)); }}>{l}</a>
              ))}
            </div>
          )}
          {(top ? shown.slice(1) : shown).length > 0 && top && <div className="shead">{T("Also matching")}</div>}
          {(top ? shown.slice(1) : shown).map((a, i) => {
            const n = top ? i + 1 : i;
            return (
              <a key={a.key} href={assetHref(a.key)} className={"srow" + (sel === n ? " sel" : "")} onMouseEnter={() => setSel(n)}
                onClick={(e) => { e.preventDefault(); pick(assetHref(a.key)); }}>
                <Logo a={a} src={(info[a.key] || {}).logo} size={28} />
                <span className="sname"><b>{a.symbol}</b> <span className="m">{a.name} · {cls(a)}</span></span>
                <Quote i={info[a.key]} />
              </a>
            );
          })}
          {pages.length > 0 && <div className="shead">{T("Pages")}</div>}
          {pages.map((p, i) => (
            <a key={p.href} href={p.href} className={"srow" + (sel === shown.length + i ? " sel" : "")} onClick={(e) => { e.preventDefault(); pick(p.href); }}>
              <span className="sname"><b><Icon n={p.icon} size={16} /> {p.label}</b></span>
            </a>
          ))}
          {topic && (
            <>
              <div className="shead">{T("Everywhere in MarketNavi")}</div>
              <a href={topic} className={"srow" + (sel === shown.length + pages.length ? " sel" : "")} onClick={(e) => { e.preventDefault(); pick(topic); }}>
                <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 5h16v11H8l-4 4z" /></svg>
                <span className="sname">{T("News and your Logbook mentioning “{q}”", { q: q.trim() })}</span>
              </a>
              <a href="#" className={"srow" + (sel === shown.length + pages.length + 1 ? " sel" : "")} onClick={(e) => { e.preventDefault(); pickAny("nav"); }}>
                <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="var(--gold)" strokeWidth="1.8" strokeLinejoin="round"><path d="M12 3l1.8 4.6L18 9l-4.2 1.4L12 15l-1.8-4.6L6 9l4.2-1.4z" /></svg>
                <span className="sname">{T("Ask the AI Navigator: “{q}”", { q: q.trim() })}</span>
              </a>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function Quote({ i }) {
  if (!i || i.price == null) return <span className="squote" />;
  return (
    <span className="squote">
      <b>{price(i.price)}</b>
      {i.change != null && <span className={tone(i.change)}>{pct(i.change, 1)}</span>}
    </span>
  );
}
