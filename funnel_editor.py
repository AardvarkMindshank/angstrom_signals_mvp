"""
🔻 Funnels in Lattice (the approved decision in docs/research/funnel_editor_brief_2026-11-10.md; contracts in
docs/design/funnels_v2_spec.md).

Start from a ready-made funnel or one of your own → change it → save and activate. Beginners change the direction,
the pool (at the wide top of the funnel) and the leave rule; the stages below it take any provided or saved Set, the
close it is checked at, add, remove and reorder, and ⬆ Upgrade when a stage's Set has a newer version. Changes are kept as a
working copy until they are saved, so the live funnel is never reset by accident; what a save will reset is shown
first.
"""

from __future__ import annotations

from i18n import mark, t

import canvas_tiles
import copy
import re

import funnel as fn
import funnel_spec as fs
import funnel_templates as ft
import funnel_view as fv
import drafts as dr

TEMPLATES = [("crypto", "long"), ("crypto", "short"), ("equity", "long"), ("equity", "short")]
MARKET_WORDS = {"crypto": mark("Crypto"), "equity": mark("Equities"), "commodity": mark("Commodities"),
                "forex": mark("Forex")}
TF_LABELS = {"15m": "15m", "30m": "30m", "1h": "1h", "4h": "4h", "12h": "12h", "1D": "1D", "1W": "1W"}   # chart codes, as everywhere
ABOUT = {
    "dip": mark("A trader's dip entry (▲) or rally entry (▼): daily money flow, most higher timeframes agreeing, "
                "4-hour momentum at an extreme against the trend, then the 1-hour confluence of a big Sonar dot, the "
                "Stoch RSI crossing back and a candle closing the right way. Tested on hourly candles of 30 coins "
                "(2021 to Oct 2024): as fixed rules it found the setup but was not followed by better moves than "
                "usual, so use it to find charts to look at, then judge them yourself."),
    "top": mark("A trader's top warning (▼) or bottom warning (▲): daily momentum at an extreme, divergence or an M "
                "(W) shape, then the 1-hour confluence. For a holder it is a nudge to tighten a stop or take some "
                "profit; for the other side, a possible entry. Tested as fixed rules: not followed by better moves "
                "than usual on its own."),
}
FAST_ABOUT = mark("⚡ A fast funnel for day traders: the 4-hour candles set the scene, the 1-hour confirms and the "
                  "15-minute times it, checked every 15 minutes on the top 100 coins (by market cap; change the pool "
                  "in your copy). It comes as a long (▲) and a short (▼) version. News from Ripples shows beside each "
                  "candidate as a light: green when the news agrees, amber for a caution, a grey ring for a quiet move "
                  "with no news behind it. The news is shown, never used to drop a candidate.")
ABOUT.update({
    "breakout": mark("A break out of recent structure on the 4-hour candles with heavy volume, follow-through above "
                     "(below) the VWAP on the 1-hour, then a 15-minute retest that holds. Catches the start of a move "
                     "instead of waiting for a daily trend."),
    "capitulation": mark("A panicky fall (euphoric rise) stretched past the Bollinger band on the 4-hour candles with "
                         "heavy volume, a sign on the 1-hour that the selling (buying) is spent, then the price takes "
                         "back (loses) the VWAP on the 15-minute."),
    "flush": mark("Crypto only: the price swept through a band of estimated leveraged longs (shorts), confirmed by the "
                  "liquidations actually reported and by open interest falling, the forced selling (buying) was "
                  "one-sided and well above the coin's usual, then the price closes back above (below) the swept "
                  "level."),
    "pullback": mark("A 4-hour trend with the Sonar band agreeing, a momentum reset on the 1-hour, then a 15-minute "
                     "candle that pushes back the trend's way on at least usual volume."),
})
# What history said, per fast funnel (sweep_study.py, run 7 Dec 2026 on the hourly derivatives archive)
FAST_TESTED = {
    "flush": mark("Tested on 94 coins, hourly, 15 Sep to 6 Dec 2026, a falling market: 24 hours after a confirmed, "
                  "reclaimed long flush the price was on average 0.9 points better than after an ordinary hour, and "
                  "higher 55% of the time; after a confirmed, reclaimed short squeeze it was 2.4 points lower than "
                  "after an ordinary hour, and lower 71% of the time. One market phase only, and the events cluster "
                  "on the same days, so take it as a first look, not proof."),
    "breakout": mark("Tested on 30 coins, 1 Mar 2021 to 29 Oct 2024, with 1-hour candles standing in for the 15-minute step, a mostly rising market: 24 hours after all three stages of the breakout funnel the price was on average 0.3 points better than after an ordinary hour, but higher only 48% of the time. The breakdown funnel showed no edge: 24 hours on, prices fell less than half the time (43%). A small edge for longs at best, so use it to shortlist, not to decide."),
    "capitulation": mark("Tested on 30 coins, 1 Mar 2021 to 29 Oct 2024, with 1-hour candles standing in for the 15-minute step, a mostly rising market: the capitulation bounce passed its first two stages only 16 times (24 hours on, 0.9 points better than usual, higher 62% of the time), too few to judge. After the first two stages of the blow-off top (395 cases) the price was 2.3% lower 24 hours on, but lower only 54% of the time: a few big drops carry the average."),
    "pullback": mark("Tested on 30 coins, 1 Mar 2021 to 29 Oct 2024, with 1-hour candles standing in for the 15-minute step, a mostly rising market: 24 hours after the fast trend pullback the price was on average only 0.1 points better than after an ordinary hour, and higher 47% of the time. The fast trend rally (short side) showed no edge at all. Treat both as a way to find candidates, not as a signal on their own."),
}
NOTE = mark("Candidate means an asset matches your selected conditions. It is not a recommendation to trade.")

# The stages themselves are drawn by funnel_stages_component.py (the Set list as in Prism, the funnel beside it).


# ----------------------------------------------------------------------------------------------- pure helpers

# 19 Dec 2026 (settings model, approved): the 11 provided funnels of provided.FUNNELS, each with its own market
KINDS = tuple(ft.FUNNEL_NAMES)
STYLE_ICONS = {"Position": "🔭", "Swing": "🌊", "Day": "⚡"}
KIND_ICONS = {k: STYLE_ICONS.get(ft.FUNNEL_STYLE[k], "🔻") for k in KINDS}
CRYPTO_ONLY: tuple[str, ...] = ()            # every provided funnel carries its own market now
for _k in KINDS:                             # what each provided funnel does, from its own stages
    _f = ft.provided_funnel(_k, "long")
    ABOUT[_k] = (f"{ft.FUNNEL_STYLE[_k]}. " + " → ".join(s["label"] for s in _f["stages"]) + ". "
                 + (ft.FUNNEL_NOTE[_k] + ". " if ft.FUNNEL_NOTE[_k] else "")
                 + ("Runs long (▲) or short (▼): the direction is a setting, the Sets are the same." if len(ft.provided_funnel(_k, "short")["stages"]) == len(_f["stages"])
                    else "Runs long (▲) or short (▼): the direction is a setting. Short adds a first stage: "
                    + ft.provided_funnel(_k, "short")["stages"][0]["label"] + "."))


