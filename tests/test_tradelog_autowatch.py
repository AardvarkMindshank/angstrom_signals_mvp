"""Open positions onto the watchlist: what gets added, what is left alone, and the plan limit."""
import tradelog_autowatch as aw

KNOWN = {"Crypto|solana": ("crypto", "solana", "Solana (SOL)"), "Crypto|bitcoin": ("crypto", "bitcoin", "Bitcoin (BTC)"),
         "Stock|NVDA": ("equity", "NVDA", "NVIDIA"), "Stock|AAPL": ("equity", "AAPL", "Apple")}


def pos(key, name, copied=False):
    return {"asset_key": key, "name": name, "copied": copied}


def test_adds_only_what_is_missing_and_followed():
    got = aw.plan_for([pos("Crypto|solana", "Solana"), pos("Crypto|bitcoin", "Bitcoin"), pos("Stock|NVDA", "NVIDIA"),
                       pos("Stock|NVDA", "NVIDIA"), pos(None, "Gold"), pos("Stock|ZZZZ", "Tiny Co")],
                      {"crypto_watchlist": {"bitcoin": "Bitcoin (BTC)"}, "stock_watchlist": {}},
                      {"skipped": []}, KNOWN, 100)
    assert got["crypto"] == {"solana": "Solana (SOL)"} and got["equity"] == {"NVDA": "NVIDIA"}
    assert got["added_keys"] == ["Crypto|solana", "Stock|NVDA"]
    assert got["uncovered"] == ["Gold", "Tiny Co"] and got["full"] == 0


def test_removed_by_the_member_and_copied_trades_are_left_alone():
    opened = [pos("Crypto|solana", "Solana"), pos("Stock|AAPL", "Apple", copied=True)]
    got = aw.plan_for(opened, {}, {"skipped": ["Crypto|solana"]}, KNOWN, 100)
    assert got["added_keys"] == []
    got = aw.plan_for(opened, {}, {"skipped": ["Crypto|solana"], "include_copied": True}, KNOWN, 100)
    assert got["added_keys"] == ["Stock|AAPL"]


def test_the_plan_limit_counts_both_watchlists():
    prefs = {"crypto_watchlist": {f"c{i}": "x" for i in range(5)}, "stock_watchlist": {f"S{i}": "x" for i in range(4)}}
    got = aw.plan_for([pos("Crypto|solana", "Solana"), pos("Stock|NVDA", "NVIDIA"), pos("Stock|AAPL", "Apple")],
                      prefs, {}, KNOWN, 10)
    assert got["added_keys"] == ["Crypto|solana"] and got["full"] == 2
    assert aw.plan_for([pos("Stock|NVDA", "NVIDIA")], prefs, {}, KNOWN, None)["added_keys"] == ["Stock|NVDA"]


def test_message_is_translatable():
    import i18n
    assert "{names}" in i18n.translate(aw.ADDED, "de") and i18n.translate(aw.ADDED, "en", names="Solana") .endswith("Solana.")
