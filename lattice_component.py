"""
The Lattice Group editor's browser component (docs/design/lattice_prism.md §7, build stage 4).

It draws the editor and sends the edited model back as one JSON string ("model"). It decides nothing: Python
(lattice_editor.py) cleans the model, checks it with the engine's validator, writes the description and sends
everything back to be drawn. Drag and drop for mouse users, a + button for touch screens. All text from the page
is inserted with textContent, never as HTML.
"""

from __future__ import annotations

import canvas_tiles
import i18n

# The left panel (signals, Groups, Sets, Watchlist) can be dragged wider or narrower on a computer; the width is
# remembered in this browser and shared by the Group, Set and Prism pages. Double-click the divider to reset it.
SPLITTER_JS = """
  function addSplitter(root, lib, mid) {
    const KEY = "angLatLibW";
    // The Checks / "What this returns" columns under the editor follow the same divider (a page-wide variable).
    if (!document.getElementById("ang-lat-split-style")) {
      const st = document.createElement("style");
      st.id = "ang-lat-split-style";
      st.textContent = "@media (min-width: 641px){" +
        "[class*='st-key-lat_checks_'] [data-testid='stHorizontalBlock'] > [data-testid='stColumn']:first-child" +
        "{flex:0 0 var(--lat-lib-w, 260px) !important;width:var(--lat-lib-w, 260px) !important;min-width:0 !important}" +
        "[class*='st-key-lat_checks_'] [data-testid='stHorizontalBlock'] > [data-testid='stColumn']:nth-child(2)" +
        "{flex:1 1 0 !important;width:auto !important;min-width:0 !important}}";
      document.head.appendChild(st);
    }
    const share = () => {
      const w = Math.round(lib.getBoundingClientRect().width);
      if (w > 0) document.documentElement.style.setProperty("--lat-lib-w", w + "px");
    };
    try { const w = parseInt(window.localStorage.getItem(KEY) || "", 10); if (w) root.style.setProperty("--lib-w", w + "px"); } catch (e) {}
    requestAnimationFrame(share);
    const bar = document.createElement("div");
    bar.className = "split";
    bar.title = T("Drag to make this panel wider or narrower (double-click to reset)");
    bar.setAttribute("role", "separator");
    bar.setAttribute("aria-orientation", "vertical");
    root.insertBefore(bar, mid);
    bar.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      bar.setPointerCapture(ev.pointerId);
      bar.classList.add("on");
      const left = lib.getBoundingClientRect().left, most = Math.max(220, root.getBoundingClientRect().width * 0.6);
      const move = (e) => {
        const w = Math.round(Math.min(most, Math.max(180, e.clientX - left)));
        root.style.setProperty("--lib-w", w + "px");
        share();
      };
      const up = () => {
        bar.classList.remove("on");
        bar.removeEventListener("pointermove", move);
        bar.removeEventListener("pointerup", up);
        bar.removeEventListener("pointercancel", up);
        try { window.localStorage.setItem(KEY, String(parseInt(root.style.getPropertyValue("--lib-w"), 10) || 260)); } catch (e) {}
      };
      bar.addEventListener("pointermove", move);
      bar.addEventListener("pointerup", up);
      bar.addEventListener("pointercancel", up);
    });
    bar.addEventListener("dblclick", () => {
      root.style.removeProperty("--lib-w");
      requestAnimationFrame(share);
      try { window.localStorage.removeItem(KEY); } catch (e) {}
    });
  }
"""

