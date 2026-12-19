"""
🔎 Prism Scan board (build stage 7): saved Sets and Watchlist on the left, the account's Prism Scans on the right,
each a collapsible card with Play, past moment, pause, duplicate and delete.

The board only draws and reports what was pressed: every press is sent to Python as one action
({op, scan, ...}, with a fresh nonce), Python checks it, writes through `prism_put_scan` and redraws. Which cards are
open is remembered in the browser for the session. Data comes from prism_board.py.
"""

from __future__ import annotations

import canvas_tiles
import i18n
import lattice_component

CSS = lattice_component.CSS + """
.lat select.runpick{width:8.5em;min-height:44px;text-overflow:ellipsis}

.lat .chip .nm>.cttiles{display:flex;width:100% !important;height:auto !important;aspect-ratio:212/92;margin-bottom:6px}
.lat .chip .nm>.cttiles.grid{display:grid}
.lat.prism .pv{display:inline-flex;gap:2px;margin-left:6px;font-size:13px;vertical-align:middle}
.lat.prism .pv span{cursor:help}
.lat.prism .ev{margin-left:6px;font-size:13px;opacity:.75;cursor:help}
.lat.prism .chip.focus{outline:2px solid #2563eb;outline-offset:1px}
.lat .chip.misfit .nm>*:not(.why){opacity:.5}
.lat .chip .why{color:var(--bad-ink,#7e1f28);font-size:12.5px;line-height:1.35;margin-top:4px}
.lat .chip button.sq.ban{color:var(--grey,#8a94a3);border-color:rgba(127,127,127,.25);cursor:help}
.lat.prism details.inside{margin-top:4px;font-size:12px}
.lat.prism details.inside>summary{cursor:pointer;opacity:.8}
.lat.prism details.inside .part{margin:6px 0 0;padding-left:8px;border-left:2px solid rgba(127,127,127,.3)}
.lat.prism details.inside .sig{opacity:.85}
.lat.prism details.inside .dec{border-left-color:#2563eb}
.lat.prism details.inside button{margin-top:8px}
.lat.prism details.inside.scan{font-size:13px;margin:0 0 10px;padding:8px 10px;border:1px solid rgba(127,127,127,.3);border-radius:8px}
.lat.prism .armed{margin-left:6px;font-size:12px;padding:0 5px;border-radius:8px;background:#ede9fe;color:#5b21b6;cursor:help;white-space:nowrap}
.lat.prism .line{font-size:12px;opacity:.8;margin-top:2px}
.lat.prism .more{font-size:12px;margin-top:2px}
.lat.prism .more summary{cursor:pointer;opacity:.75;min-height:24px;list-style:none}
.lat.prism .more summary::-webkit-details-marker{display:none}
.lat.prism .more p{margin:4px 0}
.lat.prism .wf{margin:8px 0 2px;padding:4px 8px;border-left:3px solid rgba(127,127,127,.35)}
.lat.prism .wf summary{cursor:pointer;min-height:24px;list-style:none}
.lat.prism .wf summary::-webkit-details-marker{display:none}
.lat.prism .wf[open]{display:grid;gap:3px}
.lat.prism .more[open] .m,.lat.prism .more:not([open]) .l{display:none}
.lat.prism .hstrip{margin:6px 0 10px}
.lat.prism .hstrip .hrow{display:flex;align-items:center;gap:8px;padding:3px 0;cursor:pointer;border-radius:6px}
.lat.prism .hstrip .hrow:hover{background:rgba(127,127,127,.1)}
.lat.prism .hstrip .hname{flex:0 0 7.5em;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lat.prism .hstrip svg{flex:1 1 auto;height:16px;min-width:0;border-radius:3px;background:rgba(127,127,127,.12)}
.lat.prism .hstrip .hax{display:flex;justify-content:space-between;font-size:11px;opacity:.7;margin-left:calc(7.5em + 8px)}
.lat.prism .hseg{display:inline-flex;gap:4px;margin-left:auto}
.lat.prism .hseg button{min-height:28px;padding:2px 8px;font-size:12px}
.lat.prism .hseg button.on{border-color:#0f766e;background:rgba(15,118,110,.12);color:inherit;font-weight:600}
.lat.prism button.hist.on{border-color:#0f766e;background:rgba(15,118,110,.12)}
.lat.prism .pvf{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0 6px}
.lat.prism .pvf button{min-width:36px;min-height:32px;padding:2px 6px;font-size:15px;border-radius:8px;
  border:1px solid rgba(127,127,127,.35);background:transparent;cursor:pointer}
.lat.prism .pvf button.on{border-color:#0f766e;background:rgba(15,118,110,.12)}
.lat.prism .scans{display:flex;flex-direction:column;gap:10px}
.lat.prism .scan{border:1px solid rgba(127,127,127,.3);border-radius:12px;background:rgba(127,127,127,.05);
  padding:8px 12px;display:flex;flex-direction:column;gap:8px}
.lat.prism .scan.sel{border-color:#0f766e;box-shadow:0 0 0 1px #0f766e inset}
.lat.prism .scan.paused{opacity:.75}
.lat.prism .scan.over{background:rgba(15,118,110,.08);border-color:#0f766e}
.lat.prism .head{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.lat.prism .head .nm{font-weight:700;font-size:15px}
.lat.prism .chev{width:36px;padding:0;border:0}
.lat.prism .chev svg{transition:transform .15s}
.lat.prism .chev.open svg{transform:rotate(90deg)}
.lat.prism .sum{display:flex;flex-wrap:wrap;align-items:center;gap:10px;flex:1 1 280px;min-width:0}
.lat.prism .y{color:#059669;font-weight:600}.lat.prism .n{color:#ea580c;font-weight:600}
.lat.prism .u{opacity:.8;font-weight:600}
.lat.prism .up{color:#059669;font-weight:600}.lat.prism .dn{color:#c8414b;font-weight:600}
.lat.prism tr.tap{cursor:pointer}.lat.prism tr.tap:hover td{background:var(--ang-hover,#f7f8fa)}
.lat.prism tr.sides td{font-size:.92em;padding-top:0;border-top:0}.lat.prism tr.sides p{margin:2px 0}
.lat.prism .runset select{min-height:36px}
@media (pointer:coarse){.lat.prism .runset select{min-height:44px}}
.lat.prism .dots{display:inline-flex;gap:3px;align-items:center}
.lat.prism .dot{width:8px;height:8px;border-radius:999px;background:#9ca3af}
.lat.prism .dot.yes{background:#10b981}.lat.prism .dot.no{background:#f97316}
.lat.prism .dot.failed{background:transparent;border:2px solid #dc2626;width:8px;height:8px}
.lat.prism .ctl{display:flex;gap:6px;margin-left:auto}
.lat.prism .head{flex-wrap:wrap;row-gap:6px}
.lat.prism .chevsp{width:32px;flex:none}
.lat.prism .nmb{display:flex;flex-direction:column;gap:2px;width:212px;flex:none;min-width:0}
.lat.prism .head>button.chev,.lat.prism .chevsp{width:32px;min-width:32px;flex:none}
.lat.prism .ctl{align-items:center}.lat.prism .ctl button{width:38px}
.lat.prism .nmt{display:flex;align-items:center;gap:6px;flex-wrap:nowrap;min-width:0}
.lat.prism .nmt .nm{white-space:normal;overflow-wrap:anywhere;min-width:0;flex:0 1 auto}.lat.prism .nmt>*:not(.nm){flex:none}
.lat.prism .scanning{font-size:12px;color:#9ca3af}
.lat.prism .lk{display:inline-flex;align-items:center;color:#6b7280}
.lat.prism button.bell{width:32px;height:32px;min-height:32px;padding:0;display:inline-flex;align-items:center;justify-content:center;
  border-radius:8px;border:1px solid rgba(127,127,127,.35);background:transparent;color:#9ca3af}
.lat.prism button.bell.lit{color:#a8780f;background:#fdf6e3;border-color:#ecd9a6}
.lat.prism .figs{display:flex;align-items:center;gap:2px;flex:none}
.lat.prism .fig{display:inline-flex;flex-direction:column;align-items:center;gap:1px}
.lat.prism .fig.y,.lat.prism .fig.n{width:38px}.lat.prism .fig.u{width:58px}.lat.prism .fig.r{width:132px}.lat.prism .fig.t{width:96px}
.lat.prism .fh{font-size:11px;font-weight:600;color:#9ca3af;white-space:nowrap}
.lat.prism .fv{font-size:15px;font-weight:700;height:20px;display:flex;align-items:center;white-space:nowrap}
.lat.prism .fig.y .fv{color:#14866d}.lat.prism .fig.n .fv{color:#c8414b}
.lat.prism .fig.t .fv{font-size:13px;font-weight:500}
.lat.prism .nx{display:inline-flex;align-items:center;gap:3px}.lat.prism .nx svg{width:13px;height:13px}
.lat.prism .rdots{display:inline-flex;align-items:center;gap:1px}
.lat.prism .rcell{width:12px;height:14px;display:inline-flex;align-items:center;justify-content:center}
.lat.prism .rdot{display:block;width:9px;height:9px;border-radius:50%;background:#9ca3af}
.lat.prism .rdot.yes{background:#14866d}.lat.prism .rdot.no{background:#c8414b}
.lat.prism .rcell.last .rdot{width:11px;height:11px;box-shadow:0 0 0 2px #fff,0 0 0 3.5px #9ca3af}
.lat.prism .rcell svg{width:9px;height:9px;display:block}.lat.prism .rcell.last svg{width:11px;height:11px}
.lat.prism .rcell svg path{stroke:#c8414b;stroke-width:2.4;stroke-linecap:round;fill:none}
.lat.prism details.sfold{margin:6px 0 10px}
.lat.prism details.sfold>summary{cursor:pointer;display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid rgba(127,127,127,.25);margin-bottom:8px;flex-wrap:wrap}
.lat.prism details.sfold>summary .muted{margin-left:auto;font-size:12px}
.lat.prism .scan.provided{margin-bottom:8px}
@media (max-width:900px){.lat.prism .head{flex-wrap:wrap}.lat.prism .nmb{width:auto;flex:1 1 160px}.lat.prism .figs{order:5;width:100%;justify-content:space-between}
  .lat.prism .head>.ctl{order:6}.lat.prism .fig.r,.lat.prism .fig.t,.lat.prism .fig.u{width:auto}.lat.prism .fig.y,.lat.prism .fig.n{width:30px}
  .lat.prism .chevsp{display:none}}
.lat.prism .ctl button{width:40px;padding:0;display:inline-flex;align-items:center;justify-content:center;color:#fff;
  border:1px solid #4a6a95;border-radius:8px;background:linear-gradient(180deg,#86a5cc,#557aa6);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 1px 2px rgba(0,0,0,.18)}
.lat.prism .ctl button:hover{background:linear-gradient(180deg,#7898c2,#486d9b);color:#fff}
.lat.prism .ctl button.del{border-color:#b91c1c;background:linear-gradient(180deg,#ef6b6b,#c62828)}
.lat.prism .ctl button.del:hover{background:linear-gradient(180deg,#e35d5d,#b42020)}
.lat.prism .ctl button.del.arm,.lat.prism .ctl button.cancel{width:auto;padding:0 10px}
.lat.prism .ctl .ask{display:inline-flex;align-items:center;gap:6px}.lat.prism .ctl .ask .q{font-weight:600;color:#c2333f}
.lat.prism .pill{font-size:12px;padding:2px 8px;border-radius:999px;border:1px solid rgba(127,127,127,.45)}
.lat.prism .pill.upd{border-color:#d97706;color:#b45309;cursor:pointer;background:transparent;min-height:0}
.lat.prism .body{border-top:1px solid rgba(127,127,127,.25);padding:8px 0 4px 44px;display:flex;flex-direction:column;gap:10px}
.lat.prism .row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.lat.prism .row > b{min-width:70px}
.lat.prism .achip{display:inline-flex;align-items:center;gap:4px;padding:2px 4px 2px 10px;border-radius:999px;
  border:1px solid rgba(127,127,127,.4)}
.lat.prism .achip.grp{border-color:#0f766e}
.lat.prism .achip button{min-height:26px;width:26px;padding:0;border:0}
.lat.prism table{border-collapse:collapse;width:100%}
.lat.prism td,.lat.prism th{text-align:left;padding:4px 8px 4px 0;vertical-align:top;border-bottom:1px solid rgba(127,127,127,.15)}
.lat.prism th{font-weight:600;font-size:12px;opacity:.75}
.lat.prism .grpchip{display:inline-flex;align-items:center;gap:6px;padding:4px 4px 4px 10px;border-radius:999px;
  border:1px solid #0f766e;margin:0 4px 4px 0;cursor:grab}
.lat.prism .grpchip button{min-height:28px;width:28px;padding:0}
.lat.prism .newdrop{min-height:0;padding:12px}
@media (max-width:640px){.lat.prism .body{padding-left:0}.lat.prism .ctl{margin-left:0;width:100%}
  .lat.prism .ctl button{flex:1 1 0;width:auto;min-height:44px}}
/* phones and narrow windows (19 Dec QA and UI review), scan cards only (not the built-in rows): the bin top-right of the
   card with the bell just left of it, both on the first row; Delete? / Cancel opens there; the name gets its own row;
   the action buttons and the figures in fixed columns, lined up card to card */
@media (max-width:900px){
  .lat.prism .scan:not(.provided)>.head{position:relative}
  .lat.prism .scan:not(.provided)>.head>.ctl{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));margin-left:0;width:100%}
  .lat.prism .scan:not(.provided)>.head>.ctl>button{width:auto;min-height:44px}
  .lat.prism .scan:not(.provided)>.head>.ctl>button.del{position:absolute;top:0;right:0;width:44px}
  .lat.prism .scan:not(.provided)>.head>.ctl>.ask{position:absolute;top:0;left:40px;right:0;z-index:2;display:flex;
    justify-content:flex-end;background:var(--ang-surface,#fff);border-radius:8px}
  .lat.prism .scan:not(.provided)>.head>.ctl>.ask button{flex:none}
  .lat.prism .scan:not(.provided) .nmt button.bell{position:absolute;top:0;right:52px}
  .lat.prism .scan:not(.provided) .nmb{flex:1 1 100%}.lat.prism .scan:not(.provided) .nmt{flex-wrap:wrap}
  .lat.prism .scan:not(.provided) .figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));row-gap:4px;width:100%}
  .lat.prism .scan:not(.provided) .fig{width:auto}
  .lat.prism .scan:not(.provided) .fig.t{grid-column:1/-1;align-items:flex-start}}
@media (max-width:360px){.lat.prism .scan:not(.provided)>.head>.ctl{grid-template-columns:repeat(3,minmax(0,1fr))}}
"""

