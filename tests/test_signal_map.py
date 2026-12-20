

def test_map_colours_go_by_an_untranslated_category():
    """The map's colours go by "ck", the English category, in every language (QA, 20 Dec 2026)."""
    import signal_map
    known = {"Trend", "Momentum", "Volume", "Structure", "Regime", "Positioning", "Sentiment", "News", "Company"}
    for lang in ("en", "ja", "de", "th"):
        assert {s["ck"] for s in signal_map.translated(lang)["signals"]} <= known
