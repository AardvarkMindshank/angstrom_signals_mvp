"""⏱️ The hourly derivatives job (7 Dec 2026, agreed with Angus): Coinalyze's open interest, funding, long/short and
liquidations, and our estimated liquidation levels and sweeps, for the watched coins AND the top 100 coins every hour
(the fast funnels' pool), instead of only the watched coins about once an hour inside the 5-minute worker.

Each coin fetches only its newest hours (liquidation_levels.levels_for_coin), so the whole top 100 costs about 9 calls
a coin, paced under Coinalyze's 40 calls a minute: roughly 25 minutes of a run that sits waiting most of the time.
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
from datetime import datetime, timezone
from pathlib import Path

import derivatives_archive as arc
import liquidation_levels as ll

RUN_MINUTES = 50               # a run stops starting coins after this; the next hour carries on
BACKFILL_HOURS = 2000          # Coinalyze keeps 1,500 to 2,000 hourly points


class Coinalyze(ll.Coinalyze):
    """The key goes in a header, and an error never carries the address. In the address it was in the text of every error,
    and a coin's error text is saved where signed-in members can read it (code review, 25 Dec 2026; none was found
    stored). Here because liquidation_levels.py is certified; it moves there with step 8."""

    def get(self, path: str, **params):
        try:
            r = self.session.get(f"{ll.API_BASE}{path}", params=params, headers={"api_key": self.key}, timeout=20)
        except Exception as exc:
            raise RuntimeError(f"Coinalyze {path}: {type(exc).__name__}") from None
        if r.status_code == 429:
            raise ll.RateLimited(r.headers.get("Retry-After", ""))
        if r.status_code != 200:
            raise RuntimeError(f"Coinalyze {path}: status {r.status_code}")
        return r.json()


ll.Coinalyze = Coinalyze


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


def hourly(archive: Path, held: set[str], out: Path) -> str:
    from data_fetchers import crypto_ticker
    from market_store import asset_market_key

    db = _db()
    key = (os.environ.get("COINALYZE_API_KEY") or "").strip()
    usual_path = archive / "usual.json"
    usual = json.loads(usual_path.read_text(encoding="utf-8")) if usual_path.exists() else {}
    catalog = watched(db)
    counts = ll.refresh_due(db, catalog, key, crypto_ticker, budget=10**6, top=ll.TOP_COINS, pacer=ll.Pacer(),
                            deadline=time.monotonic() + RUN_MINUTES * 60, usual=usual)
    coins = ll.coins_to_refresh(db, catalog, ll.TOP_COINS)
    records = stored_records(db, [asset_market_key("Crypto", c) for c in coins])
    saved = arc.save_days(records, held, out, archive=archive)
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
    coins = ll.coins_to_refresh(db, watched(db), ll.TOP_COINS)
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
