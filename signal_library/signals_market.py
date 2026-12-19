"""
Priority 2 signals from stored market data: capital flows and derivatives positioning.

Capital flows (market-level context, not asset signals):
- Values are read with their publication history: each day's latest revision, the time Angstrom first
  saw it (first_seen) and whether that first sighting was a history backfill. A backfilled day's
  availability time is unknown, so it is flagged and excluded in point-in-time mode.
- ETF net flows are creations minus redemptions of US spot Bitcoin ETFs. Stablecoin supply change is net
  issuance across all stablecoins; it is not evidence of money going into Bitcoin or any particular coin.

Derivatives (crypto only): from the coin's stored Coinalyze record. Open interest, funding, long/short
ratio and liquidations are reported data; the price-and-open-interest reading is an inference, and the
liquidation levels are estimates. Each output says which.
"""

from __future__ import annotations

import math

import pandas as pd

import capital_flows
import ta_core

from .core import (
    CONFIRMED, INSUFFICIENT, LEVELS, MISSING, OBSERVATION, OK, SCOPE_CRYPTO_ASSET, SCOPE_MARKET_BTC,
    SCOPE_MARKET_CRYPTO, STALE, Param, SignalResult, iso, signal,
)

COINALYZE = "Coinalyze (open interest, funding, long/short, liquidations), stored about hourly"


# ============================================================================ point-in-time flows

def daily_values(rows: list[dict], as_of=None, point_in_time: bool = False) -> pd.DataFrame:
    """One row per (subject, day): the value known at `as_of` (latest revision by then), when it was first
    seen, and whether that first sighting was a backfill. point_in_time=True drops backfilled sightings,
    because their real publication time is unknown."""
    if not rows:
        return pd.DataFrame(columns=["subject", "date", "value", "first_seen", "backfilled", "revisions"])
    df = pd.DataFrame(rows)
    df["fetched_at"] = pd.to_datetime(df["fetched_at"], utc=True)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["backfilled"] = df.get("backfilled", False)
    df["backfilled"] = df["backfilled"].fillna(False).astype(bool)
    if point_in_time:
        df = df[~df["backfilled"]]
    if as_of is not None:
        cutoff = pd.Timestamp(as_of)
        cutoff = cutoff.tz_localize("UTC") if cutoff.tzinfo is None else cutoff
        df = df[df["fetched_at"] <= cutoff]
    if df.empty:
        return pd.DataFrame(columns=["subject", "date", "value", "first_seen", "backfilled", "revisions"])
    df = df.sort_values("fetched_at")
    grouped = df.groupby(["subject", "observed_date"], sort=True)
    out = pd.DataFrame({
        "value": grouped["value"].last(),
        "first_seen": grouped["fetched_at"].first(),
        "backfilled": grouped["backfilled"].first(),
        "revisions": grouped["value"].nunique() - 1,
    }).reset_index().rename(columns={"observed_date": "date"})
    return out.sort_values(["subject", "date"]).reset_index(drop=True)


def _attribution(source: str, date: str) -> str:
    spec = capital_flows.SOURCES[source]
    return spec["attribution"].replace("{date}", str(date))


def _flow_rows(ctx, source, series, subject):
    loaded = ctx.capital_flows(source, series, subject)
    if loaded.get("error"):
        return None, SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[loaded["error"]])
    return loaded["rows"], None


def _stale(latest_date: str, now, max_days: int) -> bool:
    return (pd.Timestamp(now).tz_convert("UTC").normalize().tz_localize(None) - pd.Timestamp(latest_date)).days > max_days


FLOW_PARAMS = {"point_in_time": Param(False, "bool", doc="ignore backfilled history (for research replays)")}


