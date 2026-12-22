"""
When each research-list coin could first be shorted by a retail trader (trader review, 22 Dec 2026): the first month
of its Binance USD-M perpetual future in Binance's public data archive (data.binance.vision). The archive starts in
Jan 2020, so a perpetual listed in late 2019 (BTC, ETH and a few others, from Sep 2019) counts from Jan 2020: a
conservative date. Read by the Set tests: crypto short trades count only from that month.

    python crypto_shortable.py COIN_LIST_JSON OUT_JSON
"""

from __future__ import annotations

import json
import re
import sys
import time

import requests

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
PREFIX = "data/futures/um/monthly/klines/"


def _list(prefix: str, delimiter: str = "/") -> tuple[list[str], list[str]]:
    """(sub-prefixes, keys) under a prefix, all pages."""
    subs, keys, marker = [], [], ""
    while True:
        r = requests.get(S3, params={"delimiter": delimiter, "prefix": prefix, "marker": marker}, timeout=60)
        r.raise_for_status()
        t = r.text
        subs += re.findall(r"<Prefix>([^<]+)</Prefix>", t.split("</Prefix>", 1)[1] if "</Prefix>" in t else "")
        keys += re.findall(r"<Key>([^<]+)</Key>", t)
        if "<IsTruncated>true</IsTruncated>" not in t:
            break
        last = (re.findall(r"<NextMarker>([^<]+)</NextMarker>", t) or [keys[-1] if keys else subs[-1]])[-1]
        marker = last
        time.sleep(0.2)
    return [s for s in subs if s != prefix], keys


def main(coin_list: str, out: str) -> int:
    coins = sorted({c["coin"] for m in json.load(open(coin_list))["months"] for c in m["coins"]})
    symbols = {s[len(PREFIX):].strip("/") for s in _list(PREFIX)[0]}
    got = {}
    for coin in coins:
        sym = next((x for x in (f"{coin}USDT", f"1000{coin}USDT", f"1000000{coin}USDT") if x in symbols), None)
        if not sym:
            continue
        _, keys = _list(f"{PREFIX}{sym}/1d/", delimiter="")
        months = sorted(m.group(1) for k in keys if (m := re.search(r"-(\d{4}-\d{2})\.zip$", k)))
        if months:
            got[coin] = {"symbol": sym, "from": months[0]}
        time.sleep(0.1)
    json.dump({"source": "data.binance.vision USD-M monthly klines (archive starts Jan 2020)",
               "coins": got}, open(out, "w"), indent=1)
    print(f"{len(got)} of {len(coins)} coins had a perpetual future; {len(symbols)} symbols in the archive")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
