"""
🔻 Funnel stages board (Lattice → Funnels): the saved-Set list on the left, exactly as in Prism
(filter, perspective icons, "Provided by MarketNavi" folded, Your Sets), the funnel's stages on the right, with
the same vertical divider between them. The pool sits at the wide top of the funnel. A provided funnel is drawn the
same way with "readonly": no Set list, nothing to change.

Each stage holds one Set. Drag a Set onto a stage to put it there (it replaces the one before), or onto "Add a stage"
to add one. On a phone, tap a stage to select it, then + on a Set; with no stage selected, + adds a new stage.
Each stage card keeps its name, the close it is checked at, ⬆ when its Set has a newer version, and remove; a ⠿ handle
moves it (drag by mouse, pen or finger, or arrow keys), as a Group's rules do (10 Dec 2026, replacing ↑ ↓).

Like the Prism board, the board only draws and reports: every press goes to Python as one action
({op, stage, ...} with a fresh nonce); funnel_editor applies it to the working copy and redraws.
"""

from __future__ import annotations

import canvas_tiles
import i18n
import lattice_component
import prism_component

CSS = prism_component.CSS + """
.lat.fun .stages{display:flex;flex-direction:column;gap:8px;position:relative;padding:4px 0 8px}
.lat.fun .stages::before{content:"";position:absolute;inset:0;pointer-events:none;z-index:0;
  background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100' preserveAspectRatio='none'><polygon points='0,0 100,0 60,88 60,100 40,100 40,88' fill='%23818cf8' fill-opacity='0.09'/></svg>") center/100% 100% no-repeat}
.lat.fun .stage{position:relative;z-index:1;border:1px solid rgba(127,127,127,.35);border-radius:12px;
  background:rgba(127,127,127,.07);padding:8px 10px;display:flex;flex-direction:column;gap:6px;cursor:pointer}
.lat.fun .stage.sel{border-color:#0f766e;box-shadow:0 0 0 1px #0f766e inset}
.lat.fun .stage.over,.lat.fun .addstage.over{background:rgba(15,118,110,.12);border-color:#0f766e}
.lat.fun .stage .top{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.lat.fun .stage .ctl button.bin{width:34px;min-height:32px;padding:0;display:inline-flex;align-items:center;justify-content:center;background:#fff !important;color:#9a2a33 !important;border:1px solid rgba(127,127,127,.35) !important}
.lat.fun .stage .setrow .cttiles{flex:none}
.lat.fun .stage .grip{min-width:28px;min-height:36px;display:inline-flex;align-items:center;justify-content:center;margin-left:-4px}
.lat.fun .stage.dragging{z-index:3;box-shadow:0 8px 24px rgba(0,0,0,.18);opacity:1}
.lat.fun .stage{transition:transform .12s ease}.lat.fun .stage.dragging{transition:none}
.lat.fun .stage .num{font-size:16px;min-width:26px;text-align:center;cursor:help}
.lat.fun .stage input.lab{flex:1 1 140px;min-width:0;font-weight:600}
.lat.fun .stage select{min-height:32px}
.lat.fun .stage select.tf{flex:none;width:6.5em;text-overflow:ellipsis}
.lat.fun .stage .q{display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;padding-left:34px;margin:2px 0 4px}
.lat.fun .stage.grab .q,.lat.fun .stage.grab .setrow{padding-left:66px}
.lat.fun .stage .q .qq{font-weight:700}
.lat.fun .stage .q .qo{font-size:.85em;opacity:.75}
.lat.fun .stage .setrow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding-left:34px}
.lat.fun .stage .setnm{font-weight:600}
.lat.fun .stage .ctl{display:flex;gap:6px;margin-left:auto}
.lat.fun .stage .ctl button{width:36px;min-height:32px;padding:0}
.lat.fun .stage .ctl button.del{border-color:rgba(220,38,38,.6);color:#dc2626}
.lat.fun .addstage{position:relative;z-index:1;border:1px dashed rgba(127,127,127,.55);border-radius:12px;padding:12px;
  text-align:center;font-size:13px;opacity:.85;background:transparent}
.lat.fun .spout{position:relative;z-index:1;align-self:center;font-size:15px;font-weight:600;padding:7px 18px;border-radius:999px;
  border:1px solid rgba(127,127,127,.4);background:rgba(16,185,129,.12);cursor:help}
.lat.fun .pool{position:relative;z-index:1;border:1px solid rgba(127,127,127,.35);border-radius:12px 12px 4px 4px;
  background:rgba(127,127,127,.10);padding:8px 12px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px}
.lat.fun .pool .pk{font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;opacity:.7}
.lat.fun .pool .pq{font-weight:700}
.lat.fun .pool .hlp{cursor:help;opacity:.6;font-size:13px;border:1px solid currentColor;border-radius:999px;width:18px;
  height:18px;display:inline-flex;align-items:center;justify-content:center}
.lat.fun .pool .ctrls{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;flex:1 1 100%}
.lat.fun .pool label{display:inline-flex;align-items:center;gap:6px;font-size:13px}
.lat.fun .pool select{min-height:32px}
.lat.fun .pool input[type=checkbox]{width:18px;height:18px;accent-color:#0f766e}
.lat.fun .pool .ro{font-size:13px;opacity:.85}
.lat.fun .pool .mkt{display:inline-flex;align-items:center;gap:6px;font-size:13px;flex:none}
.lat.fun .pool .mkt .seg{display:inline-flex;flex-wrap:nowrap;background:var(--ang-track,#f1f3f7);border-radius:999px;padding:3px;gap:0;flex:none}
.lat.fun .pool .mkt .seg button{border:0;background:transparent;border-radius:999px;padding:5px 11px;min-height:30px;font-size:13px;font-weight:600;color:var(--ang-muted,#5b6675);white-space:nowrap;width:auto}
.lat.fun .pool .mkt .seg button.on{background:var(--ang-surface,#fff);color:var(--ang-text,#061a32);box-shadow:0 1px 2px rgba(6,26,50,.15)}
.lat.fun .stage.refused{outline:1.5px dashed var(--warn,#c2620a);outline-offset:-1px}
.lat.fun .stage .refuse,.lat.fun .addstage .refuse{display:none}
.lat.fun .stage .q{position:relative}
.lat.fun .stage.refused .q>:not(.refuse){visibility:hidden}
.lat.fun .stage.refused .refuse,.lat.fun .addstage.refused .refuse{display:flex;gap:6px;align-items:center;font-size:13px;font-weight:600;color:var(--bad-ink,#7e1f28);position:absolute;inset:0;padding-left:inherit;pointer-events:none;z-index:2}
.lat.fun .addstage.refused{color:transparent}
.lat.fun .addstage.refused .refuse{justify-content:center;padding:0 12px}
.lat.fun .refuse svg{color:var(--grey,#8a94a3)}
.lat.fun .refuse svg{flex:none}
.lat.fun .pool .mkt .seg button.off{opacity:.5;cursor:default}
.lat.fun .pool .mkt{position:relative}
.lat.fun .pool{z-index:4}
.lat.fun .pool .mktwhy{display:none;position:absolute;left:0;top:calc(100% + 6px);z-index:5;max-width:min(320px,80vw);font-size:13px;line-height:1.35;padding:7px 10px;border-radius:10px;background:var(--ang-surface,#fff);color:var(--ang-text,#061a32);border:1px solid var(--ang-border,#eef1f5);box-shadow:0 4px 14px rgba(6,26,50,.14);color:var(--bad-ink,#7e1f28)}.lat.fun .pool .mktwhy.on{display:block}
.lat.fun .addstage.refused{border-color:var(--warn,#c2620a)}
.lat.fun .stage.fix{box-shadow:inset 3px 0 0 var(--warn,#c2620a)}
.lat.fun .stage .setrow.off{opacity:.5}
.lat.fun .stage.grab .fixnote{margin-left:66px}
.lat.fun .stage .fixnote{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-left:34px;padding:8px 10px;border-radius:10px;background:var(--ang-field,#f4f6f9);border:1px solid var(--ang-border,#eef1f5)}
.lat.fun .stage .fixnote .w{display:flex;gap:8px;align-items:center;font-size:13px;color:var(--bad-ink,#7e1f28)}
.lat.fun .stage .fixnote .w svg{color:var(--warn,#c2620a);flex:none}
.lat.fun .stage .fixnote button.swap svg{flex:none}
.lat.fun .stage .fixnote button.swap.bin svg{color:var(--bad,#c0392b)}
.lat.fun .stage .fixnote button.swap{margin-left:auto;display:inline-flex;gap:6px;align-items:center;width:auto;min-height:36px;padding:6px 14px;border-radius:999px;font-weight:600;font-size:13px;white-space:normal;text-align:left}
.lat.fun.ro .stage{cursor:default}
.lat.fun .stage .tfro{font-size:13px;opacity:.8}
.lat.fun .stage .labro{flex:1 1 140px;font-weight:600}
@media (max-width:640px){.lat.fun .pool .ctrls{flex-direction:column;align-items:stretch}.lat.fun .pool select{min-height:44px}
  .lat.fun .stage{margin-left:0 !important;margin-right:0 !important}
  .lat.fun .stage .setrow,.lat.fun .stage.grab .setrow,.lat.fun .stage.grab .q{padding-left:0}.lat.fun .stage .ctl button{min-height:44px;width:44px}
  .lat.fun .stage .grip{min-width:40px;min-height:44px}.lat.fun .stage .ctl{width:auto;margin-left:auto}
  .lat.fun .stage .ctl button.bin{width:44px;min-height:44px;flex:none}
  .lat.fun .stage input.lab{order:5;flex:1 1 100%;min-height:44px}  /* the stage's name on its own row: never cut off (UI review, 19 Dec 2026) */
  .lat.fun .stage select.tf{min-height:44px}
  .lat.fun .stage .top{flex-wrap:wrap}.lat.fun .stage .top > .ctl{order:4}
  .lat.fun .pool .ctrls > *{min-width:0;max-width:100%}.lat.fun .pool{overflow-x:clip}
  .lat.fun .stage .fixnote,.lat.fun .stage.grab .fixnote{margin-left:0}.lat.fun .stage .fixnote button.swap{margin-left:0;min-height:44px}
  .lat.fun .pool .mkt{width:100%;flex:none}.lat.fun .pool .mkt .seg{flex:1 1 auto;min-width:0;overflow-x:auto}
  .lat.fun .pool .mkt .seg button{min-height:36px;padding:5px 8px}}
@media (pointer:coarse){.lat.fun .pool .mkt .seg button{min-height:40px}.lat.fun .stage .grip{min-width:44px;min-height:44px}}
"""