CSS = """
/* Set cards: trading ideas, options on the card, plan labels (18 Nov 2026) */
.lat .provhead{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:6px 0 2px;font-weight:600}
.lat .provhead .ec{display:inline-flex;gap:4px}
.lat .scanec{display:inline-flex;gap:4px}
.lat .scanec button{width:26px;height:26px;min-height:26px;padding:0;display:inline-flex;align-items:center;justify-content:center}
.lat .provhead .ec button{width:26px;height:26px;min-height:26px;padding:0;display:inline-flex;align-items:center;justify-content:center}
.lat details.idea{margin:2px 0 6px}
.lat details.idea>summary{list-style:none;cursor:pointer;padding:6px 2px;border-bottom:1px solid rgba(127,127,127,.3);margin-bottom:6px}
.lat details.idea>summary::-webkit-details-marker{display:none}
.lat details.idea>summary .t{font-weight:700}
.lat details.idea>summary .t::before{content:"▸ ";opacity:.7}
.lat details.idea[open]>summary .t::before{content:"▾ "}
.lat details.idea>summary .s{display:block;font-size:.85em;opacity:.75;padding-left:1.1em}
.lat details.idea>summary .cnt{float:right;font-size:.8em;opacity:.6}
.lat .chip .opts{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.lat .chip .seg{display:inline-flex;border:1px solid rgba(127,127,127,.45);border-radius:6px;overflow:hidden}
.lat .chip .seg button{border:0;border-radius:0;min-height:28px;padding:2px 8px;font-size:.8em;background:transparent}
.lat .chip .seg button.on{background:#0f766e;color:#fff}
.lat .ptag{display:inline-block;font-size:10px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;
  border-radius:999px;padding:2px 7px;color:#fff;margin-left:6px;vertical-align:middle;cursor:help}
.lat .chip.locked{border-style:dashed;cursor:not-allowed}
.lat .chip.locked .dim{opacity:.32;filter:grayscale(1)}
.lat .fam .what{font-size:.85em;opacity:.8}
.lat .chip .vars{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}
.lat .chip .vars button{min-height:28px;padding:2px 9px;border-radius:999px;font-size:.8em}
.lat .chip .vars button.on{background:#0f766e;color:#fff;border-color:#0f766e}
.lat .chip .vars button.lk{border-style:dashed;opacity:.5}
.lat{font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;color:inherit;display:flex;flex-wrap:wrap;gap:14px}
.lat *{box-sizing:border-box}
.lat .col{background:rgba(127,127,127,.06);border:1px solid rgba(127,127,127,.25);border-radius:12px;padding:12px}
.lat .lib{flex:0 0 var(--lib-w,260px);max-width:none;max-height:760px;overflow:auto}
.lat .split{flex:0 0 10px;margin:0 -12px;align-self:stretch;cursor:col-resize;position:relative;touch-action:none;z-index:2}
.lat .split::after{content:"";position:absolute;left:3px;top:50%;width:4px;height:48px;margin-top:-24px;border-radius:999px;background:#9ca3af}
.lat .split:hover::after,.lat .split.on::after{background:#111827}
html.angstrom-night .lat .split::after{background:#6b7280}
html.angstrom-night .lat .split:hover::after,html.angstrom-night .lat .split.on::after{background:#e5e7eb}
.lat .mid{flex:999 1 360px;min-width:0;display:flex;flex-direction:column;gap:14px}
.lat .cat{font-size:11px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;margin:10px 0 4px}
.lat .chip{display:flex;align-items:center;gap:8px;padding:6px 6px 6px 10px;margin-bottom:4px;border-radius:8px;
  border:1px solid rgba(127,127,127,.3);background:rgba(127,127,127,.06);cursor:grab}
.lat .chip .nm{flex:1 1 auto;min-width:0}
.lat .badge{font-size:11px;color:#b7791f}
.lat button{font:inherit;cursor:pointer;border-radius:8px;border:1px solid rgba(127,127,127,.4);
  background:transparent;color:inherit;min-height:36px;padding:4px 10px}
.lat button:disabled{opacity:.4;cursor:not-allowed}
.lat button.on{background:#0f766e;border-color:#0f766e;color:#fff;font-weight:600}
.lat button.sq{width:36px;height:36px;min-height:36px;padding:0;flex:0 0 36px;align-self:center}
.lat .chip:has(details[open])>button.sq{align-self:flex-start;margin-top:4px}
.lat input,.lat select{font:inherit;color:inherit;background:rgba(127,127,127,.08);border:1px solid rgba(127,127,127,.4);
  border-radius:8px;padding:6px 8px;min-height:36px}
/* The open list of a dropdown is drawn by the browser on its own background; with the page's light text (night
   mode) the other choices were invisible. Give the list explicit colours, dark in night mode. */
.lat select option{color:#111827;background:#ffffff}
html.angstrom-night .lat select{color-scheme:dark}
html.angstrom-night .lat select option{color:#f3f4f6;background:#1f2937}
.lat input.wide{width:100%}
.lat .found{flex-basis:100%;display:flex;flex-direction:column;align-items:stretch;gap:2px;margin-top:4px;
  max-height:220px;overflow:auto;border:1px solid rgba(127,127,127,.35);border-radius:8px;padding:4px}
.lat .found .pick{text-align:left;background:none;border:0;border-radius:6px;padding:6px 8px;color:inherit;font:inherit;
  cursor:pointer}
.lat .found .pick:hover{background:rgba(37,99,235,.15)}
.lat .drop{border:2px dashed rgba(127,127,127,.45);border-radius:12px;padding:10px;min-height:120px;
  display:flex;flex-direction:column;gap:8px}
.lat .drop.over{border-color:#0f766e;background:rgba(15,118,110,.08)}
.lat .card{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px 10px;border-radius:10px;
  border:1px solid rgba(127,127,127,.3);background:rgba(127,127,127,.05)}
.lat .card .nm{flex:1 1 160px;min-width:0;font-weight:600}
.lat .cat.sub{font-size:10px;opacity:.55;margin:8px 0 3px 4px}
.lat .set{display:inline-flex;flex-wrap:wrap;align-items:center;gap:4px}
.lat .set input,.lat .set select{padding:2px 4px}
.lat .card .nopic{display:block;width:72px}
.lat .card .nm .kind{font-weight:400;font-size:11px;opacity:.65;margin-bottom:1px}
.lat .card .nm{overflow-wrap:anywhere}
.lat .card .nm .sub{font-weight:400;font-size:12px;opacity:.7;margin-top:1px}
.lat .muted{opacity:.72;font-size:12px}
.lat .pvf{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0 6px}
.lat .pvf button{min-width:36px;min-height:32px;padding:2px 6px;font-size:15px;border-radius:8px;
  border:1px solid rgba(127,127,127,.35);background:transparent;cursor:pointer}
.lat .pvf button.on{border-color:#0f766e;background:rgba(15,118,110,.12)}
.lat .pv{display:inline-flex;gap:2px;margin-left:6px;font-size:13px;vertical-align:middle}
.lat .pv span{cursor:help}
.lat .tag{font-size:11px;padding:2px 8px;border-radius:999px;border:1px solid rgba(127,127,127,.4);
  font-family:ui-monospace,monospace;opacity:.85}
.lat .grip{cursor:grab;touch-action:none;user-select:none;font-size:20px;line-height:1;padding:6px 4px;opacity:.6;
  min-width:24px;text-align:center}
.lat .grip:active{cursor:grabbing}
.lat .rule.dragging{position:relative;z-index:5;box-shadow:0 6px 18px rgba(0,0,0,.25);opacity:.95}
.lat .rule{transition:transform .12s}
.lat .rule.dragging{transition:none}
.lat .clause{display:flex;flex-wrap:wrap;align-items:center;gap:6px;flex-basis:100%;min-width:0;max-width:100%}
.lat .clause>select{min-width:0;max-width:100%;flex:0 1 auto}
.lat .clause>select:first-of-type{flex:1 1 8em;width:0}
.lat button.del{color:#dc2626;border-color:rgba(220,38,38,.45)}
.lat .rule{display:flex;flex-wrap:wrap;align-items:center;gap:6px;padding:8px;border-radius:10px;
  background:rgba(127,127,127,.07);margin-bottom:8px}
.lat .num{width:28px;height:28px;border-radius:999px;border:1px solid rgba(127,127,127,.4);display:inline-flex;
  align-items:center;justify-content:center;font-family:ui-monospace,monospace}
.lat .lbl{font-weight:600;padding:4px 8px;border-radius:6px;background:rgba(15,118,110,.12)}
.lat .fixed{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px;border-radius:10px;
  border:1px dashed rgba(127,127,127,.45);margin-bottom:8px;min-width:0;max-width:100%;box-sizing:border-box}
.lat .fixed .rule{min-width:0;max-width:100%;box-sizing:border-box}
.lat .fixed .rule select{max-width:100%;min-width:0}
.lat h3{font-size:14px;margin:0 0 8px}
.lat .hd{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:8px}
.lat .hd h3{margin:0}
.lat details.prov{border:1px solid rgba(127,127,127,.3);border-radius:10px;padding:4px 8px;margin:6px 0 8px;
  background:rgba(127,127,127,.04)}
.lat details.prov>summary{cursor:pointer;font-size:12px;letter-spacing:.04em;opacity:.8;padding:6px 0;min-height:28px}
@media (max-width:640px),(pointer:coarse) and (max-width:900px){.lat .lib{max-width:none;flex-basis:100%;max-height:380px}.lat:not(.prism):not(.fun) .lib{max-height:none;overflow:visible}.lat .mid{flex-basis:100%}.lat .split{display:none}}
/* 18 Dec 2026: the approved Groups page (mock-up v7, checked as an iPhone renders it) */
.lat .mstrip{display:inline-flex;align-items:center;gap:2px;vertical-align:middle;cursor:help;border-radius:8px;padding:2px}
.lat .mstrip:focus-visible{outline:2px solid #2f6fd0;outline-offset:1px}
.lat .mstrip .mi{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:6px;color:var(--c);background:color-mix(in srgb,var(--c) 13%,transparent)}
.lat .mstrip .mi svg{width:13px;height:13px}
.lat .mstrip .mi.off{color:var(--grey,#8a94a3);opacity:.55;background:transparent;box-shadow:inset 0 0 0 1px var(--ang-border,#eef1f5)}
.lat .mrow{display:block;margin:2px 0}
.mtip{position:fixed;z-index:1000;background:var(--ang-raised,var(--ang-surface,#fff));color:var(--ang-text,#061a32);border:1px solid var(--ang-border,#eef1f5);border-radius:10px;padding:8px 10px;font-size:13px;box-shadow:0 6px 20px rgba(6,26,50,.14);display:grid;gap:4px}
.mtip[hidden]{display:none}
.mtip .tr{display:flex;align-items:center;gap:8px}
.mtip .tr .ic{display:inline-grid;color:var(--c);flex:none}.mtip .tr .ic svg{width:15px;height:15px}
.mtip .tr.off .ic{color:var(--grey,#8a94a3)}.mtip .tr.off span{color:var(--bad-ink,#7e1f28)}
.lat .sq.del.trash{color:var(--bad,#c2333f);background:transparent;display:inline-grid;place-items:center}
.lat .drop{container-type:inline-size;container-name:drop}
.lat .drop .card{position:relative;display:grid !important;grid-template-columns:76px 210px minmax(0,1fr);align-items:start;column-gap:12px;padding-right:60px}
.lat .drop .card > .nm{min-width:0}
.lat .drop .card .ctrls{display:flex;flex-wrap:wrap;align-items:flex-start;gap:6px;min-width:0}
.lat .drop .card .ctrls > select{order:1}
.lat .drop .card .ctrls > button[aria-pressed]{order:2}
.lat .drop .card .ctrls::after{content:"";flex-basis:100%;order:3}
.lat .drop .card .ctrls > .tag{order:4;margin-top:6px}
.lat .drop .card .ctrls > .set{order:5}
.lat .drop .card .ctrls > .hd{order:6}
.lat .drop .setcard .ctrls > .hd{order:2}.lat .drop .setcard .ctrls > select{width:96px}
.lat .drop .setcard .ctrls > .tag.gives{font-family:inherit}
.lat .drop .card > .sq.del{position:absolute;top:10px;right:10px;margin:0}
.lat .chip.card{position:relative;padding-right:52px}
.lat .chip.card > button[aria-label^="Add"]{position:absolute;top:10px;right:10px;margin:0}
.lat .rule{position:relative;padding-right:10px;container-type:inline-size;container-name:rule}
.lat .rule > .rmrule{position:absolute;top:8px;right:10px;margin:0}
.lat .rule > .muted{margin-right:48px}
.lat .rule.setline{padding-right:60px}
.lat .fixed{position:relative}.lat .fixed > .hd:first-child{padding-right:52px}
.lat .fixed > .hd:first-child > .sq.del.trash{position:absolute;top:8px;right:8px;margin:0}
.lat .tag{font-family:inherit}
.lat .clause{display:grid;grid-template-columns:56px 52px minmax(200px,1fr) 120px 96px minmax(0,175px) 44px;grid-template-areas:"and pic read cmp val unit del";align-items:center;gap:6px;width:100%;box-sizing:border-box}
.lat .clause > *{margin:0;min-width:0}
.lat .clause > .andsp{grid-area:and;height:36px}
.lat .clause > .ctpic{grid-area:pic}
.lat .clause > select[aria-label="Reading"]{grid-area:read;width:100%}
.lat .clause > select[aria-label="Event"]{grid-area:cmp;width:100%}
.lat .clause > select[aria-label="Comparison"]{grid-area:cmp;width:100%}
.lat .clause > select[aria-label="Event"] + select[aria-label="Comparison"]{display:none}
.lat .clause > input[aria-label="Value"]{grid-area:val;width:100%;box-sizing:border-box}
.lat .clause > .muted{grid-area:unit}
.lat .clause > select[aria-label="Label"]{grid-area:val;grid-column-end:span 2;width:100%}
.lat .clause > .sq.del{grid-area:del;justify-self:end}
.lat .provhead{display:flex;align-items:center;gap:6px}.lat .provhead>span:first-child{flex:1;min-width:0}.lat .provhead .ec{flex:none}
.lat .ctf svg{max-width:100%;height:auto}
.lat .card select{min-width:64px}
.lat .lib{min-width:0;max-width:100%}
@container drop (max-width:820px){.lat .drop .card{grid-template-columns:76px minmax(0,1fr);padding-right:12px}.lat .drop .card > .nm{padding-right:48px}.lat .drop .card .ctrls{grid-column:1/-1;margin-top:8px}}
@container rule (max-width:780px){.lat .clause{grid-template-columns:56px 52px 120px 96px minmax(0,1fr) 44px;grid-template-areas:"and pic read read read del" ". . cmp val unit ."}}
@container rule (max-width:470px){.lat .clause{grid-template-columns:40px minmax(0,.78fr) minmax(0,1.22fr) 44px;column-gap:4px;grid-template-areas:"and read read del" "cmp cmp val val" "unit unit unit unit"}.lat .clause > .andsp{width:100%;min-width:0;padding:0 2px;font-size:13px;text-align:center;height:44px}.lat .clause > .ctpic{display:none}.lat .rule > .muted{display:none}.lat .rule > input{flex:1 1 180px;min-width:0;margin-right:52px}}
@container rule (max-width:300px){.lat .clause{grid-template-columns:36px 60px minmax(0,1fr) 44px;grid-template-areas:"and . . del" "read read read read" "cmp cmp val val" "unit unit unit unit"}.lat .clause > select[aria-label="Label"]{grid-area:val}.lat .rule > input{flex:1 1 180px;margin-right:52px}.lat .rule > .clause:first-of-type{grid-template-areas:"read read read del" "cmp cmp val val" "unit unit unit unit"}.lat .rule > .clause:first-of-type > .andsp{display:none}}
@media (max-width:640px),(pointer:coarse) and (max-width:900px){
 .lat .drop .card .ctrls{flex-basis:100%;display:grid !important;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px;align-items:center;width:100%}
 .lat .drop .card .ctrls::after{display:none}
 .lat .drop .card .ctrls > *{margin:0 !important;order:0 !important}
 .lat .drop .card .ctrls > .tag{grid-row:1;grid-column:1/-1;justify-self:start}
 .lat .drop .card .ctrls > select{grid-row:2;grid-column:1;width:100%}
 .lat .drop .card .ctrls > .set{grid-row:3;grid-column:1/-1;justify-self:stretch;display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:6px 10px}
 .lat .drop .card .ctrls > .set > span.muted:first-child{display:none}
 .lat .drop .card .ctrls > .set > input,.lat .drop .card .ctrls > .set > select{justify-self:end;max-width:60vw}.lat .drop .card .ctrls > .set > input{width:5em !important}
 .lat .drop .card .ctrls > button{width:100%;min-width:0}
 .lat .sq.del.trash{min-width:44px;min-height:44px}
 /* Set editor cards on phones (UI review, 19 Dec 2026): chart and roles on one row, which-asset next, extras after */
 .lat .drop .setcard .ctrls{grid-template-columns:96px minmax(0,1fr) minmax(0,1fr)}
 .lat .drop .setcard .ctrls > select{grid-row:1;grid-column:1;width:100%}
 .lat .drop .setcard .ctrls > button{grid-row:1}
 .lat .drop .setcard .ctrls > .hd{grid-row:2;grid-column:1/-1;display:grid !important;grid-template-columns:minmax(0,1fr);gap:6px}
 .lat .drop .setcard .ctrls > .hd select{width:100%}
 .lat .drop .setcard .ctrls > .tag{grid-row:3;grid-column:1/-1}
 .lat .drop .setcard .ctrls > .set{grid-row:4;grid-column:1/-1}
 /* decision lines: the reading picker takes its own full line, so a long reading name is never cut off */
 .lat .rule.setline > select[aria-label="Reading"]{flex:1 1 100%;order:-1}
 .lat .rule.setline > .ctpic,.lat .rule.setline > .cttiles{display:none}
}
/* 18 Dec 2026, UI review: recent-event lines get the room their words need; phones lose the panel's side padding
   so a reading's full name fits; each condition sits in its own light box so its bin is not confused with the rule's */
.lat .rule > .clause{background:rgba(127,127,127,.06);border-radius:8px;padding:4px 0 4px 4px}
.lat .clause.ev{grid-template-areas:"and pic read read read read del" ". . evt evt val unit ."}
.lat .clause > select[aria-label="Event"]{grid-area:evt}
@container rule (max-width:780px){.lat .clause.ev{grid-template-areas:"and pic read read read del" ". . evt evt evt ." ". . val unit unit ."}}
@container rule (max-width:470px){.lat .clause{grid-template-columns:44px minmax(0,1fr) minmax(0,1fr) 44px;grid-template-areas:"and and . del" "read read read read" "cmp cmp val val" "unit unit unit unit"}.lat .clause > .andsp{justify-self:start;width:auto;min-width:64px}.lat .clause.ev{grid-template-areas:"and and . del" "read read read read" "evt evt evt evt" "val val unit unit"}.lat .rule > .clause:first-of-type{grid-template-areas:"read read read del" "cmp cmp val val" "unit unit unit unit"}.lat .rule > .clause:first-of-type > .andsp{display:none}.lat .clause > .ctpic{display:none}.lat .rule > .muted{display:none}.lat .rule > .clause.ev:first-of-type{grid-template-areas:"read read read del" "evt evt evt evt" "val val unit unit"}}
.lat .andsp{white-space:nowrap;min-width:56px}
.lat .oneof{display:flex;flex-wrap:wrap;gap:4px 10px;min-width:0}.lat .oneof .pick{display:inline-flex;align-items:center;gap:4px;min-height:32px}
@media (pointer:coarse){.lat .oneof .pick{min-height:44px}}
.lat .fixed{align-content:flex-start}.lat .fixed > .rule{container-type:normal;flex:1 1 100%}   /* Set decision lines: no rule container (18 Dec 2026) */
.lat .chip .sname{white-space:normal;overflow-wrap:anywhere;text-overflow:clip}
.lat .chip .seg{display:grid !important;grid-template-columns:repeat(auto-fill,minmax(40px,1fr));border-radius:8px}.lat .chip .seg button{border-radius:6px !important;flex:none}
.lat .rule > textarea.rlabel{flex:1 1 120px;min-width:0;margin-right:52px;width:auto}
.lat span.andsp.lead{visibility:hidden}
@container rule (max-width:470px){.lat .clause:has(> select[aria-label="Label"]){grid-template-columns:96px minmax(0,1fr) minmax(0,1fr) 44px;grid-template-areas:"and and . del" "read read read read" "cmp val val val"}.lat .rule > .clause:first-of-type:has(> select[aria-label="Label"]){grid-template-areas:"read read read del" "cmp val val val"}.lat .clause > select[aria-label="Label"]{grid-column:val}}
.lat button.andsp{border:1px solid rgba(127,127,127,.45);background:var(--ang-field,rgba(127,127,127,.08));font-weight:600;border-radius:999px}
.lat .chip .seg{flex-wrap:wrap;max-width:100%;box-sizing:border-box}.lat .chip .seg button{padding:2px 6px;flex:1 0 auto}
.lat .set select{min-width:78px;max-width:100%;padding-right:30px !important}
.lat textarea.wrapbox{resize:none;overflow:hidden;font:inherit;font-size:16px;line-height:1.35;padding:8px 10px;border-radius:10px;box-sizing:border-box;border:1px solid rgba(127,127,127,.35);background:var(--ang-field,transparent);color:inherit;min-height:44px}
.lat textarea.gname{font-weight:600;width:100%}
.lat .rule > textarea.cname{flex:1 1 240px;min-width:0;margin-right:52px}
@media (max-width:640px),(pointer:coarse) and (max-width:900px){.lat .mid > .col{padding:8px 0;border:0;background:none}.lat .rule{padding:8px 6px}.lat .rule > .rmrule{right:6px}}
/* smallest phones: every condition starts with the same head line, "when" or AND/OR, and its bin, so the reading
   always gets the full width and all conditions line up */
@container rule (max-width:470px){.lat .rule > .clause:first-of-type{grid-template-areas:"and and . del" "read read read read" "cmp cmp val val" "unit unit unit unit"}.lat .rule > .clause.ev:first-of-type{grid-template-areas:"and and . del" "read read read read" "evt evt evt evt" "val val unit unit"}.lat .rule > .clause:first-of-type:has(> select[aria-label="Label"]){grid-template-areas:"and and . del" "read read read read" "cmp val val val"}.lat .rule > .clause:first-of-type > .andsp.lead{display:flex;visibility:visible;align-items:center;height:44px;opacity:.72;font-size:14px;padding-left:4px}}
@media (pointer:coarse){
 .lat select,.lat input,.lat button,.lat summary{min-height:44px !important}
 .lat button{min-width:44px !important}
 .lat .grip{min-width:44px;min-height:44px;display:inline-grid;place-items:center;box-sizing:border-box}
 .lat .mstrip{position:relative}.lat .mstrip::after{content:"";position:absolute;inset:-10px -4px}
 .lat .ctfilter{flex-wrap:wrap}
 .lat .ctfilter .ctf{width:44px !important;height:44px !important;min-width:44px !important;min-height:44px !important}
}
""" + canvas_tiles.CSS + """
.lat .nonebox{border:1.5px solid #9a2a33 !important;background:rgba(154,42,51,.05)}
.lat .nonebox .lbl{background:#9a2a33;color:#fff}
.lat .inhead{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;margin:10px 0 0;font-size:13px}
.lat .card,.lat .chip,.lat .clause{align-items:center}
.lat .card>.ctpic,.lat .card>.cttiles,.lat .chip>.cttiles,.lat .rule>.ctpic,.lat .rule>.cttiles{flex:none}
.lat .chip .nm .cardpic{display:block;width:100% !important;height:auto !important;aspect-ratio:200/104;margin-bottom:6px}
"""

