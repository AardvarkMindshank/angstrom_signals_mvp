import React, { useRef } from "react";
import { T } from "../lib/i18n.js";

// ⠿ A list whose rows move by dragging their handle (10 Dec 2026), the same way as a Group's rules and a funnel's
// stages: mouse, pen or finger (only the handle starts a drag, so the rest of a row still scrolls the page), or the
// arrow keys on a focused handle. The other rows slide apart to show where it will land.
//   items: [{key, label}]   onMove(from, to)   extra(item): anything after the label (e.g. a remove button)
export default function DragList({ items, onMove, extra, name }) {
  const box = useRef(null);
  const start = (e, from) => {
    e.preventDefault();
    const h = e.currentTarget;
    h.setPointerCapture(e.pointerId);
    const rows = [...box.current.querySelectorAll(":scope > li")];
    const mids = rows.map((x) => { const b = x.getBoundingClientRect(); return b.top + b.height / 2; });
    const row = rows[from], gap = rows.length > 1 ? rows[1].getBoundingClientRect().top - rows[0].getBoundingClientRect().bottom : 0;
    const startY = e.clientY;
    let to = from;
    row.classList.add("dragging");
    const move = (ev) => {
      const dy = ev.clientY - startY;
      row.style.transform = `translateY(${dy}px)`;
      const y = mids[from] + dy;
      to = mids.filter((m, i) => i !== from && m < y).length;
      rows.forEach((x, i) => {
        if (i === from) return;
        const shift = from < to && i > from && i <= to ? -1 : from > to && i < from && i >= to ? 1 : 0;
        x.style.transform = shift ? `translateY(${shift * (row.offsetHeight + gap)}px)` : "";
      });
    };
    const up = () => {
      h.removeEventListener("pointermove", move); h.removeEventListener("pointerup", up); h.removeEventListener("pointercancel", up);
      rows.forEach((x) => { x.style.transform = ""; }); row.classList.remove("dragging");
      if (to !== from) onMove(from, to);
    };
    h.addEventListener("pointermove", move); h.addEventListener("pointerup", up); h.addEventListener("pointercancel", up);
  };
  const key = (e, from) => {
    const to = e.key === "ArrowUp" ? from - 1 : e.key === "ArrowDown" ? from + 1 : -1;
    if (to < 0 || to >= items.length) return;
    e.preventDefault(); onMove(from, to);
  };
  return (
    <ol className="draglist" ref={box} aria-label={name}>
      {items.map((it, i) => (
        <li key={it.key}>
          <span className="grip" role="button" tabIndex={0} title={T("Drag to move it earlier or later")} aria-label={T("Drag to move {name}", { name: it.label })}
            onPointerDown={(e) => start(e, i)} onKeyDown={(e) => key(e, i)}>⠿</span>
          <span className="dl">{it.label}</span>
          {extra && extra(it)}
        </li>
      ))}
    </ol>
  );
}
