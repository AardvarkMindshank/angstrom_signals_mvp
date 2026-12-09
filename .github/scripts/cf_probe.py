"""Commodities and Forex probe (9 Dec 2026): can GitHub fetch each of the 32 tickers from Yahoo (daily and intraday),
and the five Binance perpetuals? Prints one line per asset; counts and dates only."""
import json
import sys
from pathlib import Path

import requests
import yfinance as yf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import cf_markets  # noqa: E402

for t, a in cf_markets.assets().items():
    line = [f"{t:10s} {a['market']:9s}"]
    try:
        d = yf.Ticker(t).history(period="5y", interval="1d", auto_adjust=False)
        vol = (d["Volume"] > 0).mean() if len(d) else 0
        line.append(f"daily {len(d)} rows {d.index[0].date() if len(d) else '-'}..{d.index[-1] if len(d) else '-'} "
                    f"close {d['Close'].iloc[-1]:.4f} vol>0 {vol:.0%}")
        h = yf.Ticker(t).history(period="60d", interval="1h")
        m = yf.Ticker(t).history(period="5d", interval="15m")
        line.append(f"1h {len(h)} 15m {len(m)} tz {d.index.tz}")
    except Exception as exc:
        line.append(f"ERROR {str(exc)[:100]}")
    if a.get("binance"):
        for host in ("https://fapi.binance.com", "https://data-api.binance.vision"):
            try:
                r = requests.get(f"{host}/fapi/v1/klines" if "fapi" in host else f"{host}/api/v3/klines",
                                 params={"symbol": a["binance"], "interval": "1d", "limit": 500}, timeout=20)
                k = r.json() if r.ok else []
                line.append(f"{host.split('//')[1].split('.')[0]} {r.status_code} {len(k) if isinstance(k, list) else json.dumps(k)[:60]}")
            except Exception as exc:
                line.append(f"{host} err {str(exc)[:60]}")
    print("  ".join(line), flush=True)

# The app's own candle builder (chart_data, 9 Dec 2026): intraday candles for these markets are UTC blocks.
import sys
sys.path.insert(0, ".")
import chart_data  # noqa: E402

for t in ("GC=F", "CL=F", "EURUSD=X", "USDJPY=X"):
    for tf, rng in (("1h", "1M"), ("4h", "3M"), ("1D", "1Y")):
        got = chart_data.load_candles("equity", t, tf, rng)
        c = got["candles"]
        print(f"chart_data {t} {tf}: {len(c)} candles, error {got['error']}, last {c.index[-1] if len(c) else '-'}, "
              f"{got['source']}", flush=True)
