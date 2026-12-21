"""
The frozen claim cards of the Set tests' first batch (42 claims, one Holm family, alpha 0.04) and the later batch
(6 claims, alpha 0.01). Sources: the settings-model plan v2.1 (19 Dec 2026, section d), the trader's claim cards and
the quant's review of them (19 Dec), and the Set test plan (docs/research/set_tests_plan_2026-12-21.md: market cost
inside the test, platform costs outside it, break-even B per claim type).

Shared rules (every card):
- Fill: entry at the next candle's open after the Yes close (shares: the 09:30 New York open, so overnight gaps count);
  exit at the close of the horizon's last candle. Every return includes gaps.
- Return: in the trade's direction, after the market cost on entry and on exit (market_cost.daily_cost).
- Horizon: trading days for shares, calendar days for crypto (crypto trades every day).
- Event Sets (C, E): one episode per fresh Yes (a Yes after at least 5 No closes); an episode ends after 5 No closes.
  State Sets (M1, B): one decision every DECISION_EVERY candles, not overlapping; the effective sample is the number of
  Yes and No spells.
- Minimum for a verdict, fixed now: event Sets 50 episodes per market, at least 20 in the confirmation window; state
  Sets 8 Yes spells and 8 No spells per market in the confirmation window. Below that: Not enough data.
- Statistic: the mean of (Set outcome - comparison outcome), pooled by calendar date across assets, one-sided, with a
  block bootstrap clustered by week (research_stats.studentised_test). A verdict also needs the same sign in each of
  the three sub-periods of the confirmation window, and when each numeric threshold in the Set is moved 20% either way.
- Windows: daily, development to 31 Dec 2020, confirmation 1 Jan 2021 to 29 Oct 2024 (looked at once); crypto hourly,
  development 2021-22, confirmation 1 Jan 2023 to 29 Oct 2024. Nothing from 30 Oct 2024 on is ever read.
- Universes: crypto, the frozen monthly research coin list (top 100 at each month's start, dead coins kept);
  shares, the 200-share sample of the S&P 500 as it stood on 4 Jan 2016 (survivorship from before 2016 stated).
- Break-even B (plan section 3): by the card's b_type. The platform verdicts are arithmetic on the stored trade list.

Freeze: freeze() returns the cards with a sha256; the hash and the date go into the tries register before any
confirmation-window outcome is computed. A card changed after that is a new try.
"""

from __future__ import annotations

import hashlib
import json

ALPHA_FIRST = 0.04
ALPHA_LATER = 0.01
GAP = 5                      # No closes before a fresh Yes; and after which an episode ends
MIN_EPISODES = 50
MIN_EPISODES_CONFIRM = 20
MIN_SPELLS = 8
SUBPERIODS = (("2021-01-01", "2022-04-30"), ("2022-05-01", "2023-08-31"), ("2023-09-01", "2024-10-29"))
SUBPERIODS_HOURLY = (("2023-01-01", "2023-08-31"), ("2023-09-01", "2024-03-31"), ("2024-04-01", "2024-10-29"))
THRESHOLD_SHIFT = 0.20

DEV_DAILY = ("2013-01-01", "2020-12-31")
CONFIRM_DAILY = ("2021-01-01", "2024-10-29")
DEV_HOURLY = ("2021-01-01", "2022-12-31")
CONFIRM_HOURLY = ("2023-01-01", "2024-10-29")

# Horizons (candles): (shares, crypto). Crypto in calendar days for daily cards.
H = {"M1": None, "B1": (20, 28), "B2": (10, 14), "B5": (60, 84), "B6": (60, 84), "C1": (5, 7), "C2": (20, 28),
     "C3": (10, 14), "C4": (5, 7), "E1": (10, None), "E3": (20, 28)}
DECISION_EVERY = {"B1": 21, "B2": 10, "B5": 60, "B6": 60}     # trading days, never shorter than the horizon for
                                                               # B5/B6 (crypto: x 7/5, so 84)

