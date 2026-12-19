"""
Direction and chart as settings (docs/design/settings_model.md, approved 18 Dec 2026).

A stored Group or Set is written once. `settle_group` / `settle_set` turn it, for one chart and one direction, into
the plain document the engine already evaluates. They only rewrite documents: no market data is read, so settling
can't look ahead. Settled output carries none of the settings keys, and the engine refuses a document that still does.

Group keys:  charts {default, allowed, follow?, within?}, mirrors {outcome id: outcome id | None},
             follows_direction (true: the labels are written for long; short swaps bullish/bearish inside them)
Set keys:    charts {default, allowed}, direction {mode: mirror | explicit | none, short?}; Group entries and standalone
             items may carry "chart": "set" to follow the Set's chart.
"""

from __future__ import annotations

import copy

GROUP_KEYS = ("charts", "mirrors", "follows_direction")
SET_KEYS = ("charts", "direction")
DIRECTIONS = ("long", "short")

# label values that swap with the direction (member lines and event filters)
SWAPS = {"up": "down", "above": "below", "bullish": "bearish", "fast_above": "fast_below", "inflow": "outflow",
         "regular_bullish": "regular_bearish", "hidden_bullish": "hidden_bearish", "overbought": "oversold",
         "higher_highs": "lower_lows", "buying": "selling", "positive": "negative"}
SWAPS.update({v: k for k, v in list(SWAPS.items())})
NUM_OPS = ("gte", "lte", "gt", "lt")
FLIP = {"gte": "lte", "lte": "gte", "gt": "lt", "lt": "gt"}


# A Group entry with "subject": {"benchmark": true} reads the market's own benchmark (M1, 19 Dec 2026): the same
# benchmarks relative strength uses. Other markets have none, so the choice is greyed with this reason.
BENCHMARKS = {"equity": {"kind": "equity", "id": "SPY"}, "crypto": {"kind": "crypto", "id": "bitcoin"}}
SETTLE_VERSION = 1          # raise when the settle step changes what it writes: keys made from settled Sets start afresh
NO_BENCHMARK = "No market benchmark here: use the asset's own Long-term trend."


class SettleError(ValueError):
    """A setting that can't be used here; str() is the plain reason shown when the choice is greyed. Built from a
    fixed template and its values, so screens can translate it: words() (code review, 19 Dec 2026)."""

    def __init__(self, template: str, **values):
        self.template, self.values = template, values
        super().__init__(template.format(**values) if values else template)

    def words(self) -> str:
        """The reason in the reader's language (the template translated, then filled)."""
        try:
            import i18n
            return i18n.t(self.template, **self.values)
        except Exception:
            return str(self)


# ----------------------------------------------------------------------------------------------- what is offered

def charts_of(doc: dict) -> tuple[str | None, list[str]]:
    """(default chart, allowed charts); (None, []) for a fixed document."""
    ch = doc.get("charts") or {}
    if not ch:
        return None, []
    return ch["default"], list(ch.get("allowed") or [ch["default"]])


def has_settings(doc: dict, kind: str) -> bool:
    """Does the document need settling? A Set does when it has settings of its own, or holds a Group that has them
    (a member's new Set made from provided Groups: code review, 19 Dec 2026), or a part that follows its chart or reads
    the market's benchmark."""
    if kind == "group":
        return any(k in doc for k in GROUP_KEYS)
    if any(k in doc for k in SET_KEYS):
        return True
    for g in doc.get("groups") or []:
        if g.get("chart") == "set" or (g.get("subject") or {}).get("benchmark") or \
                any(k in (g.get("snapshot") or {}) for k in GROUP_KEYS):
            return True
    return any(i.get("chart") == "set" for i in doc.get("standalone") or [])


def direction_mode(doc: dict) -> str:
    """'mirror' | 'explicit' | 'none' | 'fixed' (an old Set with one rule and no direction setting)."""
    return (doc.get("direction") or {}).get("mode", "fixed")


def _has_sequence(rule) -> bool:
    if isinstance(rule, dict):
        if "sequence" in rule:
            return True
        return any(_has_sequence(v) for v in rule.values())
    if isinstance(rule, list):
        return any(_has_sequence(v) for v in rule)
    return False


# ----------------------------------------------------------------------------------------------- Groups

def _set_within(rule, n: int):
    """Rewrite every event filter's within_candles (the rule filter, never a signal parameter)."""
    if isinstance(rule, dict):
        out = {}
        for k, v in rule.items():
            if k == "events" and isinstance(v, dict) and "within_candles" in v:
                out[k] = {**v, "within_candles": n}
            else:
                out[k] = _set_within(v, n)
        return out
    if isinstance(rule, list):
        return [_set_within(v, n) for v in rule]
    return rule


