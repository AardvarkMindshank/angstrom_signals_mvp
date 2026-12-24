"""🧩 Lattice for the new app: the Signal Group and Signal Set editors' Python side (lattice_view.py, lattice_set_view.py,
lattice_editor.py, lattice_sets.py), without Streamlit. The browser runs the classic editor components unchanged
(web/src/generated/); each edit comes here to be cleaned, checked and described, exactly as in the classic app, and
saving goes through the same database functions (analysis_create_config, analysis_save_version).
"""
from __future__ import annotations

import i18n

START_NEW = "new"


def _plan(db, uid: str) -> tuple[str, str]:
    import plans

    try:
        rows = db.table("user_plans").select("plan").eq("user_id", uid).limit(1).execute().data or []
        plan = plans.normalise(rows[0].get("plan") if rows else None)
    except Exception:
        plan = plans.normalise(None)
    try:
        rows = db.table("user_preferences").select("settings").eq("user_id", uid).limit(1).execute().data or []
        settings = (rows[0] or {}).get("settings") or {} if rows else {}
    except Exception:
        settings = {}
    return plan, ("grey" if settings.get("plan_display") == "grey" else "hide"), settings


def _saved(db) -> list[dict]:
    import signal_groups_inspector as gi

    saved, _ = gi.saved_configs(db)
    return saved or []


def _source(c: dict | None) -> dict | None:
    if not c:
        return None
    return {"id": c["id"], "name": c["name"], "owner_id": c.get("owner_id"), "current_version": c.get("current_version"),
            "version": (c.get("versions") or [{}])[-1].get("version")}


# ------------------------------------------------------------------------------------------------------------- Groups

def group_static(db, uid: str, lang: str) -> dict:
    import lattice_editor as le
    import signal_families

    plan, display, _ = _plan(db, uid)
    with i18n.using(lang):
        cat = le.catalogue()
        return {"catalogue": cat, "families": signal_families.build(cat, plan, display),
                "role_hints": {k: i18n.t(v) for k, v in le.ROLE_HINT.items()}, "suggested_labels": le.SUGGESTED_LABELS}


def group_sources(db, uid: str, lang: str) -> dict:
    """"Start from": a new Group, the provided Groups (opened as your copy), and your own Groups. `items` carries
    what the Open menu shows for each (18 Dec 2026): its section, plain name, question and where it works."""
    import lattice_view as lv
    import market_fit

    _, _, settings = _plan(db, uid)
    with i18n.using(lang):
        labels, docs = lv._sources(_saved(db), uid, None, settings.get("show_provided", True) is not False)
        labels[START_NEW] = i18n.t("➕ New Group")
        items = []
        for k in labels:
            if k == START_NEW:
                items.append({"key": k, "section": "new", "name": i18n.t("New Group")})
                continue
            doc, cfg = docs[k]
            yours = cfg is not None
            items.append({"key": k, "section": "yours" if yours else "provided",
                          "name": cfg["name"] if yours else doc.get("name", ""),
                          "question": (i18n.t("Version {v}", v=cfg["versions"][-1]["version"]) if yours
                                       else i18n.t(doc.get("question") or "")),
                          "fit": [i18n.t(w) if w else None for w in market_fit.group_fit(doc)]})
        return {"sources": [[k, v] for k, v in labels.items()], "items": items}