def template(market: str, direction: str, kind: str | None = None) -> dict:
    """A provided funnel to start from. Its market is its own; `market` picks the first funnel for that market when
    no kind is given."""
    kind = kind if kind in KINDS else next((k for k in KINDS if ft.FUNNEL_MARKET[k] == market), KINDS[0])
    t_ = ft.provided_funnel(kind, direction)
    market = t_["market"]
    return {"id": None, "name": t_["name"], "direction": direction, "market": market, "stages": t_["stages"],
            "flicker": True, "alerts": {"in_app": True, "email": False}, "pool": dict(t_.get("pool") or {}),
            "paused": False}


def provenance(f: dict, library: dict) -> str:
    """For your own funnels: 'Your copy of a provided funnel' (unchanged), 'Customised' (started from one, changed) or
    'My funnel'. (A provided original itself is shown read-only, as provided Groups and Sets are.)"""
    kind = ft.kind_of(f["stages"])
    made = ft.provided_funnel(kind, f["direction"], f.get("market") or "crypto")
    if [s["set_body"] for s in f["stages"]] == [s["set_body"] for s in made["stages"]] and \
            [s["timeframe"] for s in f["stages"]] == [s["timeframe"] for s in made["stages"]]:
        return t("Your copy of a provided funnel")
    keys = [provided_key(s.get("set_source")) for s in f["stages"]]
    shapes = [tuple(s["timeframe"] for s in made["stages"])] + (
        ft.EARLIER_SHAPES.get(f.get("market") or "crypto", []) if kind == "trend" else [])
    differs = len(ft.provided_funnel(kind, "long")["stages"]) != len(ft.provided_funnel(kind, "short")["stages"])
    other = ft.provided_funnel(kind, "short")["stages"]
    if differs and f["direction"] == "long" and [(s["set_body"], s["timeframe"]) for s in f["stages"]] == \
            [(s["set_body"], s["timeframe"]) for s in other]:       # made before its two directions differed (28 Dec 2026)
        return t("Your copy of an earlier version of a provided funnel")
    if not differs and all(k and k in library and library[k] == s.get("set_body") for k, s in zip(keys, f["stages"])) and \
            tuple(s["timeframe"] for s in f["stages"]) in shapes:
        return t("Your copy of an earlier version of a provided funnel")
    if any(str(k or "").startswith(("demo:", "pv:")) for k in keys):
        return "Customised"
    return "My funnel"


def provided_key(src: dict | None) -> str | None:
    """The library key of a provided stage Set. The first funnels (10 Nov) recorded "funnel:trend:<tf>:<direction>"
    and "funnel:entry:<direction>"; those name the same Sets as today's keys."""
    key = (src or {}).get("provided")
    if not key:
        return None
    parts = str(key).split(":")
    if parts[0] == "funnel" and len(parts) == 4 and parts[1] == "trend":
        return ft.library_key(parts[2], parts[3])
    if parts[0] == "funnel" and len(parts) == 3 and parts[1] == "entry":
        return ft.library_key(None, parts[2])
    return key


def upgrade_for(stage: dict, library: dict, saved_sets: dict) -> tuple[str, dict, dict] | None:
    """(button text, newer Set body, its source) when the stage's Set has a newer version, else None."""
    src = stage.get("set_source") or {}
    key = provided_key(src)
    if key and key in library and library[key] != stage.get("set_body"):
        return t("⬆ Upgrade to the latest provided version"), copy.deepcopy(library[key]), {"provided": key}
    cid = src.get("config_id")
    if cid and cid in saved_sets:
        latest = saved_sets[cid]["versions"][-1]
        if int(latest["version"]) > int(src.get("version") or 0):
            return (t('⬆ Upgrade to version {latest_version}', latest_version=latest['version']), copy.deepcopy(latest["body"]),
                    {"config_id": cid, "version": latest["version"]})
    return None


def changes(old: dict | None, new: dict) -> tuple[list[str], bool]:
    """(what changed, in words; does saving start every asset again from the pool?)"""
    if not old:
        return [t("A new funnel: it starts quietly, without alerts for what already qualifies.")], False
    out, reset = [], False
    if [s["set_body"] for s in old["stages"]] != [s["set_body"] for s in new["stages"]] or \
            [s["timeframe"] for s in old["stages"]] != [s["timeframe"] for s in new["stages"]]:
        out.append(t("The stages changed (a Set, a check timeframe, a stage added, removed or moved)."))
        reset = True
    if (old.get("market") or "crypto") != (new.get("market") or "crypto"):
        out.append(t("The market changed."))
        reset = True
    elif (old.get("pool") or {}) != (new.get("pool") or {}):
        out.append(t("The pool changed."))
        reset = True
    if old.get("direction") != new.get("direction"):
        out.append(t("The direction changed."))
        reset = True                       # every asset starts again from the pool (19 Dec 2026)
    if bool(old.get("flicker", True)) != bool(new.get("flicker", True)):
        out.append(t("The leave rule changed."))
    if (old.get("alerts") or {}) != (new.get("alerts") or {}):
        out.append(t("The alerts changed."))
    if old.get("name") != new.get("name") or [s.get("label") for s in old["stages"]] != [s.get("label") for s in
                                                                                          new["stages"]]:
        out.append("Names changed.")
    if bool(old.get("paused")) != bool(new.get("paused")):
        out.append("Paused." if new.get("paused") else "Resumed.")
    return out, reset


def save_args(f: dict) -> dict:
    args = {"p_id": f.get("id"), "p_name": f["name"].strip() or "My funnel", "p_direction": f["direction"],
            # each stage carries the funnel's direction (19 Dec 2026, settings model): a direction change is then a
            # change of stages, so the database restarts every asset's place (a long place never carries into short)
            "p_stages": [{**s, "direction": f["direction"]} for s in f["stages"]], "p_flicker": bool(f.get("flicker", True)),
            "p_alerts": f.get("alerts") or {"in_app": True, "email": False}, "p_paused": bool(f.get("paused")),
            # always all nine (12 Dec 2026): with fewer, the database picked an older funnel_save that rejects
            # commodities and forex and skips the funnel limits
            "p_market": f.get("market") or "crypto", "p_pool": f.get("pool") or {}}
    return args