def settle_group(doc: dict, chart: str | None = None, direction: str | None = None) -> dict:
    """The plain Group for one chart and, for a Group whose reading follows the direction, one direction."""
    default, allowed = charts_of(doc)
    out = {k: copy.deepcopy(v) for k, v in doc.items() if k not in GROUP_KEYS}
    if default is not None:
        chart = chart or default
        if chart not in allowed:
            raise SettleError("{name} isn't offered on the {chart} chart.", name=doc.get("name", "This Group"), chart=chart)
        follow = set((doc["charts"].get("follow")) or [m["key"] for m in out.get("members", [])])
        for m in out.get("members", []):
            if m["key"] in follow:
                m["ref"]["timeframe"] = chart
        within = (doc["charts"].get("within") or {}).get(chart)
        if within is not None and out.get("outcomes"):
            out["outcomes"] = _set_within(out["outcomes"], int(within))
    elif chart is not None and chart != fixed_chart(doc):
        raise SettleError("{name} is read on one chart only.", name=doc.get("name", "This Group"))
    if doc.get("follows_direction"):
        if direction not in DIRECTIONS:
            raise SettleError("{name} needs a direction: it reads each side separately.", name=doc.get("name", "This Group"))
        if direction == "short":
            out["outcomes"] = {**out["outcomes"], "rules": [{**r, "when": swap_when(r["when"])}
                                                            for r in out["outcomes"]["rules"]]}
    return out


def swap_when(rule):
    """A Group label's condition for the other side: event filters and label values swap (bullish ↔ bearish,
    up ↔ down); the label ids stay, so a Set reads the same label for either direction."""
    if isinstance(rule, list):
        return [swap_when(r) for r in rule]
    if not isinstance(rule, dict):
        return rule
    out = {}
    for k, v in rule.items():
        if k == "events" and isinstance(v, dict):
            out[k] = {kk: _swap(vv) for kk, vv in v.items()}
        elif k in ("eq", "in"):
            out[k] = _swap(v)
        else:
            out[k] = swap_when(v)
    return out


def fixed_chart(doc: dict) -> str | None:
    """The one chart a fixed Group's members share, or None when they differ."""
    tfs = {m["ref"].get("timeframe") for m in doc.get("members", [])}
    return tfs.pop() if len(tfs) == 1 else None


def check_mirrors(doc: dict) -> list[str]:
    """Problems with a Group's mirror map: it must be an involution over real outcome ids, and the catch-all is never
    a mirror of a directional label."""
    mirrors = doc.get("mirrors")
    if mirrors is None:
        return []
    specs = [doc["outcomes"]] if doc.get("outcomes") else []
    ids, other = set(), set()
    for s in specs:
        ids |= {r["id"] for r in s["rules"]}
        other.add(s["otherwise"]["id"])
    ids |= other
    errs = []
    if doc.get("follows_direction") and any(b not in (a, None) for a, b in mirrors.items()):
        errs.append("a Group that reads each side separately keeps its labels: its mirrors must be identities")
    for a, b in mirrors.items():
        if a not in ids:
            errs.append(f"mirror of unknown label {a!r}")
        if b is None:
            continue
        if b not in ids:
            errs.append(f"{a!r} mirrors unknown label {b!r}")
        elif mirrors.get(b) != a:
            errs.append(f"{a!r} → {b!r} but {b!r} → {mirrors.get(b)!r}")
        elif (a in other) != (b in other):
            errs.append(f"{a!r} ↔ {b!r}: the catch-all is never a mirror of a directional label")
    return errs


# ----------------------------------------------------------------------------------------------- mirroring a rule

def _swap(v):
    if isinstance(v, list):
        return [_swap(x) for x in v]
    return SWAPS.get(v, v) if isinstance(v, str) else v


def _mirror_choice(spec: dict, mapping: dict, where: str) -> dict:
    def one(x):
        if x not in mapping or mapping[x] is None:
            raise SettleError("{where}: the label {label} has no opposite, so this Set needs its own short rule.", where=where, label=repr(x))
        return mapping[x]
    out = {}
    for k, v in spec.items():
        if k == "eq":
            out[k] = one(v)
        elif k == "in":
            out[k] = [one(x) for x in v]
        else:
            out[k] = v
    return out