FAMILY_JS = r"""
  // Four market icons (crypto, shares, commodities, forex): in colour where the signal works, grey where it can't,
  // with the reasons on tap or hover (18 Dec 2026, approved Groups page). fit = [reason or null] per market.
  // the four market drawings, built as elements (the editor never sets HTML from strings)
  const MKT = [["Crypto", "var(--t-blue,#2f6fd0)", ["M11.767 19.089c4.924.868 6.14-6.025 1.216-6.894m-1.216 6.894L5.86 18.047m5.908 1.042-.347 1.97m1.563-8.864c4.924.869 6.14-6.025 1.215-6.893m-1.215 6.893-3.94-.694m5.155-6.2L8.29 4.26m5.908 1.042.348-1.97M7.48 20.364l3.126-17.727"]],
               ["Equities", "var(--t-green,#0f8a5f)", ["M16 7h6v6", "m22 7-8.5 8.5-5-5L2 17"]],
               ["Commodities", "var(--t-orange,#dd6b20)", ["M12 3q1 4 4 6.5t3 5.5a1 1 0 0 1-14 0 5 5 0 0 1 1-3 1 1 0 0 0 5 0c0-2-1.5-3-1.5-5q0-2 2.5-4"]],
               ["Forex", "var(--t-purple,#7c4ddb)", ["M8 3 4 7l4 4", "M4 7h16", "m16 21 4-4-4-4", "M20 17H4"]]];
  function svgOf(paths) {
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg");
    [["viewBox", "0 0 24 24"], ["width", "13"], ["height", "13"], ["fill", "none"], ["stroke", "currentColor"], ["stroke-width", "2"],
     ["stroke-linecap", "round"], ["stroke-linejoin", "round"], ["aria-hidden", "true"]].forEach(([k, v]) => svg.setAttribute(k, v));
    paths.forEach((d) => { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); svg.appendChild(p); });
    return svg;
  }
  // A one-line name box that wraps instead of cutting a long name off on a phone (18 Dec 2026, UI review).
  function wrapBox(value, aria, onChange, cls) {
    const box = el("textarea", "wrapbox " + (cls || ""));
    box.rows = 1; box.value = value; box.setAttribute("aria-label", aria);
    const fit = () => { box.style.height = "auto"; box.style.height = box.scrollHeight + 2 + "px"; };
    box.addEventListener("input", () => { box.value = box.value.replace(/[\r\n]+/g, " "); fit(); });
    box.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); box.blur(); } });
    box.addEventListener("change", () => onChange(box.value.trim()));
    requestAnimationFrame(fit);
    return box;
  }
  function marketStrip(fit) {
    const strip = el("span", "mstrip");
    const say = MKT.map(([n], i) => T(n) + ": " + ((fit || [])[i] || T("works"))).join(". ");
    strip.setAttribute("role", "button"); strip.tabIndex = 0; strip.setAttribute("aria-label", T("Markets") + ". " + say);
    MKT.forEach(([n, colour, paths], i) => {
      const off = (fit || [])[i];
      const mi = el("span", "mi" + (off ? " off" : ""));
      mi.style.setProperty("--c", colour);
      mi.appendChild(svgOf(paths));
      mi.title = T(n) + ": " + (off || T("works"));
      strip.appendChild(mi);
    });
    const open = (e) => { if (e) { e.preventDefault(); e.stopPropagation(); } showWhy(strip, fit); };
    strip.addEventListener("click", open);
    strip.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") open(e); });
    strip.addEventListener("mouseenter", () => { if (window.matchMedia && matchMedia("(hover:hover)").matches) showWhy(strip, fit); });
    strip.addEventListener("mouseleave", (e) => { const to = e.relatedTarget; if (!to || !(to.closest && to.closest(".mtip"))) hideWhy(); });
    return strip;
  }
  function whyTip() {
    let tip = document.querySelector(".mtip");
    if (!tip) {
      tip = document.createElement("div"); tip.className = "mtip"; tip.hidden = true; tip.setAttribute("role", "tooltip");
      document.body.appendChild(tip);
      document.addEventListener("click", (e) => { if (!(e.target.closest && e.target.closest(".mstrip"))) tip.hidden = true; }, true);
      window.addEventListener("scroll", () => { tip.hidden = true; }, true);
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") tip.hidden = true; });
    }
    return tip;
  }
  function showWhy(strip, fit) {
    const tip = whyTip();
    tip.replaceChildren();
    MKT.forEach(([n, colour, paths], i) => {
      const off = (fit || [])[i];
      const row = el("div", "tr" + (off ? " off" : ""));
      row.style.setProperty("--c", colour);
      const ic = el("span", "ic"); ic.appendChild(svgOf(paths)); row.appendChild(ic);
      const words = el("span", "");
      words.appendChild(el("b", "", T(n)));
      words.appendChild(document.createTextNode(" · " + (off || T("works"))));
      row.appendChild(words);
      tip.appendChild(row);
    });
    tip.hidden = false;
    const b = strip.getBoundingClientRect();
    const w = Math.min(300, window.innerWidth - 24);
    tip.style.width = w + "px";
    tip.style.left = Math.max(12, Math.min(b.left, window.innerWidth - w - 12)) + "px";
    tip.style.top = (b.bottom + 6) + "px";
    const th = tip.offsetHeight;
    if (b.bottom + 6 + th > window.innerHeight - 8 && b.top - 6 - th >= 8) tip.style.top = (b.top - 6 - th) + "px";
  }
  function hideWhy() { const tip = document.querySelector(".mtip"); if (tip) tip.hidden = true; }
  // Signal families (18 Nov 2026): family -> signal -> variant. Each signal is a card with its variants and
  // timeframes; + or a drag adds the chosen variant at the chosen timeframe. mem keeps choices for the session.
  function chevrons(ds) {                 // a tiny two-chevron icon, built node by node
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("width", "12"); s.setAttribute("height", "12"); s.setAttribute("viewBox", "0 0 16 16"); s.setAttribute("aria-hidden", "true");
    ds.forEach((d) => {
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", d); p.setAttribute("fill", "none"); p.setAttribute("stroke", "currentColor");
      p.setAttribute("stroke-width", "1.8"); p.setAttribute("stroke-linecap", "round"); p.setAttribute("stroke-linejoin", "round");
      s.appendChild(p);
    });
    return s;
  }
  function drawFamilies(outer, families, catalogue, q, mem, onAdd, payload) {
    const list = el("div", "");            // its own box: the Set editor's list also holds the Groups
    outer.appendChild(list);
    const byId = {}; catalogue.forEach((s) => { byId[s.id] = s; });
    mem.v = mem.v || {}; mem.tf = mem.tf || {}; mem.shut = mem.shut || {};
    // The family filter (10 Dec 2026): seven small family tiles under the list's title; tap one to show only that
    // family, tap it again for all. The family's name shows on hover or a long press.
    const pick = families.some((f) => f.key === mem.fam) ? mem.fam : "";
    const famNames = {}; families.forEach((f) => { famNames[f.key] = f.title; });
    const fams = families.map((f) => ({...f, signals: f.signals.filter((g) => !q
      || (f.title + " " + f.question + " " + g.name + " " + g.what + " " + g.variants.map((v) => v.name).join(" ")).toLowerCase().indexOf(q) >= 0)}))
      .filter((f) => f.signals.length && (!pick || f.key === pick));
    const head = el("div", "provhead");
    head.appendChild(el("span", "", T("Signals · {f} families · {n} signals", {f: fams.length, n: fams.reduce((a, f) => a + f.signals.length, 0)})));
    const ec = el("span", "ec");
    [[T("Expand all"), ["M4 6 L8 2 L12 6", "M4 10 L8 14 L12 10"], false],
     [T("Collapse all"), ["M4 2 L8 6 L12 2", "M4 14 L8 10 L12 14"], true]].forEach(([title, ds, shut]) => {
      const b = button("", title, () => { fams.forEach((f) => { mem.shut[f.key] = shut; }); redrawFamilies(); });
      b.appendChild(chevrons(ds));
      ec.appendChild(b);
    });
    head.appendChild(ec);
    list.appendChild(head);
    list.appendChild(ctFamilyFilter(pick, (f) => {
      mem.fam = f;
      const fresh = el("div", ""); list.replaceWith(fresh); drawFamilies(fresh, families, catalogue, q, mem, onAdd, payload);
    }, famNames));
    const holder = el("div", "");
    list.appendChild(holder);
    function tag(item) {
      if (!item.locked || !item.tag) return null;
      const g = el("span", "ptag", item.tag);
      g.style.background = item.tag_colour || "#7c3aed"; g.title = item.tag_hover || "";
      return g;
    }
    function redrawFamilies() {
      holder.replaceChildren();
      fams.forEach((f) => {
        const box = el("details", "idea fam");
        // On a phone the families start folded (their headings make a short list) until opened (10 Dec 2026).
        const shut = f.key in mem.shut ? mem.shut[f.key] : (window.matchMedia ? matchMedia("(max-width:640px),(pointer:coarse) and (max-width:900px)").matches : window.innerWidth <= 640);
        box.open = !!q || !!pick || !shut;
        box.addEventListener("toggle", () => { if (!q && !pick) mem.shut[f.key] = !box.open; });
        const sum = el("summary", "");
        sum.appendChild(el("span", "cnt", String(f.signals.length)));
        sum.appendChild(el("span", "t", f.title));
        sum.appendChild(el("span", "s", f.question));
        box.appendChild(sum);
        f.signals.forEach((g) => {
          const usable = g.variants.filter((v) => !v.locked);
          let vid = mem.v[g.name];
          if (!usable.some((v) => v.id === vid)) vid = (usable[0] || g.variants[0]).id;
          const s = byId[vid] || {timeframes: ["1D"], name: g.name};
          let tf = mem.tf[g.name];
          if ((s.timeframes || []).indexOf(tf) < 0) tf = (s.timeframes || []).indexOf("1D") >= 0 ? "1D" : (s.timeframes || [])[0];
          const c = el("div", "chip card" + (g.locked ? " locked" : ""));
          c.draggable = !g.locked;
          c.title = s.hint || "";
          if (!g.locked) c.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", payload(vid, tf)));
          const nm = el("div", "nm");
          if (g.tile) nm.appendChild(ctPic(g.tile, 212, "", "cardpic"));   // its picture, on top
          const top = el("div", (g.locked ? "dim " : "") + "sname", g.name);
          if (s.badge) top.appendChild(el("span", "badge", " " + s.badge));
          nm.appendChild(top);
          if (s.fit) { const mr = el("div", "mrow"); mr.appendChild(marketStrip(s.fit)); nm.appendChild(mr); }
          const body = el("div", g.locked ? "dim" : "");
          body.appendChild(el("div", "what", g.what));
          if (g.variants.length > 1) {
            const vs = el("div", "vars"); vs.setAttribute("role", "group"); vs.setAttribute("aria-label", T("Variant"));
            g.variants.forEach((v) => {
              const b = button(v.name, v.locked ? v.tag_hover : "", () => { mem.v[g.name] = v.id; redrawFamilies(); });
              if (v.id === vid && !v.locked) { b.classList.add("on"); b.setAttribute("aria-pressed", "true"); }
              if (v.locked) { b.classList.add("lk"); b.disabled = true; const tg = tag(v); if (tg) b.appendChild(tg); }
              vs.appendChild(b);
            });
            body.appendChild(vs);
          }
          if ((s.timeframes || []).length > 1 && !g.locked) {
            const row = el("div", "opts");
            const seg = el("div", "seg"); seg.setAttribute("role", "group"); seg.setAttribute("aria-label", T("Timeframe"));
            s.timeframes.forEach((x) => {
              const b = button(x, "", () => { mem.tf[g.name] = x; redrawFamilies(); });
              if (x === tf) { b.classList.add("on"); b.setAttribute("aria-pressed", "true"); }
              seg.appendChild(b);
            });
            row.appendChild(seg);
            body.appendChild(row);
          }
          if (!s.can_score && !g.locked) body.appendChild(el("div", "muted", T("condition only")));
          nm.appendChild(body);
          c.appendChild(nm);
          const tg = tag(g);
          if (tg) c.appendChild(tg);
          const plus = button("+", T("Add {name}", {name: s.name}), () => onAdd(vid, tf), "sq");
          plus.disabled = !!g.locked;
          c.appendChild(plus);
          box.appendChild(c);
        });
        holder.appendChild(box);
      });
    }
    redrawFamilies();
  }
"""

