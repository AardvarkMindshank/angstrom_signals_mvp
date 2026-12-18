"""
Lattice Group editor: the logic behind the drag-and-drop screen (docs/design/lattice_prism.md §7, build stage 4).

The browser component only draws and sends back a simple editor model. Everything that decides anything happens
here, with the engine's own validator: turning the model into an `angstrom.group/1` document, the blocks and
warnings, the auto-written description, and turning a saved Group back into a model.

Editor model:
    {"name": str, "question": str,
     "members": [{"key", "id", "version", "timeframe", "role"}],
     "rules": [{"id", "label", "joiner": "all" | "any",
                "clauses": [{"operand": "score" | "<member key>:<field>", "op": ..., "value": str}]}],
     "otherwise": {"id", "label"}}

Ops: "gte" (is at least), "lte" (is at most) for numbers; "yes", "no" for yes/no fields; "is", "is_not" for labels.
"""

from __future__ import annotations

from i18n import mark, t

import canvas_tiles
import copy
import json
import re

import signal_groups as sg
import signal_library as sl
from signal_library import plain_names
import market_fit
from signal_groups.units import score_from_display, score_to_display
from signal_library import fields

LINEAGE = 3
ROLES = ("score", "condition", "levels", "context")
ROLE_HINT = {
    "score": mark("Counts towards the Group score (−100 to +100), using the signal's standard score."),
    "condition": mark("Used only in the rules, not in the score."),
    "levels": mark("Supplies price levels (support, resistance) for later strategies."),
    "context": mark("Shown alongside the result, but changes nothing."),
}
CATEGORY = {"trend": mark("Trend"), "momentum": mark("Momentum"), "regime": mark("Regime"), "structure": mark("Structure"),
            "volume": mark("Volume"), "sentiment": mark("Sentiment"), "positioning": mark("Positioning"),
            "company": mark("Company")}
CATEGORY_ICON = {"trend": "trend", "momentum": "momentum", "regime": "regime", "structure": "structure",
                 "volume": "volume", "sentiment": "sentiment"}
DIRECTION_MAP = {"up": 1, "down": -1, "mixed": 0}
OPS = {"gte": "is at least", "lte": "is at most", "yes": "is yes", "no": "is no", "is": "is", "is_not": "is not",
       "exists": "has a value",     # "exists": there is one (for example a support zone at all)
       "within": "in the last", "not_within": "not in the last",   # a "candles ago" field: within N candles
       "is_one_of": "is one of"}                                     # a Group label, any of several (19 Dec 2026)
RECENCY = "recency"      # what the screen calls a "candles ago" field (fields.CANDLES_AGO): offers within / not within
EVENT = "event"          # recent events of a signal (structure breaks, divergences), 18 Dec 2026
# What a rule can ask about a signal's recent events: id -> (plain words, the engine's event filter). Ordered as shown.
EVENT_CHOICES = {
    "structure.breaks": [
        ("up", "break up", {"direction": "bullish"}),
        ("down", "break down", {"direction": "bearish"}),
        ("choch_up", "CHoCH up (turned up)", {"direction": "bullish", "kind_in": ["CHoCH"]}),
        ("choch_down", "CHoCH down (turned down)", {"direction": "bearish", "kind_in": ["CHoCH"]}),
        ("bos_up", "BOS up (with the trend)", {"direction": "bullish", "kind_in": ["BOS"]}),
        ("bos_down", "BOS down (with the trend)", {"direction": "bearish", "kind_in": ["BOS"]}),
    ],
    "ta.divergence": [
        ("bullish", "bullish, regular or hidden", {"type_in": ["regular_bullish", "hidden_bullish"]}),
        ("bearish", "bearish, regular or hidden", {"type_in": ["regular_bearish", "hidden_bearish"]}),
        ("regular_bullish", "regular bullish", {"type_in": ["regular_bullish"]}),
        ("regular_bearish", "regular bearish", {"type_in": ["regular_bearish"]}),
        ("hidden_bullish", "hidden bullish", {"type_in": ["hidden_bullish"]}),
        ("hidden_bearish", "hidden bearish", {"type_in": ["hidden_bearish"]}),
    ],
}
MARKETS = ("crypto", "equity", "commodity", "forex")    # the four market icons, in this order
MAX_COUNT = 9            # "at least N of these lines": N from 2
TF_WORDS = {"15m": "15-minute", "30m": "30-minute", "1h": "hourly", "4h": "4-hour", "12h": "12-hour", "1D": "daily", "1W": "weekly"}
SUGGESTED_LABELS = [("bullish", "Bullish"), ("bearish", "Bearish"), ("stretched_up", "Stretched up"),
                    ("stretched_down", "Stretched down"), ("buying", "Buying"), ("selling", "Selling")]


# ----------------------------------------------------------------------------------------------- catalogue

def _usable(definition) -> bool:
    # Crypto-only signals (funding, open interest, liquidations) too (10 Dec 2026: they were left out, so the four
    # provided liquidation Sets opened empty and none of them could be used in your own Groups or Sets). On an equity
    # they answer Unknown, said on their card.
    return definition.scope in ("asset", "crypto_asset") and fields.described(definition.key)


# Settings for research replays only (13 Dec 2026): never shown on a signal's card or kept from the editors.
# recorded_only (insights.*: leave out days rebuilt from a feed's history), point_in_time (flows: leave out backfill).
STUDY_ONLY = {"recorded_only", "point_in_time"}