def _mirror_num(spec: dict) -> dict:
    out = {}
    for k, v in spec.items():
        if k in NUM_OPS:
            out[FLIP[k]] = -v
        elif k == "between":
            out[k] = [-v[1], -v[0]]
        else:
            out[k] = v
    return out


def _mirror_member(rule: dict, field_mirrors: dict, where: str) -> dict:
    """A member line: through the field's declared mirror (field pair, label swaps, sign flip), else label swaps."""
    out = dict(rule)
    if "events" in rule:
        out["events"] = {k: _swap(v) for k, v in rule["events"].items()}
        return out
    field = rule.get("field")
    decl = field_mirrors.get((rule["member"], field))
    if decl is not None:
        out["field"] = decl.get("field", field)
        if decl.get("flip"):
            nums = {k: v for k, v in rule.items() if k in NUM_OPS or k == "between"}
            for k in nums:
                out.pop(k)
            out.update(_mirror_num(nums))
        for k in ("eq", "in"):
            if k in rule:
                out[k] = _swap(rule[k])
        return out
    if any(k in rule for k in NUM_OPS + ("between",)):
        raise SettleError("{where}: no opposite is declared for {what}, so this Set needs its own short rule.",
                          where=where, what=_what(rule, field, field_mirrors))
    for k in ("eq", "in"):
        if k in rule:
            swapped = _swap(rule[k])
            if swapped == rule[k] and not isinstance(rule[k], bool):
                raise SettleError("{where}: {what} has no opposite, so this Set needs its own short rule.",
                                  where=where, what=f"{_what(rule, field, field_mirrors)} = “{rule[k]}”")
            out[k] = swapped
    if "eq" in rule and isinstance(rule["eq"], bool):
        raise SettleError("{where}: a yes/no on {what} has no automatic opposite.", where=where,
                          what=_what(rule, field, field_mirrors))
    return out


def mirror_rule(rule, group_mirrors: dict, field_mirrors: dict, where: str = "rule"):
    """The short rule written from the long one. Raises SettleError when any part has no opposite."""
    if isinstance(rule, list):
        return [mirror_rule(r, group_mirrors, field_mirrors, where) for r in rule]
    if "sequence" in rule:
        seq = rule["sequence"]
        return {"sequence": {k: (mirror_rule(v, group_mirrors, field_mirrors, f"{where}.{k}")
                                 if k in ("first", "then", "cancel") else v) for k, v in seq.items()}}
    for combo in ("all", "any"):
        if combo in rule:
            return {combo: mirror_rule(rule[combo], group_mirrors, field_mirrors, where)}
    if "not" in rule:
        return {"not": mirror_rule(rule["not"], group_mirrors, field_mirrors, where)}
    for combo in ("count_at_least", "count_distinct_sources_at_least"):
        if combo in rule:
            return {**rule, "of": mirror_rule(rule["of"], group_mirrors, field_mirrors, where)}
    if "group" in rule:
        key = rule["group"]
        if "outcome" in rule:
            mapping = group_mirrors.get(key)
            if mapping is None:
                raise SettleError("{where}: the Group {key} declares no opposite labels, so this Set needs its own "
                                  "short rule.", where=where, key=repr(key))
            return {**rule, "outcome": _mirror_choice(rule["outcome"], mapping, where)}
        if "score" in rule:
            return {**rule, "score": _mirror_num(rule["score"])}
        return dict(rule)                        # condition and status lines read the same both ways
    return _mirror_member(rule, field_mirrors, where)


# ----------------------------------------------------------------------------------------------- Sets

def _field_mirrors(doc: dict) -> dict:
    """(member key, field) -> {field, flip} for the Set's standalone items, from fields.py's mirror_of."""
    from signal_library import fields
    out = {}
    for item in doc.get("standalone", []):
        ref = item["ref"]
        for field, decl in fields.mirrors_for(ref["id"], ref.get("version", 1)).items():
            out[(item["key"], field)] = decl
        out[(item["key"], NAME)] = _signal_name(ref)            # the member's plain name, for a refusal's words
    return out


NAME = "@name"


def _signal_name(ref: dict) -> str:
    try:
        import lattice_editor
        return lattice_editor.display_name(ref)
    except Exception:
        return ref.get("id", "")


def _what(rule: dict, field, field_mirrors: dict) -> str:
    """The signal (and field, when it isn't the signal's main value) a member line reads, in plain words."""
    name = field_mirrors.get((rule["member"], NAME)) or rule["member"]
    return name if field in (None, "", "score", "reading", "value") else f"{name} ({field})"


