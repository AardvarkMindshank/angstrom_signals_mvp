"""🔻 The funnel editor for the new app: the classic editor's Python side (funnel_editor.py) as data, the stages board
(funnel_stages_component.py) hosted unchanged in the browser. The browser keeps the working copy (the funnel being
changed) and sends it with each step; this module applies a press to it, checks it, says what a save will change,
and saves through the same database function (funnel_save). Nothing about a member is logged.
"""
from __future__ import annotations

import copy

import i18n


def _ctx(db, uid: str):
    import prism
    from service.lattice import _plan, _saved

    plan, display, settings = _plan(db, uid)
    configs = _saved(db)
    saved_sets = {c["id"]: c for c in configs if c.get("kind") == "set" and str(c.get("owner_id")) == str(uid)}
    return {"plan": plan, "display": display, "show_provided": settings.get("show_provided", True) is not False,
            "configs": configs, "saved_sets": saved_sets, "library": prism.demo_sets()}


def _limit(plan: str) -> int:
    import plans

    return int(plans.LIMITS[plans.normalise(plan)]["funnels"] or 0)


def listing(db, uid: str, lang: str) -> dict:
    """The Funnel pull-down: your own funnels, then the provided ones."""
    import funnel_editor as fe
    import funnel_templates as ft
    import funnel_view as fv
    from service.lattice import _plan

    with i18n.using(lang):
        funnels = fv.load_funnels(db, uid)
        plan, display, _ = _plan(db, uid)
        own = [{"key": f["id"], "name": f["name"], "market": f.get("market") or "crypto", "paused": bool(f.get("paused"))} for f in funnels]
        provided = [{"key": f"new:{k}", "name": ft.FUNNEL_NAMES[k], "kind": k} for k in fe.KINDS]
        return {"own": own, "provided": provided, "limit": _limit(plan), "display": display}


def open_funnel(db, uid: str, key: str, lang: str) -> dict:
    """Your saved funnel as the working copy (and the saved one, to compare against)."""
    import funnel_view as fv

    with i18n.using(lang):
        saved = next((f for f in fv.load_funnels(db, uid) if f["id"] == key), None)
        if not saved:
            return {"status": "error", "message": i18n.t("That funnel no longer exists.")}
        base = copy.deepcopy(saved)
        base.setdefault("pool", {})
        return {"status": "ok", "funnel": base, "saved": saved}


def screen(db, uid: str, f: dict, saved: dict | None, scope: str, lang: str) -> dict:
    """Everything the editor shows for the working copy: its stages board, where it came from, the checks, and what
    saving would change."""
    import funnel_editor as fe
    import funnel_spec as fs
    import funnel_templates as ft

    with i18n.using(lang):
        c = _ctx(db, uid)
        choices = fe.board_choices(c["configs"], uid)
        board = fe.board_data(f, choices, c["library"], c["saved_sets"], c["show_provided"], scope, c["plan"], c["display"])
        with i18n.using("en"):
            badge_en = fe.provenance(f, c["library"])
        badge = fe.provenance(f, c["library"])
        blocks, warns = fs.validate(f)
        what, reset = fe.changes(saved, f)
        market = f.get("market") or "crypto"
        return {"board": board, "badge": i18n.t(badge), "reviewed": badge_en.startswith("Your copy"),
                "earlier": badge_en.startswith("Your copy of an earlier version"),
                "blocks": blocks, "warnings": warns, "changes": [i18n.t(w) for w in what], "reset": reset,
                "unchanged": bool(saved) and not what, "market": market,
                "leave_words": i18n.t('{a_coin_if_market_crypto_} leaves a stage', a_coin_if_market_crypto_=_one(market)),
                "kind": ft.kind_of(f["stages"]), "status": fe.status_words(f), "long_only": fe.long_only_reason(f)}


def apply(db, uid: str, f: dict, act: dict, lang: str) -> dict:
    """One change to the working copy: a press on the stages board, the direction, or ⬆ the latest provided stages."""
    import funnel_editor as fe
    import funnel_templates as ft

    with i18n.using(lang):
        c = _ctx(db, uid)
        f = copy.deepcopy(f)
        op = act.get("op")
        if op == "open_set":
            choices = fe.board_choices(c["configs"], uid)
            got = choices.get(act.get("set"))
            if got is None:
                return {"funnel": f, "problem": i18n.t("That Set is no longer available.")}
            return {"funnel": f, "goto": "#canvas/sets/" + (act["set"] if got.get("provided") else f"saved:{got['config']}")}
        if op == "direction":
            return {"funnel": f, "problem": fe.change_direction(f, act.get("direction"), c["library"])}
        if op == "latest":
            latest = fe.template(f.get("market") or "crypto", f["direction"], ft.kind_of(f["stages"]))
            f["stages"] = copy.deepcopy(latest["stages"])
            return {"funnel": f, "problem": None}
        choices = fe.board_choices(c["configs"], uid)
        problem = fe.apply_action(f, act, choices, c["library"], c["saved_sets"])
        return {"funnel": f, "problem": problem}


def _one(market: str) -> str:
    return {"crypto": "A coin", "equity": "An equity"}.get(market, "An asset")


