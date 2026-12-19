"""Set cards: the provided Sets shown by their job in a funnel, one card per Set (settings model, 19 Dec 2026; first
built 18 Nov 2026 with long/short twins on one card).

This only changes how the list is shown. Every card option still points at one of the existing provided Sets, so a
card dragged onto a scan or a funnel stage hands over exactly the Set it did before: nothing in scanning, studies
or the certified scoring changes. Card names stay in English, like every provided Set's name.
"""

from __future__ import annotations

from i18n import mark, t

import plans

# 19 Dec 2026 (settings model, approved): one card per provided Set, grouped by its job in a funnel. Direction and
# chart are settings of the Set (chosen on the scan row or the funnel stage), so no card joins twin Sets any more.
IDEAS = (
    ("market", mark("Market filter"), mark("Is the whole market in good shape?")),
    ("trend", mark("Trend filter"), mark("Is this asset trending, or leading its market?")),
    ("timing", mark("Timing"), mark("Is now the moment: a dip, a breakout or a turn?")),
    ("caution", mark("Caution"), mark("Any reason to stand aside?")),
    ("driver", mark("Driver"), mark("For forex and commodities: is what moves the price on our side?")),
)

TF_LABEL = {"1w": mark("Weekly"), "1d": mark("Daily"), "12h": "12h", "4h": "4h", "1h": "1h", "15m": "15m"}


def _provided() -> dict:
    import provided
    return provided.sets()


def placed_keys() -> set[str]:
    return set(_provided())


def tag(entry_plan: str, user_plan: str) -> dict:
    """Plan facts for one list item: its plan, whether this account's plan includes it, and the label shown when
    it doesn't (PLUS or PRO, with the reason on hover)."""
    locked = not plans.includes(user_plan, entry_plan)
    return {"plan": entry_plan, "locked": locked,
            "tag": t(plans.LABEL[entry_plan]) if locked else "",
            "tag_colour": plans.COLOUR.get(entry_plan, ""),
            "tag_hover": t(plans.WHY.get(entry_plan, "")) if locked else ""}


def build(entries: list[dict], docs: dict, user_plan: str, display: str) -> dict:
    """The list as cards. entries: the library's Set entries (prism_board._set_entry), docs: key -> Set document.
    Returns {"ideas": [...], "mine": [...]} where each idea holds its cards, and a card holds its option members
    (each with the Set key a drag or + hands over). Items the plan doesn't include are left out when display is
    "hide", or marked locked for "grey"."""
    by_key = {e["key"]: e for e in entries}
    for e in entries:
        e.update(tag(plans.set_level(docs.get(e["key"])), user_plan))

    cards = {}
    from signal_groups import settings as st
    for key, doc in _provided().items():
        e = by_key.get(key)
        if not e or (e["locked"] and display == "hide"):
            continue
        _default, allowed = st.charts_of(doc)
        directional = st.direction_mode(doc) in ("mirror", "explicit")
        cards[key] = {"id": key, "name": e["name"], "line": e.get("line") or doc.get("question") or "",
                      "members": [{"dir": "", "tf": "", "tf_label": "", "key": key}],
                      "dirs": ["long", "short"] if directional else [],
                      "short_name": doc.get("short_name") if directional else None,
                      "tfs": [c.lower() for c in allowed], "job": doc.get("job"),
                      "more": e.get("more"), "evidence": e.get("evidence"), "icons": e.get("icons"),
                      **{k: e[k] for k in ("plan", "locked", "tag", "tag_colour", "tag_hover")}}

    ideas = []
    for key, title, sub in IDEAS:
        listed = [c for c in cards.values() if c["job"] == key]
        if listed:
            ideas.append({"key": key, "title": t(title), "sub": t(sub), "cards": listed})
    placed = placed_keys()
    loose = [e for e in entries if e.get("provided") and e["key"] not in placed
             and not (e["locked"] and display == "hide")]
    mine = [e for e in entries if not e.get("provided") and not (e["locked"] and display == "hide")]
    return {"ideas": ideas, "loose": [e["key"] for e in loose], "mine": [e["key"] for e in mine]}


def resolve(key: str, direction: str | None = None, stage_tf: str | None = None) -> str:
    """The provided Set a card points at. Since the settings model (19 Dec 2026) that is the card's own Set: the
    direction and chart are settings, not other Sets."""
    return key