def catalogue() -> list[dict]:
    """Every signal the editor offers, with what the screen needs to show and check it."""
    out = []
    for d in sl.REGISTRY.latest():
        if not _usable(d):
            continue
        table = fields.FIELDS[d.key]
        operands = []
        if d.id in EVENT_CHOICES:                 # recent events: "a CHoCH up in the last 3 candles"
            operands.append({"field": "events", "type": EVENT, "label": t("Recent events"), "scale": "candles",
                             "labels": [c[0] for c in EVENT_CHOICES[d.id]],
                             "words": {c[0]: t(c[1]) for c in EVENT_CHOICES[d.id]}, "range": None})
        for path, desc in table.items():
            if desc["type"] in (fields.EVENTS, fields.OTHER):
                continue
            if "*" in path:                       # a list: offer its first item ("support.0" = the nearest support)
                path = path.replace("*", "0")
            label = t(plain_names.field_name(d.id, path))    # plain words (18 Dec 2026), "To opening range high (%)"
            kind = desc["type"]
            if desc.get("unit") == fields.CANDLES_AGO:      # "yellow cross · in the last 3 candles"
                kind = RECENCY
            values = desc.get("labels") or []
            operands.append({"field": path, "type": kind, "label": label, "scale": fields.scale_text(desc),
                             "labels": values, "words": {v: t(plain_names.label_word(d.id, path, v)) for v in values},
                             "range": desc.get("range")})
        badge = (t("History from Nov 2026") if ("sentiment" in d.requires or "options" in d.requires) else
                 t("Market-wide") if "tides" in d.requires else t("Crypto only") if d.scope == "crypto_asset" else "")
        out.append({
            "id": d.id, "version": d.version, "name": t(d.name), "category": d.category,
            "category_label": t(CATEGORY.get(d.category, d.category.title())), "icon": CATEGORY_ICON.get(d.category, "trend"),
            "timeframes": list(d.timeframes), "hint": t(d.interpretation or d.calculation or "")[:220],
            "badge": badge, "can_score": _score_transform(d.key) is not None, "operands": operands,
            "tile": canvas_tiles.tile_of(d.id),           # its picture (canvas_tiles.py)
            # where it works (18 Dec 2026): crypto, equities, commodities, forex; the reason where it can't
            "fit": [(t(why) if why else None) for why in (market_fit.reason(d.id, mk) for mk in MARKETS)],
            # Settings a person may change (such as an EMA's length): shown on the signal's card in the editors.
            "params": {name: {"default": p.default, "kind": p.kind, "min": p.minimum, "max": p.maximum,
                              "choices": list(p.choices), "doc": p.doc, "label": t(plain_names.setting_name(name)),
                              "words": {str(c): t(plain_names.choice_word(c)) for c in p.choices}}
                       for name, p in d.params.items() if name not in STUDY_ONLY},
        })
    order = list(CATEGORY)
    english = {d.id: d.name for d in sl.REGISTRY.latest()}       # the same order in every language
    return sorted(out, key=lambda s: (order.index(s["category"]) if s["category"] in order else 99,
                                      english.get(s["id"], s["name"])))


def families_for(st) -> list[dict]:
    """The signal families for the editors' lists, following this account's plan and display setting."""
    import signal_families

    return signal_families.build(catalogue(), st.session_state.get("plan_effective") or "pro",
                                 st.session_state.get("plan_display_effective") or "hide")


# Signals whose score field isn't called standard_score (13 Dec 2026: the one MACD carries two; the line is the
# usual score, the histogram is chosen as a member field)
SCORE_FIELD = {"macd.level@1": "line_score"}


def _score_transform(signal_key: str) -> dict | None:
    # 13 Dec 2026 (group 4): one score per signal. Company insights and the commodity drivers answer a score from
    # -100 to +100 (0 to 100 for one-sided ones); a Group reads it as score / 100.
    if signal_key.startswith(("insights.", "drivers.")) and fields.field(signal_key, "score"):
        return {"kind": "clip", "version": 1, "field": "score", "low": -100, "high": 100}
    if SCORE_FIELD.get(signal_key):
        return {"kind": "clip", "version": 1, "field": SCORE_FIELD[signal_key], "low": -1, "high": 1}
    if fields.field(signal_key, "standard_score"):
        return {"kind": "clip", "version": 1, "field": "standard_score", "low": -1, "high": 1}
    table = fields.FIELDS.get(signal_key) or {}
    for path in [""] + [p for p in table if p and "*" not in p]:
        desc = table.get(path)
        if desc and desc["type"] == fields.LABEL and set(desc.get("labels") or []) == set(DIRECTION_MAP):
            transform = {"kind": "map", "version": 1, "map": dict(DIRECTION_MAP)}
            if path:
                transform = {"kind": "map", "version": 1, "field": path, "map": dict(DIRECTION_MAP)}
            return transform
    return None


def new_member_key(model: dict, signal_id: str, timeframe: str) -> str:
    base = re.sub(r"[^a-z0-9_]", "_", signal_id.split(".")[0] + "_" + signal_id.split(".")[-1])[:30]
    base = f"{base}_{timeframe.lower()}"
    taken = {m["key"] for m in model.get("members") or []}
    key, n = base, 2
    while key in taken:
        key, n = f"{base}_{n}", n + 1
    return key


def empty_model() -> dict:
    return {"name": "My Group", "question": "", "members": [], "rules": [], "conditions": [],
            "otherwise": {"id": "neutral", "label": "Neutral"}}


# ----------------------------------------------------------------------------------------------- model -> document

def _signal_key(member: dict) -> str:
    return f"{member['id']}@{member['version']}"


def _number(text):
    try:
        return float(str(text).strip().replace("−", "-").replace("+", ""))
    except (TypeError, ValueError):
        return None


def _candles(value) -> bool:
    """A whole number of candles, 1 or more."""
    n = _number(value)
    return n is not None and n >= 1 and float(n).is_integer()


def recency_limit(member: dict | None) -> int | None:
    """The most candles "in the last N candles" can ask for: the signal's lookback (13 Dec 2026)."""
    if not member:
        return None
    try:
        spec = sl.REGISTRY.get(member["id"], member["version"]).params.get("lookback")
    except KeyError:
        return None
    return None if spec is None else int((member.get("params") or {}).get("lookback") or spec.default)


