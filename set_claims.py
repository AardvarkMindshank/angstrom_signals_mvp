"""
The frozen claim cards of the Set tests' first batch (42 claims, one Holm family, alpha 0.04) and the later batch
(6 claims, alpha 0.01). Sources: the settings-model plan v2.1 (19 Dec 2026, section d), the trader's claim cards and
the quant's review of them (19 Dec), and the Set test plan (docs/research/set_tests_plan_2026-12-21.md: market cost
inside the test, platform costs outside it, break-even B per claim type).

Shared rules (every card):
- Fill: entry at the next candle's open after the Yes close (shares: the 09:30 New York open, so overnight gaps count);
  exit at the close of the horizon's last candle. Every return includes gaps.
- Return: in the trade's direction, after the market cost on entry and on exit (market_cost.daily_cost). Shares enter
  with a market-on-open order (the opening auction), which is what the 0.02% floor prices.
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
MIN_TAIL = 60             # E1: each group needs 60 trades, so its worst 5% holds at least 3 (quant review, 22 Dec 2026)
ONE_POSITION = ("One position at a time per asset and direction: a fresh Yes while the asset's last trade in that "
                "direction is still open is skipped (counted), not traded twice (trader review, 22 Dec 2026).")
SHORTABLE_RULE = ("Crypto shorts count only from the month the coin had a Binance perpetual future (Binance's public "
                  "archive, from Jan 2020): before that most coins could not be shorted by a retail trader (trader "
                  "review, 22 Dec 2026).")
SPELLS_ON = ("B1, B2, B5, B6: Yes and No spells summed over the assets (at least 8 of each), and at least 8 bootstrap "
             "blocks holding a decision date with at least 3 Yes and 3 No assets, since the claim compares Yes with No "
             "on the same date (quant review, 22 Dec 2026). M1: spells of the market's own reading.")
M1_NOTE = ("Published rule (Faber 2007). Its record on the S&P 500 since 2007 is public, and our 11 Dec 2026 studies saw a "
           "similar 200-day rule on the S&P 500 and on Bitcoin, so this is not a blind test of ours. On 2021 to Oct 2024 "
           "it is expected to read Not enough data (too few switches); the window is not stretched to fill it.")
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
           "lag_budget_points": {"shares": 2.0, "crypto": 10.0}, "b_type_short": "variable_hold",
           "p_value_long": "max(p for the smaller worst fall, p for a yearly lag within the budget): both parts must pass"},
    "B1": {"measure": "ret_atr", "comparison": "No decisions of the same assets (each asset's Yes against its own No "
                                                      "decisions, every return first taken over that date's average)", "b_type": "matched"},
    "B2": {"measure": "ret_atr", "tested": "Decisions where Long-term trend (B1) is Yes and Trend agrees (this tests Trend added to Long-term trend; B2 used alone is not tested by this claim)",
           "comparison": "Decisions of the same asset where Long-term trend (B1) is Yes and Trend does not agree (Neutral or the opposite way), every return first taken over that date's average", "b_type": "matched",
           "comparison_4h": "Every coin where Long-term trend (B1) reads Yes at the same 4-hour close, Trend-agrees candles "
                            "included (a conservative comparison; no random draw)"},
    "B5": {"measure": "excess_market", "comparison": "No assets over the same windows (excess over Bitcoin for crypto, "
                                                      "over the S&P 500 index for shares)", "b_type": "relative"},
    "B6": {"measure": "excess_pool_atr", "comparison": "No assets (B6 No) over the same window, each return over the pool's "
                                                        "average in its own daily moves",
           "b_type": "relative"},
    "C1": {"measure": "ret", "comparison": "Every eligible asset on the same date on the same side of its 200-day "
                                           "average (no random draw)", "b_type": "matched"},
    "C2": {"measure": "ret_atr", "comparison": "Every eligible asset on the same date with the same Long-term trend "
                                               "reading (no random draw)",
           "b_type": "matched"},
    "C3": {"measure": "ret_atr", "comparison": "Fresh breakout (C2) episodes with no squeeze in the 10 candles "
                                               "before, measured over C3's own horizon (10 days, crypto 14)",
           "b_type": "matched"},
    "C4": {"measure": "ret_per_opportunity", "parent": "C1 or C2 episodes on the daily chart",
           "trigger": "C4 Yes on the 4-hour chart within the first 12 four-hour candles after the parent's Yes close; "
                      "if it already reads Yes at the parent's entry, entry at the first 4-hour close at or after it",
           "comparison": "The same parent episodes entered at the next daily open", "exit": "both sides exit at the "
           "parent's entry time + 7 days (C2 parents are judged over 7 days here, not C2's own 28); a parent "
           "whose trigger never fires counts as a zero return",
           "b_type": "fewer_trades"},
    "E1": {"measure": "tail5", "population": "C1 and C2 episodes in shares, in the card's direction",
           "comparison": "The same episodes where the Earnings risk Group read Earnings due at entry (the Group's own window, so the test checks the rule members run; past report dates are estimates)",
           "b_type": "risk"},
    "E3": {"measure": "ret_atr", "population": "C2 episodes in the card's direction",
           "comparison": "C2 episodes of the same asset and year on Expanded days (volatility in its top fifth)", "b_type": "matched"},
}

TRIES = {"C1": 3, "C2": 3}
TRIES_CHART = {("B2", "4h"): 2}
# Tries register (22 Dec 2026, development run 2026-12-22_1200_dev):
# - C1, C2 (try 3) and B2 4h (try 2): the matched comparison was the same asset over the same calendar year (B2 4h:
#   month), which is biased under the null (a breakout is likelier in a year the asset rose). Changed to the same date
#   and condition across all eligible assets, known at the signal. A bias shown on development data, not a result
#   we disliked (quant review).
# - B1 and M1: development outcomes were computed in that run; their windows stay 2021-2024 (no extension).
# Tries register (23 Dec 2026, controls 2026-12-23_0713_controls; quant review):
# - B1 and B2: compare each asset's Yes with its own No decisions, every return first taken over that date's average of
#   the No decisions (a pooled same-date comparison let shares that stay strong for years carry random labels: +0.12
#   daily moves; an average over all decisions diluted a real edge: B2 shares coverage 22%).
# - C3 and E3: the same asset and year only (the pooled fallback gave random labels +0.3 daily moves).
# - B6 and B5 shares: not tested in this batch (they pick assets; random labels beat the comparison; they need a
#   same-date asset-shuffle control). Counted as p = 1 in the batch's 42-card Holm step-down.
# - The bias threshold (a random-label mean beyond 0.5 of its spread) was set after seeing the controls.
# - Kappa: crypto 1.0, shares 1.3; per card C2 long crypto 1.1, C2 short shares 1.4, E3 short shares 1.4.
# - B1 shares: a cautious bias accepted (ACCEPTED_BIAS); C2 shares a bias just under the threshold; C1 short crypto
#   coverage 88.5% (target 90%): each said on its card (CARD_NOTES).
COMPARISON_MIN = ("C3 and E3 need at least as many comparison episodes as the episode minimum (20 in the "
                  "confirmation window), or read Not enough data.")
SHARE_EXCLUDE = {   # today's ticker belongs to another company than the 4 Jan 2016 S&P 500 member (quant review)
    "SE": "Sea Ltd since 2017, not Spectra Energy", "HWM": "Howmet (2020), not Alcoa (2016 member)",
    "IR": "Ingersoll Rand (2020 merger), not the 2016 member", "ADT": "ADT (relisted 2018), not the 2016 ADT",
    "FOXA": "Fox Corp (2019), not 21st Century Fox", "PARA": "Paramount, no history before 2021 under this ticker"}
SURVIVORSHIP = ("Share prices exist only for members still trading: about 40 of the 4 Jan 2016 S&P 500 members that "
                "were later taken over or delisted are missing, which flatters long results and hurts shorts.")
ATR_FLOOR = 0.003         # signal days with a daily move under 0.3% of price are left out (stale prices; quant review)

# Bootstrap blocks in calendar time (quant fix 1): at least twice the horizon in days, converted to decision rows by
# the card's spacing; every card must have at least MIN_BLOCKS blocks in the confirmation window (checked on
# development data first). The docstring's "clustered by week" means blocks of whole calendar weeks.
BLOCK_RULE = {"days": "max(14, 2 x horizon in calendar days)", "unit": "whole calendar weeks", "min_blocks": 8,
              "m1_weeks": 13, "below_min": "Not enough data (the bootstrap can't be trusted with fewer blocks)"}
# kappa is set in this harness, not borrowed: the smallest value (from 1.0 in steps of 0.1) at which the random-Yes
# control passes no more than 5% of the time on development data, per market. The rule is frozen; the value it gives is
# written into the tries register before any confirmation result.
KAPPA_RULE = {"start": 1.0, "step": 0.1, "max_false_pass": 0.05, "on": "development data, per market",
              "per_card": "then a card with at least card_min_runs random runs whose own false-pass rate at its "
                          "market's kappa is above max_false_pass gets its own larger kappa (23 Dec 2026)",
              "card_min_runs": 100, "max_bias_sd": 0.5,
              "bias": "a card whose random-label estimates centre more than max_bias_sd of their spread away from zero "
                      "has a biased comparison: it gets no kappa of its own and stops the freeze until fixed"}

# Must-pass cases (19 Dec cards): labels only, checked before any outcome is computed. Dates before 2013 need the
# longer S&P 500 history (data/markets/sp500tr, from 1988).
MUST_PASS = {
    "M1": ["Shares: the S&P 500 reads No (long) by the end of 2008 and Yes again by the end of 2009",
           "Positive control: holding the S&P 500 only while M1 says Yes cuts its worst fall over 1988-2020"],
    "B1": ["The S&P 500 index reads No by late 2008 and Yes by late 2009"],
    "C1": ["Mostly No on the 2008 bear-market bounces (S&P 500 below its 200-day average)",
           "Mostly No on the 2022 bear-market bounces (labels only)"],
    "E3": ["The S&P 500 reads Expanded in March 2020, June 2022 and 1-15 August 2024 (labels only; before the "
           "hold-out)"],
}

# The +-20% check (quant fix 5): every numeric threshold that moves, listed per card before freezing.
SPECIAL_SHIFTS = {
    ("atr_pct_percentile", 80.0): [76.0, 84.0],       # E3 / Expanded: the tail share moves (16% and 24%)
}


def _numbers(node, path=""):
    """Every numeric comparison value and numeric signal parameter in a Set document, with its path."""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else k
            if k in ("gte", "lte", "gt", "lt") and isinstance(v, (int, float)) and not isinstance(v, bool):
                out.append((p, node.get("field"), float(v)))
            elif k == "params" and isinstance(v, dict):
                for pk, pv in v.items():
                    try:
                        out.append((f"{p}.{pk}", pk, float(pv)))
                    except (TypeError, ValueError):
                        pass
            else:
                out += _numbers(v, p)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out += _numbers(v, f"{path}[{i}]")
    return out


def shifts_for(card: dict) -> list[dict]:
    """Each threshold of the card's Set and its two shifted values (lookbacks rounded; zero stays zero)."""
    import provided
    doc = provided.sets()[card["set"]]
    seen, out = set(), []
    for path, field, v in _numbers(doc):
        if v == 0 or path in seen:
            continue
        seen.add(path)
        special = SPECIAL_SHIFTS.get((field, v))
        if special:
            lo, hi = special
        elif "params" in path:
            lo, hi = round(v * (1 - THRESHOLD_SHIFT)), round(v * (1 + THRESHOLD_SHIFT))
        else:
            lo, hi = round(v * (1 - THRESHOLD_SHIFT), 4), round(v * (1 + THRESHOLD_SHIFT), 4)
        out.append({"path": path, "field": field, "value": v, "shifted": [lo, hi]})
    if card["set"] == "pv:C4" and card["chart"] == "4h":
        out.append({"path": "trigger_window", "field": "four-hour candles", "value": 12, "shifted": [10, 14]})
    if card["set"] == "pv:C4" and card["chart"] == "1D":
        out.append({"path": "trigger_window", "field": "days", "value": 2, "shifted": [1, 3]})
    if card["set"] in ("pv:M1", "pv:B1"):       # inside momentum.twelve_month@2: a harness parameter, not a Set field
        out.append({"path": "momentum.twelve_month: average", "field": "months", "value": 10, "shifted": [8, 12]})
        out.append({"path": "momentum.twelve_month: momentum", "field": "months", "value": 12, "shifted": [10, 14]})
    return out   # second attempts at ideas that failed before on the same data (tries register)


