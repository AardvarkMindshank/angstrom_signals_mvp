"""Trade Log sync (spec v0.5): runs in the 5-minute background worker (run_alerts.py), after its other work.

A connection is synced when it is new (just connected), when its member pressed Refresh, or once a day. Each sync
reads the broker's closed positions with the member's read-only key (from Vault, server only), saves them as round
trips, then works out snapshots for trades that don't have them yet, within a time budget (the rest next pass).
A failing key pauses until the next day instead of retrying every pass; a full history is never re-imported on a
schedule tighter than daily.

Logs carry counts only: never keys, names, symbols, prices or amounts (the repository and its logs are public).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import cf_markets
import tradelog
import tradelog_snapshots

DAILY = timedelta(hours=24)
CONN_COLUMNS = ("id,user_id,platform,label,status,last_sync_at,refresh_requested_at,last_error,history_from,created_at,"
                "cash_usd,open_pnl_usd,portfolio_at,insights_at")
PASS_BUDGET_SECONDS = 90
FEAR_WAIT = timedelta(days=3)      # how long a new trade waits for a fear reading that can't be read


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _when(value) -> datetime | None:
    return tradelog_snapshots._when(value)


def is_due(conn: dict, now: datetime) -> bool:
    if conn.get("status") == "paused":
        return False
    if conn.get("status") == "new" or conn.get("refresh_requested_at"):
        return True
    last = _when(conn.get("last_sync_at"))
    return last is None or now - last >= DAILY


def due_connections(supabase, now: datetime) -> list[dict]:
    rows = supabase.table("trade_connections").select("*").execute().data or []
    return [r for r in rows if is_due(r, now)]


# ---- loading what snapshots need (one read per asset per pass) ----------------------------------------------

class Inputs:
    """Data for snapshots, read on first use and kept for the rest of the pass."""

    def __init__(self, supabase, session):
        self.supabase, self.session = supabase, session
        self._bars, self._record, self._sentiment = {}, {}, {}
        self._fear_greed = self._vix = None

    def bars(self, asset_key: str):
        if asset_key not in self._bars:
            from market_store import frame_from_records

            rows = (self.supabase.table("asset_market").select("prices").eq("asset_key", asset_key)
                    .limit(1).execute().data or [])
            prices = (rows[0] or {}).get("prices") if rows else None
            self._bars[asset_key] = frame_from_records(prices) if prices else None
        return self._bars[asset_key]

    def record(self, asset_key: str) -> dict:
        if asset_key not in self._record:
            rows = (self.supabase.table("readings_daily").select("day,trend,stretch,flow,regime,first_seen_at")
                    .eq("asset_key", asset_key).execute().data or [])
            self._record[asset_key] = {str(r["day"])[:10]: r for r in rows}
        return self._record[asset_key]

    def latest_many(self, asset_keys) -> dict:
        """Each asset's most recent daily readings, for many assets in one request (the open positions' market state):
        only the last two weeks are read, not every day ever recorded."""
        keys = sorted({k for k in asset_keys if k})
        if not keys:
            return {}
        since = (datetime.now(timezone.utc) - timedelta(days=14)).date().isoformat()
        rows = (self.supabase.table("readings_daily").select("asset_key,day,trend,stretch,flow,regime,first_seen_at")
                .in_("asset_key", keys).gte("day", since).execute().data or [])
        out: dict = {}
        for r in rows:
            if r["asset_key"] not in out or str(r["day"]) > str(out[r["asset_key"]]["day"]):
                out[r["asset_key"]] = r
        return out

    def sentiment(self, subject_key: str, since: str):
        if subject_key not in self._sentiment:
            rows = (self.supabase.table("sentiment_history").select("recorded_at,score")
                    .eq("subject_key", subject_key).gte("recorded_at", since).execute().data or [])
            self._sentiment[subject_key] = [(r["recorded_at"], r["score"]) for r in rows]
        return self._sentiment[subject_key]

    def fear_greed(self):
        """[(day, value)], or None when it could not be read: the trade then waits for the next pass (a snapshot is
        made once, so one without its reading would stay that way)."""
        if self._fear_greed is None:
            import fear_greed

            try:
                self._fear_greed = [(d["day"], d["value"]) for d in fear_greed.read(0, get=self.session.get, timeout=20)]
            except Exception as exc:
                print(f"Trade snapshots: Fear & Greed not read ({type(exc).__name__}); crypto trades wait", flush=True)
                self._fear_greed = False                    # not asked again this pass
        return self._fear_greed or None

    def vix(self):
        """As fear_greed: None when it could not be read. An empty list: there is no Tides record yet."""
        if self._vix is None:
            try:
                rows = (self.supabase.table("tides_snapshots").select("wave:body->currents->fear->wave")
                        .order("computed_at", desc=True).limit(8).execute().data or [])
                wave = next((r["wave"] for r in rows if (r or {}).get("wave")), None)   # the newest record that has it
                if rows and not wave:
                    raise RuntimeError("no recent Tides record holds the VIX")
                self._vix = [(d, v) for d, v in (wave or [])]
            except Exception as exc:
                print(f"Trade snapshots: VIX not read ({type(exc).__name__}); other trades wait", flush=True)
                self._vix = False
        return None if self._vix is False else self._vix


def asset_keys_for(supabase, instruments: dict, types: dict) -> dict:
    """(asset class, eToro symbol) → MarketNavi's asset key, for assets MarketNavi follows."""
    out = {}
    coins = {}
    try:
        for r in supabase.table("crypto_universe").select("coin_id,symbol,rank").execute().data or []:
            sym = str(r.get("symbol") or "").upper()
            if sym and (sym not in coins or (r.get("rank") or 10**9) < coins[sym][1]):
                coins[sym] = (r["coin_id"], r.get("rank") or 10**9)
    except Exception:
        coins = {}
    # a share listed outside the US carries its exchange (SIE.DE, MANTA.HE): linked only when MarketNavi follows that
    # very symbol, so an exchange ending eToro writes differently from Yahoo never makes an empty page (21 Dec 2026)
    dotted = {str(i.get("symbolFull") or "").upper() for i in instruments.values() if "." in str(i.get("symbolFull") or "")}
    known = set()
    if dotted:
        try:
            known = {r["asset_key"] for r in supabase.table("asset_market").select("asset_key")
                     .in_("asset_key", [f"Stock|{d}" for d in sorted(dotted)]).execute().data or []}
        except Exception:
            known = set()
    for info in instruments.values():
        symbol = str(info.get("symbolFull") or "").upper()
        cls = tradelog.asset_class_of(types.get(int(info.get("instrumentTypeID") or -1), ""))
        if cls == "crypto" and symbol in coins:
            out[(cls, symbol)] = f"Crypto|{coins[symbol][0]}"
        elif cls in ("stocks", "etfs") and symbol and symbol.replace("-", "").isalnum():
            out[(cls, symbol)] = f"Stock|{symbol}"
        elif cls in ("stocks", "etfs") and f"Stock|{symbol}" in known:
            out[(cls, symbol)] = f"Stock|{symbol}"
        elif cls in ("commodities", "currencies"):       # Commodities and Forex (9 Dec 2026): the list's ticker
            ticker = cf_markets.etoro_ticker(cls, symbol, info.get("instrumentDisplayName") or "")
            if ticker:
                out[(cls, symbol)] = f"Stock|{ticker}"
    return out


