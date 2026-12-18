"""Step 0 of the research coin-list rebuild (plan v2.1, 19 Dec 2026): does Binance's public archive keep candles for
pairs that were delisted or renamed? Lists the first and last monthly kline files per pair and interval. Reads file
names only (no candles), so nothing from the hold-out is read."""
import re
import sys

import requests

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
PAIRS = ["VENUSDT", "BCCUSDT", "LUNAUSDT", "NPXSUSDT", "LENDUSDT", "ERDUSDT", "VETUSDT", "BCHABCUSDT", "XZCUSDT",
         "MATICUSDT", "VENBTC", "BCCBTC", "LENDBTC"]


def files(pair: str, interval: str) -> list[str]:
    out, marker = [], ""
    while True:
        r = requests.get(S3, params={"prefix": f"data/spot/monthly/klines/{pair}/{interval}/", "marker": marker},
                         timeout=30)
        r.raise_for_status()
        keys = re.findall(r"<Key>([^<]+\.zip)</Key>", r.text)
        out += keys
        if "<IsTruncated>true</IsTruncated>" not in r.text or not keys:
            return out
        marker = keys[-1]


def main() -> int:
    print("| Pair | Interval | Files | First | Last |\n|---|---|---|---|---|")
    for pair in PAIRS:
        for interval in ("1d", "1h"):
            try:
                f = files(pair, interval)
            except Exception as exc:
                print(f"| {pair} | {interval} | error | {str(exc)[:60]} | |")
                continue
            month = lambda k: re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) if k else "—"
            print(f"| {pair} | {interval} | {len(f)} | {month(f[0] if f else '')} | {month(f[-1] if f else '')} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