JS = r"""
export default function(component) {
  const { data, setTriggerValue, parentElement } = component;
  const state = data || {};
  const catalogue = state.catalogue || [];
  const byId = {};
  catalogue.forEach((s) => { byId[s.id] = s; });
  let model = JSON.parse(JSON.stringify(state.model || {members: [], rules: [], otherwise: {id: "neutral", label: "Neutral"}}));
  let query = (window.__latQuery || "");

  Array.from(parentElement.children).filter((c) => c.classList && c.classList.contains("lat")).forEach((c) => c.remove());
  const root = el("div", "lat");
""" + SPLITTER_JS + FAMILY_JS + canvas_tiles.js() + r"""
  parentElement.appendChild(root);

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
  function send() { setTriggerValue("model", JSON.stringify(model)); }
  // 13 Dec 2026: "in the last N candles" can't ask further back than the signal looks (its lookback). The limit is
  // shown beside the box and a bigger number is brought back to it, so a wrong rule can't be made.
  function keepWithin(input, most) {
    const n = Number(input.value);
    if (!Number.isInteger(n) || n < 1) input.value = "1";            // a whole number of candles, 1 or more
    else if (most && n > most) input.value = String(most);
    showLimit(input, most);
    return input.value;
  }
  function showLimit(input, most) {        // the limit sits on the box: placeholder, hover text, red when past it
    if (!most) return;
    input.placeholder = "≤" + most;
    input.title = T("This signal looks back {n} candles, so the most it can answer is {n}. Raise its lookback setting to look further.", {n: most});
    const n = Number(input.value);
    input.style.outline = (!Number.isInteger(n) || n < 1 || n > most) ? "2px solid #d33" : "";
  }
  function recencyMost(mem) {
    if (!mem) return null;
    const spec = ((byId[mem.id] || {}).params || {}).lookback;
    return spec ? parseInt((mem.params || {}).lookback || spec.default, 10) : null;
  }
  function slug(text) {
    let s = String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 24);
    if (!s) s = "label";
    if (!/^[a-z]/.test(s)) s = ("l_" + s).slice(0, 24);
    return s;
  }
  function memberKey(id, tf) {
    const base = (id.split(".")[0] + "_" + id.split(".").slice(-1)[0] + "_" + tf).toLowerCase().replace(/[^a-z0-9_]/g, "_").slice(0, 36);
    let key = base, n = 2;
    const taken = new Set((model.members || []).map((m) => m.key));
    while (taken.has(key)) { key = base + "_" + n; n += 1; }
    return key;
  }
  function addSignal(id, want) {
    if (String(id).indexOf("@") > 0) { want = String(id).split("@")[1]; id = String(id).split("@")[0]; }
    const s = byId[id];
    if (!s) return;
    const tf = s.timeframes.indexOf(want) >= 0 ? want : (s.timeframes.indexOf("1D") >= 0 ? "1D" : s.timeframes[0]);
    model.members = model.members || [];
    model.members.push({key: memberKey(id, tf), id: s.id, version: s.version, timeframe: tf,
                        role: s.can_score ? "score" : "condition"});
    send();
  }

  // ---------------------------------------------------------------- library
  const lib = el("div", "col lib");
  root.appendChild(lib);
  lib.appendChild(el("h3", "", "Signals"));
  lib.appendChild(el("div", "muted", T("Drag a signal into the Group, or tap + (works on iPad). Hover for what it measures.")));
  const search = el("input", "wide");
  search.placeholder = T("Search signals…");
  search.value = query;
  search.setAttribute("aria-label", T("Search signals"));
  lib.appendChild(search);
  const list = el("div");
  lib.appendChild(list);
  function drawLibrary() {
    list.replaceChildren();
    const q = query.toLowerCase();
    if (state.families) {
      window.__latFam = window.__latFam || {};
      drawFamilies(list, state.families, catalogue, q, window.__latFam, (id, tf) => addSignal(id, tf), (id, tf) => id + "@" + tf);
      return;
    }
    let last = null;
    catalogue.filter((s) => !q || s.name.toLowerCase().indexOf(q) >= 0 || s.category_label.toLowerCase().indexOf(q) >= 0)
      .forEach((s) => {
        if (s.category_label !== last) { list.appendChild(el("div", "cat", s.category_label)); last = s.category_label; }
        const chip = el("div", "chip");
        chip.draggable = true;
        chip.title = s.hint;
        chip.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", s.id); });
        const nm = el("div", "nm");
        nm.appendChild(el("div", "", s.name));
        if (s.badge) nm.appendChild(el("div", "badge", s.badge));
        if (!s.can_score) nm.appendChild(el("div", "muted", T("condition only")));
        chip.appendChild(nm);
        chip.appendChild(button("+", T("Add {name} to the Group", {name: s.name}), () => addSignal(s.id), "sq"));
        list.appendChild(chip);
      });
  }
  search.addEventListener("input", () => { query = search.value; window.__latQuery = query; drawLibrary(); });
  drawLibrary();

  // ---------------------------------------------------------------- group
  const mid = el("div", "mid");
  root.appendChild(mid);
  addSplitter(root, lib, mid);
  const group = el("div", "col");
  mid.appendChild(group);
  const head = el("div", "hd");
  const name = wrapBox(model.name || "", T("Group name"), (v) => { model.name = v; send(); }, "wide gname");
  name.placeholder = T("Group name");
  head.appendChild(name);
  group.appendChild(head);
  // The question it answers is written automatically from what is inside (10 Dec 2026: the optional box went).
  const inHead = el("div", "inhead");
  inHead.appendChild(el("b", "", T("In this Group")));
  inHead.appendChild(el("span", "muted", T("the signals its rules can use")));
  group.appendChild(inHead);

  const drop = el("div", "drop");
  drop.style.marginTop = "10px";
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); addSignal(e.dataTransfer.getData("text/plain")); });
  group.appendChild(drop);
  const ROLE_TITLES = state.role_hints || {};
  if (!(model.members || []).length) drop.appendChild(el("div", "muted", T("Drag signals here, or tap + in the list.")));
  // ⚙ A signal's own settings (such as an EMA's length): a small control for each, the usual value unless changed.
  function settingsBox(m, s) {
    const spec = s.params || {};
    const names = Object.keys(spec);
    const box = el("span", "set");
    if (!names.length) {
      if (m.params && Object.keys(m.params).length) {            // settings kept from a provided Set
        box.appendChild(el("span", "tag", "⚙ " + Object.keys(m.params).sort().map((k) => k.replace(/_/g, " ") + " " + m.params[k]).join(", ")));
      }
      return box;
    }
    box.appendChild(el("span", "muted", "⚙"));
    names.forEach((k) => {
      const p = spec[k];
      const now = (m.params || {})[k] !== undefined ? m.params[k] : p.default;
      const word = p.label || k.replace(/_/g, " ");
      let input;
      if (p.kind === "choice") {
        input = el("select");
        p.choices.forEach((c) => { const o = el("option", "", (p.words || {})[String(c)] || String(c)); o.value = c; if (String(c) === String(now)) o.selected = true; input.appendChild(o); });
        box.appendChild(el("span", "muted", word));
      } else {
        input = el("input");
        input.type = "number"; input.value = now; input.style.width = "6.5em";
        if (p.min !== null && p.min !== undefined) input.min = p.min;
        if (p.max !== null && p.max !== undefined) input.max = p.max;
        if (p.kind === "float") input.step = "any";
        box.appendChild(el("span", "muted", word));
      }
      input.title = (p.doc || word) + " (usual: " + p.default + ")";
      input.setAttribute("aria-label", T("{setting} of {signal}", {setting: word, signal: s.name}));
      input.addEventListener("change", () => {
        let v = input.value;
        if (p.kind === "choice") { const hit = p.choices.find((c) => String(c) === v); if (hit !== undefined) v = hit; }
        if (p.kind === "int") v = Math.round(Number(v));
        if (p.kind === "float") v = Number(v);
        if (p.kind !== "choice" && (!isFinite(v) || (p.min != null && v < p.min) || (p.max != null && v > p.max))) { input.value = now; return; }
        m.params = Object.assign({}, m.params || {});
        if (v === p.default) delete m.params[k]; else m.params[k] = v;
        if (!Object.keys(m.params).length) delete m.params;
        send();
      });
      box.appendChild(input);
    });
    return box;
  }
  (model.members || []).forEach((m, i) => {
    const s = byId[m.id] || {name: m.id, timeframes: [m.timeframe], can_score: false};
    const card = el("div", "card");
    card.appendChild(s.tile ? ctPic(s.tile, 72, m.timeframe) : el("span", "nopic"));
    const nm = el("div", "nm", s.name);
    nm.title = s.hint || "";
    if (s.fit) { const mr = el("div", "mrow"); mr.appendChild(marketStrip(s.fit)); nm.appendChild(mr); }
    if (s.category_label) nm.appendChild(el("div", "sub", s.category_label));
    card.appendChild(nm);
    const ctrls = el("div", "ctrls");       // the member's settings as one block (phone: a tidy grid)
    card.appendChild(ctrls);
    const tf = el("select");
    tf.setAttribute("aria-label", T("Timeframe of {name}", {name: s.name}));
    tf.title = T("Timeframe this member is read on (always its last closed candle)");
    s.timeframes.forEach((t) => { const o = el("option", "", t); o.value = t; if (t === m.timeframe) o.selected = true; tf.appendChild(o); });
    tf.addEventListener("change", () => { m.timeframe = tf.value; send(); });
    ctrls.appendChild(tf);
    const tag = el("span", "tag", (state.member_tags || {})[m.key] || T("{tf} · last closed candle", {tf: m.timeframe || ""}));
    tag.title = T("What this member is read from. The candle still forming is never used.");
    ctrls.appendChild(tag);
    ctrls.appendChild(settingsBox(m, s));
    // T("Score") T("Condition") T("Levels") T("Context")
    ["score", "condition", "levels", "context"].forEach((r) => {
      const label = T(r.charAt(0).toUpperCase() + r.slice(1));
      const b = button(label, ROLE_TITLES[r] || label, () => { m.role = r; send(); }, m.role === r ? "on" : "");
      b.setAttribute("aria-pressed", m.role === r ? "true" : "false");
      if (r === "score" && !s.can_score) { b.disabled = true; b.title = T("{name} has no standard score: use it as a Condition.", {name: s.name}); }
      ctrls.appendChild(b);
    });
    card.appendChild(button("🗑", T("Remove {name}", {name: s.name}), () => { model.members.splice(i, 1); send(); }, "sq del trash"));
    drop.appendChild(card);
  });

  // ---------------------------------------------------------------- rules
  const rules = el("div", "col");
  mid.appendChild(rules);
  const rh = el("div", "hd");
  rh.appendChild(el("h3", "", T("Rules: what the Group says")));
  rh.appendChild(el("span", "muted", T("Checked top to bottom · first match wins · drag ⠿ to reorder")));
  rules.appendChild(rh);
  const operands = state.operands || [];
  const opByKey = {};
  operands.forEach((o) => { opByKey[o.key] = o; });
  const OPS = {number: [["gte", T("is at least")], ["lte", T("is at most")], ["exists", T("has a value")]], "yes/no": [["yes", T("is yes")], ["no", T("is no")]],
               label: [["is", T("is")], ["is_not", T("is not")]], recency: [["within", T("in the last")], ["not_within", T("not in the last")]],
               event: [["within", T("in the last")]]};
  // Reorder rules by dragging the ⠿ handle (mouse, pen or finger): the rows move apart to show where it will land.
  function dragHandle(row, from) {
    const h = el("span", "grip", "⠿");
    h.title = T("Drag to check this rule earlier or later");
    h.setAttribute("aria-label", T("Drag to reorder rule {n}", {n: from + 1}));
    h.setAttribute("role", "button"); h.tabIndex = 0;
    h.addEventListener("keydown", (e) => {          // keyboard: arrow keys move it one place
      const to = e.key === "ArrowUp" ? from - 1 : e.key === "ArrowDown" ? from + 1 : -1;
      if (to < 0 || to >= model.rules.length) return;
      e.preventDefault(); const [m] = model.rules.splice(from, 1); model.rules.splice(to, 0, m); send();
    });
    h.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      h.setPointerCapture(e.pointerId);
      const rows = [...rules.querySelectorAll(":scope > .rule")];
      const mids = rows.map((x) => { const b = x.getBoundingClientRect(); return b.top + b.height / 2; });
      const startY = e.clientY;
      let to = from;
      row.classList.add("dragging");
      const move = (ev) => {
        const dy = ev.clientY - startY;
        row.style.transform = "translateY(" + dy + "px)";
        const y = mids[from] + dy;
        to = mids.filter((m, i) => i !== from && m < y).length;
        rows.forEach((x, i) => {
          if (i === from) return;
          const shift = from < to && i > from && i <= to ? -1 : from > to && i < from && i >= to ? 1 : 0;
          x.style.transform = shift ? "translateY(" + shift * (row.offsetHeight + 8) + "px)" : "";
        });
      };
      const up = () => {
        h.removeEventListener("pointermove", move); h.removeEventListener("pointerup", up); h.removeEventListener("pointercancel", up);
        rows.forEach((x) => { x.style.transform = ""; }); row.classList.remove("dragging");
        if (to !== from) { const [m] = model.rules.splice(from, 1); model.rules.splice(to, 0, m); send(); }
      };
      h.addEventListener("pointermove", move); h.addEventListener("pointerup", up); h.addEventListener("pointercancel", up);
    });
    return h;
  }
  // One condition line, for rules and for confirmations and vetoes alike (18 Dec 2026: one copy, with a signal's
  // recent events, "a CHoCH up in the last 3 candles", and "at least 2 of these" added).
  function joinerText(j) { const n = /^count:(\d+)$/.exec(j || ""); return n ? T("{n}+ of", {n: n[1]}) : j === "any" ? "OR" : "AND"; }
  function nextJoiner(j, count) { return j === "any" ? (count >= 3 ? "count:2" : "all") : /^count:/.test(j || "") ? "all" : "any"; }
  function drawClause(owner, x, xi, row) {
    const cl = el("div", "clause");
    row.appendChild(cl);
    if (xi > 0) cl.appendChild(button(joinerText(owner.joiner), owner.clauses.length >= 3
                                        ? T("Switch between AND (all must hold), OR (any may hold) and 2+ of (at least 2 must hold)")
                                        : T("Switch between AND (all must hold) and OR (any may hold)"),
                                      () => { owner.joiner = nextJoiner(owner.joiner, owner.clauses.length); send(); }, "andsp"));
    else { const sp = el("span", "andsp lead", T("when")); sp.setAttribute("aria-hidden", "true"); cl.appendChild(sp); }   // keeps the columns lined up; says "when" on the smallest phones
    cl.appendChild(button("🗑", T("Remove this condition"), () => {
      owner.clauses.splice(xi, 1);
      if (owner.clauses.length < 3 && /^count:/.test(owner.joiner || "")) owner.joiner = "all";
      send();
    }, "sq del trash"));
    const mem = (model.members || []).find((q) => q.key === String(x.operand || "").split(":")[0]);
    if (mem && (byId[mem.id] || {}).tile) cl.appendChild(ctPic(byId[mem.id].tile, 48, "", "small"));
    const o = opByKey[x.operand] || {type: "number", scale: "", labels: []};
    const pick = el("select");
    pick.setAttribute("aria-label", T("Reading"));
    const under = {};                         // the reading first, grouped under its signal (no cut-off names on a phone)
    operands.forEach((y) => {
      const op = el("option", "", y.reading || y.label); op.value = y.key; if (y.key === x.operand) op.selected = true;
      if (!y.signal) { pick.appendChild(op); return; }
      if (!under[y.signal]) { under[y.signal] = document.createElement("optgroup"); under[y.signal].label = y.signal; pick.appendChild(under[y.signal]); }
      under[y.signal].appendChild(op);
    });
    if (!opByKey[x.operand]) { const op = el("option", "", T("(removed reading)")); op.value = x.operand; op.selected = true; pick.appendChild(op); }
    pick.addEventListener("change", () => {
      x.operand = pick.value;
      const n = opByKey[x.operand] || {type: "number", labels: []};
      x.op = OPS[n.type] ? OPS[n.type][0][0] : "gte";
      x.value = n.type === "label" ? (n.labels[0] || "") : (n.type === "recency" || n.type === "event") ? "3" : "";
      if (n.type === "event") x.event = n.labels[0] || ""; else delete x.event;
      send();
    });
    cl.appendChild(pick);
    if (o.type === "event") {                     // which event: "CHoCH up", "regular bullish"
      cl.classList.add("ev");
      const ev = el("select"); ev.setAttribute("aria-label", T("Event"));
      (o.labels || []).forEach((l) => { const op = el("option", "", (o.words || {})[l] || l); op.value = l; if (l === x.event) op.selected = true; ev.appendChild(op); });
      ev.addEventListener("change", () => { x.event = ev.value; send(); });
      cl.appendChild(ev);
    }
    const ops = el("select");
    ops.setAttribute("aria-label", T("Comparison"));
    (OPS[o.type] || OPS.number).forEach(([k, t]) => { const op = el("option", "", t); op.value = k; if (k === x.op) op.selected = true; ops.appendChild(op); });
    ops.addEventListener("change", () => { x.op = ops.value; send(); });
    cl.appendChild(ops);
    const recent = o.type === "recency" || o.type === "event";
    if ((o.type === "number" && x.op !== "exists") || recent) {
      const v = el("input"); v.value = x.value || ""; v.size = recent ? 3 : 6; v.setAttribute("aria-label", T("Value"));
      const most = o.type === "recency" ? recencyMost(mem) : null;
      v.addEventListener("change", () => { x.value = o.type === "recency" ? keepWithin(v, most) : v.value; send(); });
      cl.appendChild(v);
      showLimit(v, most);
      cl.appendChild(el("span", "muted", recent ? T("candles") : (o.scale || "")));
    } else if (o.type === "label") {
      const v = el("select"); v.setAttribute("aria-label", T("Label"));
      (o.labels || []).forEach((l) => { const op = el("option", "", (o.words || {})[l] || l); op.value = l; if (l === x.value) op.selected = true; v.appendChild(op); });
      v.addEventListener("change", () => { x.value = v.value; send(); });
      cl.appendChild(v);
    }
  }
  (model.rules || []).forEach((r, ri) => {
    const row = el("div", "rule");
    row.dataset.ri = ri;
    if (model.rules.length > 1) row.appendChild(dragHandle(row, ri));
    row.appendChild(el("span", "num", ri + 1));
    const lab = wrapBox(r.label, T("Label of rule {n}", {n: ri + 1}), (v) => { r.label = v; r.id = slug(v); send(); }, "rlabel");
    lab.maxLength = 24; lab.title = T("The label this rule gives (for example Bullish)");
    row.appendChild(lab);
    row.appendChild(el("span", "muted", T("when")));
    (r.clauses || []).forEach((c, ci) => drawClause(r, c, ci, row));
    row.appendChild(button(T("+ condition"), T("Add another condition to this rule"),
      () => { r.clauses = r.clauses || []; r.clauses.push({operand: "score", op: "gte", value: "+30"}); send(); }));
    row.appendChild(button("🗑", T("Remove this rule"), () => { model.rules.splice(ri, 1); send(); }, "sq del trash rmrule"));
    rules.appendChild(row);
  });
  const unknown = el("div", "fixed");
  unknown.appendChild(el("span", "lbl", T("Unknown")));
  unknown.appendChild(el("span", "", T("if a rule cannot be checked because a reading is missing. Later rules are not tried.")));
  unknown.title = T("Fixed: missing data never becomes a confident label.");
  rules.appendChild(unknown);
  const other = el("div", "fixed");
  const ol = el("input"); ol.value = (model.otherwise || {}).label || "Neutral"; ol.size = 12;
  ol.setAttribute("aria-label", T("Label when no rule matches"));
  ol.addEventListener("change", () => { model.otherwise = {id: slug(ol.value), label: ol.value}; send(); });
  other.appendChild(ol);
  other.appendChild(el("span", "", T("otherwise: every rule was checked and none matched.")));
  rules.appendChild(other);
  const add = el("div", "hd");
  const suggest = el("select");
  suggest.setAttribute("aria-label", T("Label for a new rule"));
  (state.suggested_labels || []).forEach(([id, label]) => { const o = el("option", "", label); o.value = label; suggest.appendChild(o); });
  add.appendChild(suggest);
  add.appendChild(button(T("+ Add rule"), T("Add a rule that gives this label"),
    () => { model.rules = model.rules || []; model.rules.push({id: slug(suggest.value), label: suggest.value, joiner: "all",
             clauses: [{operand: "score", op: suggest.value.toLowerCase().indexOf("bear") >= 0 || suggest.value.toLowerCase().indexOf("down") >= 0 || suggest.value.toLowerCase().indexOf("sell") >= 0 ? "lte" : "gte",
                        value: suggest.value.toLowerCase().indexOf("bear") >= 0 || suggest.value.toLowerCase().indexOf("down") >= 0 || suggest.value.toLowerCase().indexOf("sell") >= 0 ? "−30" : "+30"}]}); send(); }));
  rules.appendChild(add);

  // ---------------------------------------------------------------- confirmations and vetoes
  const checksBox = el("div", "col");
  mid.appendChild(checksBox);
  const chh = el("div", "hd");
  chh.appendChild(el("h3", "", T("Confirmations and vetoes")));
  chh.appendChild(el("span", "muted", T("Optional. A confirmation is reported as met or not met; a veto that fires makes every label Vetoed.")));
  checksBox.appendChild(chh);
  function slugKey(text) {
    let k = String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 36) || "check";
    const taken = new Set((model.conditions || []).map((c) => c.key));
    let out = k, n = 2;
    while (taken.has(out)) { out = k + "_" + n; n += 1; }
    return out;
  }
  (model.conditions || []).forEach((c, ci) => {
    const row = el("div", "rule");
    ["confirmation", "veto"].forEach((k) => {
      const b = button(k === "veto" ? T("⛔ Veto") : T("✅ Confirmation"), k === "veto" ? T("When true, the Group is vetoed.") : T("Reported as met or not met."),
                       () => { c.kind = k; send(); }, c.kind === k ? "on" : "");
      b.setAttribute("aria-pressed", c.kind === k ? "true" : "false");
      row.appendChild(b);
    });
    const lab = wrapBox(c.label || "", c.kind === "veto" ? T("Name of this veto") : T("Name of this confirmation"), (v) => { c.label = v; send(); }, "cname");
    row.appendChild(lab);
    row.appendChild(el("span", "muted", T("when")));
    (c.clauses || []).forEach((x, xi) => drawClause(c, x, xi, row));
    row.appendChild(button(T("+ condition"), T("Add another condition"),
      () => { c.clauses = c.clauses || []; c.clauses.push({operand: "score", op: "gte", value: "+30"}); send(); }));
    row.appendChild(button("🗑", c.kind === "veto" ? T("Remove this veto") : T("Remove this confirmation"), () => { model.conditions.splice(ci, 1); send(); }, "sq del trash rmrule"));
    checksBox.appendChild(row);
  });
  // Checks kept as provided (recent events, "at least 2 of"): shown read-only with their own wording; they stay in
  // the Group exactly as they were, and can be removed.
  (model.kept || []).forEach((c, ci) => {
    const row = el("div", "rule kept");
    row.appendChild(el("span", "lbl", c.kind === "veto" ? T("⛔ Veto") : T("✅ Confirmation")));
    row.appendChild(el("span", "", c.label));
    row.appendChild(el("span", "muted", T("kept as provided: more than this editor can change yet")));
    row.appendChild(button("🗑", c.kind === "veto" ? T("Remove this veto") : T("Remove this confirmation"), () => { model.kept.splice(ci, 1); send(); }, "sq del trash rmrule"));
    checksBox.appendChild(row);
  });
  const addChecks = el("div", "hd");
  addChecks.appendChild(button(T("+ Confirmation"), T("Add a confirmation (reported as met or not met)"), () => {
    model.conditions = model.conditions || [];
    model.conditions.push({key: slugKey("confirmation"), label: "Confirmation", kind: "confirmation", joiner: "all",
                           clauses: [{operand: "score", op: "gte", value: "+50"}]}); send(); }));
  addChecks.appendChild(button(T("+ Veto"), T("Add a veto (when true, every label becomes Vetoed)"), () => {
    model.conditions = model.conditions || [];
    model.conditions.push({key: slugKey("veto"), label: "Veto", kind: "veto", joiner: "all",
                           clauses: [{operand: "score", op: "lte", value: "0"}]}); send(); }));
  checksBox.appendChild(addChecks);
}
"""