# ---- one connection ------------------------------------------------------------------------------------------

def _update(supabase, conn_id: str, **fields) -> None:
    supabase.table("trade_connections").update(fields).eq("id", conn_id).execute()


BENCHMARKS = {"btc": 100000, "spx": 27}          # eToro's Bitcoin and SPX500 instruments


def _fetch_series(session, keys: dict, now: datetime) -> dict:
    """eToro's daily return and allocation history for the account, and weekly benchmark prices. Each part is
    skipped quietly when eToro doesn't give it (a key without that permission, or the service down)."""
    today = now.date().isoformat()
    out: dict = {}
    try:
        user = str((tradelog.fetch_me(session, keys) or {}).get("username") or "")
    except tradelog.EtoroError:
        user = ""
    if user:
        for kind, fetch in (("daily_gain", tradelog.fetch_daily_gain), ("allocation", tradelog.fetch_allocation)):
            try:
                out[kind] = fetch(session, keys, user, today)
            except tradelog.EtoroError:
                pass
    bench = {}
    for name, iid in BENCHMARKS.items():
        try:
            bench[name] = [[d, c] for d, _o, _h, _l, c in tradelog.fetch_candles(session, keys, iid, "OneWeek", 1000)
                           if c]
        except tradelog.EtoroError:
            pass
    if bench:
        out["benchmarks"] = bench
    return out


