import React, { useEffect, useRef, useState } from "react";
import { Logo } from "./Search.jsx";
import { Rock } from "./Rock.jsx";
import Icon from "./Icon.jsx";
import { logos } from "../lib/assets.js";

// 📱 Scrolled sideways, a table's asset column folds with the scroll itself, as in eToro's app (29 Nov 2026): --fold
// follows how far the box is scrolled (0 at home, 1 from 90 px), set straight on the box each frame (no re-render).
// The look is in style.css ("table.foldt"). Use: const slide = useFold(); <div className="tscroll" onScroll={slide}>
// <table className="t foldt"> with the first cell of each row <td className="sticky"><FoldName … /></td>.
export function useFold() {
  const frame = useRef(0);
  return (e) => {
    const el = e.currentTarget;
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      const p = Math.min(1, Math.max(0, el.scrollLeft / 90));
      el.style.setProperty("--fold", p.toFixed(3));
      el.classList.toggle("folded", p > 0.5);
    });
  };
}

// The ticker out of a name like "Siemens (SIE.DE)", else the name itself.
export const tickerOf = (name, symbol) => symbol || (/\(([^()]+)\)\s*$/.exec(name || "") || [])[1] || name || "";

// The asset cell's inside: logo, then the full name that turns into the ticker as the column folds.
export function FoldName({ name, ticker, logo, icon, href, title, rock, held, children }) {
  const inner = <><b className="afull">{name}</b><b className="atick">{tickerOf(name, ticker)}</b></>;
  const lg = <Logo a={{ symbol: ticker || name, icon }} src={logo} size={24} />;
  return (
    <span className="aname">
      {/* 🪨 the asset's own central bank decides within the next trading day (16 Dec 2026): a badge on the logo's
          corner, so the name and the +/− button never move */}
      {/* 💼 an asset you hold (20 Dec 2026): a briefcase badge on the logo's other corner, so nothing moves */}
      {/* the logo opens the asset page too (Angus, 21 Dec 2026): folded, the logo is most of what shows */}
      {(rock || held ? (x) => <span className="lgw" title={[rock, held].filter(Boolean).join("\n")}>{x}{rock && <span className="rockbadge"><Rock size={9} /></span>}
        {held && <span className="heldbadge"><Icon n="briefcase" size={9} /></span>}</span> : (x) => x)(href ? <a className="alogoa" href={href} tabIndex={-1} aria-hidden="true">{lg}</a> : lg)}
      {href ? <a href={href} title={title || name}>{inner}</a> : <span className="atxt" title={title || name}>{inner}</span>}
      {children}
    </span>
  );
}

// The logos for the asset keys on screen, fetched once per new set (a missing one shows the letter instead).
export function useLogos(keys) {
  const [got, setGot] = useState({});
  const sig = [...new Set(keys.filter(Boolean))].sort().join(",");
  useEffect(() => {
    if (!sig) return;
    let live = true;
    logos(sig.split(",")).then((m) => { if (live) setGot((g) => ({ ...g, ...m })); }).catch(() => {});
    return () => { live = false; };
  }, [sig]);
  return got;
}
