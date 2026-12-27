"""🏮 Shore Leave (weekly_video.py): its figures, its words and what stops it."""
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest

import daily_video as dv
import weekly_video as w

NOW = datetime(2026, 12, 27, 6, tzinfo=timezone.utc)
START = {"GC": 4100, "SI": 44, "BZ": 90, "NG": 3.4, "HG": 4.4, "DX": 105, "EU": 1.07, "GB": 1.25, "US": 160, "AU": 0.62}


def bars(ticker, step=1.001, volume=100.0, until="2026-12-28"):
    ix = pd.bdate_range("2026-10-01", until, tz="UTC")
    if not ticker.endswith("=X"):
        ix = ix[ix.strftime("%m-%d") != "12-25"]
    return pd.DataFrame({"close": [START[ticker[:2]] * step ** i for i in range(len(ix))], "volume": volume,
                         "forming": [False] * len(ix)}, index=ix)


def settled(ticker):
    """Yahoo's settlement field: here the same as the last finished daily close."""
    return float(bars(ticker, until="2026-12-25")["close"].iloc[-1])


def load(kind, ticker, interval, span):
    if interval == "1h":                          # the price at 17:00 New York is the day's own; a later one must not count
        d = bars(ticker)
        at = [i + pd.Timedelta(hours=h) for i in d.index for h in (21, 23)]
        return {"error": None, "candles": pd.DataFrame({"close": [v * k for v in d["close"] for k in (1, 1.05)], "forming": False}, index=at)}
    assert not ticker.endswith("=X"), "a currency's daily bar is a day late: never used"
    busy = ticker in ("GCG27.CMX", "SIH27.CMX", "BZH27.NYM", "NGG27.NYM", "HGH27.CMX")
    return {"error": None, "candles": bars(ticker, volume=1000.0 if busy else 5.0)}


def test_one_date_one_contract_and_a_holiday_week():
    f = w.figures(load, NOW, settled)
    assert (f["end"], f["week_from"], f["month_from"], f["days_in_week"]) == ("2026-12-24", "2026-12-18", "2026-11-24", 4)
    by = {r["key"]: r for r in f["rows"]}
    assert by["BZ=F"]["ticker"] == "BZH27.NYM" and by["GC=F"]["ticker"] == "GCG27.CMX"        # never the February Brent
    assert "Mar 2027" in by["BZ=F"]["sub"]
    r = by["GC=F"]
    assert r["week"] == round((r["close"] / r["close_week"] - 1) * 100, 1) == 0.4              # four sessions, not seven days
    assert "short holiday week" in w.date_words(f, NOW + timedelta(hours=7)) and "Thursday's close" in w.date_words(f, NOW)


def test_a_new_bar_on_sunday_evening_changes_nothing():
    late = datetime(2026, 12, 27, 23, 30, tzinfo=timezone.utc)                                 # markets open again
    assert w.figures(load, late, settled) == w.figures(load, NOW, settled)
    assert w.last_friday(NOW) == date(2026, 12, 25) and w.last_friday(datetime(2026, 12, 26, 3, tzinfo=timezone.utc)) == date(2026, 12, 18)


def test_a_roll_cannot_make_a_move():
    """The continuous ticker jumps when it changes contract: it is never asked for."""
    asked = []
    w.figures(lambda *a: (asked.append(a[1]), load(*a))[1], NOW, settled)
    assert not [t for t in asked if t.endswith("=F")]


def test_missing_prices_stop_it():
    with pytest.raises(w.NotReady):
        w.figures(lambda k, t, i, s: {"error": "no answer", "candles": None} if t == "GBPUSD=X" else load(k, t, i, s), NOW, settled)
    with pytest.raises(w.NotReady):                                                            # a week-old price is not this week's
        w.figures(lambda k, t, i, s: {"error": None, "candles": bars(t, until="2026-12-18")}, NOW, settled)