def _save_series(supabase, conn: dict, series: dict, now: datetime) -> None:
    """Keep the series (one row per kind). Quietly skipped until the insights SQL is run."""
    for kind, data in series.items():
        if not data:
            continue
        try:
            supabase.table("trade_series").upsert({"connection_id": conn["id"], "user_id": conn["user_id"],
                                                   "kind": kind, "data": data, "read_at": now.isoformat()},
                                                  on_conflict="connection_id,kind").execute()
        except Exception as exc:
            print(f"Trade Log series skipped: {type(exc).__name__}")
            return


def _upsert_trips(supabase, rows: list[dict]) -> None:
    """Save the round trips. Columns added by a later SQL file may not exist yet: drop the newest first ("reward"),
    then all of them, so whatever has been run is still filled."""
    drops = [(), ("reward",), tradelog.NEW_TRIP_FIELDS]
    level = 0
    for start in range(0, len(rows), 200):
        while True:
            part = [{k: v for k, v in r.items() if k not in drops[level]} for r in rows[start:start + 200]]
            try:
                supabase.table("trade_round_trips").upsert(part, on_conflict="connection_id,position_id").execute()
                break
            except Exception:
                if level == len(drops) - 1:
                    raise
                level += 1


def insert_without_missing(supabase, table: str, batch: list[dict], newer: tuple, on_conflict: str | None = None) -> None:
    """Insert a batch (or upsert it, with on_conflict); when the database says one of the newer columns isn't there yet
    (its SQL not run), do it again without that column. Any other error is raised: data is never dropped for a blip
    (security review)."""
    batch = list(batch)
    for _ in range(len(newer) + 1):
        try:
            table_ = supabase.table(table)
            (table_.upsert(batch, on_conflict=on_conflict) if on_conflict else table_.insert(batch)).execute()
            return
        except Exception as exc:  # noqa: BLE001
            text = str(exc)
            gone = next((c for c in newer if c in text and batch and c in batch[0]), None)
            if not gone:
                raise
            batch = [{k: v for k, v in r.items() if k != gone} for r in batch]
    raise RuntimeError("insert kept failing")


def _save_open(supabase, conn: dict, portfolio: dict, rows: list[dict], now: datetime) -> bool:
    """This connection's open positions and its cash, as just read. True when they were saved (shared trades are only
    posted from what is open now).

    The new rows are written first, over the old ones by position, and only then are positions that are gone removed (30
    Dec 2026, George's first step: deleting first left a member with no positions when the write failed). portfolio_at
    moves only when all of it worked, so its age says how old the positions are (positions_state)."""
    stamp = now.isoformat()
    rows = [{**r, "user_id": conn["user_id"], "connection_id": conn["id"], "read_at": stamp}
            for r in {str(r["position_id"]): r for r in rows}.values()]
    try:
        for start in range(0, len(rows), 200):
            insert_without_missing(supabase, "trade_open_positions", rows[start:start + 200],
                                   ("take_profit", "stop_loss", "overnight_fees_usd"), on_conflict="connection_id,position_id")
        supabase.table("trade_open_positions").delete().eq("connection_id", conn["id"]).lt("read_at", stamp).execute()
        _update(supabase, conn["id"], cash_usd=portfolio.get("cash"), open_pnl_usd=portfolio.get("pnl"), portfolio_at=stamp)
    except Exception as exc:
        print(f"Trade Log open positions NOT saved; the last ones are kept: {type(exc).__name__}")
        return False
    try:
        import tradelog_purpose                            # 🎫 the ticket's saved plans, and the no-purpose reminder

        tradelog_purpose.after_sync(supabase, conn, rows, now)
    except Exception as exc:
        print(f"Trade Log purposes skipped: {type(exc).__name__}")
    return True