# What each card compares with, and how its break-even B is defined (plan v2, section 3)
SPEC = {
    "M1": {"measure": "drawdown_and_lag", "b_type": "lag_budget",
           "long": "Hold the market pool (equal weight; crypto: the research list's coins of the month; shares: the "
                   "share sample) only while Yes, cash (earning nothing) while No, switching at the next open after a "
                   "month-end; against holding the pool throughout. Passes when the worst fall is smaller (bootstrap) "
                   "and the yearly return is no more than 2 points (shares) or 10 points (crypto) below.",
           "short": "Short the market pool only while Yes (the short reading), cash otherwise; against cash. Passes "
                    "when its mean monthly return after market cost is above zero.",
           "pool_rules": "Equal weight, rebalanced at each switch; a delisted coin exits at its last traded price; "
                         "cash earns nothing on both sides",
           "lag_budget_points": {"shares": 2.0, "crypto": 10.0}, "b_type_short": "variable_hold"},
    "B1": {"measure": "ret_atr", "comparison": "No decisions of the same assets", "b_type": "matched"},
    "B2": {"measure": "ret_atr", "tested": "Decisions where Long-term trend (B1) is Yes and Trend agrees (this tests Trend added to Long-term trend; B2 used alone is not tested by this claim)",
           "comparison": "Decisions where Long-term trend (B1) is Yes and Trend does not agree (Neutral or the opposite way)", "b_type": "matched",
           "comparison_4h": "Random entries at the same time of day (UTC hour) on the same coins and dates"},
    "B5": {"measure": "excess_market", "comparison": "No assets over the same windows (excess over Bitcoin for crypto, "
                                                      "over the S&P 500 index for shares)", "b_type": "relative"},
    "B6": {"measure": "excess_pool_atr", "comparison": "No assets (B6 No) over the same window, each return over the pool's "
                                                        "average in its own daily moves",
           "b_type": "relative"},
    "C1": {"measure": "ret", "comparison": "Random entry days of the same asset on the same side of its 200-day "
                                           "average, same year", "b_type": "matched"},
    "C2": {"measure": "ret_atr", "comparison": "Random days of the same asset with the same Long-term trend reading",
           "b_type": "matched"},
    "C3": {"measure": "ret_atr", "comparison": "Fresh breakout (C2) episodes with no squeeze in the 10 candles "
                                               "before, measured over C3's own horizon (10 days, crypto 14)",
           "b_type": "matched"},
    "C4": {"measure": "ret_per_opportunity", "parent": "C1 or C2 episodes on the daily chart",
           "trigger": "C4 Yes on the 4-hour chart within the first 12 four-hour candles after the parent's Yes close",
           "comparison": "The same parent episodes entered at the next daily open", "exit": "both sides exit at the "
           "parent's entry time + 7 days (C2 parents are judged over 7 days here, not C2's own 28); a parent "
           "whose trigger never fires counts as a zero return",
           "b_type": "fewer_trades"},
    "E1": {"measure": "tail5", "population": "C1 and C2 episodes in shares, in the card's direction",
           "comparison": "The same episodes where the Earnings risk Group read Earnings due at entry (the Group's own window, so the test checks the rule members run; past report dates are estimates)",
           "b_type": "risk"},
    "E3": {"measure": "ret_atr", "population": "C2 episodes in the card's direction",
           "comparison": "C2 episodes on Expanded days (volatility in its top fifth)", "b_type": "matched"},
}

TRIES = {"C1": 2, "C2": 2}   # second attempts at ideas that failed before on the same data (tries register)


def _cards():
    first, later = [], []

    def add(lst, s, chart, direction, market, note=None):
        shares, crypto = H[s] if H[s] else (None, None)
        lst.append({"id": f"{s}|{chart}|{direction}|{market}", "set": f"pv:{s}", "chart": chart,
                    "direction": direction, "market": market,
                    "horizon": None if H[s] is None else (shares if market == "shares" else crypto),
                    "horizon_unit": "candles" if chart != "1D" else ("trading days" if market == "shares"
                                                                     else "calendar days"),
                    "decision_every": DECISION_EVERY.get(s), "try": TRIES.get(s, 1),
                    **{k: v for k, v in SPEC[s].items()}, **({"note": note} if note else {})})

    for d in ("long", "short"):
        for m in ("crypto", "shares"):
            for s in ("M1", "B1", "B2", "B5", "B6", "C1", "C2", "C3", "E3"):
                add(first, s, "1D", d, m)
        add(first, "B2", "4h", d, "crypto", "10 four-hour candles; comparison: random entries at the same UTC hour")
        add(first, "C4", "4h", d, "crypto")
        add(first, "E1", "1D", d, "shares")
        add(later, "B2", "1h", d, "crypto", "10 one-hour candles; comparison: random entries at the same UTC hour")
        for m in ("crypto", "shares"):
            add(later, "C4", "1D", d, m, "trigger on the daily chart within 2 days of the parent's Yes")
    for c in first + later:
        if c["set"] == "pv:B2" and c["chart"] != "1D":
            c["horizon"], c["comparison"] = 10, c.pop("comparison_4h")
        c.pop("comparison_4h", None)
        if c["set"] == "pv:C4" and c["chart"] == "4h":
            c["horizon"], c["horizon_unit"] = 7, "calendar days (42 four-hour candles)"
    return first, later


FIRST, LATER = _cards()


def freeze(cards: list[dict]) -> dict:
    body = json.dumps(cards, sort_keys=True, ensure_ascii=False)
    return {"cards": cards, "sha256": hashlib.sha256(body.encode()).hexdigest()}
