"""
Evaluating signals: one call for any list of SignalRefs on one subject.

- Duplicate references (the same signal in two Groups) are calculated once.
- Results are cached in-process, keyed by the reference, the subject and a fingerprint of the
  input data, so a rerun with unchanged candles costs nothing and a new candle refreshes them.
- A failing signal returns an ERROR result; it never stops the others.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict

import pandas as pd

from .core import (
    ERROR, OK, REGISTRY, STALE, UNSUPPORTED, SignalRef, SignalResult, now_iso,
)
from .context import DataContext

_CACHE: OrderedDict = OrderedDict()
_LOCK = threading.Lock()
CACHE_SIZE = 512
CACHE_SECONDS = 15 * 60


def _scope_ok(scope: str, ctx: DataContext) -> bool:
    if scope == "asset":
        return ctx.kind in ("crypto", "equity")
    if scope == "crypto_asset":
        return ctx.kind == "crypto"
    if scope.startswith("market:"):
        # "market:crypto|stocks" accepts either subject
        return ctx.kind == "market" and ctx.asset_id in scope.split(":", 1)[1].split("|")
    return False


# Old prices (13 Dec 2026, Angus approved): a signal read from candles alone answers Unknown (STALE) when its newest
# closed candle is too far behind the newest close the market should have produced by now, by the calendar in
# market_hours.py (crypto round the clock, US shares New York sessions, commodities and forex closed at the weekend),
# so a weekend or the overnight gap is never "old". The limit is the signal's own max_age_bars, or 3 candles; for
# markets that close, at least 2 trading days, which covers one or two market holidays the calendar doesn't list
# (it lists 2026 onwards). Shares on other exchanges aren't checked: their hours aren't in the calendar.
DEFAULT_MAX_AGE_BARS = 3
CHECK_AGE = True     # tests built on fixed old candles switch it off (tests/conftest.py); the app never does
_PER_DAY = {"15m": 96, "30m": 48, "1h": 24, "4h": 6, "12h": 2, "1D": 1, "1W": 1}
_PER_SESSION = {"15m": 26, "30m": 13, "1h": 7, "4h": 2, "12h": 1, "1D": 1, "1W": 1}


def closes_behind(timeframe: str, market: str, newest, now, limit: int) -> int:
    """How many closes the market produced after `newest` up to `now` (counting stops just past `limit`)."""
    from . import market_hours as mh

    settle = mh.SETTLE_BY_MARKET.get(market, mh.SETTLE)
    t = mh.latest_close(timeframe, now, market)
    n = 0
    while t > newest and n <= limit:
        n += 1
        before = mh.latest_close(timeframe, t + settle - pd.Timedelta(seconds=1), market)
        if before >= t:
            break
        t = before
    return n


def _too_old(definition, ref: SignalRef, ctx, result: SignalResult) -> SignalResult:
    # Only signals read from candles alone: for news or insight signals available_at is a story's or a reading's
    # time, not a candle's, and they have their own age rules.
    if not CHECK_AGE or result.status != OK or tuple(definition.requires) != ("candles",):
        return result
    from . import market_hours as mh

    market = mh.market_of(ctx.kind, ctx.asset_id)       # None: not checked
    if market is None or not result.available_at or ref.timeframe not in _PER_DAY:
        return result
    try:
        newest = pd.Timestamp(result.available_at)
        newest = newest.tz_localize("UTC") if newest.tzinfo is None else newest.tz_convert("UTC")
        now = pd.Timestamp(ctx.now)
        now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
        limit = definition.max_age_bars or DEFAULT_MAX_AGE_BARS
        if market != "crypto":
            limit = max(limit, 2 * (_PER_SESSION if market == "equity" else _PER_DAY)[ref.timeframe])
        behind = closes_behind(ref.timeframe, market, newest, now, limit)
    except Exception:                          # can't tell: leave the answer as it is
        return result
    if behind <= limit:
        return result
    return SignalResult(ref=result.ref, subject=result.subject, status=STALE, unit=result.unit,
                        computed_at=result.computed_at, instance_key=result.instance_key,
                        observed_at=result.observed_at, available_at=result.available_at,
                        notes=[f"Prices out of date: the newest {ref.timeframe} candle closed {newest:%Y-%m-%d %H:%M} "
                               f"UTC, more than {limit} closes ago."])


def evaluate_one(ref: SignalRef, ctx: DataContext) -> SignalResult:
    definition = REGISTRY.get(ref.id, ref.version)
    base = dict(ref=ref.as_dict(), subject=ctx.subject, unit=definition.unit,
                computed_at=now_iso(), instance_key=ref.instance_key)
    if not _scope_ok(definition.scope, ctx):
        return SignalResult(status=UNSUPPORTED, notes=[f"{definition.name} does not apply to {ctx.subject}."], **base)
    if ref.timeframe not in definition.timeframes:
        return SignalResult(status=UNSUPPORTED, notes=[f"{definition.name} does not support {ref.timeframe}."], **base)
    # A replay (signal_library.replay) checks the signal may run at all, uses its own cache and verifies the
    # result against its cutoff. A live context has none of this, so live evaluation is unchanged.
    replay = getattr(ctx, "replay", None)
    if replay is not None:
        refused = replay.permit(definition, ref, ctx)
        if refused is not None:
            refused.computed_at = base["computed_at"]
            refused.unit = definition.unit
            return refused
    cache, cache_size = (_CACHE, CACHE_SIZE) if replay is None else (ctx.result_cache, replay_cache_size())
    # Signals built from other signals are not cached themselves: their parts are, and the parts'
    # data (other timeframes) is not in this signal's fingerprint.
    cacheable = "signals" not in definition.requires
    fingerprint = ctx.fingerprint(definition.requires, ref.timeframe) if cacheable else ""
    cache_key = (ref.instance_key, ctx.subject, fingerprint)
    if cacheable:
        with _LOCK:
            hit = cache.get(cache_key)
            if hit and (replay is not None or time.time() - hit[0] < CACHE_SECONDS):
                cache.move_to_end(cache_key)
                # live: the stored answer is from before the age check, so it is checked on every read (the
                # fingerprint has no clock, except the day for readings that count from today); a replay's fingerprint has its cutoff, so its answer is stored checked
                return hit[1] if replay is not None else _too_old(definition, ref, ctx, hit[1])
    outer = getattr(ctx, "current_signal", None)
    if replay is not None:
        ctx.current_signal = definition.key
    try:
        result = definition.compute(ctx, ref.timeframe, dict(ref.params))
        if not isinstance(result, SignalResult):
            raise TypeError("compute must return a SignalResult")
        for name in ("ref", "subject", "computed_at", "instance_key"):
            setattr(result, name, base[name])
        result.unit = result.unit or definition.unit
    except Exception as exc:
        result = SignalResult(status=ERROR, notes=[f"Calculation failed: {exc}"], **base)
    finally:
        if replay is not None:
            ctx.current_signal = outer
    checked = _too_old(definition, ref, ctx, result)
    if replay is not None:
        checked = replay.verify(checked, ctx)
        replay.note_signal(definition, ref, ctx, checked)
    if cacheable and result.status != ERROR:  # errors are retried next time
        with _LOCK:
            cache[cache_key] = (time.time(), checked if replay is not None else result)
            while len(cache) > cache_size:
                cache.popitem(last=False)
    return checked


def replay_cache_size() -> int:
    from .replay import RUN_CACHE_SIZE

    return RUN_CACHE_SIZE


def evaluate(refs, ctx: DataContext) -> dict[str, SignalResult]:
    """{instance_key: result}; each distinct reference is calculated once."""
    out: dict[str, SignalResult] = {}
    for ref in refs:
        if ref.instance_key not in out:
            out[ref.instance_key] = evaluate_one(ref, ctx)
    return out


def clear_cache() -> None:
    with _LOCK:
        _CACHE.clear()
