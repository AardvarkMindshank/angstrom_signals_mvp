"""Builds the signal-to-funnel map (Angus, 18 Dec 2026): signals on the left, then the provided Groups, Sets and funnels,
with every link, from the code itself.   python docs/design/signal_map/build.py OUT.html"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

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
        status = ("Held back" if key in pv.HELD_BACK_SETS else "Forward only" if key in pv.FORWARD_ONLY_SETS
                  else "Untested")
        sets.append({"id": sid, "key": key.split(":")[1], "name": doc["name"], "short": doc.get("short_name"),
                     "job": pv.JOBS.get(doc.get("job")), "charts": st.charts_of(doc)[1], "mode": st.direction_mode(doc),
                     "status": status, "question": doc.get("question"), "claim": pv.CARDS.get(key, {}).get("claim", ""),
                     "fit": market_fit.set_fit(doc), "combos": pv.CARDS.get(key, {}).get("combos", []),
                     "bench": any((g.get("subject") or {}).get("benchmark") for g in doc.get("groups") or [])})
    funnels = []
    for name, style, market, stages, note in pv.FUNNELS:
        fid = "f:" + name.lower().replace(" ", "-")
        edges += [["t:" + k.split(":")[1], fid, ch, i + 1] for i, (k, ch) in enumerate(stages)]
        status, weakest = pv.funnel_status(stages, "long", market)
        funnels.append({"id": fid, "name": name, "status_short": status,
                        "status": status + (f" (weakest stage: {weakest + 1})" if weakest is not None else ""), "short": pv.FUNNEL_SHORT_NAMES.get(name), "style": style,
                        "market": market, "note": note, "longonly": pv.FUNNEL_LONG_ONLY.get(name),
                        "stages": [["t:" + k.split(":")[1], ch] for k, ch in stages]})
    used = {e[0] for e in edges if e[0].startswith("s:")}
    signals = [{**v, "id": "s:" + k, "used": ("s:" + k) in used} for k, v in sig.items()]
    return {"signals": signals, "groups": groups, "sets": sets, "funnels": funnels, "edges": edges}


if __name__ == "__main__":
    import re
    import lattice_component as lc
    mkt = re.search(r"const MKT = (\[.*?\]\]\]);", lc.FAMILY_JS, re.S).group(1)
    mkt = re.sub(r"var\(--[a-z-]+,(#[0-9a-f]+)\)", r"\1", mkt)
    page = (Path(__file__).parent / "template.html").read_text()
    page = page.replace("__MKT__", mkt)
    Path(sys.argv[1]).write_text(page.replace("__DATA__", json.dumps(data(), separators=(",", ":"))))
    print("wrote", sys.argv[1])