# ---- how old the positions are (George judges nothing he can't see) --------------------------------------------------
OPEN_EVERY = timedelta(minutes=30)                         # eToro's open positions, one request; the exchanges with the daily sync
OLD_AFTER = {"etoro": timedelta(hours=2)}
OLD_DAILY = timedelta(hours=26)


def positions_state(conn: dict, now: datetime) -> str:
    """"fresh", "old" (shown with their time, but not judged) or "never" for one connection's open positions."""
    at = _when(conn.get("portfolio_at"))
    if at is None:
        return "never"
    return "fresh" if now - at <= OLD_AFTER.get(conn.get("platform"), OLD_DAILY) else "old"


def open_due(conn: dict, now: datetime) -> bool:
    """Between the daily syncs, a working eToro connection's open positions are read again every half hour."""
    if conn.get("platform") != "etoro" or conn.get("status") != "ok":
        return False
    at = _when(conn.get("portfolio_at"))
    return at is None or now - at >= OPEN_EVERY


KNOWN = "instrument_id,symbol,name,asset_class,asset_key"


def refresh_open(supabase, conn: dict, session, now: datetime) -> str:
    """Read one eToro connection's open positions and cash again, nothing else: "saved", "closed" (saved, and a position
    has gone, so its closed trade should be read now) or "failed". One short try: it comes round again next pass, the last
    positions are kept, and the daily sync decides whether the key itself is failing. Never stops the other members."""
    try:
        keys = connection_keys(supabase, conn["id"])
        if not isinstance(keys, dict) or not keys.get("api_key") or not keys.get("user_key"):
            return "failed"
        try:
            portfolio = tradelog.fetch_portfolio(session, keys, tries=1, timeout=15)
            held = _pages(lambda: supabase.table("trade_open_positions").select("position_id,copied," + KNOWN)
                          .eq("connection_id", conn["id"]).order("position_id"))
            known = {str(r.get("instrument_id")): r for r in held if r.get("instrument_id") and r.get("symbol")}
            new = {i for i in {p.get("instrumentID") for p in portfolio["positions"]} - {None} if str(i) not in known}
            instruments = tradelog.fetch_instruments(session, keys, new, tries=1, timeout=15) if new else {}
            types = tradelog.fetch_instrument_types(session, keys, tries=1, timeout=15) if new else {}
        finally:
            keys = None
        rows = tradelog.etoro_open_positions(portfolio["positions"], instruments, types,
                                             asset_keys_for(supabase, instruments, types) if new else {})
        for r in rows:                                     # an asset already held keeps the name and key it was given
            if r["instrument_id"] in known:
                r.update({k: known[r["instrument_id"]].get(k) for k in ("symbol", "name", "asset_class", "asset_key")})
        if not _save_open(supabase, conn, portfolio, rows, now):
            return "failed"
        return "closed" if {str(r["position_id"]) for r in held if not r.get("copied")} - {r["position_id"] for r in rows} else "saved"
    except Exception as exc:  # noqa: BLE001
        print(f"Trade Log open positions not read: {type(exc).__name__}")
        return "failed"


def mask_in_ci_logs(values) -> None:
    """In a GitHub Actions run, tell GitHub to hide each value in the job's log (security review, 19 Dec 2026: the
    repository is public, so its logs are too; a value read from Vault is not a GitHub secret and would otherwise
    show if anything printed it). Multi-line values (a PEM key) are hidden line by line. Does nothing elsewhere."""
    import os
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    for v in values:
        for line in str(v or "").splitlines():
            line = line.strip()
            if len(line) >= 4:
                print(f"::add-mask::{line}", flush=True)


def connection_keys(supabase, connection_id):
    """A connection's stored keys, hidden from the CI log before anything else can print them."""
    keys = supabase.rpc("tradelog_connection_keys", {"p_id": connection_id}).execute().data
    if isinstance(keys, dict):
        mask_in_ci_logs(v for v in keys.values() if isinstance(v, str))
    return keys