def _cards():
    first, later = [], []

    def add(lst, s, chart, direction, market, note=None):
        shares, crypto = H[s] if H[s] else (None, None)
        lst.append({"id": f"{s}|{chart}|{direction}|{market}", "set": f"pv:{s}", "chart": chart,
                    "direction": direction, "market": market,
                    "horizon": None if H[s] is None else (shares if market == "shares" else crypto),
                    "horizon_unit": "candles" if chart != "1D" else ("trading days" if market == "shares"
                                                                     else "calendar days"),
                    "decision_every": DECISION_EVERY.get(s), "try": TRIES_CHART.get((s, chart), TRIES.get(s, 1) if chart == "1D" else 1),
                    **{k: v for k, v in SPEC[s].items()}, **({"note": note} if note else {})})

    for d in ("long", "short"):
        for m in ("crypto", "shares"):
            for s in ("M1", "B1", "B2", "B5", "B6", "C1", "C2", "C3", "E3"):
                add(first, s, "1D", d, m)
        add(first, "B2", "4h", d, "crypto", "10 four-hour candles; comparison: every B1-Yes entry at the same UTC hour and month")
        add(first, "C4", "4h", d, "crypto")
        add(first, "E1", "1D", d, "shares")
        add(later, "B2", "1h", d, "crypto", "10 one-hour candles; comparison: every entry at the same UTC hour")
        for m in ("crypto", "shares"):
            add(later, "C4", "1D", d, m, "trigger on the daily chart within 2 days of the parent's Yes")
    for c in first + later:
        if c["set"] == "pv:B2" and c["chart"] != "1D":
            c["horizon"], c["comparison"] = 10, c.pop("comparison_4h")
        c.pop("comparison_4h", None)
        if c["set"] == "pv:C4" and c["chart"] == "4h":
            c["horizon"], c["horizon_unit"] = 7, "calendar days (42 four-hour candles)"
        if c["set"] == "pv:C4" and c["chart"] == "1D":
            c["exit"] = ("both sides exit at the parent's entry + " + ("5 trading days" if c["market"] == "shares"
                         else "7 days") + "; a parent whose trigger never fires counts as a zero return")
        if c["set"] == "pv:M1":
            c["note"] = M1_NOTE
        c["shifts"] = shifts_for(c)
        c["must_pass"] = MUST_PASS.get(c["set"][3:], [])
    return first, later


