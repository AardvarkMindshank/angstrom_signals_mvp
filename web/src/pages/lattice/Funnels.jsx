import React, { useCallback, useEffect, useRef, useState } from "react";
import { T, lang } from "../../lib/i18n.js";
import { call, whyFailed } from "../../lib/service.js";
import ClassicComponent from "../../components/ClassicComponent.jsx";
import Icon from "../../components/Icon.jsx";
import { mapId, reportFocus } from "../../lib/mapfocus.js";
import { marketLabel } from "../../lib/markets.js";
import funnelStages, { css as funnelCss } from "../../generated/funnel_stages.js";
import Failed from "../../components/Failed.jsx";
import { merged } from "../../lib/store.js";

// 🔻 Funnels: start from a provided funnel (read-only; make your own copy) or one of your own → change it → save and
// activate. The browser keeps the working copy (and, in this browser, unsaved changes between visits); the data
// service applies each change, checks it and says what saving will reset (service/funnels_page.py).
const draftKey = (id) => `mn_funnel_draft_${id}`;
const readDraft = (id) => { try { return JSON.parse(window.localStorage.getItem(draftKey(id)) || "null"); } catch (e) { return null; } };
const writeDraft = (id, f) => { try { if (f) window.localStorage.setItem(draftKey(id), JSON.stringify({ f, at: Date.now() })); else window.localStorage.removeItem(draftKey(id)); } catch (e) { /* private window */ } };
const NOTE = () => T("Candidate means an asset matches your selected conditions. It is not a recommendation to trade.");

export default function Funnels({ start }) {
  const [list, setList] = useState(null);
  const [pick, setPick] = useState("");
  const [err, setErr] = useState("");
  const load = useCallback(async (want) => {
    try {
      const l = await call(`/funnels/list?lang=${lang}`);
      setList(l);
      const keys = [...l.own.map((x) => x.key), ...l.provided.map((x) => x.key)];
      setPick((p) => (want && keys.includes(want) ? want : keys.includes(p) ? p : keys[0]));
      setErr(null);
    } catch (e) { setErr(await whyFailed(e)); }
  }, []);
  useEffect(() => { load(start); }, [load, start]);   // #canvas/funnels/<key>: opened from the map strip
  useEffect(() => {                                     // the map strip asks for the funnel already in the address
    const h = (e) => { if (e.detail.section === "funnels") load(e.detail.key); };
    window.addEventListener("mn-map-open", h);
    return () => window.removeEventListener("mn-map-open", h);
  }, [load]);
  useEffect(() => {                                     // 🗺️ the map strip follows the funnel you open
    if (!list || !pick) return;
    const own = list.own.find((x) => x.key === pick);
    if (!own) reportFocus({ kind: "funnel", id: mapId(pick), name: "", up: [] });
  }, [list, pick]);
  if (err && !list) return <Failed what={T("Your funnels couldn't be read.")} why={err} again={() => load(start)} />;
  if (!list) return <div className="empty" style={{ height: 300, marginTop: 16 }}>{T("Loading…")}</div>;
  const mine = list.own.find((x) => x.key === pick);
  const opener = (
    <>
      <label className="m funlab" htmlFor="fun-pick">{T("Open")}</label>
      <select id="fun-pick" value={pick} onChange={(e) => setPick(e.target.value)}
        title={T("Your own funnels first, then the provided ones (marked provided). As with provided Groups and Sets, a provided funnel can't be changed or deleted: make your own copy to use it.")}>
        {list.own.map((x) => <option key={x.key} value={x.key}>{x.name} ({T("yours")}){x.paused ? ` (${T("paused")})` : ""}</option>)}
        {list.provided.map((x) => <option key={x.key} value={x.key}>{x.name} ({T("provided")})</option>)}
      </select>
    </>
  );
  return (
    <div className="funp">
      <p className="sub">{T("🔻 A funnel narrows the top coins, equities, commodities or currency pairs down in stages, from the longest timeframe to the hour, and keeps the list up to date by itself. It shows as **Dynamic funnel** above each market's table.").replace(/\*\*/g, "")} {NOTE()}</p>
      {/* Open (10 Dec 2026): the same control, in the same place, as on Signal Groups and Signal Sets */}
      {mine ? <Editor key={pick} id={pick} count={list.own.length} limit={list.limit} onSaved={(id) => load(id)} onDeleted={() => load()} opener={opener} />
        : <><div className="funform"><div className="funcell">{opener}</div></div>
          <Provided key={pick} kind={pick.split(":")[1] || "trend"} list={list} onMade={(id) => load(id)} /></>}
    </div>
  );
}

