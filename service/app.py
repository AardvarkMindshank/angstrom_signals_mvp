"""MarketNavi data service (27 Nov 2026): the few things the new app (marketnavi.ai/new/) can't do in the browser,
because they need the Python engine or the AI keys. It runs the same code as the classic app, so the answers match.

    GET  /health                    is it up
    GET  /asset/sets?key=…          the member's own Sets checked on one asset right now (Yes / No / Unknown + why)
    POST /sonar                     the Sonar strip for the candles the chart is showing
    GET  /chart/options?key=…       what the Pro chart can offer for one asset (indicators, Sonar markers, Sets)
    GET  /snapshot?lang=…&save=…    Snapshot: Tides card, what changed, Trend extremes, moods, funnels, markets
    GET  /funnels/list, POST /funnels/…   the funnel editor: open, screen, apply, provided, save, delete
    POST /prism/board, /prism/action   the Prism Scan board and each press on it
    GET  /lattice/…, POST /lattice/…  the Signal Group and Set editors: open, check, save, try, search, study
    GET  /tides?range=…             the Tides page: the sea drawing, the note, rocks ahead (the macro calendar), the waves and the currents
    GET  /signals?market=…          a Signals table: your watchlist or a funnel's assets, with every column
    GET  /signals/columns           what the table's column chooser can offer
    POST /chart                     the Pro chart: the classic chart's data for one candle size, range and set of choices
    GET  /search?q=…                news, assets and the member's Logbook that mention a topic ("inflation", "ETF")
    GET  /ai                        the AIs the Navigator can use (for Settings)
    POST /navigator                 the AI Navigator: a question, the conversation so far, what is on screen
    POST /navigator/stream          the same, the answer written as it comes (one JSON object per line)

Every call needs the member's own sign-in (their Supabase access token): the service reads the database as that
member, so the row rules decide what it can see, exactly as in the app. It holds no member data between calls
beyond short-lived caches, and logs only counts and timings, never questions, answers, names or amounts.

Environment: SUPABASE_URL, SUPABASE_ANON_KEY, ANTHROPIC_API_KEY (and the other AI keys the classic app uses),
ALLOWED_ORIGINS (comma-separated; default https://marketnavi.ai).
"""
from __future__ import annotations

import os
import re
import sys
import threading
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from service import less_memory                                          # noqa: E402

less_memory.light()                     # before anything imports pandas-ta
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response           # noqa: E402
from fastapi.middleware.cors import CORSMiddleware                           # noqa: E402
from fastapi.middleware.gzip import GZipMiddleware                           # noqa: E402
from pydantic import BaseModel, Field                                        # noqa: E402

app = FastAPI(title="MarketNavi data service", docs_url=None, redoc_url=None)
import earnings_dates as _earnings_dates  # noqa: E402
_earnings_dates.LIVE = True             # 📅 the service reads the day's SEC earnings filings (16 Dec 2026)
ORIGINS = [o.strip() for o in (os.environ.get("ALLOWED_ORIGINS") or "https://marketnavi.ai").split(",") if o.strip()]
# the same site with "www." in front is a different origin to a browser: allow both, or a member who typed
# www.marketnavi.ai gets "not reachable" on every page that uses this service
ORIGINS += [o.replace("://", "://www.", 1) for o in ORIGINS if "://www." not in o]
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"], max_age=3600)
class _GZipButNotStreams(GZipMiddleware):
    """Compression holds a reply back until it is complete, so a streamed answer (/navigator/stream) is sent as is."""
    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http" and str(scope.get("path", "")).endswith("/stream"):
            return await self.app(scope, receive, send)
        return await super().__call__(scope, receive, send)


app.add_middleware(_GZipButNotStreams, minimum_size=2000)  # the Pro chart's data shrinks about six times


# ---- 🧠 memory watch (14 Dec 2026) ---------------------------------------------------------------------------------
# The service restarted twice in four days at Render's 512 MB limit (Starter). Before changing anything, find what
# grows. Log lines (counts and route patterns only, never a value from a request or a member):
#  - at start-up and every 10 minutes: memory in use, the highest so far, Python's own count of memory blocks (memory
#    in use climbing while the blocks stay flat means freed memory not handed back, not data kept), threads, and how
#    many entries each store holds;
#  - checked every 30 seconds: when memory is 350 MB or more (again only if it rose 10 MB, other requests are running,
#    or 2 minutes passed), or 30 MB above the last line: the same, plus the requests running at that moment, so the request that tips it over is named even though Render then stops the service;
#  - when one request leaves memory 40 MB higher: its route pattern. The first requests after a restart also load the
#    calculation modules (about 85 MB) and are not to blame; with requests running at once a jump may be a neighbour's.
# Read from /proc (Linux), so it costs next to nothing; elsewhere it reads 0 and says nothing.

_in_flight: dict[int, dict] = {}          # id(scope) -> scope of each request running now


def _memory_mb() -> tuple[int, int]:
    """(in use now, highest so far) in MB, or (0, 0) where /proc isn't there."""
    v = _proc_status()
    return v.get("VmRSS", 0), v.get("VmHWM", 0)


def _proc_status() -> dict[str, int]:
    try:
        with open("/proc/self/status") as f:
            return {k: int(x.split()[0]) // 1024 for k, x in (line.split(":", 1) for line in f)
                    if k in ("VmRSS", "VmHWM", "RssAnon")}
    except Exception:
        return {}


class _MemoryJumps:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        before = _memory_mb()[0]
        _in_flight[id(scope)] = scope
        try:
            return await self.app(scope, receive, send)
        finally:
            _in_flight.pop(id(scope), None)
            after = _memory_mb()[0]
            if before and after - before >= 40:
                print(f"memory: +{after - before} MB during {scope.get('method')} {_route(scope)} (now {after} MB)",
                      flush=True)


app.add_middleware(_MemoryJumps)


def _route(scope) -> str:
    return getattr(scope.get("route"), "path", "?")


def _store_counts() -> str:
    counts = {k.strip("_"): len(v.data) for k, v in globals().items() if isinstance(v, Cache) and v.data}
    counts.update(seen_tokens=len(_seen), asked_today=len(_asked))
    try:
        from service import orderbook as ob
    except Exception:
        ob = None
    for sym in getattr(ob, "SYMBOLS", ()):
        try:
            counts[f"orderbook_{sym.lower()}_minutes"] = len(ob._minutes[sym])
            counts[f"orderbook_{sym.lower()}_bands"] = sum(len(m.get("bids") or ()) + len(m.get("asks") or ())
                                                           for m in list(ob._minutes[sym]))
            counts[f"orderbook_{sym.lower()}_levels"] = len(ob._books[sym]["b"]) + len(ob._books[sym]["a"])
        except Exception:
            pass
    return ", ".join(f"{k} {n}" for k, n in sorted(counts.items()) if n)


def _memory_line(why: str) -> str:
    v = _proc_status()
    running = sorted(f"{sc.get('method')} {_route(sc)}" for sc in list(_in_flight.values()))
    return (f"memory ({why}): {v.get('VmRSS', 0)} MB in use (highest {v.get('VmHWM', 0)} MB, data {v.get('RssAnon', 0)} "
            f"MB), {sys.getallocatedblocks()} Python blocks, {threading.active_count()} threads; running: "
            f"{', '.join(running) or 'none'}; stores: {_store_counts() or 'empty'}")


def _memory_log() -> None:
    last, last_at, last_running = 0, 0.0, ""
    while True:
        try:
            now = _memory_mb()[0]
            running = ",".join(sorted(_route(sc) for sc in list(_in_flight.values())))
            if not last_at:
                why = "start"
            elif now >= 350 and (now - last >= 10 or running != last_running or time.time() - last_at >= 120):
                why = "high"                 # held high: only when it rose, other requests run, or every 2 minutes
            elif now and now < 350 and now - last >= 30:
                why = "rising"
            elif time.time() - last_at >= 600:
                why = "every 10 min"
            else:
                why = ""
            if why:
                print(_memory_line(why), flush=True)
                last, last_at, last_running = now, time.time(), running
        except Exception as exc:
            print(f"memory: not read ({type(exc).__name__})", flush=True)
            last_at = last_at or time.time()
        time.sleep(30)


# ---- who is asking -------------------------------------------------------------------------------------------------

class Member:
    def __init__(self, user_id: str, db, token: str):
        self.id, self.db, self.token = user_id, db, token


_seen: dict = {}            # token → (user id, when checked); a token is re-checked every 5 minutes


_http = None
_http_lock = threading.Lock()


def _shared_http():
    """One pool of HTTP/1.1 connections to the database for every request (10 Dec 2026). Each member's client used to
    open its own HTTP/2 connection, which its table's reads then shared across 8 threads; HTTP/2 connections aren't
    safe for that and reads failed now and then ("Received pseudo-header in trailer", "Resource temporarily
    unavailable"), leaving gaps in a page. HTTP/1.1 connections are safe across threads, and kept open between
    requests. The pool holds no sign-in: each request carries its member's own token."""
    global _http
    with _http_lock:
        if _http is None:
            import httpx

            _http = httpx.Client(http2=False, follow_redirects=True, timeout=httpx.Timeout(120, connect=10),
                                 limits=httpx.Limits(max_connections=60, max_keepalive_connections=20))
        return _http


def _client(token: str):
    from supabase import create_client
    from supabase.lib.client_options import SyncClientOptions

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_ANON_KEY", "")
    if not url or not key:
        raise HTTPException(503, "The service isn't set up yet.")
    db = create_client(url, key, options=SyncClientOptions(httpx_client=_shared_http()))
    db.postgrest.auth(token)          # read as the member: the row rules apply
    return db


def member(authorization: str = Header("")) -> Member:
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if not token:
        raise HTTPException(401, "Sign in first.")
    db = _client(token)
    hit = _seen.get(token)
    if hit and time.time() - hit[1] < 300:
        return Member(hit[0], db, token)
    try:
        got = db.auth.get_user(token)
        uid = got.user.id if got and got.user else None
    except Exception:
        uid = None
    if not uid:
        raise HTTPException(401, "Your sign-in has expired. Please sign in again.")
    if len(_seen) > 5000:
        _seen.clear()
    _seen[token] = (uid, time.time())
    return Member(uid, db, token)


def _claims(token: str) -> dict:
    """The sign-in's own claims (the token was checked with Supabase in member(), so it is only read here)."""
    import base64
    import json as _json

    try:
        part = token.split(".")[1]
        return _json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except Exception:
        return {}


def two_step(who: Member) -> None:
    """🔐 Trading needs a sign-in that passed two-step (6 Dec 2026, Angus: enforced for write access): the sign-in's
    assurance level must be aal2, which Supabase only gives after a code from the member's authenticator app."""
    if _claims(who.token).get("aal") != "aal2":
        raise HTTPException(403, "two_step")