@signal(
    id="flows.btc_etf", version=1, name="Bitcoin spot ETF net flows", category="flows",
    output=OBSERVATION, unit="USD", scope=SCOPE_MARKET_BTC, timeframes=("1D",), requires=("capital_flows",),
    params=FLOW_PARAMS,
    calculation=("From stored daily observations (TFTC tracker): the latest session's total net flow; sums over the last "
                 "5 and 20 sessions; the previous 5-session sum and the change between them (acceleration); and each "
                 "fund's latest flow. Each day uses its latest revision; first_seen and backfill are kept."),
    interpretation=("Net creations minus redemptions across US spot Bitcoin ETFs: observed money moving into or out of "
                    "the funds. Market context for Bitcoin; it is not a forecast."),
    limitations=("Published after the US session (at least one day late) and the newest day can be revised. US trading "
                 "days only. Values before Angstrom started collecting are a backfill: when they were really published "
                 "is not known."),
)
def flows_btc_etf(ctx, timeframe, params):
    rows, failed = _flow_rows(ctx, "tftc_btc_etf", "etf_net_flow", "BTC")
    if failed:
        return failed
    table = daily_values(rows, as_of=ctx.now, point_in_time=params["point_in_time"])
    total = table[table["subject"] == "BTC"]
    if len(total) < 5:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{len(total)} sessions stored."])
    values = total["value"].tolist()
    latest = total.iloc[-1]
    sum5, sum20 = sum(values[-5:]), sum(values[-20:]) if len(values) >= 20 else None
    prev5 = sum(values[-10:-5]) if len(values) >= 10 else None
    per_fund = {}
    fund_rows, _ = _flow_rows(ctx, "tftc_btc_etf", "etf_net_flow", "BTC:*")
    if fund_rows:
        funds = daily_values(fund_rows, as_of=ctx.now, point_in_time=params["point_in_time"])
        today = funds[funds["date"] == latest["date"]]
        per_fund = {r["subject"].split(":", 1)[1]: round(float(r["value"]), 2)
                    for _, r in today.sort_values("value", key=abs, ascending=False).iterrows()}
    value = {
        "latest_date": str(latest["date"]), "latest_net_flow_usd": round(float(latest["value"]), 2),
        "sum_5_sessions_usd": round(sum5, 2), "sum_20_sessions_usd": None if sum20 is None else round(sum20, 2),
        "previous_5_sessions_usd": None if prev5 is None else round(prev5, 2),
        "change_in_5_session_sum_usd": None if prev5 is None else round(sum5 - prev5, 2),
        "sessions_in_window": len(values), "per_fund_latest_usd": per_fund,
        "latest_revisions": int(latest["revisions"]),
    }
    stale = _stale(str(latest["date"]), ctx.now, 5)
    return SignalResult(
        ref={}, subject=ctx.subject, status=STALE if stale else OK, confirmation=CONFIRMED, value=value,
        observed_at=iso(latest["date"]), available_at=iso(latest["first_seen"]), backfilled=bool(latest["backfilled"]),
        evidence={"last_sessions": [{"date": str(r["date"]), "usd": float(r["value"]), "first_seen": iso(r["first_seen"]),
                                     "backfilled": bool(r["backfilled"])} for _, r in total.tail(10).iterrows()]},
        provenance=[_attribution("tftc_btc_etf", latest["date"])],
        notes=(["Newest stored session is more than 5 days old."] if stale else [])
        + (["This session was loaded from history, not observed live."] if bool(latest["backfilled"]) else []),
    )


