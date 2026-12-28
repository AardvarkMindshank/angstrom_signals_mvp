import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { T, lang } from "../lib/i18n.js";
import { call } from "../lib/service.js";
import { onFocus, openFromMap, readFocus } from "../lib/mapfocus.js";
import { MARKETS, marketLabel, marketIcon } from "../lib/markets.js";

// 🗺️ The signal map along the bottom of Canvas (Angus, 19 Dec 2026: "will transform the usability of Canvas").
// Wide screens: a strip that stays at the bottom of every Canvas section. Closed, it shows the open item's chain on
// one line (signals → Groups → Sets → funnels); open, the chain with its links, or the whole map. It follows what
// Canvas has open (lib/mapfocus.js), and a click on a Group, Set or funnel opens it in Canvas.
// Phones: no strip; "Show on map" opens the chain full screen (MapButton).
const COLS = [["s:", "signal", () => T("Signals")], ["g:", "blocks", () => T("Groups")], ["t:", "workflow", () => T("Sets")], ["f:", "funnel", () => T("Funnels")]];
const KIND_COL = { signal: "s:", group: "g:", set: "t:", funnel: "f:" };
const KEY = "mn_canvas_map";
const readPrefs = () => { try { return JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { return {}; } };
const savePrefs = (p) => { try { localStorage.setItem(KEY, JSON.stringify({ ...readPrefs(), ...p })); } catch (e) { /* private window */ } };

// 🎨 Categories (Angus, 20 Dec 2026: colour, a key and filters): one colour each, the same in every column. A signal has
// its own; a Group, Set or funnel shows a dot for each category it is built from. No red or green: they mean up and down.
// colours chosen to stay clear of the app's up and down colours, with day and night values (style.css --map-*)
const CATS = [["trend", () => T("Trend"), "var(--map-trend)"], ["momentum", () => T("Momentum"), "var(--map-momentum)"],
  ["volume", () => T("Volume"), "var(--map-volume)"], ["structure", () => T("Structure"), "var(--map-structure)"],
  ["regime", () => T("Regime"), "var(--map-regime)"], ["positioning", () => T("Positioning"), "var(--map-positioning)"],
  ["news", () => T("News & company"), "var(--map-news)"]];
const MKT_COL = { crypto: "var(--t-blue)", equity: "var(--t-green)", commodity: "var(--t-orange)", forex: "var(--t-purple)" };
const CAT_OF = { Trend: "trend", Momentum: "momentum", Volume: "volume", Structure: "structure", Regime: "regime", Positioning: "positioning",
  Sentiment: "news", News: "news", Company: "news" };
const catHelp = () => ({ trend: T("Which way price is heading, and how strongly"), momentum: T("How fast price is moving, and whether it is speeding up or tiring"),
  volume: T("How much trading backs the move"), structure: T("Price levels: support, resistance, highs, lows and breakouts"),
  regime: T("Whether the market is trending or ranging, calm or wild"), positioning: T("How traders are placed: funding, open interest, options"),
  news: T("News, sentiment and company events") });
let cache = null;
const loadMap = () => (cache = cache || call(`/lattice/map?lang=${lang}`).then((d) => {
  const byId = {}, ups = {}, downs = {};
  [...d.signals, ...d.groups, ...d.sets, ...d.funnels].forEach((n) => { byId[n.id] = n; });
  d.edges.forEach(([a, b]) => { (downs[a] = downs[a] || []).push(b); (ups[b] = ups[b] || []).push(a); });
  // each item's categories: its signals' categories, found by walking up to them
  const cats = {};
  const catsOf = (id) => {
    if (cats[id]) return cats[id];
    const n = byId[id];
    if (id.startsWith("s:")) return (cats[id] = [CAT_OF[n && (n.ck || n.cat)] || "trend"]);
    cats[id] = [];
    const got = new Set();
    (ups[id] || []).forEach((u) => catsOf(u).forEach((c) => got.add(c)));
    return (cats[id] = CATS.map(([k]) => k).filter((k) => got.has(k)));
  };
  // the markets each works in: a Group's or Set's fit (no reason = works); a funnel's market; signals fit all
  const fits = {};
  Object.values(byId).forEach((n) => {
    if (!n.id.startsWith("s:")) fits[n.id] = n.market ? [n.market] : MARKETS.filter((m, i) => !(n.fit || [])[i]);
    catsOf(n.id);
  });
  // a signal: the markets where something built on it works (all, if nothing uses it yet)
  d.signals.forEach((n) => {
    const on = new Set((downs[n.id] || []).flatMap((u) => fits[u] || []));
    fits[n.id] = (downs[n.id] || []).length ? MARKETS.filter((m) => on.has(m)) : [...MARKETS];
  });
  return { ...d, byId, ups, downs, cats, fits };
}).catch((e) => { cache = null; throw e; }));

// The chain around what is open: everything it is built from, and everything built on it
function chainOf(M, focus) {
  if (!M || !focus) return null;
  const centre = focus.id && M.byId[focus.id] ? focus.id : "me";
  const keep = new Set([centre]), own = [];
  const walk = (start, links) => {
    const todo = [...start];
    while (todo.length) {
      const id = todo.pop();
      (links[id] || []).forEach((n) => { if (!keep.has(n)) { keep.add(n); todo.push(n); } });
    }
  };
  if (centre === "me") {
    const up = [];
    (focus.up || []).forEach((u) => { if (typeof u === "string") { if (M.byId[u]) { keep.add(u); up.push(u); } } else if (u && u.name) own.push(u.name); });
    walk(up, M.ups);
  } else {
    walk([centre], M.ups);
    walk([centre], M.downs);
  }
  const edges = M.edges.filter(([a, b]) => keep.has(a) && keep.has(b));
  if (centre === "me") (focus.up || []).forEach((u) => { if (typeof u === "string" && M.byId[u]) edges.push([u, "me"]); });
  return { centre, keep, own, edges };
}

// The coloured dots in front of a name: its categories
function Dots({ M, id }) {
  const c = (M.cats && M.cats[id]) || [];
  if (!c.length) return null;
  return <span className="mapdots" aria-hidden="true">{c.map((k) => <i key={k} style={{ background: CATS.find((x) => x[0] === k)[2] }} />)}</span>;
}
const catWords = (M, id) => ((M.cats && M.cats[id]) || []).map((k) => CATS.find((x) => x[0] === k)[1]()).join(", ");

// Is an item faded by the filters? A category: it isn't built from it. A market: it doesn't work there.
const dimmed = (M, id, f, centre) => !!f && id !== "me" && id !== centre && ((f.cat && !((M.cats[id] || []).includes(f.cat))) || (f.mkt && !((M.fits[id] || []).includes(f.mkt))));

// 🎨 The key: each category is also a filter (tap to keep only what is built from it, tap again for all), and the
// markets (keep only what works there). Chosen filters are remembered in this browser.
function Key({ f, setF }) {
  return (
    <div className="mapkey" role="group" aria-label={T("Colour key and filters")}>
      {CATS.map(([k, name, col]) => (
        <button key={k} type="button" className={"mapchip" + (f.cat === k ? " on" : "")} aria-pressed={f.cat === k}
          title={catHelp()[k] + ". " + (f.cat === k ? T("Tap again to show all") : T("Tap to fade everything not built from it"))}
          onClick={() => setF({ ...f, cat: f.cat === k ? "" : k })}><i style={{ background: col }} />{name()}</button>
      ))}
      <span className="mapkeysep" aria-hidden="true" />
      <span className="mapmkts">
      {MARKETS.map((m) => (
        <button key={m} type="button" className={"mapchip mkt" + (f.mkt === m ? " on" : "")} aria-pressed={f.mkt === m}
          title={f.mkt === m ? T("Tap again to show all markets") : T("Fade what doesn't work in {market}", { market: marketLabel(m) })}
          aria-label={marketLabel(m)} onClick={() => setF({ ...f, mkt: f.mkt === m ? "" : m })}><span style={{ color: f.mkt === m ? undefined : MKT_COL[m], display: "inline-flex" }}><Icon n={marketIcon(m)} size={15} /></span></button>
      ))}
      </span>
    </div>
  );
}

function useFilters() {
  const [f, setF] = useState(() => ({ cat: "", mkt: "", ...(readPrefs().filters || {}) }));
  const set = (v) => { setF(v); savePrefs({ filters: v }); };
  return [f, set];
}

function nameOf(M, id, focus) {
  if (id === "me") return focus.name || (focus.kind === "group" ? T("New Group") : focus.kind === "set" ? T("New Set") : T("Your item"));
  const n = M.byId[id];
  return n ? (id.startsWith("t:") && n.key ? `${n.name} (${n.key})` : n.name) : id;
}

// A Set the open funnel uses only when it runs short (and the same funnel, seen from that Set)
const shortOnly = (M, a, b) => [[a, b], [b, a]].some(([x, y]) => ((M.byId[x] || {}).shortonly || []).includes(y));
const labelOf = (M, id, focus, chain) => nameOf(M, id, focus) + (shortOnly(M, id, chain && chain.centre) ? ` · ${T("short only")}` : "");

export function useMapFocus() {
  const [focus, setFocus] = useState(readFocus);
  useEffect(() => onFocus(setFocus), []);
  return focus;
}

function useMap() {
  const [M, setM] = useState(null);
  const [err, setErr] = useState(false);
  useEffect(() => { loadMap().then(setM).catch(() => setErr(true)); }, []);
  return [M, err];
}

const go = openFromMap;

// One line: the names in each column, fewer as space runs out (never cut): 2 per column, then 1, then only the open
// item's name with a count for the other columns (UI review, 19 Dec 2026)
function Line({ M, focus, chain, onPick }) {
  const box = useRef(null);
  const [level, setLevel] = useState(0);
  const parts = COLS.map(([p, , title]) => {
    const ids = [...chain.keep].filter((id) => (id === "me" ? KIND_COL[focus.kind] === p : id.startsWith(p)));
    const owns = p === KIND_COL[focus.kind === "funnel" ? "set" : focus.kind === "set" ? "group" : "x"] ? chain.own : [];
    return [p, ids, owns, title];
  }).filter(([, ids, owns]) => ids.length || owns.length);
  useLayoutEffect(() => { setLevel(0); }, [chain]);
  useLayoutEffect(() => {                               // after each draw: still too wide? show fewer names
    const el = box.current;
    if (el && el.scrollWidth > el.clientWidth + 1 && level < 3) setLevel(level + 1);
  });
  useEffect(() => {                                     // a wider or narrower bar starts again from the most names
    const el = box.current;
    if (!el) return undefined;
    let w = el.clientWidth;
    const ro = new ResizeObserver(() => { if (Math.abs(el.clientWidth - w) > 1) { w = el.clientWidth; setLevel(0); } });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const cap = level === 0 ? 2 : 1;
  return (
    <span className="mapline" ref={box}>
      {parts.map(([p, ids, owns, title], i) => {
        const centre = ids.includes(chain.centre);
        const names = [...ids.map((id) => [id, labelOf(M, id, focus, chain)]), ...owns.map((n) => [null, n])];
        const shown = level >= 2 && !centre ? [] : centre && level >= 2 ? names.filter(([id]) => id === chain.centre) : names.slice(0, cap);
        const more = names.length - shown.length;
        return (
          <React.Fragment key={p}>
            {i > 0 && <Icon n="chevron-right" size={14} className="mapsep" />}
            <span className="mapcol">
              {shown.map(([id, n]) => (id
                ? <button key={id} type="button" className={"mapnode" + (id === chain.centre ? " on" : "") + (level === 3 && id === chain.centre ? " fit" : "")} title={n}
                  onClick={(e) => { e.stopPropagation(); onPick(id); }}><Dots M={M} id={id} />{n}</button>
                : <span key={n} className="mapnode own" title={T("Yours: open it from the Open menu")}>{n}</span>))}
              {more > 0 && <span className="mapmore" title={names.slice(shown.length).map(([, n]) => n).join(", ")}>
                {shown.length ? `+${more}` : `${title()} ${more}`}</span>}
            </span>
          </React.Fragment>
        );
      })}
    </span>
  );
}

// Columns of boxes with the links drawn between them
function Board({ M, focus, chain, whole, onPick, f }) {
  const box = useRef(null);
  const [paths, setPaths] = useState([]);
  const ids = (p) => {
    const all = whole ? [...M.signals.filter((s) => s.used), ...M.groups, ...M.sets, ...M.funnels].map((n) => n.id) : [...chain.keep];
    const out = all.filter((id) => id !== "me" && id.startsWith(p));
    // signals in bands of one colour: by category, in the key's order (the server's order within each)
    if (p === "s:") { const rank = (id) => CATS.findIndex((c) => c[0] === (M.cats[id] || [])[0]); out.sort((a, b) => rank(a) - rank(b)); }
    if (chain && chain.centre === "me" && KIND_COL[focus.kind] === p) out.unshift("me");
    return out;
  };
  const edges = whole ? M.edges : chain.edges;
  // a filter that leaves nothing bright here says so (UI review, 20 Dec 2026)
  const shownIds = COLS.flatMap(([p]) => ids(p)).filter((id) => id !== "me" && !(chain && id === chain.centre));
  const nothing = f && (f.cat || f.mkt) && shownIds.length > 0 && shownIds.every((id) => dimmed(M, id, f));
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return undefined;
    const draw = () => {
      const r0 = el.getBoundingClientRect();
      const at = {};
      el.querySelectorAll("[data-node]").forEach((b) => { const r = b.getBoundingClientRect(); at[b.dataset.node] = [r.left - r0.left + el.scrollLeft, r.right - r0.left + el.scrollLeft, (r.top + r.bottom) / 2 - r0.top + el.scrollTop]; });
      setPaths(edges.filter(([a, b]) => at[a] && at[b]).map(([a, b]) => {
        const [, x1, y1] = at[a], [x2, , y2] = at[b], mid = (x1 + x2) / 2;
        const lit = chain && chain.keep.has(a) && chain.keep.has(b);
        const c = chain && chain.centre;
        return [`${a}>${b}`, `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`, lit, dimmed(M, a, f, c) || dimmed(M, b, f, c)];
      }));
    };
    draw();
    const ro = new ResizeObserver(draw);
    ro.observe(el);
    el.addEventListener("scroll", draw, { passive: true });
    return () => { ro.disconnect(); el.removeEventListener("scroll", draw); };
  }, [M, chain, whole, focus, f]);
  return (
    <div className="mapboard" ref={box}>
      {nothing && <p className="mapnothing">{f.cat ? T("Nothing here uses {what}.", { what: CATS.find((c) => c[0] === f.cat)[1]() }) : T("Nothing here works in {market}.", { market: marketLabel(f.mkt) })}</p>}
      <svg className="maplinks" aria-hidden="true">
        {paths.map(([k, d, lit, dim], i) => <path key={k + i} d={d} className={[lit ? "lit" : "", dim ? "dim" : ""].join(" ").trim() || undefined} />)}
      </svg>
      {COLS.map(([p, icon, title]) => {
        const list = ids(p);
        const owns = !whole && p === KIND_COL[focus.kind === "funnel" ? "set" : focus.kind === "set" ? "group" : "x"] ? chain.own : [];
        return (
          <div key={p} className="mapcolumn">
            <div className="maphead"><Icon n={icon} size={14} /> {title()} <span className="mapcount">{list.length + owns.length}</span></div>
            {list.map((id) => (
              <button key={id} type="button" data-node={id} title={M.byId[id] ? [nameOf(M, id, focus), shortOnly(M, id, chain && chain.centre) ? T("Used only when the funnel runs short") : "", M.byId[id].question, catWords(M, id), M.byId[id].job].filter(Boolean).join(" · ") : ""}
                className={"mapnode" + (chain && id === chain.centre ? " on" : chain && chain.keep.has(id) ? " in" : "") + (dimmed(M, id, f, chain && chain.centre) ? " dim" : "")}
                onClick={() => onPick(id)}><Dots M={M} id={id} />{labelOf(M, id, focus, chain)}</button>
            ))}
            {owns.map((n) => <span key={n} className="mapnode own" title={T("Yours: open it from the Open menu")}>{n}</span>)}
            {!list.length && !owns.length && <span className="mapnone">{T("None")}</span>}
          </div>
        );
      })}
    </div>
  );
}

function usePick(focus) {
  // A signal has no page: picking one shows what uses it, here only. Anything else opens in Canvas.
  const [local, setLocal] = useState(null);
  useEffect(() => { setLocal(null); }, [focus]);
  const pick = (id) => { if (id === "me") return; if (id.startsWith("s:")) setLocal({ kind: "signal", id, name: "" }); else { setLocal(null); go(id); } };
  return [local || focus, pick];
}

export default function MapStrip() {
  const outer = useMapFocus();
  const [focus, pick] = usePick(outer);
  const [M, err] = useMap();
  const prefs = useMemo(readPrefs, []);
  const [open, setOpen] = useState(!!prefs.open);
  const [whole, setWhole] = useState(false);
  const [h, setH] = useState(Math.max(180, Math.min(prefs.h || 300, 640)));
  const chain = useMemo(() => chainOf(M, focus), [M, focus]);
  const [f, setF] = useFilters();
  const toggle = () => { setOpen((o) => { savePrefs({ open: !o }); return !o; }); };
  const drag = (e) => {
    e.preventDefault();
    const y0 = e.clientY, h0 = h;
    let last = h0;
    const move = (ev) => { last = Math.max(160, Math.min(window.innerHeight * 0.7, h0 + (y0 - ev.clientY))); setH(last); };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); savePrefs({ h: Math.round(last) }); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };
  const nudge = (e) => {
    if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
    e.preventDefault();
    const n = Math.max(160, Math.min(window.innerHeight * 0.7, h + (e.key === "ArrowUp" ? 40 : -40)));
    setH(n); savePrefs({ h: Math.round(n) });
  };
  return (
    <section className={"mapstrip" + (open ? " open" : "")} aria-label={T("Map")}>
      {open && <div className="mapgrip" role="separator" aria-orientation="horizontal" aria-label={T("Drag to make the map taller or shorter")}
        title={T("Drag to make the map taller or shorter")} tabIndex={0} onPointerDown={drag} onKeyDown={nudge}><Icon n="grip-horizontal" size={16} /></div>}
      <div className="mapbar" onClick={toggle}>
        <span className="maptitle"><Icon n="map" size={16} /> {T("Map")}</span>
        {err ? <span className="mapnone">{T("The map isn't reachable just now.")}</span>
          : !M ? <span className="mapnone">{T("Loading…")}</span>
          : chain ? (open ? <span className="mapnone" /> : <Line M={M} focus={focus} chain={chain} onPick={pick} />)
          : <span className="mapnone">{T("Open a Group, Set or funnel to see what it is built from and what uses it.")}</span>}
        <span className="mapctl" onClick={(e) => e.stopPropagation()}>
          {open && <button type="button" className={"ghost mapbtn mapwhole" + (whole || !chain ? " on" : "")} aria-pressed={whole || !chain} disabled={!chain}
            onClick={() => setWhole((w) => !w)}
            title={!chain ? T("Showing the whole map: open a Group, Set or funnel to see only what is linked to it")
              : whole ? T("Show only what is linked to the open item") : T("Show every provided Group, Set and funnel")}>
            <Icon n={whole || !chain ? "minimize-2" : "maximize-2"} size={15} /> {whole || !chain ? T("Linked only") : T("Whole map")}</button>}
          <button type="button" className="ghost icon mapbtn" onClick={toggle} aria-expanded={open}
            aria-label={open ? T("Close the map") : T("Open the map")} title={open ? T("Close the map") : T("Open the map")}>
            <Icon n={open ? "chevron-down" : "chevron-up"} size={16} /></button>
        </span>
      </div>
      {open && M && <Key f={f} setF={setF} />}
      {open && M && <div className="mapbody" style={{ height: h }}><Board M={M} focus={focus || {}} chain={chain} whole={whole || !chain} onPick={pick} f={f} /></div>}
    </section>
  );
}

