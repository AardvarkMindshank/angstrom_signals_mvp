import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon, { Lead, plain, Tile } from "../../components/Icon.jsx";
import { T, lang, noEmoji } from "../../lib/i18n.js";
import { call, whyFailed } from "../../lib/service.js";
import { supabase, mineKey } from "../../lib/supabase.js";
import { watchlists } from "../../lib/assets.js";
import { signed } from "../../lib/format.js";
import { preferences, saveSettings } from "../../lib/account.js";
import ClassicComponent from "../../components/ClassicComponent.jsx";
import latticeGroup, { css as groupCss } from "../../generated/lattice_group.js";
import latticeSet, { css as setCss } from "../../generated/lattice_set.js";
import Prism from "./Prism.jsx";
import { panelOpen, rememberPanel } from "../../lib/folds.js";
import Funnels from "./Funnels.jsx";
import Soundings from "./Soundings.jsx";
import { useSwitch, Busy } from "../../components/Switch.jsx";
import MapStrip, { MapButton } from "../../components/MapStrip.jsx";
import { mapId, reportFocus } from "../../lib/mapfocus.js";
import Failed from "../../components/Failed.jsx";
import { moment } from "../../lib/format.js";

// 🧩 Lattice, the research workspace: Signal Groups (signals combined into one reading with labels) and Signal Sets
// (Groups and signals connected into a Yes / No decision). The editors are the classic app's own (hosted by
// ClassicComponent); every change is cleaned, checked and described by the data service (service/lattice.py), and
// saving, renaming and deleting go through the same database functions as the classic app.
const SECTIONS = [
  ["groups", "blocks", () => T("Signal Groups"), () => T("Combine signals into one reading, with labels such as Bullish.")],
  ["sets", "workflow", () => T("Signal Sets"), () => T("Connect Groups and signals into a Yes / No decision.")],
  ["radar", "radar", () => T("Radar Scan"), null],
  ["funnels", "funnel", () => T("Funnels"), null],
  ["soundings", "compass", () => T("Soundings"), null],
];

export default function Lattice({ section, start }) {
  const sec = SECTIONS.some((s) => s[0] === section) ? section : "groups";
  const [shown, go, pending] = useSwitch(sec);
  // 🗺️ a new section starts with nothing on the map until it says what it has open (layout effect: before theirs)
  useLayoutEffect(() => { reportFocus(null); }, [sec, start]);
  useEffect(() => () => reportFocus(null), []);
  return (
    <div className="page latp">
      <h1 className="ptitle"><Tile n="sailboat" size={22} /> {T("Canvas")}</h1>
      <p className="sub">{T("Your market research workspace · preview: descriptive readings, not forecasts or advice")}</p>
      <div className="chips" role="tablist" aria-label={T("Canvas section")}>
        {SECTIONS.map(([k, icon, name, help]) => (
          <button key={k} type="button" role="tab" aria-selected={shown === k} className={shown === k ? "on" : ""} title={help ? help() : ""}
            onClick={() => go(k, `canvas/${k}`)}><Icon n={icon} size={16} /> {name()}</button>
        ))}
        <Busy on={pending} />
      </div>
      <div className="mapphonerow"><MapButton /></div>
      <div className={pending ? "switching" : ""}>
      {sec === "groups" || sec === "sets" ? <Editor key={sec + (start || "")} kind={sec === "groups" ? "group" : "set"} start={start} />
        : sec === "radar" ? <Prism />
        : sec === "funnels" ? <Funnels start={start} />
        : sec === "soundings" ? <Soundings />
        : <Editor key="groups" kind="group" />}
      </div>
      <MapStrip />
    </div>
  );
}

let staticCache = null;
const groupStatic = () => (staticCache = staticCache || call(`/lattice/group/static?lang=${lang}`).catch((e) => { staticCache = null; throw e; }));

// A half-made Group or Set, kept in this browser until it is saved or another one is opened (as Funnels does)
const draftKey = (kind) => mineKey(`mn_lattice_draft_${kind}`);
const readDraft = (kind) => { try { const d = JSON.parse(localStorage.getItem(draftKey(kind)) || "null"); return d && d.model ? d : null; } catch (e) { return null; } };
const keepDraft = (kind, d) => { try { if (d) localStorage.setItem(draftKey(kind), JSON.stringify({ ...d, at: new Date().toISOString() })); else localStorage.removeItem(draftKey(kind)); } catch (e) { /* private window */ } };

