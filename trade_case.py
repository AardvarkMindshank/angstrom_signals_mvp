"""
🧭 The case for a trade: six questions, each answered by the app's own provided Groups, and one score (agreed 29 Dec 2026).

There are no trading rules here. Which signals are read, what counts for a rising or a falling price and how many must agree
are the Groups' (provided.case_groups), run by the Groups engine like any other. This module picks the Groups that fit the
asset, turns their labels to face the trade (a short reads Up as against it) and works out the score of
docs/design/whole_trade.md F: per question (signals for − against) ÷ signals asked, averaged over the questions.

The score says how far the signals agree. It is never a chance of winning, and on its own it never closes, sizes or moves
anything. An unknown signal counts nothing for or against and is always shown as unknown.
"""
from __future__ import annotations

from signal_groups import rules

F, A, M, U = "F", "A", "M", "U"                # For, Against, Mixed (neither way), Unknown
VERSION = 2
ORDER = ("trend", "stage", "money", "crowd", "reason", "context")
# Stage's label → answer, for "breakout" (a new idea), "open" (one already held), "trend" and "dip"
STAGE = {"starting": (F, F, F, F), "under_way": (F, F, F, F), "pausing": (M, M, M, M), "stretched": (A, M, M, M), "failing": (A, A, A, M)}
TRADES = ("breakout", "open", "trend", "dip")
BANDS = ((50, "Strong case"), (20, "Fair case"), (-19, "Split"), (-49, "Weak case"), (-101, "Case against"))
SHAPE_NAMES = {"inverse_head_shoulders": "Inverse head and shoulders", "double_bottom": "Double bottom",
               "head_shoulders": "Head and shoulders", "double_top": "Double top"}
THE_MARKET = {"SPY", "VOO", "IVV", "VUSA.L", "CSPX.L"}
OIL = {"CL=F", "BZ=F", "RB=F", "HO=F", "NG=F"}


def asked(kind: str, trade: str, aid: str = "", fund: bool = False) -> tuple:
    """Which questions fit this asset and trade. A broad fund has no crowd, and no reason of its own."""
    if trade == "dip":
        return ("trend", "stage", "reason")
    out = {"crypto": ORDER if aid != "bitcoin" else ORDER[:-1], "equity": ("trend", "stage", "money", "reason", "context"),
           "commodity": ORDER[:-1], "forex": ("trend", "stage", "crowd", "reason")}[kind]
    # A fund that is the market itself isn't judged against it, as Bitcoin isn't (head-trader, 30 Dec 2026)
    return tuple(q for q in out if not (fund and q in ("crowd", "reason")) and not (q == "context" and aid.upper() in THE_MARKET))


def groups_for(q: str, side: str, kind: str, aid: str = "", weekly: bool = False) -> dict[str, tuple[str, str | None]]:
    """The provided Groups that answer a question for this asset: {part: (alias, chart or None when it has only one)}."""
    w = "1W" if weekly else "1D"
    if q == "trend":
        return {"trend": (f"case:trend_{w}", None)}
    if q == "stage":
        return {"stage": (f"case:stage_{side}", w), "shape": (f"case:shape_{w}", None)}
    if q == "money":
        return {"money": ("case:money", w)}
    if q == "crowd":
        return {"crowd": ("case:crowd_coins" if kind == "crypto" else "case:crowd_futures", None)}
    if q == "context":
        return {"market": ("case:market", w), "tide": ("case:tide", None)}
    facts = f"case:facts_{side}" if kind == "equity" else "case:facts_forex" if kind == "forex" else "case:facts_oil" if aid in OIL else None
    return {"news": ("case:news", None), **({"facts": (facts, None)} if facts else {})}


# ---- reading a Group: its label, and what each of its signals says by the Group's own lines
def _lines(rule: dict) -> list[dict]:
    return rule.get("of") or rule.get("any") or [rule]


