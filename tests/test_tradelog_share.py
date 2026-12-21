"""📣 Share my trades: what gets posted after a sync (tradelog_share.plan)."""
from datetime import datetime, timedelta, timezone

import tradelog_share as ts

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
SINCE = NOW - timedelta(days=10)


def pos(pid, at, asset="Stock|TSLA", side="long", lev=3, stop=100.0, inv=1000, value=1100, platform="etoro", **kw):
    return {"platform": platform, "position_id": pid, "asset_key": asset, "name": "Tesla", "symbol": "TSLA",
            "direction": side, "leverage": lev, "opened_at": at.isoformat(), "stop_loss": stop, "invested_usd": inv,
            "value_usd": value, **kw}


def trip(pid, opened, closed, asset="Stock|TSLA", side="long", inv=1000, net=124, entry=100, exit_=104.1,
         kind="take_profit", platform="etoro", **kw):
    return {"platform": platform, "position_id": pid, "asset_key": asset, "name": "Tesla", "symbol": "TSLA",
            "direction": side, "leverage": 3, "opened_at": opened.isoformat(), "closed_at": closed.isoformat(),
            "invested_usd": inv, "net_result_usd": net, "entry_price": entry, "exit_price": exit_, "exit_kind": kind, **kw}


def shared(p, **kw):
    """The log row of a position already shared as an open."""
    return {"position_key": ts.position_of(p), "event": "open", "asset_key": p["asset_key"], "direction": p["direction"],
            "opened_at": p["opened_at"], **kw}


def run(open_rows=(), trips=(), log=(), sharing=True, finishing=False, platform="etoro", purposes=None, account=20000,
        opens_today=0):
    return ts.plan(platform, sharing, finishing, SINCE, list(open_rows), list(trips), list(log), purposes or {}, account,
                   NOW, opens_today)


def test_new_positions_in_one_asset_are_one_open_post_with_the_purpose_and_the_hour():
    a, b = NOW - timedelta(hours=5, minutes=20), NOW - timedelta(hours=4)
    posts, rows, open_now, _ = run([pos("1", a), pos("2", b)], purposes={"1": {"kind": "swing", "out_days": 14}})
    assert len(posts) == 1
    t = posts[0]["trade"]
    assert (t["action"], t["parts"], t["lev"], t["stop"]) == ("open", 2, 3, True)
    assert t["purpose"] == {"kind": "swing", "out": 14}
    assert t["at"] == a.replace(minute=0).isoformat()                  # to the hour, never the exact minute
    assert "Opened a long in Tesla" in t["body"] and "$" not in t["body"]
    assert {r["event"] for r in rows} == {"open"} and len(rows) == 2 and open_now == 2


def test_nothing_opened_before_sharing_began_is_posted_and_nothing_twice():
    assert run([pos("1", SINCE - timedelta(days=1))])[0] == []
    p = pos("2", NOW - timedelta(hours=1))
    assert run([p], log=[shared(p)])[0] == []


def test_copied_trades_rewards_and_assets_marketnavi_does_not_follow_are_never_posted():
    at = NOW - timedelta(hours=1)
    assert run([pos("1", at, copied=True), pos("2", at, asset_key=None)])[0] == []
    assert run(trips=[trip("9", at, NOW, reward=True)])[0] == []


def test_what_is_left_after_a_part_close_under_a_new_id_is_not_a_new_open():
    first = pos("1", NOW - timedelta(days=3))
    left = pos("2", NOW - timedelta(days=3))                            # same open time, new id
    assert run([left], log=[shared(first)])[0] == []


def test_a_later_entry_is_added_to():
    first = pos("1", NOW - timedelta(days=3))
    posts, *_ = run([first, pos("2", NOW - timedelta(hours=2))], log=[shared(first)])
    assert posts[0]["trade"]["action"] == "add"


def test_a_part_close_is_a_trim_and_the_rest_is_not_counted_twice_when_etoro_merges_them():
    first = pos("1", NOW - timedelta(days=3), inv=3000)
    piece = trip("77", NOW - timedelta(days=3), NOW - timedelta(days=1), inv=1000, net=81)
    posts, rows, open_now, _ = run([first], [piece], log=[shared(first)])
    t = posts[0]["trade"]
    assert t["action"] == "trim" and t["share"] == "about a quarter" and t["pct"] == 8.1 and open_now == 1
    # the rest closes; eToro hands back one trip with both pieces in it
    merged = trip("1", NOW - timedelta(days=3), NOW - timedelta(hours=1), inv=4000, net=81 + 150, parts=2)
    posts, *_ = run([], [merged], log=[shared(first), rows[0]])
    t = posts[0]["trade"]
    assert t["action"] == "rest" and t["pct"] == 5.0                    # only the remaining 3000 and its 150


def test_a_win_and_a_loss_in_one_asset_in_one_sync_are_two_posts():
    a, b = pos("1", NOW - timedelta(days=2)), pos("2", NOW - timedelta(days=1))
    win = trip("1", NOW - timedelta(days=2), NOW - timedelta(hours=3), net=200)
    loss = trip("2", NOW - timedelta(days=1), NOW - timedelta(hours=1), net=-150, kind="stop_loss")
    posts, *_ = run([], [win, loss], log=[shared(a), shared(b)])
    assert sorted(p["trade"]["pct"] for p in posts) == [-15.0, 20.0]