function Editor({ kind, start: first }) {
  const word = kind === "group" ? T("Group") : T("Set");
  const [sources, setSources] = useState(null);
  const [items, setItems] = useState(null);           // the Open menu: section, name, question, markets (18 Dec 2026)
  const [sections, setSections] = useState(null);     // the Sets' Open menu: by job (19 Dec 2026)
  const [about, setAbout] = useState(null);           // About this Group, for one of MarketNavi's
  const [start, setStart] = useState("new");
  const [stat, setStat] = useState(null);
  const [screen, setScreen] = useState(null);
  const [source, setSource] = useState(null);
  const [search, setSearch] = useState(null);
  const [flash, setFlash] = useState(null);
  const [undo, setUndo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [bad, setBad] = useState(null), [round, setRound] = useState(0);
  const seq = useRef(0), wanted = useRef(false), fromDraft = useRef(false);
  const model = screen && screen.model;

  const loadSources = useCallback(() => call(`/lattice/${kind}/sources?lang=${lang}`).then((d) => { setSources(d.sources); setItems(d.items || null); setSections(d.sections || null); }).catch(() => setSources([["new", kind === "group" ? T("➕ New Group") : T("➕ New Set")]])), [kind]);
  useEffect(() => { loadSources(); groupStatic().then(setStat).catch(async (e) => setBad(await whyFailed(e))); }, [loadSources, round]);

  const check = useCallback(async (m, edited) => {
    const n = ++seq.current;
    try {
      const s = await call(`/lattice/${kind}/screen`, { method: "POST", body: { model: m, lang } });
      if (n === seq.current) { setScreen(s); if (edited) keepDraft(kind, { model: s.model, start: edited.start, source: edited.source }); }
    } catch (e) { if (n === seq.current) setErr(T("That change couldn't be checked just now. Please try again.")); }
  }, [kind]);

  const open = useCallback(async (key) => {
    setStart(key); setScreen(null); setSearch(null); setErr(""); setAbout(null); fromDraft.current = false;
    if (/^draft-/.test(key)) {                          // a Set drafted in Soundings or by the AI Navigator (lib/draftset.js): new, unsaved
      let got = null;
      try { got = JSON.parse(window.sessionStorage.getItem("mn_new_set") || "null"); window.sessionStorage.removeItem("mn_new_set"); } catch (e) { /* private window */ }
      setStart("new"); setSource(null);
      if (got && got.model) { setFlash(["ok", got.message]); await check(got.model); return; }
      key = "new";
    }
    if (key === "new") {                                  // what was being made when you left comes back; New, chosen here, starts afresh
      const half = wanted.current ? null : readDraft(kind);
      if (half) { wanted.current = true; fromDraft.current = true; setStart(half.start || "new"); setSource(half.source || null); setFlash(["ok", T("Your unsaved changes from {when} are back.", { when: moment(half.at) })]); await check(half.model); return; }
      if (wanted.current) keepDraft(kind, null);
    }
    wanted.current = true;
    try {
      const o = await call(`/lattice/${kind}/open`, { method: "POST", body: { start: key, lang } });
      setSource(o.source || null);
      setAbout(o.about || null);
      if (o.warning) setFlash(["warn", o.warning]);
      await check(o.model);
    } catch (e) { setBad(await whyFailed(e)); }
  }, [kind, check]);
  useEffect(() => { open(first || "new"); }, [open]);   // #canvas/sets/<start>: opened from Prism's Look inside
  useEffect(() => {                                     // the map strip asks for the item already in the address
    const h = (e) => { if (e.detail.section === (kind === "group" ? "groups" : "sets")) open(e.detail.key); };
    window.addEventListener("mn-map-open", h);
    return () => window.removeEventListener("mn-map-open", h);
  }, [kind, open]);

  const onTrigger = (name, value) => {
    if (name === "model") { try { check(JSON.parse(value), { start, source }); } catch (e) { /* not JSON */ } }
    if (name === "search") {
      call("/lattice/set/search", { method: "POST", body: { raw: value, lang } }).then((r) => setSearch(r && Object.keys(r).length ? r : null)).catch(() => {});
    }
  };

  const data = React.useMemo(() => {
    if (!screen || !stat) return null;
    return kind === "group" ? { ...screen, catalogue: stat.catalogue, families: stat.families, role_hints: stat.role_hints, suggested_labels: stat.suggested_labels }
      : { ...screen, search, catalogue: stat.catalogue, families: stat.families };
  }, [screen, stat, search, kind]);

  const afterSave = async (id, message) => {
    setFlash(["ok", message]); keepDraft(kind, null);
    await loadSources();
    if (id) await open(`saved:${id}`);
  };
  const save = async (next) => {
    setBusy(true); setFlash(null);
    try {
      const r = await call(`/lattice/${kind}/save`, { method: "POST", body: { model, lang, source_id: next ? source.id : null, expected_version: next ? source.current_version : null } });
      if (r.ok) await afterSave(r.id, r.message); else setFlash(["warn", r.message]);
    } catch (e) { setFlash(["warn", T("That didn't save. Please try again.")]); }
    setBusy(false);
  };
  // 🗺️ The map strip follows what is open: one of MarketNavi's by its key, your own or a new one by what it's built from
  useEffect(() => {
    if (!model) return;
    const id = mapId(start);
    const up = kind === "group" ? (model.members || []).map((m) => "s:" + m.id) : (screen && screen.map_up) || [];
    reportFocus({ kind, id, name: id ? "" : model.name || "", up: id ? [] : up });
  }, [kind, start, model, screen]);
  const mine = !!source;   // only your own Groups and Sets open with a source
  const checks = (screen && screen.checks) || { blocks: [], warnings: [] };
  const fresh = (key) => { setUndo(null); open(key); };

  return (
    <>
      {undo && (
        <div className="note latundo">
          <span><Icon n="trash" size={16} /> {T("Deleted {name}.", { name: undo.name })}</span>
          <button type="button" className="ghost" onClick={async () => {
            const { error } = await supabase.rpc("analysis_restore_config", { cfg: undo.id });
            if (error) setFlash(["warn", T("Could not undo: {why}", { why: error.message || "" })]);
            else { setUndo(null); await afterSave(undo.id, T("{name} is back.", { name: undo.name })); }
          }}><Icon n="undo-2" size={16} /> {T("Undo")}</button>
        </div>
      )}
      <p className="sub">{kind === "group"
        ? T("Drag signals in, or tap + on a tablet. Rules give the Group labels such as Bullish; the checks below say what blocks saving and what is only a warning.")
        : T("Combine saved Groups and single signals, then say when the Set answers Yes. A Group goes in exactly as saved; save a Group with labels in Signal Groups first to test its label here.")}</p>
      <div className="latstart">
        <label className="m" htmlFor={`lat-start-${kind}`}>{T("Open")}</label>
        {items
          ? <OpenMenu id={`lat-start-${kind}`} items={items} value={start} onPick={fresh} kind={kind} sections={sections} />
          : <select title={kind === "group" ? T("A new Group, one of yours, or one of MarketNavi's (opened as your copy)") : T("A new Set, one of yours, or one of MarketNavi's (opened as your copy)")} id={`lat-start-${kind}`} value={start} onChange={(e) => fresh(e.target.value)} disabled={!sources}>
              {(sources || [["new", "…"]]).map(([k, v]) => <option key={k} value={k}>{noEmoji(v)}</option>)}
            </select>}
      </div>
      {kind === "group" && about && <AboutGroup about={about} />}
      {kind === "set" && about && <AboutSet about={about} />}
      {err && <p className="note bad">{err}</p>}
      {!data ? (bad ? <Failed what={T("Canvas couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); if (!screen) { const d = fromDraft.current; if (d) wanted.current = false; open(d ? "new" : start); } }} /> : <div className="empty" style={{ height: 360 }}>{T("Loading…")}</div>)
        : <ClassicComponent fn={kind === "group" ? latticeGroup : latticeSet} css={kind === "group" ? groupCss : setCss} data={data} onTrigger={onTrigger} className="latedit" />}

      {screen && (
        <div className="latgrid">
          <section className="card">
            <h2>{T("Checks")}</h2>
            {checks.blocks.map((b, i) => <p key={"b" + i} className="note bad">{T("Can't save: {b}", { b })}</p>)}
            {checks.warnings.map((w, i) => <p key={"w" + i} className="note warn">{plain(w)}</p>)}
            {!checks.blocks.length && !checks.warnings.length && <p className="note good">{T("No problems found.")}</p>}
          </section>
          <section className="card">
            <h2>{kind === "group" ? T("What this Group returns") : T("What this Set returns")}</h2>
            {kind === "group" ? (
              <ul className="latret">
                <li><b>{T("Score")}</b>: {screen.returns && screen.returns.score ? T("an average from −100 to +100 (a number).") : T("none (no Score members).")}</li>
                <li><b>{T("Label")}</b>: {T("{labels}, or Unknown if a rule can't be checked.", { labels: ((screen.returns && screen.returns.labels) || []).join(", ") })}</li>
                <li><b>{T("Completeness")}</b>: {T("Complete, Partial or Limited, listing anything missing.")}</li>
              </ul>
            ) : (
              <ul className="latret">
                <li><b>{T("Answer")}</b>: {T("Yes, No, or Unknown when a needed reading is missing.")}</li>
                <li><b>{T("Lines")}</b>: {T("each line's reading, and the deciding reason.")}</li>
                <li><b>{T("Data available")}</b>: {T("Complete or Partial, separate from how sure the answer is.")}</li>
                <li>{T("No combined Set score.")}</li>
              </ul>
            )}
            <div className="rowtitle" style={{ marginTop: 12 }}>{T("Description")} <span className="m">· {T("written automatically")}</span></div>
            <p className="sub" style={{ margin: "4px 0 0" }}>{screen.description}</p>
          </section>
        </div>
      )}

      {screen && (
        <div className="latacts">
          <button type="button" className="primary" disabled={busy || !screen.can_save} onClick={() => save(false)}
            title={T("Saves version 1. It is private until you publish it.")}><Icon n="save" size={16} /> {kind === "group" ? T("Save as a new Group") : T("Save as a new Set")}</button>
          {source && <button type="button" className="ghost bordered" disabled={busy || !screen.can_save} onClick={() => save(true)}
            title={T("Saves a new version. Earlier versions stay as they were.")}><Icon n="save" size={16} /> {T("Save as version {v} of {name}", { v: (source.current_version || 0) + 1, name: source.name })}</button>}
          {mine && <Rename kind={kind} source={source} word={word} onDone={(name) => afterSave(source.id, T("Renamed to “{name}”. It shows under the new name everywhere.", { name }))} />}
          {mine && <Delete kind={kind} source={source} word={word} onDone={() => { setUndo({ id: source.id, name: source.name }); loadSources(); open("new"); }} />}
        </div>
      )}
      {flash && <p className={"note " + (flash[0] === "ok" ? "good" : "warn")}>{flash[1]}</p>}
      {kind === "group" && screen && screen.can_save && <TryIt model={model} />}
      {kind === "set" && source && <Study source={source} />}
    </>
  );
}

// The four markets an item works in (18 Dec 2026, approved Groups page): colour where it works, grey where it can't;
// tap or hover for the reasons. fit = [reason or null] for crypto, equities, commodities, forex.
const MARKETS = [["Crypto", "var(--t-blue)", "M11.767 19.089c4.924.868 6.14-6.025 1.216-6.894m-1.216 6.894L5.86 18.047m5.908 1.042-.347 1.97m1.563-8.864c4.924.869 6.14-6.025 1.215-6.893m-1.215 6.893-3.94-.694m5.155-6.2L8.29 4.26m5.908 1.042.348-1.97M7.48 20.364l3.126-17.727"],
  ["Equities", "var(--t-green)", "M16 7h6v6 M22 7l-8.5 8.5-5-5L2 17"],
  ["Commodities", "var(--t-orange)", "M12 3q1 4 4 6.5t3 5.5a1 1 0 0 1-14 0 5 5 0 0 1 1-3 1 1 0 0 0 5 0c0-2-1.5-3-1.5-5q0-2 2.5-4"],
  ["Forex", "var(--t-purple)", "M8 3 4 7l4 4 M4 7h16 M16 21l4-4-4-4 M20 17H4"]];
function MarketIcon({ d }) {
  return <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>;
}
export function MarketStrip({ fit }) {
  const [tip, setTip] = useState(null);
  const ref = useRef(null);
  const box = useRef(null);
  const say = MARKETS.map(([n], i) => `${T(n)}: ${(fit || [])[i] || T("works")}`).join(". ");
  const show = (e) => {
    if (e) { e.preventDefault(); e.stopPropagation(); }
    const b = ref.current.getBoundingClientRect();
    const w = Math.min(300, window.innerWidth - 24);
    setTip({ left: Math.max(12, Math.min(b.left, window.innerWidth - w - 12)), top: b.bottom + 6, width: w, at: b });
  };
  React.useLayoutEffect(() => {      // placed by its real height: below the icons, or above them when there's no room
    if (!tip || !box.current || tip.placed) return;
    const h = box.current.getBoundingClientRect().height, b = tip.at;
    const below = b.bottom + 6 + h <= window.innerHeight - 8 || b.top - 6 - h < 8;
    setTip({ ...tip, top: below ? b.bottom + 6 : b.top - 6 - h, placed: true });
  }, [tip]);
  useEffect(() => {
    if (!tip) return undefined;
    const hide = () => setTip(null);
    window.addEventListener("scroll", hide, true); document.addEventListener("click", hide);
    return () => { window.removeEventListener("scroll", hide, true); document.removeEventListener("click", hide); };
  }, [tip]);
  const hover = () => window.matchMedia && window.matchMedia("(hover:hover)").matches;
  return (
    <span ref={ref} className="mstrip" role="button" tabIndex={0} aria-label={`${T("Markets")}. ${say}`}
      onClick={show} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") show(e); }}
      onMouseEnter={() => hover() && show()} onMouseLeave={() => hover() && setTip(null)}>
      {MARKETS.map(([n, c, d], i) => <span key={n} className={"mi" + ((fit || [])[i] ? " off" : "")} style={{ "--c": c }} title={`${T(n)}: ${(fit || [])[i] || T("works")}`}><MarketIcon d={d} /></span>)}
      {tip && <span ref={box} className="mtip" role="tooltip" style={{ left: tip.left, top: tip.top, width: tip.width, visibility: tip.placed ? "visible" : "hidden" }}>
        {MARKETS.map(([n, c, d], i) => <span key={n} className={"tr" + ((fit || [])[i] ? " off" : "")} style={{ "--c": c }}>
          <span className="ic"><MarketIcon d={d} /></span><span><b>{T(n)}</b> · {(fit || [])[i] || T("works")}</span></span>)}
      </span>}
    </span>
  );
}

// The Open menu (18 Dec 2026, approved Groups page): a new Group, MarketNavi's Groups (opened as your copy) and
// yours, each with its question and the markets it works in.
export function OpenMenu({ id, items, value, onPick, kind = "group", sections: given = null }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const cur = items.find((x) => x.key === value);
  useEffect(() => {
    if (!open) return undefined;
    const out = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", out); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc); };
  }, [open]);
  const sections = given || [["new", T("New")], ["provided", T("MarketNavi's Groups (opened as your copy)")], ["yours", T("Your Groups")]];
  const isSet = kind === "set";
  const pick = (k) => { setOpen(false); onPick(k); box.current && box.current.querySelector(".latselb").focus(); };
  const keys = (e) => {                     // arrow keys move through the rows, as in a drop-down
    const rows = [...box.current.querySelectorAll(".latmenu [role=option]")];
    const i = rows.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) { setOpen(true); return; }
      const n = e.key === "ArrowDown" ? Math.min(rows.length - 1, i + 1) : Math.max(0, i - 1);
      rows[n] && rows[n].focus();
    } else if (e.key === "Home" || e.key === "End") { e.preventDefault(); const r = rows[e.key === "Home" ? 0 : rows.length - 1]; r && r.focus(); }
  };
  useEffect(() => {                         // opening it puts you on the current row
    if (open && box.current) { const c = box.current.querySelector(".latmenu [aria-selected=true]"); c && c.scrollIntoView({ block: "nearest" }); }
  }, [open]);
  return (
    <div className="latsel" ref={box} onKeyDown={keys}>
      <button type="button" id={id} className="latselb" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(!open)}>
        {cur ? cur.name : (isSet ? T("New Set") : T("New Group"))}
        {cur && (cur.section === "provided" || String(cur.section).startsWith("job:")) &&
          <span className="by">{isSet ? T("MarketNavi's Set · opens as your copy") : T("MarketNavi's Group · opens as your copy")}</span>}
      </button>
      {open && (
        <div className="latmenu" role="listbox">
          {sections.map(([sec, head]) => {
            const rows = items.filter((x) => x.section === sec);
            if (!rows.length) return null;
            return (
              <React.Fragment key={sec}>
                <div className="hd">{head}</div>
                {rows.map((x) => (
                  <button key={x.key} type="button" role="option" aria-selected={x.key === value} className={x.key === value ? "cur" : ""} onClick={() => pick(x.key)}>
                    {sec === "new" ? <><Icon n="plus" size={16} /><span>{x.name}</span></> : (
                      <span className="it">
                        <span className="nm">{x.name}</span>
                        {x.fit && <MarketStrip fit={x.fit} />}
                        {x.question && <span className="q">{x.question}</span>}
                        {(x.status || x.how) && <span className="q"><b>{x.status}</b>{x.status && x.how ? " · " : ""}{x.how}</span>}
                      </span>
                    )}
                  </button>
                ))}
              </React.Fragment>
            );
          })}
        </div>
      )}
    </div>
  );
}

// About this Group (18 Dec 2026): shown above the editor when one of MarketNavi's Groups is open.
export function AboutGroup({ about }) {
  return (
    <section className="card latabout">
      <h2>{T("About this Group")}</h2>
      <p className="latstatus"><span className="status">{T("A reading · not tested on its own")}</span>
        {about.style && <span className="sty">{T("Style: {s}", { s: about.style })}</span>}</p>
      <div className="aboutgrid">
        <div>
          <div className="rowtitle">{T("Question")}</div>
          <p>{about.question}</p>
          <div className="rowtitle">{T("Markets")}</div>
          <MarketStrip fit={about.fit} />
        </div>
        {(about.rules || []).length > 0 && <div>
          <div className="rowtitle">{T("Labels, checked in order")}</div>
          <ol className="latrules">{about.rules.map((r, i) => <li key={i}>{r}</li>)}</ol>
        </div>}
        <div>
          <div className="rowtitle">{T("Used by these provided Sets")}</div>
          <div className="feeds">{(about.feeds || []).length ? about.feeds.map((f) => { const [name, key] = Array.isArray(f) ? f : [f, null];
            return key ? <a key={name} href={`#canvas/sets/${key}`} title={T("Open {name} in Signal Sets", { name })}>{name}</a> : <span key={name}>{name}</span>; })
            : <span className="none">{T("None yet")}</span>}</div>
          {about.why && <><div className="rowtitle">{T("Why it's provided")}</div><p>{about.why}</p></>}
        </div>
      </div>
      {about.note && <p className="note warn">{about.note}</p>}
      <p className="m">{T("MarketNavi's Groups open as your copy: change anything below and save it as your own.")}</p>
    </section>
  );
}

// About this Set (19 Dec 2026, approved page): shown above the editor when one of MarketNavi's Sets is open.
export function AboutSet({ about }) {
  return (
    <section className="card latabout">
      <h2>{T("About this Set")}</h2>
      <p className="latstatus"><span className="status">{T("A claim, tested per combination")}</span>
        {about.job && <span className="sty">{T("Job: {j}", { j: about.job })}</span>}
        {about.style && <span className="sty">{T("Style: {s}", { s: about.style })}</span>}</p>
      <div className="aboutgrid">
        <div>
          <div className="rowtitle">{T("Question")}</div>
          <p>{about.question}</p>
          <div className="rowtitle">{T("Markets")}</div>
          <MarketStrip fit={about.fit} />
          <div className="rowtitle">{T("Charts")}</div>
          <p>{(about.charts || []).join(" · ")}</p>
        </div>
        <div>
          <div className="rowtitle">{T("Says Yes when")}</div>
          {about.filter
            ? <p>{about.long} <span className="m">{T("(no direction: a filter, with a status for long and for short trades)")}</span></p>
            : <>
                <p><b className="up">▲ {T("Long")}</b> {about.long}</p>
                <p><b className="dn">▼ {T("Short")}</b>{about.short_name ? ` (${about.short_name})` : ""} {about.short}</p>
              </>}
          {about.made_from && about.made_from.length > 0 && <><div className="rowtitle">{T("Made from")}</div>
            {/* 🔗 each provided Group opens in Signal Groups and the map follows (20 Dec 2026); a lone signal has no page */}
            {typeof about.made_from === "string" ? <p>{about.made_from}</p> : <div className="feeds">{about.made_from.map(([name, key]) => key
              ? <a key={name} href={`#canvas/groups/${key}`} title={T("Open {name} in Signal Groups", { name })}>{name}</a>
              : <span key={name}>{name}</span>)}</div>}</>}
        </div>
        <div>
          <div className="rowtitle">{T("What it claims")}</div>
          <p>{about.claim}</p>
          {about.rule && <p className="m">{about.rule}</p>}
          {about.result && <><div className="rowtitle">{T("What the test showed")}</div><p>{about.result}</p></>}
          <div className="rowtitle">{T("Status of each combination")}</div>
          <ul className="latcombos">{(about.combos || []).map(([what, st, cls]) => <li key={what}><span>{what}</span><b className={cls || undefined}>{cls === "bad" ? "✕ " : ""}{st.split(" · ")[0]}</b>{st.includes(" · ") && <small className="m">{st.split(" · ").slice(1).join(" · ")}</small>}</li>)}</ul>
        </div>
      </div>
      <p className="m">{about.filter ? T("MarketNavi's Sets open as your copy: change the rule below and save it as your own.")
        : T("MarketNavi's Sets open as your copy: change the long rule below and save it as your own; the short rule follows.")}</p>
    </section>
  );
}

function Rename({ kind, source, word, onDone }) {
  const [openIt, setOpen] = useState(false);
  const [name, setName] = useState(source.name);
  const [msg, setMsg] = useState("");
  const clean = name.split(/\s+/).filter(Boolean).join(" ");
  const same = clean.toLowerCase() === String(source.name).trim().toLowerCase();
  const go = async () => {
    const { error } = await supabase.rpc("analysis_rename_config", { cfg: source.id, new_name: clean });
    if (!error) { setOpen(false); onDone(clean); return; }
    const text = String(error.message || "");
    setMsg(text.includes("name_taken") ? T("You already have a {word} called {name}.", { word, name: clean }) : T("Refused: {why}", { why: text }));
  };
  if (!openIt) return <button type="button" className="ghost bordered" onClick={() => { setName(source.name); setMsg(""); setOpen(true); }} title={T("Give {name} a new name.", { name: source.name })} aria-label={T("Rename")}><Icon n="pencil" /></button>;
  return (
    <div className="latpop">
      <label className="m" htmlFor="lat-rename">{T("New name for this {word}", { word })}</label>
      <input id="lat-rename" type="text" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} autoFocus />
      <div className="bar">
        <button type="button" className="primary" disabled={!clean || same} onClick={go}>{T("Rename")}</button>
        <button type="button" className="ghost" onClick={() => setOpen(false)}>{T("Cancel")}</button>
      </div>
      {msg && <p className="note warn">{msg}</p>}
    </div>
  );
}