// Phones: the same chain, full screen, from a "Show on map" button
export function MapButton() {
  const outer = useMapFocus();
  const [shown, setShown] = useState(false);
  const [M, err] = useMap();
  const [focus, pick] = usePick(outer);
  const chain = useMemo(() => chainOf(M, focus), [M, focus]);
  const [f, setF] = useFilters();
  const [whole, setWhole] = useState(false);
  const [keyOpen, setKeyOpen] = useState(false);
  const boardRef = useRef(null);
  useEffect(() => {                                     // opens on the open item: scrolled to it, sideways and down
    if (!shown || !boardRef.current) return;
    const t = setTimeout(() => { const box = boardRef.current, n = box && box.querySelector(".mapnode.on");
      if (!n) return;
      const b = box.getBoundingClientRect(), r = n.getBoundingClientRect();     // only the map scrolls, never the page
      box.scrollLeft += r.left - b.left - (b.width - r.width) / 2;
      box.scrollTop += r.top - b.top - (b.height - r.height) / 2;
    }, 60);
    return () => clearTimeout(t);
  }, [shown, whole, M, focus]);
  useEffect(() => {
    if (!shown) return undefined;
    const esc = (e) => { if (e.key === "Escape") setShown(false); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [shown]);
  return (
    <>
      <button type="button" className="ghost mapphone" onClick={() => setShown(true)}
        title={outer ? T("See what the open item is built from and what uses it") : T("See the whole map: every provided Group, Set and funnel")}>
        <Icon n="map" size={16} /> {T("Show on map")}</button>
      {shown && (
        <div className="mapfull" role="dialog" aria-modal="true" aria-label={T("Map")}>
          <div className="mapfullhead">
            <button type="button" className="ghost" onClick={() => setShown(false)}><Icon n="arrow-left" size={16} /> {T("Back")}</button>
            <span className="maptitle"><Icon n="map" size={16} /> {T("Map")}</span>
            {M && <button type="button" className={"ghost mapbtn mapfilt" + (keyOpen ? " on" : "")} aria-expanded={keyOpen} style={{ marginLeft: "auto" }}
              onClick={() => setKeyOpen((o) => !o)} title={T("Colour key and filters")} aria-label={T("Filter")}><Icon n="sliders-horizontal" size={17} />{(f.cat || f.mkt) ? <span className="mapfn">{(f.cat ? 1 : 0) + (f.mkt ? 1 : 0)}</span> : null}</button>}
            {chain && M && <button type="button" className={"ghost mapbtn mapwhole" + (whole ? " on" : "")} aria-pressed={whole}
              onClick={() => setWhole((w) => !w)} title={whole ? T("Linked only") : T("Whole map")} aria-label={whole ? T("Linked only") : T("Whole map")}>
              <Icon n={whole ? "minimize-2" : "maximize-2"} size={15} /><span className="mapwtxt"> {whole ? T("Linked only") : T("Whole map")}</span></button>}
          </div>
          <p className="mapcap">{T("Tap a Group, Set or funnel to open it; tap a signal to see what uses it. Scroll sideways for the other columns.")}</p>
          {M && keyOpen && <Key f={f} setF={setF} />}
          {/* 🗺️ the same map as on a wide screen (Angus, 20 Dec 2026: "make it the same map and make it scrollable"):
              the columns with their links, scrolling sideways and down */}
          {err ? <p className="note bad">{T("The map isn't reachable just now.")}</p>
            : !M ? <p className="muted">{T("Loading…")}</p>
            : <>
              <div className="mapfullboard" ref={boardRef}>
                <Board M={M} focus={focus || {}} chain={chain} whole={whole || !chain} f={f}
                  onPick={(id) => { if (!id.startsWith("s:") && id !== "me") setShown(false); pick(id); }} />
              </div>
            </>}
        </div>
      )}
    </>
  );
}