# ----------------------------------------------------------------------------------------------- the section

def _set_choices(library: dict, saved_sets: dict) -> dict:
    """key -> (label, body, source) for every Set a stage can use: the provided ones, then your own (latest)."""
    import perspectives

    out = {}
    for key, doc in library.items():
        if doc.get("decision"):
            out[f"provided:{key}"] = (f"{doc['name']} {perspectives.icons(doc)} (provided)", doc, {"provided": key})
    for cid, c in saved_sets.items():
        latest = c["versions"][-1]
        if (latest.get("body") or {}).get("decision"):
            out[f"saved:{cid}"] = (f"{c['name']} v{latest['version']} (yours)", latest["body"],
                                   {"config_id": cid, "version": latest["version"]})
    return out


def _choice_of(stage: dict, choices: dict) -> str | None:
    src = stage.get("set_source") or {}
    key = provided_key(src)
    if key and f"provided:{key}" in choices:
        return f"provided:{key}"
    if src.get("config_id") and f"saved:{src['config_id']}" in choices:
        return f"saved:{src['config_id']}"
    return None


def render(st, supabase, user_id: str) -> None:
    import time

    import lattice_panel
    import prism
    import signal_groups_inspector as gi

    st.caption(t("🔻 A funnel narrows the top coins or equities down in stages, from the longest timeframe to the hour, and "
                 "keeps the list up to date by itself. It shows as **Dynamic funnel** above the crypto and equity "
                 "tables.") + " " + t(NOTE))
    funnels = fv.load_funnels(supabase, user_id)
    library = prism.demo_sets()
    memo = st.session_state.setdefault("_memo", {})
    hit = memo.get("funnel_sets")
    if hit and time.time() - hit[0] < 60:
        configs = hit[1]
    else:
        configs, _err = gi.saved_configs(supabase)
        memo["funnel_sets"] = (time.time(), configs)
    saved_sets = {c["id"]: c for c in configs if c.get("kind") == "set" and str(c.get("owner_id")) == str(user_id)}

    nxt = st.session_state.pop("_funnel_edit_next", None)
    provided = [f"new:{k}" for k in KINDS]
    for k in ("funnel_edit",):                   # the four provided funnels are one choice now (18 Nov 2026)
        old = st.session_state.get(k)
        if isinstance(old, str) and old.startswith("new:") and old not in provided:
            st.session_state[k] = "new:trend"
    if isinstance(nxt, str) and nxt.startswith("new:") and nxt not in provided:
        _m, _d = (nxt.split(":") + ["crypto", "long"])[1:3]
        st.session_state["fe_prov_market"], st.session_state["fe_prov_dir"] = _m, _d
        nxt = "new:trend"
    keys = [f["id"] for f in funnels] + provided
    if nxt in keys:
        st.session_state["funnel_edit"] = nxt
    if st.session_state.get("funnel_edit") not in keys:
        st.session_state["funnel_edit"] = keys[0]
    names = {f["id"]: f"{'🪙' if (f.get('market') or 'crypto') == 'crypto' else '🏛️'} {f['name']}"
             + (" (paused)" if f.get("paused") else "") for f in funnels}
    for k in KINDS:
        names[f"new:{k}"] = f"{KIND_ICONS[k]} {ft.FUNNEL_NAMES[k]} ({t('provided')})"
    pick = st.selectbox(t("Funnel"), keys, format_func=names.get, key="funnel_edit",
                        help=t("Your own funnels first, then the provided ones (marked provided). As with provided "
                             "Groups and Sets, a provided funnel can't be changed or deleted: make your own copy to "
                             "use it."), placeholder=t("Choose an option"))
    if pick.startswith("new:"):
        _provided_view(st, supabase, pick, funnels, library)
        return

    saved = next((f for f in funnels if f["id"] == pick), None)
    st.session_state["_draft_user"] = user_id
    drafts = st.session_state.setdefault("_funnel_drafts", {})
    bases = st.session_state.setdefault("_funnel_bases", {})
    if pick not in drafts:
        base = copy.deepcopy(saved) if saved else template(*pick.split(":")[1:3])
        base.setdefault("pool", {})
        bases[pick] = copy.deepcopy(base)
        drafts[pick] = base
        kept = dr.restore(st.session_state, supabase, user_id, "funnel", pick)   # changes left unsaved last time
        if kept and kept[0].get("stages"):
            drafts[pick] = kept[0]
            st.session_state["_funnel_restored"] = (pick, kept[1])
    f = drafts[pick]
    market = f.get("market") or "crypto"
    choices = _set_choices(library, saved_sets)

    restored = st.session_state.get("_funnel_restored")
    if restored and restored[0] == pick:
        st.info(t("Your unsaved changes from {when} are back.", when=dr.when(restored[1])) + " "
                + (t("Save to use them, or Discard changes to go back to the saved funnel.") if saved
                   else t("Save to use them, or start again from another choice.")),
                icon=":material/history:")
    badge = provenance(f, library)
    st.markdown(f"**{t(MARKET_WORDS[market])}** · {fn.DIRECTION_ICONS[f['direction']]} "
                f"{'Long' if f['direction'] == 'long' else 'Short'} · *{badge}*"
                + ("" if badge.startswith("Your copy") else t(" · not reviewed or tested by MarketNavi")))
    if badge.startswith("Your copy of an earlier version"):
        latest = template(market, f["direction"], ft.kind_of(f["stages"]))
        if st.button(t("⬆ Update to the latest provided version"), key=f"fe_latest_{pick}",
                     help=t("MarketNavi's provided funnel has changed since you made your copy. This takes its stages; your name, pool and alerts stay. Then Save and activate: "
                          "every asset starts again from the pool, quietly.")):
            f["stages"] = copy.deepcopy(latest["stages"])
            lattice_panel.rerun(st)

    # ------------------------------------------------------------------ basics
    c1, c2 = st.columns(2)
    f["name"] = c1.text_input(t("Name"), value=f["name"], max_chars=80, key=f"fe_name_{pick}")
    _was = f["direction"]
    _new = c2.radio(t("Direction"), ["long", "short"], index=0 if f["direction"] == "long" else 1,
                    horizontal=True, key=f"fe_dir_{pick}",
                    format_func=lambda d: t("▲ Long") if d == "long" else t("▼ Short"),
                    help=t("For every stage: provided Sets switch to their long or short version with it."))
    if _new != _was:
        problem = change_direction(f, _new, library)
        if problem:
            st.warning(problem)
    c3, c4 = st.columns(2)
    flick = c3.radio(t('{a_coin_if_market_crypto_} leaves a stage', a_coin_if_market_crypto_='A coin' if market == 'crypto' else 'An equity'), ["two", "one"], index=0 if f.get("flicker", True) else 1,
                     horizontal=True, key=f"fe_flick_{pick}",
                     format_func=lambda x: t("after 2 No closes in a row") if x == "two" else t("on the first No"),
                     help=t("Two in a row stops coins flickering in and out near a threshold (recommended). The last stage (the entry) always ends on its first No."))
    f["flicker"] = flick == "two"
    alerts = dict(f.get("alerts") or {"in_app": True, "email": False})
    alerts["in_app"] = c4.toggle(t("Alert me on new Candidates"), value=bool(alerts.get("in_app", True)),
                                 key=f"fe_alert_{pick}", help=t("One message per hourly run, only for new Candidates."))
    alerts["first_matches"] = c4.toggle(t("…including the first run"), value=bool(alerts.get("first_matches")),
                                        key=f"fe_first_{pick}",
                                        help=t("Off (recommended): a new or changed funnel starts quietly, without "
                                             "alerts for everything that already qualifies."))
    if not alerts["first_matches"]:
        alerts.pop("first_matches")
    f["alerts"] = alerts
    # Pause and resume live on the Dynamic funnel page, with the funnel's other run controls (Angus, 18 Nov 2026).
    if f.get("paused"):
        st.caption(t("⏸ Paused: not checked until resumed on the Dynamic funnel page."))

    # ------------------------------------------------------------------ pool and stages
    # The pool sits at the wide top of the funnel, in the board (Angus, 18 Nov 2026, as in the mockup).
    st.caption(t("Each stage checks one Set, only for the assets that hold every stage before it. The timeframe is "
                 "**when the stage is checked**; the Set's readings keep their own timeframes. To change a threshold, "
                 "edit a copy of the Set in Signal Sets, then pick it here."))
    problem = st.session_state.pop("funnel_stages_flash", None)
    if problem:
        st.warning(problem, icon=":material/info:")
    st.caption(status_words(f))
    _stages_board(st, f, pick, configs, user_id, library, saved_sets)

    dr.remember(st.session_state, supabase, user_id, "funnel", pick, f, bases.get(pick) or saved or f)

    # ------------------------------------------------------------------ check, summary, save
    blocks, warns = fs.validate(f)
    for b in blocks:
        st.error(b, icon=":material/block:")
    for w in warns:
        st.warning(w, icon=":material/info:")
    what, reset = changes(saved, f)
    if saved and not what:
        st.caption(t("No changes."))
    else:
        st.caption(t("**If you save:**") + " " + " ".join(what)
                   + (t(" Every asset starts again from the pool, quietly (no alerts for what already qualifies).")
                      if reset else ""))
    bar = st.container(horizontal=True, gap="small")
    if bar.button(t("Save and activate") if saved else t("Create this funnel"), type="primary", icon=":material/save:",
                  disabled=bool(blocks) or (saved is not None and not what), key=f"fe_save_{pick}"):
        _save(st, supabase, f, pick, drafts)
    if saved and bar.button(t("Discard changes"), icon=":material/undo:", key=f"fe_discard_{pick}", disabled=not what):
        drafts.pop(pick, None)
        dr.forget(st.session_state, supabase, user_id, "funnel", pick)
        st.session_state.pop("_funnel_restored", None)
        for k in [k for k in st.session_state.keys() if str(k).startswith("fe_") and str(k).endswith(pick)]:
            st.session_state.pop(k, None)
        lattice_panel.rerun(st)
    if saved and bar.button(t("Duplicate"), icon=":material/content_copy:", key=f"fe_dup_{pick}",
                            disabled=len(funnels) >= own_limit(st),
                            help=t("A copy to experiment with; this one keeps running.")):
        copy_ = copy.deepcopy(saved)
        copy_["id"], copy_["name"] = None, f"{saved['name']} (copy)"[:80]
        _save(st, supabase, copy_, None, drafts)
    if saved:
        with bar.popover(t("Delete"), icon=":material/delete:"):
            st.caption(t("The funnel and its places are deleted for good."))
            if st.button(t('Delete “{saved_name}”', saved_name=saved['name']), type="primary", key=f"fe_del_{pick}"):
                try:
                    supabase.rpc("funnel_delete", {"p_id": saved["id"]}).execute()
                    drafts.pop(pick, None)
                    dr.forget(st.session_state, supabase, user_id, "funnel", pick)
                    st.session_state.pop("funnel_edit", None)
                    _refresh(st)
                    st.toast(t("Funnel deleted."))
                    lattice_panel.rerun_page(st)
                except Exception as exc:
                    st.error(t("That didn't work: {str_exc_160}", str_exc_160=str(exc)[:160]))