def group_open(db, uid: str, start: str, lang: str) -> dict:
    import lattice_editor as le
    import lattice_view as lv

    with i18n.using(lang):
        if start == START_NEW:
            return {"model": le.empty_model(), "source": None}
        _labels, docs = lv._sources(_saved(db), uid, start, True)
        if start not in docs:
            return {"model": le.empty_model(), "source": None, "warning": i18n.t("That Group can't be opened any more.")}
        doc, cfg = docs[start]
        model, why = le.from_document(doc)
        if model is None:
            return {"model": le.empty_model(), "source": None,
                    "warning": i18n.t("{why} Starting a new Group instead; the raw inspector (Groups & Sets tab) can still open it.", why=why)}
        model["name"] = f"{model['name']} (my copy)" if cfg is None else cfg["name"]
        out = {"model": model, "source": _source(cfg)}
        if cfg is None and start.startswith("starter:"):      # one of MarketNavi's: About this Group (18 Dec 2026)
            import group_library
            a = group_library.about(doc)
            out["about"] = {**a, "question": i18n.t(a["question"]), "why": i18n.t(a["why"]),
                            "note": i18n.t(a["note"]) if a["note"] else "", "style": i18n.t(a["style"]) if a["style"] else "",
                            "rules": [i18n.t(r) for r in a["rules"]], "feeds": [[i18n.t(n), k] for n, k in a["feeds"]],
                            "fit": [i18n.t(w) if w else None for w in a["fit"]]}
        return out


def group_screen(model_raw, lang: str) -> dict:
    import lattice_editor as le

    with i18n.using(lang):
        model = le.clean_model(model_raw)
        return le.state_for_screen(model)


def _name_taken(saved, uid, kind, name) -> bool:
    import lattice_view as lv

    return lv.name_taken(saved, uid, kind, name)


def save(db, uid: str, kind: str, doc: dict, source_id: str | None, expected: int | None, lang: str) -> dict:
    """A new Group or Set (version 1), or the next version of one you have open."""
    import lattice_view as lv
    import signal_groups_inspector as gi

    with i18n.using(lang):
        saved = _saved(db)
        word = "Group" if kind == "group" else "Set"
        try:
            if not source_id:
                if _name_taken(saved, uid, kind, doc.get("name")):
                    src = next((c for c in saved if c.get("owner_id") == uid and c.get("kind") == kind
                                and " ".join(str(c.get("name") or "").split()).casefold() == " ".join(str(doc.get("name") or "").split()).casefold()), None)
                    return {"ok": False, "message": lv.taken_message(word, doc.get("name") or "", _source(src) and {**_source(src), "current_version": src.get("current_version")})}
                new_id = db.rpc("analysis_create_config", {"kind": kind, "body": doc}).execute().data
                return {"ok": True, "id": new_id, "version": 1,
                        "message": i18n.t("Saved as a new Group (version 1). It is private until you publish it.") if kind == "group"
                        else i18n.t("Saved as a new Set (version 1). It is private until you publish it.")}
            v = db.rpc("analysis_save_version", {"cfg": source_id, "expected_version": expected, "body": doc}).execute().data
            return {"ok": True, "id": source_id, "version": v, "message": i18n.t("Saved version {v}.", v=v)}
        except Exception as exc:
            return {"ok": False, "message": i18n.t("Refused: {gi_rpc_error_exc}", gi_rpc_error_exc=gi._rpc_error(exc))}


def group_save(db, uid: str, model_raw, source_id, expected, lang: str) -> dict:
    import lattice_editor as le

    with i18n.using(lang):
        model = le.clean_model(model_raw)
        screen = le.state_for_screen(model)
        if not screen["can_save"]:
            return {"ok": False, "message": i18n.t("⛔ Can't save: {b}", b="; ".join(screen["checks"]["blocks"]))}
    return save(db, uid, "group", le.to_document(model), source_id, expected, lang)