def test_recheck_lets_only_the_same_figures_through():
    f = w.figures(load, NOW, settled)
    assert w.recheck(f, load, NOW, settled) == []
    assert w.recheck(f, load, NOW + timedelta(hours=18), settled) == []                                 # new bars don't matter: same days
    assert w.recheck({}, load, NOW)                                                            # nothing kept: stopped

    def broken(k, t, i, s):
        if t == "EURUSD=X":
            raise ConnectionError
        got = load(k, t, i, s)
        if t == "NGG27.NYM":
            got["candles"].loc[pd.Timestamp("2026-12-24", tz="UTC"), "close"] *= 1.02
        return got
    said = " ".join(w.recheck(f, broken, NOW, lambda c: settled(c) * (1.01 if c == "NGG27.NYM" else 1)))
    assert "Euro: not read" in said and "Natural gas: week" in said


def test_the_words_match_the_moves():
    f = w.figures(load, NOW, settled)
    for r in f["rows"]:
        r["week"], r["month"] = 0.0, 0.0
    by = {r["key"]: r for r in f["rows"]}
    by["NG=F"].update(week=-6.1, month=3.2, close=3.41)
    by["USDJPY=X"].update(week=0.6, close=161.9)
    said = w.cargo_words(f)
    assert said.startswith("US natural gas fell 6.1 percent over the week, to 3.410 dollars. Since the twenty-fourth of November, it is up 3.2 percent.")
    assert "Gold was little changed, at" in said and "0.0 percent" not in said + w.money_words(f)
    assert "Against the yen, the US dollar rose 0.6 percent. One dollar buys about 162 yen." in w.money_words(f)
    assert "The euro was little changed, at 1.07 US dollars" in w.money_words(f).replace(f"{by['EURUSD=X']['close']:.2f}", "1.07")
    assert w.headline(f) == "Natural gas down 6.1%, the biggest mover of our five commodities"


def test_drivers_say_where_things_stood_with_their_dates():
    at = {"as_of": "2026-12-21"}
    data = {"made_at": "2026-12-27T02:00:00+00:00", "assets": {
        "NG=F": {"stocks": {"as_of": "2026-12-18", "vs_normal_pct": 9.1}}, "CL=F": {"stocks": {"as_of": "2026-12-18", "vs_normal_pct": 0}},
        "SI=F": {"positioning": {"net": 11837, "percentile": 1, **at}}, "USDJPY=X": {"positioning": {"net": 90000, "percentile": 97, **at}},
        "GC=F": {"positioning": {"net": 1, "percentile": 3, "as_of": "2026-11-20"}}}}
    got = w.drivers(data, NOW)
    assert [f["title"] for f in got] == ["US natural gas in storage: about 9% above usual", "Silver: unusually few net bets on rises",
                                         "Japanese yen: unusually many net bets on falls"]     # the file's yen is turned back
    assert "more bets on rises than on falls, but by less than" in got[1]["text"] and "and by more than" in got[2]["text"]
    data["assets"]["USDJPY=X"]["positioning"]["percentile"] = 50
    data["assets"]["CL=F"]["positioning"] = {"net": 30039, "percentile": 1, **at}
    assert [f["title"] for f in w.drivers(data, NOW)][1:] == ["US crude oil and silver: unusually few net bets on rises"]
    with pytest.raises(w.NotReady):
        w.drivers({**data, "made_at": "2026-12-24T02:00:00+00:00"}, NOW)


def test_headlines_are_real_news_that_agrees_with_the_week():
    f = w.figures(load, NOW, settled)                                                                   # everything rose
    h = lambda t, s="Reuters", d="Sat, 26 Dec 2026 06:35:00 GMT": {"title": t, "source": s, "published": d}   # noqa: E731
    bad = [h("Gold Falls as Dollar Firms"), h("Gold rises to $5,000 forecast"), h("Will gold rise?"), h("Gold climbs", "Coinblog"),
           h("Gold climbs in quiet trade", d="Mon, 14 Dec 2026 06:35:00 GMT"), h("Silver climbs")]
    assert w.headlines({"GC=F": {"headlines": bad}}, f) == []
    got = w.headlines({"GC=F": {"headlines": [*bad, h("Gold climbs in quiet holiday trade", "Nasdaq")]}}, f)
    assert [x["title"] for x in got] == ["Gold climbs in quiet holiday trade"]
    assert w.news_words(got) == "In the headlines. From Nasdaq: Gold climbs in quiet holiday trade."