_COMPONENT = None


def component():
    """Registered once per process, like the app's other components."""
    global _COMPONENT
    if _COMPONENT is None:
        import streamlit as st

        _COMPONENT = i18n.with_words(st.components.v2.component("lattice_group_editor", js=i18n.js_ready(JS), css=CSS), JS)
    return _COMPONENT


SET_JS = r"""
export default function(component) {
  const { data, setTriggerValue, parentElement } = component;
  const state = data || {};
  const catalogue = state.catalogue || [];
  const groupsAvail = state.groups || [];
  const byId = {};
  catalogue.forEach((s) => { byId[s.id] = s; });
  const bySource = {};
  groupsAvail.forEach((g) => { bySource[g.source] = g; });
  let model = JSON.parse(JSON.stringify(state.model || {groups: [], standalone: [], lines: []}));
  // Remove the lines that test something being removed, inside ANY and THEN boxes too; empty boxes go.
  function dropLines(lines, gone) {
    return (lines || []).map((l) => {
      if (l.seq) {
        const q = Object.assign({}, l.seq);
        ["first", "then", "cancel"].forEach((p) => { q[p] = (q[p] || []).filter((x) => !gone(x)); });
        return (q.first.length || q.then.length) ? {seq: q} : null;
      }
      if (l.any) { const a = l.any.filter((x) => !gone(x)); return a.length ? {any: a} : null; }
      if (l.none) { const a = l.none.filter((x) => !gone(x)); return a.length ? {none: a} : null; }
      return gone(l) ? null : l;
    }).filter((l) => l);
  }
  let query = (window.__latSetQuery || "");

  Array.from(parentElement.children).filter((c) => c.classList && c.classList.contains("lat")).forEach((c) => c.remove());
  const root = el("div", "lat");
""" + SPLITTER_JS + FAMILY_JS + canvas_tiles.js() + r"""
  parentElement.appendChild(root);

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
  function send() { setTriggerValue("model", JSON.stringify(model)); }
  // 13 Dec 2026: "in the last N candles" can't ask further back than the signal looks (its lookback). The limit is
  // shown beside the box and a bigger number is brought back to it, so a wrong rule can't be made.
  function keepWithin(input, most) {
    const n = Number(input.value);
    if (!Number.isInteger(n) || n < 1) input.value = "1";            // a whole number of candles, 1 or more
    else if (most && n > most) input.value = String(most);
    showLimit(input, most);
    return input.value;
  }
  function showLimit(input, most) {        // the limit sits on the box: placeholder, hover text, red when past it
    if (!most) return;
    input.placeholder = "≤" + most;
    input.title = T("This signal looks back {n} candles, so the most it can answer is {n}. Raise its lookback setting to look further.", {n: most});
    const n = Number(input.value);
    input.style.outline = (!Number.isInteger(n) || n < 1 || n > most) ? "2px solid #d33" : "";
  }
  function key(base) {
    base = String(base).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 30) || "item";
    if (!/^[a-z]/.test(base)) base = ("g_" + base).slice(0, 30);
    const taken = new Set([...(model.groups || []).map((g) => g.key), ...(model.standalone || []).map((m) => m.key)]);
    let k = base, n = 2;
    while (taken.has(k)) { k = base + "_" + n; n += 1; }
    return k;
  }
  function addGroup(source) {
    const g = bySource[source];
    if (!g) return;
    model.groups = model.groups || [];
    model.groups.push({key: key(g.name.split(" v")[0]), source: source});
    send();
  }
  function addSignal(id, want) {
    if (String(id).indexOf("@") > 0) { want = String(id).split("@")[1]; id = String(id).split("@")[0]; }
    const s = byId[id];
    if (!s) return;
    const tf = s.timeframes.indexOf(want) >= 0 ? want : (s.timeframes.indexOf("1D") >= 0 ? "1D" : s.timeframes[0]);
    model.standalone = model.standalone || [];
    model.standalone.push({key: key(id.split(".").slice(-1)[0] + "_" + tf), id: s.id, version: s.version, timeframe: tf, role: "condition"});
    send();
  }
  function subjectPicker(item, name) {
    // E4: read this item on the scanned asset (default) or on one fixed asset, at the same moment.
    const wrap = el("span", "hd");
    wrap.style.margin = "0";
    const kind = el("select");
    kind.setAttribute("aria-label", T("Which asset {name} is read on", {name: name}));
    kind.title = T("Read on the asset being scanned, or always on one fixed asset (for example COIN), at the same moment.");
    // Until a match is picked the line has no fixed asset yet, so the chosen kind is remembered here; otherwise the
    // redraw after a search would put the list back to "the scanned asset".
    const pending = (window.__latFixedKind || {})[item.key] || "";
    const bench = !!(item.subject && item.subject.benchmark);     // the market's benchmark: S&P 500 or Bitcoin (19 Dec 2026)
    const shownKind = bench ? "benchmark" : item.subject ? item.subject.kind : pending;
    [["", T("📌 the scanned asset")], ["benchmark", T("📌 its market (S&P 500 or Bitcoin)")], ["crypto", T("📌 fixed crypto")],
     ["equity", T("📌 fixed equity")]].forEach(([v, t]) => {
      const o = el("option", "", t); o.value = v;
      if (shownKind === v) o.selected = true;
      kind.appendChild(o);
    });
    const id = el("input");
    id.size = 12; id.placeholder = T("Name or ticker, then Enter"); id.setAttribute("aria-label", T("Fixed asset for {name}", {name: name}));
    id.title = T("Type a name or ticker and press Enter (or 🔍) to search the market, as in the Watchlist editor.");
    id.value = item.subject && !bench ? item.subject.id : ((state.search || {}).slot === item.key ? state.search.q : "");
    id.style.display = !bench && (item.subject || shownKind) ? "" : "none";
    const slot = item.key;
    // Market search, as in the Watchlist editor: Python asks CoinGecko (coins) or Yahoo (equities) and sends back
    // matches; picking one fixes the line to that asset (a coin by its CoinGecko id, an equity by its ticker).
    const search = () => {
      const q = id.value.trim();
      if (!kind.value || !q) return;
      setTriggerValue("search", JSON.stringify({slot: slot, kind: kind.value, q: q, nonce: Date.now()}));
    };
    const apply = () => {
      window.__latFixedKind = Object.assign(window.__latFixedKind || {}, {[slot]: kind.value});
      if (!kind.value) { delete item.subject; send(); return; }
      if (kind.value === "benchmark") { item.subject = {benchmark: true}; send(); return; }
      id.style.display = "";
      go.style.display = "";
      if (item.subject && (item.subject.benchmark || item.subject.kind !== kind.value)) { delete item.subject; id.value = ""; send(); }
      id.focus();
    };
    kind.addEventListener("change", apply);
    id.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); search(); } });
    wrap.appendChild(kind); wrap.appendChild(id);
    const go = button("🔍", T("Search the market for this name or ticker"), search, "sq");
    go.style.display = id.style.display;
    wrap.appendChild(go);
    const found = state.search || {};
    if (found.slot === slot && found.kind === kind.value && found.nonce !== window.__latSearchUsed) {
      const list = el("div", "found");
      if (!(found.results || []).length) list.appendChild(el("div", "muted", T("No match for “{q}”. Try another name or ticker.", {q: found.q})));
      (found.results || []).forEach((r) => {
        const b = el("button", "pick", r.label);
        b.type = "button";
        b.title = T("Read this line on {name}", {name: r.label});
        b.addEventListener("click", () => {
          window.__latSearchUsed = found.nonce;
          item.subject = {kind: found.kind, id: r.id};
          send();
        });
        list.appendChild(b);
      });
      wrap.appendChild(list);
    }
    return wrap;
  }
  function onDrop(raw) {
    if (raw.indexOf("group|") === 0) addGroup(raw.slice(6));
    else if (raw.indexOf("signal|") === 0) addSignal(raw.slice(7));
  }

  // ---------------------------------------------------------------- library
  const lib = el("div", "col lib");
  root.appendChild(lib);
  lib.appendChild(el("h3", "", T("Groups and signals")));
  lib.appendChild(el("div", "muted", T("Drag into the Set, or tap +. A Group goes in exactly as saved.")));
  const search = el("input", "wide");
  search.placeholder = T("Search…");
  search.value = query;
  search.setAttribute("aria-label", T("Search Groups and signals"));
  lib.appendChild(search);
  const list = el("div");
  lib.appendChild(list);
  function chip(label, sub, hint, payload, onAdd, addTitle, icons, tiles) {
    const c = el("div", "chip");
    c.draggable = true;
    c.title = hint || "";
    c.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", payload); });
    if (tiles && tiles.length) c.appendChild(ctTiles(tiles, 84, 48));     // a Group: its signals' pictures
    const nm = el("div", "nm");
    const top = el("div", "", label);
    nm.appendChild(top);
    if (sub) nm.appendChild(el("div", "muted", sub));
    c.appendChild(nm);
    c.appendChild(button("+", addTitle, onAdd, "sq"));
    return c;
  }
  function drawLibrary() {
    list.replaceChildren();
    const q = query.toLowerCase();
    const gs = groupsAvail.filter((g) => !q || g.name.toLowerCase().indexOf(q) >= 0);
    const groupChip = (g) => {
      const sub = (g.owner === "starter" ? T("provided") : g.owner) + " · " + (g.labels.length ? T("labels: {list}", {list: g.labels.join(", ")}) : (g.has_score ? T("score only") : T("no score")));
      return chip(g.name, sub, T("Members: {list}", {list: (g.members || []).join(", ")}), "group|" + g.source, () => addGroup(g.source), T("Add {name} to the Set", {name: g.name}), g.icons, g.tiles);
    };
    // What MarketNavi provides (the starter Groups) sits in its own folded section at the top; the setting
    // in ⚙️ Settings hides it. A starter already in this Set stays usable either way.
    const given = state.show_provided === false ? [] : gs.filter((g) => g.owner === "starter");
    const mine = gs.filter((g) => g.owner !== "starter");
    if (given.length) {
      const box = el("details", "prov");
      box.open = !!window.__latProvOpen || !!q;
      box.addEventListener("toggle", () => { if (!q) window.__latProvOpen = box.open; });
      const sum = el("summary", "", T("Provided by MarketNavi · {n}", {n: given.length}));
      sum.title = T("MarketNavi's provided Groups: the readings the app itself uses. Hide them in ⚙️ Settings → Show provided starters and examples.");
      box.appendChild(sum);
      given.forEach((g) => box.appendChild(groupChip(g)));
      list.appendChild(box);
    }
    list.appendChild(el("div", "cat", T("Your Groups")));
    if (!mine.length) list.appendChild(el("div", "muted", T("No saved Groups yet: save one in Signal Groups.")));
    mine.forEach((g) => list.appendChild(groupChip(g)));
    if (state.families) {
      window.__latSetFam = window.__latSetFam || {};
      drawFamilies(list, state.families, catalogue, q, window.__latSetFam, (id, tf) => addSignal(id, tf), (id, tf) => "signal|" + id + "@" + tf);
      return;
    }
    list.appendChild(el("div", "cat", T("Single signals")));
    // Clustered under a heading for each kind, as in Signal Groups.
    let last = null;
    catalogue.filter((s) => !q || s.name.toLowerCase().indexOf(q) >= 0 || s.category_label.toLowerCase().indexOf(q) >= 0)
      .forEach((s) => {
        if (s.category_label !== last) { list.appendChild(el("div", "cat sub", s.category_label)); last = s.category_label; }
        // The same lines under the name as in Signal Groups: the badge, then "condition only".
        const c = chip(s.name, "", s.hint, "signal|" + s.id, () => addSignal(s.id), T("Add {name} to the Set", {name: s.name}));
        const nm = c.querySelector(".nm");
        if (s.badge) nm.appendChild(el("div", "badge", s.badge));
        if (!s.can_score) nm.appendChild(el("div", "muted", T("condition only")));
        list.appendChild(c);
      });
  }
  search.addEventListener("input", () => { query = search.value; window.__latSetQuery = query; drawLibrary(); });
  drawLibrary();

  // ---------------------------------------------------------------- set
  const mid = el("div", "mid");
  root.appendChild(mid);
  addSplitter(root, lib, mid);
  const box = el("div", "col");
  mid.appendChild(box);
  const name = el("input", "wide");
  name.value = model.name || ""; name.placeholder = T("Set name"); name.setAttribute("aria-label", T("Set name"));
  name.addEventListener("change", () => { model.name = name.value; send(); });
  box.appendChild(name);
  // What it looks for is written automatically from what is inside (10 Dec 2026: the optional box went).
  const inHead = el("div", "inhead");
  inHead.appendChild(el("b", "", T("In this Set")));
  inHead.appendChild(el("span", "muted", T("the Groups and signals the Decision can use")));
  box.appendChild(inHead);
  const drop = el("div", "drop");
  drop.style.marginTop = "10px";
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); onDrop(e.dataTransfer.getData("text/plain")); });
  box.appendChild(drop);
  if (!(model.groups || []).length && !(model.standalone || []).length) drop.appendChild(el("div", "muted", T("Drag Groups or signals here, or tap +.")));
  (model.groups || []).forEach((g, i) => {
    const info = bySource[g.source] || {name: T("(no longer readable)"), labels: [], has_score: false};
    const card = el("div", "card setcard");
    card.appendChild((info.tiles || []).length ? ctTiles(info.tiles, 72, 42) : el("span", "nopic"));
    const gName = el("div", "nm", info.name);          // what it looks at, in small text, as in the signal list
    gName.insertBefore(el("div", "kind", T("Group")), gName.firstChild);
    if (info.fit) { const mr = el("div", "mrow"); mr.appendChild(marketStrip(info.fit)); gName.appendChild(mr); }
    const words = (info.icons || []).map((c) => c.word).filter(Boolean);
    if (words.length) gName.appendChild(el("div", "sub", words.join(" · ")));
    card.appendChild(gName);
    const gc = el("div", "ctrls");
    const gives = info.labels.length ? T("Gives a label and a score") : (info.has_score ? T("Gives a score") : "");
    if (gives) gc.appendChild(el("span", "tag gives", gives));
    gc.appendChild(subjectPicker(g, info.name));
    card.appendChild(gc);
    card.appendChild(button("🗑", T("Remove {name}", {name: info.name}), () => {
      model.groups.splice(i, 1);
      model.lines = dropLines(model.lines, (x) => x.group === g.key);
      send(); }, "sq del trash"));
    drop.appendChild(card);
  });
  // ⚙ A signal's own settings (such as an EMA's length): a small control for each, the usual value unless changed.
  function settingsBox(m, s) {
    const spec = s.params || {};
    const names = Object.keys(spec);
    const box = el("span", "set");
    if (!names.length) {
      if (m.params && Object.keys(m.params).length) {            // settings kept from a provided Set
        box.appendChild(el("span", "tag", "⚙ " + Object.keys(m.params).sort().map((k) => k.replace(/_/g, " ") + " " + m.params[k]).join(", ")));
      }
      return box;
    }
    box.appendChild(el("span", "muted", "⚙"));
    names.forEach((k) => {
      const p = spec[k];
      const now = (m.params || {})[k] !== undefined ? m.params[k] : p.default;
      const word = p.label || k.replace(/_/g, " ");
      let input;
      if (p.kind === "choice") {
        input = el("select");
        p.choices.forEach((c) => { const o = el("option", "", (p.words || {})[String(c)] || String(c)); o.value = c; if (String(c) === String(now)) o.selected = true; input.appendChild(o); });
        box.appendChild(el("span", "muted", word));
      } else {
        input = el("input");
        input.type = "number"; input.value = now; input.style.width = "6.5em";
        if (p.min !== null && p.min !== undefined) input.min = p.min;
        if (p.max !== null && p.max !== undefined) input.max = p.max;
        if (p.kind === "float") input.step = "any";
        box.appendChild(el("span", "muted", word));
      }
      input.title = (p.doc || word) + " (usual: " + p.default + ")";
      input.setAttribute("aria-label", T("{setting} of {signal}", {setting: word, signal: s.name}));
      input.addEventListener("change", () => {
        let v = input.value;
        if (p.kind === "choice") { const hit = p.choices.find((c) => String(c) === v); if (hit !== undefined) v = hit; }
        if (p.kind === "int") v = Math.round(Number(v));
        if (p.kind === "float") v = Number(v);
        if (p.kind !== "choice" && (!isFinite(v) || (p.min != null && v < p.min) || (p.max != null && v > p.max))) { input.value = now; return; }
        m.params = Object.assign({}, m.params || {});
        if (v === p.default) delete m.params[k]; else m.params[k] = v;
        if (!Object.keys(m.params).length) delete m.params;
        send();
      });
      box.appendChild(input);
    });
    return box;
  }
  (model.standalone || []).forEach((m, i) => {
    const s = byId[m.id] || {name: m.id, timeframes: [m.timeframe]};
    const card = el("div", "card setcard");
    card.appendChild(s.tile ? ctPic(s.tile, 72, m.timeframe) : el("span", "nopic"));
    const sName = el("div", "nm", s.name);
    sName.insertBefore(el("div", "kind", T("Signal")), sName.firstChild);
    if (s.fit) { const mr = el("div", "mrow"); mr.appendChild(marketStrip(s.fit)); sName.appendChild(mr); }
    if (s.category_label) sName.appendChild(el("div", "sub", s.category_label));
    card.appendChild(sName);
    const sc = el("div", "ctrls");
    const tf = el("select");
    tf.setAttribute("aria-label", T("Timeframe of {name}", {name: s.name}));
    s.timeframes.forEach((t) => { const o = el("option", "", t); o.value = t; if (t === m.timeframe) o.selected = true; tf.appendChild(o); });
    tf.addEventListener("change", () => { m.timeframe = tf.value; send(); });
    sc.appendChild(tf);
    // T("Condition") T("Context")
    ["condition", "context"].forEach((r) => {
      const b = button(T(r.charAt(0).toUpperCase() + r.slice(1)), r === "condition" ? T("Used in the decision.") : T("Shown for context; changes nothing."),
                       () => { m.role = r; send(); }, m.role === r ? "on" : "");
      b.setAttribute("aria-pressed", m.role === r ? "true" : "false");
      sc.appendChild(b);
    });
    const mt = (state.member_tags || {})[m.key];
    if (mt) sc.appendChild(el("span", "tag", mt));
    sc.appendChild(settingsBox(m, s));
    sc.appendChild(subjectPicker(m, s.name));
    card.appendChild(sc);
    card.appendChild(button("🗑", T("Remove {name}", {name: s.name}), () => {
      model.standalone.splice(i, 1);
      model.lines = dropLines(model.lines, (x) => x.member === m.key);
      send(); }, "sq del trash"));
    drop.appendChild(card);
  });

  // ---------------------------------------------------------------- decision
  const dec = el("div", "col");
  mid.appendChild(dec);
  const dh = el("div", "hd");
  dh.appendChild(el("h3", "", T("Decision: when does this Set say Yes?")));
  dec.appendChild(dh);
  const targets = state.targets || [];
  const tByKey = {};
  targets.forEach((t) => { tByKey[t.key] = t; });
  const tkey = (l) => l.target === "member" ? "member:" + l.member + ":" + (l.field || "")
    : l.target === "condition" ? "condition:" + l.group + ":" + l.condition : l.target + ":" + l.group;
  const OPS = {number: [["gte", T("is at least")], ["lte", T("is at most")], ["exists", T("has a value")]], "yes/no": [["yes", T("is yes")], ["no", T("is no")]],
               label: [["is", T("is")], ["is_not", T("is not")], ["is_one_of", T("is one of")]], recency: [["within", T("in the last")], ["not_within", T("not in the last")]]};
  function fresh() {
    const t = targets[0];
    if (!t) return null;
    return {target: t.target, group: t.group, member: t.member, field: t.field, condition: t.condition,
            op: (OPS[t.type] || OPS.number)[0][0], value: t.type === "number" ? "+30" : t.type === "recency" ? "3" : t.values.length ? t.values[0][0] : ""};
  }
  function lineRow(l, onRemove) {
    const row = el("div", "rule setline");
    const t = tByKey[tkey(l)] || {type: "number", values: [], scale: ""};
    if ((t.tiles || []).length) row.appendChild(t.tiles.length > 1 || t.target !== "member" ? ctTiles(t.tiles, 72, 42) : ctPic(t.tiles[0], 72, ""));
    const pick = el("select");
    pick.setAttribute("aria-label", T("Reading"));
    targets.forEach((x) => { const o = el("option", "", x.label); o.value = x.key; if (x.key === tkey(l)) o.selected = true; pick.appendChild(o); });
    pick.addEventListener("change", () => {
      const n = tByKey[pick.value];
      l.target = n.target; l.group = n.group; l.member = n.member; l.field = n.field; l.condition = n.condition;
      l.op = (OPS[n.type] || OPS.number)[0][0];
      l.value = n.type === "number" ? "" : n.type === "recency" ? "3" : n.values.length ? n.values[0][0] : "";
      send();
    });
    row.appendChild(pick);
    const ops = el("select");
    ops.setAttribute("aria-label", T("Comparison"));
    (OPS[t.type] || OPS.number).forEach(([k, txt]) => { const o = el("option", "", txt); o.value = k; if (k === l.op) o.selected = true; ops.appendChild(o); });
    ops.addEventListener("change", () => {
      // "is one of" holds a list of labels; going back to "is" keeps the first (19 Dec 2026)
      if (ops.value === "is_one_of" && !Array.isArray(l.value)) l.value = l.value ? [l.value] : [];
      if (ops.value !== "is_one_of" && Array.isArray(l.value)) l.value = l.value[0] || "";
      l.op = ops.value; send();
    });
    row.appendChild(ops);
    if (t.type === "label" && l.op === "is_one_of") {
      const box = el("div", "oneof"); box.setAttribute("role", "group"); box.setAttribute("aria-label", T("Value"));
      const picked = Array.isArray(l.value) ? l.value : [l.value];
      t.values.forEach(([id, label]) => {
        const lab = el("label", "pick");
        const c = el("input"); c.type = "checkbox"; c.checked = picked.indexOf(id) >= 0;
        c.addEventListener("change", () => {
          const now = t.values.map(([x]) => x).filter((x) => x === id ? c.checked : picked.indexOf(x) >= 0);
          l.value = now; send();
        });
        lab.appendChild(c); lab.appendChild(el("span", "", label)); box.appendChild(lab);
      });
      row.appendChild(box);
    } else if ((t.type === "number" && l.op !== "exists") || t.type === "recency") {
      const v = el("input"); v.value = l.value || ""; v.size = t.type === "recency" ? 3 : 6; v.setAttribute("aria-label", T("Value"));
      const most = t.type === "recency" ? t.max : null;
      v.addEventListener("change", () => { l.value = t.type === "recency" ? keepWithin(v, most) : v.value; send(); });
      row.appendChild(v);
      showLimit(v, most);
      row.appendChild(el("span", "muted", t.type === "recency" ? T("candles") : (t.scale || "")));
    } else if (t.type === "label") {
      const v = el("select"); v.setAttribute("aria-label", T("Value"));
      t.values.forEach(([id, label]) => { const o = el("option", "", label); o.value = id; if (id === l.value) o.selected = true; v.appendChild(o); });
      v.addEventListener("change", () => { l.value = v.value; send(); });
      row.appendChild(v);
    }
    row.appendChild(button("🗑", T("Remove this line"), onRemove, "sq del trash rmrule"));
    return row;
  }
  const all = el("div", "col");
  all.style.borderColor = "#0f766e";
  const ah = el("div", "hd");
  ah.appendChild(el("span", "lbl", T("ALL · AND")));
  ah.appendChild(el("span", "muted", T("Every line in this box must hold. An ANY box inside counts as one line.")));
  all.appendChild(ah);
  if (!targets.length) all.appendChild(el("div", "muted", T("Add a Group or a Condition signal first; then its readings can be tested here.")));
  (model.lines || []).forEach((line, i) => {
    if (line.seq) {
      const q = line.seq;
      const box = el("div", "fixed");
      box.style.flexDirection = "column"; box.style.alignItems = "stretch"; box.style.borderColor = "#7c3aed";
      const head = el("div", "hd");
      head.appendChild(el("span", "lbl", "⏭ " + T("THEN")));
      head.appendChild(el("span", "muted", T("First, on an earlier close; then, within the days you choose.")));
      head.appendChild(button("🗑", T("Remove this THEN box"), () => { model.lines.splice(i, 1); send(); }, "sq del trash"));
      box.appendChild(head);
      const part = (key, title, hint, addText) => {
        const h = el("div", "hd");
        if (title) h.appendChild(el("span", "lbl", title));
        h.appendChild(el("span", "muted", hint));
        box.appendChild(h);
        q[key] = q[key] || [];
        q[key].forEach((l, j) => box.appendChild(lineRow(l, () => { q[key].splice(j, 1); send(); })));
        box.appendChild(button(addText, hint, () => { const f = fresh(); if (f) { q[key].push(f); send(); } }));
      };
      part("first", T("1 · First"), T("All of these held on an earlier daily close."), T("+ First line"));
      const w = el("div", "hd");
      w.appendChild(el("span", "lbl", T("2 · Then, within")));
      const days = el("input"); days.type = "number"; days.min = 1; days.max = 20; days.value = q.within || 5;
      days.style.width = "4em"; days.setAttribute("aria-label", T("Within this many closed daily candles"));
      days.title = T("Closed daily candles of the scanned asset: every day for coins, trading days for shares (1 to 20).");
      days.addEventListener("change", () => { q.within = Math.min(20, Math.max(1, parseInt(days.value, 10) || 5)); send(); });
      w.appendChild(days);
      w.appendChild(el("span", "muted", T("daily closes")));
      box.appendChild(w);
      part("then", "", T("All of these hold on a later close."), T("+ Then line"));
      if ((q.cancel || []).length) {
        part("cancel", T("3 · Cancel if"), T("If all of these hold on a close after First, that First no longer counts."), T("+ Cancel line"));
      } else {
        box.appendChild(button(T("+ Cancel if…"), T("Optional: a reading that, if it happens after First, cancels it"),
                               () => { const f = fresh(); if (f) { q.cancel = [f]; send(); } }));
      }
      all.appendChild(box);
    } else if (line.any) {
      const anyBox = el("div", "fixed");
      anyBox.style.flexDirection = "column"; anyBox.style.alignItems = "stretch";
      const head = el("div", "hd");
      head.appendChild(el("span", "lbl", T("ANY · OR")));
      head.appendChild(el("span", "muted", T("This box holds if any of its lines holds.")));
      head.appendChild(button("🗑", T("Remove this ANY box"), () => { model.lines.splice(i, 1); send(); }, "sq del trash"));
      anyBox.appendChild(head);
      line.any.forEach((l, j) => anyBox.appendChild(lineRow(l, () => { line.any.splice(j, 1); if (!line.any.length) model.lines.splice(i, 1); send(); })));
      anyBox.appendChild(button(T("+ line in this box"), T("Add a line to this ANY box"), () => { const f = fresh(); if (f) { line.any.push(f); send(); } }));
      all.appendChild(anyBox);
    } else if (line.none) {
      // drawn in its own red box under ALL (below)
    } else {
      all.appendChild(lineRow(line, () => { model.lines.splice(i, 1); send(); }));
    }
  });
  const adds = el("div", "hd");
  const addLine = button(T("+ Line"), T("Add a line that must hold"), () => { const f = fresh(); if (f) { model.lines = model.lines || []; model.lines.push(f); send(); } });
  const addAny = button(T("+ ANY (OR) box"), T("Add a box where any one of its lines is enough"), () => { const f = fresh(); if (f) { model.lines = model.lines || []; model.lines.push({any: [f]}); send(); } });
  const seqCount = (model.lines || []).filter((l) => l.seq).length;
  const addSeq = button(T("+ ⏭ THEN box"), seqCount >= 2 ? T("At most 2 THEN boxes in a Set")
                        : T("A then B: First on an earlier close, then Then within N daily closes"),
                        () => { const f = fresh(), g = fresh(); if (f) { model.lines = model.lines || [];
                                model.lines.push({seq: {first: [f], then: [g], within: 5, cancel: []}}); send(); } });
  const hasNone = (model.lines || []).some((l) => l.none);
  const addNone = button(T("+ NONE box"), T("Add a box of red flags: if any one of its lines holds, the answer is No"),
                         () => { const f = fresh(); if (f) { model.lines = model.lines || []; model.lines.push({none: [f]}); send(); } });
  addLine.disabled = addAny.disabled = !targets.length;
  addSeq.disabled = !targets.length || seqCount >= 2;
  addNone.disabled = !targets.length || hasNone;
  adds.appendChild(addLine); adds.appendChild(addAny); adds.appendChild(addNone); adds.appendChild(addSeq);
  all.appendChild(adds);
  dec.appendChild(all);
  // 🚩 The NONE box (10 Dec 2026): "…but NONE of these". One of its lines holding is enough to make the answer No;
  // a line that can't be read makes it Unknown, never Yes.
  (model.lines || []).forEach((line, i) => {
    if (!line.none) return;
    const nb = el("div", "col nonebox");
    const nh = el("div", "hd");
    nh.appendChild(el("span", "lbl", T("…but NONE of these")));
    nh.appendChild(el("span", "muted", T("One of these is enough to make the answer No.")));
    nh.appendChild(button("🗑", T("Remove the NONE box"), () => { model.lines.splice(i, 1); send(); }, "sq del trash"));
    nb.appendChild(nh);
    line.none.forEach((l, j) => nb.appendChild(lineRow(l, () => { line.none.splice(j, 1); if (!line.none.length) model.lines.splice(i, 1); send(); })));
    nb.appendChild(button(T("+ Line"), T("Add a red flag to this box"), () => { const f = fresh(); if (f) { line.none.push(f); send(); } }));
    dec.appendChild(nb);
  });
  const how = el("div", "fixed");
  how.style.flexDirection = "column"; how.style.alignItems = "flex-start";
  how.appendChild(el("div", "", T("🔒 How the answer is decided (fixed)")));
  how.appendChild(el("div", "muted", T("Yes: every line holds (an ANY box: at least one of its lines; a THEN box: First on an earlier close, then Then, in time), and no NONE line holds.")));
  how.appendChild(el("div", "muted", T("No: at least one line fails, or a NONE line holds, even if others are missing: missing data cannot rescue it.")));
  how.appendChild(el("div", "muted", T("Unknown: nothing fails, but something needed is missing; it names what.")));
  dec.appendChild(how);
}
"""