FIRST, LATER = _cards()


# Cards not tested in this batch (23 Dec 2026, quant review): with random labels, Near its 52-week high in shares beat
# its comparison by 0.35 daily moves (lasting strength of the 2016 list's shares), so its comparison is biased; it
# needs a control that shuffles assets on the same date. Counted as p = 1 in the batch's Holm step-down.
NOT_TESTED = {("pv:B6", "shares"): "not tested in this batch: with random labels its comparison came out biased "
                                   "(+0.35 daily moves), so it needs a different control",
              ("pv:B5", "shares"): "not tested in this batch: with random labels its comparison came out biased "
                                   "(+0.6% a trade), so it needs a different control"}
# Biases the controls found against the Set (cautious: they make a pass harder), accepted with a note (quant review).
# Only a negative bias can be listed; any other biased card stops the freeze.
ACCEPTED_BIAS = {"B1|1D|long|shares": -0.060, "B1|1D|short|shares": -0.068}
CARD_NOTES = {
    "B1|1D|long|shares": "With random labels this comparison came out about 0.06 daily moves against the Set, so B "
                         "here reads a little low and a No edge may hide a small real edge.",
    "B1|1D|short|shares": "With random labels this comparison came out about 0.07 daily moves against the Set, so B "
                          "here reads a little low and a No edge may hide a small real edge.",
    "C2|1D|long|shares": "With random labels this comparison leaned slightly towards the Set (just under the bias "
                         "limit): shares that stay strong carry some of it.",
    "C2|1D|short|shares": "With random labels this comparison leaned slightly towards the Set (just under the bias "
                          "limit): shares that stay weak carry some of it.",
    "C1|1D|short|crypto": "The planted-edge control covered the true edge in 88.5% of runs (target 90%).",
}

