"""One-off look at what the feeds return for the new asset insights (6 Dec 2026): field names and a few sample
values only, written to out/probe.json for the reports branch. Public data; no keys printed."""
import json
import os
import time

import requests

out = {}


def keep(name, fn):
    try:
        out[name] = fn()
    except Exception as exc:
        out[name] = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}


def frame(df, n=5):
    if df is None:
        return None
    try:
        d = df.head(n).reset_index()
        return {"columns": [str(c) for c in d.columns], "rows": json.loads(d.to_json(orient="records", date_format="iso"))}
    except Exception:
        return str(df)[:800]


import yfinance as yf

t = yf.Ticker("AAPL")
info_keys = ["website", "irWebsite", "shortRatio", "sharesShort", "sharesShortPriorMonth", "dateShortInterest",
             "shortPercentOfFloat", "heldPercentInstitutions", "heldPercentInsiders", "fiftyTwoWeekHigh",
             "fiftyTwoWeekLow", "recommendationKey", "recommendationMean", "numberOfAnalystOpinions",
             "targetLowPrice", "targetMeanPrice", "targetHighPrice", "targetMedianPrice", "sector", "industry",
             "longBusinessSummary", "fullTimeEmployees", "floatShares", "sharesOutstanding"]
keep("yf_info", lambda: {k: (str(t.info.get(k))[:160] if t.info.get(k) is not None else None) for k in info_keys})
keep("yf_recommendations", lambda: frame(t.recommendations))
keep("yf_upgrades_downgrades", lambda: frame(t.upgrades_downgrades, 8))
keep("yf_price_targets", lambda: t.analyst_price_targets)
keep("yf_insider_transactions", lambda: frame(t.insider_transactions, 6))
keep("yf_insider_purchases", lambda: frame(t.insider_purchases, 8))
keep("yf_splits", lambda: {str(k)[:10]: float(v) for k, v in t.splits.tail(5).items()})
keep("yf_earnings_dates", lambda: frame(t.earnings_dates, 10))
keep("yf_earnings_history", lambda: frame(t.earnings_history, 8))
keep("yf_institutional", lambda: frame(t.major_holders, 6))
keep("yf_options_expiries", lambda: list(t.options[:6]))

fk = os.environ.get("FINNHUB_API_KEY", "")
fh = "https://finnhub.io/api/v1"
for name, path, params in [("fh_recommendation", "/stock/recommendation", {"symbol": "AAPL"}),
                           ("fh_insider", "/stock/insider-transactions", {"symbol": "AAPL"}),
                           ("fh_earnings", "/stock/earnings", {"symbol": "AAPL"}),
                           ("fh_profile", "/stock/profile2", {"symbol": "AAPL"}),
                           ("fh_price_target", "/stock/price-target", {"symbol": "AAPL"}),
                           ("fh_upgrade", "/stock/upgrade-downgrade", {"symbol": "AAPL"})]:
    def get(path=path, params=params):
        r = requests.get(fh + path, params={**params, "token": fk}, timeout=20)
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text[:200]
        if isinstance(body, dict) and isinstance(body.get("data"), list):
            body = {**body, "data": body["data"][:5], "data_count": len(body["data"])}
        if isinstance(body, list):
            body = {"count": len(body), "first": body[:5]}
        return {"status": r.status_code, "body": body}
    keep(name, get)
    time.sleep(1.2)

cg = "https://api.coingecko.com/api/v3"


def coin():
    r = requests.get(cg + "/coins/ethereum", params={"localization": "false", "tickers": "false", "market_data": "true",
                                                     "community_data": "false", "developer_data": "false"}, timeout=20)
    j = r.json()
    md = j.get("market_data") or {}
    return {"status": r.status_code, "links": j.get("links"), "categories": j.get("categories"),
            "genesis_date": j.get("genesis_date"),
            "market_data": {k: (md.get(k) if not isinstance(md.get(k), dict) else {"usd": md[k].get("usd")})
                            for k in ["circulating_supply", "total_supply", "max_supply", "market_cap",
                                      "fully_diluted_valuation", "ath", "ath_date", "ath_change_percentage", "atl",
                                      "atl_date"]}}


keep("cg_coin", coin)
keep("cg_categories", lambda: requests.get(cg + "/coins/categories", timeout=20).json()[:6])
keep("cg_trending", lambda: [{"id": c["item"].get("id"), "symbol": c["item"].get("symbol"),
                              "data": {k: c["item"].get("data", {}).get(k) for k in ("price_change_percentage_24h", "market_cap")}}
                             for c in requests.get(cg + "/search/trending", timeout=20).json().get("coins", [])[:6]])

bf = "https://fapi.binance.com/futures/data"
for name, path in [("bn_global_ls", "/globalLongShortAccountRatio"), ("bn_top_ls_acct", "/topLongShortAccountRatio"),
                   ("bn_top_ls_pos", "/topLongShortPositionRatio"), ("bn_taker", "/takerlongshortRatio")]:
    keep(name, lambda path=path: (lambda r: {"status": r.status_code, "body": r.json()[:3] if r.ok else r.text[:200]})(
        requests.get(bf + path, params={"symbol": "BTCUSDT", "period": "1h", "limit": 3}, timeout=20)))

now = int(time.time() * 1000)
keep("deribit_dvol", lambda: (lambda j: {"last": (j.get("result") or {}).get("data", [])[-3:]})(
    requests.get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                 params={"currency": "BTC", "start_timestamp": now - 6 * 3600_000, "end_timestamp": now, "resolution": "3600"},
                 timeout=20).json()))

os.makedirs("out/probe", exist_ok=True)
with open("out/probe/probe.json", "w") as fh_:
    json.dump(out, fh_, indent=1, default=str)
print({k: ("error" if isinstance(v, dict) and "error" in v else "ok") for k, v in out.items()})
