"""🚦 News lights for a funnel's assets (7 Dec 2026): the "News on the asset" reading for every asset that holds a
stage or is a Candidate (not the pool), turned into a light for the funnel's direction (news_light.py). Read live,
each asset's reading kept for 10 minutes and shared by every member, so a page load costs little. Counts only in logs."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

KEEP_SECONDS = 600
MOST = 80                       # assets read per funnel (largest first); the rest show no light
_cache: dict[str, tuple[float, dict | None]] = {}
_lock = threading.Lock()


def reading(db, market: str, aid: str) -> dict | None:
    """The asset's news.asset value now (None when there is no reading)."""
    key = f"{market}|{aid}"
    now = time.time()
    with _lock:
        hit = _cache.get(key)
    if hit and now - hit[0] < KEEP_SECONDS:
        return hit[1]
    import signal_library as sl
    from signal_library import loaders

    value = None
    try:
        import cf_markets

        ctx = sl.DataContext(cf_markets.engine(market), aid, news_loader=loaders.news_loader(db))
        ref = sl.SignalRef.make(sl.REGISTRY.get("news.asset"), "1h")
        res = sl.evaluate([ref], ctx)[ref.instance_key]
        value = res.value if res.status == "ok" else None
    except Exception:
        value = None
    with _lock:
        _cache[key] = (now, value)
        if len(_cache) > 3000:
            for k in sorted(_cache, key=lambda k: _cache[k][0])[:1000]:
                _cache.pop(k, None)
    return value


def lights(db, uid: str, market: str, pick: str | None) -> dict:
    import funnel_templates as ft
    import news_light as nl
    from service import funnel_shape as fs

    f, _funnels, universe, states = fs._load(db, uid, market, pick)
    if f is None:
        return {"lights": {}}
    stages = f["stages"]
    keys = [f"stage:{i}" for i in range(len(stages) - 1)] + ["candidate"]
    ids: list[str] = []
    for k in keys:
        for c in fs._members(k, f, universe, states):
            if c not in ids:
                ids.append(c)
    ids = ids[:MOST]
    with ThreadPoolExecutor(8) as pool:
        values = list(pool.map(lambda c: reading(db, market, c), ids))
    kind = ft.kind_of(stages)
    out = {}
    for c, v in zip(ids, values):
        got = nl.light(v, f["direction"], kind)
        if got:
            out[fs._key(market, c)] = got
    return {"lights": out, "picked": f["id"], "direction": f["direction"]}