_SET_COMPONENT = None


def set_component():
    global _SET_COMPONENT
    if _SET_COMPONENT is None:
        import streamlit as st

        _SET_COMPONENT = i18n.with_words(st.components.v2.component("lattice_set_editor", js=i18n.js_ready(SET_JS), css=CSS), SET_JS)
    return _SET_COMPONENT


def _instant(js: str, name: str) -> str:
    """Draw an edit at once in the browser; Python's checked version (descriptions, checks) follows. Without this the
    editor waited for the round trip to Python before showing the change."""
    head = "export default function(component) {\n  const { data, setTriggerValue, parentElement } = component;\n  const state = data || {};"
    assert head in js
    js = js.replace(head, f"""export default function {name}(component) {{
  const {{ data, setTriggerValue, parentElement }} = component;
  const state = Object.assign({{}}, data || {{}}, component.__local ? {{model: component.__local}} : {{}});
  component.__local = null;""", 1)
    send = 'function send() { setTriggerValue("model", JSON.stringify(model)); }'
    assert send in js
    return js.replace(send, f"""function send() {{
    setTriggerValue("model", JSON.stringify(model));
    component.__local = JSON.parse(JSON.stringify(model));
    {name}(component);
  }}""", 1)


JS = i18n.js_ready(_instant(JS, "latticeGroup"))
SET_JS = i18n.js_ready(_instant(SET_JS, "latticeSet"))