# ----------------------------------------------------------------------------------------------- the stages board

MIN_STAGES, MAX_STAGES = 2, 5      # 2 from 19 Dec 2026 (trader: Crypto flush is a 2-stage rule)


def long_only_reason(f: dict) -> str | None:
    """Why this funnel runs long only: an unchanged copy of a provided long-only funnel (Shares pullback), or None."""
    kind = ft.kind_of(f.get("stages") or [])
    why = ft.long_only(kind)
    if not why:
        return None
    made = ft.provided_funnel(kind, "long")
    same = [(s.get("set_body"), s.get("timeframe")) for s in f.get("stages") or []] == \
        [(s["set_body"], s["timeframe"]) for s in made["stages"]]
    return t(why) if same else None


def change_direction(f: dict, direction: str, library: dict) -> str | None:
    """Switch a funnel's direction: provided Sets follow, stages named after their Set take its name for the new side.
    Refused (with why) for a provided long-only funnel's unchanged copy (QA, 19 Dec 2026)."""
    direction = "short" if direction == "short" else "long"
    if direction == "short" and long_only_reason(f):
        return long_only_reason(f)
    kind = ft.kind_of(f.get("stages") or [])
    was, new = ft.provided_funnel(kind, f["direction"])["stages"], ft.provided_funnel(kind, direction)["stages"]
    if len(was) != len(new) and [(s.get("set_body"), s.get("timeframe")) for s in f["stages"]] == \
            [(s["set_body"], s["timeframe"]) for s in was]:    # an unchanged copy of a funnel whose two directions use different Sets
        key = lambda s: ((s.get("set_source") or {}).get("provided"), s.get("timeframe"))
        std = {key(s): s["label"] for s in was}
        own = {key(s): s.get("label") for s in f["stages"] if s.get("label") and s.get("label") != std.get(key(s))}
        f["stages"] = copy.deepcopy(new)
        for s_ in f["stages"]:                # a stage the member named keeps its name
            s_["label"] = own.get(key(s_), s_["label"])
    f["direction"] = direction
    follow_all(f, library)
    for s_ in f["stages"]:                    # a stage named after its Set takes the Set's name for this direction
        d_ = s_.get("set_body") or {}
        tail = f" ({s_.get('timeframe')})"
        base = s_.get("label") or ""
        base, had = (base[:-len(tail)], tail) if base.endswith(tail) else (base, "")
        if base and base in (d_.get("name"), d_.get("short_name")):
            s_["label"] = set_name(d_, direction) + had
    return None