function Delete({ kind, source, word, onDone }) {
  const [state, setState] = useState(null);
  const ask = async () => {
    setState({ busy: true });
    try { setState(await call(`/lattice/${kind}/delete-check`, { method: "POST", body: { source_id: source.id, lang } })); }
    catch (e) { setState({ ok: false, message: T("Canvas isn't reachable just now. Please try again in a minute.") }); }
  };
  const go = async () => {
    const { error } = await supabase.rpc("analysis_archive_config", { cfg: source.id });
    if (error) { setState({ ok: false, message: T("Refused: {why}", { why: error.message || "" }) }); return; }
    try {
      // A table column showing it goes too (the classic app's lattice_delete.column_settings_without).
      const s = (await preferences()).settings || {};
      const cols = s.table_columns, drop = `saved:${source.id}`;
      if (cols && typeof cols === "object" && ["groups", "sets"].some((k) => (cols[k] || []).includes(drop))) {
        await saveSettings({ table_columns: { ...cols, groups: (cols.groups || []).filter((c) => c !== drop), sets: (cols.sets || []).filter((c) => c !== drop) } });
      }
    } catch (e) { /* the column stays until it is chosen again */ }
    setState(null); onDone();
  };
  if (!state) return <button type="button" className="ghost bordered icondanger" onClick={ask} title={T("Remove {name} from your {word}s. You can undo it straight after.", { name: source.name, word })} aria-label={T("Delete this {word}", { word })}><Icon n="trash" /></button>;
  return (
    <div className="latpop">
      {state.busy ? <p className="m">{T("Checking…")}</p> : state.ok ? (
        <>
          <p className="m" style={{ margin: 0 }}>{T("Delete {name}? It disappears from your lists; if it is a column in your tables, that column is removed too. You can undo this straight after.", { name: source.name })}</p>
          <div className="bar">
            <button type="button" className="danger-btn" onClick={go}>{T("Delete {name}", { name: source.name })}</button>
            <button type="button" className="ghost" onClick={() => setState(null)}>{T("Cancel")}</button>
          </div>
        </>
      ) : (
        <>
          <p className="note warn" style={{ margin: 0 }}>{state.message}</p>
          <button type="button" className="ghost" onClick={() => setState(null)}>{T("Close")}</button>
        </>
      )}
    </div>
  );
}

