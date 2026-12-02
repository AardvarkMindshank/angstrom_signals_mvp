import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { T } from "../../lib/i18n.js";

// 〰️ The waves on a phone (2 Dec 2026, a trial): the lane names stay pinned on the left as text, like the tables'
// first column, while the curves (drawn wider, without names: tides_view.waves(phone=True)) scroll under them. Opens
// on the latest days. "Whole timeline" switches to the squeezed full picture; the phone remembers the choice.

const KEY = "ang-waves-whole";
const read = () => { try { return localStorage.getItem(KEY) === "1"; } catch { return false; } };

function usePhone() {
  const q = "(max-width: 640px)";
  const [on, setOn] = useState(() => typeof window !== "undefined" && window.matchMedia(q).matches);
  useEffect(() => {
    const m = window.matchMedia(q);
    const f = () => setOn(m.matches);
    m.addEventListener("change", f);
    return () => m.removeEventListener("change", f);
  }, []);
  return on;
}

export default function Waves({ full, phone, lanes, alt }) {
  const isPhone = usePhone();
  const [whole, setWhole] = useState(read);
  const box = useRef(null);
  useLayoutEffect(() => {                                  // open on the latest days
    const el = box.current;
    if (el) el.scrollLeft = el.scrollWidth;
  }, [phone, whole, isPhone]);
  if (!full) return null;
  if (!isPhone || !phone || !lanes) return <img className="twaves" src={full} alt={alt} />;
  const flip = () => { const v = !whole; setWhole(v); try { localStorage.setItem(KEY, v ? "1" : "0"); } catch { /* private mode */ } };
  return (
    <div className="wvp">
      <button type="button" className="wvtoggle" onClick={flip} aria-pressed={whole}>
        <Icon n={whole ? "move-horizontal" : "maximize-2"} size={14} /> {whole ? T("Swipe through time") : T("Whole timeline")}
      </button>
      {whole ? <img className="twaves" src={full} alt={alt} /> : (
        <div className="wvscroll" ref={box}>
          <div className="wvnames" style={{ height: lanes.height }}>
            {lanes.rows.map((r) => (
              <div key={r.y} className={"wvname" + (r.bold ? " b" : "")} style={{ top: r.y - (r.bold ? 15 : 13) }}>
                <span>{r.name}</span>
                <small style={{ color: r.tone }}>{r.state}</small>
              </div>
            ))}
          </div>
          <img className="wvcurves" src={phone} alt={alt} style={{ height: lanes.height }} />
        </div>
      )}
    </div>
  );
}
