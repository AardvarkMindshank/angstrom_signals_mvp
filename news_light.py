"""🚦 The news light beside a funnel's assets (7 Dec 2026, agreed with Angus; Fast funnels mock-up, boards 2 and 3).

From the asset's "News on the asset" reading (signal_library/signals_news.py) and the funnel's direction and kind:

    agrees   green   the news reads the funnel's way (good news on a long, bad news on a short)
    caution  amber   the news goes against it, a market-wide shock against it, sell the news on a long (bad news
                     priced in on a short), or, on a reversal funnel, a fall (rise) that has a cause
    quiet    grey    a big move with no story behind it (on a reversal funnel: often a flush, so stronger)
    none             no news either way: says nothing

Shown beside a candidate, never used to drop one. Pure: light(value, direction, kind) -> dict or None.
"""
from __future__ import annotations

from i18n import mark, t

REVERSAL_KINDS = ("capitulation", "flush", "top")


def _story(v: dict) -> dict:
    s = v.get("landed") or v.get("top_story") or {}
    return {"title": s.get("title"), "outlets": s.get("outlets"), "mood": s.get("mood"), "hours_ago": s.get("hours_ago")}


def light(v: dict | None, direction: str, kind: str = "trend") -> dict | None:
    """The light for one asset, or None when there is nothing to show."""
    if not v:
        return None
    up = direction != "short"
    reversal = kind in REVERSAL_KINDS
    side = v.get("news_side") or "none"
    with_us = (side == "good") if up else (side == "bad")
    against = (side == "bad") if up else (side == "good")
    shock_against = v.get("market_shock") and v.get("market_shock_side") == ("bad" if up else "good")
    turned = v.get("sell_the_news") if up else v.get("bad_news_priced_in")
    if turned in ("watch", "showing"):
        why = (mark("Sell the news: expected good news landed after a run-up, and the price is now below where it was")
               if up and turned == "showing" else
               mark("Sell the news to watch: expected good news landed after a run-up") if up else
               mark("Bad news priced in: expected bad news landed after a fall, and the price is now above where it was")
               if turned == "showing" else mark("Bad news priced in, to watch: expected bad news landed after a fall"))
        return {"light": "caution", "why": t(why), **_story(v)}
    if shock_against:
        return {"light": "caution", "why": t(mark("A market-wide shock against this direction")),
                "title": (v.get("top_story") or {}).get("title")}
    if against:
        why = (mark("Caution: a news-driven drop. Drops with a cause like this often keep going.") if reversal and up else
               mark("Caution: a news-driven rise. Rises with a cause like this often keep going.") if reversal else
               mark("Caution: the news goes against this direction"))
        return {"light": "caution", "why": t(why), **_story(v)}
    if with_us:
        return {"light": "agrees", "why": t(mark("News agrees with this direction")), **_story(v)}
    if v.get("quiet_move"):
        why = (mark("Quiet move: no news behind it, which is often a flush (stronger for this funnel)") if reversal
               else mark("Quiet move: no news behind it"))
        return {"light": "quiet", "why": t(why), "move_x_usual": v.get("move_x_usual")}
    return None