@signal(
    id="flows.stablecoin_supply", version=1, name="Stablecoin supply change", category="flows",
    output=OBSERVATION, unit="USD", scope=SCOPE_MARKET_CRYPTO, timeframes=("1D",), requires=("capital_flows",),
    params=FLOW_PARAMS,
    calculation=("From stored daily totals (DefiLlama, all stablecoins): latest supply; change over 7 and 30 calendar "
                 "days in US$ and %; the 7-day change before that and the difference between them (acceleration)."),
    interpretation=("Net issuance of stablecoins: more dollars available on crypto rails. It is not evidence that money "
                    "entered Bitcoin or any particular coin."),
    limitations=("A daily total; issuer mints and burns can be lumpy. The newest day can be revised. History loaded on the "
                 "first run is a backfill."),
)
def flows_stablecoins(ctx, timeframe, params):
    rows, failed = _flow_rows(ctx, "defillama_stablecoins", "stablecoin_supply", "ALL")
    if failed:
        return failed
    table = daily_values(rows, as_of=ctx.now, point_in_time=params["point_in_time"])
    if len(table) < 15:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{len(table)} days stored."])
    series = table.set_index(pd.to_datetime(table["date"]))["value"]
    latest_day = series.index[-1]

    def at(days):
        before = series[series.index <= latest_day - pd.Timedelta(days=days)]
        return None if before.empty else float(before.iloc[-1])

    now_v = float(series.iloc[-1])
    v7, v14, v30 = at(7), at(14), at(30)
    change7 = None if v7 is None else now_v - v7
    prior7 = None if v7 is None or v14 is None else v7 - v14
    change30 = None if v30 is None else now_v - v30
    latest = table.iloc[-1]
    value = {
        "latest_date": str(latest["date"]), "supply_usd": round(now_v, 2),
        "change_7d_usd": None if change7 is None else round(change7, 2),
        "change_7d_pct": None if change7 is None else round(change7 / v7 * 100, 4),
        "change_30d_usd": None if change30 is None else round(change30, 2),
        "change_30d_pct": None if change30 is None else round(change30 / v30 * 100, 4),
        "previous_7d_change_usd": None if prior7 is None else round(prior7, 2),
        "acceleration_7d_usd": None if change7 is None or prior7 is None else round(change7 - prior7, 2),
    }
    stale = _stale(str(latest["date"]), ctx.now, 3)
    return SignalResult(
        ref={}, subject=ctx.subject, status=STALE if stale else OK, confirmation=CONFIRMED, value=value,
        observed_at=iso(latest["date"]), available_at=iso(latest["first_seen"]), backfilled=bool(latest["backfilled"]),
        provenance=[capital_flows.SOURCES["defillama_stablecoins"]["name"]],
        notes=["Net issuance across all stablecoins; not a measure of money entering a specific asset."]
        + (["Newest stored day is more than 3 days old."] if stale else []),
    )


# ============================================================================ derivatives positioning

HOURS_KEPT = 7 * 24            # the hours the model and the signals look back over (liquidation_levels.LOOKBACK_HOURS)


def derivatives_at(record: dict, now, strict: bool = False) -> dict:
    """The record as it stood at `now` (7 Dec 2026, decision E): only hours that had closed by then, and, when an hour
    says when we first had it ("seen"), only if that was by then; the last HOURS_KEPT of them. strict (replays): an
    hour without "seen" is not known to have been there, so it is left out. The usual hour counts only when it was
    worked out from days before `now`'s day (the newest such, from "usual" and the
    earlier ones kept in "usuals"). updated_at becomes the last time an hour kept was first seen. Live and
    replay both read the record through here, so a live answer and a replay of the same moment are the same."""
    now = pd.Timestamp(now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    end = now.timestamp()
    series = record.get("series") or {}
    t = series.get("t") or []
    seen = series.get("seen") or [None] * len(t)
    keep = [i for i, x in enumerate(t) if int(x) + 3600 <= end
            and (seen[i] <= end if i < len(seen) and seen[i] is not None else not strict)]
    keep = keep[-HOURS_KEPT:]
    cut = {k: [v[i] if i < len(v) else None for i in keep] for k, v in series.items() if isinstance(v, list)}
    out = {k: v for k, v in record.items() if k not in ("series", "usual", "usuals", "longs", "shorts", "sweeps", "map")}
    out["series"] = cut
    known = [u for u in [record.get("usual")] + list(record.get("usuals") or [])
             if u and str(u.get("to") or "9999") < now.date().isoformat()]
    if known:
        out["usual"] = max(known, key=lambda u: str(u["to"]))
    firsts = [x for x in cut.get("seen") or [] if x is not None]
    if firsts:
        out["updated_at"] = pd.Timestamp(max(firsts), unit="s", tz="UTC").isoformat()
    elif strict:
        out.pop("updated_at", None)
    if cut.get("high") and any(h is not None for h in cut["high"]):
        import liquidation_levels

        out.update({k: v for k, v in liquidation_levels.levels_from_series(cut).items() if k in ("longs", "shorts", "sweeps")})
    elif not strict:                       # a record from before 7 Dec 2026 (no highs and lows): its own levels
        out.update({k: record[k] for k in ("longs", "shorts") if k in record})
    return out


def _derivatives(ctx):
    record = ctx.derivatives()
    if not record or record.get("error"):
        return None, None, SignalResult(ref={}, subject=ctx.subject, status=MISSING,
                                        notes=[(record or {}).get("error") or "No derivatives record."])
    record = derivatives_at(record, ctx.now, strict=bool(record.get("strict")))
    series = record.get("series") or {}
    t = series.get("t") or []
    if len(t) < 25:
        return None, None, SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                                        notes=["Fewer than 25 closed hourly points known by then."])
    frame = pd.DataFrame({k: series.get(k) for k in ("price", "oi", "ls", "funding", "liq_long", "liq_short")},
                         index=pd.to_datetime([int(x) for x in t], unit="s", utc=True))
    frame = frame.apply(pd.to_numeric, errors="coerce").sort_index()
    return record, frame, None


