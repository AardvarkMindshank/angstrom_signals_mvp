import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Icon, { Tile } from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";
import { supabase } from "../../lib/supabase.js";
import { universe, watchlists, keyFor } from "../../lib/assets.js";
import { rewardPosition } from "../../lib/journal.js";
import { assetHref } from "../../components/Search.jsx";
import { usd } from "../../lib/format.js";
import { popOut } from "../../lib/screen.js";
import { currentSettings, keepChoice, notSaved, preferences, saveSettings } from "../../lib/account.js";
import { extra } from "../../lib/store.js";
import { whyFailed } from "../../lib/service.js";
import Failed from "../../components/Failed.jsx";

// 🌊 Ripples (3 Dec 2026, from the approved News Flow prototype): every story the news wire (news_wire.py) keeps, as it
// lands, on a timeline that flows right to left. A story is a dot on its rail (crypto, stocks, markets & policy):
// bigger and brighter the more outlets carry it, coloured by its mood once the stories are tagged. The assets it
// names sit in rows below, tied to it by thin lines. Tap a dot or an asset and a ripple runs out across the screen;
// each linked story flashes as the ripple reaches it. A new story lands with a ripple of its own. Replay runs a past
// day at speed. Described, never advice.
const MIN = 60000, HOUR = 60 * MIN;
const RAILS = [["crypto", () => T("Crypto")], ["stocks", () => T("Stocks")], ["macro", () => T("Markets & policy")]];
const KINDS = [["topic", () => T("Topics")], ["crypto", () => T("Crypto")], ["equity", () => T("Equities")], ["cmd", () => T("Commodities")], ["fx", () => T("Rates & currencies")]];
// Markets the asset list doesn't hold, found by their words
const MARKET_TERMS = [["Oil", "cmd", /\b(oil|crude|brent|wti|opec)\b/i], ["Gold", "cmd", /\bgold\b/i],
  ["USD", "fx", /\b(dollar|greenback|dxy)\b/i], ["Rates", "fx", /\b(fed|federal reserve|rate cuts?|rate hikes?|interest rates?|yields?|treasur\w*)\b/i]];
// Asset names that are everyday words too, matched by their ticker only
const COMMON = new Set(["strategy", "target", "block", "snap", "gap", "match", "unity", "toast", "near", "maker", "flow", "gas",
  "stacks", "theta", "chewy", "pinterest", "shell", "visa", "ford", "general", "first", "trade", "bitcoin cash"]);
const SPEEDS = [2, 6, 15];
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const hash = (n) => { let x = Math.sin(n * 9301 + 49297) * 233280; return x - Math.floor(x); };
// 🔤 a rough tone from a headline's words, used only until the AI has read the story (shown as such)
const DOWN = /\b(falls?|fell|drops?|dropped|plunges?|plunged|crash(es|ed)?|tumbles?|tumbled|sinks?|sank|slumps?|slumped|slides?|slid|sell-?off|selloff|losses|loses|lost|lowest|tanks?|tanking|bleeds?|wipes? out|liquidat\w*|fears?|warns?|warning|risks?|plummets?|dives?|slips?|sheds?|down \d)/i;
const UP = /\b(rises?|rose|jumps?|jumped|surges?|surged|soars?|soared|rall(y|ies|ied)|gains?|gained|climbs?|climbed|record high|bounces?|rebounds?|recovers?|beats?|tops?|hits? (a )?new high|up \d|turns positive|adds \$)/i;
function wordTone(title) {
  const t = String(title || ""), d = DOWN.test(t), u = UP.test(t);
  return d && !u ? -0.5 : u && !d ? 0.5 : null;
}
const outletColour = (name) => { const n = String(name || "?"); return `hsl(${Math.round(hash(n.length * 31 + n.charCodeAt(0) * 7 + n.charCodeAt(n.length - 1)) * 360)} 45% 38%)`; };
const tone = (s) => (s == null ? [143, 163, 192] : s > 0.15 ? [25, 178, 142] : s < -0.15 ? [229, 83, 75] : [123, 135, 153]);
const rgb = ([r, g, b], a = 1) => `rgba(${r},${g},${b},${a})`;
const iso = (ms) => new Date(ms).toISOString();
const timeOf = (ms) => new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" }).format(new Date(ms));
const dayOf = (ms) => new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short" }).format(new Date(ms));
const stories = (n) => (n === 1 ? T("1 story") : T("{n} stories", { n }));
const outlets = (n) => (n === 1 ? T("1 outlet") : T("{n} outlets", { n }));
const moodWord = (v) => (v == null ? "" : v > 0.15 ? T("Mostly upbeat") : v < -0.15 ? T("Mostly downbeat") : T("Mixed"));

// The asset spotter: the larger assets and your own, by name (whole words) or ticker (as written, in capitals)
function spotter(list, mine) {
  const pick = list.filter((a) => mine.has(a.key) || (a.kind === "crypto" ? a.rank <= 40 : a.rank <= 60));
  const terms = pick.map((a) => {
    const sym = String(a.symbol || "").toUpperCase(), name = String(a.name || "").replace(/\s*\([^)]*\)\s*$/, "").trim();
    const res = [];
    if (name.length >= 4 && !COMMON.has(name.toLowerCase())) res.push(new RegExp(`\\b${esc(name)}\\b`, "i"));
    if (sym.length >= 2) res.push(new RegExp(`(^|[^A-Za-z0-9])\\$?${esc(sym)}(?![A-Za-z0-9])`));
    return { sym, key: a.key, kind: a.kind, res };
  });
  return (text) => {
    const out = [];
    terms.forEach((t) => { if (t.res.some((r) => r.test(text))) out.push({ sym: t.sym, key: t.key, kind: t.kind }); });
    MARKET_TERMS.forEach(([sym, kind, re]) => { if (re.test(text)) out.push({ sym, key: null, kind }); });
    return out;
  };
}

// every story in the window, a page at a time: the database returns at most 1,000 rows a request, so a busy window
// (about 300 stories an hour since 4 Dec 2026) lost its newest stories, the ones that matter most
async function loadStories(from, to, since) {
  const rows = [];
  for (let page = 0; page < 12; page++) {
    let q = supabase.from("news_stories")
      .select("id,title,link,source,published_at,first_seen,last_seen,rail,outlets,sources,assets,topics,sentiment,thread,summary,tagged_at")
      .gte("published_at", iso(from)).lt("published_at", iso(to));
    // since: only what changed after it (a new story, another outlet, or its tags)
    if (since) q = q.or(`last_seen.gte."${iso(since)}",tagged_at.gte."${iso(since)}"`);
    const { data, error } = await q.order("published_at").order("id").range(page * 1000, page * 1000 + 999);
    if (error) throw error;
    rows.push(...(data || []));
    if (!data || data.length < 1000) break;
  }
  return rows;
}

async function loadMine() {
  const [w, pos] = await Promise.all([watchlists().catch(() => ({ crypto: {}, equity: {} })),
    supabase.from("trade_open_positions").select("asset_key,symbol,name,invested_usd,pnl_usd,copied,asset_class,leverage,direction,opened_at").limit(2000)]);
  const held = {};
  (pos.data || []).forEach((p) => {
    if (p.copied || rewardPosition(p) || !p.asset_key) return;
    const h = held[p.asset_key] || (held[p.asset_key] = { key: p.asset_key, sym: String(p.symbol || p.name || "").toUpperCase(), value: 0, pnl: 0 });
    h.value += Number(p.invested_usd || 0) + Number(p.pnl_usd || 0); h.pnl += Number(p.pnl_usd || 0);
  });
  const watch = [...Object.keys(w.crypto || {}).map((id) => keyFor("crypto", id)), ...Object.keys(w.equity || {}).map((id) => keyFor("equity", id))];
  return { held: Object.values(held).sort((a, b) => b.value - a.value), watch };
}