def recency_problem(member: dict | None, value) -> str | None:
    """Plain words when "in the last N candles" asks further back than the signal searches (its lookback)."""
    if not member or not _candles(value):
        return None
    try:
        spec = sl.REGISTRY.get(member["id"], member["version"]).params.get("lookback")
    except KeyError:
        return None
    if spec is None:
        return None
    limit = int((member.get("params") or {}).get("lookback") or spec.default)
    if int(_number(value)) > limit:
        return (f"{display_name(member)} looks back {limit} candles, so it can't answer “in the last "
                f"{int(_number(value))}”. Use {limit} or fewer, or raise its lookback setting.")
    return None


def _predicate(clause: dict) -> dict:
    op, value = clause.get("op"), clause.get("value")
    if clause.get("operand") == "score":
        try:
            return {"score": {op: score_from_display(value)}}
        except ValueError:
            number = _number(value)                      # out of scale: let the validator's range check refuse it
            return {"score": {op: number / 100 if number is not None else value}}
    key, _, field = str(clause.get("operand") or "").partition(":")
    if field == "events":                        # "a CHoCH up in the last N candles"
        number = _number(value)
        return {"member": key, "events": {**_event_filter(clause.get("event")),
                                          "within_candles": int(number) if number is not None else value}}
    pred = {"member": key}
    if field:
        pred["field"] = field
    if op in ("within", "not_within"):              # candles ago: 0 = on the last closed candle
        number = _number(value)
        n = int(number) if number is not None else value
        if op == "within":
            pred["lte"] = n - 1 if isinstance(n, int) else n
        else:
            pred["gte"] = n
    elif op in ("gte", "lte"):
        number = _number(value)
        pred[op] = number if number is not None else value
    elif op in ("yes", "no"):
        pred["eq"] = op == "yes"
    elif op == "is":
        pred["eq"] = value
    elif op == "is_not":
        return {"not": {**pred, "eq": value}}
    elif op == "exists":
        pred["exists"] = True
    else:
        pred["eq"] = value
    return pred


def _event_filter(choice) -> dict:
    for choices in EVENT_CHOICES.values():
        for cid, _words, filt in choices:
            if cid == choice:
                return dict(filt)
    return {}


def _event_choice(filt: dict, signal_id: str | None) -> str | None:
    """The choice id for an engine event filter (without its window), or None when the editor has no such choice."""
    bare = {k: v for k, v in filt.items() if k != "within_candles"}
    for sid, choices in EVENT_CHOICES.items():
        if signal_id and sid != signal_id:
            continue
        for cid, _words, f in choices:
            if f == bare:
                return cid
    return None


def joiner_count(joiner) -> int | None:
    """N for an "at least N of" joiner ("count:2"), else None."""
    if isinstance(joiner, str) and joiner.startswith("count:"):
        n = _number(joiner[6:])
        return int(n) if n is not None and n >= 1 else None
    return None


def _when(rule: dict) -> dict:
    preds = [_predicate(c) for c in rule.get("clauses") or []]
    n = joiner_count(rule.get("joiner"))
    if n is not None:                            # "at least N of these lines" (18 Dec 2026)
        return {"count_at_least": n, "of": preds}
    if len(preds) == 1:
        return preds[0]
    return {rule.get("joiner") or "all": preds}


def to_document(model: dict) -> dict:
    members = []
    score_keys = []
    for m in model.get("members") or []:
        member = {"key": m["key"], "label": m.get("label") or display_name(m),
                  "ref": {"id": m["id"], "version": m["version"], "timeframe": m["timeframe"],
                          "params": dict(m.get("params") or {})},
                  "role": m["role"], "category": _category_of(m["id"])}
        if m["role"] == "score":
            transform = m.get("transform") or _score_transform(_signal_key(m))   # a saved transform stays as saved
            member.update({"weight": 1, "when_unavailable": "exclude",
                           "transform": transform or {"kind": "clip", "version": 1, "field": "standard_score",
                                                      "low": -1, "high": 1}})
            score_keys.append(m["key"])
        members.append(member)
    doc = {"schema": "angstrom.group/1", "name": (model.get("name") or "").strip() or "Untitled Group",
           "question": (model.get("question") or "").strip() or "What do these readings say together?",
           "lineage_version": LINEAGE, "members": members,
           "conditions": [{"key": c["key"], "label": c["label"], "kind": c["kind"], "rule": _when(c)}
                          for c in model.get("conditions") or [] if c.get("clauses")]
                         + [{"key": c["key"], "label": c["label"], "kind": c["kind"], "rule": c["rule"]}
                            for c in model.get("kept") or []],
           "notes": "Built in the Canvas editor."}
    doc["score"] = {"method": "weighted_mean", "range": [-1, 1],
                    "meaning": "The average of the score members' standard scores (−1 to +1), shown as −100 to +100. "
                               "Not a forecast.",
                    "min_coverage": {"num": 1, "den": max(1, len(score_keys))}} if score_keys else None
    rules = [r for r in model.get("rules") or [] if r.get("clauses")]
    if rules:
        doc["outcomes"] = {"version": 1, "rules": [{"id": r["id"], "label": r["label"], "when": _when(r)} for r in rules],
                           "otherwise": dict(model.get("otherwise") or {"id": "neutral", "label": "Neutral"})}
    doc.update(_settings_out(model.get("settings") or {}, doc))
    return doc


def _settings_out(settings: dict, doc: dict) -> dict:
    """Chart and direction settings carried through the editor (docs/design/settings_model.md): kept as saved; label
    mirrors pruned to the labels the Group still has (a new label has no opposite until one is declared)."""
    out = {}
    if settings.get("charts"):
        out["charts"] = copy.deepcopy(settings["charts"])
    if settings.get("follows_direction"):
        out["follows_direction"] = True
    if settings.get("mirrors") is not None and doc.get("outcomes"):
        spec = doc["outcomes"]
        ids = {r["id"] for r in spec["rules"]} | {spec["otherwise"]["id"]}
        mirrors = {a: (b if b in ids else None) for a, b in settings["mirrors"].items() if a in ids}
        out["mirrors"] = {a: b for a, b in mirrors.items() if b is None or mirrors.get(b) == a}
    return out