def _age_hours(record, now) -> float | None:
    try:
        stamp = pd.Timestamp(record.get("updated_at"))
        stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp
        return (pd.Timestamp(now) - stamp).total_seconds() / 3600
    except Exception:
        return None


def _base(ctx, record, frame, value, evidence, notes, max_age=3.0):
    age = _age_hours(record, ctx.now)
    stale = age is None or age > max_age
    return SignalResult(
        ref={}, subject=ctx.subject, status=STALE if stale else OK, confirmation=CONFIRMED, value=value,
        observed_at=iso(frame.index[-1]), available_at=iso(record.get("updated_at")), evidence=evidence,
        provenance=[COINALYZE] + [f"markets: {', '.join(record.get('markets') or [])}"],
        notes=list(notes) + ([f"Stored record is {age:.1f} hours old." if age is not None else "Record time unknown."]
                             if stale else []),
    )


def _pct(now, then):
    if now is None or then is None or not then or any(map(lambda v: isinstance(v, float) and math.isnan(v), (now, then))):
        return None
    return round((now - then) / abs(then) * 100, 3)


def _oi_coins(row):
    """Open interest in coins: the stored US$ amount divided by the price at that hour."""
    oi, price = row["oi"], row["price"]
    if pd.isna(oi) or pd.isna(price) or not price:
        return None
    return float(oi) / float(price)


@signal(
    id="positioning.oi_price", version=1, name="Open interest and price", category="positioning",
    output=OBSERVATION, unit="% and labels", scope=SCOPE_CRYPTO_ASSET, timeframes=("1h",), requires=("derivatives",),
    params={"hours": Param(24, "int", 4, 160, doc="window in hours")},
    calculation=("From the stored hourly series: open interest (US$, summed across the coin's main perpetual markets) "
                 "and price now versus `hours` ago, as % changes; open interest in coins (US$ / price) and its % "
                 "change; the inferred positioning reading from the coins change with the price change (US$ open "
                 "interest rises with price alone, so it is not used for the reading); latest and average funding over the window; long/short account ratio now and its change."),
    interpretation=("Rising open interest with rising price suggests new longs (build-up); with falling price, new shorts. "
                    "Falling open interest with rising price suggests shorts closing; with falling price, longs closing "
                    "(unwinding). These readings are inferences from two reported numbers, not observed trades."),
    limitations=("Covers the markets Coinalyze reports for the coin, not every venue. Open interest in US$ also moves with "
                 "price itself, so the reading uses open interest in coins. Funding is shown as reported per funding interval."),
)
def positioning_oi_price(ctx, timeframe, params):
    record, frame, failed = _derivatives(ctx)
    if failed:
        return failed
    now_row = frame.iloc[-1]
    then = frame[frame.index <= frame.index[-1] - pd.Timedelta(hours=params["hours"])]
    if then.empty:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["Window longer than stored history."])
    then_row = then.iloc[-1]
    oi_change, price_change = _pct(now_row["oi"], then_row["oi"]), _pct(now_row["price"], then_row["price"])
    # Open interest is stored in US$, so it rises with price even when no position opens (13 Dec 2026). The reading
    # uses open interest in coins (US$ / price) instead; the US$ figures stay for information.
    coins_now, coins_then = _oi_coins(now_row), _oi_coins(then_row)
    coins_change = _pct(coins_now, coins_then)
    reading = None
    if coins_change is not None and price_change is not None:
        if coins_change > 0:
            reading = "long build-up" if price_change > 0 else "short build-up"
        elif coins_change < 0:
            reading = "short covering" if price_change > 0 else "long unwinding"
    window = frame[frame.index > then.index[-1]]
    value = {
        "open_interest_usd": None if pd.isna(now_row["oi"]) else round(float(now_row["oi"]), 2),
        "open_interest_change_pct": oi_change, "open_interest_coins_change_pct": coins_change,
        "price_change_pct": price_change, "positioning_reading": reading,
        "funding_latest": None if pd.isna(now_row["funding"]) else float(now_row["funding"]),
        "funding_average": None if window["funding"].dropna().empty else round(float(window["funding"].mean()), 6),
        "long_short_ratio": None if pd.isna(now_row["ls"]) else float(now_row["ls"]),
        "long_short_ratio_change": None if pd.isna(now_row["ls"]) or pd.isna(then_row["ls"])
        else round(float(now_row["ls"] - then_row["ls"]), 4),
        "window_hours": params["hours"],
    }
    return _base(ctx, record, frame, value, {"from": iso(then.index[-1]), "to": iso(frame.index[-1])},
                 ["Open interest, funding and long/short ratio are reported; the positioning reading is inferred."])