def test_the_page_still_fits_the_daily_one(tmp_path):
    html = w.page(tmp_path).read_text()
    for blue in ("#2dd4bf", "#04102a", "45,212,191", "#0b1f45"):
        assert blue not in html
    assert 'id="quay"' in html and "buildScreens = function" in html


def test_every_clip_has_its_calm_frames_and_the_order_is_whole():
    import json
    freeze = json.loads(w.FREEZE.read_text())
    for who in dv.PRESENTERS:
        for side, kind in w.ORDER:
            if side == "cap":
                assert all(f"shore{who}_{kind}_{n}_1.mp4" in freeze for n in (1, 2)), (who, kind)
    assert w.MUSIC.exists()


def test_the_daily_video_is_drawn_as_before(tmp_path, monkeypatch):
    ran = []
    monkeypatch.setattr(dv.subprocess, "run", lambda args, **k: ran.append(args))
    monkeypatch.setattr(dv, "rounded_mask", lambda *a: None)
    segs = [{"kind": "welcome", "who": "cap", "start": 1.0, "end": 3.0, "clip": "cat_welcome_1_1.mp4"},
            {"kind": "date", "who": "narr", "start": 3.2, "end": 6.0, "audio": "a.wav"}]
    (tmp_path / "o.tmp.mp4").write_text("x")
    dv.render_layout("land", {"data": {}}, segs, tmp_path, tmp_path / "m.mp3", tmp_path, tmp_path / "o.mp4")
    assert str(dv.PAGE) in ran[0]
    graph = ran[1][ran[1].index("-filter_complex") + 1]
    assert "fade=t=in:st=0:d=0.25:alpha" not in graph and "[w0]" not in graph and "volume=1.1" in graph
    assert ran[1][ran[1].index("-map") + 1] == "[v0]"


def test_oil_is_told_at_its_settlement_not_its_last_trade():
    """24 Dec 2026: Yahoo's last daily bar for US oil was the last trade (80.63); it settled at 80.93, which turned a week's
    rise of 0.3% into a fall of 0.1%."""
    closes = {"2026-12-23": 81.29, "2026-12-24": 80.63}
    assert w.settle("CLG27.NYM", closes, lambda c: 80.93)["2026-12-24"] == 80.93
    for bad in (None, 81.29, 95.0):                      # none, still the day before's, nonsense
        with pytest.raises(w.NotReady):
            w.settle("CLG27.NYM", closes, lambda c: bad)


def test_a_currency_day_ends_at_five_in_new_york():
    """Yahoo's daily bar for a currency is a day late: 24 Dec 2026 read euro down 0.5% on a week it rose."""
    ix = pd.to_datetime(["2026-12-23 21:00", "2026-12-23 23:00", "2026-12-24 20:00", "2026-12-24 21:00", "2026-12-24 22:00", "2026-12-25 08:00"], utc=True)
    got = w._currency_closes("EURUSD=X", lambda *a: {"error": None, "candles": pd.DataFrame({"close": [1.0, 9, 2, 3, 9, 9], "forming": False}, index=ix)}, NOW)
    assert got == {"2026-12-23": 1.0, "2026-12-24": 3.0}