SET_LIBRARY_JS = r"""
  // The saved-Set list shared by Radar and the funnel stages: filter, perspective icons, "Provided by Angstrom
  // Signals" folded, then Your Sets. Each chip drags as {type: "set", key} and has a + button.
  // opts: sets, perspectives, showProvided, focus, title, hint, empty, addTitle(s), onAdd(s), addDisabled(s),
  // onOpen(s), mem (an object kept on window for the session: filter text, icon filter, folded state).
  // Shared by the Saved Sets list and the scan cards (a scan's 🔍 Look inside), so it sits outside setLibrary: inside
  // it, a scan card could not reach it and the board stopped drawing (16 Nov 2026).
  function insideBlock(s, onOpen) {   // 🔍 the building blocks: Groups (signals, labels), single signals, the decision
    const b = el("details", "inside");
    const sm = el("summary", "", T("🔍 Look inside"));
    sm.title = T("The Groups and signals this Set is made of, and when it says Yes");
    b.appendChild(sm);
    const x = s.inside;
    (x.groups || []).forEach((g) => {
      const p = el("div", "part");
      p.appendChild(el("b", "", T("Group · {name}", {name: g.name})));
      if (g.labels && g.labels.length) p.appendChild(el("div", "muted", T("Labels: {labels}", {labels: g.labels.join(", ")})));
      (g.signals || []).forEach((t) => p.appendChild(el("div", "sig", "• " + t)));
      b.appendChild(p);
    });
    (x.signals || []).forEach((t) => {
      const p = el("div", "part");
      p.appendChild(el("b", "", T("Signal · {name}", {name: t.name})));
      if (t.settings) p.appendChild(el("div", "muted", T("Settings: {settings}", {settings: t.settings})));
      b.appendChild(p);
    });
    if (x.decision) b.appendChild(el("div", "part dec", x.decision));
    if (s.open) {
      const go = button(T("Open in Signal Sets"),       // a provided Set opens there as your own copy
        s.open === "copy" ? T("Opens a copy in Signal Sets that you can change and save as your own")
                          : T("Opens this Set in Signal Sets"), () => onOpen(s));
      b.appendChild(go);
    }
    b.addEventListener("click", (e) => e.stopPropagation());
    return b;
  }
  function setLibrary(libCol, opts) {
    const M = opts.mem;
    libCol.appendChild(el("h3", "", opts.title || T("Saved Sets")));
    libCol.appendChild(el("div", "muted", opts.hint || ""));
  const fs = el("input", "wide"); fs.placeholder = T("Filter Sets"); fs.setAttribute("aria-label", T("Filter Sets")); fs.value = M.q || "";
  libCol.appendChild(fs);
  // The family filter (10 Dec 2026) sits under the list's title ("Provided by MarketNavi · n"): seven small family
  // tiles; a Set shows under a family when it looks at that family's signals.
  const famOf = (s) => {
    const out = [];
    (s.tiles || []).forEach((t) => { const f = CT.fam[t]; if (f && out.indexOf(f) < 0) out.push(f); });
    (s.icons || []).forEach((p) => { const f = CT.perspective[p.key]; if (f && out.indexOf(f) < 0) out.push(f); });
    return out;
  };
  const famFilter = () => ctFamilyFilter(M.fam || "", (f) => { M.fam = f; drawSets(); }, opts.familyNames);
  const setList = el("div", "");
  libCol.appendChild(setList);
  function planTag(item) {             // a small PLUS or PRO label, only on what this account's plan doesn't include
    if (!item.locked || !item.tag) return null;
    const g = el("span", "ptag", item.tag);
    g.style.background = item.tag_colour || "#7c3aed";
    g.title = item.tag_hover || ""; g.setAttribute("aria-label", item.tag_hover || item.tag);
    return g;
  }
  // A Set the board says can't work here (s.misfit, e.g. "Not for Forex: needs volume"; 12 Dec 2026): the card stays,
  // dimmed, with the reason in red text and the "not available" icon in the + button's place. It can still be
  // dragged, so the stage it is dropped on can say why it is refused.
  function misfitChip(c, nm, s, plus) {
      if (!s.misfit) return plus;
      c.classList.add("misfit");
      nm.appendChild(el("div", "why", s.misfit));
      const ban = button("", s.misfit, () => {}, "sq ban");
      ban.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><path d="m4.9 4.9 14.2 14.2"></path></svg>'));
      return ban;
  }
  function dragInfo(s) {
      window.__dragSet = {key: s.key, misfit: s.misfit || ""};
  }
  function setChip(s) {
      const c = el("div", "chip" + (s.locked ? " locked" : ""));
      c.draggable = !s.locked;
      if (!s.locked) c.addEventListener("dragstart", (e) => { dragInfo(s); e.dataTransfer.setData("text/plain", JSON.stringify({type: "set", key: s.key})); });
      c.addEventListener("dragend", () => { window.__dragSet = null; });
      const nm = el("div", "nm" + (s.locked ? " dim" : ""));
      if ((s.tiles || []).length) nm.appendChild(ctTiles(s.tiles, 212, 92));      // its signals' pictures, on top
      const title = el("div", "sname", s.name);
      if (s.evidence) { const ev = el("span", "ev", s.evidence.icon); ev.title = s.evidence.hover; ev.setAttribute("aria-label", s.evidence.hover); title.appendChild(ev); }
      nm.appendChild(title);
      if (s.line) nm.appendChild(el("div", "line", s.line));
      if (s.more) {
        const d = el("details", "more");
        const sm = el("summary", "");
        sm.appendChild(el("span", "m", T("more…"))); sm.appendChild(el("span", "l", T("less…")));
        d.appendChild(sm);
        [[T("What it measures"), s.more.measures], [T("Why traders watch it"), s.more.why], [T("What it doesn't prove"), s.more.not_proven]]
          .forEach(([h, t]) => { const p = el("p", ""); const b = el("b", "", h + ": "); p.appendChild(b); p.appendChild(document.createTextNode(t)); d.appendChild(p); });
        if (s.followed) d.appendChild(followedBlock(s.followed, s.evidence && s.evidence.icon));
        d.addEventListener("click", (e) => e.stopPropagation());
        nm.appendChild(d);
      }
      if (s.followed && !s.more) nm.appendChild(followedBlock(s.followed, s.evidence && s.evidence.icon));
      if (s.key && s.key === (opts.focus || {}).key) {
        c.classList.add("focus");
        const more = nm.querySelector("details.more");
        if (more) more.open = true;
        const token = opts.focus.token;
        if (M.focusToken !== token) {          // scroll to it once per Open in Canvas
          M.focusToken = token;
          window.setTimeout(() => c.scrollIntoView({behavior: "smooth", block: "center"}), 700);
        }
      }
      if (s.inside) nm.appendChild(insideBlock(s, opts.onOpen));
      if (!s.provided) nm.appendChild(el("div", "muted", s.meta));
      c.appendChild(nm);
      const tg = planTag(s);
      if (tg) c.appendChild(tg);
      let plus = button("+", opts.addTitle(s), () => opts.onAdd(s), "sq");
      if (s.locked || (opts.addDisabled && opts.addDisabled(s))) plus.disabled = true;
      plus = misfitChip(c, nm, s, plus);
      c.appendChild(plus);
      return c;
  }
  // One card for a trading idea: long/short twins and timeframe versions are options on the card, and the option
  // picked decides which provided Set a drag or + hands over (set_cards.py).
  function cardChip(card, bySet) {
      M.opt = M.opt || {};
      const o = M.opt[card.id] || {dir: card.dirs[0] || "", tf: card.tfs.indexOf("1d") >= 0 ? "1d" : (card.tfs[0] || "")};
      const member = card.members.find((m) => m.dir === o.dir && m.tf === o.tf)
        || card.members.find((m) => m.dir === o.dir) || card.members[0];
      const s = bySet[member.key] || {key: member.key, name: card.name};
      const c = el("div", "chip card" + (card.locked ? " locked" : ""));
      c.draggable = !card.locked;
      if (!card.locked) c.addEventListener("dragstart", (e) => { dragInfo(s); e.dataTransfer.setData("text/plain", JSON.stringify({type: "set", key: member.key})); });
      c.addEventListener("dragend", () => { window.__dragSet = null; });
      const nm = el("div", "nm");
      if ((s.tiles || []).length) nm.appendChild(ctTiles(s.tiles, 212, 92));      // its signals' pictures, on top
      const top = el("div", (card.locked ? "dim " : "") + "sname", card.name);
      const ev = s.evidence;
      if (ev) { const x = el("span", "ev", ev.icon); x.title = ev.hover; x.setAttribute("aria-label", ev.hover); top.appendChild(x); }
      nm.appendChild(top);
      const body = el("div", card.locked ? "dim" : "");
      if (card.line) body.appendChild(el("div", "line", card.line));
      // 19 Dec 2026 (settings model): one Set per card; direction and chart are chosen where the Set runs (the scan
      // row, the funnel stage), so the card only says what it offers.
      if (card.members.length === 1 && (card.dirs.length || card.tfs.length)) {
        const offer = [card.dirs.length ? T("▲ Long or ▼ Short") : T("No direction: a filter"),
                       card.tfs.length > 1 ? T("charts {list}", {list: card.tfs.map((x) => x.toUpperCase()).join(", ")})
                                           : T("{chart} chart", {chart: (card.tfs[0] || "1d").toUpperCase()})];
        body.appendChild(el("div", "line muted", offer.join(" · ")));
      }
      if (!opts.noOptions && card.members.length > 1 && (card.dirs.length > 1 || card.tfs.length > 1)) {
        const row = el("div", "opts");
        const seg = (items, now, pick, label) => {
          const g = el("div", "seg"); g.setAttribute("role", "group"); g.setAttribute("aria-label", label);
          items.forEach(([v, text]) => {
            const b = button(text, "", () => { pick(v); drawSets(); });
            if (v === now) { b.classList.add("on"); b.setAttribute("aria-pressed", "true"); }
            b.disabled = !!card.locked;
            g.appendChild(b);
          });
          row.appendChild(g);
        };
        if (card.dirs.length > 1) seg(card.dirs.map((d) => [d, d === "long" ? T("▲ Long") : T("▼ Short")]), o.dir,
          (v) => { M.opt[card.id] = Object.assign({}, o, {dir: v}); }, T("Direction"));
        if (card.tfs.length > 1) seg(card.tfs.map((tf) => [tf, (card.members.find((m) => m.tf === tf) || {}).tf_label || tf]), o.tf,
          (v) => { M.opt[card.id] = Object.assign({}, o, {tf: v}); }, T("Timeframe"));
        body.appendChild(row);
      }
      if (s.more) {
        const d = el("details", "more");
        const sm = el("summary", "");
        sm.appendChild(el("span", "m", T("more…"))); sm.appendChild(el("span", "l", T("less…")));
        d.appendChild(sm);
        [[T("What it measures"), s.more.measures], [T("Why traders watch it"), s.more.why], [T("What it doesn't prove"), s.more.not_proven]]
          .forEach(([h, t]) => { const p = el("p", ""); p.appendChild(el("b", "", h + ": ")); p.appendChild(document.createTextNode(t)); d.appendChild(p); });
        if (s.followed) d.appendChild(followedBlock(s.followed, s.evidence && s.evidence.icon));
        d.addEventListener("click", (e) => e.stopPropagation());
        body.appendChild(d);
      }
      if (s.inside && !card.locked) body.appendChild(insideBlock(s, opts.onOpen));
      nm.appendChild(body);
      if (s.key && s.key === (opts.focus || {}).key) c.classList.add("focus");
      c.appendChild(nm);
      const tg = planTag(card);
      if (tg) c.appendChild(tg);
      let plus = button("+", opts.addTitle(s), () => opts.onAdd(s), "sq");
      if (card.locked || (opts.addDisabled && opts.addDisabled(s))) plus.disabled = true;
      plus = misfitChip(c, nm, s, plus);
      c.appendChild(plus);
      return c;
  }
  function ecButtons(onOpenAll) {         // tiny Expand all / Collapse all
    const box = el("span", "ec");
    const mk = (title, ds, open) => {
      const b = button("", title, () => onOpenAll(open));
      const ns = "http://www.w3.org/2000/svg";
      const s = document.createElementNS(ns, "svg");
      s.setAttribute("width", "12"); s.setAttribute("height", "12"); s.setAttribute("viewBox", "0 0 16 16"); s.setAttribute("aria-hidden", "true");
      ds.forEach((d) => {
        const p = document.createElementNS(ns, "path");
        p.setAttribute("d", d); p.setAttribute("fill", "none"); p.setAttribute("stroke", "currentColor");
        p.setAttribute("stroke-width", "1.8"); p.setAttribute("stroke-linecap", "round"); p.setAttribute("stroke-linejoin", "round");
        s.appendChild(p);
      });
      b.appendChild(s);
      box.appendChild(b);
    };
    mk(T("Expand all"), ["M4 6 L8 2 L12 6", "M4 10 L8 14 L12 10"], true);
    mk(T("Collapse all"), ["M4 2 L8 6 L12 2", "M4 14 L8 10 L12 14"], false);
    return box;
  }
  function followedBlock(f, mark) {   // "What followed", folded to one line: the verdict; tap for the plain numbers (muted, no colours)
    const b = el("details", "wf");
    const sm = el("summary", "");
    sm.appendChild(el("b", "", (mark ? mark + " " : "") + T("What followed: ")));
    sm.appendChild(document.createTextNode(f.verdict || T("not studied on its own")));
    b.appendChild(sm);
    b.appendChild(el("div", "muted", (f.subtitle || f.title.replace(/^What followed · /, ""))));
    (f.lines || []).forEach((t) => b.appendChild(el("div", "", t)));
    (f.parts || []).forEach((p) => b.appendChild(el("div", "", p.line)));
    if (f.compare) b.appendChild(el("div", "", f.compare));
    if (f.parts_note) b.appendChild(el("div", "muted", f.parts_note));
    if (f.assets) b.appendChild(el("div", "", f.assets.line + " " + T("Asset by asset: open the Set in Signal Sets.")));
    if (f.note) b.appendChild(el("div", "muted", f.note));
    b.addEventListener("click", (e) => e.stopPropagation());
    return b;
  }
  function drawSets() {
    setList.innerHTML = "";
    const q = (M.q || "").toLowerCase();
    const showProvided = opts.showProvided !== false;
    const focus = (opts.focus || {}).key || "";          // Open in Canvas on a provided Set
    const usable = (opts.sets || []).filter((s) => showProvided || !s.provided || s.key === focus);
    const pick = M.fam || "";
    const shown = usable.filter((s) => (!q || (s.name + " " + s.meta + " " + (s.line || "")).toLowerCase().includes(q))
      && (!pick || famOf(s).indexOf(pick) >= 0));
    const given = shown.filter((s) => s.provided), mine = shown.filter((s) => !s.provided);
    if (opts.cards && showProvided) {                 // the card view: trading ideas, twins on one card
      const bySet = {}; (opts.sets || []).forEach((s) => { bySet[s.key] = s; });
      const matches = (card) => card.members.some((m) => shown.some((s) => s.key === m.key))
        || (!pick && q && (card.name + " " + card.line).toLowerCase().includes(q));
      const ideas = opts.cards.ideas.map((i) => ({...i, cards: i.cards.filter(matches)})).filter((i) => i.cards.length);
      const n = ideas.reduce((a, i) => a + i.cards.length, 0);
      if (n) {
        M.ideaShut = M.ideaShut || {};
        const head = el("div", "provhead");
        const lab = el("span", "", T("Provided by MarketNavi · {n}", {n: n}));
        lab.title = T("Example Sets made by MarketNavi. Hide them in ⚙️ Settings → Show provided starters and examples.");
        head.appendChild(lab);
        head.appendChild(ecButtons((open) => { ideas.forEach((i) => { M.ideaShut[i.key] = !open; }); drawSets(); }));
        setList.appendChild(head);
        setList.appendChild(famFilter());
        ideas.forEach((i) => {
          const box = el("details", "idea");
          box.open = !!q || !!pick || !M.ideaShut[i.key] || i.cards.some((c) => c.members.some((m) => m.key === focus));
          box.addEventListener("toggle", () => { if (!q && !pick) M.ideaShut[i.key] = !box.open; });
          const sum = el("summary", "");
          sum.appendChild(el("span", "cnt", String(i.cards.length)));
          sum.appendChild(el("span", "t", i.title));
          sum.appendChild(el("span", "s", i.sub));
          box.appendChild(sum);
          i.cards.forEach((card) => box.appendChild(cardChip(card, bySet)));
          setList.appendChild(box);
        });
      }
      const loose = shown.filter((s) => s.provided && (opts.cards.loose || []).indexOf(s.key) >= 0);
      loose.forEach((s) => setList.appendChild(setChip(s)));
      const own = mine.filter((s) => (opts.cards.mine || []).indexOf(s.key) >= 0);
      if (own.length) { setList.appendChild(el("div", "cat", T("Your Sets"))); own.forEach((s) => setList.appendChild(setChip(s))); }
      if (!n) {                                         // nothing provided matches: keep the filter so it can be undone
        const head = el("div", "provhead");
        head.appendChild(el("span", "", T("Provided by MarketNavi · {n}", {n: 0})));
        setList.insertBefore(head, setList.firstChild);
        head.after(famFilter());
      }
      if (!n && !loose.length && !own.length) setList.appendChild(el("div", "muted", usable.length ? T("No Set matches.") : (opts.empty || T("No Sets with a decision yet: make one in Signal Sets."))));
      return;
    }
    if (given.length) {
      // What MarketNavi provides sits in its own folded section at the top (hidden with the setting).
      const box = el("details", "prov");
      box.open = !!M.provOpen || !!q || !!pick || given.some((s) => s.key === focus);
      box.addEventListener("toggle", () => { if (!q) M.provOpen = box.open; });
      const sum = el("summary", "", T("Provided by MarketNavi · {n}", {n: given.length}));
      sum.title = T("Example Sets made by MarketNavi. Hide them in ⚙️ Settings → Show provided starters and examples.");
      box.appendChild(sum);
      box.appendChild(famFilter());
      given.forEach((s) => box.appendChild(setChip(s)));
      setList.appendChild(box);
    } else if (pick) setList.appendChild(famFilter());
    if (given.length && mine.length) setList.appendChild(el("div", "cat", T("Your Sets")));
    mine.forEach((s) => setList.appendChild(setChip(s)));
    if (!shown.length) setList.appendChild(el("div", "muted", usable.length ? T("No Set matches.") : (opts.empty || T("No Sets with a decision yet: make one in Signal Sets."))));
  }
  fs.addEventListener("input", () => { M.q = fs.value; drawSets(); });
  drawSets();

    return drawSets;
  }
"""

