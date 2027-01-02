from datetime import datetime, timedelta, timezone

import digest
from alerts import BEARISH, BULLISH


def utc(*parts):
    return datetime(*parts, tzinfo=timezone.utc)


def cfg(**extra):
    base = {"digest_enabled": True, "digest_hour": 8, "digest_tz": "Asia/Bangkok"}
    base.update(extra)
    return base


# Bangkok is UTC+7, so 08:00 there is 01:00 UTC.
def test_off_when_not_enabled():
    assert digest.digest_due({"digest_enabled": False}, utc(2026, 10, 30, 5)) == "off"
    assert digest.digest_due({}, utc(2026, 10, 30, 5)) == "off"


def test_never_sent_starts_the_clock_instead_of_sending():
    assert digest.digest_due(cfg(last_digest_at=None), utc(2026, 10, 30, 5)) == "start"


def test_waits_before_the_chosen_hour():
    last = utc(2026, 10, 29, 2).isoformat()  # yesterday 09:00 Bangkok
    assert digest.digest_due(cfg(last_digest_at=last), utc(2026, 10, 29, 23)) == "wait"  # 06:00 Bangkok


def test_sends_after_the_chosen_hour_once():
    last = utc(2026, 10, 29, 2).isoformat()
    now = utc(2026, 10, 30, 2)  # 09:00 Bangkok
    assert digest.digest_due(cfg(last_digest_at=last), now) == "send"
    assert digest.digest_due(cfg(last_digest_at=now.isoformat()), now + timedelta(hours=3)) == "wait"


def test_switched_on_after_the_hour_waits_for_tomorrow_but_before_it_sends_today():
    # Switched on at 15:00 Bangkok: today's 08:00 is already past.
    on_afternoon = utc(2026, 10, 30, 8).isoformat()
    assert digest.digest_due(cfg(last_digest_at=on_afternoon), utc(2026, 10, 30, 9)) == "wait"
    # Switched on at 05:00 Bangkok: 08:00 today still to come.
    on_early = utc(2026, 10, 29, 22).isoformat()
    assert digest.digest_due(cfg(last_digest_at=on_early), utc(2026, 10, 30, 2)) == "send"


def test_bad_zone_and_hour_fall_back():
    assert str(digest.safe_zone("Not/AZone")) == "UTC"
    assert digest.digest_hour({"digest_hour": 99}) == 8
    assert digest.digest_hour({"digest_hour": None}) == 8
    assert digest.digest_hour({"digest_hour": 0}) == 0


def note(name, kind, message, created="2026-10-30T01:30:00+00:00", ident=1):
    return {"id": ident, "asset_name": name, "alert_type": kind, "message": message, "created_at": created}


def test_split_groups_by_direction_and_includes_resolved():
    notes = [
        note("BTC", BULLISH, "BTC reached 72", ident=1),
        note("ETH", BEARISH + "_resolved", "ETH fell to 28", ident=2),
        note("SOL", "OTHER", "x", ident=3),
    ]
    up, down = digest.split_crossings(notes)
    assert [n["asset_name"] for n in up] == ["BTC"]
    assert [n["asset_name"] for n in down] == ["ETH"]


def test_strongest_and_weakest_skip_bad_scores_and_do_not_repeat():
    rows = [
        {"symbol": "A", "trend": 90}, {"symbol": "B", "trend": 10},
        {"symbol": "C", "trend": None}, {"symbol": "D", "trend": float("nan")},
    ]
    strongest, weakest = digest.strongest_and_weakest(rows)
    assert strongest == [(90.0, "A"), (10.0, "B")] or strongest[0] == (90.0, "A")
    assert not set(strongest) & set(weakest)


def test_render_has_sections_times_and_escaping():
    notes = [
        note("BTC <b>", BULLISH, "Score reached 72 & rising"),
        note("ETH", BEARISH, "Score fell to 28"),
    ]
    subject, page, plain = digest.render_digest(
        notes, [{"symbol": "BTC", "trend": 72}], cfg(), "https://app.example.com"
    )
    assert subject == "MarketNavi daily summary: 2 alerts"
    assert "Turned up (1)" in page and "Turned down (1)" in page
    assert "BTC &lt;b&gt;" in page and "&amp; rising" in page
    assert "08:30" in page  # 01:30 UTC shown in Bangkok time
    assert "https://app.example.com" in page and "Asia/Bangkok" in page
    assert "Turned up (1)" in plain and "- ETH: Score fell to 28" in plain
    one = digest.render_digest(notes[:1], [], cfg(), "u")[0]
    assert one == "MarketNavi daily summary: 1 alert"


