"""The signal map's data (Angus, 18 Dec 2026; in Canvas since 19 Dec 2026): signals on the left, then the provided
Groups, Sets and funnels, with every link, read from the code itself. Used by Canvas's map strip
(service: /lattice/map) and by the stand-alone page docs/design/signal_map/build.py.

Ids: "s:<signal id>", "g:<starter alias without 'starter:'>", "t:<Set key without 'pv:'>", "f:<funnel kind>".
Edges: [from, to] (signal → Group, Group or signal → Set) and [Set, funnel, chart, stage number].
"""

from __future__ import annotations

import functools

import lattice_editor as le  # noqa: E402
import market_fit  # noqa: E402
import provided as pv  # noqa: E402
from signal_groups import settings as st  # noqa: E402


def data() -> dict:
    sig = {s["id"]: {"id": s["id"], "name": s["name"], "cat": s["category_label"]} for s in le.catalogue()}
    edges, groups, alias2gid = [], [], {}
    for alias, (name, doc) in pv.groups().items():
        gid = "g:" + alias.split(":", 1)[1]
        alias2gid[alias] = gid
        for m in doc.get("members") or []:
            sig.setdefault(m["ref"]["id"], {"id": m["ref"]["id"], "name": m["ref"]["id"], "cat": "Other"})
            edges.append(["s:" + m["ref"]["id"], gid])
        ch = doc.get("charts") or {}
        groups.append({"id": gid, "name": name, "charts": (ch.get("allowed") or [ch.get("default")]) if ch else [],
                       "follows": bool(doc.get("follows_direction")), "fit": market_fit.group_fit(doc),
                       "labels": [x["label"] for x in (doc.get("outcomes") or {}).get("rules") or []],
                       "question": doc.get("question") or ""})
    sets = []
    for key, doc in pv.sets().items():
        sid = "t:" + key.split(":")[1]
        for g in doc.get("groups") or []:
            gid = alias2gid.get((g.get("source") or {}).get("alias") or "") or next(
                (x["id"] for x in groups if x["name"] == g["snapshot"].get("name")), None)
            if gid:
                edges.append([gid, sid])
        for i in doc.get("standalone") or []:
            sig.setdefault(i["ref"]["id"], {"id": i["ref"]["id"], "name": i["ref"]["id"], "cat": "Other"})
            edges.append(["s:" + i["ref"]["id"], sid])
        tested = [b.split(" · ")[0] for _a, b in pv.CARDS.get(key, {}).get("combos", [])]
        status = ("Tested, no edge found" if "Tested, no edge found" in tested else "Held back" if key in pv.HELD_BACK_SETS
                  else "Forward only" if key in pv.FORWARD_ONLY_SETS else "Untested")
        sets.append({"id": sid, "key": key.split(":")[1], "name": doc["name"], "short": doc.get("short_name"),
                     "job": pv.JOBS.get(doc.get("job")), "charts": st.charts_of(doc)[1], "mode": st.direction_mode(doc),
                     "status": status, "question": doc.get("question"), "claim": pv.CARDS.get(key, {}).get("claim", ""),
                     "fit": market_fit.set_fit(doc), "combos": pv.CARDS.get(key, {}).get("combos", []),
                     "bench": any((g.get("subject") or {}).get("benchmark") for g in doc.get("groups") or [])})
    funnels = []
    for name, style, market, stages, note in pv.FUNNELS:
        fid = "f:" + name.lower().replace(" ", "-")
        edges += [["t:" + k.split(":")[1], fid, ch, i + 1] for i, (k, ch) in enumerate(stages)]
        long_ = pv.funnel_stages(name, "long")
        status, weakest = pv.funnel_status(long_, "long", market)
        weakest = stages.index(long_[weakest]) if weakest is not None else None    # counted among the stages the map lists
        funnels.append({"id": fid, "name": name, "status_short": status,
                        "status": status + (f" (weakest stage: {weakest + 1})" if weakest is not None else ""), "short": pv.FUNNEL_SHORT_NAMES.get(name), "style": style,
                        "market": market, "note": note, "longonly": pv.FUNNEL_LONG_ONLY.get(name),
                        "shortonly": ["t:" + k.split(":")[1] for k in pv.FUNNEL_SHORT_ONLY_SETS.get(name, ())],
                        "stages": [["t:" + k.split(":")[1], ch] for k, ch in stages]})
    used = {e[0] for e in edges if e[0].startswith("s:")}
    signals = [{**v, "id": "s:" + k, "used": ("s:" + k) in used} for k, v in sig.items()]
    return {"signals": signals, "groups": groups, "sets": sets, "funnels": funnels, "edges": edges}


def map_id(start: str) -> str | None:
    """The map id of something Canvas has open: "starter:starter:trend" (the Groups Open menu's key) → "g:trend", "pv:M1" → "t:M1",
    "new:crypto-day" (a provided funnel) → "f:crypto-day". Your own items have none."""
    if start.startswith("starter:"):
        while start.startswith("starter:"):
            start = start[len("starter:"):]
        return "g:" + start
    if start.startswith("pv:"):
        return "t:" + start.split(":", 1)[1]
    if start.startswith("new:"):
        return "f:" + start.split(":", 1)[1]
    return None


@functools.lru_cache(maxsize=16)
def _translated(lang: str) -> str:
    import json
    import i18n

    d = data()
    with i18n.using(lang):
        t = lambda s: i18n.t(s) if s else s  # noqa: E731
        for s in d["signals"]:
            # "ck": the category in English, untranslated: the map's colours go by it in every language (20 Dec 2026)
            s["ck"] = s["cat"]
            s["name"], s["cat"] = t(s["name"]), t(s["cat"])
        for g in d["groups"]:
            g["name"], g["question"] = t(g["name"]), t(g["question"])
            g["fit"] = [t(w) if w else None for w in g["fit"]]
        for s in d["sets"]:
            for k in ("name", "short", "job", "status", "question", "claim"):
                s[k] = t(s.get(k))
            s["fit"] = [t(w) if w else None for w in s["fit"]]
            s["combos"] = [[t(a), t(b)] for a, b in s["combos"]]
        for f in d["funnels"]:
            for k in ("name", "short", "style", "note", "status", "status_short"):
                f[k] = t(f.get(k))
    return json.dumps(d, separators=(",", ":"))


def translated(lang: str) -> dict:
    """data() with every name in the member's language (cached: it only changes with the code)."""
    import json
    return json.loads(_translated(lang))
