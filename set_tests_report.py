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
             "- \"Did not pass the bar for testing many Sets\": looked unlikely to be chance alone, but not once "
             "42 tests are allowed for." + (" Shares controls later set a stricter bar (x1.4) than used here." if dev else ""), "",
             "| Set | Market | Side | Trades Yes / comparison | Average Yes | Average comparison | Difference | "
             "Worst 5% Yes / comparison | Return verdict | Losses verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    num = lambda v: "" if v is None else str(v)
    for r in rows:
        s, chart, side, market = r["id"].split("|")
        e, k = r.get("edge") or {}, r.get("risk") or {}
        meta = sets.get(f"pv:{s}", {})
        name = ((meta.get("short_name") if side == "short" else None) or meta.get("name", s)) + ("" if chart == "1D" else f" ({chart})")
        trades = "" if r.get("n_set") is None and r.get("n_cmp") is None else f"{num(r.get('n_set'))} / {num(r.get('n_cmp'))}"
        measure = SC.SPEC.get(s, {}).get("measure", "ret")
        atr = measure in ("ret_atr", "excess_pool_atr")
        verdict = r.get("verdict") or r.get("status", "")
        loss_verdict = k.get("verdict", "")
        if s == "M1" and e.get("estimate_dd_saving") is not None:      # a market filter: worst fall and yearly return
            gap = (f"worst fall {e['estimate_dd_saving'] * 100:.0f} points smaller; yearly return "
                   f"{-e.get('estimate_lag', 0) * 100:+.1f} points")
            worst = ""
        elif s == "E1" and e.get("estimate") is not None:              # a losses claim: it goes in the losses columns
            gap = ""
            worst = f"{_pct(e.get('tail5_set'), 1)} / {_pct(e.get('tail5_due'), 1)} (earnings due)"
            loss_verdict = ("Cuts losses" if verdict == "Edge" else
                            f"No difference in losses ({_p(e.get('p'))}" + (", did not pass the bar for testing many Sets)" if (e.get("p") or 1) < 0.05 else ")"))
            verdict = ""
        else:
            gap = ("" if e.get("estimate") is None else
                   f"{e['estimate']:+.2f} moves ({_p(e.get('p'))})" if atr else f"{_pct(e['estimate'])} ({_p(e.get('p'))})")
            worst = ("" if k.get("tail5_set") is None else
                     f"{k['tail5_set']:+.2f} / {k['tail5_cmp']:+.2f} moves" if atr else
                     f"{_pct(k.get('tail5_set'), 1)} / {_pct(k.get('tail5_cmp'), 1)}")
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
                     f"{gap} | {worst} | {verdict} | {loss_verdict} |")
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"{len(rows)} cards -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