def set_name(doc: dict, direction: str | None) -> str:
    """A Set's name for the funnel's direction: its short name on a ▼ funnel (QA, 19 Dec 2026)."""
    if direction == "short" and doc.get("short_name"):
        return doc["short_name"]
    return doc.get("name") or ""


def next_timeframe(tf: str) -> str:
    """A new stage suggests the next shorter timeframe (it can be changed; stages needn't step down)."""
    order = [x for x in ("1W", "1D", "12h", "4h", "1h") if x in fs.TIMEFRAMES] or list(fs.TIMEFRAMES)
    return order[min(order.index(tf) + 1, len(order) - 1)] if tf in order else tf


def stage_question(i: int, stages: list[dict]) -> tuple[str, str]:
    """(the stage's question in plain words, what passing it makes an asset)."""
    n = len(stages)
    if i == 0:
        q = t("Is the big picture right?")
    elif i == n - 1:
        q = t("Is there an entry now?")
    elif stages[i - 1]["timeframe"] == stages[i]["timeframe"]:
        q = t("What else must be true on this chart?")
    else:
        q = t("Does it still hold on the {tf} chart?", tf=t(fs.WORDS.get(stages[i]["timeframe"], stages[i]["timeframe"])))
    out = t("Candidate") if i == n - 1 else (t("Shortlist") if i == n - 2 else t("Watchlist"))
    return q, out


def board_choices(configs: list[dict], user_id: str) -> dict:
    """The Sets a stage can use, exactly as Prism lists them: key -> {name, meta, doc, config, version, provided}."""
    import prism_board as pb

    return pb.set_choices(configs, user_id)


def _from_choice(key: str, choices: dict) -> tuple[dict, dict] | None:
    c = choices.get(key)
    if c is None:
        return None
    if c.get("provided"):
        return copy.deepcopy(c["doc"]), {"provided": key}
    return copy.deepcopy(c["doc"]), {"config_id": c["config"], "version": c["version"]}


def follow(stage: dict, direction: str, library: dict) -> None:
    """Keep a stage's provided Set in step with the funnel (18 Nov 2026): the long or short twin for the funnel's
    direction and, for Sets with timeframe versions (EMA 20 vs EMA 50), the one for the stage's timeframe."""
    import set_cards

    from signal_groups import settings as st_
    if st_.has_settings(stage.get("set_body") or {}, "set"):
        return                                # direction is a setting of the Set (19 Dec 2026): nothing to swap
    key = provided_key(stage.get("set_source"))
    if not key or key not in library:
        return
    want = set_cards.resolve(key, direction, stage.get("timeframe"))
    for tail in ("_novol", "_eq"):          # a provided Set's market version (no volume, stocks) keeps its tail
        if want == key and key.endswith(tail):
            twin = set_cards.resolve(key[:-len(tail)], direction, stage.get("timeframe")) + tail
            want = twin if twin in library else key
    if want != key and want in library:
        stage["set_body"], stage["set_source"] = copy.deepcopy(library[want]), {"provided": want}


def follow_all(f: dict, library: dict) -> None:
    for stage in f["stages"]:
        follow(stage, f.get("direction") or "long", library)


def apply_action(f: dict, action: dict, choices: dict, library: dict, saved_sets: dict) -> str | None:
    """Apply one press on the stages board to the working copy f. Returns an error to show, or None. On Commodities
    and Forex a change that would turn the funnel into another kind than "Follow the trend" is undone, with why."""
    import market_fit

    before = copy.deepcopy(f["stages"])
    err = _apply(f, action, choices, library, saved_sets)
    if err is None and (f.get("market") or "crypto") not in markets_open(f):
        f["stages"] = before
        return market_fit.trend_only_words()
    return err