def _member(rule) -> str:
    if "member" in rule:
        return rule["member"]
    return next(m for v in rule.values() if isinstance(v, (dict, list)) for x in (v if isinstance(v, list) else [v]) if isinstance(x, dict) and (m := _member(x)))


def read(doc: dict, ctx, pool: dict) -> dict:
    """{"label": outcome id, "votes": {member: +1, -1, 0 or None (unknown)}, ...} from the Groups engine."""
    import signal_groups as sg

    got = sg.evaluate_group(doc, ctx, results=pool, validated=True)
    items = {r["key"]: r for r in got["members"]}
    facts = {k: {"available": r["signal"].get("status") == "ok", "value": pool[r["instance"]].value if r["instance"] in pool else None,
                 "instance": r["instance"], "roots": set(r["lineage"]), "skipped": r.get("skipped_reason")} for k, r in items.items()}
    rctx = rules.Context(facts, None, set(), {}, lambda *_a: None)
    when = {r["id"]: r["when"] for r in doc["outcomes"]["rules"]}
    true = lambda key: {_member(x) for x in _lines(when[key]) if rules.evaluate(x, rctx)[0] is True} if key in when else set()     # noqa: E731
    up, down, known = true("up") | true("under_way"), true("down") | true("failing"), true("mixed") | true("pausing")
    voters = [m["key"] for m in doc["members"] if any(_member(x) == m["key"] for k in ("up", "down", "under_way", "failing") if k in when for x in _lines(when[k])) and not items[m["key"]].get("skipped_reason")]
    votes = {k: 0 if k in up and k in down else 1 if k in up else -1 if k in down else 0 if k in known else None for k in voters}
    return {"label": (got.get("outcome") or {}).get("id"), "votes": votes, "doc": doc,
            "names": {m["key"]: m["label"] for m in doc["members"]}, "status": {k: (r["signal"].get("status"), (r["signal"].get("notes") or [""])[0]) for k, r in items.items()},
            "values": {k: v["value"] if v["available"] else None for k, v in facts.items()}}


def _answer(label: str | None, side: str) -> str:
    return {"up": F if side == "long" else A, "down": A if side == "long" else F, "both": M, "mixed": M}.get(label, U)


def _shape(got: dict, side: str) -> dict | None:
    if got["label"] not in ("up", "down"):
        return None
    v = got["values"]["shape"]
    names = [_field(x) for x in _lines(next(r["when"] for r in got["doc"]["outcomes"]["rules"] if r["id"] == got["label"]))]
    seen = [n for n in names if v.get(f"{n}_stage") == "confirmed" and v.get(f"{n}_ago") is not None]
    s = min(seen, key=lambda n: v[f"{n}_ago"])
    return {"shape": s, "name": SHAPE_NAMES[s], "with": (got["label"] == "up") == (side == "long"), "ago": int(v[f"{s}_ago"])}


def _field(line: dict) -> str:
    return line["sure"]["all"][0]["field"].removesuffix("_stage")


_STEP = {True: {M: F, A: A, F: F, U: U}, False: {F: M, M: A, A: A, U: U}}


