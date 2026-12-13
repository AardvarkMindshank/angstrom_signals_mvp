"""
Which signals each market's data can answer (12 Dec 2026, for the funnel editor: Sets a pool can't use are greyed out).

Every asset-level signal in the library, at its default settings, on three assets of each market (crypto, shares,
commodities, forex), on the daily candles and the shortest intraday timeframe it supports. Live data, read-only; it
tunes nothing. Prints one JSON line per signal and market: how many of the three answered (status ok), and the most
common note when they didn't. Also flags volume-based signals on markets whose volume is all zero (forex), which can
answer "ok" with a meaningless value.
"""

from __future__ import annotations

import collections
import json
import sys

SAMPLES = {
    "crypto": ["bitcoin", "ethereum", "solana"],
    "equity": ["AAPL", "MSFT", "JPM"],
    "commodity": ["GC=F", "CL=F", "ZW=F"],
    "forex": ["EURUSD=X", "USDJPY=X", "GBPUSD=X"],
}
VOLUME_WORDS = ("volume", "vwap", "avwap", "obv", "mfi", "cmf")   # flow.money (candle pressure) uses no volume


def main() -> int:
    import cf_markets
    import signal_library  # noqa: F401  (registers every signal)
    from signal_library.context import DataContext
    from signal_library.core import OK, REGISTRY, SignalRef
    from signal_library.engine import evaluate_one

    out = []
    for d in REGISTRY.latest():
        if d.scope not in ("asset", "crypto_asset"):
            continue
        tfs = [tf for tf in ("1D", "1h", "4h", "15m") if tf in d.timeframes][:2] or list(d.timeframes[:1])
        for market, assets in SAMPLES.items():
            kind = cf_markets.engine(market) if market in cf_markets.MARKETS else market
            tally, notes = collections.Counter(), collections.Counter()
            for tf in tfs:
                try:
                    ref = SignalRef.make(d, tf)
                except Exception as exc:
                    notes[f"ref: {str(exc)[:60]}"] += 1
                    continue
                for a in assets:
                    try:
                        r = evaluate_one(ref, DataContext(kind, a))
                        tally[r.status] += 1
                        if r.status != OK:
                            notes[(r.notes or [r.status])[0][:90]] += 1
                    except Exception as exc:
                        tally["error"] += 1
                        notes[str(exc)[:90]] += 1
            row = {"signal": d.id, "category": d.category, "requires": list(d.requires), "market": market,
                   "timeframes": tfs, "ok": tally.get(OK, 0), "of": sum(tally.values()), "statuses": dict(tally),
                   "why": notes.most_common(2),
                   "volume_based": any(w in d.id for w in VOLUME_WORDS) or d.category == "volume"}
            out.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