def _name_of(signal_id: str) -> str:
    try:
        return sl.REGISTRY.get(signal_id).name
    except KeyError:
        return signal_id


# Short names for signals whose settings are the point (an EMA 20 is not an EMA 50), used in lines and descriptions.
SHORT = {
    "ma.line": lambda p: f"{p['kind']} {p['length']}",
    "ma.pair": lambda p: f"{p['kind']} {p['fast']} vs {p['slow']}",
    "osc.wavetrend": lambda p: f"WaveTrend {p['channel']}/{p['average']}",
    "flow.money": lambda p: f"Candle pressure {p['period']}",
    "stochastic.level": lambda p: f"Stochastic {p['length']}" + (" OHLC4" if p.get("price") == "ohlc4" else ""),
    "osc.stoch_rsi": lambda p: "Stoch RSI",
    "volume.mfi": lambda p: f"Money Flow Index {p['length']}",
    "breakout.channel": lambda p: f"Breakout {p['length']}",
    "sonar.markers": lambda p: "Sonar markers",
    "osc.dot_pressure": lambda p: "Sonar dot build-up (experimental)",
    "shape.classic": lambda p: "Chart shapes",
    "level.fvg": lambda p: "Fair value gaps",
    "level.avwap": lambda p: f"Anchored VWAP ({p['anchor'].replace('_', ' ')})",
    "levels.session": lambda p: f"Session levels ({p['opening_minutes']}-minute opening range)",
    "rsi.level": lambda p: f"RSI ({p.get('length', 14)})",
    "volume.relative": lambda p: {"recent": "Relative volume", "time_of_day": "Relative volume (same time of day)",
                                  "cumulative": "Relative volume (so far today)"}[p.get("compare", "recent")],
    "level.volume_profile": lambda p: f"Volume profile ({p['lookback']} candles)",
    "ta.divergence": lambda p: "Divergence (" + {"rsi": "RSI", "macd_histogram": "MACD histogram",
                                                  "macd_line": "MACD line", "wavetrend": "WaveTrend"}[p["oscillator"]] + ")",
    "price.change": lambda p: f"Price change ({p['candles']} candle{'' if p['candles'] == 1 else 's'})",
    "candle.shape": lambda p: "Candle",
    "options.max_pain": lambda p: "Max pain" + (" (monthly)" if p.get("monthly") else "")
    + (f" ≥{p['min_days']}d" if p.get("min_days") else ""),
    "volatility.atr_trend": lambda p: f"ATR {p['length']} vs its {p['average']}-candle average",
}


def display_name(member: dict) -> str:
    """A member's name with its settings where they matter: "EMA 20", "EMA 20 vs 50"."""
    sid = member.get("id")
    if sid in SHORT:
        try:
            d = sl.REGISTRY.get(sid, member.get("version")) if member.get("version") else sl.REGISTRY.get(sid)
            params = {k: p.default for k, p in d.params.items()} | dict(member.get("params") or {})
            return SHORT[sid](params)
        except (KeyError, TypeError):
            pass
    return _name_of(sid)


def _category_of(signal_id: str) -> str:
    try:
        return sl.REGISTRY.get(signal_id).category
    except KeyError:
        return ""


# ----------------------------------------------------------------------------------------------- document -> model

def from_document(doc: dict) -> tuple[dict | None, str | None]:
    """(model, None) or (None, reason) when the Group uses something the editor cannot show yet."""
    conditions, kept = [], []
    for c in doc.get("conditions") or []:
        parsed = _clauses(c["rule"])
        if parsed is None:
            # More than the editor can build (recent events, "at least 2 of"): kept exactly as it is and shown
            # read-only, so the Group still opens with all its signals (10 Dec 2026: six provided Groups opened empty).
            kept.append({"key": c["key"], "label": c.get("label") or c["key"], "kind": c["kind"], "rule": c["rule"]})
            continue
        joiner, clauses = parsed
        conditions.append({"key": c["key"], "label": c.get("label") or c["key"], "kind": c["kind"], "joiner": joiner,
                           "clauses": clauses})
    members = []
    for m in doc.get("members") or []:
        ref = m["ref"]
        if not fields.described(f"{ref['id']}@{ref['version']}"):
            return None, t("{m_key} ({ref_id}) is not in the editor's signal list yet.", m_key=m['key'], ref_id=ref['id'])
        if m["role"] == "score" and m.get("weight") not in (1, 1.0):
            return None, f"{m['key']} has weight {m.get('weight')}; the editor uses equal weights."
        members.append({"key": m["key"], "id": ref["id"], "version": ref["version"], "timeframe": ref["timeframe"],
                        "role": m["role"], "label": m.get("label"),
                        **({"params": dict(ref["params"])} if ref.get("params") else {}),
                        **({"transform": dict(m["transform"])} if m["role"] == "score" and m.get("transform") else {})})
    model = {"name": doc.get("name") or "", "question": doc.get("question") or "", "members": members, "rules": [],
             "conditions": conditions, "otherwise": {"id": "neutral", "label": "Neutral"}}
    settings = {k: copy.deepcopy(doc[k]) for k in sg.settings.GROUP_KEYS if k in doc}
    if settings:
        model["settings"] = settings
    if kept:
        model["kept"] = kept
    spec = doc.get("outcomes")
    if spec:
        model["otherwise"] = dict(spec["otherwise"])
        for r in spec["rules"]:
            parsed = _clauses(r["when"])
            if parsed is None:
                return None, t('Rule {r_label!r} is more complex than the editor can show yet.', r_label=r['label'])
            joiner, clauses = parsed
            model["rules"].append({"id": r["id"], "label": r["label"], "joiner": joiner, "clauses": clauses})
    return model, None


