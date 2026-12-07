"""🧹 What followed liquidation sweeps (7 Dec 2026): the test behind the "Liquidation flush ▲ / Short squeeze ▼" funnels.

Reads the hourly derivatives archive (derivatives_archive.py: one file per UTC day, every coin's hours) and, for each
coin, replays the liquidation-level model exactly as the live job does: at every hour, the model over the 7 days
before it (liquidation_levels.levels_from_series), keeping the sweeps in that hour. A long sweep counts as a flush
when, in that hour:

- the estimate cleared at least MIN_SHARE % of the coin's whole estimated long book,
- reported long liquidations were at least CONFIRM times the coin's usual hour (as a share of open interest, the usual
  taken from the 30 days before, as live), and open interest fell (positions really closed),

and it is "reclaimed" when an hourly close within RECLAIM_HOURS gets back above the swept level. Entry = that close.
Shorts mirror it (a squeeze; entry on a close back below). Each event's price change after 6, 12, 24 and 48 hours is
compared with every coin-hour in the same days (the baseline), and with the sweeps that were NOT reclaimed.

    python sweep_study.py <archive hourly dir> <out dir>

Writes <out>/sweep_study.md and events.csv. A description of what followed in this sample, not a forecast.
"""
from __future__ import annotations

import csv
import statistics as st
import sys
from pathlib import Path

import derivatives_archive as arc
import liquidation_levels as ll

MIN_SHARE = 10.0
CONFIRM = 2.0
RECLAIM_HOURS = 6
HORIZONS = (6, 12, 24, 48)
WINDOW = ll.LOOKBACK_HOURS
USUAL_HOURS = 30 * 24


def load(folder: Path) -> dict[str, dict]:
    """{asset_key: series} from every daily file, oldest first."""
    by: dict[str, dict[int, dict]] = {}
    for path in sorted(folder.glob("*.csv.gz")):
        for r in arc.read_day(path):
            by.setdefault(r["asset_key"], {})[int(r["t"])] = r
    out = {}
    for key, rows in by.items():
        t = sorted(rows)
        out[key] = {"t": t, **{k: [rows[x].get(k) for x in t] for k in arc.SERIES}}
    return out


def _slice(series: dict, a: int, b: int) -> dict:
    return {k: v[a:b] for k, v in series.items()}


def events(key: str, s: dict) -> tuple[list[dict], list[float]]:
    """The coin's sweep events and every hour's price for the baseline."""
    t, close, oi = s["t"], s["price"], s["oi"]
    found = []
    for i in range(WINDOW, len(t)):
        if t[i] - t[i - WINDOW] > (WINDOW + 6) * 3600:        # a gap in the archive: no clean 7-day window
            continue
        model = ll.levels_from_series(_slice(s, i - WINDOW + 1, i + 1))
        hits = [w for w in model.get("sweeps") or [] if w["t"] == t[i]]
        for w in hits:
            word = "long" if w["side"] == "longs" else "short"
            share = w["usd"] / w["book_usd"] * 100 if w.get("book_usd") else 0
            if share < MIN_SHARE or not oi[i] or not oi[i - 1]:
                continue
            back = [j for j in range(max(0, i - USUAL_HOURS), i) if s[f"liq_{word}"][j] is not None and oi[j]]
            if len(back) < arc.USUAL_MIN_HOURS:
                continue
            usual = st.mean(s[f"liq_{word}"][j] / oi[j] * 100 for j in back)
            now = (s[f"liq_{word}"][i] or 0) / oi[i - 1] * 100
            ratio = now / usual if usual else 0
            confirmed = ratio >= CONFIRM and oi[i] < oi[i - 1]
            entry = None
            for j in range(i, min(len(t), i + RECLAIM_HOURS + 1)):
                if (close[j] > w["price"]) if word == "long" else (close[j] < w["price"]):
                    entry = j
                    break
            at = entry if entry is not None else min(len(t) - 1, i + RECLAIM_HOURS)
            after = {h: ((close[at + h] / close[at] - 1) * 100 if at + h < len(t) else None) for h in HORIZONS}
            found.append({"asset_key": key, "t": t[i], "side": word, "share_pct": round(share, 1),
                          "reported_vs_usual": round(ratio, 2), "confirmed": confirmed, "reclaimed": entry is not None,
                          "wait_hours": (entry - i) if entry is not None else None,
                          **{f"after_{h}h": (round(v, 3) if v is not None else None) for h, v in after.items()}})
    return found, close


def summarise(rows: list[dict], h: int, side: str) -> str:
    vals = [r[f"after_{h}h"] for r in rows if r[f"after_{h}h"] is not None]
    if not vals:
        return "–"
    good = [v for v in vals if (v > 0 if side == "long" else v < 0)]
    return f"{st.mean(vals):+.2f}% · median {st.median(vals):+.2f}% · {len(good) / len(vals):.0%} right way · n={len(vals)}"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    data = load(Path(argv[0]))
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    allev, base = [], {h: [] for h in HORIZONS}
    first = last = None
    for key, s in data.items():
        ev, close = events(key, s)
        allev += ev
        for i in range(WINDOW, len(close)):
            for h in HORIZONS:
                if i + h < len(close) and close[i] and close[i + h]:
                    base[h].append((close[i + h] / close[i] - 1) * 100)
        if s["t"]:
            first = min(first or s["t"][0], s["t"][0])
            last = max(last or s["t"][-1], s["t"][-1])
    with open(out / "events.csv", "w", newline="") as fh:
        if allev:
            w = csv.DictWriter(fh, fieldnames=list(allev[0]))
            w.writeheader()
            w.writerows(allev)
    from datetime import datetime, timezone

    day = lambda x: datetime.fromtimestamp(x, timezone.utc).strftime("%d %b %Y") if x else "?"  # noqa: E731
    lines = [f"# What followed liquidation sweeps", "",
             f"{len(data)} coins, hourly, {day(first)} to {day(last)} (UTC); the first 7 days of each coin build the "
             f"model. A sweep: ≥ {MIN_SHARE:.0f}% of the side's estimated book cleared in one hour. Confirmed: reported "
             f"liquidations ≥ {CONFIRM:g}× the usual hour and open interest falling. Reclaimed: a close back past the "
             f"level within {RECLAIM_HOURS} hours (entry at that close). A description of this sample, not a forecast.", ""]
    for side, name in (("long", "Long sweeps (flush ▲: price after the reclaim)"),
                       ("short", "Short sweeps (squeeze ▼: price after the reclaim)")):
        lines += [f"## {name}", "", "| Group | " + " | ".join(f"{h}h after" for h in HORIZONS) + " |",
                  "|---|" + "---|" * len(HORIZONS)]
        rows = [r for r in allev if r["side"] == side]
        groups = (("Confirmed and reclaimed", [r for r in rows if r["confirmed"] and r["reclaimed"]]),
                  ("Reclaimed, not confirmed", [r for r in rows if not r["confirmed"] and r["reclaimed"]]),
                  ("Confirmed, not reclaimed", [r for r in rows if r["confirmed"] and not r["reclaimed"]]),
                  ("Every sweep", rows))
        for label, g in groups:
            lines.append(f"| {label} | " + " | ".join(summarise(g, h, side) for h in HORIZONS) + " |")
        lines.append("| Every coin-hour (baseline) | " + " | ".join(
            f"{st.mean(base[h]):+.2f}% · n={len(base[h])}" if base[h] else "–" for h in HORIZONS) + " |")
        lines.append("")
    (out / "sweep_study.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