function TryIt({ model }) {
  const [wl, setWl] = useState(null);
  const [pick, setPick] = useState("");
  // a Group with a chart setting (19 Dec 2026): pick which chart to read
  const charts = ((model && model.settings && model.settings.charts) || {}).allowed || [];
  const [chart, setChart] = useState("");
  const [out, setOut] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { watchlists().then(setWl).catch(() => setWl({ crypto: {}, equity: {} })); }, []);
  const list = wl ? [...Object.entries(wl.crypto || {}).map(([k, v]) => [`Crypto|${k}`, String(v)]), ...Object.entries(wl.equity || {}).map(([k, v]) => [`Stock|${k}`, `${v} (${k})`])] : [];
  useEffect(() => { if (!pick && list.length) setPick(list[0][0]); }, [list.length]);
  const go = async () => {
    setBusy(true); setOut(null);
    try { setOut(await call("/lattice/group/try", { method: "POST", body: { model, asset: pick, chart: chart || null, lang } })); }
    catch (e) { setOut({ error: true }); }
    setBusy(false);
  };
  if (wl && !list.length) return null;
  const name = (list.find((x) => x[0] === pick) || [])[1];
  return (
    <details className="card latdet" open={panelOpen("tryit")} onToggle={rememberPanel("tryit")}>
      <summary><Icon n="play" size={16} /> {T("Try it on one asset (live)")}</summary>
      <div className="bar" style={{ marginTop: 10 }}>
        <select value={pick} onChange={(e) => setPick(e.target.value)} aria-label={T("Asset")}>{list.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        {charts.length > 1 && <select value={chart || charts[0]} onChange={(e) => setChart(e.target.value)} aria-label={T("Chart")}>{charts.map((c) => <option key={c} value={c}>{c}</option>)}</select>}
        <button type="button" className="primary" disabled={busy || !pick} onClick={go}>{busy ? T("Checking…") : T("Try it")}</button>
      </div>
      {out && (out.error ? <p className="note bad">{T("That couldn't be checked just now. Please try again.")}</p> : (
        <p className="m" style={{ marginTop: 10 }}>
          <b>{name}</b>: {T("score {score}", { score: out.score == null ? "—" : signed(out.score) })}
          {out.chart ? <> · {T("chart {c}", { c: out.chart })}</> : null}
          {out.sides ? <> · <b className="up">▲ {out.sides.long || "—"}</b> · <b className="dn">▼ {out.sides.short || "—"}</b></>
            : out.label ? <> · {T("label")} <b>{out.label}</b>{out.qualified ? " " + T("(qualified)") : ""}</> : null}
          {" · "}{T("status {status}", { status: out.status })}
        </p>
      ))}
    </details>
  );
}

