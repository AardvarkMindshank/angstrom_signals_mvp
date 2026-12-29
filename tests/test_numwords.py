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
    assert said == ("Fed at seven PM UTC, jobs at one thirty PM UTC, Tokyo seven oh five AM UTC, "
                    "then midnight UTC. Close nine forty five PM.")


def test_am_and_pm_said_without_a_pause_between_the_letters():
    said = briefing.for_voice("The Fed speaks at 2 p.m. Eastern, then 8 a.m. Then lunch at 9 A.M. sharp.")
    assert said == "The Fed speaks at 2 PM Eastern, then 8 AM. Then lunch at 9 AM sharp."


def test_millions_after_a_figure_stay_a_word():
    """29 Dec 2026: the Outlook said "37.7 $1,000,000 in liquidations"."""
    for said in ("37.7 million dollars", "thirty seven point seven million dollars", "$37.7 million"):
        assert numwords.figures(f"with {said} in liquidations and two") == "with $37.7 million in liquidations and two"
    assert numwords.figures("minus 4.2 billion dollars, 3 trillion dollars, 12.5 million coins") == "-$4.2 billion, $3 trillion, 12.5 million coins".replace("-$", "minus $", 1)
    assert numwords.figures("two million dollars and 48 thousand dollars") == "$2,000,000 and $48 thousand"
    assert numwords.figures("fell -4.2 billion dollars") == "fell -$4.2 billion"
    assert briefing.for_voice("with $37.7 million in liquidations") == "with 37.7 million dollars in liquidations"