def test_nothing_is_posted_or_claimed_unless_every_figure_is_read_and_the_same(monkeypatch):
    import social_post as sp

    info = {"day": "2026-12-27", "headline": "Copper up 1.2%, the biggest mover of our five commodities", "presenter": "The Captain", "seconds": 110,
            "made_at": NOW.isoformat(), "figures": {"rows": []}}
    did = []
    monkeypatch.setattr(sp, "fetch_video", lambda url: b"v")
    monkeypatch.setattr(sp, "_get", lambda path: type("R", (), {"json": lambda self: info, "status_code": 200, "text": ""})())
    monkeypatch.setattr(sp, "claim", lambda day: did.append(("claim", day)) or True)
    monkeypatch.setattr(sp, "PLATFORMS", {"x": lambda day, caps, links: did.append((day, caps["x"])) or "posted (1)"})
    monkeypatch.setattr(sp, "record_posts", lambda *a, **k: None)
    monkeypatch.setattr(sp, "load_posts", dict)
    monkeypatch.setattr(sp.sys, "argv", ["social_post.py", "--day", "shore-2026-12-27", "--claim"])
    assert sp.main() == 1 and did == []                                 # no figures kept: stopped before the claim
    monkeypatch.setattr(w, "recheck", lambda told: [])
    assert sp.main() == 0 and did[0] == ("claim", "shore-2026-12-27") and "Copper up 1.2%" in did[1][1]
    caps = sp.shore_captions(info)
    assert len(caps["x"]) <= 270 and "not financial advice" in caps["telegram"].lower()


def test_a_video_too_long_for_x_goes_as_words_with_the_youtube_link(monkeypatch):
    import social_post as sp

    info = {"day": "2026-12-27", "headline": "Copper up 1.2%", "seconds": 168, "made_at": NOW.isoformat(), "figures": {}}
    said = []
    monkeypatch.setattr(sp, "fetch_video", lambda url: b"v")
    monkeypatch.setattr(sp, "_get", lambda path: type("R", (), {"json": lambda self: info, "status_code": 200, "text": ""})())
    monkeypatch.setattr(w, "recheck", lambda told: [])
    monkeypatch.setattr(sp, "PLATFORMS", {"youtube": lambda *a: "posted: video abcdefghijk (public), Short lmnopqrstuv (public)",
                                          "x": lambda *a: said.append("video") or "posted (1)"})
    monkeypatch.setattr(sp, "post_x_text", lambda text: said.append(text) or "posted (1)")
    monkeypatch.setattr(sp, "record_posts", lambda *a, **k: None)
    monkeypatch.setattr(sp, "load_posts", dict)
    monkeypatch.setattr(sp.sys, "argv", ["social_post.py", "--day", "shore-2026-12-27"])
    assert sp.main() == 0 and len(said) == 1 and "https://youtu.be/abcdefghijk" in said[0]


def test_a_posted_shore_leave_goes_to_the_app_and_the_website(monkeypatch):
    import json

    import social_post as sp

    sent = {}
    monkeypatch.setattr(sp.requests, "post", lambda url, headers, data, timeout: sent.update(url=url, told=json.loads(data)) or type("R", (), {"status_code": 200})())
    monkeypatch.setattr(sp, "_base", lambda: "https://x.test")
    was = type("W", (), {"status_code": 200, "json": lambda self: {"2026-12-20": {"day": "2026-12-20"}}})()
    monkeypatch.setattr(sp, "_get", lambda path: was)
    info = {"day": "2026-12-27", "made_at": NOW.isoformat(), "seconds": 168.9, "presenter": "The First Mate", "headline": "Copper up 1.2%",
            "figures": {"end": "2026-12-24", "rows": []}, "texts": {}}
    sp.record_shore("shore-2026-12-27", info, "abcdefghijk", "lmnopqrstuv")
    assert sent["url"].endswith("/video/shore.json") and list(sent["told"]) == ["2026-12-20", "2026-12-27"]
    assert sent["told"]["2026-12-27"]["end"] == "2026-12-24" and sent["told"]["2026-12-27"]["youtube"]["tall"] == "lmnopqrstuv"
    was.status_code = 500                                  # unread: the list is never written over
    with pytest.raises(RuntimeError):
        sp.record_shore("shore-2026-12-27", info, "abcdefghijk", "lmnopqrstuv")
    with pytest.raises(ValueError):
        sp.record_shore("shore-2026-12-27", info, "", "")