class FakeTable:
    def __init__(self, db, name):
        self.db, self.name, self.op, self.payload = db, name, None, None

    def select(self, *a):
        self.op = "select"
        return self

    def update(self, payload):
        self.op, self.payload = "update", payload
        return self

    def __getattr__(self, name):  # eq, in_, is_, gte
        def chain(*args):
            return self
        return chain

    def execute(self):
        self.db.calls.append((self.name, self.op, self.payload))
        if self.op == "select":
            return type("R", (), {"data": self.db.notes})()
        return type("R", (), {"data": []})()


class FakeDB:
    def __init__(self, notes):
        self.notes, self.calls = notes, []

    def table(self, name):
        return FakeTable(self, name)


def run(config, notes, sender, now):
    db = FakeDB(notes)
    state = digest.send_due_digest(db, "u1", config, [], "me@x.com", sender, "https://app", now=now)
    return state, db


def test_quiet_day_sends_nothing_but_records_the_day():
    sent = []
    config = cfg(last_digest_at=utc(2026, 10, 29, 2).isoformat())
    state, db = run(config, [], lambda *a: sent.append(a) or True, utc(2026, 10, 30, 2))
    assert state == "quiet" and not sent
    assert any(c[0] == "alert_preferences" and "last_digest_at" in c[2] for c in db.calls)


def test_sent_digest_marks_notes_and_day():
    sent = []
    config = cfg(last_digest_at=utc(2026, 10, 29, 2).isoformat())
    state, db = run(config, [note("BTC", BULLISH, "up")], lambda *a: sent.append(a) or True, utc(2026, 10, 30, 2))
    assert state == "sent" and len(sent) == 1
    assert sent[0][0] == "me@x.com" and "BTC" in sent[0][2]
    updates = [c for c in db.calls if c[1] == "update"]
    assert any(c[0] == "user_notifications" and "digested_at" in c[2] for c in updates)
    assert any(c[0] == "alert_preferences" for c in updates)


def test_failed_send_marks_nothing_so_it_retries():
    config = cfg(last_digest_at=utc(2026, 10, 29, 2).isoformat())
    state, db = run(config, [note("BTC", BULLISH, "up")], lambda *a: False, utc(2026, 10, 30, 2))
    assert state == "error"
    assert not [c for c in db.calls if c[1] == "update"]


def test_start_records_now_without_email():
    sent = []
    state, db = run(cfg(last_digest_at=None), [note("BTC", BULLISH, "up")], lambda *a: sent.append(a) or True, utc(2026, 10, 30, 2))
    assert state == "start" and not sent


def test_instant_switch_is_respected_by_the_alert_worker():
    import inspect
    import alerts
    source = inspect.getsource(alerts.evaluate_alerts)
    assert 'alerts_config.get("instant_email") is not False' in source


def test_digest_shows_logos_before_names():
    notes = [{"id": 1, "asset_symbol": "solana", "asset_name": "Solana (SOL)", "alert_type": BEARISH,
              "message": "Score dropped to 27.5/100", "created_at": "2026-10-29T09:00:00+00:00"}]
    results = [
        {"key": "solana", "symbol": "Solana (SOL)", "trend": -55, "logo": "https://img.example/sol.png"},
        {"key": "AAPL", "symbol": "Apple (AAPL)", "trend": 44, "logo": "https://img.example/aapl.png"},
        {"key": "MSFT", "symbol": "Microsoft (MSFT)", "trend": 0, "logo": ""},
    ]
    _, page, plain = digest.render_digest(notes, results, cfg(), "https://app")
    assert page.count('src="https://img.example/sol.png"') >= 1
    assert page.index('src="https://img.example/sol.png"') < page.index("Solana (SOL)")
    assert 'src="https://img.example/aapl.png"' in page
    assert "<img" not in plain