# Cards whose thresholds are not moved 20% (23 Dec 2026, quant review: said here, not skipped silently). E1's two
# thresholds are whole days around a report (8-12 days before, 0.8-1.2 days after rounds back to 1), and the shift run
# has no earnings-date answers; the 4-hour Trend cards have no hourly shift run. Their verdict rests on Holm and the
# sub-periods, and their cards say so.
SHIFT_EXEMPT = {("pv:E1", "1D"): "thresholds not moved: whole days around earnings reports, no shifted earnings answers",
                ("pv:B2", "4h"): "thresholds not moved: no shifted four-hour answers",
                # quant review before confirm (24 Dec 2026): B5's thresholds are the sign of the 6-month change
                # (+-0.0001), so 20% either way is the same threshold; the 6-month window itself is not moved
                ("pv:B5", "1D"): "thresholds not moved: the threshold is the sign of the 6-month change, so moving it 20% changes nothing"}

VERDICT_RULE = ("Holds (the edge test passes) only when all of these hold: enough data by the card's minimums; Holm's "
                "step-down at the batch's alpha passes, counted over every card in the batch, Not enough data "
                "included as p = 1; the same sign in each of the three sub-periods; and the same sign with each "
                "threshold moved 20% either way (M1 long: the worst fall smaller and the yearly lag within its budget "
                "in each; a shift that should have run and has no answers counts as failing; the cards in SHIFT_EXEMPT are not moved, and say so; the cards in NOT_TESTED stay in the batch and count as p = 1). Otherwise: No edge, or Not enough data. The risk question, a second family with its own "
                "Holm step-down at the same alpha (22 Dec 2026): on every trade card, the 5th percentile of the Set's "
                "trades minus the comparison's (in the card's units; at least 60 trades a side), Cuts losses only with "
                "the same sign in each sub-period and with each threshold moved.")