def test_a_full_close_has_result_price_move_account_share_hold_and_how():
    p = pos("1", NOW - timedelta(days=9))
    posts, rows, open_now, _ = run([], [trip("1", NOW - timedelta(days=9), NOW - timedelta(hours=2))], log=[shared(p)])
    t = posts[0]["trade"]
    assert (t["action"], t["pct"], t["move"], t["days"], t["how"]) == ("close", 12.4, 4.1, 9, "tp")
    assert t["acct"] == round(124 / (20000 - 124) * 100, 1)            # the account before the result
    assert t["body"] == "Closed a long in Tesla: +12.4%" and open_now == 0


def test_a_close_by_hand_or_by_etoro_gets_no_label():
    p = pos("1", NOW - timedelta(days=2))
    t = run([], [trip("1", NOW - timedelta(days=2), NOW, kind="by_hand")], log=[shared(p)])[0][0]["trade"]
    assert "how" not in t


def test_a_short_loss_reads_the_right_way_round():
    p = pos("1", NOW - timedelta(days=4), side="short", asset="Stock|NVDA")
    loss = trip("1", NOW - timedelta(days=4), NOW - timedelta(hours=1), asset="Stock|NVDA", side="short", net=-180,
                entry=100, exit_=108.9, kind="stop_loss")
    t = run([], [loss], log=[shared(p)])[0][0]["trade"]
    assert t["pct"] == -18.0 and t["move"] == -8.9 and t["how"] == "stop"   # the page shows the price ↑8.9%


def test_opened_and_closed_between_syncs_is_one_post_but_not_when_finishing():
    r = trip("5", NOW - timedelta(hours=8), NOW - timedelta(hours=2), net=-32, kind="by_hand")
    t = run(trips=[r])[0][0]["trade"]
    assert t["action"] == "roundtrip" and t["hours"] == 6
    assert run(trips=[r], sharing=False, finishing=True)[0] == []


def test_finishing_still_posts_the_closes_of_shared_trades_but_no_new_opens():
    p = pos("1", NOW - timedelta(days=2))
    new = pos("3", NOW - timedelta(hours=1), asset="Stock|AAPL")
    posts, *_ = run([new], [trip("1", NOW - timedelta(days=2), NOW - timedelta(hours=1))], log=[shared(p)],
                    sharing=False, finishing=True)
    assert [p["trade"]["action"] for p in posts] == ["close"]


def test_opens_stop_at_the_daily_limit_but_closes_never_do():
    p = pos("1", NOW - timedelta(days=2))
    posts, *_ = run([pos("9", NOW - timedelta(hours=1), asset="Stock|AAPL")],
                    [trip("1", NOW - timedelta(days=2), NOW)], log=[shared(p)], opens_today=ts.OPENS_PER_DAY)
    assert [p["trade"]["action"] for p in posts] == ["close"]


def test_spot_buys_more_and_sells_and_a_little_dust_counts_as_sold_out():
    hold = pos("binance:hold:BTC", NOW - timedelta(days=5), asset="Crypto|bitcoin", lev=1, stop=None,
               platform="binance", units=1.0, value=1000)
    posts, rows, *_ = run([hold], platform="binance")
    t = posts[0]["trade"]
    assert t["body"] == "Bought Tesla" and "stop" not in t                   # no stop facts from spot platforms
    log = [{k: v for k, v in rows[0].items() if k != "update"}]
    moved_in = {**hold, "units": 1.5, "value_usd": 1500}                 # coins from a wallet: no cost, no post
    assert run([moved_in], log=log, platform="binance")[0] == []
    more = {**hold, "units": 1.5, "value_usd": 1500, "invested_usd": 1500}
    posts, rows2, *_ = run([more], log=log, platform="binance")
    assert posts[0]["trade"]["action"] == "add" and rows2[0]["update"] is True
    dust = {**hold, "units": 0.001, "value_usd": 3}
    sell = trip("binance:42", NOW - timedelta(days=5), NOW - timedelta(hours=1), asset="Crypto|bitcoin", kind=None,
                platform="binance")
    posts, rows, open_now, retire = run([dust], [sell], log=log, platform="binance")
    assert posts[0]["trade"]["action"] == "close" and posts[0]["trade"]["body"].startswith("Sold Tesla")
    assert retire == ["Crypto|bitcoin|long|hold"] and open_now == 0


def test_the_demo_and_unknown_platforms_never_post():
    assert run([pos("1", NOW - timedelta(hours=1))], platform="etoro_demo")[0] == []


def test_a_spot_holding_moved_out_to_a_wallet_is_no_longer_shared():
    hold = pos("binance:hold:ETH", NOW - timedelta(days=5), asset="Crypto|ethereum", lev=1, platform="binance")
    log = [shared(hold, units=1000)]
    posts, rows, open_now, retire = run([], [], log=log, platform="binance")
    assert posts == [] and retire == ["Crypto|ethereum|long|hold"] and open_now == 0


def test_after_selling_part_of_a_spot_holding_its_size_is_kept_so_buying_back_posts():
    hold = pos("binance:hold:BTC", NOW - timedelta(days=5), asset="Crypto|bitcoin", lev=1, platform="binance", inv=500)
    sell = trip("binance:7", NOW - timedelta(days=5), NOW - timedelta(hours=1), asset="Crypto|bitcoin", inv=500,
                net=40, kind=None, platform="binance")
    posts, rows, *_ = run([hold], [sell], log=[shared(hold, units=1000)], platform="binance")
    assert posts[0]["trade"]["action"] == "trim"
    assert [r for r in rows if r.get("update")] == [{"position_key": "Crypto|bitcoin|long|hold", "event": "open",
                                                      "units": 500.0, "update": True}]
