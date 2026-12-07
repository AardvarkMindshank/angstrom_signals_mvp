import news_light as nl


def v(**k):
    base = {"news_side": "none", "market_shock": False, "market_shock_side": "none", "quiet_move": False,
            "sell_the_news": "none", "bad_news_priced_in": "none", "top_story": {"title": "T", "outlets": 5}}
    return {**base, **k}


def test_agrees_and_caution_by_direction():
    assert nl.light(v(news_side="good"), "long")["light"] == "agrees"
    assert nl.light(v(news_side="good"), "short")["light"] == "caution"
    assert nl.light(v(news_side="bad"), "short")["light"] == "agrees"


def test_a_news_driven_drop_is_a_caution_on_a_reversal_long():
    got = nl.light(v(news_side="bad"), "long", "capitulation")
    assert got["light"] == "caution" and "news-driven drop" in got["why"]


def test_quiet_flush_and_sell_the_news():
    assert nl.light(v(quiet_move=True), "long", "flush")["light"] == "quiet"
    assert "stronger" in nl.light(v(quiet_move=True), "long", "flush")["why"]
    assert nl.light(v(news_side="good", sell_the_news="showing"), "long")["light"] == "caution"
    assert nl.light(v(news_side="bad", bad_news_priced_in="watch"), "short")["light"] == "caution"


def test_shock_and_nothing():
    assert nl.light(v(market_shock=True, market_shock_side="bad"), "long")["light"] == "caution"
    assert nl.light(v(), "long") is None and nl.light(None, "long") is None