def _clause(pred: dict) -> dict | None:
    if "not" in pred:
        inner = _clause(pred["not"])
        return {**inner, "op": "is_not"} if inner and inner["op"] == "is" else None
    if "score" in pred:
        (op, v), = pred["score"].items()
        return {"operand": "score", "op": op, "value": score_to_display(v)} if op in ("gte", "lte") else None
    if "member" in pred and "events" in pred:
        f = pred["events"]
        if set(f) - {"direction", "kind_in", "type_in", "within_candles"} or "within_candles" not in f:
            return None
        choice = _event_choice(f, None)
        if choice is None:
            return None
        return {"operand": f"{pred['member']}:events", "op": "within", "value": f"{f['within_candles']:g}",
                "event": choice}
    if "member" not in pred:
        return None
    operand = pred["member"] + (f":{pred['field']}" if pred.get("field") else ":")
    if str(pred.get("field") or "").endswith("_ago"):          # candles ago: read back as in / not in the last N
        if "lte" in pred and isinstance(pred["lte"], (int, float)):
            return {"operand": operand, "op": "within", "value": f"{pred['lte'] + 1:g}"}
        if "gte" in pred and isinstance(pred["gte"], (int, float)):
            return {"operand": operand, "op": "not_within", "value": f"{pred['gte']:g}"}
    for op in ("gte", "lte"):
        if op in pred:
            return {"operand": operand, "op": op, "value": f"{pred[op]:g}"}
    if pred.get("exists") is True:
        return {"operand": operand, "op": "exists", "value": ""}
    if "eq" in pred:
        if isinstance(pred["eq"], bool):
            return {"operand": operand, "op": "yes" if pred["eq"] else "no", "value": ""}
        return {"operand": operand, "op": "is", "value": pred["eq"]}
    return None


def _clauses(when: dict):
    if "count_at_least" in when:
        parts = [_clause(p) for p in when.get("of") or []]
        return None if None in parts else (f"count:{int(when['count_at_least'])}", parts)
    for joiner in ("all", "any"):
        if joiner in when:
            parts = [_clause(p) for p in when[joiner]]
            return None if None in parts else (joiner, parts)
    single = _clause(when)
    return None if single is None else ("all", [single])


# ----------------------------------------------------------------------------------------------- checks

def checks(model: dict) -> dict:
    """{"blocks": [...], "warnings": [...]} in plain words. Blocks stop saving; warnings do not."""
    blocks, warns = [], []
    members = model.get("members") or []
    if not members:
        blocks.append(t("Add at least one signal."))
    score = [m for m in members if m["role"] == "score"]
    for m in score:
        if not m.get("transform") and _score_transform(_signal_key(m)) is None:
            blocks.append(f"{_name_of(m['id'])} has no standard score, so it cannot be a Score member. "
                          "Use it as a Condition.")
    if members and not score and not model.get("rules") and not model.get("kept") and not model.get("conditions"):
        blocks.append(t("Add a Score member, or a rule, so the Group says something."))
    rule_ids = [r["id"] for r in model.get("rules") or []]
    if len(set(rule_ids)) != len(rule_ids):
        blocks.append(t("Two rules use the same label; each label must be different."))
    kinds = {o["key"]: o["type"] for o in operands(model)}
    by_key = {m["key"]: m for m in members}
    keys = [c["key"] for c in model.get("conditions") or []]
    if len(set(keys)) != len(keys):
        blocks.append(t("Two confirmations or vetoes have the same name; each must be different."))
    for c in model.get("conditions") or []:
        if not c.get("clauses"):
            blocks.append(t('The {c_kind} {c_label!r} has no condition yet.', c_kind=c['kind'], c_label=c['label']))
        for cl in c.get("clauses") or []:
            if cl.get("operand") not in kinds:
                blocks.append(t('The {c_kind} {c_label!r} uses a reading that is no longer in the Group.', c_kind=c['kind'], c_label=c['label']))
            elif kinds[cl["operand"]] == fields.NUMBER and cl.get("op") in ("gte", "lte") and _number(cl.get("value")) is None:
                blocks.append(t('The {c_kind} {c_label!r}: {cl_get_value!r} is not a number.', c_kind=c['kind'], c_label=c['label'], cl_get_value=cl.get('value')))
            elif cl.get("op") in ("within", "not_within") and not _candles(cl.get("value")):
                blocks.append(t('The {c_kind} {c_label!r}: say how many candles, 1 or more.', c_kind=c['kind'], c_label=c['label']))
            elif cl.get("op") in ("within", "not_within") and recency_problem(by_key.get(cl["operand"].partition(":")[0]), cl.get("value")):
                blocks.append(recency_problem(by_key.get(cl["operand"].partition(":")[0]), cl.get("value")))
    for i, r in enumerate(model.get("rules") or []):
        if not r.get("clauses"):
            blocks.append(t('Rule {i_1} ({r_label}) has no condition yet.', i_1=i + 1, r_label=r['label']))
        for c in r.get("clauses") or []:
            if c.get("operand") not in kinds:
                blocks.append(t('Rule {i_1} ({r_label}) uses a reading that is no longer in the Group.', i_1=i + 1, r_label=r['label']))
            elif kinds[c["operand"]] == fields.NUMBER and c.get("op") in ("gte", "lte") and _number(c.get("value")) is None:
                blocks.append(t('Rule {i_1} ({r_label}): {c_get_value!r} is not a number.', i_1=i + 1, r_label=r['label'], c_get_value=c.get('value')))
            elif c.get("op") in ("within", "not_within") and not _candles(c.get("value")):
                blocks.append(t('Rule {i_1} ({r_label}): say how many candles, 1 or more.', i_1=i + 1, r_label=r['label']))
            elif c.get("op") in ("within", "not_within") and recency_problem(by_key.get(c["operand"].partition(":")[0]), c.get("value")):
                blocks.append(recency_problem(by_key.get(c["operand"].partition(":")[0]), c.get("value")))

    doc = to_document(model)
    if not blocks:
        names = {m["key"]: f"{display_name(m)} ({m['timeframe']})" for m in members}
        for e in sg.validate_stored_group(doc):
            blocks.append(_plain(e, names))

    used: dict = {}
    for i, r in enumerate(model.get("rules") or []):
        for c in r.get("clauses") or []:
            key = str(c.get("operand") or "").partition(":")[0]
            if key != "score":
                used.setdefault(key, set()).add(i + 1)
    in_checks: set = set()
    for c in model.get("conditions") or []:
        for cl in c.get("clauses") or []:
            key = str(cl.get("operand") or "").partition(":")[0]
            if key != "score":
                in_checks.add(key)
    if any(c["kind"] == "veto" for c in model.get("conditions") or []) and model.get("rules"):
        warns.append(t("When a veto fires, every label becomes Vetoed; when a veto cannot be checked, labels are marked "
                     "qualified and a Set treats them as uncertain."))
    by_cat: dict = {}
    for m in score:
        by_cat.setdefault(_category_of(m["id"]), []).append(_name_of(m["id"]))
    for cat, names in by_cat.items():
        names = sorted(set(names))
        if len(names) > 1:
            listed = ", ".join(names[:-1]) + " and " + names[-1]
            verb = "both measure" if len(names) == 2 else "all measure"
            warns.append(f"{listed} {verb} {CATEGORY.get(cat, cat).lower()}. The score may count the same move "
                         f"{'twice' if len(names) == 2 else 'several times'}.")
    if len(score) >= 3 and all("candles" in sl.REGISTRY.get(m["id"]).requires for m in score):
        warns.append(t("Every score member comes from price and volume alone, so they will often agree."))
    tfs = sorted({m["timeframe"] for m in members if "candles" in sl.REGISTRY.get(m["id"]).requires})
    if len(tfs) > 1:
        warns.append(t('Members use different timeframes ({join_tfs}). Each uses its own last closed candle, so they update at different times.', join_tfs=', '.join(tfs)))
    for m in members:
        name = display_name(m)
        if m["role"] == "condition" and m["key"] not in used and m["key"] not in in_checks:
            warns.append(f"{name} is a Condition member, but no rule uses it, so it changes nothing.")
        if m["role"] == "score" and m["key"] in used:
            warns.append(f"{name} already counts in the score and is tested again in rule "
                         f"{', '.join(map(str, sorted(used[m['key']])))}. That leans harder on the same evidence; it is "
                         "not independent confirmation.")
        if m["role"] == "context" and (m["key"] in used or m["key"] in in_checks):
            blocks.append(f"{name} is marked Context, so rules cannot use it. Make it a Condition.")
        if "sentiment" in sl.REGISTRY.get(m["id"]).requires:
            warns.append(f"{name}: sentiment history starts in November 2026, so earlier dates will show it as missing.")
        if "options" in sl.REGISTRY.get(m["id"]).requires:
            warns.append(f"{name}: options snapshots start in November 2026, so earlier dates show it as missing. Crypto "
                         "covers Bitcoin and Ethereum only; other coins answer Unknown.")
    rules = model.get("rules") or []
    for i, r in enumerate(rules):
        if r.get("joiner") == "any" and len(r.get("clauses") or []) > 1 and len(rules) > 1:
            warns.append(t('Rule {i_1} uses OR, so it can be true at the same time as another rule. The higher rule wins; reorder with the arrows if that is wrong.', i_1=i + 1))
    return {"blocks": list(dict.fromkeys(blocks)), "warnings": list(dict.fromkeys(warns))}