def sync_connection(supabase, conn: dict, session, inputs: Inputs, deadline: float, now: datetime) -> dict:
    """Import one connection's closed trades and as many missing snapshots as time allows. Counts only."""
    summary = {"trades": 0, "snapshots": 0, "failed": False}
    if conn.get("platform") in ("coinbase", "binance", "kraken"):
        return sync_spot(supabase, conn, session, inputs, deadline, now)
    if conn.get("platform") != "etoro":
        return summary
    keys = connection_keys(supabase, conn["id"])
    if not isinstance(keys, dict) or not keys.get("api_key") or not keys.get("user_key"):
        _update(supabase, conn["id"], status="failing", last_error="The saved key is incomplete. Connect again.",
                last_sync_at=now.isoformat(), refresh_requested_at=None)
        summary["failed"] = True
        return summary
    try:
        # A daily sync reads back a week before the last one; a new connection or a Refresh reads everything.
        last = _when(conn.get("last_sync_at"))
        recent = conn.get("status") == "ok" and last is not None and not conn.get("refresh_requested_at")
        stop = (last - timedelta(days=7)).isoformat()[:10] if recent else None
        positions = tradelog.fetch_closed_positions(session, keys, stop_before=stop, workers=2)
        try:                                               # what is open now (26 Nov 2026)
            portfolio = tradelog.fetch_portfolio(session, keys)
        except tradelog.EtoroError as exc:                 # the last ones are kept, and their age shows (positions_state)
            print(f"Trade Log open positions not read: {str(exc)[:80]}")
            portfolio = None
        ids = {p.get("instrumentId") for p in positions} | {p.get("instrumentID") for p in
                                                           (portfolio or {}).get("positions", [])}
        ids.discard(None)
        instruments = tradelog.fetch_instruments(session, keys, ids) if ids else {}
        types = tradelog.fetch_instrument_types(session, keys) if ids else {}
        series = _fetch_series(session, keys, now)
    except tradelog.EtoroError as exc:
        _update(supabase, conn["id"], status="failing", last_error=str(exc)[:300], last_sync_at=now.isoformat(),
                refresh_requested_at=None)
        summary["failed"] = True
        return summary
    finally:
        keys = None                                          # don't keep the key around longer than needed
    keys_map = asset_keys_for(supabase, instruments, types)
    trips = tradelog.etoro_round_trips(positions, instruments, types, keys_map)
    saved = portfolio is not None and _save_open(supabase, conn, portfolio, tradelog.etoro_open_positions(
        portfolio["positions"], instruments, types, keys_map), now)
    rows = [{**t, "user_id": conn["user_id"], "connection_id": conn["id"]} for t in trips]
    _upsert_trips(supabase, rows)
    _save_series(supabase, conn, series, now)
    if saved:
        import tradelog_share                              # 📣 the member's shared trades, once trips and open are saved

        tradelog_share.after_sync(supabase, conn, now)
    summary["trades"] = len(rows)
    earliest = min((t["opened_at"] for t in trips), default=None)
    _update(supabase, conn["id"], status="ok", last_error="", last_sync_at=now.isoformat(), refresh_requested_at=None,
            history_from=earliest[:10] if earliest else None)
    summary["snapshots"] = fill_snapshots(supabase, conn, inputs, deadline)
    return summary


def _coins(supabase) -> dict[str, tuple[str, str]]:
    """Crypto symbol → (MarketNavi coin id, name), the best-ranked coin for each symbol."""
    coins: dict[str, tuple[str, str, int]] = {}
    try:
        for r in supabase.table("crypto_universe").select("coin_id,symbol,name,rank").execute().data or []:
            sym = str(r.get("symbol") or "").upper()
            if sym and (sym not in coins or (r.get("rank") or 10**9) < coins[sym][2]):
                coins[sym] = (r["coin_id"], str(r.get("name") or sym), r.get("rank") or 10**9)
    except Exception:
        pass
    return {k: (v[0], v[1]) for k, v in coins.items()}


