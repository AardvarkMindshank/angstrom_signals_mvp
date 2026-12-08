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


def test_clock_times_spoken_naturally():
    said = briefing.for_voice("Fed at 19:00 UTC, jobs at 13:30 UTC, Tokyo 07:05 UTC, then 00:00 UTC. Close 21:45.")
    assert said == ("Fed at seven p.m. UTC, jobs at one thirty p.m. UTC, Tokyo seven oh five a.m. UTC, "
                    "then midnight UTC. Close nine forty five p.m.")