@signal(
    id="positioning.liquidations", version=1, name="Liquidations", category="positioning",
    output=OBSERVATION, unit="USD", scope=SCOPE_CRYPTO_ASSET, timeframes=("1h",), requires=("derivatives",),
    params={"hours": Param(24, "int", 1, 160, doc="window in hours")},
    calculation=("Sum of reported long and short liquidations (US$) over the window across the coin's markets, the longs' "
                 "share of the total, and the largest single hour. Since 7 Dec 2026 also the same amounts as a share of "
                 "the open interest at the start of the window (the same scale for Bitcoin and a small coin), and "
                 "compared with the coin's usual window of that length over the last 30 days (1 = usual, 3 = three "
                 "times usual), from the hourly archive."),
    interpretation="Which side has been forced out recently, and how much, against the coin's own size and its usual. "
                   "Reported data.",
    limitations="Exchanges under-report liquidations; totals are a floor, not the full amount. 'Compared with usual' "
                "needs 3 days of archived hours for the coin, and is empty until then.",
)
def positioning_liquidations(ctx, timeframe, params):
    record, frame, failed = _derivatives(ctx)
    if failed:
        return failed
    window = frame[frame.index > frame.index[-1] - pd.Timedelta(hours=params["hours"])]
    longs, shorts = float(window["liq_long"].fillna(0).sum()), float(window["liq_short"].fillna(0).sum())
    total = longs + shorts
    biggest = (window["liq_long"].fillna(0) + window["liq_short"].fillna(0))
    before = frame["oi"][frame.index <= window.index[0]].dropna() if len(window) else frame["oi"].iloc[:0]
    oi = float(before.iloc[-1]) if len(before) else None
    share = lambda usd: round(usd / oi * 100, 4) if oi else None  # noqa: E731
    usual = record.get("usual") or {}
    hours = len(window)

    def vs_usual(usd, side):
        per_hour = usual.get(f"{side}_pct_oi_hour")
        if oi and per_hour and hours:
            return round((usd / oi * 100) / (per_hour * hours), 2)
        per_hour = usual.get(f"{side}_usd_hour")
        return round(usd / (per_hour * hours), 2) if per_hour and hours else None

    both = (usual.get("longs_pct_oi_hour") or 0) + (usual.get("shorts_pct_oi_hour") or 0)
    value = {"longs_usd": round(longs, 2), "shorts_usd": round(shorts, 2), "total_usd": round(total, 2),
             "longs_share_pct": None if not total else round(longs / total * 100, 2),
             "largest_hour_usd": round(float(biggest.max()), 2) if len(biggest) else None,
             "largest_hour": iso(biggest.idxmax()) if len(biggest) and biggest.max() > 0 else None,
             "window_hours": params["hours"],
             "longs_pct_oi": share(longs), "shorts_pct_oi": share(shorts), "total_pct_oi": share(total),
             "longs_vs_usual": vs_usual(longs, "longs"), "shorts_vs_usual": vs_usual(shorts, "shorts"),
             "total_vs_usual": round((total / oi * 100) / (both * hours), 2) if oi and both and hours else None}
    return _base(ctx, record, frame, value, {"hours_in_window": hours, "usual": usual or None},
                 ["Reported liquidations (a lower bound)."])