JS = r"""
export default function(component) {
  const { data, setTriggerValue, parentElement } = component;
  const state = data || {};
  const lib = state.library || {sets: [], groups: [], assets: []};
  const scans = state.scans || [];
  window.__prismOpen = window.__prismOpen || {};
  window.__prismInside = window.__prismInside || {};
  window.__prismPast = window.__prismPast || {};
  if (state.open_new && window.__prismOpen[state.open_new] === undefined) window.__prismOpen[state.open_new] = true;
  if (state.open_new) window.__prismSel = state.open_new;
  let sel = window.__prismSel || null;
  if (sel && !scans.some((s) => s.id === sel)) sel = null;
  let qAssets = window.__prismQA || "";

  Array.from(parentElement.children).filter((c) => c.classList && c.classList.contains("lat")).forEach((c) => c.remove());
  const root = el("div", "lat prism");
  parentElement.appendChild(root);
""" + lattice_component.SPLITTER_JS + SET_LIBRARY_JS + canvas_tiles.js() + r"""

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function button(text, title, onClick, cls) {
    const b = el("button", cls || "", text);
    b.type = "button";
    if (title) { b.title = title; b.setAttribute("aria-label", title); }
    b.addEventListener("click", onClick);
    return b;
  }
  function icon(name) {
    const paths = {
      play: '<path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none"/>',
      past: '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/><path d="M12 8v4l3 2"/>',
      pause: '<rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" stroke="none"/><rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" stroke="none"/>',
      resume: '<rect x="3.5" y="5" width="3.5" height="14" rx="1" fill="currentColor" stroke="none"/><path d="M10 4.5v15l11-7.5z" fill="currentColor" stroke="none"/>',
      inside: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
      copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
      del: '<path d="M10 11v6"/><path d="M14 11v6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M3 6h18"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
      chev: '<path d="M9 6l6 6-6 6"/>',
      timer: '<path d="M6 3h12M6 21h12M7 3c0 5 10 5 10 9s-10 4-10 9M17 3c0 5-10 5-10 9"/>',
      gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    };
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", "18"); s.setAttribute("height", "18");
    s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "2");
    s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true");
    s.innerHTML = paths[name];
    return s;
  }
  function iconButton(name, title, onClick, cls) {
    const b = button("", title, onClick, cls);
    b.appendChild(icon(name));
    return b;
  }
  function act(op, extra) {
    setTriggerValue("action", JSON.stringify(Object.assign({op: op, nonce: Date.now() + Math.random()}, extra || {})));
  }
  function redraw() { if (window.__prismDraw) window.__prismDraw(); }

  // ------------------------------------------------------------------ library
  const libCol = el("div", "col lib");
  root.appendChild(libCol);
  window.__prismLib = window.__prismLib || {q: window.__prismQS || ""};
  setLibrary(libCol, {sets: lib.sets, cards: lib.cards, perspectives: lib.perspectives, familyNames: lib.family_names, showProvided: state.show_provided,
    focus: state.focus_set, mem: window.__prismLib, title: T("Saved Sets"),
    hint: T("Drag a Set onto the scans, or tap + to start a scan."),
    addTitle: (s) => T("Start a scan with {name}", {name: s.name}), onAdd: (s) => act("create", {set: s.key}),
    onOpen: (s) => act("open_set", {set: s.key})});

  libCol.appendChild(el("h3", "", T("Watchlist")));
  const fa = el("input", "wide"); fa.placeholder = T("Filter assets"); fa.setAttribute("aria-label", T("Filter assets")); fa.value = qAssets;
  libCol.appendChild(fa);
  libCol.appendChild(el("div", "cat", T("Groups · follow the Watchlist")));
  const grpRow = el("div", "");
  libCol.appendChild(grpRow);
  lib.groups.forEach((g) => {
    const c = el("span", "grpchip");
    c.draggable = true;
    c.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", JSON.stringify({type: "asset", item: {group: g.group}})));
    c.appendChild(el("span", "", g.name + " · " + g.count));
    const b = button("+", sel ? T("Add {name} to the selected scan", {name: g.name}) : T("Open a scan first"), () => sel && act("add_asset", {scan: sel, item: {group: g.group}}));
    b.disabled = !sel;
    c.appendChild(b);
    grpRow.appendChild(c);
  });
  libCol.appendChild(el("div", "cat", T("Single assets")));
  const assetList = el("div", "");
  libCol.appendChild(assetList);
  function drawAssets() {
    assetList.innerHTML = "";
    const q = qAssets.toLowerCase();
    lib.assets.filter((a) => !q || (a.name + " " + a.id).toLowerCase().includes(q)).forEach((a) => {
      const c = el("div", "chip");
      c.draggable = true;
      c.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", JSON.stringify({type: "asset", item: {kind: a.kind, id: a.id}})));
      c.appendChild(el("span", "nm", a.name));
      c.appendChild(el("span", "muted", a.market));
      const b = button("+", sel ? T("Add {name} to the selected scan", {name: a.name}) : T("Open a scan first"), () => sel && act("add_asset", {scan: sel, item: {kind: a.kind, id: a.id}}), "sq");
      b.disabled = !sel;
      c.appendChild(b);
      assetList.appendChild(c);
    });
  }
  fa.addEventListener("input", () => { qAssets = fa.value; window.__prismQA = qAssets; drawAssets(); });
  drawAssets();

  // ------------------------------------------------------------------ scans
  const mid = el("div", "mid");
  root.appendChild(mid);
  addSplitter(root, libCol, mid);
  const hd = el("div", "hd");
  hd.appendChild(el("h3", "", T("Radar Scans")));
  hd.appendChild(el("span", "muted", T("{n} of {max} scheduled · paused and Play-only scans don't count", {n: state.scheduled || 0, max: state.max_scheduled || 5})));
  // The standard tiny Expand all / Collapse all icons, as on the lists (hover says which).
  const all = el("span", "ec scanec"); all.style.marginLeft = "auto";
  [[T("Expand all: open every scan"), ["M4 6 L8 2 L12 6", "M4 10 L8 14 L12 10"], true],
   [T("Collapse all: close every scan"), ["M4 2 L8 6 L12 2", "M4 14 L8 10 L12 14"], false]].forEach(([title, ds, open]) => {
    const b = button("", title, () => { scans.forEach((s) => { window.__prismOpen[s.id] = open; }); redraw(); });
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("width", "12"); svg.setAttribute("height", "12"); svg.setAttribute("viewBox", "0 0 16 16"); svg.setAttribute("aria-hidden", "true");
    ds.forEach((d) => {
      const pth = document.createElementNS(ns, "path");
      pth.setAttribute("d", d); pth.setAttribute("fill", "none"); pth.setAttribute("stroke", "currentColor");
      pth.setAttribute("stroke-width", "1.8"); pth.setAttribute("stroke-linecap", "round"); pth.setAttribute("stroke-linejoin", "round");
      svg.appendChild(pth);
    });
    b.appendChild(svg);
    all.appendChild(b);
  });
  hd.appendChild(all);
  mid.appendChild(hd);

  const drop = el("div", "drop newdrop", T("Drop a Set here to start a new scan. It scans your whole Watchlist until you change its assets, and runs when you press Play until you give it a schedule."));
  drop.classList.add("muted");
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => {
    e.preventDefault(); drop.classList.remove("over");
    try { const d = JSON.parse(e.dataTransfer.getData("text/plain")); if (d.type === "set") act("create", {set: d.key}); } catch (err) {}
  });
  // MarketNavi's provided scans (the built-in alerts) fold above yours, as provided Groups and Sets do (10 Dec 2026)
  const provided = state.provided || [];
  window.__prismProvShut = window.__prismProvShut || false;
  if (provided.length) {
    const pf = el("details", "sfold");
    pf.open = !window.__prismProvShut;
    pf.addEventListener("toggle", () => { window.__prismProvShut = !pf.open; });
    const ps = el("summary", "");
    ps.appendChild(lockIcon());
    ps.appendChild(el("b", "", T("Provided by MarketNavi · {n}", {n: provided.length})));
    ps.appendChild(el("span", "muted", T("built-in alerts, on your whole Watchlist at each daily close")));
    pf.appendChild(ps);
    provided.forEach((p) => pf.appendChild(providedRow(p)));
    mid.appendChild(pf);
  }
  const yf = el("details", "sfold");
  yf.open = true;
  const ys = el("summary", "");
  ys.appendChild(el("b", "", T("Your scans · {n}", {n: scans.length})));
  yf.appendChild(ys);
  yf.appendChild(drop);
  mid.appendChild(yf);

  const list = el("div", "scans");
  yf.appendChild(list);
  if (!scans.length) list.appendChild(el("div", "muted", T("No scans yet.")));
  scans.forEach((s) => list.appendChild(card(s)));

  function lockIcon() {
    const sp = el("span", "lk");
    sp.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"></rect><path d="M8 11V7a4 4 0 0 1 8 0v4"></path></svg>'));
    return sp;
  }
  // 🔔 A scan's (or a provided alert's) one alert switch: gold when on, struck through when off. How alerts arrive
  // is set once, in Settings › Alerts & email.
  function bell(on, title, onClick) {
    const b = button("", title, (e) => { e.stopPropagation(); onClick(); }, "bell" + (on ? " lit" : ""));
    b.setAttribute("role", "switch"); b.setAttribute("aria-checked", on ? "true" : "false");
    b.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="' + (on ? "currentColor" : "none") + '" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"></path><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"></path>' + (on ? "" : '<path d="M3 3l18 18"></path>') + '</svg>'));
    return b;
  }
  // Every run in the same small box, centred both ways: green had a Yes, red all No, grey mostly Unknown, a red ×
  // failed; the latest (on the right) is a little larger with a ring.
  function runDots(dots) {
    const d = el("span", "rdots"); d.setAttribute("role", "img");
    d.setAttribute("aria-label", T("Last {n} scheduled runs", {n: dots.length}));
    d.title = T("Last {n} scheduled runs, oldest on the left, the latest ringed: green had a Yes, red all No, grey mostly Unknown, red × failed", {n: dots.length});
    dots.forEach((x, i) => {
      const cell = el("span", "rcell" + (i === dots.length - 1 ? " last" : ""));
      if (x === "failed") cell.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 1.5 L8.5 8.5 M8.5 1.5 L1.5 8.5"></path></svg>'));
      else cell.appendChild(el("span", "rdot " + x));
      d.appendChild(cell);
    });
    return d;
  }
  // The figures, each under a light grey heading, in fixed columns so every row lines up underneath the others.
  function figures(s) {
    const f = el("span", "figs");
    const cell = (cls, label, value) => {
      const c = el("span", "fig " + cls);
      c.appendChild(el("span", "fh", label));
      const v = el("span", "fv"); if (typeof value === "string") v.textContent = value; else v.appendChild(value);
      c.appendChild(v); f.appendChild(c);
    };
    // Never run (no answers and no runs yet): dashes, not a row of 0s that reads like an answer.
    const none = !s.dots.length && !(s.counts.yes + s.counts.no + s.counts.unknown);
    const sides = s.run && s.run.direction === "both" && !s.run.filter && !none;    // Both: each side's Yes count
    cell("y", T("Yes"), none ? "–" : sides ? `▲${s.counts.up || 0} ▼${s.counts.down || 0}` : String(s.counts.yes));
    cell("n", T("No"), none ? "–" : String(s.counts.no));
    cell("u", T("Unknown"), none ? "–" : String(s.counts.unknown));
    cell("r", T("Last 10 runs"), s.dots.length ? runDots(s.dots) : el("span", "muted", "–"));
    const nx = el("span", "nx"); nx.appendChild(icon("timer")); nx.appendChild(el("span", "", s.next_short || s.next_text));
    cell("t", T("Next run"), nx);
    return f;
  }
  function nameBlock(s, extra) {
    const nb = el("span", "nmb");
    const top = el("span", "nmt");
    const nm = el("span", "nm", s.name); nm.title = s.name;    // the name wraps inside its column, so the lock and bell always sit beside it, centred
    top.appendChild(nm);
    extra.forEach((x) => top.appendChild(x));
    nb.appendChild(top);
    nb.appendChild(el("span", "scanning", T("Scanning {n} assets", {n: s.asset_count})));
    return nb;
  }
  function providedRow(p) {
    const c = el("article", "scan provided");
    const head = el("div", "head");
    head.appendChild(el("span", "chevsp"));
    head.appendChild(ctTiles(p.tiles || [], 72, 42));
    const lk = lockIcon(); lk.title = T("Provided by MarketNavi: change its colour borders in Settings › Alerts");
    head.appendChild(nameBlock(p, [lk, bell(p.on, p.on ? T("Alerts on: tap to switch off") : T("Alerts off: tap to switch on"),
      () => act("builtin_bell", {reading: p.id, on: !p.on}))]));
    head.appendChild(figures(p));
    const ctl = el("div", "ctl");
    if (p.inside) {
      const ib = iconButton("inside", T("Look inside: what this alert checks"), () => { window.__prismInside["b:" + p.id] = !window.__prismInside["b:" + p.id]; redraw(); });
      if (window.__prismInside["b:" + p.id]) ib.classList.add("on");
      ctl.appendChild(ib);
    }
    const st = iconButton("gear", T("Change its colour borders in Settings › Alerts"), () => act("goto_alerts", {}));
    ctl.appendChild(st);
    head.appendChild(ctl);
    c.appendChild(head);
    if (window.__prismInside["b:" + p.id]) {
      const body = el("div", "body");
      body.appendChild(el("div", "muted", p.line || ""));
      if (p.inside) { const box = insideBlock({inside: p.inside}, () => {}); box.open = true; box.classList.add("scan"); body.appendChild(box); }
      c.appendChild(body);
    }
    return c;
  }

  function card(s) {
    const open = !!window.__prismOpen[s.id];
    const c = el("article", "scan" + (s.paused ? " paused" : "") + (sel === s.id ? " sel" : ""));
    c.dataset.scan = s.id;
    c.addEventListener("click", () => { if (window.__prismSel !== s.id) { window.__prismSel = s.id; redraw(); } });
    c.addEventListener("dragover", (e) => { e.preventDefault(); c.classList.add("over"); });
    c.addEventListener("dragleave", () => c.classList.remove("over"));
    c.addEventListener("drop", (e) => {
      e.preventDefault(); c.classList.remove("over");
      try { const d = JSON.parse(e.dataTransfer.getData("text/plain")); if (d.type === "asset") act("add_asset", {scan: s.id, item: d.item}); } catch (err) {}
    });

    const head = el("div", "head");
    const chev = iconButton("chev", open ? T("Hide details") : T("Show details"), (e) => { e.stopPropagation(); window.__prismOpen[s.id] = !open; window.__prismSel = s.id; redraw(); }, "chev" + (open ? " open" : ""));
    chev.setAttribute("aria-expanded", open ? "true" : "false");
    head.appendChild(chev);
    head.appendChild(ctTiles(s.tiles || [], 72, 42));
    const extra = [el("span", "tag", s.version)];
    if (s.update) {
      extra.push(button(T("v{v} available", {v: s.update.version}), T("Switch this scan to version {v} of its Set", {v: s.update.version}), (e) => { e.stopPropagation(); act("update_set", {scan: s.id, key: s.update.key}); }, "pill upd"));
    }
    if (s.paused) extra.push(el("span", "pill", T("Paused")));
    const on = s.notify.channel !== "off";
    extra.push(bell(on, on ? T("Alerts on: tap to switch off (how they arrive: Settings › Alerts & email)") : T("Alerts off: tap to switch on"),
      () => act("alerts", {scan: s.id, channel: on ? "off" : "settings", on_yes: s.notify.on_yes, on_no: s.notify.on_no, on_fail: s.notify.on_fail})));
    head.appendChild(nameBlock(s, extra));
    head.appendChild(figures(s));

    const ctl = el("div", "ctl");
    ctl.addEventListener("click", (e) => e.stopPropagation());
    ctl.appendChild(iconButton("play", T("Run now on {n} assets", {n: s.asset_count}), () => { window.__prismOpen[s.id] = true; act("run", {scan: s.id}); }, "play"));
    ctl.appendChild(iconButton("past", T("Run at a past moment"), () => { window.__prismPast[s.id] = !window.__prismPast[s.id]; window.__prismOpen[s.id] = true; redraw(); }));
    const hb = button("🕰️", s.history ? T("Close Visualize History") : T("Visualize History: this Set on every past day, for each asset, on a chart under the scans"), () => {
      window.__prismOpen[s.id] = true; act(s.history ? "history_close" : "history", {scan: s.id}); }, "sq hist");
    if (s.history) hb.classList.add("on");
    ctl.appendChild(hb);
    ctl.appendChild(iconButton(s.paused ? "resume" : "pause", s.paused ? T("Resume: the first run after resuming records answers without alerting") : T("Pause: keeps the scan, stops runs and alerts"), () => act(s.paused ? "resume" : "pause", {scan: s.id})));
    if (s.inside) {
      const ib = iconButton("inside", T("Look inside: the Groups and signals this scan's Set is made of, and when it says Yes"),
        () => { window.__prismInside[s.id] = !window.__prismInside[s.id]; window.__prismOpen[s.id] = true; redraw(); });
      if (window.__prismInside[s.id]) ib.classList.add("on");
      ctl.appendChild(ib);
    } else {                     // kept in its place, greyed, so the buttons after it don't move (19 Dec UI review)
      const ib = iconButton("inside", T("Look inside isn't available: this scan's Set couldn't be read"), () => {});
      ib.disabled = true;
      ctl.appendChild(ib);
    }
    ctl.appendChild(iconButton("copy", T("Duplicate this scan: same Set, to run on other assets or with another schedule or alerts (the copy runs only when you press Play until you schedule it). To change what the Set checks, use 🔍 Look inside → Open in Signal Sets"), () => act("duplicate", {scan: s.id})));
    // Delete asks in its own place: "Delete?" with a red Delete and a Cancel, back by itself after a few seconds.
    const del = iconButton("del", T("Delete this scan"), () => {
      const ask = el("span", "ask");
      ask.appendChild(el("span", "q", T("Delete?")));
      ask.appendChild(button(T("Delete"), T("Delete this scan"), () => act("delete", {scan: s.id}), "del arm"));
      ask.appendChild(button(T("Cancel"), "", () => redraw(), "cancel"));
      del.replaceWith(ask);
      setTimeout(() => { if (ask.isConnected) redraw(); }, 6000);
    }, "del");
    ctl.appendChild(del);
    head.appendChild(ctl);
    c.appendChild(head);

    if (!open) return c;
    const body = el("div", "body");
    if (s.inside && window.__prismInside[s.id]) {
      const box = insideBlock({key: s.set_key, inside: s.inside, open: s.set_key ? s.set_open : null},
        (x) => act("open_set", {set: x.key}));
      box.open = true;
      box.querySelector("summary").textContent = T("🔍 Inside this scan's Set");
      box.classList.add("scan");
      body.appendChild(box);
    }
    c.appendChild(body);

    if (window.__prismPast[s.id]) {
      const r = el("div", "row");
      r.appendChild(el("b", "", T("Past moment")));
      const d = el("input"); d.type = "date"; d.setAttribute("aria-label", T("Date (UTC)"));
      const t = el("input"); t.type = "time"; t.value = "00:05"; t.setAttribute("aria-label", T("Time (UTC)"));
      const day = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
      const kept = (window.__prismPastAt || {})[s.id] || {};          // keep the chosen moment when the board redraws
      d.value = kept.date || day; d.max = new Date().toISOString().slice(0, 10);
      if (kept.time) t.value = kept.time;
      const keep = () => { window.__prismPastAt = window.__prismPastAt || {}; window.__prismPastAt[s.id] = {date: d.value, time: t.value}; };
      d.addEventListener("change", keep); t.addEventListener("change", keep);
      r.appendChild(d); r.appendChild(t); r.appendChild(el("span", "muted", "UTC"));
      r.appendChild(button(T("⏪ Run at this moment"), T("Rebuild what was known then, using only data available at that time"), () => { keep(); act("run_past", {scan: s.id, date: d.value, time: t.value}); }, "on"));
      body.appendChild(r);
    }

    const ar = el("div", "row");
    ar.appendChild(el("b", "", T("Assets")));
    s.assets.forEach((a, i) => {
      const ch = el("span", "achip" + (a.group ? " grp" : ""));
      ch.appendChild(el("span", "", a.label));
      // The only entry has no ×: a scan always scans something. Adding another replaces it.
      if (s.assets.length > 1) ch.appendChild(button("×", T("Remove {name}", {name: a.label}), () => act("remove_asset", {scan: s.id, index: i})));
      ar.appendChild(ch);
    });
    const only = s.assets.length === 1;
    ar.appendChild(el("span", "muted", T("{n} assets now · {hint}", {n: s.asset_count, hint: (only
      ? (s.assets[0].watchlist
        ? T("to scan less, drop assets or a group here (or tap + in the list): they take the Watchlist's place")
        : T("drop more assets or a group here, or tap + in the list (a scan keeps at least one)"))
      : T("drop assets or a group here, or tap + in the list"))})));
    body.appendChild(ar);

    const rr = el("div", "row");
    rr.appendChild(el("b", "", T("Runs")));
    const runs = el("select"); runs.setAttribute("aria-label", T("When the scan runs"));
    const choices = [["manual", T("Only when I press Play")], ["4H", T("Each 4-hour close")], ["1D", T("Each daily close")], ["1W", T("Each weekly close")], ["times", T("At set times")]];
    const cur = s.schedule.kind === "manual" ? "manual" : s.schedule.kind === "close" ? s.schedule.timeframe : "times";
    choices.forEach(([v, l]) => { const o = el("option", "", l); o.value = v; if (v === cur) o.selected = true; runs.appendChild(o); });
    rr.appendChild(runs);
    const times = el("input"); times.placeholder = "08:00, 20:00"; times.setAttribute("aria-label", T("Times of day"));
    times.value = (s.schedule.times || ["08:00"]).join(", "); times.style.width = "130px";
    const days = el("select"); days.setAttribute("aria-label", T("Days"));
    [["all", T("Every day")], ["weekdays", T("Weekdays")]].forEach(([v, l]) => { const o = el("option", "", l); o.value = v; if ((s.schedule.days || "all") === v) o.selected = true; days.appendChild(o); });
    const tz = el("select"); tz.setAttribute("aria-label", T("Time zone"));
    (state.zones || []).forEach((z) => { const o = el("option", "", z); o.value = z; if ((s.schedule.tz || state.zones[0]) === z) o.selected = true; tz.appendChild(o); });
    const timeBits = [times, days, tz];
    function showTimes() { timeBits.forEach((x) => { x.style.display = runs.value === "times" ? "" : "none"; }); }
    timeBits.forEach((x) => rr.appendChild(x));
    // Saved as soon as it changes, like the alert settings. Only "At set times" waits for its times to be typed.
    const saveSchedule = () => act("schedule", {scan: s.id, runs: runs.value, times: times.value, days: days.value, tz: tz.value});
    runs.addEventListener("change", () => { showTimes(); if (runs.value !== "times") saveSchedule(); });
    times.addEventListener("change", () => { if (runs.value === "times" && times.value.trim()) saveSchedule(); });
    days.addEventListener("change", () => { if (runs.value === "times") saveSchedule(); });
    tz.addEventListener("change", () => { if (runs.value === "times") saveSchedule(); });
    showTimes();
    body.appendChild(rr);
    if (s.warning) body.appendChild(el("div", "muted", T("Note: {text}", {text: s.warning})));

    // Chart and direction (19 Dec 2026, settings model): saved with the scan; a choice the Set can't use is greyed
    // with its reason at the moment of choice.
    if (s.run) {
      const rs = el("div", "row runset");
      rs.appendChild(el("b", "", T("Reads")));
      const pick = (label, list, cur, key) => {
        const sel = el("select", "runpick"); sel.setAttribute("aria-label", label);   // fixed width: never jumps (UI review)
        list.forEach(([v, l, ok, why]) => {
          const o = el("option", "", ok ? l : `${l} · ${why}`); o.value = v; o.disabled = !ok; if (v === cur) o.selected = true;
          sel.appendChild(o);
        });
        sel.addEventListener("change", () => act("run_settings", {scan: s.id, [key]: sel.value}));
        return sel;
      };
      rs.appendChild(pick(T("Chart"), s.run.charts, s.run.chart, "chart"));
      rs.appendChild(pick(T("Direction"), s.run.directions, s.run.direction, "direction"));
      if (s.run.direction === "both" && !s.run.filter) rs.appendChild(el("span", "muted", T("▲ long rule · ▼ short rule · tap an answer to see each side")));
      if (s.run.direction === "short" && s.run.short_name) rs.appendChild(el("span", "muted", T("▼ reads as “{name}”", {name: s.run.short_name})));
      body.appendChild(rs);
    }

    // Whether it alerts is its 🔔 bell; how alerts arrive is set once in Settings › Alerts & email (10 Dec 2026).
    // What it alerts on stays here.
    const al = el("div", "row");
    al.appendChild(el("b", "", T("Alerts")));
    al.appendChild(el("span", "muted", T("when:")));
    const boxes = {};
    [["on_yes", T("Turns Yes")], ["on_no", T("Turns No")], ["on_fail", T("Can't run")]].forEach(([k, l]) => {
      const lab = el("label", "row"); lab.style.gap = "4px";
      const b = el("input"); b.type = "checkbox"; b.checked = !!s.notify[k]; boxes[k] = b;
      lab.appendChild(b); lab.appendChild(el("span", "", l));
      lab.title = {on_yes: T("The first Yes for an asset; not again until it has said No"), on_no: T("When an asset that was Yes turns No"), on_fail: T("When a run fails, or at least half its answers are Unknown")}[k];
      al.appendChild(lab);
    });
    function sendAlerts() { act("alerts", {scan: s.id, channel: s.notify.channel, on_yes: boxes.on_yes.checked, on_no: boxes.on_no.checked, on_fail: boxes.on_fail.checked}); }
    Object.values(boxes).forEach((b) => b.addEventListener("change", sendAlerts));
    body.appendChild(al);

    const yr = el("div", "row");
    yr.appendChild(el("b", "", T("Yes now")));
    if (!s.yes_now.length) yr.appendChild(el("span", "muted", T("none on the last scheduled runs")));
    s.yes_now.forEach((a) => {
      const chp = el("span", "achip");
      chp.appendChild(el("span", "", a.name));
      const sz = el("select"); sz.setAttribute("aria-label", T("Snooze {name}", {name: a.name})); sz.style.minHeight = "28px"; sz.style.padding = "0 4px";
      [["", T("Snooze…")], ["1", T("1 day")], ["3", T("{n} days", {n: 3})], ["7", T("{n} days", {n: 7})]].forEach(([v, l]) => { const o = el("option", "", l); o.value = v; sz.appendChild(o); });
      sz.addEventListener("change", () => sz.value && act("snooze", {scan: s.id, key: a.key, days: Number(sz.value)}));
      chp.appendChild(sz);
      yr.appendChild(chp);
    });
    body.appendChild(yr);
    if (s.snoozes.length) {
      const sr = el("div", "row");
      sr.appendChild(el("b", "", T("Snoozed")));
      s.snoozes.forEach((a) => {
        const chp = el("span", "achip");
        chp.appendChild(el("span", "", T("{name} until {when}", {name: a.name, when: a.until})));
        chp.appendChild(button("×", T("Stop snoozing {name}", {name: a.name}), () => act("unsnooze", {scan: s.id, key: a.key})));
        sr.appendChild(chp);
      });
      body.appendChild(sr);
    }

    const res = el("div", "");
    const rt = el("div", "muted", s.results_title || (s.last_text + ". " + T("Press ▶ to run it now.")));
    if (s.evidence) { const ev = el("span", "ev", s.evidence.icon); ev.title = s.evidence.hover; ev.setAttribute("aria-label", s.evidence.hover); rt.appendChild(ev); }
    res.appendChild(rt);
    if (s.results.length) {
      const tb = el("table");
      const tr = el("tr"); [T("Asset"), T("Answer"), T("Deciding line")].forEach((h) => tr.appendChild(el("th", "", h)));
      tb.appendChild(tr);
      // direction Both: show all, or only ▲ Yes / ▼ Yes (sorting is by answer already)
      const both = s.results.some((r) => r.long);
      window.__prismSide = window.__prismSide || {};
      const side = window.__prismSide[s.id] || "all";
      if (both) {
        const f = el("select"); f.setAttribute("aria-label", T("Show"));
        [["all", T("All answers")], ["long", T("Only ▲ Yes")], ["short", T("Only ▼ Yes")]].forEach(([v, l]) => {
          const o = el("option", "", l); o.value = v; if (v === side) o.selected = true; f.appendChild(o); });
        f.addEventListener("change", () => { window.__prismSide[s.id] = f.value; redraw(); });
        res.appendChild(f);
      }
      const WORD = {yes: [T("Yes"), "y"], no: [T("No"), "n"], long: ["▲ " + T("Yes"), "up"], short: ["▼ " + T("Yes"), "dn"],
                    both: ["▲▼ " + T("Yes"), "up"], tight_range: [T("Tight range"), "u"], per_direction: [T("See each side"), "u"],
                    not_offered: [T("Not offered"), "u"], unknown: ["?", "u"]};
      const HOVER = {yes: T("Yes: conditions met"), no: T("No: a condition failed"),
                     long: T("▲ Yes: the long rule holds"), short: T("▼ Yes: the short rule holds"),
                     both: T("▲▼: both rules hold; you decide"),
                     tight_range: T("Tight range: near both ends of its range, so no direction. Wait for a breakout."),
                     per_direction: T("A filter: its answer for long trades and for short trades"),
                     not_offered: T("This Set can't run on this asset's market")};
      window.__prismRowOpen = window.__prismRowOpen || {};
      s.results.filter((r) => side === "all" || (r.answer === side || r.answer === "both")).forEach((r) => {
        const row = el("tr");
        row.appendChild(el("td", "", r.asset));
        // one side chosen (QA, 19 Dec 2026): its Yes shows its arrow, so a ▼ scan never shows a bare Yes
        const shown = r.answer === "yes" && s.run && !s.run.filter && (s.run.direction === "short" || s.run.direction === "long")
          ? s.run.direction : r.answer;
        const [word, cls] = WORD[shown] || WORD.unknown;
        const ans = el("td", cls, word);
        ans.title = HOVER[shown] || T("Unknown: nothing failed, but some data is missing");
        if (r.data) { const d = el("span", "ev", r.data.icon); d.title = r.data.hover; d.setAttribute("aria-label", r.data.hover); ans.appendChild(d); }
        if (r.armed) {
          const a = el("span", "armed", "⏭ " + r.armed.left);
          const hover = T("Armed: the first step was seen; the next can still come in time ({n} closes left). Not a match yet.", {n: r.armed.left}) + " " + r.armed.text;
          a.title = hover; a.setAttribute("aria-label", hover);
          ans.appendChild(a);
        }
        row.appendChild(ans);
        const key = s.id + "|" + r.asset;
        row.appendChild(el("td", "", r.long ? (window.__prismRowOpen[key] ? T("Each side below") : T("Tap for each side")) : r.reason));
        tb.appendChild(row);
        if (r.long) {
          row.classList.add("tap"); row.tabIndex = 0; row.setAttribute("aria-expanded", window.__prismRowOpen[key] ? "true" : "false");
          const toggle = () => { window.__prismRowOpen[key] = !window.__prismRowOpen[key]; redraw(); };
          row.addEventListener("click", toggle);
          row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
          if (window.__prismRowOpen[key]) {
            const d = el("tr", "sides"); d.appendChild(el("td", "", ""));
            const cell = el("td"); cell.colSpan = 2;
            [["long", "▲ " + T("Long")], ["short", "▼ " + T("Short")]].forEach(([k, l]) => {
              const x = r[k] || {};
              const p = el("p"); p.appendChild(el("b", k === "long" ? "up" : "dn", `${l}: ${x.answer === "yes" ? T("Yes") : x.answer === "no" ? T("No") : x.answer === "not_offered" ? T("Not offered") : "?"} `));
              p.appendChild(el("span", "", x.reason || ""));
              cell.appendChild(p);
            });
            d.appendChild(cell); tb.appendChild(d);
          }
        }
      });
      res.appendChild(tb);
    }
    body.appendChild(res);
    return c;
  }

  window.__prismDraw = () => component.__redraw && component.__redraw();
}
"""

# The board redraws itself on local changes (open/close, select) by re-running its own function with the same data.
JS = JS.replace("export default function(component) {", """export default function prismBoard(component) {
  component.__redraw = () => prismBoard(component);""", 1)

JS = i18n.js_ready(JS)
_COMPONENT = None


def component():
    global _COMPONENT
    if _COMPONENT is None:
        import streamlit as st

        _COMPONENT = i18n.with_words(st.components.v2.component("prism_board", js=i18n.js_ready(JS), css=CSS), JS)
    return _COMPONENT