def group_try(db, model_raw, kind: str, aid: str, lang: str, chart: str | None = None) -> dict:
    """Try a Group on one asset, live. A Group with a chart setting reads the chosen chart (its default when none or
    one it doesn't offer); a Group whose labels follow the direction (WaveTrend) is read both ways (19 Dec 2026)."""
    import lattice_editor as le
    import signal_groups as sg
    import signal_library as sl
    from signal_library import loaders

    with i18n.using(lang):
        model = le.clean_model(model_raw)
        ctx = sl.DataContext(kind, aid, sentiment_loader=loaders.sentiment_loader(db), options_loader=loaders.options_loader(db),
                             derivatives_loader=loaders.derivatives_loader(db), news_loader=loaders.news_loader(db))
        doc = le.to_document(model)
        _default, allowed = sg.settings.charts_of(doc)
        chart = chart if chart in allowed else None
        if doc.get("follows_direction"):
            sides = {}
            for d in sg.settings.DIRECTIONS:
                r = sg.evaluate_group(sg.settings.plain_for(doc, "group", ctx, chart, d), ctx)
                sides[d] = (r.get("outcome") or {}).get("label")
        result = sg.evaluate_group(sg.settings.plain_for(doc, "group", ctx, chart), ctx)
        score = (result.get("score") or {}).get("value")
        outcome = result.get("outcome") or {}
        out = {"score": None if score is None else round(score * 100), "label": outcome.get("label"),
               "qualified": bool(outcome.get("qualified")), "status": result.get("status")}
        if doc.get("follows_direction"):
            out["sides"] = sides                        # ▲ and ▼ counts side by side (approved plan)
        if allowed:
            out["chart"] = chart or _default
        return out


def delete_check(db, uid: str, kind: str, cfg_id: str, lang: str) -> dict:
    """Whether a Group or Set can be deleted: refused while a Set (or a Prism scan) is built on it."""
    import lattice_delete as ld

    with i18n.using(lang):
        if kind == "group":
            users = ld.sets_using(cfg_id, _saved(db), uid)
        else:
            try:
                scans = db.table("prism_scans").select("name, set_source").execute().data or []
            except Exception:
                scans = []
            users = ld.scans_using(cfg_id, scans)
        return {"ok": not users, "message": ld.blocked_message(kind, users) if users else ""}


# --------------------------------------------------------------------------------------------------------------- Sets

def _set_context(db, uid: str):
    import lattice_sets as ls

    saved = _saved(db)
    return saved, ls.group_choices(saved, uid)


def set_sources(db, uid: str, lang: str) -> dict:
    """"Open": a new Set, MarketNavi's Sets by their job in a funnel (19 Dec 2026, settings model), and your own.
    `items` carries what the Open menu shows: section, name, question, markets and test status."""
    import lattice_set_view as lsv
    import market_fit
    import provided
    from signal_groups import settings as st

    _, _, settings = _plan(db, uid)
    with i18n.using(lang):
        saved, choices = _set_context(db, uid)
        starts = [[START_NEW, i18n.t("➕ New Set")]]
        items = [{"key": START_NEW, "section": "new", "name": i18n.t("New Set")}]
        if settings.get("show_provided", True) is not False:
            got = lsv._provided_starts(choices)
            starts += [[k, label] for k, (label, _) in got.items()]
            sets = provided.sets()
            for k in got:
                doc = sets.get(k) or {}
                _d, charts = st.charts_of(doc)
                way = (i18n.t("▲ Long or ▼ Short") if st.direction_mode(doc) in ("mirror", "explicit")
                       else i18n.t("No direction: a filter"))
                items.append({"key": k, "section": f"job:{doc.get('job', 'trend')}", "name": i18n.t(doc.get("name", "")),
                              "question": i18n.t(doc.get("question") or ""),
                              "fit": [i18n.t(w) if w else None for w in market_fit.set_fit(doc)],
                              "status": i18n.t(set_status(k)), "how": f"{way} · {' '.join(charts)}"})
        for c in saved:
            if c.get("kind") == "set" and c.get("owner_id") == uid and c.get("versions"):
                starts.append([f"saved:{c['id']}", f"🗂️ {c['name']} (yours, v{c['versions'][-1]['version']})"])
                items.append({"key": f"saved:{c['id']}", "section": "yours", "name": c["name"],
                              "question": i18n.t("Version {v}", v=c["versions"][-1]["version"])})
        return {"sources": starts, "items": items,
                "sections": [["new", i18n.t("New")]]
                + [[f"job:{j}", i18n.t("MarketNavi's Sets · {job}", job=i18n.t(w))] for j, w in provided.JOBS.items()]
                + [["yours", i18n.t("Your Sets")]]}