@signal(
    id="positioning.liquidation_sweep", version=1, name="Liquidation sweep", category="positioning",
    output=OBSERVATION, unit="labels and US$", scope=SCOPE_CRYPTO_ASSET, timeframes=("1h",), requires=("derivatives",),
    params={"hours": Param(6, "int", 1, 48, doc="how far back a sweep counts, in hours"),
            "confirm": Param(2.0, "float", 1.0, 20.0, doc="reported liquidations in the sweep hour, times the usual hour")},
    calculation=("From the liquidation-level estimate rebuilt each hour: the biggest hour in the window in which the price "
                 "traded through estimated long levels (below) or short levels (above), how much the estimate held "
                 "there (US$, and as a share of that side's whole estimated book just before), and its money-weighted "
                 "price. Confirmed when the liquidations actually reported in that hour were at least `confirm` times "
                 "the coin's usual hour and open interest fell in that hour (positions really closed); Unknown when that hour's reported "
                 "liquidations or open interest are missing (18 Dec 2026). Reclaimed when the "
                 "last close is back above the swept long level (below the swept short level)."),
    interpretation=("A long sweep that is confirmed and reclaimed is the classic flush: leveraged longs forced out, "
                    "sellers exhausted, price back above. The mirror for shorts is a squeeze."),
    limitations=("The levels are an estimate from public open interest and an assumed leverage mix, not exchange order "
                 "data. Hourly: a sweep inside an hour is seen at that hour's close. Needs the record kept since "
                 "7 Dec 2026 (sweeps and the usual hour); older records give no answer."),
)
def positioning_liquidation_sweep(ctx, timeframe, params):
    record, frame, failed = _derivatives(ctx)
    if failed:
        return failed
    if "sweeps" not in record:
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=["No sweeps in this coin's record yet."])
    end = int(frame.index[-1].timestamp())
    start = end - params["hours"] * 3600
    usual = record.get("usual") or {}
    close = float(frame["price"].dropna().iloc[-1])
    value: dict = {"window_hours": params["hours"]}
    for side, word in (("longs", "long"), ("shorts", "short")):
        found = [w for w in record.get("sweeps") or [] if w.get("side") == side and start < int(w["t"]) <= end]
        best = max(found, key=lambda w: w["usd"]) if found else None
        out = {"swept": bool(best), "swept_usd": None, "swept_share_pct": None, "sweep_price": None,
               "sweep_ago": None, "confirmed": False, "reclaimed": False, "reported_vs_usual": None}
        if best:
            at = pd.Timestamp(int(best["t"]), unit="s", tz="UTC")
            row = frame.loc[frame.index == at]
            prev = frame["oi"][frame.index < at].dropna()
            reported = float(row[f"liq_{word}"].iloc[0]) if len(row) and pd.notna(row[f"liq_{word}"].iloc[0]) else None
            oi_then = float(row["oi"].iloc[0]) if len(row) and pd.notna(row["oi"].iloc[0]) else None
            oi_before = float(prev.iloc[-1]) if len(prev) else None
            per_hour = usual.get(f"{side}_pct_oi_hour")
            ratio = (round((reported / oi_before * 100) / per_hour, 2)
                     if reported is not None and oi_before and per_hour else None)
            out.update({"swept_usd": best["usd"],
                        "swept_share_pct": round(best["usd"] / best["book_usd"] * 100, 2) if best.get("book_usd") else None,
                        "sweep_price": best["price"], "sweep_ago": round((end - int(best["t"])) / 3600),
                        "reported_vs_usual": ratio,
                        # Unknown (None) when the reported liquidations or open interest are missing: "can't
                        # tell" is not "not confirmed" (quant review, 18 Dec 2026)
                        "confirmed": (None if ratio is None or oi_then is None or oi_before is None
                                      else bool(ratio >= params["confirm"] and oi_then < oi_before)),
                        "reclaimed": close > best["price"] if side == "longs" else close < best["price"]})
        value.update({f"{word}_{k}": v for k, v in out.items()})
    return _base(ctx, record, frame, value, {"close": close},
                 ["Estimated levels; confirmed by reported liquidations and falling open interest."])