function Study({ source }) {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = (ask) => {
    setBusy(true);
    call(`/lattice/set/${ask ? "study-ask" : "study"}`, { method: "POST", body: { source_id: source.id, lang } })
      .then(setS).catch(() => setS({ state: "error", why: T("Canvas isn't reachable just now. Please try again in a minute.") })).finally(() => setBusy(false));
  };
  useEffect(() => { load(false); }, [source.id, source.current_version]);
  if (!s || s.state === "none" && !s.version) return null;
  const wait = T("Studies run in the background, usually within an hour; you can leave this page.");
  return (
    <section className="card" style={{ marginTop: 16 }}>
      <h2><Icon n="microscope" /> {T("What followed")} <span className="m">· {T("what happened after this Set turned Yes in the past")}</span></h2>
      {s.state === "done" ? <StudyCard icon={s.icon} card={s.card} />
        : s.state === "no" ? <p className="sub">{T("Can't be studied: {why}", { why: s.why })}</p>
        : s.state === "queued" || s.state === "running" ? <p className="note"><Icon n="hourglass" size={16} /> {s.state === "running" ? T("The study of version {v} is being worked out.", { v: s.version }) : T("The study of version {v} is waiting its turn.", { v: s.version })} {wait}</p>
        : s.state === "refused" ? <p className="sub">{T("Last try: {why}", { why: s.error || "" })}</p>
        : (
          <>
            {s.state === "failed" && s.error && <p className="sub">{T("Last try: {why}", { why: s.error })}</p>}
            {s.state === "error" && <p className="note bad">{s.why}</p>}
            <button type="button" className="primary" disabled={busy} onClick={() => load(true)}
              title={T("Checks what happened after this Set turned Yes on 25 major coins and 61 large US equities, Sep 2014 to Oct 2024, against comparable days.") + " " + wait}>
              <Icon n="microscope" size={16} /> {T("Study this Set (version {v})", { v: s.version || source.current_version })}</button>
          </>
        )}
    </section>
  );
}