def _parse_key(key: str) -> tuple[str, str]:
    kind, _, aid = str(key or "").partition("|")
    if kind not in ("Crypto", "Stock") or not aid or len(aid) > 80:
        raise HTTPException(400, "Unknown asset.")
    return ("crypto" if kind == "Crypto" else "equity"), aid


class Cache:
    """Answers kept for ttl seconds, at most size of them. Expired answers are let go as soon as they expire (10 Dec
    2026: they used to stay until the cache was full, e.g. 2,000 snapshots kept 45 seconds each, so the service's
    memory climbed for hours until Render restarted it at its 512 MB limit)."""

    def __init__(self, ttl: float, size: int = 500):
        self.ttl, self.size, self.data, self.lock = ttl, size, {}, threading.Lock()
        self.swept = time.time()

    def get(self, key):
        with self.lock:
            hit = self.data.get(key)
            if hit and time.time() - hit[0] >= self.ttl:
                self.data.pop(key, None)
                return None
            return hit[1] if hit else None

    def _sweep(self, now: float) -> None:
        """Let go of every expired answer, at most once every few seconds (the caller holds the lock)."""
        if now - self.swept < min(self.ttl, 30):
            return
        self.swept = now
        for k in [k for k, (at, _) in self.data.items() if now - at >= self.ttl]:
            self.data.pop(k, None)

    def drop(self, keep):
        """Forget every entry whose key keep() rejects (e.g. one member's tables after they change a funnel)."""
        with self.lock:
            for k in [k for k in self.data if not keep(k)]:
                self.data.pop(k, None)

    def put(self, key, value):
        with self.lock:
            self._sweep(time.time())
            self.data.pop(key, None)              # a refreshed answer goes to the back of the line
            if len(self.data) >= self.size:
                self.data.pop(next(iter(self.data)))
            self.data[key] = (time.time(), value)
        return value


@app.on_event("startup")
def _warm_up():
    """Load the heavy calculation modules behind the scenes as soon as the service starts, so the first member to
    open a table or a chart doesn't wait for Python to import them (25 Nov 2026: a cold table took 25 seconds)."""
    def warm():
        started = time.time()
        for name in ("pandas", "scoring", "signals_view", "group_readings", "stored_readings", "signal_groups", "prism",
                     "table_columns", "funnel_view", "funnel_runner", "market_store", "lw_chart", "chart_candles",
                     "chart_indicators", "tides", "tides_view", "macro_calendar", "market_overview", "perspectives"):
            try:
                __import__(name)
            except Exception as exc:
                print(f"warm-up: {name} failed ({type(exc).__name__})", flush=True)
        print(f"warm-up: modules loaded in {time.time() - started:.1f}s", flush=True)
    threading.Thread(target=warm, daemon=True).start()
    threading.Thread(target=_memory_log, daemon=True).start()
    try:          # 🎫 trade notifications for the eToro demo (service/demo_watch.py), 21 Dec 2026
        from service import demo_watch
        demo_watch.start()
    except Exception as exc:
        print(f"demo watch: not started ({type(exc).__name__})", flush=True)
    try:          # the Tides signals read the daily record after 29 Oct 2024 from tides_daily (public read); without a
        import tides_store     # client they only saw the saved history and answered "stale" (12 Dec 2026)
        from supabase import create_client

        url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_ANON_KEY", "")
        if url and key:
            tides_store.configure(create_client(url, key))
    except Exception as exc:
        print(f"Tides daily record not connected ({type(exc).__name__})", flush=True)
    try:                                   # 📚 the order-book heatmap's recorder (Bitcoin and Ethereum)
        from service import orderbook
        orderbook.start()
        from service import crowding
        crowding.start()
        from service import insight_coins
        insight_coins.start()
    except Exception as exc:
        print(f"orderbook recorder not started ({type(exc).__name__})", flush=True)


_STARTED = datetime.now(timezone.utc).isoformat()        # a page whose read failed asks this, to tell a restart from a fault


@app.get("/health")
def health():
    return {"ok": True, "at": datetime.now(timezone.utc).isoformat(), "started": _STARTED, "commit": os.environ.get("RENDER_GIT_COMMIT", "")[:7]}


# ---- 🔐 research price files for our own GitHub jobs (25 Dec 2026, service/research_files.py) ------------------------

class ResearchFilesAsk(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=12)


@app.post("/jobs/research-files")
def research_files_links(ask: ResearchFilesAsk, authorization: str = Header("")):
    from service import research_files as rf

    try:
        name = rf.job(authorization.removeprefix("Bearer ").strip())
    except rf.Refused as exc:
        if "keys" in str(exc):
            raise HTTPException(503, "Try again shortly.")
        raise HTTPException(403, "Not one of our jobs.")
    db = rf.database()
    if db is None:
        raise HTTPException(503, "The research store isn't set up here.")
    try:
        files = rf.links(db, ask.paths)
    except LookupError:
        raise HTTPException(404, "No such files.")
    except Exception as exc:
        print(f"research files: {type(exc).__name__}", flush=True)
        raise HTTPException(502, "The research store isn't answering.")
    print(f"research files: {len(files)} links for {name}", flush=True)
    return {"files": files}


# ---- 🔁 Binance relay (28 Nov 2026) --------------------------------------------------------------------------------
# Binance turns away servers in the US, where the background worker runs; this service is in Singapore. The worker
# signs each read-only request with the member's key and sends it here; this passes it to Binance as it is and hands
# back the answer. The secret never comes here (only the request's signature), only three read-only addresses are
# allowed, and only callers holding BINANCE_RELAY_TOKEN (the worker) may use it. Nothing is logged or kept.

class RelayAsk(BaseModel):
    path: str = Field(..., max_length=60)
    query: str = Field(..., max_length=2000)
    api_key: str = Field(..., max_length=200)


_RELAY_PATHS = {"/api/v3/account", "/api/v3/myTrades", "/sapi/v1/convert/tradeFlow", "/sapi/v1/account/apiRestrictions"}


@app.post("/relay/binance")
def binance_relay(ask: RelayAsk, x_relay_token: str = Header("")):
    import hmac as _hmac

    import requests as _rq

    token = (os.getenv("BINANCE_RELAY_TOKEN") or "").strip()
    if not token or not _hmac.compare_digest(token, x_relay_token or ""):
        raise HTTPException(403, "Not allowed.")
    if ask.path not in _RELAY_PATHS or "signature=" not in ask.query:
        raise HTTPException(400, "Not a relayed address.")
    try:
        r = _rq.get(f"https://api.binance.com{ask.path}?{ask.query}", headers={"X-MBX-APIKEY": ask.api_key}, timeout=40)
    except Exception:
        raise HTTPException(502, "Binance isn't answering.")
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


# ---- the member's Sets on one asset --------------------------------------------------------------------------------

SETS_MAX = 12
_sets_cache = Cache(600)


def saved_configs(db) -> list[dict]:
    import signal_groups_inspector as gi

    saved, _ = gi.saved_configs(db)
    return saved or []


@app.get("/asset/sets")
def asset_sets(key: str = Query(...), who: Member = Depends(member)):
    kind, aid = _parse_key(key)
    cached = _sets_cache.get((who.id, key))
    if cached is not None:
        return cached
    import prism
    import signal_library as sl
    from signal_library import loaders

    started = time.time()
    own = [c for c in saved_configs(who.db) if c.get("kind") == "set" and c.get("owner_id") == who.id]
    out = []
    ctx = lambda k, i: sl.DataContext(k, i, derivatives_loader=loaders.derivatives_loader(who.db), news_loader=loaders.news_loader(who.db),     # noqa: E731
                                      sentiment_loader=loaders.sentiment_loader(who.db),
                                      options_loader=loaders.options_loader(who.db))
    market = lambda scope: sl.DataContext("market", scope.split(":", 1)[1],                             # noqa: E731
                                          flows_loader=loaders.flows_loader(who.db),
                                          sentiment_loader=loaders.sentiment_loader(who.db))
    for c in own[:SETS_MAX]:
        doc = c["versions"][-1]["body"]
        try:
            import prism_scans as ps
            _chart, direction = ps.run_settings({"set_body": doc, "set_source": {}})   # both ways on its usual chart
            rows = prism.run_now(doc, [(kind, aid, aid)], live_context=ctx, market_context=market, direction=direction)
            r = rows[0] if rows else {}
            out.append({"id": c["id"], "name": c.get("name") or doc.get("name"), "answer": r.get("answer", "unknown"),
                        "why": r.get("reason") or "", "how_sure": r.get("how_sure") or "",
                        "lines": r.get("lines") or {},
                        **{side: {"answer": r[side]["answer"], "why": r[side]["reason"]}
                           for side in ("long", "short") if isinstance(r.get(side), dict)}})
        except Exception as exc:
            out.append({"id": c["id"], "name": c.get("name") or doc.get("name"), "answer": "unknown",
                        "why": str(exc)[:200], "how_sure": "", "lines": {}})
    print(f"sets: {len(out)} checked in {time.time() - started:.1f}s", flush=True)
    return _sets_cache.put((who.id, key), {"sets": out, "more": max(0, len(own) - SETS_MAX),
                                           "at": datetime.now(timezone.utc).isoformat()})


@app.get("/asset/rate")
def asset_rate(key: str = Query(..., max_length=80), who: Member = Depends(member)):
    """🏛️ The asset page's "Next rate decision" box (phase 5 C1, design approved by Angus 16 Dec 2026): the next
    scheduled decision of the banks of the currencies the asset trades in, and whether Rocks ahead is on. None for an
    asset whose only bank is the Fed (US shares, crypto, commodities)."""
    import rocks

    kind, aid = _parse_key(key)
    return {"box": rocks.box(str(aid), kind)}


@app.get("/asset/earnings")
def asset_earnings(key: str = Query(..., max_length=80), who: Member = Depends(member)):
    """📅 A share's next earnings report for the "Next company event" box (phase 5 C2, design approved by Angus
    16 Dec 2026): date as known today, report time, estimated/overdue, and whether Rocks ahead is on."""
    import rocks

    kind, aid = _parse_key(key)
    if kind != "equity":
        return {"box": None}
    return {"box": rocks.earnings_box(str(aid))}


_matrix_cache = Cache(1800, 300)


@app.get("/asset/matrix")
def asset_matrix(key: str = Query(...), who: Member = Depends(member)):
    """▦ The last 30 days: price, each reading and the member's own Groups and Sets on the same dates (service/matrix.py)."""
    kind, aid = _parse_key(key)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cached = _matrix_cache.get((who.id, key, day))
    if cached is not None:
        return cached
    from service import matrix as mx

    return _matrix_cache.put((who.id, key, day), mx.build(who.db, who.id, kind, aid))


_options_cache = Cache(1800, 300)


