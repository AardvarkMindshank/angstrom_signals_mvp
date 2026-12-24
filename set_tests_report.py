"""
The Set tests in plain words: one line per card from set_tests.py's results (results_<window>_cards.json).

    python set_tests_report.py RESULTS_JSON OUT_MD

Columns: the Set's name, market and side; trades when it said Yes and the comparison's; the average result per trade
of each (after the market's own spread); the gap and whether it could be chance; the worst 5% of trades of each; and
the verdicts on return and on losses. Development results are labelled as such: they are not proof.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _pct(v, digits=2) -> str:
    return "" if v is None else f"{v * 100:+.{digits}f}%"


def _p(v) -> str:
    if v is None:
        return ""
    return "very unlikely chance" if v < 0.01 else "unlikely chance" if v < 0.05 else "could be chance"


# Withdrawn at the results review of the confirmation run (quant and trader reviews, 24 Dec 2026; tries register):
# C4 counts a missed trigger as a zero return, so 92% of its "trades" are 0.0 and its worst 5% is 0 by construction.
WITHDRAWN_LOSSES = {("C4", "4h"): "Losses test not valid for this card: about 92% of opportunities had no trade, "
                                  "counted as zero (withdrawn at the results review)"}


def main(src: str, out: str) -> int:
    import provided
    import set_claims as SC
    sets = provided.sets()
    rows = json.loads(Path(src).read_text())
    dev = "_dev" in str(Path(src).resolve())       # the file or its results folder
    lines = [f"# Set tests, {'development years (not proof): shares 2013-2020, crypto 2018-2020' if dev else 'final window, 1 Jan 2021 to 29 Oct 2024'}", "",
             "Each Set is tested alone (not funnels, stops, exits or sizing). Results are per trade after the market's own "
             "spread, before platform costs; small shares results would turn negative after a platform's costs.", "",
             "- **Difference** is the tested one: Yes against the comparison on the same dates. \"moves\" are multiples "
             "of the asset's usual daily move (ATR): -4.3 moves is a loss of 4.3 usual days' moves, not a percent.",
             "- **Averages** are of all trades, not like for like: a few big rallies on other dates can make them "
             "disagree with the Difference. Read the Difference.",
             "- **Comparison** counts for dips and breakouts are asset-days, not trades.",
             "- Crypto shorts count only from the month a coin could be shorted on Binance futures (mostly 2020).",
             *([] if dev else [
             "- Four-hour cards (4h) cover 1 Jan 2023 to 29 Oct 2024 only: hourly data starts later.",
             "- **95% low** is the lower end of the Difference's 95% range: when it is below zero, no edge is shown.",
             "- Market filters (M1) need at least 8 market phases; 2021-2024 had 1 to 5, so this window is too short "
             "to test them: their numbers are not shown.",
             "- Thresholds not moved 20% either way (and said so): B5 daily (its threshold is the sign of the 6-month "
             "change; its 6-month window was not moved either), B2 4h (no shifted four-hour answers), E1 (whole days "
             "around earnings reports).",
             "- B5's Difference is the excess over Bitcoin or the S&P 500; its Averages are the plain trades.",
             "- The shares list was fixed in January 2016, so it leaves out companies that later failed (survivorship).",
             "- C4 fires on only about 1 opportunity in 12; its Trades show times it fired, and its Averages are per "
             "opportunity (a missed trigger counts as zero)."]),
             "- \"Did not pass the bar for testing many Sets\": looked unlikely to be chance alone, but not once "
             "42 tests are allowed for." + (" Shares controls later set a stricter bar (x1.4) than used here." if dev else ""), "",
             "| Set | Market | Side | Trades Yes / comparison | Average Yes | Average comparison | Difference | 95% low | "
             "Worst 5% Yes / comparison | Return verdict | Losses verdict |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    num = lambda v: "" if v is None else str(v)
    for r in rows:
        s, chart, side, market = r["id"].split("|")
        e, k = r.get("edge") or {}, r.get("risk") or {}
        meta = sets.get(f"pv:{s}", {})
        name = ((meta.get("short_name") if side == "short" else None) or meta.get("name", s)) + ("" if chart == "1D" else f" ({chart})")
        trades = "" if r.get("n_set") is None and r.get("n_cmp") is None else f"{num(r.get('n_set'))} / {num(r.get('n_cmp'))}"
        if r.get("triggered") is not None and r.get("n_cmp"):          # C4: the times it fired, out of the opportunities
            trades = f"{round(r['triggered'] * r['n_cmp'])} fired / {r['n_cmp']}"
        measure = SC.SPEC.get(s, {}).get("measure", "ret")
        atr = measure in ("ret_atr", "excess_pool_atr")
        verdict = r.get("verdict") or r.get("status", "")
        loss_verdict = k.get("verdict", "")
        low = ""
        if s == "M1" and e.get("estimate_dd_saving") is not None:      # a market filter: worst fall and yearly return
            dd = e["estimate_dd_saving"] * 100
            gap = ("" if verdict == "Not enough data" else      # too few market phases: a number would be read as a result
                   f"worst fall {abs(dd):.0f} points {'smaller' if dd >= 0 else 'larger'}; yearly return "
                   f"{-e.get('estimate_lag', 0) * 100:+.1f} points")
            worst = ""
        elif s == "E1" and e.get("estimate") is not None:              # a losses claim: it goes in the losses columns
            gap = ""
            worst = f"{_pct(e.get('tail5_set'), 1)} / {_pct(e.get('tail5_due'), 1)} (earnings due)"
            loss_verdict = ("Cuts losses" if verdict == "Edge" else
                            "No difference shown (unlikely to be chance alone, but not once 42 tests are allowed for)"
                            if (e.get("p") or 1) < 0.05 else f"No difference in losses ({_p(e.get('p'))})")
            verdict = ""
        else:
            gap = ("" if e.get("estimate") is None else
                   f"{e['estimate']:+.2f} moves ({_p(e.get('p'))})" if atr else f"{_pct(e['estimate'])} ({_p(e.get('p'))})")
            low = ("" if e.get("low95") is None else f"{e['low95']:+.2f} moves" if atr else _pct(e["low95"]))
            worst = ("" if k.get("tail5_set") is None else
                     f"{k['tail5_set']:+.2f} / {k['tail5_cmp']:+.2f} moves" if atr else
                     f"{_pct(k.get('tail5_set'), 1)} / {_pct(k.get('tail5_cmp'), 1)}")
        if (s, chart) in WITHDRAWN_LOSSES:
            loss_verdict, worst = WITHDRAWN_LOSSES[(s, chart)], ""
        if s == "M1" and verdict == "Not enough data":
            r = {**r, "why": "this window is too short to test it: fewer than 8 market phases"}
        if verdict == "No edge" and (e.get("p") or 1) < 0.05:
            verdict = "No edge (did not pass the bar for testing many Sets)"
        if verdict == "Not tested in this batch" and r.get("why"):
            verdict = r["why"][0].upper() + r["why"][1:]
        if verdict == "Not enough data" and r.get("n_set") == 0:          # the harness's reason names the wrong side
            r = {**r, "why": "no Yes trades"}
        if r.get("why") and verdict == "Not enough data":
            verdict = ("Not tested in this run (hourly data starts in 2021)" if "Hourly data starts" in r["why"]
                       else f"{verdict} ({r['why']})")
        if r.get("note"):
            verdict = f"{verdict} ({r['note']})" if verdict else r["note"]
        lines.append(f"| {name} | {market} | {side} | {trades} | {_pct(r.get('B'))} | {_pct(r.get('B_comparison'))} | "
                     f"{gap} | {low} | {worst} | {verdict} | {loss_verdict} |")
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"{len(rows)} cards -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