def _apply(f: dict, action: dict, choices: dict, library: dict, saved_sets: dict) -> str | None:
    import market_fit

    op, stages = action.get("op"), f["stages"]
    i = action.get("stage")
    market = f.get("market") or "crypto"
    if op == "pool":
        return set_pool(f, action)
    if op == "market":                     # the pool's market (12 Dec 2026), while the funnel is new; stages that
        m = action.get("market")           # can't work for it are marked with a fix (board_data); saving waits
        if m not in market_fit.MARKETS:
            return t("That market isn't available.")
        if m not in markets_open(f):
            return market_fit.trend_only_words()
        if m != market:                    # sizes and volume floors differ by market; your watchlist choice stays
            f["market"] = m
            for st_ in stages:             # a provided Set's market version goes back to the full one elsewhere
                base = market_fit.back_from(st_, m)
                if base and base in choices:
                    st_["set_body"], st_["set_source"] = _from_choice(base, choices)
            f["pool"] = {"watchlist_only": True} if (f.get("pool") or {}).get("watchlist_only") else {}
        return None
    if op in ("set", "move", "moveto", "remove", "tf", "label", "upgrade", "swap") and not (isinstance(i, int) and 0 <= i < len(stages)):
        return t("That stage no longer exists.")
    if op == "swap":                       # the fix offered on a stage that can't work for the market
        fix = swap_for(f, i, choices, library)
        if fix is None:
            return t("No fix is offered for this stage: pick another Set or remove the stage.")
        kind, new = fix
        if kind == "remove":
            if len(stages) <= MIN_STAGES:
                return t('A funnel needs at least {MIN_STAGES} stages.', MIN_STAGES=MIN_STAGES)
            stages.pop(i)
        else:
            stages[i] = new
        return None
    if op in ("set", "add"):
        got = _from_choice(str(action.get("set")), choices)
        if got is None:
            return t("That Set is no longer available.")
        why = market_fit.misfit(got[0], market)
        if why:                            # the board refuses the drop already; this is the safety net
            return why
        from signal_groups import settings as st_
        default, allowed = st_.charts_of(got[0])           # a Set with charts (19 Dec 2026) runs on one it offers
        if op == "set":
            old = stages[i].get("set_body") or {}
            if stages[i].get("label") in (old.get("name"), old.get("short_name"), set_name(old, f.get("direction"))):
                stages[i]["label"] = set_name(got[0], f.get("direction")) if default else stages[i]["label"]
            stages[i]["set_body"], stages[i]["set_source"] = got
            if default and stages[i].get("timeframe") not in allowed:
                stages[i]["timeframe"] = default
            follow(stages[i], f.get("direction") or "long", library)
            return None
        if len(stages) >= MAX_STAGES:
            return t('A funnel has at most {MAX_STAGES} stages: select a stage to replace its Set instead.', MAX_STAGES=MAX_STAGES)
        tf = next_timeframe(stages[-1]["timeframe"])
        if default and tf not in allowed:
            tf = stages[-1]["timeframe"] if stages[-1]["timeframe"] in allowed else default
        stages.append({"label": set_name(got[0], f.get("direction")) if default else f"Stage {len(stages) + 1}", "timeframe": tf,
                       "set_body": got[0], "set_source": got[1]})
        follow(stages[-1], f.get("direction") or "long", library)
        return None
    if op == "moveto":                     # dragged by its ⠿ handle to another place
        j = action.get("to")
        if isinstance(j, int) and 0 <= j < len(stages) and j != i:
            stages.insert(j, stages.pop(i))
        return None
    if op == "move":
        j = i + (1 if action.get("dir") == 1 else -1)
        if 0 <= j < len(stages):
            stages[i], stages[j] = stages[j], stages[i]
        return None
    if op == "remove":
        if len(stages) <= MIN_STAGES:
            return t('A funnel needs at least {MIN_STAGES} stages.', MIN_STAGES=MIN_STAGES)
        stages.pop(i)
        return None
    if op == "tf":
        if action.get("tf") not in fs.TIMEFRAMES:
            return t("That timeframe isn't available.")
        if market == "equity" and action["tf"] == "12h":
            return t("Equities: no 12-hour candles")
        from signal_groups import settings as st_
        default, allowed = st_.charts_of(stages[i].get("set_body") or {})
        if default and action["tf"] not in allowed:
            return t("This Set isn’t offered on this chart")
        old_tail = f" ({stages[i]['timeframe']})"
        if str(stages[i].get("label") or "").endswith(old_tail):          # "Trend up (1D)" follows its chart
            stages[i]["label"] = stages[i]["label"][:-len(old_tail)] + f" ({action['tf']})"
        stages[i]["timeframe"] = action["tf"]
        follow(stages[i], f.get("direction") or "long", library)
        return None
    if op == "label":
        stages[i]["label"] = str(action.get("label") or "").strip()[:60]
        return None
    if op == "upgrade":
        up = upgrade_for(stages[i], library, saved_sets)
        if up:
            stages[i]["set_body"], stages[i]["set_source"] = up[1], up[2]
        return None
    return None


POOL_SIZES = (0, 50, 100, 200, 500)
POOL_FLOORS = (0, 250_000, 1_000_000, 5_000_000, 20_000_000, 100_000_000)


def _money(v: int) -> str:
    return f"${v / 1e6:g}M" if v >= 1e6 else f"${v / 1e3:g}k"


def markets_open(f: dict) -> tuple[str, ...]:
    import market_fit

    return market_fit.markets_open(f.get("stages") or [])


def swap_for(f: dict, i: int, choices: dict, library: dict) -> tuple[str, dict | None] | None:
    """The fix for stage i when it can't work for the funnel's market: ("set", the stage with the provided Set made for
    this market), ("daily", the stage checked daily instead of every 12 hours, for stocks) or ("remove", None) when
    the daily version would only repeat an earlier stage. None when there is no fix to offer."""
    import market_fit

    market, stage = f.get("market") or "crypto", f["stages"][i]
    alt = market_fit.alternative(stage, market)
    if alt and alt in choices:
        new = dict(stage)
        new["set_body"], new["set_source"] = _from_choice(alt, choices)
        return "set", new
    if market == "equity" and stage.get("timeframe") == "12h":
        new = copy.deepcopy(stage)
        new["timeframe"] = "1D"
        follow(new, f.get("direction") or "long", library)
        if market_fit.stage_misfit(new, market):
            return None
        if len(f["stages"]) > MIN_STAGES and any(s.get("timeframe") == "1D" and s.get("set_body") == new.get("set_body")
                                                 for s in f["stages"][:i]):
            return "remove", None          # the daily version would only repeat an earlier stage
        if re.search(r"\b12[\s-]?h(ours?|r)?\b", str(new.get("label") or ""), re.I):  # "12-hour", "12h", "12 hours"
            new["label"] = t("Daily check")
        return "daily", new
    return None


def pool_data(f: dict, readonly: bool = False) -> dict:
    """The pool band at the top of the funnel: its choices, the current values, and its hover notes."""
    market = f.get("market") or "crypto"
    pool = dict(f.get("pool") or {})
    top, vol, only = int(pool.get("top") or 0), int(pool.get("min_volume") or 0), bool(pool.get("watchlist_only"))
    cf = market in ("commodity", "forex")
    whole = (t("the top 500 coins") if market == "crypto" else t("the S&P 500") if market == "equity"
             else t("the {n} commodities on MarketNavi's list", n=16) if market == "commodity"
             else t("the {n} currency pairs on MarketNavi's list", n=16))
    floors = sorted(set(POOL_FLOORS) | {vol})
    size_words = lambda n: t("All eligible") if n == 0 else t("Top {n} by market cap", n=n)
    vol_words = lambda v: t("No extra minimum") if v == 0 else _money(v)
    if only:
        summary = t("Only your watchlist's eligible assets")
    else:
        summary = size_words(top) + (f" · {t('at least {v} traded a day', v=_money(vol))}" if vol else "")
    if readonly:
        summary = t("All eligible = {whole} that pass MarketNavi's data checks.", whole=whole)
    import market_fit

    return {"top": top, "min_volume": vol, "watchlist_only": only, "summary": summary,
            "market": market, "markets": [[m, t(market_fit.MARKET_WORDS[m])] + ([] if m in markets_open(f) else
                                           [market_fit.trend_only_words()]) for m in market_fit.MARKETS],
            # Commodities and Forex: 16 assets each and no comparable volume, so the whole list or your watchlist
            "sizes": [[n, size_words(n)] for n in ((0,) if cf else POOL_SIZES)],
            "floors": [[v, vol_words(v)] for v in ((0,) if cf else floors)],
            "help": t("All eligible = {whole} that pass MarketNavi's data checks. Narrow it by size, by how much trades a day (on the coin's venue: Binance, or across exchanges for Yahoo coins; equities in New York), or to your own watchlist. Changing the pool starts every asset again from the pool.", whole=whole),
            "watch_help": t("The funnel checks only your own watchlist's eligible {coins_if_market_crypto_e}, not the market.",
                            coins_if_market_crypto_e={'crypto': 'coins', 'equity': 'equities'}.get(market, 'assets'))}