@signal(
    id="positioning.liquidation_levels", version=1, name="Liquidation levels (estimate)", category="positioning",
    output=LEVELS, unit="price", scope=SCOPE_CRYPTO_ASSET, timeframes=("1h",), requires=("derivatives",),
    calculation=("From the stored liquidation-level estimate (open interest added over the last 7 days, spread over a "
                 "typical leverage mix): the nearest and the largest estimated long-liquidation level below price and "
                 "short-liquidation level above, with their distance from price in % and their estimated US$. For rules: "
                 "nearest_long_price / nearest_long_distance_pct (% below price) and nearest_short_price / "
                 "nearest_short_distance_pct (% above price), both positive."),
    interpretation="Where leveraged positions would be forced closed if price got there, by estimate.",
    limitations=("An estimate from public open interest, not exchange order data: actual leverage and stops are unknown. "
                 "Not a liquidation heatmap."),
)
def positioning_liq_levels(ctx, timeframe, params):
    record, frame, failed = _derivatives(ctx)
    if failed:
        return failed
    if record.get("status") != "ok":
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=["No liquidation-level estimate for this coin."])
    price = float(frame["price"].dropna().iloc[-1])

    def clean(rows, side):
        out = []
        for r in rows or []:
            try:
                p, usd = float(r.get("price")), float(r.get("usd"))
            except (TypeError, ValueError):
                continue
            if p > 0 and usd > 0 and ((side == "longs" and p < price) or (side == "shorts" and p > price)):
                out.append({"price": p, "usd_estimate": round(usd, 2), "distance_pct": round((p - price) / price * 100, 3)})
        return out

    longs, shorts = clean(record.get("longs"), "longs"), clean(record.get("shorts"), "shorts")
    pick = lambda rows, key: (min(rows, key=key) if rows else None)  # noqa: E731
    value = {
        "price": price,
        "nearest_long_level": pick(longs, lambda r: abs(r["distance_pct"])),
        "largest_long_level": max(longs, key=lambda r: r["usd_estimate"]) if longs else None,
        "nearest_short_level": pick(shorts, lambda r: abs(r["distance_pct"])),
        "largest_short_level": max(shorts, key=lambda r: r["usd_estimate"]) if shorts else None,
        "levels_below": len(longs), "levels_above": len(shorts),
    }
    # flat answers a rule can use (13 Dec 2026, group 4)
    for side, row in (("long", value["nearest_long_level"]), ("short", value["nearest_short_level"])):
        value[f"nearest_{side}_price"] = row and row["price"]
        value[f"nearest_{side}_distance_pct"] = row and abs(row["distance_pct"])      # how far away, positive
    return _base(ctx, record, frame, value, {"all_long_levels": longs, "all_short_levels": shorts},
                 ["Estimated levels, not observed liquidations."], max_age=3.0)


# ---------------------------------------------------------------------------- daily positioning
# Daily readings for Sets that look past the last day, and for studies of what followed: they read the stored daily
# series (Coinalyze, the close of each UTC day), never the hourly one, and only finished days.