def test_logo_helper_rejects_unsafe_addresses():
    from email_brand import asset_logo
    assert asset_logo("") == ""
    assert asset_logo("http://plain.example/x.png") == ""
    assert asset_logo('https://x.example/a.png" onerror="x') == ""
    assert 'src="https://x.example/a.png"' in asset_logo("https://x.example/a.png")


def test_instant_email_passes_the_logo():
    import alerts

    class Table:
        def __init__(self, rows):
            self.rows = rows
        def __getattr__(self, name):
            return lambda *a, **k: self
        def execute(self):
            return type("R", (), {"data": self.rows})()

    class DB:
        def table(self, name):
            return Table([{"id": 7, "asset_symbol": "solana", "asset_name": "Solana (SOL)", "message": "down"}])

    calls = []
    alerts._email_open_crossings(DB(), "u", "me@x.com",
                                 lambda *a, **k: calls.append((a, k)) or True,
                                 {"solana": "https://img.example/sol.png"})
    assert calls and calls[0][1].get("logo_url") == "https://img.example/sol.png"


def test_digest_puts_market_sentiment_first():
    notes = [
        {"id": 1, "asset_symbol": "market:crypto", "asset_name": "🪙 Crypto market sentiment", "alert_type": BEARISH,
         "message": "Market sentiment dropped to 33/100 (strongly negative mood)", "created_at": "2026-10-29T09:00:00+00:00"},
        {"id": 2, "asset_symbol": "solana", "asset_name": "Solana (SOL)", "alert_type": BEARISH,
         "message": "Score dropped to 27.5/100", "created_at": "2026-10-29T10:00:00+00:00"},
    ]
    markets = [
        {"key": "market:crypto", "symbol": "🪙 Crypto market sentiment", "score": 33.0},
        {"key": "market:stock", "symbol": "📈 Stock market sentiment", "score": 58.0},
    ]
    subject, page, plain = digest.render_digest(notes, [], cfg(market_alerts_enabled=True), "https://app", markets=markets)
    assert "2 alerts" in subject
    assert page.index("Market sentiment") < page.index("Solana (SOL)")
    assert "Now +16, no alert" in page
    # A market already listed as a crossing is not listed again as a plain reading.
    assert "Now 33/100" not in page
    assert plain.index("Crypto market sentiment") < plain.index("Solana")


def test_digest_hides_market_readings_when_market_alerts_are_off():
    markets = [{"key": "market:stock", "symbol": "📈 Stock market sentiment", "score": 58.0}]
    notes = [{"id": 2, "asset_symbol": "solana", "asset_name": "Solana (SOL)", "alert_type": BEARISH,
              "message": "Score dropped to 27.5/100", "created_at": "2026-10-29T10:00:00+00:00"}]
    _, page, _ = digest.render_digest(notes, [], cfg(), "https://app", markets=markets)
    assert "Market sentiment" not in page


def asset(key, trend, market="crypto", **extra):
    row = {"key": key, "symbol": key.upper(), "trend": trend, "market": market}
    row.update(extra)
    return row


def test_watchlist_pick_shares_ten_between_markets_strongest_first():
    crypto = [asset(f"c{i}", i * 10) for i in range(8)]
    stocks = [asset(f"s{i}", i * 10, "stock") for i in range(3)]
    picked = dict((m, (rows, total)) for m, rows, total in digest.pick_watchlist(crypto + stocks))
    rows, total = picked["crypto"]
    assert total == 8 and [r["trend"] for r in rows] == [70, 60, 50, 40, 20, 10, 0]      # the 2 rows equities cannot use
    assert [r["trend"] for r in picked["equity"][0]] == [20, 10, 0]
    only = digest.pick_watchlist([asset(f"c{i}", i) for i in range(15)])
    assert len(only[0][1]) == 10