@app.get("/asset/options")
def asset_options(key: str = Query(...), price: float = Query(..., gt=0), who: Member = Depends(member)):
    """🧲 A stock's options positioning (walls, put/call, gamma by strike and the flip) and its short interest, from
    Yahoo (options_levels.py, as the classic app showed them)."""
    kind, aid = _parse_key(key)
    if kind != "equity":
        raise HTTPException(400, "Options positioning is for stocks.")
    hit = _options_cache.get(aid.upper())
    if hit is not None:
        return hit
    import options_levels as ol

    today = datetime.now(timezone.utc).date()
    si = ol.load_short_interest(aid)
    short = None if not si else {**si, "as_of": si["as_of"].isoformat() if si.get("as_of") else None}
    rows, expiries, error = ol.load_rows(aid, today)
    out = {"short": short, "expiries": expiries, "error": error, "summary": None, "kept_from": None}
    if not error:
        summary = ol.summarize(rows, float(price), today)
        if summary.get("ok"):
            out["summary"] = summary
            kept = ol.last_stale_from()
            out["kept_from"] = datetime.fromtimestamp(kept, timezone.utc).isoformat() if kept else None
        else:
            out["error"] = "Not enough options data to show positioning yet."
    print(f"options: {len(rows)} lines, {len(expiries)} expiries", flush=True)
    return _options_cache.put(aid.upper(), out) if out["summary"] else out


_kline_cache = Cache(60, 20)