def _daily_series(ctx, name: str):
    record = ctx.derivatives()
    if not record or record.get("error"):
        return None, None, SignalResult(ref={}, subject=ctx.subject, status=MISSING,
                                        notes=[(record or {}).get("error") or "No derivatives record."])
    daily = record.get("daily") or {}
    t = daily.get("t") or []
    if not t or not daily.get(name):
        return None, None, SignalResult(ref={}, subject=ctx.subject, status=MISSING,
                                        notes=["No stored daily series for this coin yet."])
    series = pd.to_numeric(pd.Series(daily.get(name), index=pd.to_datetime([int(x) for x in t], unit="s", utc=True)),
                           errors="coerce").sort_index()
    now = pd.Timestamp(ctx.now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    series = series[series.index + pd.Timedelta(days=1) <= now].dropna()      # finished days only
    return record, series, None


def _percentile(value: float, history: pd.Series) -> float | None:
    """Where `value` (the last of `history`) sits among the earlier values (ta_core's rule, 13 Dec 2026: it never
    counts against itself; ties count half; at least 60)."""
    history = history.dropna()
    p = ta_core.percentile_of(value, history.iloc[:-1])
    return None if p is None else round(p, 1)


def _daily_result(ctx, record, series, value, notes):
    last = series.index[-1]
    now = pd.Timestamp(ctx.now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    stale = (now - (last + pd.Timedelta(days=1))).total_seconds() > 3 * 86400
    return SignalResult(
        ref={}, subject=ctx.subject, status=STALE if stale else OK, confirmation=CONFIRMED, value=value,
        observed_at=iso(last), available_at=iso(last + pd.Timedelta(days=1)),
        provenance=[COINALYZE] + [f"markets: {', '.join(record.get('markets') or [])}"],
        notes=list(notes) + (["Newest stored day is more than 3 days old."] if stale else []),
    )


DAILY_PARAMS = {"days": Param(7, "int", 1, 60, doc="days averaged or compared"),
                "lookback": Param(365, "int", 61, 1000, doc="days of history the reading is ranked against")}


@signal(
    id="positioning.funding", version=1, name="Funding rate (daily)", category="positioning",
    output=OBSERVATION, unit="% per funding interval", scope=SCOPE_CRYPTO_ASSET, timeframes=("1D",),
    requires=("derivatives",), params=DAILY_PARAMS,
    calculation=("From the stored daily funding rate of the coin's main perpetual market (the close of each finished UTC "
                 "day): the latest day, the average over the last `days` days, and where that average ranks among every "
                 "`days`-day average in the last `lookback` days (0 to 100). Crowded longs when it ranks 90 or more and "
                 "is positive; crowded shorts when it ranks 10 or less and is negative; otherwise neutral."),
    interpretation=("Funding is what traders betting on a rise pay those betting on a fall (or the other way round when "
                    "negative) to keep their futures open. Unusually high funding means many are betting the same way; "
                    "crowded markets can unwind sharply. It is a reading of positioning, not a forecast."),
    limitations=("One market (the coin's largest stablecoin perpetual on Binance, Bybit or OKX), not every venue. Rates "
                 "are per funding interval, usually 8 hours, as the exchange reports them. History before Angstrom "
                 "collected it was filled in from Coinalyze's daily record."),
)
def positioning_funding(ctx, timeframe, params):
    record, s, failed = _daily_series(ctx, "funding")
    if failed:
        return failed
    days = params["days"]
    if len(s) < days:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{len(s)} days stored."])
    averages = s.rolling(days).mean()
    avg = float(averages.iloc[-1])
    rank = _percentile(avg, averages.iloc[-params["lookback"]:])
    reading = None
    if rank is not None:
        reading = ("crowded longs" if rank >= 90 and avg > 0 else "crowded shorts" if rank <= 10 and avg < 0
                   else "neutral")
    value = {"funding_latest": round(float(s.iloc[-1]), 6), "funding_average": round(avg, 6),
             "average_rank": rank, "reading": reading, "days": days}
    return _daily_result(ctx, record, s, value, ["Reported funding; the crowding reading is a ranking, not a forecast."])


@signal(
    id="positioning.long_short", version=1, name="Long/short account ratio (daily)", category="positioning",
    output=OBSERVATION, unit="longs per short", scope=SCOPE_CRYPTO_ASSET, timeframes=("1D",),
    requires=("derivatives",), params=DAILY_PARAMS,
    calculation=("From the stored daily long/short account ratio (accounts betting on a rise per account betting on a "
                 "fall, the close of each finished UTC day): the latest day, its change over `days` days, and where the "
                 "latest ranks among the last `lookback` days (0 to 100). More longs than usual when it ranks 90 or more; "
                 "more shorts than usual when 10 or less; otherwise usual."),
    interpretation=("Counts accounts, not money: many small accounts betting one way can sit against a few large ones. "
                    "Traders often read an unusually long-heavy crowd as a sign of fragile positioning."),
    limitations=("One exchange's accounts (the market Coinalyze reports a ratio for). History before Angstrom collected "
                 "it was filled in from Coinalyze's daily record."),
)
def positioning_long_short(ctx, timeframe, params):
    record, s, failed = _daily_series(ctx, "ls")
    if failed:
        return failed
    days = params["days"]
    if len(s) <= days:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{len(s)} days stored."])
    latest = float(s.iloc[-1])
    rank = _percentile(latest, s.iloc[-params["lookback"]:])
    reading = None if rank is None else ("more longs than usual" if rank >= 90 else
                                         "more shorts than usual" if rank <= 10 else "usual")
    value = {"ratio_latest": round(latest, 4), "ratio_change": round(latest - float(s.iloc[-1 - days]), 4),
             "ratio_rank": rank, "reading": reading, "days": days}
    return _daily_result(ctx, record, s, value, ["Reported account ratio; the reading is a ranking, not a forecast."])