def provided(db, uid: str, kind: str, market: str, direction: str, lang: str) -> dict:
    """A provided funnel, read-only, with whether you already have an unchanged copy and may make one."""
    import funnel_editor as fe
    import funnel_templates as ft
    import funnel_view as fv
    from service.lattice import _plan

    with i18n.using(lang):
        kind = kind if kind in fe.KINDS else "trend"
        market = market if market in ("equity", "commodity", "forex") else "crypto"
        import market_fit

        if market in market_fit.TREND_ONLY and kind != "trend":     # phase 1: the trend funnel only (9 Dec 2026)
            market = "crypto"
        direction = "short" if direction == "short" and not ft.long_only(kind) else "long"
        f = fe.template(market, direction, kind)
        market = f["market"]                          # the flush funnel is crypto only
        board = fe.board_data(f, {}, {}, {}, False, f"new:{kind}:{market}:{direction}", readonly=True)
        funnels = fv.load_funnels(db, uid)
        import prism

        library = prism.demo_sets()
        mine = [x["name"] for x in funnels if x.get("market") == market and x.get("direction") == direction
                and ft.kind_of(x["stages"]) == kind and fe.provenance(x, library) == i18n.t("Your copy of a provided funnel")]
        plan, display, _ = _plan(db, uid)
        return {"funnel": f, "board": board, "about": (i18n.t(fe.ABOUT[kind]) + (" " + i18n.t(fe.FAST_ABOUT) if kind in ft.FAST_KINDS else "")
                          + (" " + i18n.t(fe.FAST_TESTED[kind]) if kind in fe.FAST_TESTED else "")) if kind in fe.ABOUT else "",
                "market": market, "direction": direction,
                "long_only": i18n.t(ft.long_only(kind)) if ft.long_only(kind) else None,
                "status": fe.status_words(f),
                "held": i18n.t(ft.FUNNEL_NOTE.get(kind, "")) if ft.FUNNEL_NOTE.get(kind, "").startswith("Held back") else None,
                "copy": mine[0] if mine else None, "limit": _limit(plan), "count": len(funnels), "display": display,
                "leave": i18n.t('{a_coin_if_market_crypto_} leaves a stage after two No closes in a row (the entry stage after one). Alerts on new Candidates.',
                                a_coin_if_market_crypto_=_one(market))}


def _stored_already(db, uid: str, f: dict) -> bool:
    import funnel_editor as fe
    import funnel_view as fv

    now = next((x for x in fv.load_funnels(db, uid) if x["id"] == f["id"]), None)
    return bool(now) and fe.save_args(now) == fe.save_args(f)


def save(db, uid: str, f: dict, lang: str) -> dict:
    """Save and activate (or create): funnel_save, then start its first check."""
    import funnel_editor as fe
    import funnel_spec as fs

    with i18n.using(lang):
        blocks, _ = fs.validate(f)
        if blocks:
            return {"status": "error", "message": blocks[0]}
        try:
            # a funnel opened before someone (or another device) saved it is refused, never saved over (1 Jan 2027)
            opened = f.get("updated_at") if f.get("id") else None
            res = db.rpc("funnel_save_opened" if opened else "funnel_save", {**fe.save_args(f), **({"p_opened": opened} if opened else {})}).execute()
        except Exception as exc:
            text = str(exc)
            if "changed_elsewhere" in text and _stored_already(db, uid, f):      # our own save, whose answer was lost on the way
                return {"status": "ok", "id": f["id"], "message": i18n.t("Saved.")}
            if "changed_elsewhere" in text:
                return {"status": "changed", "message": i18n.t("This funnel was changed on another device after you opened it. Your version isn't saved yet: open the newer one, or save yours as a copy.")}
            if "too_many_fast_funnels" in text:
                return {"status": "error", "message": i18n.t("You already have 4 funnels checked every 15 minutes running: pause or delete one first.")}
            if "too_many_funnels" in text:
                return {"status": "error", "message": i18n.t("You already have as many funnels as your plan allows: delete one first.")}
            return {"status": "error", "message": i18n.t('Could not save it: {text_200}', text_200=text[:200])}
        new_id = getattr(res, "data", None)
        fid = new_id if isinstance(new_id, str) else f.get("id")
        if f.get("id"):                    # a saved funnel's market is kept only after the database update of 12 Dec 2026
            try:
                rows = db.table("funnels").select("market").eq("id", f["id"]).limit(1).execute().data or []
            except Exception:
                rows = []
            if rows and (rows[0].get("market") or "crypto") != (f.get("market") or "crypto"):
                return {"status": "error", "message": i18n.t(
                    "Saved, but the market didn't change: the database update for funnel markets hasn't been run yet (sql/2027-01-27_funnel_save_market.sql).")}
        try:
            message = fe.checking_now(fid, i18n.t("Saved."), bool(f.get("paused")))
        except Exception:
            message = i18n.t("Saved.")
        return {"status": "ok", "id": fid, "message": message}


def delete(db, uid: str, fid: str, lang: str) -> dict:
    with i18n.using(lang):
        try:
            db.rpc("funnel_delete", {"p_id": fid}).execute()
            return {"status": "ok", "message": i18n.t("Funnel deleted.")}
        except Exception as exc:
            return {"status": "error", "message": i18n.t("That didn't work: {str_exc_160}", str_exc_160=str(exc)[:160])}
