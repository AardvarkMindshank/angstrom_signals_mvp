import briefing
import crew_posts
import numwords


def test_percent_and_dollars():
    assert numwords.figures("SPY fell zero point nine five percent yesterday.") == "SPY fell 0.95% yesterday."
    assert numwords.figures("rose seven point eight percent to about forty seven thousand seven hundred dollars") \
        == "rose 7.8% to about $47,700"


def test_small_words_left_alone():
    assert numwords.figures("one of the two big stories") == "one of the two big stories"


def test_outlook_reads_figures_voice_reads_words():
    text = briefing.outlook_text("Gold rose two percent.")
    assert text == "Gold rose 2%."
    assert "percent" in briefing.for_voice(text)


def test_crew_posts_use_figures():
    assert crew_posts.clean("Gold at three thousand eight hundred and three dollars an ounce") == "Gold at $3,803 an ounce"