def set_status(key: str) -> str:
    """One line for a provided Set's test status: its combinations' statuses, counted (19 Dec 2026)."""
    import provided
    counts: dict = {}
    for _what, status in (provided.CARDS.get(key) or {}).get("combos", []):
        word = status.split(" ·")[0]
        counts[word] = counts.get(word, 0) + 1
    return " · ".join(f"{w} {n}" if len(counts) > 1 else w for w, n in counts.items()) or "Untested"


def set_about(key: str) -> dict:
    """About this Set (19 Dec 2026, approved page): its question, markets, what it's made from, when it says Yes
    for long and for short, its charts, what it claims and each combination's status."""
    import lattice_sets as ls
    import market_fit
    import provided
    from signal_groups import settings as st
    import group_library

    doc = provided.sets()[key]
    card = provided.CARDS.get(key) or {}
    mode = st.direction_mode(doc)
    _d, charts = st.charts_of(doc)

    def words(rule):
        try:
            return ls.decision_words(rule, doc)
        except Exception:
            return ""
    long_rule = (doc.get("decision") or {}).get("rule")
    short = None
    if mode in ("mirror", "explicit"):
        try:
            short = words(st.settle_set(doc, None, "short", "crypto" if market_fit.set_fit(doc)[0] is None else "equity")
                          ["decision"]["rule"])
        except st.SettleError as e:
            short = e.words()
    return {"question": i18n.t(doc.get("question") or ""), "fit": [i18n.t(w) if w else None for w in market_fit.set_fit(doc)],
            "job": i18n.t(provided.JOBS.get(doc.get("job"), "")), "style": i18n.t(card.get("style", "")),
            # [name, key or None]: a provided Group opens in Canvas; a lone signal has no page (20 Dec 2026)
            "made_from": [[i18n.t(g["snapshot"].get("name") or ""), group_library.group_key(g["snapshot"])] for g in doc.get("groups") or []]
                         + [[i18n.t(i.get("label") or i["ref"]["id"]), None] for i in doc.get("standalone") or []], "long": words(long_rule), "short": short,
            "short_name": doc.get("short_name"), "filter": mode == "none", "charts": charts,
            "claim": i18n.t(card.get("claim", "")),
            # what the single confirmation run showed, and what it doesn't show (24 Dec 2026)
            "result": i18n.t(card.get("result", "")),
            "rule": i18n.t(provided.CARD_RULE) if card else "",
            "combos": [[i18n.t(a), i18n.t(b), _status_class(b)] for a, b in card.get("combos", [])]}


def _status_class(status: str) -> str:
    """The mark a combination's status carries: red for no edge, green for holds up (approved 18 Dec 2026)."""
    return "bad" if status.startswith("Tested, no edge") else "ok" if status.startswith("Tested, holds up") else ""


def set_open(db, uid: str, start: str, lang: str) -> dict:
    import lattice_set_view as lsv
    import lattice_sets as ls

    with i18n.using(lang):
        saved, choices = _set_context(db, uid)
        if start == START_NEW:
            return {"model": ls.empty_model(), "source": None}
        provided = lsv._provided_starts(choices)
        if start in provided:
            model = provided[start][1]
            model["name"] = f"{model.get('name') or 'Set'} (my copy)"
            out = {"model": model, "source": None}
            if start.startswith("pv:"):              # one of MarketNavi's: About this Set (19 Dec 2026)
                out["about"] = set_about(start)
            return out
        cfg = next((c for c in saved if f"saved:{c['id']}" == start and c.get("owner_id") == uid and c.get("versions")), None)
        if not cfg:
            return {"model": ls.empty_model(), "source": None, "warning": i18n.t("That Set can't be opened any more.")}
        model, why = ls.from_document(cfg["versions"][-1]["body"], choices)
        if model is None:
            return {"model": ls.empty_model(), "source": None, "warning": i18n.t("{why} Starting a new Set instead.", why=why)}
        model["name"] = cfg["name"]
        return {"model": model, "source": _source(cfg)}