def settle_set(doc: dict, chart: str | None = None, direction: str | None = None, market: str | None = None) -> dict:
    """The plain Set for one chart and one direction ('long' or 'short'). A filter Set (mode none) and an old fixed
    Set ignore the direction; a fixed Set refuses 'short' (it has no short rule)."""
    default, allowed = charts_of(doc)
    if default is not None:
        chart = chart or default
        if chart not in allowed:
            raise SettleError("{name} isn't offered on the {chart} chart.", name=doc.get("name", "This Set"), chart=chart)
    elif chart is not None and chart != _fixed_set_chart(doc) and not (chart == "1D" and _fixed_set_chart(doc) is None):
        raise SettleError("{name} is read on one chart only.", name=doc.get("name", "This Set"))
    rule = (doc.get("decision") or {}).get("rule")
    short_rule = (doc.get("direction") or {}).get("short") if direction_mode(doc) == "explicit" else None
    if chart not in (None, "1D") and (_has_sequence(rule) or _has_sequence(short_rule)):
        raise SettleError("A Set with a THEN box reads daily closes, so it runs on the daily chart only.")
    mode = direction_mode(doc)
    if direction not in (None,) + DIRECTIONS:
        raise SettleError("Unknown direction {d}.", d=repr(direction))
    if mode == "fixed" and direction == "short":
        raise SettleError("{name} has no short rule.", name=doc.get("name", "This Set"))
    out = {k: copy.deepcopy(v) for k, v in doc.items() if k not in SET_KEYS}
    side = direction or "long"
    mirrors = {}
    for g in out.get("groups", []):
        if (g.get("subject") or {}).get("benchmark"):
            if market not in BENCHMARKS:
                raise SettleError(NO_BENCHMARK)
            g["subject"] = dict(BENCHMARKS[market])
        follow = g.pop("chart", None) == "set"
        stored = g["snapshot"]
        mirrors[g["key"]] = stored.get("mirrors")
        if mode == "none" and stored.get("follows_direction"):
            raise SettleError("A filter Set (no direction) can't hold a Group that reads each side separately.")
        g["snapshot"] = settle_group(stored, chart if follow and charts_of(stored)[0] else None,
                                     side if stored.get("follows_direction") else None)
    for item in out.get("standalone", []):
        if item.pop("chart", None) == "set" and chart:
            item["ref"]["timeframe"] = chart
    if side == "short" and doc.get("short_name") and mode not in ("none", "fixed"):
        out["name"] = doc["short_name"]
    out.pop("short_name", None)
    if mode == "mirror" and side == "short" and rule is not None:
        out["decision"] = {**out["decision"], "rule": mirror_rule(rule, mirrors, _field_mirrors(doc), "short rule")}
    elif mode == "explicit" and side == "short":
        out["decision"] = {**out["decision"], "rule": copy.deepcopy(doc["direction"]["short"])}
    return out


def _fixed_set_chart(doc: dict) -> str | None:
    tfs = {i["ref"].get("timeframe") for i in doc.get("standalone", [])}
    for g in doc.get("groups", []):
        tfs |= {m["ref"].get("timeframe") for m in g["snapshot"].get("members", [])}
    return tfs.pop() if len(tfs) == 1 else None


def settle_both(doc: dict, chart: str | None = None, market: str | None = None) -> dict:
    """{'long': doc, 'short': doc | SettleError} for direction Both; a filter Set gives the same doc both ways."""
    out = {}
    for d in DIRECTIONS:
        try:
            out[d] = settle_set(doc, chart, d, market)
        except SettleError as e:
            out[d] = e
    return out


def plain_for(doc: dict, part: str, ctx=None, chart: str | None = None, direction: str = "long") -> dict:
    """The plain document to evaluate on one asset: settled for its market (from ctx), the chart (default when None)
    and the direction (long by default: a table column or a single reading shows one answer). A document without
    settings comes back as it is. part: "group" or "set"."""
    kind = "group" if part in ("group", "groups") else "set"
    if not has_settings(doc or {}, kind):
        return doc
    if kind == "group":
        return settle_group(doc, chart, direction if doc.get("follows_direction") else None)
    market = None
    if ctx is not None:
        from .evaluate import market_of
        market = market_of(ctx)
    return settle_set(doc, chart, direction, market)


def plain_for_asset(doc: dict, part: str, kind: str, asset_id: str, chart: str | None = None,
                    direction: str = "long") -> dict:
    """plain_for when there is no context yet: the market comes from the asset itself."""
    from types import SimpleNamespace
    from .evaluate import market_of
    return plain_for(doc, part, SimpleNamespace(kind=kind, asset_id=asset_id), chart, direction)
