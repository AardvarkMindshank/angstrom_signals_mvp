import React, { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";
import { T } from "../lib/i18n.js";

// 🔎 The filter above a table (29 Nov 2026, the Trade Log's tables; the same look and keys as the Signals table's):
// a box for names, several at once with commas, quick toggles beside it, Reset and "n of total". "/" jumps to the box.
// What was typed and toggled is kept for this browser tab (sessionStorage), per table.
export const bare = (x) => String(x || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
export const termsOf = (q) => String(q || "").split(",").map((x) => bare(x).trim()).filter(Boolean);

export function useTableFilter(key) {
  const saved = () => { try { return JSON.parse(sessionStorage.getItem(key)) || {}; } catch (e) { return {}; } };
  const [q, setQ] = useState(() => saved().q || "");
  const [quick, setQuick] = useState(() => saved().quick || {});
  const keep = (nq, nk) => { try { sessionStorage.setItem(key, JSON.stringify({ q: nq, quick: nk })); } catch (e) { /* private window */ } };
  return {
    q, quick,
    type: (v) => { setQ(v); keep(v, quick); },
    toggle: (k, other) => { const next = { ...quick, [k]: !quick[k] }; if (other) next[other] = false; setQuick(next); keep(q, next); },
    reset: () => { setQ(""); setQuick({}); keep("", {}); },
    on: termsOf(q).length > 0 || Object.values(quick).some(Boolean),
  };
}

export default function TableFilter({ f, quicks, placeholder, count }) {
  const box = useRef(null);
  useEffect(() => {
    const key = (e) => {
      if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target; if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
      if (box.current) { e.preventDefault(); box.current.focus(); box.current.select(); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  return (
    <form className="tfilter" role="search" onSubmit={(e) => { e.preventDefault(); box.current && box.current.blur(); }}>
      <span className="tfbox"><Icon n="search" size={16} />
        <input ref={box} type="search" value={f.q} onChange={(e) => f.type(e.target.value)} placeholder={placeholder} aria-label={placeholder}
          enterKeyHint="search" autoComplete="off" />
        <kbd className="tfkey" title={T("Press / to jump here")}>/</kbd>
      </span>
      {f.on && <button type="button" className="ghost sm" onClick={f.reset}><Icon n="x" size={14} /> {T("Reset")}</button>}
      {f.on && count && <span className="m">{count}</span>}
      {quicks && quicks.length > 0 && (
        <div className="chips tfchips" role="group" aria-label={T("Quick filters")}>
          {quicks.map(([k, name, tip, , other]) => <button key={k} type="button" className={f.quick[k] ? "on" : ""} aria-pressed={!!f.quick[k]} title={tip} onClick={() => f.toggle(k, other)}>{name}</button>)}
        </div>
      )}
    </form>
  );
}

// The same text, waited on while typing, for a filter that asks the database (so not on every key press).
export function useSettled(value, ms = 350) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}