def set_screen(db, uid: str, model_raw, lang: str) -> dict:
    import lattice_sets as ls

    with i18n.using(lang):
        _, choices = _set_context(db, uid)
        model = ls.clean_model(model_raw or ls.empty_model(), choices)
        out = ls.state_for_screen(model, choices)
        out["map_up"] = set_map_up(model, choices)
        return out


def set_map_up(model: dict, choices: dict) -> list:
    """What a Set is built from, for Canvas's map strip: provided Groups and signals by map id, your own Groups by
    name ({"name": ...})."""
    up = []
    for g in model.get("groups") or []:
        c = choices.get(g.get("source")) or {}
        alias = str((c.get("provenance") or {}).get("source_config") or "")
        if c.get("owner") == "starter":
            up.append("g:" + alias.split(":", 1)[-1])
        elif c:
            up.append({"name": c.get("name") or ""})
    return up + ["s:" + m["id"] for m in model.get("standalone") or [] if m.get("id")]


def set_save(db, uid: str, model_raw, source_id, expected, lang: str) -> dict:
    import lattice_sets as ls

    with i18n.using(lang):
        _, choices = _set_context(db, uid)
        model = ls.clean_model(model_raw or ls.empty_model(), choices)
        screen = ls.state_for_screen(model, choices)
        if not screen["can_save"]:
            return {"ok": False, "message": i18n.t("⛔ Can't save: {b}", b="; ".join(screen["checks"]["blocks"]))}
        doc = ls.to_document(model, choices)
    out = save(db, uid, "set", doc, source_id, expected, lang)
    if out.get("ok") and not source_id:
        with i18n.using(lang):
            out["message"] = i18n.t("Saved as a new Set (version 1).") + (i18n.t(" It now appears in 📡 Radar.") if screen.get("scannable") else "")
    return out


def set_search(raw: str) -> dict | None:
    import lattice_set_view as lsv

    return lsv.fixed_asset_matches(raw)


def study(db, uid: str, cfg_id: str, ask: bool, lang: str) -> dict:
    """🔬 What followed for one of your saved Sets: the finished study, where its study is, or (ask) queue it."""
    import perspectives
    import what_followed as wf

    with i18n.using(lang):
        cfg = next((c for c in _saved(db) if c["id"] == cfg_id and c.get("owner_id") == uid and c.get("versions")), None)
        if not cfg:
            return {"state": "none"}
        version = cfg["versions"][-1]
        doc = version["body"]
        try:
            perspectives.load_studies(db, force=ask)
        except Exception:
            pass
        card = perspectives.followed_card(doc)
        if card:
            icon, _ = perspectives.evidence(doc)
            return {"state": "done", "icon": icon, "card": card}
        ok, why = wf.studyable(doc)
        if not ok:
            return {"state": "no", "why": why}
        h = wf.logic_hash(doc)
        if ask:
            try:
                got = db.rpc("request_set_study", {"set_hash": h, "body": doc, "name": cfg.get("name") or ""}).execute().data
                if got == "queued":
                    try:
                        import study_nudge

                        study_nudge.nudge()
                    except Exception:
                        pass
                return {"state": got or "queued", "version": version["version"]}
            except Exception as exc:
                import signal_groups_inspector as gi

                msg = gi._rpc_error(exc)
                return {"state": "error", "why": i18n.t("You already have 5 studies waiting; try again when one finishes.")
                        if "too_many_waiting" in msg else i18n.t("Could not queue the study: {msg}", msg=msg)}
        try:
            row = (db.table("set_studies").select("status, error, requested_at").eq("set_hash", h).limit(1).execute().data or [None])[0]
        except Exception:
            row = None
        return {"state": (row or {}).get("status") or "none", "error": (row or {}).get("error"), "version": version["version"]}
