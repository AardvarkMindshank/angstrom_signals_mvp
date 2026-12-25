"""One-off count before the switch to prices as traded (R5; the quant reviewer's pass and fail rules, 25 Dec 2026).

How many stored shares' Trend, Stretch and Flow change when dividends are left out of the prices. An operational check
on today's readings: no returns, no outcomes, not a study. Prints counts only: no tickers, no prices.
"""
import os
import sys
import time

sys.path.insert(0, os.getcwd())
import pandas as pd

import chart_data
import data_fetchers as df_
import group_readings as gr
import market_store as ms
import price_basis as pb
from scoring import calculate_indicators
from supabase import create_client

NAMES = ("trend", "stretch", "flow")


def bars(frame):
    """As the worker saves them and the page reads them back."""
    return ms.frame_from_records(ms.records_from_frame(frame)).tail(max(15, gr.SCORING_BARS))


def read(frame):
    out = gr.score(calculate_indicators(bars(frame)), "Stock")
    return out.get("as_of"), {k: (out["clusters"][k]["percent"], out["clusters"][k]["label"]) for k in NAMES} if out.get("clusters") else {}


def near(a, b):
    return all((a[k][0] is None) == (b[k][0] is None) and (a[k][0] is None or abs(a[k][0] - b[k][0]) <= 1) for k in NAMES)


db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
rows = db.table("asset_market").select("asset_key, asset_id, readings, dividend").eq("kind", "Stock").execute().data or []
rows = [r for r in rows if pb.is_share(r["asset_key"])]
got = []
for r in rows:
    try:
        frame = df_._history_from_yahoo(r["asset_id"], "2y", dividends=True)
        if len(frame) < 60:
            continue
        part = frame["adj_close"] / frame["close"]
        old = frame.assign(**{c: frame[c] * part for c in ("open", "high", "low", "close")})
        day, new_r = read(frame)
        _, old_r = read(old)
        live = chart_data.load_candles("equity", r["asset_id"], "1D", "All")
        chart = read(live["candles"].drop(columns=["forming"]))[1] if not live["error"] else None
        sig = (((r.get("readings") or {}).get("fields") or {}).get("signals") or {})
        saved = {k: ((sig.get("clusters") or {}).get(k) or {}).get("percent") for k in NAMES} if sig.get("as_of") == day else None
        window = bars(frame)
        w = part.tail(len(window))
        price = float(frame["close"].iloc[-1])
        div = r.get("dividend") if isinstance(r.get("dividend"), dict) else {}
        steps = (w.shift(-1) / w - 1).dropna()                      # each dividend, as a share of the price
        got.append({"new": new_r, "old": old_r, "chart": chart, "saved": saved, "pays": bool((steps > 1e-6).any()),
                    "yield": 100 * float(div.get("year_total") or 0) / price, "special": bool((steps >= 0.02).any())})
    except Exception as exc:
        print("a share was left out:", type(exc).__name__)
    time.sleep(0.4)
n = len(got)
print(f"{len(rows)} stored shares, {n} counted, {sum(g['pays'] for g in got)} paid a dividend inside their bars")


def rate(name, ok, need, rule):
    print(f"{name}: {ok} of {need} ({100 * ok / max(need, 1):.0f}%) · {rule} · {'PASS' if need and ok >= rule_min[name] * need else 'STOP'}")


rule_min = {"old readings rebuilt = saved ones": 0.98, "no dividend, no change": 1.0, "new readings = the chart's": 0.98}
s = [g for g in got if g["saved"]]
rate("old readings rebuilt = saved ones", sum(near(g["old"], {k: (g["saved"][k], "") for k in NAMES}) for g in s), len(s), "at least 98% within 1 point")
z = [g for g in got if not g["pays"]]
rate("no dividend, no change", sum(g["old"] == g["new"] for g in z), len(z), "all")
c = [g for g in got if g["chart"]]
rate("new readings = the chart's", sum(near(g["new"], g["chart"]) for g in c), len(c), "at least 98% within 1 point")
BANDS = {w: i for i, w in enumerate(reversed(gr.WORDS["trend"]))}
two = [g for g in got if abs(BANDS.get(g["old"]["trend"][1], 0) - BANDS.get(g["new"]["trend"][1], 0)) >= 2]
odd = [g for g in two if g["yield"] < 5 and not g["special"]]
print(f"Trend moves two bands: {len(two)}, of them under 5% yield with no big dividend: {len(odd)} · none · {'STOP' if odd else 'PASS'}")
changed = {k: sum(g["old"][k][1] != g["new"][k][1] for g in got) for k in NAMES}
share = 100 * changed["trend"] / max(n, 1)
print(f"Trend label changes: {changed['trend']} of {n} ({share:.0f}%) · up to 10% go, 25% with the note, over 25% back to review · "
      f"{'PASS' if share <= 10 else 'PASS WITH NOTE' if share <= 25 else 'STOP'}")
print("label changes:", changed)
for k in NAMES:
    d = [abs(g["old"][k][0] - g["new"][k][0]) for g in got if g["old"][k][0] is not None and g["new"][k][0] is not None]
    print(f"{k}: moved 5+ {sum(x >= 5 for x in d)}, 10+ {sum(x >= 10 for x in d)}, 20+ {sum(x >= 20 for x in d)}, most {max(d, default=0)}")
for lo, hi in ((0, .01), (.01, 2), (2, 4), (4, 8), (8, 99)):
    b = [g for g in got if lo <= g["yield"] < hi]
    print(f"yield {lo:g}-{hi:g}%: {len(b)} shares, Trend label changes {sum(g['old']['trend'][1] != g['new']['trend'][1] for g in b)}")
print("with a dividend of 2% or more inside their bars:", sum(g["special"] for g in got))