def _plain(error: str, names: dict | None = None) -> str:
    """Validator messages start with a path and use member keys; the editor shows the sentence with names."""
    text = re.sub(r"^outcomes\.rules\[(\d+)\]\.when[^:]*:\s*", lambda m: f"Rule {int(m.group(1)) + 1}: ", error)
    text = re.sub(r"^outcomes\.(rules\[(\d+)\]|otherwise)[^:]*:\s*", "Labels: ", text)
    text = text.replace("outside the Group score range -1 to 1 (stored scale; +30 on screen is 0.30)",
                        "outside the Group score scale, −100 to +100")
    for key, name in sorted((names or {}).items(), key=lambda kv: -len(kv[0])):
        text = re.sub(rf"\b{re.escape(key)}\.standard_score\b", f"{name} standard score", text)
        text = re.sub(rf"\b{re.escape(key)}\.(\w+)", lambda m, n=name: f"{n} {m.group(1).replace('_', ' ')}", text)
        text = re.sub(rf"\b{re.escape(key)}\b", name, text)
    return text[:1].upper() + text[1:]


# ----------------------------------------------------------------------------------------------- description

def _member_words(m: dict) -> str:
    """A member as a rule line names it: its own label when it has one ("Major releases"), else the signal's name
    with its settings and timeframe ("Breakout 55 (1D)")."""
    own = str(m.get("label") or "").strip()
    return own or display_name(m) + (f" ({m['timeframe']})" if m.get("timeframe") else "")


def _clause_text(c: dict, members: dict) -> str:
    if str(c.get("operand") or "").endswith(":events"):
        key = c["operand"].split(":")[0]
        m = members.get(key)
        name = _member_words(m) if m else key
        words = dict((cid, w) for choices in EVENT_CHOICES.values() for cid, w, _f in choices).get(c.get("event"),
                                                                                                    c.get("event"))
        n = c.get("value")
        return f"{name}: {words} in the last {n} candle{'' if str(n) == '1' else 's'}"
    if c.get("operand") == "score":
        return f"the Group score {OPS.get(c['op'], c['op'])} {c.get('value')}"
    key, _, field = str(c.get("operand") or "").partition(":")
    m = members.get(key)
    name = _member_words(m) if m else key
    if field:
        name += f" · {plain_names.field_name(m['id'], field) if m else field}"
    if c["op"] in ("yes", "no", "exists"):
        return f"{name} {OPS[c['op']]}"
    if c["op"] in ("within", "not_within"):
        n = c.get("value")
        return f"{name} {OPS[c['op']]} {n} candle{'' if str(n) == '1' else 's'}"
    value = c.get("value")
    if c["op"] in ("is", "is_not") and m:
        value = plain_names.label_word(m["id"], field, value)
    return f"{name} {OPS.get(c['op'], c['op'])} {value}"