function Seg({ value, options, onChange, label }) {
  return (
    <div className="seg" role="radiogroup" aria-label={label}>
      {options.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  );
}
const DIRS = () => [["long", <><Icon n="trending-up" size={15} /> {T("Long")}</>], ["short", <><Icon n="trending-down" size={15} /> {T("Short")}</>]];

// A provided funnel, as a provided Group or Set is shown: choose the market and direction, see it, make your own copy.
function Provided({ kind, list, onMade }) {
  const [dir, setDir] = useState("long");
  const [d, setD] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  // Each provided funnel has its own market (19 Dec 2026): no market choice here, only the direction.
  useEffect(() => {
    setD(null);
    call("/funnels/provided", { method: "POST", body: { kind, direction: dir, lang } }).then((r) => {
      setD(r);
      if (r && r.direction && r.direction !== dir) setDir(r.direction);
    }).catch(() => setMsg(["error", T("That didn't work just now. Please try again.")]));
  }, [kind, dir]);
  const make = async () => {
    setBusy(true);
    try {
      const r = await call("/funnels/save", { method: "POST", body: { funnel: d.funnel, lang } });
      setMsg([r.status, r.message]);
      if (r.status === "ok") onMade(r.id);
    } catch (e) { setMsg(["error", T("That didn't work just now. Please try again.")]); }
    setBusy(false);
  };
  return (
    <>
      <div className="funrow">
        <Seg label={T("Direction")} value={dir} onChange={setDir} options={d && d.long_only ? DIRS().slice(0, 1) : DIRS()} />
        {d && d.long_only ? <span className="m">{d.long_only}</span> : null}
      </div>
      {!d ? <div className="empty" style={{ height: 280 }}>{T("Loading…")}</div> : (
        <>
          {d.about && <p className="sub">{d.about}</p>}
          <p className="m"><b>{marketLabel(d.market)}</b> · {dir === "long" ? T("Long") : T("Short")} · <i>{T("Provided by MarketNavi")}</i> · {T("can't be changed or deleted")}</p>
          {d.status && <p className="m">{d.status}</p>}
          <p className="sub">{d.leave}</p>
          <ClassicComponent fn={funnelStages} css={funnelCss} data={d.board} onTrigger={() => {}} className="funboard" />
          <p className="sub">{NOTE()}</p>
          {d.copy && <p className="m">{T("You already have an unchanged copy: {name}.", { name: d.copy })}</p>}
          {d.limit === 0 ? <p className="m">{T("You can watch this funnel's Candidates and Flagged assets. Making your own funnel starts on Plus.")}</p>
            : d.count >= d.limit ? <p className="m">{T("Your plan includes {n} funnels of your own.", { n: d.limit })}</p> : null}
          {(d.limit > 0 || d.display !== "hide") && (
            <button type="button" className="primary" disabled={busy || d.count >= d.limit || !!d.held} onClick={make}
              title={d.held || T("Your copy runs for your account, with its own places and alerts. You can then change it, pause it or delete it; this provided one stays as it is.")}>
              <Icon n="copy" size={16} /> {T("Make my own copy")}</button>
          )}
          {d.held && <p className="m">{d.held}</p>}
        </>
      )}
      {msg && <p className={"note " + (msg[0] === "ok" ? "good" : "bad")}>{msg[1]}</p>}
    </>
  );
}

// Your own funnel: the working copy, changed here and on the stages board, saved when you choose.
function Editor({ id, count, limit, onSaved, onDeleted, opener }) {
  const [round, setRound] = useState(0);
  const [bad, setBad] = useState(null);
  const [saved, setSaved] = useState(null);
  const [f, setF] = useState(null);
  const [sc, setSc] = useState(null);
  const [restored, setRestored] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const [sure, setSure] = useState(false);
  const seq = useRef(0), now = useRef(null), justSaved = useRef(null);

  useEffect(() => {
    call("/funnels/open", { method: "POST", body: { key: id, lang } }).then((r) => {
      if (r.status !== "ok") { setMsg(["error", r.message]); return; }
      setSaved(r.saved);
      const sent = justSaved.current, kept = sent ? null : readDraft(id);
      justSaved.current = null;
      if (kept && kept.f && kept.f.stages) { setF(kept.f); setRestored(kept.at); } else setF(sent ? merged(sent, now.current, r.funnel) : r.funnel);       // typed while it was saving: kept
    }).catch(async (e) => setBad(await whyFailed(e)));
  }, [id, round]);

  useEffect(() => {                                         // check the working copy after each change
    if (!f || !saved) return;
    const n = ++seq.current;
    const timer = setTimeout(() => {
      call("/funnels/screen", { method: "POST", body: { funnel: f, saved, scope: id, lang } })
        .then((s) => { if (n === seq.current) setSc(s); }).catch(() => {});
    }, 250);
    writeDraft(id, JSON.stringify(f) === JSON.stringify({ ...saved, pool: saved.pool || {} }) ? null : f);
    return () => clearTimeout(timer);
  }, [f, saved]);

  // Changes are worked out by the service one after another, each on the funnel as it is by then; what was typed meanwhile stays (1 Jan 2027: a
  // change made while the last was still being worked out was lost).
  const turn = useRef(Promise.resolve());
  now.current = f;
  const put = (next) => { now.current = next; setF(next); };
  const apply = (action) => {
    setMsg(null);
    turn.current = turn.current.then(async () => {
      const sent = now.current;
      try {
        const r = await call("/funnels/apply", { method: "POST", body: { funnel: sent, action, lang } });
        if (r.goto) { window.location.hash = r.goto.slice(1); return; }
        if (r.problem) setMsg(["error", r.problem]);
        put(merged(sent, now.current, r.funnel));
      } catch (e) { setMsg(["error", T("That didn't work just now. Please try again.")]); }
    });
  };
  useEffect(() => {                                     // 🗺️ your own funnel on the map strip: by its stages' Sets
    if (!f) return;
    reportFocus({ kind: "funnel", id: null, name: f.name || "", up: (f.stages || []).map((st) => {
      const pv = st.set_source && st.set_source.provided;
      return (pv && mapId(pv)) || { name: st.label || "" };
    }) });
  }, [f]);
  const onTrigger = (name, value) => { if (name === "action") { try { apply(JSON.parse(value)); } catch (e) { /* not JSON */ } } };
  const set = (k, v) => put({ ...now.current, [k]: v });
  const alerts = (f && f.alerts) || { in_app: true, email: false };
  const setAlert = (k, v) => set("alerts", (() => { const a = { ...alerts, [k]: v }; if (!a.first_matches) delete a.first_matches; return a; })());
  const save = async (which) => {
    setBusy(true); setMsg(null);
    const sent = now.current;
    try {
      const body = which === "this" ? f : { ...(which === "mine" ? f : saved), id: null, name: `${(which === "mine" ? f : saved).name} (copy)`.slice(0, 80) };
      const r = await call("/funnels/save", { method: "POST", body: { funnel: body, lang } });
      setMsg([r.status, r.message]);
      if (r.status === "ok") {
        if (which !== "copy") { if (which === "this") justSaved.current = sent; writeDraft(id, null); setRestored(null); setRound((n) => n + 1); }     // opened again, as saved
        onSaved(r.id);
      }
    } catch (e) { setMsg(["error", T("That didn't work just now. Please try again.")]); }
    setBusy(false);
  };
  const del = async () => {
    setBusy(true);
    try {
      const r = await call("/funnels/delete", { method: "POST", body: { id, lang } });
      if (r.status === "ok") { writeDraft(id, null); onDeleted(); } else setMsg(["error", r.message]);
    } catch (e) { setMsg(["error", T("That didn't work just now. Please try again.")]); }
    setBusy(false);
  };

  if (!f && bad) return <Failed what={T("This funnel couldn't be read.")} why={bad} again={() => { setBad(null); setRound((n) => n + 1); }} />;
  if (!f) return msg ? <p className="note bad">{msg[1]}</p> : <div className="empty" style={{ height: 300 }}>{T("Loading…")}</div>;
  const market = f.market || "crypto";
  return (
    <>
      {restored && (
        <p className="note"><Icon n="clock-arrow-up" size={15} /> {T("Your unsaved changes from {when} are back.", { when: new Date(restored).toLocaleString() })} {T("Save to use them, or Discard changes to go back to the saved funnel.")}</p>
      )}
      {/* The funnel on the left (Open, Name and its bell), its options together on the right, labels in one column
          (10 Dec 2026). How alerts arrive, and whether a first run alerts, are in Settings › Alerts & email. */}
      <div className="funform">
        <div className="funcell">{opener}</div>
        <div className="funcell" />
        <p className="m funcell funsub">{sc ? <><b>{marketLabel(market)}</b> · {f.direction === "long" ? T("Long") : T("Short")} · <i>{sc.badge}</i>{sc.reviewed ? "" : T(" · not reviewed or tested by MarketNavi")}{sc.status ? <><br />{sc.status}</> : null}</> : null}</p>
        <div className="funcell fo4"><span className="m funlab" title={T("For every stage: provided Sets switch to their long or short version with it.")}>{T("Direction")}</span>
          <Seg label={T("Direction")} value={f.direction} onChange={(v) => v !== f.direction && apply({ op: "direction", direction: v })} options={sc && sc.long_only ? DIRS().slice(0, 1) : DIRS()} /></div>
        <label className="funcell fo3"><span className="m funlab">{T("Name")}</span>
          <input type="text" maxLength={80} value={f.name} onChange={(e) => set("name", e.target.value)} />
          <button type="button" className={"funbell" + (alerts.in_app !== false ? " lit" : "")} role="switch" aria-checked={alerts.in_app !== false}
            title={alerts.in_app !== false ? T("Alert me on new Candidates: on (tap to switch off)") : T("Alert me on new Candidates: off (tap to switch on)")}
            aria-label={T("Alert me on new Candidates")} onClick={(e) => { e.preventDefault(); setAlert("in_app", alerts.in_app === false); }}>
            <Icon n={alerts.in_app !== false ? "bell" : "bell-off"} size={18} /></button></label>
        <div className="funcell fo5"><span className="m funlab" title={T("Two in a row stops coins flickering in and out near a threshold (recommended). The last stage (the entry) always ends on its first No.")}>{sc ? sc.leave_words : ""}</span>
          <Seg label={sc ? sc.leave_words : ""} value={f.flicker === false ? "one" : "two"} onChange={(v) => set("flicker", v === "two")}
            options={[["two", T("after 2 No closes in a row")], ["one", T("on the first No")]]} /></div>
      </div>
      {sc && sc.earlier && (
        <button type="button" className="ghost bordered" onClick={() => apply({ op: "latest" })}
          title={T("MarketNavi's provided funnel has changed since you made your copy. This takes its stages; your name, pool and alerts stay. Then Save and activate: every asset starts again from the pool, quietly.")}>
          <Icon n="arrow-up-right" size={16} /> {T("⬆ Update to the latest provided version")}</button>
      )}
      {f.paused && <p className="m">{T("⏸ Paused: not checked until resumed on the Dynamic funnel page.")}</p>}
      <p className="sub">{T("Each stage checks one Set, only for the assets that hold every stage before it. The timeframe is **when the stage is checked**; the Set's readings keep their own timeframes. To change a threshold, edit a copy of the Set in Signal Sets, then pick it here.").replace(/\*\*/g, "")}</p>
      {msg && msg[0] !== "ok" && <p className="note bad">{msg[1]} {msg[0] === "changed" && <>
        <button type="button" className="linkish" onClick={() => { justSaved.current = null; writeDraft(id, null); setRestored(null); setMsg(null); setRound((n) => n + 1); }}>{T("Open the newer one")}</button>{" "}
        <button type="button" className="linkish" disabled={busy || count >= limit} onClick={() => save("mine")}>{T("Save mine as a copy")}</button></>}</p>}
      {sc ? <ClassicComponent fn={funnelStages} css={funnelCss} data={sc.board} onTrigger={onTrigger} className="funboard" /> : <div className="empty" style={{ height: 320 }}>{T("Loading…")}</div>}
      {sc && (
        <div className="funchecks">
          {sc.blocks.map((b, i) => <p key={"b" + i} className="note bad">{b}</p>)}
          {sc.warnings.map((w, i) => <p key={"w" + i} className="note warn">{w}</p>)}
          {sc.unchanged ? <p className="m">{T("No changes.")}</p>
            : <p className="m"><b>{T("If you save:")}</b> {sc.changes.join(" ")}{sc.reset ? " " + T(" Every asset starts again from the pool, quietly (no alerts for what already qualifies).").trim() : ""}</p>}
        </div>
      )}
      <div className="latacts">
        <button type="button" className="primary" disabled={busy || !sc || sc.blocks.length > 0 || sc.unchanged} onClick={() => save("this")}><Icon n="save" size={16} /> {T("Save and activate")}</button>
        <button type="button" className="ghost bordered" disabled={busy || !sc || sc.unchanged} onClick={() => { justSaved.current = null; writeDraft(id, null); setRestored(null); setF({ ...saved, pool: saved.pool || {} }); }}
          title={T("Discard changes")} aria-label={T("Discard changes")}><Icon n="undo-2" /></button>
        <button type="button" className="ghost bordered" disabled={busy || count >= limit} onClick={() => save("copy")}
          title={T("A copy to experiment with; this one keeps running.")} aria-label={T("Duplicate")}><Icon n="copy" /></button>
        {!sure ? <button type="button" className="ghost bordered icondanger" onClick={() => setSure(true)} title={T("Delete")} aria-label={T("Delete")}><Icon n="trash" /></button> : (
          <div className="latpop">
            <p className="m" style={{ margin: 0 }}>{T("The funnel and its places are deleted for good.")}</p>
            <div className="bar">
              <button type="button" className="danger-btn" disabled={busy} onClick={del}>{T('Delete “{saved_name}”', { saved_name: saved.name })}</button>
              <button type="button" className="ghost" onClick={() => setSure(false)}>{T("Cancel")}</button>
            </div>
          </div>
        )}
      </div>
      {msg && msg[0] === "ok" && <p className="note good">{msg[1]}</p>}
    </>
  );
}