@app.get("/asset/orderbook")
def asset_orderbook(key: str = Query(...), who: Member = Depends(member)):
    """📚 The order-book heatmap for Bitcoin or Ethereum (service/orderbook.py): the recorded order book over the
    last 24 hours and the 5-minute candles from Binance futures for the same span."""
    import requests
    from service import orderbook

    out = orderbook.heat(key)
    if not out.get("available"):
        return out
    sym = out["symbol"]
    candles = _kline_cache.get(sym)
    if candles is None:
        try:
            r = requests.get(f"https://fapi.binance.com/fapi/v1/klines?symbol={sym}&interval=5m&limit=288", timeout=15)
            candles = [[int(k[0]) // 1000, float(k[1]), float(k[2]), float(k[3]), float(k[4])] for k in r.json()]
            _kline_cache.put(sym, candles)
        except Exception:
            candles = []
    out["candles"] = candles
    return out


_stack_cache = Cache(900, 200)
STACK_EXPIRIES = {"crypto": 9, "stock": 8}
STACK_BINS = 40


@app.get("/asset/maxpain_stack")
def asset_maxpain_stack(key: str = Query(...), price: float = Query(0.0, ge=0), who: Member = Depends(member)):
    """🎯 Max pain across the next expiries (5 Dec 2026, Angus's 'slices in time'): for each expiry, open interest by
    strike on one shared strike range (calls and puts), its max pain and its total, nearest first. Bitcoin and
    Ethereum come from one Deribit book; a stock needs one Yahoo chain per expiry, so the next eight."""
    import max_pain as mp

    kind, aid = _parse_key(key)
    market = mp.options_market("Crypto" if kind == "crypto" else "Stock", aid)
    if not market:
        return {"available": False}
    hit = _stack_cache.get(market)
    if hit is not None:
        return hit
    started = time.time()
    pairs, error = mp.list_expiries(market)
    if error or not pairs:
        return {"available": True, "slices": [], "error": error}
    today = datetime.now(timezone.utc).date().isoformat()
    wanted = [v for v, _ in pairs if v > today][: STACK_EXPIRIES["crypto" if market.startswith("crypto:") else "stock"]]
    chains, spot = [], None
    for exp in wanted:
        calls, puts, underlying, err = mp.load_open_interest(market, exp)
        if err or not (calls or puts):
            continue
        total = sum(calls.values()) + sum(puts.values())
        if market.startswith("stock:") and total < 500:
            continue
        spot = spot or (float(underlying) if underlying else None)
        chains.append((exp, calls, puts, mp.pain_strike(calls, puts), total))
    spot = spot or (price or None)
    if not chains:
        return {"available": True, "slices": [], "spot": spot}
    # one strike range for every slice: where most of the open interest sits (5th to 95th percentile), always taking
    # in the price and every max pain
    weights = sorted((k, v) for _, c, p_, _, _ in chains for book in (c, p_) for k, v in book.items() if v > 0)
    whole = sum(v for _, v in weights) or 1.0

    def at(share):
        run = 0.0
        for k, v in weights:
            run += v
            if run >= share * whole:
                return k
        return weights[-1][0]
    lo, hi = at(0.05), at(0.95)
    marks = [m for *_, m, _ in chains if m is not None] + ([spot] if spot else [])
    lo, hi = min([lo] + marks), max([hi] + marks)
    pad = (hi - lo) * 0.04 or 1.0
    lo, hi = lo - pad, hi + pad
    width = (hi - lo) / STACK_BINS

    def binned(book):
        out = [0.0] * STACK_BINS
        for k, v in book.items():
            if lo <= k <= hi:
                out[min(STACK_BINS - 1, int((k - lo) / width))] += float(v)
        return [round(x, 2) for x in out]
    slices = [{"expiry": exp, "max_pain": m, "total": round(total, 2), "calls": binned(c), "puts": binned(p_)}
              for exp, c, p_, m, total in chains]
    out = {"available": True, "spot": spot, "lo": lo, "hi": hi, "bins": STACK_BINS, "slices": slices,
           "unit": "coins" if market.startswith("crypto:") else "contracts", "at": datetime.now(timezone.utc).isoformat()}
    print(f"maxpain stack: {len(slices)} expiries in {time.time() - started:.1f}s", flush=True)
    return _stack_cache.put(market, out)


_past_cache = Cache(6 * 3600, 600)


@app.get("/asset/readings_past")
def asset_readings_past(key: str = Query(...), days: int = Query(120, ge=10, le=200), who: Member = Depends(member)):
    """📈 Trend, Stretch and Flow on each of the last days (5 Dec 2026), each worked out from the prices up to that day
    (the Signal matrix's replay): the readings' four-month line on the asset page reaches back before the daily record
    (readings_daily) began. The page uses the recorded day wherever there is one."""
    import signal_matrix as sm
    from service.matrix import _stored_frame

    kind, aid = _parse_key(key)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    hit = _past_cache.get((key, days, day))
    if hit is not None:
        return hit
    started = time.time()
    frame = _stored_frame(who.db, kind, aid)
    if frame is None:
        return {"days": []}
    m = sm.build_matrix(frame.tail(400 + days), kind, {}, 1, days)
    ids = {"📈 Trend": "trend", "🎯 Stretch": "stretch", "🔊 Flow": "flow"}
    rows = {ids[r["name"]]: r["values"] for r in m["rows"] if r["name"] in ids}
    out = {"days": [{"day": d, **{k: (None if v[i] is None else round(v[i])) for k, v in rows.items()}}
                    for i, d in enumerate(m["dates"])]}
    print(f"readings past: {len(out['days'])} days in {time.time() - started:.1f}s", flush=True)
    return _past_cache.put((key, days, day), out)


_pain_cache = Cache(900, 400)


@app.get("/asset/maxpain")
def asset_maxpain(key: str = Query(...), expiry: str = Query(""), price: float = Query(0.0, ge=0),
                  who: Member = Depends(member)):
    """🎯 Max pain for one expiry, as the classic app showed it (5 Dec 2026): the expiries to choose from, open interest
    by strike (calls and puts) near the price, the max pain strike from the full chain, and the price beside it.
    Stocks from Yahoo, Bitcoin and Ethereum from Deribit (max_pain.py)."""
    import max_pain as mp

    kind, aid = _parse_key(key)
    market = mp.options_market("Crypto" if kind == "crypto" else "Stock", aid)
    if not market:
        return {"available": False}
    hit = _pain_cache.get((market, expiry))
    if hit is not None:
        return hit
    pairs, error = mp.list_expiries(market)
    out = {"available": True, "expiries": [list(x) for x in pairs], "error": error, "at": datetime.now(timezone.utc).isoformat()}
    if error or not pairs:
        return out
    values = [v for v, _ in pairs]
    today = datetime.now(timezone.utc).date().isoformat()
    # the nearest expiry after today (on its last day a stock option often shows no open interest at all)
    chosen = expiry if expiry in values else next((v for v in values if v > today), values[0])
    calls, puts, underlying, chain_error = mp.load_open_interest(market, chosen)
    out.update({"expiry": chosen, "error": chain_error})
    if chain_error or (not calls and not puts):
        out["empty"] = not chain_error
        return out
    total = sum(calls.values()) + sum(puts.values())
    if market.startswith("stock:") and total < 500:
        out.update({"thin": True, "total": total})
        return out
    level = mp.pain_strike(calls, puts)
    spot = float(underlying) if underlying else (price or None)
    shown = mp.window_strikes(list(calls) + list(puts), spot, level)
    kept = mp.stale_since(market, chosen)
    out.update({"max_pain": level, "spot": spot, "spot_is_index": bool(underlying), "total": total,
                "strikes": [[s, float(calls.get(s, 0.0)), float(puts.get(s, 0.0))] for s in shown],
                "all_strikes": len(set(calls) | set(puts)),
                "kept_from": datetime.fromtimestamp(kept, timezone.utc).isoformat() if kept else None,
                "unit": "coins" if market.startswith("crypto:") else "contracts"})
    print(f"maxpain: {len(shown)} strikes shown of {out['all_strikes']}", flush=True)
    return _pain_cache.put((market, chosen), _pain_cache.put((market, expiry), out))


# ---- Sonar for the candles on screen ---------------------------------------------------------------------------------

class Candles(BaseModel):
    time: list[int] = Field(..., max_length=3000)
    open: list[float]
    high: list[float]
    low: list[float]
    close: list[float]
    volume: list[float]


@app.post("/sonar")
def sonar(c: Candles, who: Member = Depends(member)):
    import pandas as pd

    import chart_indicators as ci

    n = len(c.time)
    if n < 40 or any(len(x) != n for x in (c.open, c.high, c.low, c.close, c.volume)):
        raise HTTPException(400, "Not enough candles.")
    df = pd.DataFrame({"open": c.open, "high": c.high, "low": c.low, "close": c.close, "volume": c.volume},
                      index=pd.to_datetime(c.time, unit="s", utc=True))
    mc = ci.cipher_b(df)
    clean = lambda s: [None if pd.isna(v) else round(float(v), 3) for v in s]                    # noqa: E731
    flags = lambda s: [bool(v) if not pd.isna(v) else False for v in s]                          # noqa: E731
    return {"time": c.time, "wt1": clean(mc["mc_wt1"]), "wt2": clean(mc["mc_wt2"]), "mf": clean(mc["mc_mf"]),
            "buy": flags(mc["mc_buy"]), "sell": flags(mc["mc_sell"]), "cross": [int(v or 0) for v in mc["mc_cross"]]}


# ---- 📸 Snapshot -----------------------------------------------------------------------------------------------

_snap_cache = Cache(45, 2000)


@app.get("/snapshot")
def snapshot(lang: str = Query("en", max_length=8), save: bool = Query(False), who: Member = Depends(member)):
    """Every part of Snapshot. save=true (the first look of a browser session) keeps this visit's readings and
    Candidates as the account's last visit, as the classic page does once a session."""
    from service import snapshot as snap

    if not save:
        hit = _snap_cache.get((who.id, lang))
        if hit is not None:
            return hit
    return _snap_cache.put((who.id, lang), snap.build(who.db, who.id, lang, save))


# ---- 🧩 Lattice: the Group and Set editors ---------------------------------------------------------------------------

class LatticeAsk(BaseModel):
    model: dict | None = None
    start: str | None = Field(None, max_length=80)
    source_id: str | None = Field(None, max_length=60)
    expected_version: int | None = None
    kind: str | None = Field(None, max_length=10)
    asset: str | None = Field(None, max_length=90)
    chart: str | None = Field(None, max_length=4)          # a Group with a chart setting: the chart to read (19 Dec)
    raw: str | None = Field(None, max_length=400)
    lang: str = Field("en", max_length=8)


_lattice_static = Cache(600, 500)


@app.get("/lattice/group/static")
def lattice_group_static(lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import lattice as lat

    hit = _lattice_static.get((who.id, lang))
    return hit if hit is not None else _lattice_static.put((who.id, lang), lat.group_static(who.db, who.id, lang))


@app.get("/lattice/map")
def lattice_map(lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    """Canvas's map strip: signals → provided Groups → Sets → funnels, with every link (signal_map.py)."""
    import signal_map

    return signal_map.translated(lang)


@app.get("/lattice/{kind}/sources")
def lattice_sources(kind: str, lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import lattice as lat

    if kind not in ("group", "set"):
        raise HTTPException(404, "Unknown editor.")
    return lat.group_sources(who.db, who.id, lang) if kind == "group" else lat.set_sources(who.db, who.id, lang)


@app.post("/lattice/{kind}/{action}")
def lattice_action(kind: str, action: str, ask: LatticeAsk, who: Member = Depends(member)):
    from service import lattice as lat

    lang = ask.lang
    if kind == "group" and action == "open":
        return lat.group_open(who.db, who.id, ask.start or "new", lang)
    if kind == "group" and action == "screen":
        return lat.group_screen(ask.model, lang)
    if kind == "group" and action == "save":
        return lat.group_save(who.db, who.id, ask.model, ask.source_id, ask.expected_version, lang)
    if kind == "group" and action == "try":
        akind, aid = _parse_key(ask.asset or "")
        return lat.group_try(who.db, ask.model, akind, aid, lang, ask.chart)
    if kind == "set" and action == "open":
        return lat.set_open(who.db, who.id, ask.start or "new", lang)
    if kind == "set" and action == "screen":
        return lat.set_screen(who.db, who.id, ask.model, lang)
    if kind == "set" and action == "save":
        return lat.set_save(who.db, who.id, ask.model, ask.source_id, ask.expected_version, lang)
    if kind == "set" and action == "search":
        return lat.set_search(ask.raw or "") or {}
    if kind == "set" and action in ("study", "study-ask"):
        return lat.study(who.db, who.id, ask.source_id or "", action == "study-ask", lang)
    if action == "delete-check" and kind in ("group", "set"):
        return lat.delete_check(who.db, who.id, kind, ask.source_id or "", lang)
    raise HTTPException(404, "Unknown action.")


# ---- 🔎 Prism Scan: the scans board ---------------------------------------------------------------------------------

class PrismBoardAsk(BaseModel):
    results: dict | None = None
    history: str | None = Field(None, max_length=60)
    open_new: str | None = Field(None, max_length=60)
    focus_set: str | None = Field(None, max_length=120)
    lang: str = Field("en", max_length=8)


class PrismAct(BaseModel):
    action: dict
    lang: str = Field("en", max_length=8)


@app.post("/prism/board")
def prism_board(ask: PrismBoardAsk, who: Member = Depends(member)):
    from service import prism_page

    return prism_page.board(who.db, who.id, ask.lang, ask.results, ask.open_new, ask.focus_set, ask.history)


class PrismHistoryAsk(BaseModel):
    scan: str = Field(..., max_length=60)
    top: str | None = Field(None, max_length=120)
    years: str = Field("1Y", max_length=4)
    dark: bool = False
    show_no: bool = False
    lang: str = Field("en", max_length=8)


@app.post("/prism/history/{step}")
def prism_history(step: str, ask: PrismHistoryAsk, who: Member = Depends(member)):
    """🕰️ Visualize History: start (each asset's last year), more (one step of older years), chart (the drawing)."""
    from service import prism_page

    if step == "start":
        return prism_page.history_start(who.db, who.id, ask.scan, ask.lang)
    if step == "more":
        return prism_page.history_more(who.db, who.id, ask.scan, ask.lang)
    if step == "chart":
        return prism_page.history_chart(who.db, who.id, ask.scan, ask.top or "", ask.years, ask.dark, ask.show_no, ask.lang)
    raise HTTPException(404, "Unknown step.")


@app.post("/prism/action")
def prism_action(ask: PrismAct, who: Member = Depends(member)):
    from service import prism_page

    return prism_page.action(who.db, who.id, ask.lang, ask.action)


# ---- 🔻 The funnel editor -----------------------------------------------------------------------------------------------

class FunnelAsk(BaseModel):
    key: str | None = Field(None, max_length=80)
    funnel: dict | None = None
    saved: dict | None = None
    scope: str = Field("", max_length=120)
    action: dict | None = None
    kind: str = Field("trend", max_length=24)   # "capitulation" is 12 (10 Dec 2026: its provided funnel answered 422)
    market: str = Field("crypto", max_length=10)
    direction: str = Field("long", max_length=10)
    id: str | None = Field(None, max_length=60)
    lang: str = Field("en", max_length=8)


_shape_charts = Cache(900, 200)


@app.get("/funnels/shape")
def funnels_shape(market: str = Query(...), pick: str | None = Query(None), who: Member = Depends(member)):
    """🔻 One funnel drawn as a funnel: the pool, each stage and Candidates, with their assets (service/funnel_shape.py)."""
    if market not in ("crypto", "equity", "commodity", "forex"):
        raise HTTPException(400, "Unknown market.")
    from service import funnel_shape as fs

    return fs.bands(who.db, who.id, market, pick)


@app.get("/funnels/news")
def funnels_news(market: str = Query(...), pick: str | None = Query(None), lang: str = Query("en", max_length=8),
                 who: Member = Depends(member)):
    """🚦 A news light for each asset holding a stage or a Candidate (service/funnel_news.py)."""
    if market not in ("crypto", "equity", "commodity", "forex"):
        raise HTTPException(400, "Unknown market.")
    import i18n
    from service import funnel_news as fnw

    with i18n.using(lang):
        return fnw.lights(who.db, who.id, market, pick)


@app.get("/funnels/charts")
def funnels_charts(market: str = Query(...), stage: str = Query(...), pick: str | None = Query(None),
                   who: Member = Depends(member)):
    """🔻 One band's assets in charts: daily candles with the funnel's daily Set's Yes days."""
    if market not in ("crypto", "equity", "commodity", "forex") or not re.fullmatch(r"pool|candidate|stage:\d{1,2}", stage):
        raise HTTPException(400, "Unknown stage.")
    key = (who.id, market, pick, stage)
    hit = _shape_charts.get(key)
    if hit is not None:
        return hit
    from service import funnel_shape as fs

    return _shape_charts.put(key, fs.charts(who.db, who.id, market, pick, stage))


@app.get("/funnels/asset")
def funnels_asset(key: str = Query(...), who: Member = Depends(member)):
    """🔻 This asset in each of the member's funnels: every stage's answer and close, since when, what's next, and a
    chart with the moment it reached its place (service/funnel_asset.py)."""
    kind, aid = _parse_key(key)
    from service import funnel_asset as fa

    return fa.build(who.db, who.id, kind, aid)


@app.get("/funnels/list")
def funnels_list(lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import funnels_page as fp

    return fp.listing(who.db, who.id, lang)


@app.post("/funnels/{step}")
def funnels_step(step: str, ask: FunnelAsk, who: Member = Depends(member)):
    """open (your funnel as the working copy), screen (its board, checks and what a save changes), apply (one change),
    provided (a provided funnel, read-only), save, delete."""
    from service import funnels_page as fp

    if step == "open":
        return fp.open_funnel(who.db, who.id, ask.key or "", ask.lang)
    if step in ("screen", "apply", "save") and not (ask.funnel and isinstance(ask.funnel.get("stages"), list)):
        raise HTTPException(400, "A funnel is needed.")
    if step == "screen":
        return fp.screen(who.db, who.id, ask.funnel, ask.saved, ask.scope, ask.lang)
    if step == "apply":
        return fp.apply(who.db, who.id, ask.funnel, ask.action or {}, ask.lang)
    if step == "provided":
        return fp.provided(who.db, who.id, ask.kind, ask.market, ask.direction, ask.lang)
    if step in ("save", "delete"):
        # The member's Watchlists tables and funnel overview were kept for a few minutes: start them afresh.
        from service import signals as sig
        sig.forget(who.id)
        _signals_cache.drop(lambda k: k[0] != who.id)
        return fp.save(who.db, who.id, ask.funnel, ask.lang) if step == "save" else fp.delete(who.db, who.id, ask.id or "", ask.lang)
    raise HTTPException(404, "Unknown step.")


# ---- 🧭 Soundings ------------------------------------------------------------------------------------------------------

_soundings_cache = Cache(3600, 100)


@app.get("/soundings/report")
def soundings_report(market: str = Query("crypto", max_length=10), lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import soundings_page as sp

    hit = _soundings_cache.get(("r", market, lang))
    if hit is not None:
        return hit
    got = sp.report(market, lang)
    # the chart's data comes from the private store: a page made while it couldn't be read is not kept
    return _soundings_cache.put(("r", market, lang), got) if got.get("coins") else got


@app.get("/soundings/chart")
def soundings_chart(market: str = Query("crypto", max_length=10), coin: str = Query(..., max_length=20),
                    period: str = Query("12m", max_length=6), target: str = Query("rise", max_length=5),
                    faded: bool = False, dark: bool = False, lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import soundings_page as sp

    key = ("c", market, coin, period, target, faded, dark, lang)
    hit = _soundings_cache.get(key)
    if hit is not None:
        return hit
    got = sp.chart(market, coin, period, target, faded, dark, lang)
    return _soundings_cache.put(key, got) if got.get("ready") else got


class SoundingSetAsk(BaseModel):
    condition: list[str] = Field(..., max_length=6)
    target: str = Field("rise", max_length=5)
    lift: float = 0
    later: float = 0
    lang: str = Field("en", max_length=8)


@app.post("/soundings/set")
def soundings_set(ask: SoundingSetAsk, who: Member = Depends(member)):
    from service import soundings_page as sp

    return sp.as_set(ask.condition, ask.target, ask.lift, ask.later, ask.lang)


# ---- 🛡️ Admin ---------------------------------------------------------------------------------------------------------

@app.get("/admin/status")
def admin_status(who: Member = Depends(member)):
    from service import admin_status as st

    out = st.status(who.db)
    if isinstance(out, dict):
        out["service_key"] = _service_key_works()
    return out


def _service_key_works() -> str:
    """Whether the service role key on Render works (6 Dec 2026): a harmless read through it. Says nothing else."""
    if not os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip():
        return "missing"
    try:
        from service import etoro_demo

        etoro_demo._db().rpc("demo_key", {"p_user": "00000000-0000-0000-0000-000000000000"}).execute()
        return "ok"
    except Exception as exc:
        return "refused" if "401" in str(exc) or "Invalid" in str(exc) or "JWT" in str(exc) else f"error {type(exc).__name__}"


# ---- 🎵 Admin › TikTok: post the daily video to MarketNavi's own TikTok account (tiktok_post.py) ------------------------

class TikTokConnect(BaseModel):
    code: str = Field("", max_length=600)


class TikTokPost(BaseModel):
    day: str = Field("", max_length=10)
    title: str = Field("", max_length=2200)
    privacy_level: str = Field("", max_length=40)
    allow_comment: bool = False
    allow_duet: bool = False
    allow_stitch: bool = False
    brand_content: bool = False
    brand_organic: bool = False
    aigc: bool = True


def _tiktok_admin(who: Member):
    try:
        if not bool(who.db.rpc("is_admin").execute().data):
            raise HTTPException(403, "Admins only.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(403, "Admins only.")


def _tiktok_tokens(who: Member) -> dict | None:
    """The kept tokens, renewed first when they are about to run out (and saved back)."""
    import tiktok_post as tk

    try:
        tokens = who.db.rpc("tiktok_tokens").execute().data
    except Exception:
        raise HTTPException(503, "Run sql/2026-12-24_tiktok.sql in the Supabase SQL editor first.")
    if not tokens:
        return None
    try:
        fresh = tk.refreshed(tokens)
    except tk.TikTokError as exc:
        raise HTTPException(400, str(exc))
    if fresh:
        tokens = {**tokens, **fresh}
        who.db.rpc("tiktok_save", {"p_tokens": tokens}).execute()
    return tokens


def _tiktok_video(day: str = "") -> dict | None:
    """The day's tall video (or the newest), with the TikTok caption the morning pack uses."""
    import social_post as sp

    try:
        d, entry, words = sp.latest(day or None)
    except Exception:
        return None
    links = sp.urls(d, entry.get("made_at"))
    return {"day": d, "url": links["tall"], "poster": links["tall_poster"], "seconds": int(entry.get("seconds") or 0),
            "caption": sp.captions(d, entry, words)["tiktok"]}


@app.get("/tiktok/start")
def tiktok_start(state: str = Query("", max_length=80), who: Member = Depends(member)):
    import tiktok_post as tk

    _tiktok_admin(who)
    if len(state) < 16:
        raise HTTPException(400, "Missing state.")
    try:
        return {"url": tk.authorize_url(state)}
    except tk.TikTokError as exc:
        raise HTTPException(400, str(exc))


@app.post("/tiktok/connect")
def tiktok_connect(ask: TikTokConnect, who: Member = Depends(member)):
    import tiktok_post as tk

    _tiktok_admin(who)
    try:
        tokens = tk.exchange(ask.code)
        tokens.update(tk.user_info(tokens))
    except tk.TikTokError as exc:
        raise HTTPException(400, str(exc))
    try:
        who.db.rpc("tiktok_save", {"p_tokens": tokens}).execute()
    except Exception:
        raise HTTPException(503, "Run sql/2026-12-24_tiktok.sql in the Supabase SQL editor first.")
    return {"ok": True, "account": {"display_name": tokens.get("display_name"), "avatar_url": tokens.get("avatar_url")}}


@app.get("/tiktok/account")
def tiktok_account(day: str = Query("", max_length=10), who: Member = Depends(member)):
    import tiktok_post as tk

    _tiktok_admin(who)
    out = {"configured": tk.configured(), "connected": False, "account": None, "creator": None, "video": _tiktok_video(day)}
    tokens = _tiktok_tokens(who) if out["configured"] else None
    if tokens:
        out["connected"] = True
        out["account"] = {"display_name": tokens.get("display_name"), "avatar_url": tokens.get("avatar_url")}
        try:
            out["creator"] = tk.creator_info(tokens)
        except tk.TikTokError as exc:
            out["creator_error"] = str(exc)
    return out


@app.post("/tiktok/disconnect")
def tiktok_disconnect(who: Member = Depends(member)):
    import tiktok_post as tk

    _tiktok_admin(who)
    try:
        tokens = who.db.rpc("tiktok_tokens").execute().data
        if tokens:
            tk.revoke(tokens)
        who.db.rpc("tiktok_forget").execute()
    except Exception:
        raise HTTPException(503, "Could not disconnect. Run sql/2026-12-24_tiktok.sql in the Supabase SQL editor first.")
    return {"ok": True}


@app.post("/tiktok/post")
def tiktok_post_video(ask: TikTokPost, who: Member = Depends(member)):
    import requests as rq
    import tiktok_post as tk

    _tiktok_admin(who)
    tokens = _tiktok_tokens(who)
    if not tokens:
        raise HTTPException(400, "Connect the TikTok account first.")
    video = _tiktok_video(ask.day)
    if not video:
        raise HTTPException(404, "No video for that day.")
    try:
        creator = tk.creator_info(tokens)
        if ask.privacy_level not in creator["privacy_options"]:
            raise tk.TikTokError("That audience isn't one TikTok allows for this account. Choose again.")
        if creator["max_seconds"] and video["seconds"] > creator["max_seconds"]:
            raise tk.TikTokError("The video is longer than TikTok allows for this account.")
        got = rq.get(video["url"], timeout=120)
        if got.status_code != 200:
            raise tk.TikTokError("Could not read the day's video file.")
        choices = ask.model_dump() if hasattr(ask, "model_dump") else ask.dict()
        choices["allow_comment"] = ask.allow_comment and not creator["comment_disabled"]
        choices["allow_duet"] = ask.allow_duet and not creator["duet_disabled"]
        choices["allow_stitch"] = ask.allow_stitch and not creator["stitch_disabled"]
        return {"publish_id": tk.post_video(tokens, got.content, choices)}
    except tk.TikTokError as exc:
        raise HTTPException(400, str(exc))


@app.get("/tiktok/status")
def tiktok_status(publish_id: str = Query("", max_length=120), who: Member = Depends(member)):
    import tiktok_post as tk

    _tiktok_admin(who)
    tokens = _tiktok_tokens(who)
    if not tokens:
        raise HTTPException(400, "Connect the TikTok account first.")
    try:
        return tk.status(tokens, publish_id)
    except tk.TikTokError as exc:
        raise HTTPException(400, str(exc))

# ---- ✍️ Beta NDA -------------------------------------------------------------------------------------------------------

class NdaSign(BaseModel):
    full_name: str = Field("", max_length=120)
    country: str = Field("", max_length=80)
    agreed: bool = False
    drawing: str = Field("", max_length=600_000)
    preview: bool = False


@app.get("/nda")
def nda_info(who: Member = Depends(member)):
    from service import nda_page

    return nda_page.info(who.db, who.token)


@app.get("/nda/pdf")
def nda_pdf(who: Member = Depends(member)):
    from service import nda_page

    got = nda_page.pdf()
    if not got:
        raise HTTPException(404, "No NDA is set up.")
    return Response(got[0], media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{got[1]}"'})


@app.post("/nda/sign")
def nda_sign(ask: NdaSign, request: Request, who: Member = Depends(member)):
    from service import nda_page

    ip = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (request.client.host if request.client else "")
    agent = (request.headers.get("user-agent") or "")[:400]
    return nda_page.sign(who.db, who.id, who.token, ask.full_name, ask.country, ask.agreed, ask.drawing, ask.preview, ip[:100], agent)


# ---- 🌊 Tides ----------------------------------------------------------------------------------------------------------

_tides_cache = Cache(300, 200)


@app.get("/tides")
def tides(lang: str = Query("en", max_length=8), range: str = Query("1Y", max_length=3), who: Member = Depends(member)):
    from service import tides_page

    hit = _tides_cache.get((lang, range))
    return hit if hit is not None else _tides_cache.put((lang, range), tides_page.build(who.db, lang, range))


# ---- ₿ 📈 the Signals tables ----------------------------------------------------------------------------------------------

_signals_cache = Cache(300, 2000)      # 5 minutes (8 Dec 2026, was 1); a watchlist change asks with fresh=true


@app.get("/signals")
def signals(market: str = Query(..., pattern="^(crypto|equity|commodity|forex)$"), lang: str = Query("en", max_length=8),
            mode: str | None = Query(None, pattern="^(watchlist|funnel|positions)$"), pick: str | None = Query(None, max_length=60),
            stage: str | None = Query(None, max_length=30), fresh: bool = Query(False), who: Member = Depends(member)):
    from service import signals as sig

    key = (who.id, market, lang, mode, pick, stage)
    hit = None if fresh else _signals_cache.get(key)
    return hit if hit is not None else _signals_cache.put(key, sig.build(who.db, who.id, market, lang, mode, pick, stage))


@app.get("/signals/columns")
def signal_columns(lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import signals as sig

    return sig.column_options(who.db, who.id, lang)


# ---- the Pro chart (the classic chart's data, built as the classic app builds it) --------------------------------------

class ChartAsk(BaseModel):
    key: str = Field(..., max_length=90)
    interval: str = Field("1D", max_length=4)
    range: str = Field("3M", max_length=4)
    indicators: list[str] = Field(default_factory=list, max_length=20)
    overlay: bool = False
    sonar_marks: list[str] | None = Field(None, max_length=12)
    dot_buildup: bool = False
    earnings: bool = True
    events: bool = True
    band: str | None = Field(None, max_length=80)
    band_no: bool = False
    dark: bool = False
    price_px: int = 460
    lang: str = Field("en", max_length=8)
    title: str = Field("", max_length=120)


def _asset_type(key: str) -> tuple[str, str]:
    kind, aid = _parse_key(key)
    return ("Crypto" if kind == "crypto" else "Stock"), aid


@app.get("/chart/options")
def chart_options(key: str = Query(...), lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    from service import pro_chart as pro

    asset_type, _ = _asset_type(key)
    return pro.options(who.db, who.id, asset_type, lang)


@app.post("/chart")
def chart(ask: ChartAsk, who: Member = Depends(member)):
    from service import pro_chart as pro

    asset_type, aid = _asset_type(ask.key)
    started = time.time()
    out = pro.payload(who.db, who.id, asset_type, aid, ask, ask.lang, ask.title)
    n = len(((out.get("payload") or {}).get("times")) or [])
    print(f"chart: {ask.interval}/{ask.range} {n} candles in {time.time() - started:.1f}s", flush=True)
    return out


@app.get("/trade/context")
def trade_context(key: str = Query(..., max_length=90, pattern=r"^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$"),
                  lang: str = Query("en", max_length=8), fast: bool = False, who: Member = Depends(member)):
    """🎫 Everything the trade ticket needs about one asset (service/trade_ticket.py). Places no order.
    fast=1 (23 Dec 2026, Angus: the page took ages to open): everything but the live eToro demo read, with
    demo_pending set when that read would be made, so the page shows at once and asks again for the full context."""
    from service import trade_ticket

    demo = _claims(who.token).get("aal") == "aal2"
    if demo:
        try:
            demo = bool(who.db.rpc("is_admin").execute().data)
        except Exception:
            demo = False
    if fast and demo:
        out = trade_ticket.context(who.db, who.id, key, lang, demo=False)
        if isinstance(out, dict) and out.get("ok"):
            out["demo_pending"] = True
        return out
    return trade_ticket.context(who.db, who.id, key, lang, demo=demo)


class TicketOrder(BaseModel):
    price: float = Field(..., gt=0, allow_inf_nan=False)
    amount: float = Field(..., gt=0, allow_inf_nan=False)
    stop: float = Field(..., gt=0, allow_inf_nan=False)
    target: float | None = Field(None, gt=0, allow_inf_nan=False)
    requestId: str = Field("", max_length=40)


class TicketSend(BaseModel):
    key: str = Field(..., max_length=90, pattern=r"^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$")
    side: str = Field(..., max_length=6)
    orders: list[TicketOrder] = Field(..., max_length=5)
    more: bool = False
    whole: bool = False                                   # Bareboat: the take profit on the whole order, not a third
    split: str | None = Field(None, pattern=r"^(third|all|none)$")   # Settings › Trading: what happens at take profit 1
    note: dict = Field(default_factory=dict)              # what the ticket showed (kept with the plan record only)


class TicketMove(BaseModel):
    key: str = Field(..., max_length=90, pattern=r"^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$")
    stop: float


def _demo_trader(who: Member) -> None:
    """Ticket orders on the demo: a two-step sign-in, and an admin while trading is in testing (security review,
    21 Dec 2026: an admin who loses the role keeps a saved demo key, so the role is checked on every order)."""
    two_step(who)
    try:
        ok = bool(who.db.rpc("is_admin").execute().data)
    except Exception:
        ok = False
    if not ok:
        raise HTTPException(403, "admin")


@app.post("/trade/demo/send")
def trade_demo_send(ask: TicketSend, who: Member = Depends(member)):
    """🧪 Send the ticket's entry orders to the member's eToro demo account (demo money only; two-step sign-in)."""
    _demo_trader(who)
    from service import trade_ticket

    plan = {"side": ask.side, "orders": [o.model_dump() for o in ask.orders], "more": ask.more, "whole": ask.whole, "split": ask.split, "note": ask.note}
    return _lab(lambda lab: trade_ticket.send_demo(who.db, who.id, ask.key, plan))


class TicketPrepare(BaseModel):
    key: str = Field(..., max_length=90, pattern=r"^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$")
    side: str = Field(..., pattern=r"^(long|short)$")
    platform: str = Field(..., pattern=r"^(etoro|binance|coinbase|kraken)$")
    connection_id: str | None = Field(None, pattern=r"^[0-9a-f-]{36}$")
    orders: list[TicketOrder] = Field(..., min_length=1, max_length=5)
    note: dict = Field(default_factory=dict)


@app.post("/trade/plan/save")
def trade_plan_save(ask: TicketPrepare, who: Member = Depends(member)):
    """🎫 Save a real account's plan from the ticket, to be linked to the position once the member opens it there."""
    _demo_trader(who)                                   # the ticket is admins-only with a two-step sign-in for now
    from service import trade_ticket

    kind_word, _, aid = ask.key.partition("|")
    asset_type = "Crypto" if kind_word == "Crypto" else "Stock"
    _, symbol = trade_ticket._names(who.db, asset_type, aid, {})
    try:
        pid = trade_ticket.prepare_plan(who.db, who.id, ask.key, symbol or aid, ask.platform,
                                        {"side": ask.side, "orders": [o.model_dump() for o in ask.orders], "note": ask.note},
                                        ask.connection_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    return {"ok": True, "plan_id": pid}


class TicketSnooze(BaseModel):
    plan_id: int
    days: int = Field(..., ge=1, le=14)


@app.post("/trade/demo/snooze")
def trade_demo_snooze(ask: TicketSnooze, who: Member = Depends(member)):
    """🎫 Snooze a plan's cleanup reminder (its waiting orders stay on eToro)."""
    _demo_trader(who)
    from service import etoro_demo, trade_ticket

    try:
        return trade_ticket.snooze_demo(etoro_demo._db(), who.id, ask.plan_id, ask.days)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/trade/demo/journal-sync")
def trade_demo_journal_sync(who: Member = Depends(member)):
    """🧪 Read the member's eToro demo account into the Journal now (demo tables only; two-step sign-in)."""
    two_step(who)
    from service import demo_journal

    return _lab(lambda lab: demo_journal.sync(who.id))


@app.get("/trade/demo/open")
def trade_demo_open(who: Member = Depends(member)):
    """⛵ What is open on the member's eToro demo now, as the Trade Log's Open now (two-step sign-in; read only)."""
    two_step(who)
    from service import demo_journal

    return {"open": _lab(lambda lab: demo_journal.open_summary(who.id))}


@app.post("/trade/demo/move/{position_id}")
def trade_demo_move(position_id: int, ask: TicketMove, who: Member = Depends(member)):
    """🧪 Move a demo position's safety exit closer (never further away; checked on the server)."""
    _demo_trader(who)
    from service import trade_ticket

    return _lab(lambda lab: trade_ticket.move_demo(who.db, who.id, ask.key, position_id, ask.stop))


class TicketTarget(BaseModel):
    key: str = Field(..., max_length=90, pattern=r"^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$")
    target: float | None = Field(None, gt=0, allow_inf_nan=False)       # none: remove the take profit


@app.post("/trade/demo/target/{position_id}")
def trade_demo_target(position_id: int, ask: TicketTarget, who: Member = Depends(member)):
    """🧪 Set, change or remove a demo position's take profit (on the profit side of today's price; checked here)."""
    _demo_trader(who)
    from service import trade_ticket

    return _lab(lambda lab: trade_ticket.target_demo(who.db, who.id, ask.key, position_id, ask.target))


@app.get("/ladder")
def ladder(key: str = Query(..., max_length=90), interval: str = Query("1D", max_length=4), range: str = Query("3M", max_length=4),
           who: Member = Depends(member)):
    """🪜 The ladder helper's numbers for one asset: latest daily close and ATR 14, regime, last swings."""
    from service import pro_chart as pro

    asset_type, aid = _asset_type(key)
    return pro.ladder(who.db, asset_type, aid, interval, range)


# ---- topic search across the news and the member's Logbook -------------------------------------------------------------

_news = {"at": 0.0, "items": [], "lock": threading.Lock()}
NEWS_TTL = 900


def _load_news(db) -> list[dict]:
    """Every scored headline the app holds: each asset's and each market's news, about 8 per subject."""
    items = []
    page = 0
    while True:
        rows = (db.table("asset_market").select("asset_key,sentiment_report").not_.is_("sentiment_report", "null")
                .order("asset_key").range(page * 500, page * 500 + 499).execute().data or [])
        for r in rows:
            for h in ((r.get("sentiment_report") or {}).get("headlines") or []):
                items.append({**_headline(h), "subject": r["asset_key"]})
        if len(rows) < 500:
            break
        page += 1
    try:
        for r in db.table("market_mood").select("market_key,sentiment_report").execute().data or []:
            for h in ((r.get("sentiment_report") or {}).get("headlines") or []):
                items.append({**_headline(h), "subject": "Market|" + str(r.get("market_key"))})
    except Exception:
        pass
    seen, out = set(), []
    for it in items:
        if it["id"] in seen and it["subject"].startswith("Market|"):
            continue
        seen.add(it["id"])
        out.append(it)
    return out


def _headline(h: dict) -> dict:
    return {"id": str(h.get("id") or h.get("link") or ""), "title": str(h.get("title") or ""), "link": h.get("link"),
            "source": h.get("source") or "", "published_at": h.get("published_at") or "",
            "score": h.get("score"), "note": str(h.get("note") or ""), "tr": h.get("tr") or {}}


def news(db) -> list[dict]:
    with _news["lock"]:
        if time.time() - _news["at"] > NEWS_TTL or not _news["items"]:
            started = time.time()
            _news["items"] = _load_news(db)
            _news["at"] = time.time()
            print(f"news index: {len(_news['items'])} headlines in {time.time() - started:.1f}s", flush=True)
        return _news["items"]


def _terms(q: str) -> list[str]:
    return [w for w in re.findall(r"[\w$€£%.-]+", (q or "").lower()) if len(w) >= 2][:6]


def _hits(text: str, terms: list[str]) -> bool:
    low = text.lower()
    return all(re.search(r"(?<!\w)" + re.escape(t), low) for t in terms)


@app.get("/search")
def search(q: str = Query(..., min_length=2, max_length=80), who: Member = Depends(member)):
    terms = _terms(q)
    if not terms:
        raise HTTPException(400, "Type at least two letters.")
    found = [it for it in news(who.db) if _hits(it["title"] + " " + it["note"], terms)]
    found.sort(key=lambda it: it["published_at"], reverse=True)
    subjects: dict = {}
    for it in found:
        if not it["subject"].startswith("Market|"):
            subjects[it["subject"]] = subjects.get(it["subject"], 0) + 1
    scores = [float(it["score"]) for it in found if it.get("score") is not None]
    logbook = []
    try:
        rows = (who.db.table("navigator_logbook").select("day,kind,body").eq("owner_id", who.id)
                .order("day", desc=True).limit(60).execute().data or [])
        for r in rows:
            body = str(r.get("body") or "")
            m = re.search(r"(?i)(?<!\w)" + re.escape(terms[0]), body)
            if m and _hits(body, terms):
                a, b = max(0, m.start() - 90), min(len(body), m.end() + 110)
                logbook.append({"day": r.get("day"), "kind": r.get("kind") or "", "snippet": body[a:b].strip()})
    except Exception:
        pass
    print(f"search: {len(found)} headlines, {len(logbook)} logbook entries", flush=True)
    return {"q": q, "terms": terms, "news": found[:60], "count": len(found),
            "mood": round(sum(scores) / len(scores), 1) if scores else None,
            "assets": sorted(({"key": k, "articles": n} for k, n in subjects.items()), key=lambda x: -x["articles"])[:12],
            "logbook": logbook[:10]}


# ---- the AI Navigator ------------------------------------------------------------------------------------------------

@app.get("/ai")
def ai_choices(who: Member = Depends(member)):
    """The AIs the Navigator can use here (those with a key on this service), for Settings."""
    import ai_providers as ap

    return {"providers": [{"id": p, "label": ap.label(p)} for p in ap.PROVIDERS if ap.available(p)],
            "default": ap.USES["navigator"][1]}


class Turn(BaseModel):
    role: str
    content: str = Field(..., max_length=20000)


class Question(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    history: list[Turn] = Field(default_factory=list, max_length=40)
    language: str = "en"
    start: str = "panel"
    on_screen: str = Field("", max_length=4000)


_asked: dict = {}           # (user id, day) → questions asked today
_plans = Cache(900)


def daily_limit(db, uid: str) -> int:
    import plans

    plan = _plans.get(uid)
    if plan is None:
        try:
            rows = db.table("user_plans").select("plan").eq("user_id", uid).limit(1).execute().data or []
            plan = (rows[0].get("plan") if rows else None) or "pro"
        except Exception:
            plan = "pro"
        _plans.put(uid, plan)
    try:
        return int(plans.LIMITS[plan]["navigator_per_day"])
    except Exception:
        return 25


def _navigator_setup(q: Question, who: Member):
    """Everything an answer needs before the AI is asked: the daily limit, the person's AI, Sets, watchlist, the day's
    Tides and what is on screen. Raises the HTTP error the page shows."""
    import advisor
    import ai_providers
    import navigator as nav
    import navigator_tools
    import tides

    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    used = _asked.get((who.id, day), 0)
    limit = daily_limit(who.db, who.id)
    if used >= limit:
        raise HTTPException(429, f"limit:{limit}")
    try:
        prefs = who.db.table("user_preferences").select("crypto_watchlist,stock_watchlist,settings") \
            .eq("user_id", who.id).limit(1).execute().data or []
    except Exception:
        prefs = []
    p = prefs[0] if prefs else {}
    watch = {"crypto": p.get("crypto_watchlist") or {}, "stock": p.get("stock_watchlist") or {}}
    provider = ai_providers.pick("navigator", (p.get("settings") or {}).get("ai_navigator"))
    if not ai_providers.available(provider):
        raise HTTPException(503, "The AI Navigator isn't switched on yet.")
    saved = saved_configs(who.db)
    try:
        snap = tides.latest(who.db)
    except Exception:
        snap = None
    try:
        extra = nav.portfolio_context(who.db, who.id, watch)
    except Exception:
        extra = ""
    if q.on_screen.strip():
        extra = (extra + "\n\nOn the person's screen right now: " + q.on_screen.strip()).strip()

    # Each answer's tokens go on this member's account (the admin Members list), as in the classic app.
    def meter(provider_used, model_name, used_tokens):
        try:
            who.db.rpc("log_ai_use", {"p_provider": provider_used, "p_model": model_name, "p_input": used_tokens.get("input", 0),
                                      "p_output": used_tokens.get("output", 0), "p_cache_read": used_tokens.get("cache_read", 0),
                                      "p_cache_write": used_tokens.get("cache_write", 0)}).execute()
        except Exception:
            pass
    toolbox = navigator_tools.ToolBox(None, who.db, who.id, saved, watch)
    language = q.language if q.language in __import__("i18n").BY_CODE else "en"
    history = [{"role": t.role, "content": t.content} for t in q.history if t.role in ("user", "assistant")]

    def answer(on_event=None) -> str:
        import i18n

        ai_providers.set_meter(meter)
        try:
            with i18n.using(language):
                system = advisor.system_parts(saved, who.id, q.start if q.start in advisor.START else "panel", extra,
                                              market=nav.market_context(snap), app="new")
                return advisor.ask(history, q.question.strip(), system, provider=provider, tools=toolbox, on_event=on_event)
        finally:
            ai_providers.set_meter(None)          # the worker thread serves other members next

    return answer, toolbox, (who.id, day), used, limit


@app.post("/navigator")
def navigator(q: Question, who: Member = Depends(member)):
    answer, toolbox, key, used, limit = _navigator_setup(q, who)
    started = time.time()
    try:
        text = answer()
    except Exception as exc:
        print(f"navigator: failed after {time.time() - started:.1f}s ({type(exc).__name__})", flush=True)
        raise HTTPException(502, "The Navigator couldn't answer just now. Please try again.")
    _asked[key] = used + 1
    print(f"navigator: answered in {time.time() - started:.1f}s", flush=True)
    return {"answer": text, "notes": toolbox.notes, "draft": toolbox.draft, "used": used + 1, "limit": limit}


@app.post("/navigator/stream")
def navigator_stream(q: Question, who: Member = Depends(member)):
    """The same answer, written as it comes (29 Nov 2026: the wait for a whole answer felt slow). One JSON object per
    line: {"t": "text", "d": words}, {"t": "status", "d": …}, {"t": "reset"}, then {"t": "done", "answer", "notes",
    "used", "limit"} or {"t": "error", "d": message}."""
    import json as _json
    import queue

    from fastapi.responses import StreamingResponse

    setup_started = time.time()
    answer, toolbox, key, used, limit = _navigator_setup(q, who)
    lines: queue.Queue = queue.Queue()
    started = time.time()

    def work():
        try:
            text = answer(lambda ev: lines.put(ev))
            _asked[key] = used + 1
            print(f"navigator: answered in {time.time() - started:.1f}s (streamed); steps {toolbox.timings}", flush=True)
            lines.put({"t": "done", "answer": text, "notes": toolbox.notes, "draft": toolbox.draft, "used": used + 1, "limit": limit,
                       "steps": toolbox.timings, "setup_s": round(started - setup_started, 1)})
        except Exception as exc:
            print(f"navigator: failed after {time.time() - started:.1f}s ({type(exc).__name__}, streamed)", flush=True)
            lines.put({"t": "error", "d": "The Navigator couldn't answer just now. Please try again."})
        lines.put(None)

    threading.Thread(target=work, daemon=True).start()

    def out():
        first = True
        while True:
            ev = lines.get()
            if ev is None:
                return
            if first and ev.get("t") == "text":
                print(f"navigator: first words after {time.time() - started:.1f}s", flush=True)
                first = False
            yield _json.dumps(ev, ensure_ascii=False) + "\n"

    return StreamingResponse(out(), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---- 🧪 eToro demo trading lab (service/etoro_demo.py), 6 Dec 2026 ------------------------------------------------
# Demo money only. Everything here needs a sign-in that passed two-step; the key itself was saved (in Vault) by an
# admin with two-step, and is read back here by the service role.

class DemoAsk(BaseModel):
    instrumentId: int | None = None
    symbol: str = Field("", max_length=40)
    transaction: str = Field("", max_length=10)
    amount: float | None = None
    units: float | None = None
    leverage: int | None = None
    orderType: str = Field("mkt", max_length=5)
    triggerRate: float | None = None
    stopLossRate: float | None = None
    takeProfitRate: float | None = None
    stopLossType: str = Field("", max_length=10)
    clearTakeProfit: bool = False
    requestId: str = Field("", max_length=40)
    note: str = Field("", max_length=300)


def _lab(fn, *args):
    from service import etoro_demo as lab

    try:
        return fn(lab, *args)
    except lab.LabError as exc:
        raise HTTPException(exc.status, str(exc))


@app.get("/demo/outbound")
def demo_outbound(who: Member = Depends(member)):
    """The address(es) this service calls out from, for eToro's key allowlist (6 Dec 2026: eToro's form takes single
    addresses, not Render's ranges). Asked five times, since Render can use any address in its regional ranges."""
    import requests

    _tiktok_admin(who)
    seen = []
    for _ in range(5):
        try:
            ip = requests.get("https://api.ipify.org", params={"format": "json"}, timeout=10).json().get("ip")
            if ip and ip not in seen:
                seen.append(ip)
        except Exception:
            pass
    return {"addresses": seen, "checked": 5, "at": datetime.now(timezone.utc).isoformat()}


@app.get("/demo/portfolio")
def demo_portfolio(who: Member = Depends(member)):
    two_step(who)
    return _lab(lambda lab: lab.portfolio(who.id))


@app.get("/demo/search")
def demo_search(q: str = Query("", max_length=20), who: Member = Depends(member)):
    two_step(who)
    return {"items": _lab(lambda lab: lab.search(who.id, q))}


@app.get("/demo/order/{order_id}")
def demo_lookup(order_id: int, who: Member = Depends(member)):
    two_step(who)
    return _lab(lambda lab: lab.lookup(who.id, order_id))


@app.get("/demo/lookup")
def demo_lookup_reference(ref: str = Query(..., max_length=40), who: Member = Depends(member)):
    two_step(who)
    return _lab(lambda lab: lab.lookup_reference(who.id, ref))


@app.post("/demo/order")
def demo_place(ask: DemoAsk, who: Member = Depends(member)):
    _demo_trader(who)
    return _lab(lambda lab: lab.place(who.id, ask.model_dump()))


@app.patch("/demo/position/{position_id}")
def demo_edit(position_id: int, ask: DemoAsk, who: Member = Depends(member)):
    _demo_trader(who)
    return _lab(lambda lab: lab.edit(who.id, position_id, ask.model_dump()))


@app.post("/demo/close/{position_id}")
def demo_close(position_id: int, ask: DemoAsk, who: Member = Depends(member)):
    _demo_trader(who)
    return _lab(lambda lab: lab.close(who.id, position_id, ask.model_dump()))


@app.delete("/demo/order/{order_id}")
def demo_cancel(order_id: int, who: Member = Depends(member)):
    _demo_trader(who)
    return _lab(lambda lab: lab.cancel(who.id, order_id))



# ---- 👥 Futures crowd (service/crowding.py) and 🌩️ Deribit's volatility index, 6 Dec 2026 ---------------------------------

_drivers_cache = Cache(1800, 100)


@app.get("/trade/george")
def trade_george(lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    """⛵ George, the autopilot (george.py): the latest list of possible trades, every 4 hours."""
    import george

    try:
        return george.view(who.db, lang)
    except Exception as exc:
        print(f"George: failed ({type(exc).__name__})")
        return {"available": False}


_george_cases = Cache(900, 300)            # one asset's case, 15 minutes: the same for everyone
_george_build = threading.Semaphore(1)     # one asset at a time: each reads five charts, up to 120 MB while it does (30 Dec 2026)
_george_locks = [threading.Lock() for _ in range(64)]


def _georges_owner(who: Member) -> None:
    """George's page is the owner's while it is being built (30 Dec 2026). A check that fails is not a "no": it is asked again, and then said as it is."""
    for turn in (0, 1):
        try:
            ok = bool(who.db.rpc("is_admin").execute().data)
            break
        except Exception as exc:
            print(f"George: the owner check failed ({type(exc).__name__})")
            if turn:
                raise HTTPException(503, f"owner {type(exc).__name__}")
            time.sleep(1)
    if not ok:
        raise HTTPException(403, "admin")


_KEY = r"^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$"
_george_bases = Cache(900, 60)             # the same asset's candles, labels and signals for the position funnels: nobody's own figures in it
_george_mine = Cache(60, 40)               # one member's own holdings, sales and decisions, by member


def _own(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _georges_book(who: Member, fresh: bool = False) -> dict:
    from service import george

    asked = time.time()
    with _george_locks[hash(("mine", who.id)) % 64]:                       # one reading per member at a time; the others wait for it
        hit = _george_mine.get(who.id)
        if hit is None or fresh and hit["read"] < asked:
            hit = {**george.mine(who.db, who.id), "read": time.time()}
            george.settle(who.id, hit)
            _george_mine.put(who.id, hit)
    return hit


@app.get("/george/positions")
def george_positions(response: Response, who: Member = Depends(member)):
    """🧭 What the member owns on every connected real account (service/george.py)."""
    _georges_owner(who)
    from service import george

    _own(response)
    try:
        return _georges_book(who, fresh=True)["positions"]
    except Exception as exc:                                       # the closed trades or decisions couldn't be read: what is owned still can be
        print(f"George's book: not read ({type(exc).__name__})")
        try:
            out = george.positions(who.db, who.id)
        except Exception as exc2:
            print(f"George's positions: not read ({type(exc2).__name__})")
            raise HTTPException(502, f"positions {type(exc2).__name__}")
        out.pop("copied_rows", None)
        return out


def _georges_case(who: Member, key: str, side: str, style: str | None, readings: bool = False, trade: str = "open"):
    """The case, the same for everyone who asks about this asset, side and style; with `readings`, also what the position funnels need."""
    from service import george

    ask = (key, side, style, trade)
    with _george_locks[hash(ask) % 64]:
        hit, base = _george_cases.get(ask), _george_bases.get(ask)
        if hit is not None and (base is not None or not readings):
            return (hit, base) if readings else hit
        try:
            with _george_build:
                out = george.case(who.db, key, side, style, trade, readings=readings)
        except Exception as exc:
            print(f"George case: failed ({type(exc).__name__})")
            raise HTTPException(502, f"case {type(exc).__name__}")
        finally:
            less_memory.trim()
        out, base = out if readings else (out, None)
        if (out["case"] or {}).get("faults"):              # a signal that failed is asked again next time, not kept
            print(f"George case: {out['case']['faults']} signals failed")
        else:
            _george_cases.put(ask, out)
            if base is not None:
                _george_bases.put(ask, base)
        return (out, base) if readings else out


@app.get("/george/case")
def george_case(key: str = Query(..., max_length=90, pattern=_KEY), side: str = Query("long", pattern="^(long|short)$"),
                style: str | None = Query(None, pattern="^(swing|long|hold)$"), trade: str = Query("open", pattern="^(open|breakout)$"), who: Member = Depends(member)):
    """🧭 The six questions and the score for one asset now (trade_case.py)."""
    _georges_owner(who)
    return _georges_case(who, key, side, style, trade=trade)


@app.get("/george/position")
def george_position(response: Response, id: str = Query(..., max_length=160), fresh: bool = False, who: Member = Depends(member)):
    """🧭 One of the member's own holdings through the position funnels, with its case (position_runner.py). Facts come only from their own rows."""
    _georges_owner(who)
    from service import george

    _own(response)
    have = _georges_book(who, fresh)
    h = next((x for x in have["positions"]["holdings"] if x["id"] == id), None)
    if h is None or not h["key"]:
        raise HTTPException(404, "holding")
    shown, base = _georges_case(who, h["key"], h["side"], h["style"], readings=True)
    try:
        return george.position(have, id, base, shown)
    except Exception as exc:
        print(f"George position: failed ({type(exc).__name__})")
        raise HTTPException(502, f"position {type(exc).__name__}")


class GeorgeSays(BaseModel):
    request_id: str = Field(..., pattern=r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
    what: str = Field(..., pattern="^(dismissed|snoozed|acted)$")
    id: str | None = Field(None, max_length=160)                         # a holding
    key: str | None = Field(None, max_length=90, pattern=_KEY)            # or an idea
    reason: str = Field("", max_length=30, pattern="^[a-z_]*$")
    words: str = Field("", max_length=1000)
    agree: str | None = Field(None, pattern="^(yes|partly|no)$")
    days: int | None = Field(None, ge=1, le=92)
    exit: float | None = Field(None, gt=0, allow_inf_nan=False)           # the safety exit the member dragged to
    plan_id: int | None = None
    connection_id: str | None = Field(None, pattern=r"^[0-9a-f-]{36}$")


@app.post("/george/decide")
def george_decide(ask: GeorgeSays, response: Response, who: Member = Depends(member)):
    """🧭 Dismiss, snooze or go ahead with what George suggests. It records; it never places an order."""
    _georges_owner(who)
    from service import george, george_settings

    _own(response)
    have = _georges_book(who)
    try:
        if ask.id:
            h = next((x for x in have["positions"]["holdings"] if x["id"] == ask.id), None)
            if h is None or not h["key"]:
                raise HTTPException(404, "holding")
            shown, base = _georges_case(who, h["key"], h["side"], h["style"], readings=True)
            row = george.position_row(h, george.position(have, ask.id, base, shown), ask.model_dump())
        else:
            row = george.idea_row(who.db, have, ask.model_dump())
        try:                                                       # read again: a setting changed a moment ago counts
            chosen = george_settings.load(who.db, who.id)
        except Exception:
            chosen = have["positions"].get("settings") or george_settings.clean(None)
        row["advice"]["settings"] = george_settings.kept(chosen)
        out = george.decide(who.id, ask.model_dump(), row)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except HTTPException:
        raise
    except Exception as exc:
        print(f"George decision: not saved ({type(exc).__name__})")
        raise HTTPException(502, "not_saved") from None
    _george_mine.drop(lambda k: k != who.id)
    return out


@app.post("/george/undo/{decision_id}")
def george_undo(decision_id: int, who: Member = Depends(member)):
    _georges_owner(who)
    from service import george

    out = george.undo(who.id, decision_id)
    _george_mine.drop(lambda k: k != who.id)
    return out


@app.get("/george/decisions")
def george_decisions(response: Response, fresh: bool = False, who: Member = Depends(member)):
    """🧭 What the member decided on George's page, newest first, with what the platforms have shown since."""
    _georges_owner(who)
    from service import george

    _own(response)
    try:
        return {"ok": True, "decisions": george.told(_georges_book(who, fresh)["decisions"])}
    except Exception as exc:
        print(f"George's decisions: not read ({type(exc).__name__})")
        raise HTTPException(502, f"decisions {type(exc).__name__}")


_george_ideas = Cache(300, 1)


@app.get("/george/ideas")
def george_ideas_row(who: Member = Depends(member)):
    """🧭 New ideas from the find funnels (george_ideas.py; the private george bucket, the same for everyone)."""
    _georges_owner(who)
    from service import crowding, george

    hit = _george_ideas.get("all")
    if hit is not None:
        return hit
    try:
        return _george_ideas.put("all", george.ideas(crowding._db()))
    except Exception as exc:
        print(f"George ideas: not read ({type(exc).__name__})")
        raise HTTPException(502, f"ideas {type(exc).__name__}")


@app.get("/asset/drivers")
def asset_drivers(key: str = Query(..., max_length=90), lang: str = Query("en", max_length=8), who: Member = Depends(member)):
    """🧭 The Drivers tab of a commodity or currency (cf_drivers_view.py): positioning, rates, stocks, seasonality,
    links to other markets, Tides currents and the next events."""
    import cf_drivers_view

    kind, aid = _parse_key(key)
    hit = _drivers_cache.get((aid.upper(), lang))
    if hit is not None:
        return hit
    try:
        return _drivers_cache.put((aid.upper(), lang), cf_drivers_view.drivers(who.db, aid, lang))
    except Exception as exc:          # an error page has no CORS header, so the browser would only see "blocked"
        print(f"Drivers: failed ({type(exc).__name__})")
        return {"available": False}


@app.get("/asset/crowding")
def asset_crowding(key: str = Query(...), who: Member = Depends(member)):
    from service import crowding

    kind, aid = _parse_key(key)
    if kind != "crypto":
        return {"available": False}
    try:
        return crowding.latest(who.db, aid.lower())
    except Exception as exc:          # an error page has no CORS header, so the browser would only see "blocked"
        print(f"Crowding: read failed ({type(exc).__name__})")
        return {"available": False}


_dvol_cache = Cache(1800, 10)


@app.get("/asset/dvol")
def asset_dvol(key: str = Query(...), who: Member = Depends(member)):
    """Deribit's 30-day implied volatility index for Bitcoin or Ethereum: the latest value and the last 90 days (daily),
    for the expected-move card. Annualised: the 30-day expected move is DVOL × √(30/365)."""
    import requests

    kind, aid = _parse_key(key)
    cur = {"bitcoin": "BTC", "ethereum": "ETH"}.get(aid.lower()) if kind == "crypto" else None
    if not cur:
        return {"available": False}
    hit = _dvol_cache.get(cur)
    if hit:
        return hit
    now = int(time.time() * 1000)
    try:
        j = requests.get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                         params={"currency": cur, "start_timestamp": now - 90 * 86400_000, "end_timestamp": now, "resolution": "1D"},
                         timeout=20).json()
        days = [[int(r[0] / 1000), float(r[4])] for r in (j.get("result") or {}).get("data", [])]
        live = requests.get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                            params={"currency": cur, "start_timestamp": now - 3 * 3600_000, "end_timestamp": now, "resolution": "3600"},
                            timeout=20).json()
        hours = (live.get("result") or {}).get("data", [])
        value = float(hours[-1][4]) if hours else (days[-1][1] if days else None)
    except Exception:
        raise HTTPException(502, "Deribit isn't answering.")
    return _dvol_cache.put(cur, {"available": value is not None, "currency": cur, "value": value, "days": days,
                                 "at": datetime.now(timezone.utc).isoformat()})