def set_pool(f: dict, action: dict) -> str | None:
    try:
        top, vol = int(action.get("top") or 0), int(action.get("min_volume") or 0)
    except (TypeError, ValueError):
        return t("That pool choice isn't available.")
    if top not in POOL_SIZES or vol < 0:
        return t("That pool choice isn't available.")
    only = bool(action.get("watchlist_only"))
    f["pool"] = {k: v for k, v in (("top", top or None), ("min_volume", vol or None), ("watchlist_only", only or None)) if v}
    return None


def board_data(f: dict, choices: dict, library: dict, saved_sets: dict, show_provided: bool, scope: str,
               plan: str = "pro", display: str = "hide", readonly: bool = False) -> dict:
    import perspectives
    import prism_board as pb

    import market_fit

    market = f.get("market") or "crypto"
    stages = []
    for i, stage in enumerate(f["stages"]):
        doc = stage.get("set_body") or {}
        up = None if readonly else upgrade_for(stage, library, saved_sets)
        question, outcome = stage_question(i, f["stages"])
        why = None if readonly else market_fit.stage_misfit(stage, market)
        swap, fix = None, None
        if why:
            fix = swap_for(f, i, choices, library)
            if fix and fix[0] == "remove":
                swap = t("Remove it: an earlier stage already checks this daily")
            elif fix:
                swap = (t('Use “{name}”', name=fix[1]["set_body"].get("name") or "") if fix[0] == "set"
                        else t("Check it daily"))
        from signal_groups import settings as st_
        default, allowed = st_.charts_of(doc)
        stages.append({"label": stage.get("label") or "", "timeframe": stage["timeframe"],
                       "charts": list(allowed) if default else None,
                       "question": question, "outcome": outcome,
                       "icon": fn.STAGE_ICONS[min(i, len(fn.STAGE_ICONS) - 1)],
                       "set_name": set_name(doc, f.get("direction")) or t("This stage's Set"), "set_line": str(doc.get("purpose") or ""), "tiles": canvas_tiles.tiles_of_doc(doc),
                       "icons": perspectives.chips(doc), "upgrade": up[0] if up else None,
                       "misfit": why, "swap": swap, "swap_kind": fix[0] if swap and fix else None})
    listed = {"sets": [], "cards": None} if readonly else pb.set_list(choices, plan or "pro", display or "hide")
    for s_ in listed["sets"]:                    # Sets this market's data can't answer: shown, but not usable here
        s_["misfit"] = market_fit.misfit((choices.get(s_.get("key")) or {}).get("doc"), market) or (
            market_fit.trend_only_words() if market in market_fit.TREND_ONLY and market_fit.leaves_trend(s_.get("key"))
            else None)
    return {"library": {"sets": listed["sets"], "cards": listed["cards"],
                        "perspectives": [{"key": k, "icon": i, "hover": h} for k, i, h in perspectives.ICONS], "family_names": canvas_tiles.family_names()},
            "show_provided": show_provided, "stages": stages, "scope": scope, "readonly": readonly,
            "pool": pool_data(f, readonly),
            "timeframes": [[tf, TF_LABELS[tf]] + ([t("Equities: no 12-hour candles")] if market == "equity" and tf == "12h" else [])
                           for tf in fs.TIMEFRAMES],
            "min_stages": MIN_STAGES, "max_stages": MAX_STAGES,
            "intro": t("Widest at the top: each stage checks only what passed the ones above it.")}


def _stages_board(st, f: dict, pick: str, configs: list[dict], user_id: str, library: dict, saved_sets: dict) -> None:
    import json

    import funnel_stages_component
    import lattice_panel

    choices = board_choices(configs, user_id)
    data = board_data(f, choices, library, saved_sets, lattice_panel.provided_shown(st), str(pick),
                      st.session_state.get("plan_effective") or "pro",
                      st.session_state.get("plan_display_effective") or "hide")
    try:
        result = funnel_stages_component.component()(key=f"funnel_stages_{pick}", data=data,
                                                     on_action_change=lambda: None)
    except Exception as exc:
        st.info(t('The stages board could not load here ({str_exc_120}).', str_exc_120=str(exc)[:120]))
        return
    raw = getattr(result, "action", None)
    if not raw or raw == st.session_state.get("funnel_stages_seen"):
        return
    st.session_state["funnel_stages_seen"] = raw
    try:
        action = json.loads(raw)
    except ValueError:
        return
    if action.get("op") == "open_set":
        c = choices.get(action.get("set"))
        if c is not None:
            st.session_state["_lattice_section_next"] = "sets"
            st.session_state["_lattice_set_start_next"] = action["set"] if c.get("provided") else f"saved:{c['config']}"
            st.session_state.pop("lattice_set_loaded", None)
            st.session_state["lattice_flash_set"] = ("ok", (
                t('Opened a copy of “{c_name}”: change it and save it as your own.', c_name=c['name']) if c.get("provided")
                else f"Opened “{c['name']}”."))
        lattice_panel.rerun(st)
        return
    problem = apply_action(f, action, choices, library, saved_sets)
    if problem:
        st.session_state["funnel_stages_flash"] = problem
    lattice_panel.rerun(st)


def status_words(f: dict) -> str:
    """The funnel's status: its weakest stage's, naming that stage (approved 18 Dec 2026). A stage whose Set isn't
    MarketNavi's unchanged provided Set has no status of ours."""
    import provided
    sets = provided.sets()
    stages = []
    for i, s_ in enumerate(f.get("stages") or []):
        key = provided_key(s_.get("set_source"))
        if not key or key not in sets or s_.get("set_body") != sets[key]:
            return t("Status: not tested by MarketNavi (stage {n} uses your own Set).", n=i + 1)
        stages.append((key, s_.get("timeframe")))
    status, i = provided.funnel_status(stages, f.get("direction") or "long", f.get("market") or "crypto")
    every = {provided.status_of(k, ch, f.get("direction") or "long", f.get("market") or "crypto") for k, ch in stages}
    if i is None or every == {status}:
        return t("Status: {status} (every stage).", status=t(status))
    name = (f["stages"][i].get("label") or set_name(f["stages"][i].get("set_body") or {}, f.get("direction")))
    return t("Status: {status}, its weakest stage ({n}: {name}).", status=t(status), n=i + 1, name=name)


