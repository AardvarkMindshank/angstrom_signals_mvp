"""⏱️ The hourly derivatives job (7 Dec 2026, agreed with Angus): Coinalyze's open interest, funding, long/short and
liquidations, and our estimated liquidation levels and sweeps, for the watched coins AND every coin the funnels check
(the included coins, about 174; the top 100 only until 27 Dec 2026, which left the flush and squeeze funnels without an
answer for the rest).

Each coin fetches only its newest hours (liquidation_levels.levels_for_coin), about 9 calls a coin, paced under
Coinalyze's 40 calls a minute: up to about 45 minutes of a run that sits waiting most of the time.
Started by the 5-minute worker a few minutes after each hour (alerts.yml), one run at a time.

  python derivatives_job.py <archive dir> <held days file> <out dir>            the hourly run
  python derivatives_job.py --backfill <archive dir> <held days file> <out dir>  once: Coinalyze's ~2,000 hours, archived

The archive: derivatives_archive.py. Prints counts only.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import derivatives_archive as arc
import liquidation_levels as ll

EVERY_COIN = 1000              # the whole list of included coins, the same coins the funnels check
RUN_MINUTES = 50               # a run stops starting coins after this; the next hour carries on
BACKFILL_HOURS = 2000          # Coinalyze keeps 1,500 to 2,000 hourly points


def _db():
    from supabase import create_client

    url = (os.environ.get("SUPABASE_URL") or "").strip()
    key = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_KEY") or "").strip()
    if not url or not key:
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
    return create_client(url, key)


def watched(db) -> dict:
    """{("Crypto", coin id): name} from every member's crypto watchlist (markets they hid left out)."""
    out = {}
    for pref in db.table("user_preferences").select("crypto_watchlist, settings").execute().data or []:
        settings = pref.get("settings") if isinstance(pref.get("settings"), dict) else {}
        if settings.get("trade_crypto", True) is False:
            continue
        crypto = pref.get("crypto_watchlist") if isinstance(pref.get("crypto_watchlist"), dict) else {}
        for coin_id, name in crypto.items():
            out[("Crypto", str(coin_id))] = str(name)
    return out


def stored_records(db, keys: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(keys), 100):
        for r in (db.table("asset_market").select("asset_key, liq_levels").in_("asset_key", keys[i:i + 100])
                  .execute().data or []):
            if isinstance(r.get("liq_levels"), dict) and r["liq_levels"].get("status") == "ok":
                out[str(r["asset_key"])] = r["liq_levels"]
    return out


def archive_day(now: datetime | None = None):
    """The day the archive counts as today: it changes at 03:00 UTC, not at midnight."""
    return ((now or datetime.now(timezone.utc)) - timedelta(hours=3)).date()


def hourly(archive: Path, held: set[str], out: Path) -> str:
    from data_fetchers import crypto_ticker
    from market_store import asset_market_key

    db = _db()
    key = (os.environ.get("COINALYZE_API_KEY") or "").strip()
    usual_path = archive / "usual.json"
    usual = json.loads(usual_path.read_text(encoding="utf-8")) if usual_path.exists() else {}
    catalog = watched(db)
    counts = ll.refresh_due(db, catalog, key, crypto_ticker, budget=10**6, top=EVERY_COIN, pacer=ll.Pacer(),
                            deadline=time.monotonic() + RUN_MINUTES * 60, usual=usual)
    coins = ll.coins_to_refresh(db, catalog, EVERY_COIN)
    records = stored_records(db, [asset_market_key("Crypto", c) for c in coins])
    # Yesterday's file waits until 03:00 UTC (architecture review, 27 Dec 2026): every coin is fetched at least every two
    # hours, so by then none still holds a half-finished 23:00 hour, and a saved day is never rewritten.
    saved = arc.save_days(records, held, out, archive=archive, today=archive_day())
    return (f"{counts['ok']} coins updated of {counts['due']} due ({counts['no_market']} without futures, "
            f"{counts['error']} errors), {counts['calls']} calls{', stopped: ' + counts['stopped'] if counts['stopped'] else ''}; "
            f"archive: {saved['days_written']} new days, usual for {saved['coins_with_usual']} coins")


def backfill(archive: Path, held: set[str], out: Path) -> str:
    """Once: every coin's last ~2,000 hours from Coinalyze, written as daily files the branch doesn't hold. Nothing is
    saved to the database."""
    from data_fetchers import crypto_ticker
    from market_store import asset_market_key

    db = _db()
    client = ll.Coinalyze((os.environ.get("COINALYZE_API_KEY") or "").strip())
    pacer = ll.Pacer()
    pacer.wait_for(2)
    markets, exchanges = client.get("/future-markets"), client.get("/exchanges")
    coins = ll.coins_to_refresh(db, watched(db), EVERY_COIN)
    records, failed = {}, 0
    for coin, ticker in coins.items():
        ticker = (ticker or crypto_ticker(coin) or "").upper()
        chosen = ll.pick_markets(markets, exchanges, ticker) if ticker else []
        if not chosen:
            continue
        pacer.wait_for(2 * len(chosen) + 3)
        try:
            rec = ll.levels_for_coin(client, chosen, hours=BACKFILL_HOURS, daily=False)
            records[asset_market_key("Crypto", coin)] = rec
        except ll.RateLimited:
            time.sleep(61)
            failed += 1
        except Exception:
            failed += 1
    saved = arc.save_days(records, held, out, archive=archive, back_days=BACKFILL_HOURS // 24 + 1)
    return (f"{len(records)} coins fetched ({failed} failed), {client.calls} calls; "
            f"archive: {saved['days_written']} days written, usual for {saved['coins_with_usual']} coins")


def main(argv: list[str]) -> int:
    fill = argv[:1] == ["--backfill"]
    args = argv[1:] if fill else argv
    if len(args) != 3:
        print(__doc__)
        return 2
    archive, held_file, out = Path(args[0]), Path(args[1]), Path(args[2])
    held = {line.strip()[:10] for line in held_file.read_text().splitlines()} if held_file.exists() else set()
    started = datetime.now(timezone.utc).strftime("%H:%M UTC")
    print(f"Derivatives ({started}): " + (backfill if fill else hourly)(archive, held, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