export default function Ripples({ screen, q: q0, story }) {    // screen: in a pop-out window of its own (lib/screen.js)
  const box = useRef(null);
  const [width, setWidth] = useState(1000);
  const [list, setList] = useState(null);          // the stories in view (live) or of the replayed day
  const [err, setErr] = useState(null), [round, setRound] = useState(0);
  const [now, setNow] = useState(Date.now());
  const [mode, setMode] = useState("live");
  const [day, setDay] = useState(0);               // replay: days back
  const [speed, setSpeed] = useState(6);
  const [playing, setPlaying] = useState(true);
  const [head, setHead] = useState(0);             // replay: the playhead
  const [sel, setSel] = useState(null);
  const [focus, setFocus] = useState(null);        // an asset's symbol
  const [filter, setFilter] = useState("all");      // a rail, or all of them
  const [only, setOnly] = useState({ held: false, watch: false });   // narrow to your positions and/or watchlist (either, both or neither)
  const [heat, setHeat] = useState(true);
  const [rings, setRings] = useState([]);           // ripples running
  const [flash, setFlash] = useState(null);        // {at, delays: {id: ms}}
  const [assets, setAssets] = useState([]);
  const [mine, setMine] = useState({ held: [], watch: [] });
  const seen = useRef(null);
  const ringId = useRef(0);
  const [pan, setPan] = useState(0);               // how far back the view has been dragged (ms)
  const [older, setOlder] = useState([]);           // earlier stories fetched while dragging back
  const loadedFrom = useRef(null);
  const drag = useRef(null);                       // {x, pan, moved}
  const [dragging, setDragging] = useState(false);
  const panel = useRef(null);
  // 🔎 the search: comma-separated assets, outlets, topics or words (from the address, so a pop-out or bookmark keeps it)
  const [qs, setQs] = useState(() => String(q0 || "").split(",").map((x) => x.trim()).filter(Boolean));
  const keepQ = (list) => {
    setQs(list);
    const v = list.join(","), base = screen ? "#screen/ripples" : "#ripples";
    try { window.history.replaceState(null, "", v ? `${base}/${encodeURIComponent(v)}` : base); } catch (e) { /* older browser */ }
  };
  // ☀️ the pond follows the app's day or night look
  const [light, setLight] = useState(() => !document.documentElement.classList.contains("night"));
  useEffect(() => {
    const m = new MutationObserver(() => setLight(!document.documentElement.classList.contains("night")));
    m.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => m.disconnect();
  }, []);
  // ⚙️ the member's Ripples settings (Settings → Ripples): the You column's order, ripple strength, haze size
  const [opt, setOpt] = useState(() => ({ ...currentSettings() }));
  useEffect(() => { extra(preferences().then((p) => setOpt(p.settings || {}))); }, []);
  const youLive = opt.ripples_you === "live";
  const ringK = ["subtle", "bold"].includes(opt.ripples_ring) ? opt.ripples_ring : "normal";
  const hazeK = { small: 0.65, wide: 1.45 }[opt.ripples_haze] || 1;
  const youOrder = useRef(null);
  // 🔔 a search with alerts on (news_alerts.py, kind "search"): up to five, kept for the account
  const savedQ = Array.isArray(opt.ripple_alerts) ? opt.ripple_alerts : [];
  const qText = qs.join(", ");
  const alerted = !!qText && savedQ.some((x) => x.toLowerCase() === qText.toLowerCase());
  const alertSearch = () => {
    if (!qText) return;
    const next = alerted ? savedQ.filter((x) => x.toLowerCase() !== qText.toLowerCase()) : [...savedQ, qText].slice(-5);
    setOpt((o) => ({ ...o, ripple_alerts: next }));
    saveSettings({ ripple_alerts: next }, { ripple_alerts: savedQ }).catch(() => { setOpt((o) => ({ ...o, ripple_alerts: savedQ })); notSaved(); });      // gold only when alerts will come
  };
  const fyOpen = opt.ripples_fy !== false;           // For you, open or folded (kept for the account)
  const foldFy = () => { const v = !fyOpen; setOpt((o) => ({ ...o, ripples_fy: v })); keepChoice({ ripples_fy: v }); };                     // fixed order: worked out once, when the news and your lists are in
  const leftList = useRef(null);
  useEffect(() => {      // the article picked in the pond is brought into view in the list (the list scrolls, not the page)
    const el = leftList.current; if (!el) return;
    const on = el.querySelector(".rprow2.on"); if (!on) return;
    const top = on.offsetTop, bottom = top + on.offsetHeight;
    if (top < el.scrollTop || bottom > el.scrollTop + el.clientHeight) el.scrollTo({ top: Math.max(0, top - 40), behavior: "smooth" });
  }, [sel, focus]);
  const landed = useRef([]);                        // stories that just became news of substance, waiting to ripple
  // ↔ the divider under the pond: drag it to share the width between the list and the story (kept in this browser)
  const cols = useRef(null);
  const [split, setSplit] = useState(() => { try { const v = Number(localStorage.getItem("mn_rp_split")); return v >= 20 && v <= 70 ? v : 38; } catch (e) { return 38; } });
  const keepSplit = (v) => { setSplit(v); try { localStorage.setItem("mn_rp_split", String(Math.round(v))); } catch (e) { /* private window */ } };
  const grab = (e) => {
    e.preventDefault();
    const el = cols.current; if (!el) return;
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch (err) { /* older browser */ }
    const box0 = el.getBoundingClientRect(); let last = split;
    document.body.classList.add("resizing");
    const mv = (ev) => { last = Math.max(20, Math.min(70, ((ev.clientX - box0.left) / box0.width) * 100)); setSplit(last); };
    const done = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", done); window.removeEventListener("pointercancel", done); document.body.classList.remove("resizing"); keepSplit(last); };
    window.addEventListener("pointermove", mv); window.addEventListener("pointerup", done); window.addEventListener("pointercancel", done);
  };
  useLayoutEffect(() => {
    const el = box.current; if (!el) return;
    const top = el.getBoundingClientRect().top, m = {};
    el.querySelectorAll(".rpyi[data-sym]").forEach((b) => { const r0 = b.getBoundingClientRect(); m[b.dataset.sym] = r0.top - top + r0.height / 2; });
    if (JSON.stringify(m) !== JSON.stringify(youY)) setYouY(m);
  });
  const [youY, setYouY] = useState({});            // where each item of the You column sits, for the gold lines out of it

  // a phone layout by the window's width, the same breakpoint as the styles (760px); deciding by the pond's own width
  // gave a half-phone, half-desktop pond in a narrow desktop window (Angus, 4 Dec 2026)
  const [vw, setVw] = useState(() => window.innerWidth);
  useEffect(() => { const f = () => setVw(window.innerWidth); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, []);
  const phone = vw <= 760;
  const SPAN = (phone ? 3 : 6) * HOUR;
  const [tall, setTall] = useState(() => window.innerHeight);
  useEffect(() => { if (!screen) return undefined; const f = () => setTall(window.innerHeight); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, [screen]);
  // in a pop-out the pond fills the window's height and everything in it stretches to match
  const S = screen && !phone ? Math.max(0.8, Math.min(1.6, (tall - 120) / 760)) : 1;
  // 📱 the right-hand line sits near the edge on a phone (64px of a 360px pond was wasted; Angus, 5 Dec 2026), and all
  // four rows of chips show (only topics and crypto fitted before)
  const RIGHT = phone ? 16 : 64;
  const H = phone ? 410 + 4 * 38 + 14 : Math.round(760 * S);
  const LEFT = phone ? 10 : 176;
  const RAIL_Y = phone ? { crypto: 80, stocks: 190, macro: 300 } : { crypto: 120 * S, stocks: 290 * S, macro: 440 * S };
  const ROW0 = phone ? 410 : 580 * S, ROWH = phone ? 38 : 44;

  useEffect(() => {
    const el = box.current; if (!el) return undefined;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth || 1000)); ro.observe(el); setWidth(el.clientWidth || 1000);
    return () => ro.disconnect();
  }, []);
  useEffect(() => { universe().then(setAssets).catch(() => setAssets([])); loadMine().then(setMine).catch(() => {}); }, []);

  // Live: the last hours, then every minute only what changed (24 Dec 2026: every open screen read all of it again each
  // minute, about 100 MB an hour). A story not seen before lands with a ripple.
  useEffect(() => {
    if (mode !== "live") return undefined;
    let live = true, held = new Map(), mark = 0, full = 0;
    const load = async () => {
      const from = Date.now() - SPAN - HOUR, to = Date.now() + 70 * MIN;     // the wire takes a headline dated up to an hour ahead
      const whole = !mark || Date.now() - full > 30 * MIN;      // everything again every half hour, in case one was missed
      const got = await loadStories(from, to, whole ? 0 : mark - 15 * MIN);    // the wire stamps a round when it starts and saves it minutes later
      if (whole) { held = new Map(); full = Date.now(); }
      got.forEach((r) => {
        held.set(r.id, r);
        mark = Math.max(mark, Date.parse(r.last_seen) || 0, Date.parse(r.tagged_at) || 0);
      });
      held.forEach((r, id) => { if (Date.parse(r.published_at) < from) held.delete(id); });
      return [...held.values()].filter((r) => Date.parse(r.published_at) < Date.now() + 10 * MIN).sort((a, b) => Date.parse(a.published_at) - Date.parse(b.published_at) || a.id - b.id);
    };
    const get = () => load().then((rows) => {
      if (!live) return;
      // 🌊 a story of substance (two or more outlets) that wasn't one a minute ago, new or just picked up by a second
      // outlet, ripples once it is on screen (see the effect below)
      const big = rows.filter((r) => (r.outlets || 1) >= 2).map((r) => r.id);
      if (seen.current) landed.current.push(...big.filter((id) => !seen.current.has(id)).slice(-6));
      seen.current = new Set(big);
      if (loadedFrom.current == null) loadedFrom.current = Date.now() - SPAN - HOUR;
      setList(rows); setErr(null);
    }).catch(async (e) => { const w = await whyFailed(e); if (live) setErr(w); });
    get();
    const t = setInterval(get, 60000);
    return () => { live = false; clearInterval(t); };
  }, [mode, SPAN, round]);
  // Replay: a whole day (and the hours before it, so the screen starts full)
  useEffect(() => {
    if (mode !== "replay") return undefined;
    let live = true;
    const start = new Date(); start.setHours(0, 0, 0, 0); const from = start.getTime() - day * 24 * HOUR;
    setList(null); setHead(Math.min(Date.now(), from + 2 * HOUR)); seen.current = null; setPan(0);   // never ahead of now
    loadStories(from - SPAN, Math.min(Date.now(), from + 24 * HOUR)).then((rows) => { if (live) { setList(rows); setErr(null); } }).catch(async (e) => { const w = await whyFailed(e); if (live) setErr(w); });
    return () => { live = false; };
  }, [mode, day, SPAN, round]);
  // The clock: the live time, or the playhead moving at the chosen speed
  // live: every 10 seconds (a dot moves about a pixel every 20 seconds, and redrawing hundreds of them every second made
  // the pond flicker, 4 Dec 2026); replay: every second, as the playhead runs
  useEffect(() => {
    const t = setInterval(() => {
      if (mode === "live") setNow(Date.now());
      else if (playing) setHead((h) => Math.min(Date.now(), h + speed * MIN));
    }, mode === "live" ? 10000 : 1000);
    return () => clearInterval(t);
  }, [mode, playing, speed]);
  const at = mode === "live" ? now : head;
  const viewAt = at - pan;                          // the moment at the right edge
  // Dragging back past what is loaded fetches the earlier hours (live; a replayed day is loaded whole)
  const needFrom = Math.floor((viewAt - SPAN) / HOUR) * HOUR;
  useEffect(() => {
    if (mode !== "live" || loadedFrom.current == null || needFrom >= loadedFrom.current) return;
    const to = loadedFrom.current, from = needFrom - 2 * HOUR;
    loadedFrom.current = from;
    loadStories(from, to).then((rows) => setOlder((o) => [...rows, ...o])).catch(() => { loadedFrom.current = to; });
  }, [needFrom, mode]);
  useEffect(() => { setPan(0); setOlder([]); loadedFrom.current = null; }, [mode]);
  // a finger or the mouse drags the timeline; a trackpad or shift + wheel scrolls it
  const msPerPx = SPAN / Math.max(200, width - RIGHT - LEFT);
  const maxPan = (mode === "live" ? 7 * 24 : 24) * HOUR;      // a week back live; a replayed day is loaded whole
  const panBy = (dx) => setPan((p) => Math.max(0, Math.min(maxPan, p + dx * msPerPx)));
  useEffect(() => {
    const el = box.current; if (!el) return undefined;
    const wheel = (e) => {
      const dx = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.shiftKey ? e.deltaY : 0;
      if (!dx) return;
      e.preventDefault(); panBy(-dx);
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  });
  const down = (e) => { if (e.button && e.button !== 0) return; drag.current = { x: e.clientX, pan, moved: false, id: e.pointerId }; };
  const move = (e) => {
    const d = drag.current; if (!d) return;
    const dx = e.clientX - d.x;
    if (!d.moved && Math.abs(dx) < 6) return;
    if (!d.moved) { d.moved = true; setDragging(true); try { box.current.setPointerCapture(d.id); } catch (err) { /* old browser */ } }
    setPan(Math.max(0, Math.min(maxPan, d.pan + dx * msPerPx)));
  };
  const up = () => { const d = drag.current; drag.current = null; if (d && d.moved) { setDragging(false); justDragged.current = true; setTimeout(() => { justDragged.current = false; }, 50); } };
  const justDragged = useRef(false);
  // Replay: a story lands as the playhead passes it
  const prevHead = useRef(head);
  useEffect(() => {
    if (mode !== "replay" || !list) { prevHead.current = head; return; }
    list.filter((s) => { const t = Date.parse(s.published_at); return t > prevHead.current && t <= head; }).slice(-4).forEach((s) => ripple(s, 0.45));
    prevHead.current = head;
  }, [head]);

  const spot = useMemo(() => spotter(assets, new Set([...mine.held.map((h) => h.key), ...mine.watch])), [assets, mine]);
  const symOfKey = useMemo(() => Object.fromEntries(assets.map((a) => [a.key, String(a.symbol || "").toUpperCase()])), [assets]);
  // what a tagged asset is: the asset list's kind and key, or one of the markets
  const bySym = useMemo(() => {
    const m = { OIL: ["cmd", null], GOLD: ["cmd", null], USD: ["fx", null], RATES: ["fx", null] };
    [...assets].reverse().forEach((a) => { m[String(a.symbol || "").toUpperCase()] = [a.kind, a.key]; });
    return m;
  }, [assets]);
  const heldSyms = useMemo(() => new Set(mine.held.map((h) => symOfKey[h.key] || h.sym).filter(Boolean)), [mine, symOfKey]);
  const watchSyms = useMemo(() => new Set(mine.watch.map((k) => symOfKey[k]).filter(Boolean)), [mine, symOfKey]);
  const mySyms = useMemo(() => new Set([...heldSyms, ...watchSyms]), [heldSyms, watchSyms]);
  const onlySyms = only.held || only.watch ? new Set([...(only.held ? heldSyms : []), ...(only.watch ? watchSyms : [])]) : null;

  const X = (t) => width - RIGHT - ((viewAt - t) / SPAN) * (width - RIGHT - LEFT);
  // each story once, however many fetches brought it (an earlier fetch and a later one can share a boundary minute: two
  // copies of one story left stale, unclickable copies on screen, 4 Dec 2026)
  const all = useMemo(() => { const m = new Map(); [...older, ...(list || [])].forEach((s) => m.set(s.id, s)); return [...m.values()]; }, [list, older]);
  const view = useMemo(() => all.map((s) => {
    const t = Date.parse(s.published_at);
    // the AI's tags once the story is tagged (assets and topics), else the assets its headlines name
    const tags = s.tagged_at ? [...(s.assets || []).map((a) => { const sym = String(a).toUpperCase(), k = bySym[sym] || ["equity", null];
      return { sym: sym === "OIL" ? "Oil" : sym === "GOLD" ? "Gold" : sym === "RATES" ? "Rates" : sym, key: k[1], kind: k[0] }; }),
      ...(s.topics || []).map((tp) => ({ sym: tp, key: null, kind: "topic" }))]
      : spot([s.title, ...(s.sources || []).map((x) => x.title)].join(" · "));
    const uniq = []; tags.forEach((g) => { if (!uniq.some((u) => u.sym === g.sym)) uniq.push(g); });
    // the AI reads stories two or more outlets carry; until it has, the tone comes from the headline's own words
    const guess = s.sentiment == null ? wordTone(s.title) : null;
    return { ...s, t, tags: uniq, sentiment: s.sentiment != null ? Number(s.sentiment) : guess, guessed: s.sentiment == null && guess != null };
  }), [all, spot, bySym]);
  // 🔎 what each search word is: an asset, a topic, an outlet, or else words to find in headlines
  const outletNames = useMemo(() => { const m = new Map(); view.forEach((s) => (s.sources || []).forEach((o) => { if (o.source) m.set(String(o.source), (m.get(String(o.source)) || 0) + 1); })); return m; }, [view]);
  const topicNames = useMemo(() => { const m = new Set(); view.forEach((s) => s.tags.forEach((g) => { if (g.kind === "topic") m.add(g.sym); })); return [...m]; }, [view]);
  const tagSyms = useMemo(() => { const m = new Set(); view.forEach((s) => s.tags.forEach((g) => { if (g.kind !== "topic") m.add(g.sym); })); return [...m]; }, [view]);
  const classify = (text) => {
    const low = text.toLowerCase(), up = text.toUpperCase();
    const sym = tagSyms.find((x) => x.toLowerCase() === low) || (assets.find((a) => String(a.symbol || "").toLowerCase() === low) || {}).symbol;
    if (sym) return { text, low, kind: "asset", sym: String(sym).toUpperCase() === "GOLD" ? "Gold" : String(sym).toUpperCase() === "OIL" ? "Oil" : String(sym).toUpperCase() };
    const tp = topicNames.find((x) => x.toLowerCase() === low);
    if (tp) return { text, low, kind: "topic", sym: tp };
    const named = assets.find((a) => String(a.name || "").toLowerCase() === low);
    if (named) return { text, low, kind: "asset", sym: String(named.symbol || "").toUpperCase() };
    if (low.length >= 2 && [...outletNames.keys()].some((o) => o.toLowerCase().includes(low))) return { text, low, kind: "outlet" };
    if (low.length >= 3) { const a = assets.find((x) => String(x.name || "").toLowerCase().startsWith(low)); if (a) return { text, low, kind: "asset", sym: String(a.symbol || "").toUpperCase() }; }
    return { text, low, kind: "words", up };
  };
  const toks = qs.map(classify);
  const qOn = toks.length > 0;
  const hit = (s, t) => t.kind === "asset" ? s.tags.some((g) => g.sym === t.sym) : t.kind === "topic" ? s.tags.some((g) => g.kind === "topic" && g.sym === t.sym)
    : t.kind === "outlet" ? (s.sources || []).some((o) => String(o.source || "").toLowerCase().includes(t.low))
    : [s.title, ...(s.sources || []).map((o) => o.title)].join(" ").toLowerCase().includes(t.low);
  // the same kind means either one, different kinds mean both
  const qm = (s) => !qOn || ["asset", "topic", "outlet", "words"].every((k) => { const l = toks.filter((t) => t.kind === k); return !l.length || l.some((t) => hit(s, t)); });
  // stories two or more outlets carry, and any naming your own assets (a single outlet's report is mostly noise)
  const shown = view.filter((s) => s.t <= at && s.t <= viewAt && viewAt - s.t <= SPAN + 20 * MIN
    && ((s.outlets || 1) >= 2 || s.id === sel || s.tags.some((g) => mySyms.has(g.sym)))
    && (filter === "all" || s.rail === filter) && (!onlySyms || s.tags.some((g) => onlySyms.has(g.sym))));

  const pos = (s) => {
    const n = Math.min(s.outlets || 1, 12), r = (phone ? 4 : 5.5) + n * (phone ? 1.7 : 2.5);   // bigger: more outlets carry it
    return { x: X(s.t), y: RAIL_Y[s.rail || "stocks"] + (hash(s.id) - 0.5) * (phone ? 60 : 100), r };
  };
  const sStory = sel != null ? shown.find((s) => s.id === sel) : null;
  const linkOf = (s) => {           // the stories a story or an asset is linked to
    if (focus) {                     // an asset's network: its stories, and the other stories in their threads
      const own = shown.filter((x) => x.tags.some((g) => g.sym === focus)), threads = new Set(own.map((x) => x.thread).filter(Boolean));
      return shown.filter((x) => own.includes(x) || (x.thread && threads.has(x.thread)));
    }
    if (!s) return [];
    const syms = new Set(s.tags.map((g) => g.sym));
    return shown.filter((x) => x.id !== s.id && ((s.thread && x.thread === s.thread) || x.tags.some((g) => syms.has(g.sym))
      || (s.topics || []).some((tp) => (x.topics || []).includes(tp))));
  };
  const linked = new Set(linkOf(sStory).map((x) => x.id));
  const lit = (s) => qm(s) && ((!sStory && !focus) || s.id === sel || linked.has(s.id));
  const ghost = (s) => qOn && !qm(s);              // outside the search: a faint ghost, so you still see how busy the rest is

  // 🌊 a ripple from a point; the linked stories flash as it reaches them (the rings run at 900 px a second)
  function ripple(s, size = 1) {
    const p = pos(s); const id = ++ringId.current; size *= ringK === "bold" ? 1.35 : ringK === "subtle" ? 0.75 : 1;
    setRings((r) => [...r.slice(-8), { id, x: p.x, y: p.y, size }]);
    setTimeout(() => setRings((r) => r.filter((g) => g.id !== id)), 3400);
  }
  // the landed stories ripple one after another, from where they sit in the pond
  useEffect(() => {
    if (!landed.current.length || mode !== "live") return undefined;
    const ids = landed.current.splice(0), timers = [];
    ids.map((id) => shown.find((x) => x.id === id)).filter(Boolean).forEach((x, i) => timers.push(setTimeout(() => {
      ripple(x, 0.8); const o = pos(x), delays = { [x.id]: 0 };
      linkOf(x).forEach((y) => { const p = pos(y); delays[y.id] = Math.hypot(p.x - o.x, p.y - o.y) / 0.9; });
      setFlash({ at: Date.now(), delays });
    }, 300 + i * 900)));
    return () => timers.forEach(clearTimeout);
  }, [list]);
  const pickStory = (s, keep) => {       // keep: picked from the list under the pond, so the asset stays chosen
    if (justDragged.current) return;
    if (sel === s.id && !focus && !keep) { setSel(null); return; }
    if (ghost(s)) keepQ([]);             // a story outside the search was picked: the search gives way, so it can be seen
    if (!keep) setFocus(null);
    setSel(s.id); ripple(s);
    if (phone && keep) bringStory.current = "list";   // 📱 from the list only: a dot or an asset never moves the page (Angus, 5 Dec 2026)
    const o = pos(s), delays = {};
    linkOf(s).forEach((x) => { const p = pos(x); delays[x.id] = Math.hypot(p.x - o.x, p.y - o.y) / 0.9; });
    setFlash({ at: Date.now(), delays });
  };
  // 🔔 Opened from a news alert: #ripples/<search>/<story id>, or /~<headline> for an alert that names its story only in
  // its words (alerts sent before 4 Dec 2026). The story is picked once it's in view, even a single outlet's report the
  // pond would otherwise leave out; when it's older than the screen shows, the view moves back to it first.
  // "<story>!<SYM>": the story to pick and the asset to select (an alert about an asset; either part may be empty)
  const [storyPart, symPart] = String(story || "").split("!");
  const want = useRef(storyPart || null);
  const wantSym = useRef(symPart ? symPart.toUpperCase() : null);
  const wantTried = useRef(false);
  useEffect(() => {
    if (!want.current || !list) return;
    const w = want.current;
    const head = w.startsWith("~") ? w.slice(1).replace(/…$/, "").trim().toLowerCase() : null;
    const s = head ? view.find((x) => String(x.title || "").toLowerCase().startsWith(head)) : view.find((x) => String(x.id) === w);
    const goTo = (t) => setPan(Math.max(0, Math.min(maxPan, at - t - SPAN / 3)));
    if (!s) {
      if (wantTried.current) return;
      wantTried.current = true;
      const q = supabase.from("news_stories").select("id,published_at");
      (head ? q.ilike("title", head.replace(/[%_\\]/g, "") + "%").order("first_seen", { ascending: false }) : q.eq("id", w)).limit(1)
        .then(({ data }) => {
          const r = data && data[0], t = r && Date.parse(r.published_at);
          if (!t) { want.current = null; return; }
          want.current = String(r.id); goTo(t);
        }, () => { want.current = null; });
      return;
    }
    if (s.t > viewAt || viewAt - s.t > SPAN) { goTo(s.t); return; }
    want.current = null;
    if (filter !== "all" && s.rail !== filter) setFilter("all");
    if (only.held || only.watch) setOnly({ held: false, watch: false });
    const sym = wantSym.current; wantSym.current = null;
    if (sym && s.tags.some((g) => g.sym.toUpperCase() === sym)) { setFocus(s.tags.find((g) => g.sym.toUpperCase() === sym).sym); pickStory(s, true); }
    else pickStory(s, !!focus);
  });
  // an alert about an asset with no story to pick: the asset is selected, with its ripple, once the news is in
  useEffect(() => {
    if (!wantSym.current || want.current || !list) return;
    const sym = Object.keys(by).find((k) => k.toUpperCase() === wantSym.current) || view.find((x) => x.tags.some((g) => g.sym.toUpperCase() === wantSym.current))?.tags.find((g) => g.sym.toUpperCase() === wantSym.current)?.sym;
    if (!sym) return;
    wantSym.current = null;
    pickAsset(sym, chipOf[sym] ? { x: chipOf[sym].x + chipOf[sym].w / 2, y: chipOf[sym].y } : null);
  });
  // 📱 on a phone the story's details sit under the pond: bring them into view. From the pond, only far enough to show
  // its headline and summary, so the ripple can still be seen; from the list, all the way to the top.
  const bringStory = useRef(null);
  useEffect(() => {
    const how = bringStory.current; bringStory.current = null;
    const el = how && cols.current && cols.current.querySelector(".rpright");
    if (!el) return;
    const top = el.getBoundingClientRect().top, want = how === "list" ? 70 : window.innerHeight * 0.5;
    if (how === "list" || top > want) window.scrollBy({ top: top - want, behavior: "smooth" });
  }, [sel, focus]);
  const pickAsset = (sym, from) => {
    if (justDragged.current) return;
    if (focus === sym) { setFocus(null); return; }
    if (qOn && !you(sym).some(qm)) keepQ([]);   // an asset outside the search was picked: the search gives way
    if (!you(sym).length) {                     // none of its stories on screen: move the view back to its latest one
      const last = view.filter((x) => x.tags.some((g) => g.sym === sym)).sort((a, b) => b.t - a.t)[0];
      if (last) setPan(Math.max(0, Math.min(maxPan, at - last.t - SPAN / 3)));
    }
    setSel(null); setFocus(sym);
    // no chip to start from: the ripple starts at the asset's place in your list, else at its latest story
    const own = shown.filter((x) => x.tags.some((g) => g.sym === sym)).sort((a, b) => b.t - a.t);
    if (!from) from = !phone && youY[sym] != null && youY[sym] > 8 && youY[sym] < H - 8 ? { x: 160, y: youY[sym] } : own[0] ? pos(own[0]) : null;
    if (from) {
      const id = ++ringId.current; setRings((r) => [...r.slice(-8), { id, x: from.x, y: from.y, size: 1 }]);
      setTimeout(() => setRings((r) => r.filter((g) => g.id !== id)), 3400);
      const delays = {}; own.slice(0, 40).forEach((x) => { const p = pos(x); delays[x.id] = Math.hypot(p.x - from.x, p.y - from.y) / 0.9; });
      setFlash({ at: Date.now(), delays });
    }
  };

  // the asset rows: an asset shows while a story in view names it, under its latest story
  const by = {};
  shown.forEach((s) => s.tags.forEach((g) => { (by[g.sym] = by[g.sym] || { kind: g.kind, key: g.key, list: [] }).list.push(s); }));
  const kinds = KINDS.filter(([k]) => Object.values(by).some((b) => b.kind === k)).slice(0, 4);
  const rowY = {}; kinds.forEach(([k], i) => { rowY[k] = ROW0 + i * ROWH; });
  const chips = [];
  kinds.forEach(([k]) => {
    // each asset at the middle of its stories in time, then nudged apart so none overlap
    const row = Object.entries(by).filter(([, b]) => b.kind === k).map(([sym, b]) => {
      const ts = b.list.map((s) => s.t).sort((p, q) => p - q), w = 40 + sym.length * 8 + (b.list.length > 1 ? 22 : 0);
      return { sym, b, w, x: X(ts[Math.floor(ts.length / 2)]) - w / 2 };
    }).sort((p, q) => q.x - p.x);
    // a full row leaves out its least-mentioned assets, never the one picked or your own (it used to drop whichever were
    // pushed off the left edge, so a picked asset could have no chip to ripple from; 4 Dec 2026)
    const keepScore = (c) => (c.sym === focus ? 1e6 : 0) + (mySyms.has(c.sym) ? 1e4 : 0) + c.b.list.length;
    const ideal = new Map(row.map((c) => [c.sym, Math.max(LEFT, c.x)]));   // a chip early in the window starts at the left edge, not off it
    for (let guard = 0; guard < 60; guard++) {
      let edge = width - RIGHT - 6;
      row.forEach((c) => { c.x = Math.min(ideal.get(c.sym), edge - c.w); edge = c.x - 6; });
      if (!row.length || row[row.length - 1].x >= LEFT) break;
      const drop = row.reduce((a, c) => (keepScore(c) < keepScore(a) ? c : a));
      row.splice(row.indexOf(drop), 1);
    }
    row.forEach((c) => {
      if (c.x < LEFT) return;
      const moods = c.b.list.map((s) => s.sentiment).filter((v) => v != null);
      chips.push({ ...c, y: rowY[k], mood: moods.length ? moods.reduce((a, b2) => a + b2, 0) / moods.length : null });
    });
  });
  const chipOf = Object.fromEntries(chips.map((c) => [c.sym, c]));
  const tethers = [];
  const LIT = 30;                       // the most lines lit for one asset
  chips.forEach((c) => [...c.b.list].sort((x, y) => y.t - x.t).forEach((s, i) => {
    if (ghost(s)) return;
    const p = pos(s), bright = focus === c.sym || (sStory && sStory.id === s.id);
    if (!bright && i >= 8) return;       // the faint web: an asset's eight latest stories, so BTC isn't a hundred lines
    if (bright && i >= LIT) return;      // lit: its latest LIT (BTC's 232 lines, redrawn every second, flickered)
    // every asset's lines show faintly all the time; the picked asset's or story's light up
    const cx = c.x + c.w / 2, cy = c.y - 14;
    tethers.push({ k: c.sym + s.id, d: `M ${cx} ${cy} C ${cx} ${cy - 50}, ${p.x} ${p.y + 60}, ${p.x} ${p.y + p.r}`, bright });
  }));
  tethers.sort((a, b) => Number(!!a.bright) - Number(!!b.bright));   // the lit ones on top
  // dashed arcs joining the stories about one event (the AI's thread), oldest to newest
  const arcs = [], byThread = {};
  shown.forEach((s) => { if (s.thread) (byThread[s.thread] = byThread[s.thread] || []).push(s); });
  Object.entries(byThread).forEach(([th, l]) => l.sort((a, b) => a.t - b.t).forEach((s, i) => {
    if (!i) return;
    if (ghost(s) || ghost(l[i - 1])) return;
    const a = pos(l[i - 1]), b = pos(s), on = sStory && sStory.thread === th;
    arcs.push({ k: th + s.id, on, d: `M ${a.x} ${a.y} Q ${(a.x + b.x) / 2} ${Math.min(a.y, b.y) - Math.min(80, 30 + Math.abs(b.x - a.x) * 0.2)} ${b.x} ${b.y}` });
  }));
  // 🏷️ Headlines over the pond: the picked story first, then (wide screens) the latest of its thread, then the most
  // widely carried. A label that would overlap one already placed is left out, so they never pile up (4 Dec 2026: more
  // feeds made more big stories, and the labels covered each other).
  const labelAt = new Map();
  {
    const want = [];
    if (sStory) want.push(sStory);
    if (sStory && sStory.thread && !phone) want.push(...shown.filter((x) => x.thread === sStory.thread && x.id !== sStory.id).sort((a, b) => b.t - a.t).slice(0, 2));
    want.push(...[...shown].filter((x) => (x.outlets || 1) >= 4).sort((a, b) => (b.outlets || 1) - (a.outlets || 1)));
    // kept clear: the corner with the time and "Back to now", and the hour marks and chip rows along the bottom
    const boxes = [{ l: width - RIGHT - 200, r: width, t: 0, b: 70 }, { l: 0, r: width, t: ROW0 - 96, b: H + 400 }], most = (phone ? 3 : 6) + (sStory ? 1 : 0);
    const hits = (b) => boxes.some((o) => b.l < o.r && b.r > o.l && b.t < o.b && b.b > o.t);
    for (const x of want) {
      if (labelAt.size >= most || labelAt.has(x.id) || ghost(x)) continue;
      const p = pos(x), left = Math.max(LEFT, Math.min(width - (phone ? 190 : 230), p.x - 110));
      const h = 14 + Math.min(3, Math.ceil(String(x.title || "").length / 32)) * 16, w = phone ? 186 : 226;
      const boxFor = (up) => { const top = up ? p.y - p.r - 12 - h : p.y + p.r + 12; return { l: left - 6, r: left + w, t: top - 6, b: top + h + 6 }; };
      let up = x.id % 2 === 0 && p.y - p.r > 90, b = boxFor(up);
      if (hits(b)) { up = !up && p.y - p.r > 90 ? true : false; b = boxFor(up); }   // the other side of its dot
      if (hits(b) && x !== sStory) continue;           // still in the way: left out (the picked story's label always shows)
      boxes.push(b); labelAt.set(x.id, up);
    }
  }
  const labelled = labelAt;
  // a picked story's outlets, fanned out around it away from its label, each opening that outlet's article. 6 Dec 2026:
  // the side comes from where the label was actually placed (a label moved to the other side to dodge another one
  // used to land on top of its outlets, making it unreadable).
  const sats = [];
  if (sStory && !focus) {
    const s0 = sStory, { x, y, r } = pos(s0), up = labelAt.has(s0.id) ? labelAt.get(s0.id) : s0.id % 2 === 0 && y - r > 90, src = (s0.sources || []).slice(0, 10), n = src.length;
    src.forEach((o, i) => {
      const a = (up ? 20 : -160) + (i + 0.5) * (140 / n), rad = a * Math.PI / 180, d = r + (n > 6 ? 34 + (i % 2) * 22 : 44);
      const name = String(o.source || "?");
      sats.push({ k: i, i, ox: x, oy: y, x: x + Math.cos(rad) * d, y: y + Math.sin(rad) * d, source: name, title: o.title || "", link: o.link,
        ab: name.replace(/[^A-Za-z0-9 ]/g, "").split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase(),
        c: outletColour(name) });
    });
  }

  const ticks = [];
  for (let h = Math.ceil((viewAt - SPAN) / HOUR) * HOUR; h <= viewAt; h += HOUR) ticks.push(h);
  const tagged = view.some((s) => s.sentiment != null);

  // For you: your positions (and watchlist) in the news now
  const heldIn = mine.held.filter((h) => by[symOfKey[h.key] || h.sym]);
  const watchIn = mine.watch.filter((k) => by[symOfKey[k]] && !mine.held.some((h) => h.key === k));
  const you = (sym) => by[sym] ? by[sym].list : [];
  // the You column: every position and watchlist item, the ones in the news first. Fixed (the default) sorts once and
  // then only the counts change; "follow the news" sorts again as the window moves.
  const sym0 = (h) => symOfKey[h.key] || h.sym, symW = (k) => symOfKey[k] || k.split("|")[1];
  const watchOnly = mine.watch.filter((k) => !mine.held.some((h) => h.key === k));
  const rank = (held, watch) => ({
    held: [...held].sort((a, b) => (you(sym0(b)).length > 0) - (you(sym0(a)).length > 0) || (youLive ? you(sym0(b)).length - you(sym0(a)).length : 0) || (Number(b.value) || 0) - (Number(a.value) || 0)).map((h) => h.key),
    watch: [...watch].sort((a, b) => (you(symW(b)).length > 0) - (you(symW(a)).length > 0) || (youLive ? you(symW(b)).length - you(symW(a)).length : 0)),
  });
  if (!youLive && !youOrder.current && list && assets.length && (mine.held.length || mine.watch.length)) youOrder.current = rank(mine.held, watchOnly);
  const order = youLive || !youOrder.current ? rank(mine.held, watchOnly) : youOrder.current;
  const quietOff = !!opt.ripples_hide_quiet;          // Settings → Ripples: leave out the ones with no news in view
  const youHeld0 = order.held.map((k) => mine.held.find((h) => h.key === k)).filter(Boolean).concat(mine.held.filter((h) => !order.held.includes(h.key)));
  const youHeld = quietOff ? youHeld0.filter((h) => you(sym0(h)).length > 0) : youHeld0;
  const youWatch0 = order.watch.filter((k) => watchOnly.includes(k)).concat(watchOnly.filter((k) => !order.watch.includes(k)));
  const youWatch = quietOff ? youWatch0.filter((k) => you(symW(k)).length > 0) : youWatch0;
  const moodOf = (l) => { const m = l.map((x) => x.sentiment).filter((v) => v != null); return m.length ? m.reduce((a, c) => a + c, 0) / m.length : null; };
  // the biggest share of your open money tied to one topic in the news
  const heldTotal = mine.held.reduce((t, h) => t + (Number(h.value) || 0), 0);
  let exposure = null;
  Object.entries(by).filter(([, b]) => b.kind === "topic").forEach(([tp, b]) => {
    const names = new Set(b.list.flatMap((x) => x.tags.map((g) => g.sym)));
    const held = mine.held.filter((h) => names.has(symOfKey[h.key] || h.sym)), v = held.reduce((t, h) => t + (Number(h.value) || 0), 0);
    if (v > 0 && heldTotal > 0 && (!exposure || v > exposure.v)) exposure = { tp, v, held: held.map((h) => symOfKey[h.key] || h.sym) };
  });
  // gold lines from the You column: a picked asset to its stories and its chip; a picked story to your assets it names
  const youLinks = [];
  // a line to a story near (or behind) the You column fades out, so lines don't tangle over the list
  const fadeAt = (x) => Math.max(0, Math.min(1, (x - (LEFT + 10)) / 110));
  const youLine = (y0, ex, ey) => `M 160 ${y0} C ${160 + (ex - 160) * 0.45} ${y0}, ${ex - (ex - 160) * 0.35} ${ey}, ${ex} ${ey}`;
  const seenY = (y) => y != null && y > 8 && y < H - 8;      // an item scrolled out of the column draws no line
  if (!phone && focus && seenY(youY[focus])) {
    shown.filter((x) => x.tags.some((g) => g.sym === focus)).sort((a, b) => b.t - a.t).slice(0, LIT)
      .forEach((x) => { const p = pos(x), o = fadeAt(p.x); if (o > 0) youLinks.push({ k: "s" + x.id, o, d: youLine(youY[focus], p.x, p.y) }); });
    if (chipOf[focus] && fadeAt(chipOf[focus].x) > 0) youLinks.push({ k: "c", o: fadeAt(chipOf[focus].x), d: youLine(youY[focus], chipOf[focus].x, chipOf[focus].y) });
  } else if (!phone && sStory && !ghost(sStory)) {
    const p = pos(sStory);
    if (fadeAt(p.x) > 0) sStory.tags.forEach((g) => { if (seenY(youY[g.sym])) youLinks.push({ k: g.sym, o: fadeAt(p.x), d: youLine(youY[g.sym], p.x, p.y) }); });
  }

  // For you, in numbers: the tone of the news on each of your assets in view, and whether it is turning (the later half
  // of the window against the earlier half); described from the news, never advice
  const half = viewAt - SPAN / 2;
  const toneOf = (sym, grp, value) => {
    const l = you(sym), a = moodOf(l.filter((x) => x.t < half)), b = moodOf(l.filter((x) => x.t >= half));
    return { sym, grp, value, n: l.length, mood: moodOf(l), trend: a != null && b != null ? b - a : null };
  };
  const toneRows = [...heldIn.map((h) => toneOf(symOfKey[h.key] || h.sym, "held", Number(h.value) || 0)), ...watchIn.map((k) => toneOf(symOfKey[k], "watch", null))]
    .filter((x) => x.n > 0).sort((p, q) => (p.grp === q.grp ? q.n - p.n : p.grp === "held" ? -1 : 1));
  const insights = [];
  if (toneRows.length) {
    const most = [...toneRows].sort((p, q) => q.n - p.n)[0];
    insights.push({ k: "most", label: T("Most covered"), sym: most.sym, mood: most.mood, note: stories(most.n) });
    const rated = toneRows.filter((x) => x.mood != null && x.n >= 2);
    const low = [...rated].sort((p, q) => p.mood - q.mood)[0], high = [...rated].sort((p, q) => q.mood - p.mood)[0];
    if (low && low.mood < -0.15) insights.push({ k: "low", label: T("Most downbeat"), sym: low.sym, mood: low.mood, note: stories(low.n) + " · " + moodWord(low.mood) });
    if (high && high.mood > 0.15) insights.push({ k: "high", label: T("Most upbeat"), sym: high.sym, mood: high.mood, note: stories(high.n) + " · " + moodWord(high.mood) });
    const turn = [...toneRows].filter((x) => x.trend != null && Math.abs(x.trend) > 0.25).sort((p, q) => Math.abs(q.trend) - Math.abs(p.trend))[0];
    if (turn) insights.push({ k: "turn", label: T("Changing fastest"), sym: turn.sym, mood: turn.mood, note: turn.trend > 0 ? T("Turning upbeat") : T("Turning downbeat") });
  }
  const fx = (s) => flash && flash.delays[s.id] != null ? { animationDelay: `${Math.round(flash.delays[s.id])}ms` } : null;
  const fkey = flash ? flash.at : 0;
  const focusStories = focus && by[focus] ? [...by[focus].list].filter(qm).sort((a, b) => b.t - a.t) : [];
  // the story read on the right under the pond: the one picked, else the asset's latest
  const shownStory = (sStory && qm(sStory) ? sStory : null) || focusStories[0] || null;
  // the search suggests only what is in view now, so whatever it offers matches something
  const inView = (() => {
    const outlets = new Map(), topics = new Set(), syms = new Set();
    shown.forEach((x) => { (x.sources || []).forEach((o) => { if (o.source) outlets.set(String(o.source), (outlets.get(String(o.source)) || 0) + 1); });
      x.tags.forEach((g) => (g.kind === "topic" ? topics : syms).add(g.sym)); });
    return { outlets, topics: [...topics], syms: [...syms] };
  })();

  return (
    <div className="page rpp">
      {!screen && <h1 className="ptitle"><Tile n="radio" size={22} /> {T("Ripples")}</h1>}
      {!screen && <p className="sub">{T("Every story we read, as it lands. Tap a story or an asset to send out a ripple and see what it touches.")}</p>}
      <div className="rpbar">
        <div className="chips" role="group" aria-label={T("Show")}>
          {[["all", T("All")], ...RAILS.map(([k, l]) => [k, l()])].map(([k, l]) => (
            <button key={k} type="button" className={filter === k ? "on" : ""} aria-pressed={filter === k} onClick={() => setFilter(k)}>{l}</button>))}
          <span className="rpsep" aria-hidden="true" />
          {[["held", "briefcase", T("Positions")], ["watch", "eye", T("Watchlist")]].map(([k, ic, l]) => (
            <button key={k} type="button" className={"rpmine" + (only[k] ? " on" : "")} aria-pressed={only[k]} onClick={() => setOnly((o) => ({ ...o, [k]: !o[k] }))}>
              <Icon n={only[k] ? "check" : ic} size={14} /> {l}</button>))}
        </div>
        <RipSearch toks={toks} onChange={keepQ} alerted={alerted} onAlert={alertSearch} view={view} tagSyms={inView.syms} topics={inView.topics} outlets={inView.outlets} assets={assets.filter((a) => inView.syms.includes(String(a.symbol || "").toUpperCase()))} hit={hit} classify={classify} shownCount={(t) => shown.filter((s) => hit(s, t)).length} />
        <div className="rpctl">
          {!screen && !phone && <button type="button" className="ghost icon bordered" onClick={() => popOut("ripples", qs.join(","))} title={T("Open in its own window, for another screen")} aria-label={T("Open in its own window, for another screen")}><Icon n="external-link" size={16} /></button>}
          <button type="button" className={"ghost bordered" + (heat ? " on" : "")} aria-pressed={heat} onClick={() => setHeat(!heat)} title={T("Heat")}><Icon n="flame" size={16} /> {T("Heat")}</button>
          <div className="seg" role="group" aria-label={T("Live or replay")}>
            <button type="button" className={mode === "live" ? "on" : ""} onClick={() => { setMode("live"); setNow(Date.now()); }}><span className="rplive" /> {T("Live")}</button>
            <button type="button" className={mode === "replay" ? "on" : ""} onClick={() => { setMode("replay"); setPlaying(true); }}><Icon n="rotate-ccw" size={15} /> {T("Replay")}</button>
          </div>
        </div>
      </div>
      {mode === "replay" && (
        <div className="rpreplay">
          <select value={day} onChange={(e) => setDay(Number(e.target.value))} aria-label={T("Day")}>
            {Array.from({ length: 7 }, (_, i) => <option key={i} value={i}>{i === 0 ? T("Today") : i === 1 ? T("Yesterday") : dayOf(Date.now() - i * 24 * HOUR)}</option>)}
          </select>
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label={T("Speed")}>
            {SPEEDS.map((v) => <option key={v} value={v}>{T("{n} min of news a second", { n: v })}</option>)}
          </select>
          <button type="button" className="ghost bordered" onClick={() => setPlaying(!playing)} aria-label={playing ? T("Pause") : T("Play")} title={playing ? T("Pause") : T("Play")}><Icon n={playing ? "pause" : "play"} size={16} /></button>
          <input type="range" className="rpscrub" aria-label={T("Move through the day")} min={Math.round((Date.now() - day * 24 * HOUR) / MIN) - 0} max={Math.round(Date.now() / MIN)}
            value={Math.round(head / MIN)} onChange={(e) => setHead(Number(e.target.value) * MIN)} />
          <b className="rpclock">{dayOf(head)} · {timeOf(head)}</b>
        </div>
      )}

      <div className="rpdesk">
        <div className={"rpstage rs-" + ringK + (dragging ? " dragging" : "")} ref={box} style={{ height: H }}
          onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
          {err && <div className="rpempty"><Failed what={list ? T("The newest stories couldn't be read, so these may be out of date.") : T("The news couldn't be read.")} why={err} again={() => setRound((n) => n + 1)} /></div>}
          {!err && !list && <p className="rpempty">{T("Loading the news…")}</p>}
          {!err && list && !shown.length && <p className="rpempty">{T("No news in this window yet.")}</p>}
          {RAILS.map(([k, l]) => (
            <React.Fragment key={k}>
              <div className="rprail" style={{ top: RAIL_Y[k], opacity: filter === "all" || filter === k ? 1 : 0.3 }} />
              <span className="rpraillbl" style={{ top: RAIL_Y[k] - 20 }}>{l()}</span>
            </React.Fragment>
          ))}
          {kinds.map(([k, l]) => (
            <React.Fragment key={k}>
              <div className="rprow" style={{ top: rowY[k] - 19 }} />
              <span className="rpraillbl" style={{ top: rowY[k] - 7 }}>{l()}</span>
            </React.Fragment>
          ))}
          {ticks.map((h) => <div key={h} className="rptick" style={{ left: X(h), height: ROW0 - 80 }}><span>{timeOf(h)}</span></div>)}
          {heat && shown.filter((s) => !ghost(s)).map((s) => { const n = Math.min(s.outlets || 1, 12), p = pos(s), size = ((phone ? 90 : 130) + n * (phone ? 18 : 28)) * hazeK, c = tone(s.sentiment);
            return <div key={"h" + s.id} className="rpheat" style={{ left: p.x - size / 2, top: p.y - size / 2, width: size, height: size, background: `radial-gradient(circle, ${rgb(c, 0.07 + n * 0.032)} 0%, ${rgb(c, 0)} 70%)` }} />; })}
          <svg className="rpsvg" width={width} height={H} aria-hidden="true">
            {arcs.map((a) => <path key={a.k} d={a.d} fill="none" stroke={a.on ? "#e7bc54" : light ? "rgba(50,70,100,.3)" : "rgba(140,165,200,.28)"} strokeWidth={a.on ? 2 : 1.2} strokeDasharray="6 6" className={a.on ? "rpflow" : ""} />)}
            {sats.map((o) => <line key={"sp" + o.k} x1={o.ox} y1={o.oy} x2={o.x} y2={o.y} stroke="rgba(231,188,84,.55)" strokeWidth="1.2" className="rpspoke" />)}
            {tethers.map((t) => <path key={t.k} d={t.d} fill="none" stroke={t.bright ? (light ? "rgba(176,128,16,.8)" : "rgba(231,188,84,.75)") : light ? "rgba(50,70,100,.12)" : "rgba(140,165,200,.09)"} strokeWidth={t.bright ? 1.6 : 1} />)}
          </svg>
          {shown.map((s) => {
            const p = pos(s), c = tone(s.sentiment), k = Math.min(s.outlets || 1, 12) / 12, on = s.id === sel;
            return (
              <button key={`${s.id}-${fx(s) ? fkey : 0}`} type="button" className={"rpnode" + (fx(s) ? " rpflash" : "")} onClick={() => pickStory(s)}
                aria-label={`${s.title} · ${outlets(s.outlets || 1)}`} title={s.title}
                style={{ left: p.x - p.r, top: p.y - p.r, width: 2 * p.r, height: 2 * p.r, opacity: ghost(s) ? 0.07 : lit(s) ? 1 : 0.28,
                  borderColor: on ? "#e7bc54" : rgb(c, 0.95), background: `radial-gradient(circle at 35% 30%, ${rgb(c, 0.55 + k * 0.45)}, ${rgb(c, 0.15 + k * 0.3)})`,
                  boxShadow: `0 0 ${6 + k * 26}px ${rgb(c, 0.2 + k * 0.5)}` + (on ? ", 0 0 0 6px rgba(231,188,84,.2)" : ""), borderStyle: s.guessed ? "dashed" : "solid", zIndex: on ? 30 : 10, ...fx(s) }}>
                {(s.outlets || 1) >= 5 && !phone ? s.outlets : ""}
              </button>
            );
          })}
          {shown.filter((s) => labelled.has(s.id) && !ghost(s)).map((s) => {
            // above the bubble the label hangs from its bottom edge, so a longer title grows upwards, away from the bubble
            const p = pos(s), up = labelled.get(s.id), on = s.id === sel, left = Math.max(LEFT, Math.min(width - (phone ? 190 : 230), p.x - 110));
            const at = up ? { bottom: H - (p.y - p.r - 12) } : { top: p.y + p.r + 12 };
            return (
              <React.Fragment key={"l" + s.id}>
                <div className={"rpstem" + (on ? " on" : "")} style={{ left: p.x, top: up ? p.y - p.r - 12 : p.y + p.r, height: 12, opacity: lit(s) ? 1 : 0.3 }} />
                <button type="button" className={"rplabel" + (on ? " on" : "")} onClick={() => pickStory(s)}
                  style={{ left, ...at, opacity: lit(s) ? 1 : 0.3 }}><span>{s.title}</span></button>
              </React.Fragment>
            );
          })}
          {chips.map((c) => (
            <button key={c.sym} type="button" className={"rpchip" + (c.b.kind === "topic" ? " topic" : "")} onClick={() => pickAsset(c.sym, { x: c.x + c.w / 2, y: c.y })}
              aria-label={`${c.sym} · ${stories(c.b.list.length)}`}
              style={{ left: c.x, top: c.y - 15, minWidth: c.w, borderColor: focus === c.sym ? "#e7bc54" : rgb(tone(c.mood), 0.9),
                background: rgb(tone(c.mood), 0.2 + Math.min(c.b.list.length, 6) * 0.08),
                boxShadow: heat ? `0 0 ${6 + c.b.list.length * 5}px ${rgb(tone(c.mood), 0.25 + c.b.list.length * 0.06)}` : "none",
                opacity: qOn && !c.b.list.some(qm) ? 0.12 : focus && focus !== c.sym && !(sStory && sStory.tags.some((g) => g.sym === c.sym)) ? 0.4 : 1 }}>
              {c.sym}{c.b.list.length > 1 && <span>×{c.b.list.length}</span>}
            </button>
          ))}
          {sats.map((o) => (
            <a key={o.k} className="rpsat" href={o.link} target="_blank" rel="noopener noreferrer" title={`${o.source}: ${o.title}`}
              aria-label={`${o.source}: ${o.title}`} style={{ left: o.x - 15, top: o.y - 15, background: o.c, animationDelay: o.i * 0.05 + "s" }}
              onClick={(e) => { if (justDragged.current) e.preventDefault(); }}>{o.ab}</a>
          ))}
          {rings.map((g) => (
            <span key={g.id} className="rpripple" style={{ left: g.x, top: g.y, "--rp": g.size }}><b /><i /><i /><i /><i /><i /></span>
          ))}
          {youLinks.length > 0 && <svg className="rpsvg rpyoulinks" width={width} height={H} aria-hidden="true">
            {youLinks.map((l) => <path key={l.k} d={l.d} fill="none" stroke={light ? "rgba(176,128,16,.8)" : "rgba(231,188,84,.7)"} strokeWidth="1.6" opacity={l.o} />)}</svg>}
          {!phone && (
            <div className="rpyou" aria-label={T("Your positions and watchlist")} onScroll={() => setYouY({})}>
              {youHeld.length > 0 && <span className="rpyouh">{T("Your positions")}</span>}
              {youHeld.map((h) => { const sym = symOfKey[h.key] || h.sym, n = you(sym).length;
                return <YouItem key={h.key} sym={sym} faint={qOn && !you(sym).some(qm)} on={focus === sym} n={n} mood={moodOf(you(sym))} right={usd(h.value)} up={h.pnl >= 0}
                  onPick={() => pickAsset(sym, chipOf[sym] ? { x: chipOf[sym].x + chipOf[sym].w / 2, y: chipOf[sym].y } : null)} />; })}
              {youWatch.length > 0 && <span className="rpyouh">{T("Your watchlist")}</span>}
              {youWatch.map((k) => { const sym = symOfKey[k] || k.split("|")[1], n = you(sym).length;
                return <YouItem key={k} sym={sym} faint={qOn && !you(sym).some(qm)} on={focus === sym} n={n} mood={moodOf(you(sym))} onPick={() => pickAsset(sym, chipOf[sym] ? { x: chipOf[sym].x + chipOf[sym].w / 2, y: chipOf[sym].y } : null)} />; })}
            </div>
          )}
          <div className="rpnow" style={{ right: RIGHT }} /><span className="rpnowlbl" style={{ right: RIGHT + 6 }}>{pan > MIN ? `${pan > 20 * HOUR ? dayOf(viewAt) + " · " : ""}${timeOf(viewAt)}` : mode === "live" ? T("Now") : timeOf(head)}</span>
          {pan > MIN && <button type="button" className="rpback" style={{ right: RIGHT + 10 }} onClick={() => setPan(0)}>{mode === "live" ? T("Back to now") : T("Back to the playhead")} <Icon n="arrow-right" size={14} /></button>}
        </div>

        <aside className="rppanel" ref={panel} style={{ "--rpl": split + "%" }}>
          {/* For you: its own strip above the articles, folded or open (kept for the account), split by the same divider */}
          <button type="button" className={"rpfyhead" + (fyOpen ? " open" : "")} aria-expanded={fyOpen} onClick={foldFy}>
            <Icon n="chevron-down" size={16} /><span className="rpkicker gold">{T("For you")}</span>
          </button>
          {fyOpen && <div className="rpfy">
            <div className="rpfyl">
              <h2>{mine.held.length ? (heldIn.length || watchIn.length ? (mine.watch.length
                ? T("The news touched {n} of your {m} open positions and {w} of your {x} watchlist assets in the last {h} hours.", { n: heldIn.length, m: mine.held.length, w: watchIn.length, x: watchOnly.length, h: SPAN / HOUR })
                : T("The news touched {n} of your {m} open positions in the last {h} hours.", { n: heldIn.length, m: mine.held.length, h: SPAN / HOUR }))
                : T("None of your open positions is in the news in the last {h} hours.", { h: SPAN / HOUR })) : T("Tap a story or an asset to see what it touches.")}</h2>
              {exposure && <p className="rpsoft">{T("{v} of your {total} open ({pct}%) sits in assets tied to one topic, {topic}: {list}.", { v: usd(exposure.v), total: usd(heldTotal), pct: Math.round(exposure.v / heldTotal * 100), topic: exposure.tp, list: exposure.held.join(", ") })}</p>}
              {insights.length > 0 && <div className="rpins">{insights.map((x) => (
                <button key={x.k} type="button" className={"rpin" + (focus === x.sym ? " on" : "")} onClick={() => pickAsset(x.sym, chipOf[x.sym] ? { x: chipOf[x.sym].x + chipOf[x.sym].w / 2, y: chipOf[x.sym].y } : null)}>
                  <span className="rpkicker">{x.label}</span><b><i style={{ background: rgb(tone(x.mood)) }} />{x.sym}</b><span className="rpsoft">{x.note}</span>
                </button>))}</div>}
            </div>
            <div className="rpfysp" aria-hidden="true" />
            <div className="rpfyr">
              {toneRows.length > 0 && <>
                <div className="rptonehead"><span className="rpkicker">{T("Tone of the news, by asset")}</span>
                  <span className="rptonescale"><span>{T("Downbeat news")}</span><span>{T("Upbeat news")}</span></span></div>
                {[["held", T("Your positions in the news")], ["watch", T("Your watchlist in the news")]].map(([grp, gl]) => toneRows.some((x) => x.grp === grp) && (
                  <React.Fragment key={grp}>
                    <span className="rptonegrp">{gl}</span>
                    {toneRows.filter((x) => x.grp === grp).map((x) => (
                      <button key={grp + x.sym} type="button" className={"rptone" + (focus === x.sym ? " on" : "")} onClick={() => pickAsset(x.sym, chipOf[x.sym] ? { x: chipOf[x.sym].x + chipOf[x.sym].w / 2, y: chipOf[x.sym].y } : null)}
                        title={`${x.sym} · ${stories(x.n)}${x.mood != null ? " · " + moodWord(x.mood) : ""}`}>
                        <b>{x.sym}</b><em>{x.value != null ? usd(x.value) : ""}</em>
                        <span className="rptbar"><i style={x.mood == null ? { left: "calc(50% - 2px)", width: 4, background: "#3a4d68" }
                          : { left: x.mood < 0 ? `${50 + x.mood * 50}%` : "50%", width: `${Math.max(2, Math.abs(x.mood) * 50)}%`, background: rgb(tone(x.mood), 0.35 + Math.min(x.n, 8) * 0.08) }} /></span>
                        <span className="rpn">{x.n}</span>
                        <span className={"rptr " + (x.trend == null ? "" : x.trend > 0.25 ? "good" : x.trend < -0.25 ? "bad" : "")} title={x.trend == null ? "" : x.trend > 0.25 ? T("Turning upbeat") : x.trend < -0.25 ? T("Turning downbeat") : T("Steady")}>
                          {x.trend == null ? "" : <Icon n={x.trend > 0.25 ? "trending-up" : x.trend < -0.25 ? "trending-down" : "minus"} size={15} />}</span>
                      </button>))}
                  </React.Fragment>))}
              </>}
            </div>
          </div>}
          <div className={"rpcols" + (shownStory ? " picked" : "")} ref={cols}>
            {/* the left is always articles: the picked asset's, or every story in view */}
            {/* its heading sits above the box and stays put while the stories scroll under it (Angus, 5 Dec 2026) */}
            <div className="rpleft">
              <div className="rplisthead">{focus ? (<>
                <span className="rpkicker">{T("In the news")}</span>
                <h2>{focus}</h2>
                <p className="rpsoft">{stories(focusStories.length)}{(() => { const m = focusStories.map((s) => s.sentiment).filter((v) => v != null); return m.length ? " · " + moodWord(m.reduce((a, c) => a + c, 0) / m.length) : ""; })()}</p>
                {by[focus] && by[focus].key && <a className="linkish" href={assetHref(by[focus].key, "chart")}>{T("Open {name}", { name: focus })} ›</a>}
                <span className="rpkicker">{T("Its stories")}</span>
              </>) : <span className="rpkicker">{T("The stories in view")} · {stories(shown.filter(qm).length)}</span>}
              </div>
              <div className="rpscrollwrap"><div className="rpscroll" ref={leftList}>{focus
                ? focusStories.map((s) => <StoryRow key={s.id} s={s} on={s.id === (shownStory && shownStory.id)} onPick={() => pickStory(s, true)} />)
                : (() => {   // every story in view (a picked one is always among them, highlighted and scrolled to)
                  const all = [...shown].filter((x) => qm(x) || x.id === sel).sort((x, y) => y.t - x.t);
                  const rows = all.slice(0, 600);                 // a busy window holds 500+; the picked one always among them
                  if (sel && !rows.some((x) => x.id === sel)) { const p = all.find((x) => x.id === sel); if (p) rows.push(p); }
                  return rows.map((x) => <StoryRow key={x.id} s={x} on={x.id === sel} onPick={() => pickStory(x, true)} />);
                })()}
              </div></div>
            </div>
            <div className="rpgrip" role="separator" aria-orientation="vertical" tabIndex={0} aria-valuemin={20} aria-valuemax={70} aria-valuenow={Math.round(split)}
              title={T("Drag to make this panel wider or narrower (double-click to reset)")} aria-label={T("Drag to make this panel wider or narrower (double-click to reset)")}
              onPointerDown={grab} onDoubleClick={() => keepSplit(38)}
              onKeyDown={(e) => { if (e.key === "ArrowLeft") keepSplit(Math.max(20, split - 3)); if (e.key === "ArrowRight") keepSplit(Math.min(70, split + 3)); }} />
            <div className="rpright">{shownStory ? (<>
              <span className="rpkicker">{timeOf(shownStory.t)} · {outlets(shownStory.outlets || 1)}{shownStory.sentiment != null ? " · " + moodWord(shownStory.sentiment) : ""}</span>
              <h2>{shownStory.title}</h2>
              {shownStory.guessed && <p className="rpsoft rpguess">{T("Tone read from the headline's words; the AI hasn't read this story yet.")}</p>}
              {shownStory.summary && <p className="rpsoft">{shownStory.summary}</p>}
              {shownStory.tags.length > 0 && <div className="rptags">{shownStory.tags.map((g) => <button key={g.sym} type="button" onClick={() => pickAsset(g.sym, chipOf[g.sym] ? { x: chipOf[g.sym].x + chipOf[g.sym].w / 2, y: chipOf[g.sym].y } : null)}>{g.sym}</button>)}</div>}
              {!focus && linkOf(shownStory).length > 0 && <><span className="rpkicker">{T("Linked stories")}</span>{[...linkOf(shownStory)].sort((a, b) => b.t - a.t).slice(0, 8).map((x) => <StoryRow key={x.id} s={x} onPick={() => pickStory(x, true)} />)}</>}
              <span className="rpkicker">{T("Who reported it")}</span>
              {(shownStory.sources || []).map((o, i) => (
                <a key={i} className="rpsrc" href={o.link} target="_blank" rel="noopener noreferrer">
                  <span className="rpab" style={{ background: outletColour(o.source) }}>{String(o.source || "?").replace(/[^A-Za-z0-9 ]/g, "").split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase()}</span>
                  <span className="rpsrct"><b>{o.source}</b><span>{o.title}</span></span><span className="rpread">{T("Read")} ›</span>
                </a>
              ))}
            </>) : <p className="rpsoft rphint">{T("Tap a story or an asset to see what it touches.")}</p>}
            </div>
          </div>
          <div className="rplegend">
            <span><i style={{ background: "#19b28e" }} />{T("Upbeat news")}</span><span><i style={{ background: "#e5534b" }} />{T("Downbeat news")}</span>
            <span><i style={{ background: "#8fa3c0" }} />{tagged ? T("Mixed") : T("Not tagged yet")}</span>
            <span className="rpwide">{T("Bigger, brighter dot: more outlets carry it. Lines tie each asset to the stories that name it. Described from the news, never advice.")}</span>
          </div>
        </aside>
      </div>
    </div>
  );
}

function YouItem({ sym, on, n, mood, right, up, onPick, faint }) {
  return (
    <button type="button" className={"rpyi" + (on ? " on" : "") + (n ? " news" : "") + (faint ? " faint" : "")} onClick={onPick} aria-pressed={on} data-sym={sym}>
      <span className="rpyit"><b>{sym}</b>{right && <span className={up ? "good" : "bad"}>{right}</span>}</span>
      <span className="rpyis"><i style={{ background: n ? rgb(tone(mood)) : "#2a3a50" }} />{n ? stories(n) : T("quiet")}</span>
    </button>
  );
}

function StoryRow({ s, on, onPick }) {
  const src = s.sources || [], first = (src[0] && src[0].source) || s.source || "", more = Math.max(0, (s.outlets || src.length || 1) - 1);
  return (
    <button type="button" className={"rprow2 rpart" + (on ? " on" : "")} onClick={onPick} aria-pressed={!!on}>
      <i style={{ background: rgb(tone(s.sentiment)) }} />
      <span className="rpst"><span className="rptt">{s.title}</span>
        <span className="rpmeta"><b>{first}</b>{more > 0 ? ` +${more}` : ""} · {dayOf(s.t)} · {timeOf(s.t)}</span></span>
    </button>
  );
}

// 🔎 The Ripples search box: each comma-separated entry becomes a chip that says what it was taken as (an asset, an
// outlet, a topic or words in headlines), with suggestions and their counts as you type. Esc clears it all.
function RipSearch({ toks, onChange, alerted, onAlert, tagSyms, topics, outlets, assets, shownCount, classify }) {
  const [typing, setTyping] = useState("");
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    const off = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener("pointerdown", off); return () => document.removeEventListener("pointerdown", off);
  }, []);
  const words = toks.map((t) => t.text);
  const add = (text) => { const t = String(text || "").trim(); if (t && !words.some((w) => w.toLowerCase() === t.toLowerCase())) onChange([...words, t]); setTyping(""); };
  const low = typing.trim().toLowerCase();
  const sugg = [];
  if (low) {
    const seen = new Set();
    const push = (text, kind, n) => { const k = kind + text.toLowerCase(); if (seen.has(k) || sugg.length >= 8) return; seen.add(k); sugg.push({ text, kind, n }); };
    tagSyms.filter((x) => x.toLowerCase().startsWith(low)).forEach((x) => push(x, "asset", shownCount({ kind: "asset", sym: x })));
    assets.filter((a) => String(a.symbol || "").toLowerCase().startsWith(low) || String(a.name || "").toLowerCase().includes(low)).slice(0, 6)
      .forEach((a) => { const x = String(a.symbol || "").toUpperCase(); push(x, "asset", shownCount({ kind: "asset", sym: x })); });
    topics.filter((x) => x.toLowerCase().includes(low)).forEach((x) => push(x, "topic", shownCount({ kind: "topic", sym: x })));
    [...outlets.keys()].filter((x) => x.toLowerCase().includes(low)).forEach((x) => push(x, "outlet", shownCount({ kind: "outlet", low: x.toLowerCase() })));
    // an exact match first, then the most stories
    sugg.sort((a, b) => (b.text.toLowerCase() === low) - (a.text.toLowerCase() === low) || b.n - a.n);
    push(typing.trim(), "words", shownCount({ kind: "words", low }));
  }
  const KIND = { asset: T("Asset"), outlet: T("Outlet"), topic: T("Topic"), words: T("Words") };
  const key = (e) => {
    if (e.key === "Escape") { setTyping(""); onChange([]); setOpen(false); e.currentTarget.blur(); return; }
    if (e.key === "Enter") { e.preventDefault(); if (sugg[0] && sugg[0].kind !== "words") add(sugg[0].text); else add(typing); return; }
    if (e.key === ",") { e.preventDefault(); add(typing); return; }
    if (e.key === "Backspace" && !typing && words.length) onChange(words.slice(0, -1));
  };
  const empty = toks.filter((t) => shownCount(t) === 0);
  return (
    <div className="rpsearch" ref={box} title={T("Same kind: either one. Different kinds: both. Esc clears.")}>
      <div className="rpsbox" onClick={() => box.current && box.current.querySelector("input").focus()}>
        <Icon n="search" size={15} />
        {toks.map((t) => (
          <span key={t.text} className={"rpq " + t.kind}><em>{KIND[t.kind]}</em>{t.kind === "words" ? `“${t.text}”` : t.sym || t.text}
            <button type="button" onClick={(e) => { e.stopPropagation(); onChange(words.filter((w) => w !== t.text)); }} aria-label={T("Remove {name}", { name: t.text })}><Icon n="x" size={12} /></button></span>
        ))}
        <input value={typing} onChange={(e) => { const v = e.target.value; if (v.includes(",")) { v.split(",").slice(0, -1).forEach(add); setTyping(v.split(",").pop()); } else setTyping(v); setOpen(true); }}
          onFocus={() => setOpen(true)} onKeyDown={key} placeholder={toks.length ? "" : T("Filter by asset, outlet, topic or word; separate with commas")} aria-label={T("Filter by asset, outlet, topic or word; separate with commas")} />
        {toks.length > 0 && <button type="button" className={"rpqclear rpqbell" + (alerted ? " on" : "")} onClick={(e) => { e.stopPropagation(); onAlert(); }}
          aria-pressed={alerted} aria-label={alerted ? T("Stop alerts for this search") : T("Alert me on new stories for this search")} title={alerted ? T("Stop alerts for this search") : T("Alert me on new stories for this search")}>
          <Icon n={alerted ? "bell-ring" : "bell"} size={14} /></button>}
        {toks.length > 0 && <button type="button" className="rpqclear" onClick={(e) => { e.stopPropagation(); onChange([]); }} aria-label={T("Clear the search")} title={T("Clear the search")}><Icon n="x" size={14} /></button>}
      </div>
      {open && sugg.length > 0 && (
        <div className="rpsugg" role="listbox">
          {sugg.map((g) => (
            <button key={g.kind + g.text} type="button" role="option" aria-selected="false" className={g.n ? "" : "none"} onClick={() => { add(g.text); setOpen(false); }}>
              <em>{KIND[g.kind]}</em><span>{g.kind === "words" ? T("Find “{w}” in headlines", { w: g.text }) : g.text}</span><b>{stories(g.n)}</b>
            </button>))}
        </div>
      )}
      {empty.length > 0 && <p className="rpqnone">{empty.map((t) => T("Nothing in view matches “{w}”.", { w: t.text })).join(" ")}</p>}
    </div>
  );
}