JS = r"""
export default function funnelStages(component) {
  component.__redraw = () => funnelStages(component);
  const { data, setTriggerValue, parentElement } = component;
  const state = data || {};
  const lib = state.library || {sets: [], perspectives: []};
  const stages = state.stages || [];
  const scope = state.scope || "f";
  window.__funSel = window.__funSel || {};
  let sel = window.__funSel[scope];
  if (sel === undefined || sel === null || sel >= stages.length) sel = null;

  Array.from(parentElement.children).filter((c) => c.classList && c.classList.contains("lat")).forEach((c) => c.remove());
  const ro = !!state.readonly;            // a provided funnel: shown the same way, nothing can be changed
  const root = el("div", "lat prism fun" + (ro ? " ro" : ""));
  parentElement.appendChild(root);
""" + lattice_component.SPLITTER_JS + prism_component.SET_LIBRARY_JS + canvas_tiles.js() + r"""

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
    b.addEventListener("click", (e) => { e.stopPropagation(); onClick(e); });
    return b;
  }
  function act(op, extra) {
    setTriggerValue("action", JSON.stringify(Object.assign({op: op, nonce: Date.now() + Math.random()}, extra || {})));
  }
  function redraw() { if (component.__redraw) component.__redraw(); }
  function select(i) { window.__funSel[scope] = (sel === i ? null : i); redraw(); }
  function dropped(e) {
    try { const d = JSON.parse(e.dataTransfer.getData("text/plain") || "{}"); return d.type === "set" ? d.key : null; }
    catch (err) { return null; }
  }
  // A Set this market can't use (12 Dec 2026): the stage shows a dashed amber outline and one line saying why, the
  // pointer shows "not allowed", and the drop does nothing. Nothing else moves: the line takes the place of the stage's question while the Set is held over it.
  function refuseNote(node, why) {
    const at = node.querySelector(":scope > .q") || node;   // in place of the stage's question line: the Set stays in view
    let r = at.querySelector(":scope > .refuse");
    if (!r) { r = el("div", "refuse"); r.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><path d="m4.9 4.9 14.2 14.2"></path></svg>')); r.appendChild(el("span", "", "")); at.appendChild(r); }
    r.lastChild.textContent = why;
  }
  function dropZone(node, onSet) {
    node.addEventListener("dragover", (e) => {
      const d = window.__dragSet;
      if (d && d.misfit) {                       // no preventDefault: the browser shows "not allowed" and won't drop
        e.dataTransfer.dropEffect = "none";
        node.classList.add("refused"); refuseNote(node, d.misfit);
        return;
      }
      e.preventDefault(); node.classList.add("over");
    });
    node.addEventListener("dragleave", () => { node.classList.remove("over"); node.classList.remove("refused"); });
    node.addEventListener("drop", (e) => {
      e.preventDefault(); node.classList.remove("over"); node.classList.remove("refused");
      const d = window.__dragSet;
      if (d && d.misfit) return;
      const key = dropped(e);
      if (key) onSet(key);
    });
  }
  const full = stages.length >= (state.max_stages || 5);

  // ------------------------------------------------------------------ the Set list (shared with Radar)
  const libCol = el("div", "col lib");
  if (!ro) {
  root.appendChild(libCol);
  window.__funLib = window.__funLib || {};
  setLibrary(libCol, {sets: lib.sets, cards: lib.cards, noOptions: true, perspectives: lib.perspectives, familyNames: lib.family_names, showProvided: state.show_provided,
    mem: window.__funLib, title: T("What should each stage check?"),
    hint: T("Drag a Set onto a stage, or select a stage and tap +. Direction and timeframe come from the funnel and the stage."),
    addTitle: (s) => sel !== null ? T("Use {name} in stage {n}", {name: s.name, n: sel + 1})
                    : (full ? T("Select a stage first (a funnel has at most {n} stages)", {n: state.max_stages || 5})
                            : T("Add a stage that checks {name}", {name: s.name})),
    addDisabled: () => sel === null && full,
    onAdd: (s) => sel !== null ? act("set", {stage: sel, set: s.key}) : act("add", {set: s.key}),
    onOpen: (s) => act("open_set", {set: s.key})});
  }

  // ------------------------------------------------------------------ the funnel
  const mid = el("div", "mid");
  root.appendChild(mid);
  if (!ro) addSplitter(root, libCol, mid);
  const hd = el("div", "hd");
  hd.appendChild(el("h3", "", T("Stages")));
  hd.appendChild(el("span", "muted", state.intro || ""));
  mid.appendChild(hd);
  const box = el("div", "stages");
  mid.appendChild(box);
  const tfs = state.timeframes || [];
  const n = stages.length;

  // ------------------------------------------------------------------ the pool, at the wide top of the funnel
  const pl = state.pool;
  if (pl) {
    const pb = el("section", "pool");      // not a div, so the stages keep their nth-of-type numbers
    pb.appendChild(el("span", "pk", T("Pool")));
    pb.appendChild(el("span", "pq", T("Which assets the funnel starts from")));
    if (pl.help) { const h = el("span", "hlp", "?"); h.title = pl.help; h.setAttribute("aria-label", pl.help); pb.appendChild(h); }
    const ctrls = el("div", "ctrls");
    if (ro) {
      ctrls.appendChild(el("span", "ro", pl.summary || ""));
    } else {
      const send = () => act("pool", {top: Number(size.value), min_volume: Number(vol.value), watchlist_only: wl.checked});
      const pick = (labelText, opts, cur) => {
        const lab = el("label", "", labelText);
        const sel_ = el("select", "");
        opts.forEach(([v, words]) => { const o = el("option", "", words); o.value = String(v); if (v === cur) o.selected = true; sel_.appendChild(o); });
        sel_.addEventListener("change", send);
        lab.appendChild(sel_); ctrls.appendChild(lab);
        return sel_;
      };
      if ((pl.markets || []).length) {             // the pool's market (12 Dec 2026)
        const lab = el("span", "mkt"); lab.appendChild(el("span", "", T("Market")));
        const seg = el("div", "seg"); seg.setAttribute("role", "radiogroup"); seg.setAttribute("aria-label", T("Market"));
        const why = el("span", "mktwhy", "");      // a greyed market says why when tapped (no hover on a phone)
        pl.markets.forEach(([k, words, closed]) => {
          const b = button(words, "", () => {
            if (closed && k !== pl.market) {
              why.textContent = closed; why.classList.add("on");
              clearTimeout(why._hide); why._hide = setTimeout(() => why.classList.remove("on"), 4000);
              return;
            }
            why.classList.remove("on");
            if (k !== pl.market) act("market", {market: k});
          });
          b.setAttribute("role", "radio"); b.setAttribute("aria-checked", k === pl.market ? "true" : "false");
          if (k === pl.market) b.classList.add("on");
          if (closed && k !== pl.market) { b.classList.add("off"); b.setAttribute("aria-disabled", "true"); b.title = closed; }
          seg.appendChild(b);
        });
        lab.appendChild(seg); ctrls.appendChild(lab);
        if (pl.markets.some((m) => m[2])) {         // the tooltip floats under the buttons: nothing moves
          why.setAttribute("role", "status"); lab.appendChild(why);
          why.addEventListener("click", () => why.classList.remove("on"));   // tap it away at once
        }
      }
      const size = pick(T("Size"), pl.sizes || [], pl.top || 0);
      const vol = pick(T("Traded a day, at least"), pl.floors || [], pl.min_volume || 0);
      const wlab = el("label", "");
      const wl = el("input", ""); wl.type = "checkbox"; wl.checked = !!pl.watchlist_only;
      wl.addEventListener("change", send);
      wlab.appendChild(wl); wlab.appendChild(document.createTextNode(T("Only my watchlist")));
      if (pl.watch_help) wlab.title = pl.watch_help;
      ctrls.appendChild(wlab);
    }
    pb.appendChild(ctrls);
    box.appendChild(pb);
  }

  // ⠿ Move a stage by dragging its handle (mouse, pen or finger: only the handle starts a drag, so touching the rest
  // of the card still scrolls the page), or with the arrow keys. The other stages slide apart to show where it lands;
  // near the top or bottom of the screen the page scrolls so every stage can be reached.
  function grip(card, from) {
    const h = el("span", "grip", "⠿");
    h.title = T("Drag to check this stage earlier or later");
    h.setAttribute("aria-label", T("Drag to reorder stage {n}", {n: from + 1}));
    h.setAttribute("role", "button"); h.tabIndex = 0;
    const go = (to) => { window.__funSel[scope] = null; act("moveto", {stage: from, to: to}); };
    h.addEventListener("keydown", (e) => {
      const to = e.key === "ArrowUp" ? from - 1 : e.key === "ArrowDown" ? from + 1 : -1;
      if (to < 0 || to >= n) return;
      e.preventDefault(); go(to);
    });
    h.addEventListener("click", (e) => e.stopPropagation());
    h.addEventListener("pointerdown", (e) => {
      e.preventDefault(); e.stopPropagation();
      h.setPointerCapture(e.pointerId);
      const cards = [...box.querySelectorAll(":scope > .stage")];
      const startScroll = window.scrollY;
      const tops = cards.map((x) => { const b = x.getBoundingClientRect(); return b.top + window.scrollY + b.height / 2; });
      const startY = e.clientY;
      let to = from, lastY = e.clientY, timer = null;
      card.classList.add("dragging");
      const place = () => {
        const dy = lastY - startY + (window.scrollY - startScroll);
        card.style.transform = "translateY(" + dy + "px)";
        const y = tops[from] + dy;
        to = tops.filter((m, i) => i !== from && m < y).length;
        cards.forEach((x, i) => {
          if (i === from) return;
          const shift = from < to && i > from && i <= to ? -1 : from > to && i < from && i >= to ? 1 : 0;
          x.style.transform = shift ? "translateY(" + shift * (card.offsetHeight + 8) + "px)" : "";
        });
      };
      const edge = () => {                      // keep scrolling while held near the top or bottom edge
        const step = lastY < 70 ? -12 : lastY > window.innerHeight - 70 ? 12 : 0;
        if (step) { window.scrollBy(0, step); place(); }
      };
      const move = (ev) => { lastY = ev.clientY; place(); };
      const up = () => {
        clearInterval(timer);
        h.removeEventListener("pointermove", move); h.removeEventListener("pointerup", up); h.removeEventListener("pointercancel", up);
        cards.forEach((x) => { x.style.transform = ""; }); card.classList.remove("dragging");
        if (to !== from) go(to);
      };
      timer = setInterval(edge, 30);
      h.addEventListener("pointermove", move); h.addEventListener("pointerup", up); h.addEventListener("pointercancel", up);
    });
    return h;
  }

  stages.forEach((st, i) => {
    const card = el("div", "stage" + (sel === i ? " sel" : "") + (st.misfit && !ro ? " fix" : ""));
    const inset = Math.round(i * 4 * (5 / Math.max(n, 3)));            // narrower down the funnel
    card.style.marginLeft = inset + "%"; card.style.marginRight = inset + "%";
    if (!ro) {
    card.title = sel === i ? T("Selected: tap + on a Set to use it here (tap again to unselect)")
                           : T("Tap to select this stage, then + on a Set to use it here");
    card.addEventListener("click", (e) => { if (!e.target.closest("input,select,button,details")) select(i); });
    dropZone(card, (key) => act("set", {stage: i, set: key}));
    }
    const top = el("div", "top");
    if (!ro && n > 1) { top.appendChild(grip(card, i)); card.classList.add("grab"); }
    const num = el("span", "num", st.icon || String(i + 1));
    num.title = T("Stage {i} of {n}", {i: i + 1, n: n}); num.setAttribute("aria-label", num.title);
    top.appendChild(num);
    if (ro) {
      top.appendChild(el("span", "labro", st.label || T("Stage {i}", {i: i + 1})));
      const w = tfs.find(([k]) => k === st.timeframe);
      top.appendChild(el("span", "tfro", "⏱ " + (w ? w[1] : st.timeframe)));
    } else {
    const lab = el("input", "lab"); lab.value = st.label || ""; lab.maxLength = 60;
    lab.setAttribute("aria-label", T("Name of stage {i}", {i: i + 1})); lab.placeholder = T("Stage {i}", {i: i + 1});
    lab.addEventListener("change", () => act("label", {stage: i, label: lab.value}));
    top.appendChild(lab);
    const tf = el("select", "tf");
    tf.title = T("When this stage is checked: at each close of this candle (the Set’s readings keep their own timeframes)");
    tf.setAttribute("aria-label", tf.title);
    tfs.forEach(([k, words, mkt]) => {        // a timeframe this market has no candles for, or this Set doesn't offer, is greyed, with why
      const no = mkt || (st.charts && st.charts.indexOf(k) < 0 ? T("This Set isn’t offered on this chart") : null);
      const o = el("option", "", "⏱ " + words + (no && k !== st.timeframe ? " · " + no : "")); o.value = k; if (no) o.title = no;
      if (k === st.timeframe) o.selected = true; else if (no) o.disabled = true;
      tf.appendChild(o);
    });
    tf.addEventListener("change", () => act("tf", {stage: i, tf: tf.value}));
    top.appendChild(tf);
    const ctl = el("div", "ctl");
    if (n > (state.min_stages || 2)) {           // a quiet bin (10 Dec 2026), as on the agreed board
      const rm = button("", T("Remove this stage"), () => { window.__funSel[scope] = null; act("remove", {stage: i}); }, "bin");
      rm.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"></path><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"></path><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>'));
      ctl.appendChild(rm);
    }
    top.appendChild(ctl);
    }
    card.appendChild(top);
    if (st.question) {                       // the stage's question in plain words, and what passing it makes an asset
      const q = el("div", "q");
      q.appendChild(el("span", "qq", st.question));
      if (st.outcome) q.appendChild(el("span", "qo", "→ " + st.outcome));
      card.appendChild(q);
    }
    const row = el("div", "setrow");
    if ((st.tiles || []).length) row.appendChild(ctTiles(st.tiles, (st.tiles.length < 3 ? 84 : 72), 42));   // the Set's pictures
    const nm = el("span", "setnm", st.set_name || T("No Set"));
    if (st.set_line) nm.title = st.set_line;
    row.appendChild(nm);
    if (!(st.tiles || []).length) {          // no pictures (an empty stage): the little icons, as before
      const pv = el("span", "pv");
      (st.icons || []).forEach((p) => { const x = el("span", "", p.icon); x.title = p.hover; x.setAttribute("aria-label", p.hover); pv.appendChild(x); });
      row.appendChild(pv);
    }
    if (st.upgrade && !ro) {
      const up = button(st.upgrade, T("Use the newer version of this Set. Saving then starts every asset again."),
                        () => act("upgrade", {stage: i}), "pill upd");
      row.appendChild(up);
    }
    card.appendChild(row);
    if (st.misfit && !ro) {                  // can't work for the pool's market: the reason and the fix, if there is one
      row.classList.add("off");
      const fx = el("div", "fixnote");
      const w = el("span", "w"); w.appendChild(ctParse('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"></path><path d="M12 9v4"></path><path d="M12 17h.01"></path></svg>')); w.appendChild(el("span", "", st.misfit)); fx.appendChild(w);
      if (st.swap) {
        const b = button("", st.swap, () => act(st.swap_kind === "remove" ? "remove" : "swap", {stage: i}), "ghost swap" + (st.swap_kind === "remove" ? " bin" : ""));
        b.appendChild(ctParse(st.swap_kind === "remove"   // remove has the bin; swap has the arrows (style guide: one meaning per icon)
          ? '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"></path><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"></path><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"></path></svg>'
          : '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 3 4 7l4 4"></path><path d="M4 7h16"></path><path d="m16 21 4-4-4-4"></path><path d="M20 17H4"></path></svg>')); b.appendChild(el("span", "", st.swap));
        fx.appendChild(b);
      }
      card.appendChild(fx);
    }
    box.appendChild(card);
  });
  if (!full && !ro) {
    const add = el("div", "addstage", T("➕ Drop a Set here to add a stage"));
    add.title = T("Or tap + on a Set with no stage selected");
    dropZone(add, (key) => act("add", {set: key}));
    box.appendChild(add);
  }
  const spout = el("div", "spout", T("✅ Candidates"));
  spout.title = T("Assets that hold every stage");
  box.appendChild(spout);
}
"""

JS = i18n.js_ready(JS)
_COMPONENT = None


def component():
    global _COMPONENT
    if _COMPONENT is None:
        import streamlit as st

        _COMPONENT = i18n.with_words(st.components.v2.component("funnel_stages", js=i18n.js_ready(JS), css=CSS), JS)
    return _COMPONENT
