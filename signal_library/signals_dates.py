"""Phase 5 C1 (approved by Angus, 15-16 Dec 2026): days to the next scheduled central-bank rate decision for this
asset. Rules: docs/research/phase5_rules_brief_2026-12-14.md section 4 (C1), cleared by the trader and quant reviewers.

Scope: the Fed for every asset, plus the bank of each currency the asset trades in (a pair's two banks, a share
listed abroad its home bank). The table (data/central_bank_decisions.json, read by central_banks.py) holds each bank's
scheduled days; a move counts only from the day it was public; a bank whose next date is not yet published makes the
answer Unknown, since that date could be sooner.
"""

from __future__ import annotations

import central_banks

from .core import CONFIRMED, INSUFFICIENT, OBSERVATION, OK, SCOPE_ASSET, SignalResult, iso, signal
from .signals_basic import bar_times, closed_candles

SOURCE = "Central banks' own meeting calendars (data/central_bank_decisions.json)"


# 18 Dec 2026: version 2 counts from the current day in the market's own time zone, not from the last daily close
# (version 1 said a decision was tomorrow on the decision day itself, before the next close). Version 1 is removed:
# nothing saved used it (database check, 18 Dec 2026).
@signal(id="dates.rate_decision", version=2, name="Next rate decision", category="regime", output=OBSERVATION,
        unit="days", scope=SCOPE_ASSET, timeframes=("1D",), requires=("clock",),
        calculation=("Calendar days from today (the New York day for US shares, the exchange's day for shares "
                     "listed abroad, the UTC day for crypto, forex and commodities) to the next scheduled rate decision of the banks "
                     "that set this asset's interest rates: the Fed for every asset, plus the central bank of each "
                     "currency the asset trades in (a currency pair's two banks; a share listed abroad, its home "
                     "bank). 0 = a decision today. Dates are each bank's published schedule; a "
                     "meeting moved later counts only from the day the move was announced; unscheduled meetings "
                     "don't count. Unknown when a bank in scope has not yet published its next date."),
        interpretation=("How close the next scheduled interest-rate decision is for this asset. Prices, and currency "
                        "pairs most of all, can move sharply on the day. It says nothing about what the bank will "
                        "decide."),
        limitations=("Unscheduled (emergency) meetings are not included: they cannot be known ahead. A currency with no "
                     "bank in the table (the Chinese yuan) counts the Fed only."))
def rate_decision(ctx, timeframe, params):
    from .signals_tides import market_today

    day = market_today(ctx).date()
    kind = "crypto" if ctx.kind == "crypto" else "equity"
    answer = central_banks.days_to_decision(str(ctx.asset_id), day, kind, during_day=True)
    names = [central_banks.name(b) for b in answer["banks"]]
    notes = []
    if answer["no_bank"]:
        notes.append(f"No central bank calendar for {', '.join(answer['no_bank'])}: the Fed only.")
    if answer["days"] is None:
        known = (f"{', '.join(names)} in {(answer['date'] - day).days} days; " if answer["date"] else "")
        why = "; ".join(f"{central_banks.name(p['bank'])}: {p['unknown']}" for p in answer["parts"] if p["unknown"])
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{known}{why}."] + notes)
    # no date field: the replay integrity check refuses any date after the cutoff, and a scheduled day is one
    value = {"days_to_decision": answer["days"], "banks": ", ".join(names), "both_same_day": len(names) > 1}
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                        observed_at=iso(ctx.now), available_at=iso(ctx.now),
                        evidence={"banks_in_scope": central_banks.banks_for(str(ctx.asset_id), kind)},
                        provenance=[SOURCE], notes=notes)