function Table({ rows }) {
  if (!rows || !rows.length) return null;
  const cols = Object.keys(rows[0]);
  return (
    <div className="latscroll">
      <table className="lattbl"><thead><tr>{cols.map((c) => <th key={c}>{T(c)}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{r[c] == null ? "" : String(r[c])}</td>)}</tr>)}</tbody></table>
    </div>
  );
}

function StudyCard({ icon, card }) {
  return (
    <details className="latdet" open>
      <summary><b>{card.verdict || T("not studied on its own")}</b> <span className="m">{String(card.title || "").replace("What followed · ", "")}</span></summary>
      <ul>{(card.lines || []).map((l, i) => <li key={i}>{l}</li>)}</ul>
      {card.parts && <><div className="rowtitle">{T("Coins and equities")}</div><ul>{card.parts.map((p, i) => <li key={i}>{p.line}</li>)}{card.compare && <li>{card.compare}</li>}</ul>{card.parts_note && <p className="m">{card.parts_note}</p>}</>}
      {card.periods && <><div className="rowtitle">{T("By period")}</div><Table rows={card.periods} /></>}
      {card.assets && <><div className="rowtitle">{T("Asset by asset")} <span className="m">({T("a guide only")})</span></div><p className="m">{card.assets.line}</p><p className="m">{card.assets.note}</p><Table rows={card.assets.rows} /></>}
      {card.history && <p className="m"><Icon n="folder" size={14} /> {card.history}</p>}
      {card.note && <p className="m">{card.note}</p>}
    </details>
  );
}