def test_watchlist_names_each_market_never_stocks_for_currencies():
    """2 Jan 2027, Angus: currency pairs and the dollar index were listed under "Stocks"."""
    rows = [asset("USDCHF=X", 89, "stock", market_score=40), asset("DX-Y.NYB", 88, "stock", market_score=40),
            asset("GC=F", 30, "stock", market_score=40), asset("NVDA", 50, "stock", market_score=40),
            asset("bitcoin", 10, market_score=45)]
    picked = {m: [r["key"] for r in rows_] for m, rows_, _ in digest.pick_watchlist(rows)}
    assert list(picked) == ["crypto", "equity", "commodity", "forex"]
    assert picked["forex"] == ["USDCHF=X", "DX-Y.NYB"] and picked["equity"] == ["NVDA"] and picked["commodity"] == ["GC=F"]
    page, plain = digest._watchlist_section(rows, {})
    assert "Stocks" not in page and "Stocks" not in plain
    assert "Equities (market sentiment" in plain and "\nForex\n" in plain and "\nCommodities\n" in plain
    assert page.count("Market sentiment") == 2          # crypto's and equities' only, never over forex or commodities


def test_watchlist_hands_unused_rows_to_bigger_markets():
    rows = ([asset(f"c{i}", i) for i in range(20)] + [asset("NVDA", 5, "stock"), asset("GC=F", 3, "stock")]
            + [asset(t, i, "stock") for i, t in enumerate(["USDCHF=X", "DX-Y.NYB", "USDMXN=X", "GBPUSD=X", "EURUSD=X"])])
    shown = {m: len(r) for m, r, _ in digest.pick_watchlist(rows)}
    assert shown == {"crypto": 4, "equity": 1, "commodity": 1, "forex": 4} and sum(shown.values()) == 10


def test_watchlist_market_says_so_when_the_list_fails(monkeypatch, capsys):
    import cf_markets
    monkeypatch.setattr(cf_markets, "market_of", lambda t: 1 / 0)
    assert digest.watchlist_market(asset("USDCHF=X", 1, "stock")) == "forex"       # the ticker alone still decides
    assert digest.watchlist_market(asset("GC=F", 1, "stock")) == "commodity"
    assert digest.watchlist_market(asset("NVDA", 1, "stock")) == "equity"
    assert "market of NVDA unknown" in capsys.readouterr().out


def test_watchlist_section_colours_and_text():
    results = [
        asset("btc", 75, price=67250.0, change=0.023, sentiment=64, market_score=52),
        asset("tsla", -75, "stock", price=403.3, change=-0.018, sentiment=38, market_score=44, stretch=30, flow=-5),
    ]
    subject, page, plain = digest.render_digest([], results, cfg(), "https://app")
    assert subject == "MarketNavi daily summary: no new alerts"
    assert "Your watchlist today" in page and "&#9650; 2.3%" in page and "&#9660; 1.8%" in page
    assert "#15803d" in page and "#b91c1c" in page          # deep green and red bars for Trend +75 and -75
    assert "- BTC: 67,250 (+2.3%) · trend +75 · sentiment +28" in plain
    assert "trend -75 · stretch +30 · flow -5" in plain
    assert "Sent every day" in page
    _, page_off, _ = digest.render_digest([], results, cfg(digest_watchlist=False), "https://app")
    assert "Your watchlist today" not in page_off and "only on days with at least one alert" in page_off


def test_quiet_day_still_sends_the_watchlist_summary():
    sent = []
    db = FakeDB([])
    config = cfg(last_digest_at=utc(2026, 10, 29, 2).isoformat())
    state = digest.send_due_digest(db, "u1", config, [asset("btc", 60)], "me@x.com",
                                   lambda *a: sent.append(a) or True, "https://app", now=utc(2026, 10, 30, 2))
    assert state == "sent" and len(sent) == 1
    assert not any(c[0] == "user_notifications" and c[1] == "update" for c in db.calls)
    db = FakeDB([])
    state = digest.send_due_digest(db, "u1", cfg(last_digest_at=config["last_digest_at"], digest_watchlist=False),
                                   [asset("btc", 60)], "me@x.com", lambda *a: sent.append(a) or True,
                                   "https://app", now=utc(2026, 10, 30, 2))
    assert state == "quiet" and len(sent) == 1


def test_market_mood_badge_colours():
    from score_colours import STEPS
    assert digest.market_mood_colour(75) == STEPS["strong_up"][:2]
    assert digest.market_mood_colour(60) == STEPS["up"][:2]
    assert digest.market_mood_colour(50) == STEPS["mixed"][:2]
    assert digest.market_mood_colour(40) == STEPS["down"][:2]
    assert digest.market_mood_colour(20) == STEPS["strong_down"][:2]
    assert digest.market_mood_colour(None) == STEPS["none"][:2]