# ---- 📅 Earnings (phase 5 C2, 16 Dec 2026): rules in docs/research/phase5_c2_earnings_plan_2026-12-16.md (cleared by
# the trader and quant reviewers). Before the live recorder (14 Dec 2026) the next report is estimated from the SEC
# history as it was known on the day; from then on Yahoo's date as recorded that day.
@signal(id="dates.earnings", version=1, name="Earnings", category="company", output=OBSERVATION, unit="days",
        scope=SCOPE_ASSET, timeframes=("1D",), requires=("candles",),
        calculation=("Calendar days from the last closed daily candle to the first session that carries the next "
                     "earnings report's reaction (a report after the close counts to the next trading day, so a "
                     "Friday evening report counts to Monday; before the open or at an unknown time, to the report "
                     "day), and days since the last report's reaction (0 = the reaction day). Before 14 Dec 2026 the "
                     "next date is estimated as last year's same-quarter report + 364 days (SEC 8-K filings), and a "
                     "report counts as known only once it was filed; from 14 Dec 2026 the date the company or Yahoo "
                     "shows that day (confirmed or estimated). US shares in the S&P 500."),
        interpretation=("How close the next earnings report is. A report can move the price well past a stop "
                        "overnight. Overdue means the report is late against last year's timing: it could come any "
                        "day, which is the highest risk of a gap, not an absence of risk."),
        limitations=("Estimated dates are typically within a week of the actual one. Shares outside the S&P 500, "
                     "funds, crypto, forex and commodities have no answer."))
def earnings(ctx, timeframe, params):
    return _earnings(ctx, timeframe, rules=1)


def _earnings(ctx, timeframe, rules: int):
    import earnings_dates
    from .replay import ReplayContext

    if ctx.kind != "equity" or str(ctx.asset_id).upper().endswith(("=X", "=F")) or str(ctx.asset_id).startswith("^"):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["Earnings dates cover US shares in the S&P 500 only."])
    frame, loaded, problem = closed_candles(ctx, timeframe, 1)
    if problem:
        return problem
    stamp = frame.index[-1]
    day = (stamp.tz_convert("UTC") if stamp.tzinfo else stamp).date()     # daily candles carry their date at 00:00 UTC
    # live (the service and the funnel runner, not a replay): also the twice-daily SEC reads and Yahoo's recorded dates
    # (from the database); replays, studies, Set histories and certification read the SEC file alone
    live = earnings_dates.LIVE and not isinstance(ctx, ReplayContext)
    a = earnings_dates.answer(str(ctx.asset_id), day, earnings_dates.live_row(str(ctx.asset_id), day) if live else None,
                              live=live, rules=rules, end_of_day=True)
    if "unknown" in a:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                            notes=[f"No earnings date: {a['unknown']}."])
    value = {"days_to_report": a["days_to_report"], "days_since_report": a["days_since_report"],
             "report_time": a["report_time"], "estimated": a["estimated"], "overdue": a["overdue"]}
    notes = ["Earnings due any day: later than last year's timing, date not confirmed."] if a["overdue"] else []
    if rules >= 2:
        value["checked"] = a["checked"]
        if not a["checked"]:
            notes.append("The SEC filings for this share could not be read today: whether it has reported is not "
                         "checked, and days since the last report is unknown.")
    observed, available = bar_times(ctx, loaded, timeframe, stamp)
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                        observed_at=observed, available_at=available,
                        provenance=["SEC 8-K item 2.02 filings; from 14 Dec 2026 the recorded next-report dates"],
                        notes=notes)


@signal(id="dates.earnings", version=2, name="Earnings", category="company", output=OBSERVATION, unit="days",
        scope=SCOPE_ASSET, timeframes=("1D",), requires=("candles",),
        calculation=("Version 2 (16 Dec 2026): as version 1, but the SEC report history is kept current by two reads a "
                     "weekday, a confirmed date is kept through its own reaction day (never \"due any day\" on the "
                     "day it lands), and when the share's SEC read failed, days since the last report is unknown "
                     "and an overdue answer says it couldn't be checked. "
                     "Calendar days from the last closed daily candle to the first session that carries the next "
                     "earnings report's reaction (a report after the close counts to the next trading day, so a "
                     "Friday evening report counts to Monday; before the open or at an unknown time, to the report "
                     "day), and days since the last report's reaction (0 = the reaction day). Before 14 Dec 2026 the "
                     "next date is estimated as last year's same-quarter report + 364 days (SEC 8-K filings), and a "
                     "report counts as known only once it was filed; from 14 Dec 2026 the date the company or Yahoo "
                     "shows that day (confirmed or estimated). US shares in the S&P 500."),
        interpretation=("How close the next earnings report is. A report can move the price well past a stop "
                        "overnight. Overdue means the report is late against last year's timing: it could come any "
                        "day, which is the highest risk of a gap, not an absence of risk."),
        limitations=("Estimated dates are typically within a week of the actual one. Shares outside the S&P 500, "
                     "funds, crypto, forex and commodities have no answer."))
def earnings_v2(ctx, timeframe, params):
    return _earnings(ctx, timeframe, rules=2)