def describe(model: dict) -> str:
    members = {m["key"]: m for m in model.get("members") or []}
    score = [m for m in members.values() if m["role"] == "score"]
    name = (model.get("name") or "").strip() or "This Group"
    parts = []
    if score:
        listed = ", ".join(f"{display_name(m)} ({m['timeframe']})" for m in score)
        parts.append(f"{name} averages {len(score)} reading{'s' if len(score) > 1 else ''} ({listed}) into a score "
                     "from −100 to +100.")
    else:
        parts.append(f"{name} has no score.")
    rules = [r for r in model.get("rules") or [] if r.get("clauses")]
    for i, r in enumerate(rules):
        n = joiner_count(r.get("joiner"))
        if n is not None:
            parts.append(f"Rule {i + 1}: {r['label']} when at least {n} of these hold: "
                         + "; ".join(_clause_text(c, members) for c in r["clauses"]) + ".")
            continue
        joint = " and " if r.get("joiner") != "any" else " or "
        parts.append(f"Rule {i + 1}: {r['label']} when " + joint.join(_clause_text(c, members) for c in r["clauses"]) + ".")
    if rules:
        parts.append(t('If a rule cannot be checked, the label is Unknown. If none match, {model_get_otherwise_or_g}.', model_get_otherwise_or_g=(model.get('otherwise') or {}).get('label', 'Neutral')))
    for c in model.get("conditions") or []:
        if c.get("clauses"):
            joint = " and " if c.get("joiner") != "any" else " or "
            what = "Veto" if c["kind"] == "veto" else "Confirmation"
            parts.append(f"{what} “{c['label']}”: " + joint.join(_clause_text(x, members) for x in c["clauses"]) + ".")
    for c in model.get("kept") or []:
        what = "Veto" if c["kind"] == "veto" else "Confirmation"
        parts.append(f"{what} “{c['label']}” (kept as provided).")
    if score:
        parts.append(t('A score is given when at least 1 of its {len_score} readings is available.', len_score=len(score)))
    return " ".join(parts)


def operands(model: dict) -> list[dict]:
    """What a rule can test, with its type and scale, for the screen."""
    cat = {(s["id"], s["version"]): s for s in catalogue()}
    out = [{"key": "score", "label": "Group score", "type": fields.NUMBER, "scale": "−100 to +100", "labels": []}]
    usable = [m for m in model.get("members") or [] if m["role"] != "context"]
    for m in usable:
        s = cat.get((m["id"], m["version"]))
        if not s:
            continue
        # A member as rules name it: its own label ("55-day"), or the signal with its settings and timeframe.
        # When two members share a signal (the four WaveTrend timeframes, two channels), a phone shows only the
        # chosen reading, so the reading carries the member too (18 Dec 2026, UI review).
        signal = _member_words(m)
        twins = [q for q in usable if q["id"] == m["id"]]
        # which one, said shortly and first (a cut-off name on a phone keeps it): "1D · Recent events", "52-week · …"
        tag = (m["timeframe"] if len({q["timeframe"] for q in twins}) == len(twins)
               else str(m.get("label") or "").strip() or display_name(m))
        for o in s["operands"]:
            reading = f"{tag} · {o['label']}" if len(twins) > 1 else o["label"]
            out.append({"key": f"{m['key']}:{o['field']}", "label": f"{o['label']} · {signal}",
                        "reading": reading, "signal": signal,   # the picker shows the reading, under its signal
                        "type": o["type"], "scale": o["scale"], "labels": o["labels"], "words": o.get("words") or {}})
    return out


def member_tag(member: dict) -> str:
    """What a member is read from, generated from its timeframe and source."""
    requires = sl.REGISTRY.get(member["id"]).requires
    if "sentiment" in requires:
        return t("Latest score at the time")
    if "options" in requires:
        return t("Latest options snapshot at the time")
    return t("{tf} · last closed candle", tf=member["timeframe"]) + (t(" · custom settings") if member.get("params") else "")


def state_for_screen(model: dict) -> dict:
    """Everything the component draws: the model, what rules can test, checks and description."""
    found = checks(model)
    return {"model": copy.deepcopy(model), "operands": operands(model), "checks": found,
            "member_tags": {m["key"]: member_tag(m) for m in model.get("members") or []},
            "description": describe(model), "can_save": not found["blocks"],
            "returns": {"score": any(m["role"] == "score" for m in model.get("members") or []),
                        "labels": [r["label"] for r in model.get("rules") or []]
                        + [(model.get("otherwise") or {}).get("label", "Neutral")]}}


# ----------------------------------------------------------------------------------------------- input from the screen

MAX_MEMBERS, MAX_RULES, MAX_CLAUSES = 30, 10, 10
_ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")



def _choice_types(defn, params: dict) -> dict:
    """The editor sends choices as text ("60"); give each the type of the matching choice (60, or "52w")."""
    out = dict(params)
    for k, v in params.items():
        spec = defn.params.get(k) if defn is not None else None
        if spec is not None and spec.kind == "choice" and v not in spec.choices:
            match = [c for c in spec.choices if str(c) == str(v)]
            if match:
                out[k] = match[0]
    return out

def _clean_clause(c: dict) -> dict:
    """One line from the browser: its reading, test and value, and (recent events, 18 Dec 2026) which event."""
    out = {"operand": str(c.get("operand") or "score")[:80], "op": c["op"],
           "value": str(c.get("value") if c.get("value") is not None else "")[:40]}
    if c.get("event") and _event_filter(c.get("event")):           # only an event the editor offers
        out["event"] = str(c["event"])
    return out


def _clean_joiner(joiner, lines: int) -> str:
    """"all", "any", or "count:N" (at least N of these lines) with 2 <= N <= the number of lines and MAX_COUNT."""
    n = joiner_count(joiner)
    if n is not None:              # same meaning when lines were removed: N of N is all of them, 1 of N is any
        n = min(n, MAX_COUNT)
        return "all" if n >= lines else "any" if n <= 1 else f"count:{n}"
    return "any" if joiner == "any" else "all"


