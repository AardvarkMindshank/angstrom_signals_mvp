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
    names = {k: v.get("name", k) for k, v in provided.sets().items()}
    rows = json.loads(Path(src).read_text())
    dev = "_dev" in str(Path(src).resolve())       # the file or its results folder
    lines = [f"# Set tests, {'development years (not proof)' if dev else 'final window, 1 Jan 2021 to 29 Oct 2024'}", "",
             "Average and worst-5% results are per trade, after the market's own spread, before platform costs. "
             "Gap and worst 5% are in the card's own unit: \"moves\" are multiples of the asset's usual daily move (ATR), "
             "so -4.3 moves is a loss of 4.3 usual days' moves, not a percent. Averages are always % from the trades.", "",
             "| Set | Market | Side | Trades Yes / comparison | Average Yes | Average comparison | Gap | "
             "Worst 5% Yes / comparison | Return verdict | Losses verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        s, chart, side, market = r["id"].split("|")
        e, k = r.get("edge") or {}, r.get("risk") or {}
        name = names.get(f"pv:{s}", s) + ("" if chart == "1D" else f" ({chart})")
        trades = f"{r.get('n_set') or ''} / {r.get('n_cmp') or ''}".strip(" /")
        atr = SC.SPEC.get(s, {}).get("measure", "ret") in ("ret_atr", "excess_pool_atr")
        gap = ("" if e.get("estimate") is None else
               f"{e['estimate']:+.2f} moves ({_p(e.get('p'))})" if atr else f"{_pct(e['estimate'])} ({_p(e.get('p'))})")
        worst = ("" if k.get("tail5_set") is None else
                 f"{k['tail5_set']:+.2f} / {k['tail5_cmp']:+.2f} moves" if atr else
                 f"{_pct(k.get('tail5_set'), 1)} / {_pct(k.get('tail5_cmp'), 1)}")
        verdict = r.get("verdict") or r.get("status", "")
        if r.get("why") and verdict == "Not enough data":
            verdict += f" ({r['why']})"
        lines.append(f"| {name} | {market} | {side} | {trades} | {_pct(r.get('B'))} | {_pct(r.get('B_comparison'))} | "
                     f"{gap} | {worst} | {verdict} | {k.get('verdict', '')} |")
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"{len(rows)} cards -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