def _readonly_board(st, f: dict, scope: str) -> None:
    """A provided funnel drawn like your own (pool on top, stages narrowing), with nothing to change."""
    import funnel_stages_component

    st.caption(status_words(f))
    data = board_data(f, {}, {}, {}, False, scope, readonly=True)
    try:
        funnel_stages_component.component()(key=f"funnel_ro_{scope}", data=data, on_action_change=lambda: None)
    except Exception as exc:
        st.info(t('The stages board could not load here ({str_exc_120}).', str_exc_120=str(exc)[:120]))


def own_limit(st) -> int:
    """How many funnels of your own the plan includes (plans.LIMITS)."""
    import plans

    return int(plans.LIMITS[plans.normalise(st.session_state.get("plan_effective"))]["funnels"] or 0)


def _provided_view(st, supabase, pick: str, funnels: list[dict], library: dict) -> None:
    """The provided Trend funnel, read-only (as a provided Group or Set): choose the market and direction, see what
    it does, and Make my own copy."""
    import plans

    kind = pick.split(":")[1] if pick.count(":") == 1 else "trend"
    c1, c2 = st.columns(2)
    market = ft.FUNNEL_MARKET.get(kind, "crypto")          # each provided funnel has its own market (QA, 19 Dec 2026)
    only = ft.long_only(kind)
    direction = c2.radio(t("Direction"), ["long"] if only else ["long", "short"], horizontal=True,
                         key=f"fe_prov_dir_{kind}" if only else "fe_prov_dir",
                         format_func=lambda d: t("▲ Long") if d == "long" else t("▼ Short"), help=t(only) if only else None)
    t_ = template(market, direction, kind)
    if kind in ABOUT:
        st.caption(t(ABOUT[kind]) + (" " + t(FAST_ABOUT) if kind in ft.FAST_KINDS else "")
                   + (" " + t(FAST_TESTED[kind]) if kind in FAST_TESTED else ""))
    st.markdown(t("**{market_words_market}** · {fn_direction_icons_direc} {long_if_direction_long_e} · *Provided by MarketNavi* · can't be changed or deleted", market_words_market=t(MARKET_WORDS[market]), fn_direction_icons_direc=fn.DIRECTION_ICONS[direction], long_if_direction_long_e='Long' if direction == 'long' else 'Short'))
    st.caption(t('{a_coin_if_market_crypto_} leaves a stage after two No closes in a row (the entry stage after one). Alerts on new Candidates.',
                 a_coin_if_market_crypto_='A coin' if market == 'crypto' else 'An equity'))
    _readonly_board(st, t_, f"{pick}:{market}:{direction}")
    st.caption(t(NOTE))
    mine = [f for f in funnels if f.get("market") == market and f.get("direction") == direction
            and ft.kind_of(f["stages"]) == kind and provenance(f, library) == t("Your copy of a provided funnel")]
    if mine:
        st.caption(t('You already have an unchanged copy: **{mine_0_name}**.', mine_0_name=mine[0]['name']))
    limit = own_limit(st)
    if limit == 0:
        st.caption(t("You can watch this funnel's Candidates and Flagged assets. Making your own funnel starts on Plus."))
        if plans.display_mode({"plan_display": st.session_state.get("plan_display_effective")}) == "hide":
            return
    elif len(funnels) >= limit:
        st.caption(t("Your plan includes {n} funnels of your own.", n=limit))
    if st.button(t("Make my own copy"), type="primary", icon=":material/content_copy:", key=f"fe_copy_{pick}",
                 disabled=len(funnels) >= limit or ft.FUNNEL_NOTE.get(kind, "").startswith("Held back"),
                 help=(t(ft.FUNNEL_NOTE[kind]) if ft.FUNNEL_NOTE.get(kind, "").startswith("Held back") else
                       t("Your copy runs for your account, with its own places and alerts. You can then change it, "
                         "pause it or delete it; this provided one stays as it is."))):
        _save(st, supabase, t_, None, {})


def checking_now(funnel_id, done: str, paused: bool = False) -> str:
    """Start the funnel's check on GitHub now (study_nudge.run_funnel_now) and say what happens next. A paused
    funnel isn't checked, so nothing is started."""
    import study_nudge

    if paused:
        return t("{done} It's paused, so it isn't checked until you resume it.", done=done)
    if study_nudge.run_funnel_now(str(funnel_id or "")):
        return t('{done} Checking it now: it fills in within a few minutes.', done=done)
    return t('{done} It fills in at the next hourly check.', done=done)


def _refresh(st) -> None:
    for market in ("crypto", "equity"):
        st.session_state[f"_funnels_reread_{market}"] = True


def _save(st, supabase, f: dict, pick: str | None, drafts: dict) -> None:
    import lattice_panel

    args = save_args(f)
    try:
        res = supabase.rpc("funnel_save", args).execute()
    except Exception as exc:
        text = str(exc)
        if "too_many_fast_funnels" in text:
            st.error(t("You already have 4 funnels checked every 15 minutes running: pause or delete one first."))
        elif "too_many_funnels" in text:
            st.error(t("You already have as many funnels as your plan allows: delete one first."))
        elif "p_pool" in text or ("funnel_save" in text and "function" in text.lower()):
            st.error(t("The database update for funnel pools hasn't been run yet (sql/2026-11-20_funnel_pools.sql)."))
        else:
            st.error(t('Could not save it: {text_200}', text_200=text[:200]))
        return
    new_id = getattr(res, "data", None)
    if pick in drafts:
        drafts.pop(pick, None)
    if pick:
        dr.forget(st.session_state, supabase, st.session_state.get("_draft_user"), "funnel", pick)
        st.session_state.get("_funnel_bases", {}).pop(pick, None)
        st.session_state.pop("_funnel_restored", None)
    if isinstance(new_id, str):
        st.session_state["_funnel_edit_next"] = new_id
    _refresh(st)
    st.toast(checking_now(new_id if isinstance(new_id, str) else f.get("id"), "Saved.", bool(f.get("paused"))))
    lattice_panel.rerun_page(st)