def sync_spot(supabase, conn: dict, session, inputs: Inputs, deadline: float, now: datetime) -> dict:
    """Coinbase or Binance: new fills since last time (kept on the connection), paired first in, first out into round
    trips, plus what is held now. Counts only, never the key. A first Binance import of Convert history continues
    over the next passes until a year is read (Binance allows 30 days per ask)."""
    import tradelog_spot as sp

    summary = {"trades": 0, "snapshots": 0, "failed": False}
    platform = conn["platform"]
    if str(conn.get("last_error") or "") in sp.READ_ONLY_REFUSED.values() and not conn.get("refresh_requested_at"):
        summary["failed"] = True                         # a key that can trade is never read again; reconnect to retry
        return summary
    keys = connection_keys(supabase, conn["id"])
    if not isinstance(keys, dict) or not keys.get("api_key") or not keys.get("api_secret"):
        _update(supabase, conn["id"], status="failing", last_error="The saved key is incomplete. Connect again.",
                last_sync_at=now.isoformat(), refresh_requested_at=None)
        summary["failed"] = True
        return summary
    try:
        got = supabase.table("trade_connections").select("spot_fills").eq("id", conn["id"]).limit(1).execute().data
        cache = got[0].get("spot_fills") if got and isinstance(got[0].get("spot_fills"), dict) else {}
    except Exception:                                    # before the SQL that adds spot_fills
        cache = {}
    prices = sp.Prices(session)
    more_to_read = False
    try:
        sp.check_read_only(session, platform, keys)       # a key that can trade or move money is never used
        if platform in ("coinbase", "kraken"):
            known = cache.get("fills") or []
            since = (max(f["at"] for f in known)[:19] + "Z") if known else None
            if since:
                since = (datetime.fromisoformat(since.replace("Z", "+00:00")) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if platform == "kraken":
                fills = sp.merge(cache, sp.kraken_fills(session, keys, since, prices))
                balances = sp.kraken_balances(session, keys)
            else:
                fills = sp.merge(cache, sp.coinbase_fills(session, keys, since, prices))
                balances = sp.coinbase_balances(session, keys)
            cache = {"fills": fills}
        else:
            pairs = sp.binance_symbols(session)
            balances = sp.binance_balances(session, keys)
            back_to = cache.get("convert_from")
            year_ago = now - timedelta(days=365)
            converts = []
            last = _when(conn.get("last_sync_at"))
            if last and cache.get("convert_from"):              # new Converts since the last pass
                converts += sp.binance_converts(session, keys, prices, last - timedelta(days=7), now, deadline)
            start_old = datetime.fromisoformat(back_to) if back_to else now
            if start_old > year_ago:                             # the first year, a window at a time
                converts += sp.binance_converts(session, keys, prices, max(year_ago, start_old - timedelta(days=90)),
                                                start_old, deadline)
                back_to = max(year_ago, start_old - timedelta(days=90)).isoformat()
                more_to_read = datetime.fromisoformat(back_to) > year_ago
            converted = {f["asset"] for f in converts} | {f["asset"] for f in cache.get("fills") or []}
            watched = set()
            try:
                pref = supabase.table("user_preferences").select("crypto_watchlist").eq("user_id", conn["user_id"]) \
                    .limit(1).execute().data or []
                ids = set((pref[0].get("crypto_watchlist") or {}).keys()) if pref else set()
                watched = {sym for sym, (cid, _) in _coins(supabase).items() if cid in ids}
            except Exception:
                pass
            symbols = sp.binance_symbols_to_check(balances, converted, watched, pairs)
            trades = sp.binance_trades(session, keys, prices, symbols, pairs, deadline, sp.last_ids(cache.get("fills") or []))
            cache = {"fills": sp.merge(cache, converts + trades), "convert_from": back_to}
            fills = cache["fills"]
    except sp.SpotError as exc:
        _update(supabase, conn["id"], status="failing", last_error=str(exc)[:300], last_sync_at=now.isoformat(),
                refresh_requested_at=None)
        summary["failed"] = True
        return summary
    finally:
        keys = None                                          # don't keep the key around longer than needed
    coins = _coins(supabase)
    trips, lots = sp.pair_trades(platform, fills)
    for t in trips:
        coin = coins.get(t["symbol"].upper())
        t["asset_key"] = f"Crypto|{coin[0]}" if coin else None
        t["name"] = (f"{coin[1]} ({t['symbol']})" if coin and coin[1].upper() != t["symbol"].upper() else t["symbol"])[:120]
    rows = [{**t, "user_id": conn["user_id"], "connection_id": conn["id"]} for t in trips]
    _upsert_trips(supabase, rows)
    held, cash = sp.open_rows(platform, balances, lots, prices, {k: v[1] for k, v in coins.items()})
    for h in held:
        coin = coins.get(h["symbol"].upper())
        h["asset_key"] = f"Crypto|{coin[0]}" if coin else None
    if _save_open(supabase, conn, {"cash": cash, "pnl": round(sum(h["pnl_usd"] or 0 for h in held), 2)}, held, now):
        import tradelog_share                              # 📣 the member's shared trades

        tradelog_share.after_sync(supabase, conn, now)
    summary["trades"] = len(rows)
    earliest = min((t["opened_at"] for t in trips if t.get("opened_at")), default=None)
    fields = dict(status="ok", last_error="", last_sync_at=now.isoformat(),
                  refresh_requested_at=now.isoformat() if more_to_read else None,
                  history_from=earliest[:10] if earliest else None)
    try:
        _update(supabase, conn["id"], spot_fills=cache, **fields)
    except Exception:                                    # before the SQL that adds spot_fills
        _update(supabase, conn["id"], **fields)
    summary["snapshots"] = fill_snapshots(supabase, conn, inputs, deadline)
    return summary


def _pages(make_query, page: int = 1000) -> list:
    """Every row of a query, a page at a time. make_query() builds a fresh query (with a stable order)."""
    out: list = []
    while True:
        got = make_query().range(len(out), len(out) + page - 1).execute().data or []
        out += got
        if len(got) < page or len(out) >= 200_000:
            return out


def fill_snapshots(supabase, conn: dict, inputs: Inputs, deadline: float) -> int:
    """Snapshots for this connection's trades that have none yet, newest first, until the deadline."""
    # The member's own trades only: copied trades (often thousands of small ones) get no snapshot, which keeps the
    # table and each pass small (26 Nov 2026). Read in pages: Supabase returns at most 1,000 rows per ask, and a
    # capped "done" list had the worker rewriting the same snapshots every pass.
    # Two counts first (a few bytes each): when every own trade already has its entry and exit snapshot, stop here
    # instead of reading every trade and snapshot back each 5-minute pass (28 Nov 2026: that was half the worker's
    # database traffic while nothing was missing).
    try:
        n_trips = supabase.table("trade_round_trips").select("id", count="exact", head=True) \
            .eq("user_id", conn["user_id"]).eq("copied", False).execute().count or 0
        n_snaps = supabase.table("trade_snapshots").select("round_trip_id", count="exact", head=True) \
            .eq("user_id", conn["user_id"]).execute().count or 0
        if n_snaps >= 2 * n_trips:
            return 0
    except Exception:
        pass
    trips = _pages(lambda: supabase.table("trade_round_trips").select("id,asset_key,asset_class,opened_at,closed_at,imported_at")
                   .eq("connection_id", conn["id"]).eq("copied", False).order("closed_at", desc=True))
    if not trips:
        return 0
    done = {(r["round_trip_id"], r["moment"]) for r in
            _pages(lambda: supabase.table("trade_snapshots").select("round_trip_id,moment")
                   .eq("user_id", conn["user_id"]).order("round_trip_id").order("moment"))}
    since = (min(_when(t["opened_at"]) for t in trips) - timedelta(days=4)).isoformat()
    made = 0
    for trip in trips:
        for moment in ("entry", "exit"):
            if (trip["id"], moment) in done:
                continue
            if time.monotonic() > deadline:
                return made
            key = trip.get("asset_key")
            crypto = trip.get("asset_class") == "crypto"
            fear = inputs.fear_greed() if crypto else inputs.vix()
            if fear is None and _now() - (_when(trip.get("imported_at")) or _now()) < FEAR_WAIT:
                continue                       # tried again next pass; after that, saved without the reading
            snap = tradelog_snapshots.snapshot(
                trip, moment, bars=inputs.bars(key) if key else None, kind="Crypto" if crypto else "Stock",
                record=inputs.record(key) if key else {},
                asset_sentiment=inputs.sentiment(key, since) if key else None,
                market_sentiment=inputs.sentiment("crypto" if crypto else "stock", since),
                fear_greed=fear if crypto else None, vix=None if crypto else fear)
            supabase.table("trade_snapshots").upsert({
                "round_trip_id": trip["id"], "moment": moment, "user_id": conn["user_id"], **snap,
            }, on_conflict="round_trip_id,moment").execute()
            made += 1
    return made


def fill_moves(supabase, conn: dict, session, deadline: float) -> int:
    """For the member's own trades: how much of the best move each kept and the price 20 trading days after it
    closed, from eToro's daily candles (one ask per asset, the last 1,000 days). Until the deadline; returns the
    number of trades done. Quietly nothing before the insights SQL is run."""
    try:
        todo = _pages(lambda: supabase.table("trade_round_trips")
                      .select("id,instrument_id,direction,opened_at,closed_at,entry_price,exit_price,net_result_usd")
                      .eq("connection_id", conn["id"]).eq("copied", False).eq("moves_checked", False).order("id"))
    except Exception:
        return 0
    if not todo or time.monotonic() > deadline:
        return 0
    keys = connection_keys(supabase, conn["id"])
    if not isinstance(keys, dict) or not keys.get("api_key"):
        return 0
    by_asset: dict[str, list] = {}
    for t in todo:
        by_asset.setdefault(str(t.get("instrument_id") or ""), []).append(t)
    done = 0
    try:
        for iid, trips in by_asset.items():
            if time.monotonic() > deadline:
                break
            try:
                candles = tradelog.fetch_candles(session, keys, int(iid)) if iid.isdigit() else []
            except tradelog.EtoroError:
                candles = []
            for t in trips:
                supabase.table("trade_round_trips").update({**tradelog.trade_moves(t, candles),
                                                            "moves_checked": True}).eq("id", t["id"]).execute()
                done += 1
    finally:
        keys = None
    return done


def run_from_worker(supabase, session=None, budget_seconds: float = PASS_BUDGET_SECONDS) -> str:
    """The worker's step: due connections, then leftover snapshots, all within the budget. Returns counts."""
    import requests

    session = session or requests.Session()
    now, deadline = _now(), time.monotonic() + budget_seconds
    try:
        # Not the stored exchange fills (spot_fills, read only for the connection being synced): every column the
        # passes use, so a connection's cache isn't read back every 5 minutes.
        conns = supabase.table("trade_connections").select(CONN_COLUMNS).execute().data or []
    except Exception as exc:                                  # the tables not added yet
        return f"not set up ({str(exc)[:80]})"
    inputs = Inputs(supabase, session)
    synced = trades = snaps = failed = reread = unread = 0
    progressed: set = set()
    conns.sort(key=lambda c: (not is_due(c, now), str(c.get("portfolio_at") or "")))      # full syncs first, then the oldest read
    for conn in conns:
        if time.monotonic() > deadline:
            break
        due = is_due(conn, now)
        if not due and open_due(conn, now):
            got = refresh_open(supabase, conn, session, now)
            reread += got != "failed"
            unread += got == "failed"
            due = got == "closed"                          # its closed trade is read in the same pass (the last seven days)
        if due:
            s = sync_connection(supabase, conn, session, inputs, deadline, now)
            synced += 1
            trades += s["trades"]
            snaps += s["snapshots"]
            failed += s["failed"]
        elif conn.get("status") == "ok" and now - (_when(conn.get("last_sync_at")) or now) < timedelta(days=2):
            made = fill_snapshots(supabase, conn, inputs, deadline)      # finishing a recent import's snapshots
            if conn.get("platform") == "etoro":                          # eToro's own candles
                made += fill_moves(supabase, conn, session, deadline)
            snaps += made
            if made:
                progressed.add(conn["user_id"])
    try:
        import tradelog_insights

        tradelog_insights.refresh_stale(supabase, conns, inputs, now, progressed)
    except Exception as exc:                                  # never let the summaries stop the worker
        print(f"Trade Log insights skipped: {type(exc).__name__}: {str(exc)[:120]}")
    return (f"{len(conns)} connections, {synced} synced ({failed} failing), {trades} trades, {snaps} new snapshots, "
            f"open positions read again for {reread}, not read for {unread}")