CHART_CHOICES = ("1W", "1D", "12h", "4h", "1h", "30m", "15m")


def _clean_settings(raw) -> dict:
    """Only well-formed chart and direction settings survive the browser."""
    if not isinstance(raw, dict):
        return {}
    out = {}
    ch = raw.get("charts")
    if isinstance(ch, dict):
        allowed = [c for c in (ch.get("allowed") or []) if c in CHART_CHOICES][:7]
        if ch.get("default") in allowed:
            out["charts"] = {"default": ch["default"], "allowed": allowed}
    if raw.get("follows_direction") is True:
        out["follows_direction"] = True
    m = raw.get("mirrors")
    if isinstance(m, dict):
        ok = lambda x: isinstance(x, str) and re.match(r"^[a-z0-9_]{1,40}$", x)
        out["mirrors"] = {a: b for a, b in list(m.items())[:40] if ok(a) and (b is None or ok(b))}
    return out


def clean_model(raw) -> dict:
    """The model sent by the browser, reduced to known keys, known signals, known roles and timeframes, and limits.
    Anything else is dropped, so the screen can never hand Python something the editor does not offer."""
    raw = raw if isinstance(raw, dict) else {}
    by_id = {s["id"]: s for s in catalogue()}
    model = {"name": str(raw.get("name") or "")[:80], "question": str(raw.get("question") or "")[:200],
             "members": [], "rules": [], "otherwise": {"id": "neutral", "label": "Neutral"}}
    settings = _clean_settings(raw.get("settings"))
    if settings:
        model["settings"] = settings
    seen = set()
    for m in (raw.get("members") or [])[:MAX_MEMBERS]:
        if not isinstance(m, dict) or m.get("id") not in by_id:
            continue
        s = by_id[m["id"]]
        tf = m.get("timeframe") if m.get("timeframe") in s["timeframes"] else ("1D" if "1D" in s["timeframes"]
                                                                              else s["timeframes"][0])
        key = str(m.get("key") or "")
        if not re.match(r"^[a-z0-9_]{1,40}$", key) or key in seen:
            key = new_member_key(model, m["id"], tf)
        seen.add(key)
        role = m.get("role") if m.get("role") in ROLES else ("score" if s["can_score"] else "condition")
        member = {"key": key, "id": s["id"], "version": s["version"], "timeframe": tf, "role": role}
        params = m.get("params")
        if isinstance(params, dict):
            params = {k: v for k, v in params.items() if k not in STUDY_ONLY}
        if isinstance(params, dict) and params:
            params = _choice_types(sl.REGISTRY.get(s["id"], s["version"]), params)
            try:   # settings saved with the Group are kept as they are, if the signal accepts them
                sl.SignalRef.make(sl.REGISTRY.get(s["id"], s["version"]), tf, **params)
                member["params"] = dict(params)
            except (ValueError, TypeError, KeyError):
                pass
        if m.get("label"):
            member["label"] = str(m["label"])[:80]
        transform = m.get("transform")
        if role == "score" and isinstance(transform, dict) and not sg.transforms.config_errors(transform):
            member["transform"] = transform
        model["members"].append(member)
    for r in (raw.get("rules") or [])[:MAX_RULES]:
        if not isinstance(r, dict):
            continue
        label = str(r.get("label") or "").strip()[:24] or "Label"
        rid = str(r.get("id") or "")
        if not _ID.match(rid):
            rid = (re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or "label")[:24]
            rid = rid if rid[0].isalpha() else f"l_{rid}"[:24]
        clauses = [_clean_clause(c) for c in (r.get("clauses") or [])[:MAX_CLAUSES]
                   if isinstance(c, dict) and c.get("op") in OPS]
        model["rules"].append({"id": rid, "label": label, "joiner": _clean_joiner(r.get("joiner"), len(clauses)),
                               "clauses": clauses})
    model["conditions"] = []
    ckeys: set = set()
    for c in (raw.get("conditions") or [])[:MAX_RULES]:
        if not isinstance(c, dict):
            continue
        label = str(c.get("label") or "").strip()[:200] or "Check"
        key = str(c.get("key") or "")
        if not re.match(r"^[a-z0-9_]{1,40}$", key) or key in ckeys:
            key = (re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or "check")[:36]
            base, n = key, 2
            while key in ckeys:
                key, n = f"{base}_{n}", n + 1
        ckeys.add(key)
        clauses = [_clean_clause(x) for x in (c.get("clauses") or [])[:MAX_CLAUSES]
                   if isinstance(x, dict) and x.get("op") in OPS]
        model["conditions"].append({"key": key, "label": label, "kind": "veto" if c.get("kind") == "veto" else "confirmation",
                                    "joiner": _clean_joiner(c.get("joiner"), len(clauses)), "clauses": clauses})
    # Checks kept as they were (more than the editor builds): passed back unchanged, only if still well formed and
    # small; save runs the full Group validation on them like everything else.
    kept = []
    for c in (raw.get("kept") or [])[:MAX_RULES]:
        if not isinstance(c, dict) or not isinstance(c.get("rule"), dict) or len(json.dumps(c["rule"])) > 6000:
            continue
        key = str(c.get("key") or "")
        if not re.match(r"^[a-z0-9_]{1,40}$", key) or key in ckeys:
            continue
        ckeys.add(key)
        kept.append({"key": key, "label": str(c.get("label") or key)[:200],
                     "kind": "veto" if c.get("kind") == "veto" else "confirmation", "rule": c["rule"]})
    if kept:
        model["kept"] = kept
    other = raw.get("otherwise") if isinstance(raw.get("otherwise"), dict) else {}
    olabel = str(other.get("label") or "Neutral").strip()[:24] or "Neutral"
    oid = str(other.get("id") or "")
    if not _ID.match(oid):
        oid = (re.sub(r"[^a-z0-9]+", "_", olabel.lower()).strip("_") or "neutral")[:24]
        oid = oid if oid[0].isalpha() else f"l_{oid}"[:24]
    model["otherwise"] = {"id": oid, "label": olabel}
    return model