def test_shore_leave_is_due_on_sundays_until_it_is_posted(monkeypatch):
    import social_post as sp

    marker = type("R", (), {"status_code": 400})()
    monkeypatch.setattr(sp, "_get", lambda path: marker)
    at = lambda d, h: datetime(2027, 1, d, h, 5, tzinfo=timezone.utc)                       # noqa: E731
    assert sp.shore_due(at(3, 8)) == "2027-01-03" and sp.shore_due(at(3, 13)) == "2027-01-03"
    assert sp.shore_due(at(3, 7)) == sp.shore_due(at(3, 14)) == sp.shore_due(at(4, 9)) == sp.shore_due(at(2, 9)) == ""
    for posted in (200, 500):                                   # already out, or it can't be told
        marker.status_code = posted
        assert sp.shore_due(at(3, 9)) == ""


def test_old_shore_leaves_are_removed_but_never_their_posted_marks():
    names = ["shore-2026-12-13_land.mp4", "shore-2026-12-27_land.mp4", "shore-2026-12-27.json", "shore-2026-12-27.posted", "shore-2027-02-28_port.jpg", "shore.json"]
    gone = []
    store = type("S", (), {"list": lambda self, *a: [{"name": n} for n in names], "remove": lambda self, x: gone.extend(x),
                          "download": lambda self, p: b'{"2026-12-13": {}}'})()
    db = type("D", (), {"storage": type("T", (), {"from_": lambda self, b: store})()})()
    w.tidy(db, date(2027, 2, 21))
    assert not gone                                             # eight weeks to the day: kept
    w.tidy(db, date(2027, 2, 28))
    assert gone == ["video/shore-2026-12-27_land.mp4", "video/shore-2026-12-27.json"]


def test_the_admin_check_misses_a_shore_leave_that_never_came():
    import json

    import admin_watch as aw

    db = type("D", (), {"storage": type("T", (), {"from_": lambda s, b: type("S", (), {"download": lambda s2, p: json.dumps(held[p])})()})()})()
    posts = [{"platform": p, "ids": ["1"]} for p in ("telegram", "youtube", "x")]
    held = {"video/shore.json": {"2026-12-27": {}}, "video/posts.json": {"shore-2026-12-27": posts}}
    at = lambda d, h: datetime(2027, 1, d, h, tzinfo=timezone.utc)                          # noqa: E731
    assert "ok" in aw.shore_line(db, at(2, 12)) and "ok" in aw.shore_line(db, at(3, 13))    # still being made
    assert "PROBLEM, missing for 2027-01-03" in aw.shore_line(db, at(3, 15)) and "PROBLEM" in aw.shore_line(db, at(4, 6))
    posts.pop()                                                 # posted, but X refused it
    assert "PROBLEM, not on x" in aw.shore_line(db, at(2, 12))


def test_a_settlement_far_from_the_last_trade_does_not_stop_the_video_but_a_wrong_day_does():
    rows = [{"trade_date": "2027-01-08", "close": 3.00}, {"trade_date": "2027-01-01", "close": 2.90}]
    q = type("Q", (), {"__getattr__": lambda s, n: lambda *a: s, "execute": lambda s: type("R", (), {"data": rows})()})()
    db = type("D", (), {"table": lambda s, n: q})()
    fig = {"end": "2027-01-08", "week_from": "2027-01-01", "month_from": "2026-12-08", "rows": [
        {"group": "cargo", "name": "Natural gas", "ticker": "NGG27.NYM", "close": 3.03, "traded": 3.001, "close_week": 2.9, "close_month": 2.8}]}
    assert w.against_our_record(db, fig) == []
    fig["rows"][0]["traded"] = 3.05
    assert len(w.against_our_record(db, fig)) == 1


def test_the_same_week_never_goes_out_twice(monkeypatch):
    import social_post as sp

    held = {"video/shore.json": (200, {"2026-12-27": {"end": "2026-12-24"}})}
    monkeypatch.setattr(sp, "_get", lambda p: type("R", (), {"status_code": held.get(p, (400, 0))[0], "json": lambda s: held[p][1]})())
    assert w.already_out("2027-01-03", "2026-12-31") == ""
    assert "went out as" in w.already_out("2026-12-28", "2026-12-24")                      # a Monday run of the same week
    held["video/shore-2027-01-03.posted"] = (200, 0)
    assert "already posted" in w.already_out("2027-01-03", "2026-12-31")