def frozen_body(cards: list[dict]) -> dict:
    """Everything that decides a result (quant fix 6): the cards, the shared rules, the market cost model, the
    block rule and kappa, and the provided Set documents they test."""
    import market_cost
    import provided
    sets = sorted({c["set"] for c in cards})
    return {"cards": cards,
            "shared": {"alpha_first": ALPHA_FIRST, "alpha_later": ALPHA_LATER, "gap": GAP,
                       "min_episodes": MIN_EPISODES, "min_episodes_confirm": MIN_EPISODES_CONFIRM,
                       "min_spells": MIN_SPELLS, "subperiods": SUBPERIODS, "subperiods_hourly": SUBPERIODS_HOURLY,
                       "threshold_shift": THRESHOLD_SHIFT, "dev_daily": DEV_DAILY, "confirm_daily": CONFIRM_DAILY,
                       "dev_hourly": DEV_HOURLY, "confirm_hourly": CONFIRM_HOURLY, "block_rule": BLOCK_RULE,
                       "kappa_rule": KAPPA_RULE, "random_draws": "none: comparisons use every eligible day",
                       "min_tail": MIN_TAIL, "one_position": ONE_POSITION, "spells_on": SPELLS_ON,
                       "shortable": SHORTABLE_RULE, "comparison_min": COMPARISON_MIN,
                       "share_exclude": SHARE_EXCLUDE, "survivorship": SURVIVORSHIP, "atr_floor": ATR_FLOOR,
                       "verdict": VERDICT_RULE,
                       "shift_exempt": {f"{k[0]} {k[1]}": v for k, v in SHIFT_EXEMPT.items()},
                       "not_tested": {f"{k[0]} {k[1]}": v for k, v in NOT_TESTED.items()},
                       "accepted_bias": ACCEPTED_BIAS, "card_notes": CARD_NOTES},
            "market_cost": market_cost.params(),
            "set_documents": {k: provided.sets()[k] for k in sets}}


def freeze(cards: list[dict]) -> dict:
    body = json.dumps(frozen_body(cards), sort_keys=True, ensure_ascii=False, default=str)
    return {"cards": cards, "sha256": hashlib.sha256(body.encode()).hexdigest()}
