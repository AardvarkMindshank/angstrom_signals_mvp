"""🎛️ George's settings (docs/design/agreed/george_settings; provided.GEORGE): what the member chose, made safe. They live in the member's own
settings under "george"; anything missing or out of range falls back to the board's default, and no number passes provided.GEORGE["range"]."""
from __future__ import annotations

import math

from provided import GEORGE

PICKS = {"releases": ("pause", "half", "carry"), "shape": ("auto", "equal", "bigger"), "place": ("auto", "moves", "fib"), "steps": ("auto", 2, 3, 4, 5)}
MARKETS, STYLES = ("equity", "crypto"), ("day", "swing", "long")


def _of(raw, k: str) -> dict:
    v = raw.get(k) if isinstance(raw, dict) else None
    return v if isinstance(v, dict) else {}


def _within(v, step: float, low: float, high: float, other: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not abs(v) < 1e6:
        return other
    return round(min(high, max(low, round(v / step) * step)), 2)


def clean(raw) -> dict:
    """The settings as George uses them: {risk: {level, own}, mix: {level, own, moves}, markets, releases, platforms: {on, first}, ladder, numbers, shares}."""
    risk, mix, ladder, on = _of(raw, "risk"), _of(raw, "mix"), _of(raw, "ladder"), _of(raw, "platforms")
    base = GEORGE["risk"]["balanced"]
    own = {k: _within(_of(risk, "own").get(k), *GEORGE["range"][k], base[k]) for k in base} if _of(risk, "own") else None
    if own:
        own["total"] = max(own["total"], math.ceil(own["per"]))                # there is always room for one idea
    level = risk.get("level") if str(risk.get("level")) in GEORGE["risk"] or (risk.get("level") == "custom" and own) else "balanced"
    mine = {k: _within(_of(mix, "own").get(k), 5, 0, 100, GEORGE["mix"]["balanced"][k]) for k in STYLES} if _of(mix, "own") else None
    if mine and sum(mine.values()) > 100:
        mine = None
    split = mix.get("level") if str(mix.get("level")) in GEORGE["mix"] or (mix.get("level") == "custom" and mine) else "balanced"
    markets = {m: _of(raw, "markets").get(m) is not False for m in MARKETS}
    if not any(markets.values()):
        markets = dict.fromkeys(MARKETS, True)
    pick = lambda box, k, d: box.get(k) if isinstance(box.get(k), (str, int)) and not isinstance(box.get(k), bool) and box.get(k) in PICKS[k] else d                    # noqa: E731
    shares = dict(mine if split == "custom" else GEORGE["mix"][split])
    text = lambda d: {str(k)[:20]: v for k, v in list(d.items())[:12]}                                                           # noqa: E731
    return {"risk": {"level": level, "own": own}, "mix": {"level": split, "own": mine, "moves": mix.get("moves") is not False}, "markets": markets,
            "releases": pick(raw if isinstance(raw, dict) else {}, "releases", "pause"),
            "platforms": {"on": {p: {m: bool(v.get(m)) for m in MARKETS if isinstance(v.get(m), bool)} for p, v in text(_of(on, "on")).items() if isinstance(v, dict)},
                          "first": {m: v[:20] for m, v in _of(on, "first").items() if m in MARKETS and isinstance(v, str)}},
            "ladder": {"shape": pick(ladder, "shape", "auto"), "place": pick(ladder, "place", "auto"), "steps": pick(ladder, "steps", "auto"), "tp": ladder.get("tp") is not False, "trail": ladder.get("trail") is not False},
            "numbers": dict(own if level == "custom" else GEORGE["risk"][level]), "shares": {**shares, "cash": round(100 - sum(shares.values()), 2)}}


def load(db, uid: str) -> dict:
    rows = db.table("user_preferences").select("settings").eq("user_id", uid).limit(1).execute().data or []
    all_ = rows[0].get("settings") if rows else None
    return clean(all_.get("george") if isinstance(all_, dict) else None)


def limits(s: dict) -> dict:
    """% of all the money at risk if every safety exit is hit: everything, and coins."""
    return {"total_risk": s["numbers"]["total"], "crypto_risk": s["numbers"]["total"] * GEORGE["crypto_of_total"]}


def kept(s: dict) -> dict:
    """What a decision remembers of them, so results under different settings can be compared."""
    return {"risk": s["risk"]["level"], "numbers": s["numbers"], "mix": s["mix"]["level"], "shares": s["shares"], "moves": s["mix"]["moves"], "markets": s["markets"], "releases": s["releases"], "ladder": s["ladder"]}