def judge(parts: dict, side: str, kind: str, trade: str, aid: str = "", fund: bool = False, weekly: bool = False) -> dict:
    """The whole case from the Groups' readings. parts: {(question, part): read(...)}. Pure."""
    face = 1 if side == "long" else -1
    out, scores = {}, []
    ask = asked(kind, trade, aid, fund)
    for q in ask:
        mine = {p: parts[(q, p)] for p in groups_for(q, side, kind, aid, weekly)}
        rows, each = [], {}
        for p, g in mine.items():
            if p == "shape":
                continue
            facing = 1 if p == "stage" else face                             # Stage's Group already faces the side it reads
            votes = g["votes"]
            for k, v in votes.items():
                status, note = g["status"][k]
                row = {"name": g["names"][k], "vote": U if v is None else M if v == 0 else F if v * facing > 0 else A}
                if v is None:
                    row |= {"why": "Nothing recent to go on", "status": "silent"} if status == "ok" else {"why": str(note)[:140], "status": status or "not_read"}
                rows.append(row)
            each[p] = (_answer(g["label"], side), sum((v or 0) for v in votes.values()) * facing / max(2, len(votes)) if votes else 0.0)
        row = {"votes": rows}
        if q == "stage":
            g = mine["stage"]
            word = g["label"] if g["label"] in STAGE else None
            answer, s = STAGE[word][TRADES.index(trade)] if word else U, each["stage"][1]
            if word == "stretched":
                s = -0.5 if trade == "breakout" else 0.0
            if trade == "dip":
                s = max(0.0, s)
            shape = _shape(mine["shape"], side)
            if shape and answer != U:
                before, answer = answer, _STEP[shape["with"]][answer]
                s += 0.5 if shape["with"] and before != A else -0.5 if not shape["with"] else 0.0
            rsi = (g["values"].get("rsi") or {}).get("rsi")
            row.update(word=next((r["label"] for r in g["doc"]["outcomes"]["rules"] if r["id"] == word), None), rsi=None if rsi is None else round(rsi), shape=shape)
            s = max(-1.0, min(1.0, s))
        elif q == "reason":
            known_parts = [p for p in each.values() if p[0] != U]
            has = {p[0] for p in known_parts}
            answer = U if not known_parts else F if F in has and A not in has else A if A in has and F not in has else M
            s = sum(p[1] for p in known_parts) / len(known_parts) if known_parts else 0.0
            row["parts"] = {k: {"answer": a, "strength": round(x, 2)} for k, (a, x) in each.items()}
        elif q == "context":
            two = [a for a, _s in each.values()]
            answer = U if U in two else two[0] if two[0] == two[1] else M
            s = sum((a == F) - (a == A) for a in two) / 2
        else:
            answer, s = next(iter(each.values()))
        if answer == U:
            s = 0.0
        out[q] = {**row, "answer": answer, "strength": round(s, 2)}
        scores.append(s)
    known = sum(out[q]["answer"] != U for q in ask)
    enough = known * 2 >= len(ask)                          # more than half unknown: not enough to judge
    score = round(sum(scores) / len(ask) * 100) if enough else None
    faults = sum(v.get("status") in ("error", "not_read") for q in ask for v in out[q]["votes"])
    return {"v": VERSION, "faults": faults, "side": side, "kind": kind, "trade": trade, "weekly": weekly, "questions": out, "asked": len(ask), "known": known,
            "score": score, "band": None if score is None else next(w for low, w in BANDS if score >= low)}


def build(ctx, side: str, trade: str, kind: str, *, market_ctx=None, fund: bool = False, weekly: bool = False, pool: dict | None = None, market_pool: dict | None = None) -> dict:
    """The case for one asset now. ctx: its DataContext; market_ctx: its market's own (S&P 500 or Bitcoin) for Context.
    pool: signal results already read, by instance (a Set shares them the same way)."""
    import provided
    import signal_library as sl
    from signal_groups import settings
    from signal_library import engine

    docs, pool, market_pool = provided.case_groups(), {} if pool is None else pool, {} if market_pool is None else market_pool
    parts = {}
    for q in asked(kind, trade, ctx.asset_id, fund):
        for part, (alias, chart) in groups_for(q, side, kind, ctx.asset_id, weekly).items():
            doc = settings.settle_group(docs[alias], chart)
            on_market = part == "market"
            parts[(q, part)] = read(doc, market_ctx if on_market else ctx, market_pool if on_market else pool)
    out = judge(parts, side, kind, trade, ctx.asset_id, fund, weekly)
    if "money" in out["questions"]:                          # shown beside the answer, no vote
        d = next(x for x in sl.REGISTRY.latest() if x.id == "volume.relative")
        ref = sl.SignalRef.make(d, "1W" if weekly else "1D")
        got = pool.get(ref.instance_key) or engine.evaluate_one(ref, ctx)
        if got.status == "ok":
            out["questions"]["money"]["relative_volume"] = round(float(got.value), 1)
    return out
