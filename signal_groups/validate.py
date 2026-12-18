"""
Validator for Group and Set documents (design sections 3, 5). Returns a list of plain-language errors; empty = valid.
Runs before anything is saved and before anything is evaluated.
"""

from __future__ import annotations

import json
import math
import re

import signal_library as sl
from signal_library import fields
from signal_library.core import EVENTS, NUMERIC

from . import decision, lineage, outcomes, rules, transforms

GROUP_SCHEMA = "angstrom.group/1"
SET_SCHEMA = "angstrom.set/1"
ROLES = ("score", "condition", "levels", "context")
SCORE_POLICIES = ("exclude", "neutral")
MAX_MEMBERS, MAX_CONDITIONS, MAX_PREDICATES, MAX_BYTES = 30, 20, 50, 64 * 1024
MAX_SET_GROUPS, MAX_SET_ITEMS = 10, 20
KEY = re.compile(r"^[a-z0-9_]{1,40}$")
STANDALONE_ROLES = ("context", "levels", "condition")
SUBJECT_KINDS = ("crypto", "equity")
SUBJECT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-_^=]{0,24}$")


def subject_errors(item, where: str) -> list[str]:
    """E4 (docs/design/lattice_prism.md §4.4): an optional fixed subject, {"kind": crypto | equity, "id": ...}."""
    if "subject" not in item:
        return []
    subject = item.get("subject")
    if not isinstance(subject, dict) or set(subject) != {"kind", "id"}:
        return [f"{where}: a fixed subject is {{kind, id}}"]
    if subject["kind"] not in SUBJECT_KINDS:
        return [f"{where}: a fixed subject's kind is crypto or equity"]
    if not isinstance(subject["id"], str) or not SUBJECT_ID.match(subject["id"]):
        return [f"{where}: {subject.get('id')!r} is not an asset id like bitcoin or COIN"]
    return []


# ----------------------------------------------------------------------------- field descriptions (E3)

def _signal_key(item) -> str:
    ref = (item or {}).get("ref") or {}
    return f"{ref.get('id')}@{ref.get('version')}"


def _range_errors(where: str, name: str, desc: dict, values: list) -> list[str]:
    bad = [v for v in values if rules._num(v) is None]
    if bad:
        return [f"{where}: {name} is a number; {bad[0]!r} is not"]
    out = [v for v in values if not fields.in_range(desc, v)]
    if out:
        return [f"{where}: {name} runs {fields.scale_text(desc)}; {out[0]:g} is outside that scale, so the test "
                "could never change"]
    return []


def _compare_errors(rule: dict, desc: dict, where: str, name: str) -> list[str]:
    kind = desc["type"]
    if kind == fields.OTHER or "exists" in rule:
        return []
    if "events" in rule:
        return [] if kind == fields.EVENTS else [f"{where}: {name} is a {kind} reading, not a list of events"]
    if kind == fields.EVENTS:
        return [f"{where}: {name} is a list of events; use an events filter"]
    numeric_ops = [o for o in ("gte", "lte") if o in rule]
    if numeric_ops or "between" in rule:
        if kind != fields.NUMBER:
            return [f"{where}: {name} is a {kind} reading; test it with eq or in, not with a number"]
        values = [rule[o] for o in numeric_ops] + list(rule.get("between") or [])
        return _range_errors(where, name, desc, values)
    wanted = [rule["eq"]] if "eq" in rule else rule.get("in") if isinstance(rule.get("in"), list) else []
    if kind == fields.NUMBER:
        return _range_errors(where, name, desc, wanted)
    if kind == fields.YESNO:
        bad = [w for w in wanted if not isinstance(w, bool)]
        return [f"{where}: {name} is a yes/no reading; compare it with true or false, not {bad[0]!r}"] if bad else []
    if kind == fields.LABEL:
        allowed = desc.get("labels") or []
        bad = [w for w in wanted if w not in allowed]
        return [f"{where}: {name} is one of {allowed}; {bad[0]!r} is not"] if bad and allowed else []
    return []


def _lookback_errors(r: dict, desc: dict, member: dict, where: str, name: str) -> list[str]:
    """A "candles ago" answer reads its look-back when nothing was found, so "in the last N candles" only works for
    N below the look-back (13 Dec 2026, group 4): stopped here as well as in the editor."""
    if desc.get("unit") != fields.CANDLES_AGO:
        return []
    ref = member.get("ref") or {}
    try:
        definition = sl.REGISTRY.get(ref.get("id"), ref.get("version") or 1)
    except KeyError:
        return []
    if "lookback" not in definition.params:
        return []
    try:
        lookback = int(float((ref.get("params") or {}).get("lookback", definition.params["lookback"].default)))
    except (TypeError, ValueError):
        return []
    # "in the last N" (lte N-1, eq, between, in) must stay below the lookback; "not in the last N" (gte N) can be at
    # most the lookback, since the answer never goes above it
    values = [r[k] for k in ("lte", "eq") if k in r] + list(r.get("between") or []) + list(r.get("in") or [])
    too_far = any(rules._num(v) is not None and rules._num(v) >= lookback for v in values)
    too_far = too_far or (rules._num(r.get("gte")) is not None and rules._num(r.get("gte")) > lookback)
    if too_far:
        return [f"{where}: {name} looks back {int(lookback)} candles, so it can't answer \"in the last N\" for N "
                f"above {int(lookback)}. Use {int(lookback)} or fewer, or raise its lookback setting."]
    return []


def field_errors(rule, by_key: dict, where: str, score_range=None) -> list[str]:
    """Type, path and range checks for described signals (docs/design/lattice_prism.md §4.3)."""
    errors: list[str] = []

    def walk(r, w):
        if not isinstance(r, dict):
            return
        for c in ("all", "any"):
            if isinstance(r.get(c), list):
                for i, sub in enumerate(r[c]):
                    walk(sub, f"{w}.{c}[{i}]")
                return
        if "not" in r:
            walk(r["not"], f"{w}.not")
            return
        if isinstance(r.get("of"), list):
            for i, sub in enumerate(r["of"]):
                walk(sub, f"{w}.of[{i}]")
            return
        if "score" in r:
            ops = r["score"] if isinstance(r["score"], dict) else {}
            if score_range is not None:
                low, high = score_range
                values = [ops[k] for k in ("gte", "lte") if k in ops] + list(ops.get("between") or [])
                if any(rules._num(v) is not None and not low <= v <= high for v in values):
                    errors.append(f"{w}: a score threshold is outside the Group score range {low} to {high} "
                                  "(stored scale; +30 on screen is 0.30)")
            return
        m = by_key.get(r.get("member"))
        if not isinstance(m, dict):
            return
        key = _signal_key(m)
        if not fields.described(key):
            return
        name = r["member"] + (f".{r['field']}" if r.get("field") else "")
        desc = fields.field(key, r.get("field"))
        if desc is None:
            errors.append(f"{w}: {name} is not a readable field of {key}" +
                          ("; name a field" if not r.get("field") else ""))
            return
        errors.extend(_compare_errors(r, desc, w, name))
        errors.extend(_lookback_errors(r, desc, m, w, name))

    walk(rule, where)
    return errors


def _transform_field_errors(key: str, m: dict) -> list[str]:
    t = m.get("transform")
    skey = _signal_key(m)
    if not isinstance(t, dict) or not fields.described(skey):
        return []
    desc = fields.field(skey, t.get("field"))
    name = key + (f".{t['field']}" if t.get("field") else "")
    if desc is None:
        return [f"{key}: {name} is not a readable field of {skey}"]
    need = {"clip": (fields.NUMBER,), "bands": (fields.NUMBER,), "map": (fields.LABEL, fields.NUMBER, fields.YESNO),
            "events": (fields.EVENTS,)}.get(t.get("kind"))
    if need and desc["type"] not in need and desc["type"] != fields.OTHER:
        return [f"{key}: a {t.get('kind')} transform cannot read {name}, which is a {desc['type']} reading"]
    return []


def _ref_errors(ref, where: str, allow_market: bool = False) -> tuple[list[str], object]:
    if not isinstance(ref, dict):
        return [f"{where}: ref must be an object"], None
    try:
        definition = sl.REGISTRY.get(ref["id"], ref["version"])
    except (KeyError, TypeError):
        return [f"{where}: unknown signal {ref.get('id')}@{ref.get('version')}"], None
    if definition.scope.startswith("market:") and not allow_market:
        return [f"{where}: {definition.key} is market context; put it in a Set's market_context"], None
    try:
        sl.SignalRef.make(definition, ref.get("timeframe"), **dict(ref.get("params") or {}))
    except (ValueError, TypeError) as exc:
        return [f"{where}: {exc}"], None
    return [], definition


def validate_group(doc) -> list[str]:
    """A plain (settled) Group, as the engine runs it. A stored Group with settings uses validate_stored_group."""
    if not isinstance(doc, dict):
        return ["a Group must be a JSON object"]
    errors = []
    from .settings import GROUP_KEYS
    if any(k in doc for k in GROUP_KEYS):
        return ["this Group has chart or direction settings: settle it for one chart and direction first"]
    if doc.get("schema") != GROUP_SCHEMA:
        errors.append(f"schema must be {GROUP_SCHEMA}")
    if not str(doc.get("name") or "").strip():
        errors.append("name is required")
    if len(json.dumps(doc).encode()) > MAX_BYTES:
        errors.append("document larger than 64 KB")
    lv = doc.get("lineage_version")
    try:
        roots_table = lineage.table(lv)
    except (KeyError, TypeError, ValueError):
        return errors + [f"lineage_version {lv!r} does not exist"]
    members = doc.get("members")
    if not isinstance(members, list) or not members:
        return errors + ["members must be a non-empty list"]
    if len(members) > MAX_MEMBERS:
        errors.append(f"at most {MAX_MEMBERS} members")
    by_key = {}
    for i, m in enumerate(members):
        where = f"members[{i}]"
        if not isinstance(m, dict):
            errors.append(f"{where}: must be an object")
            continue
        key = m.get("key")
        if not isinstance(key, str) or not KEY.match(key):
            errors.append(f"{where}: key must be lowercase letters, digits or _ (max 40)")
            continue
        if key in by_key:
            errors.append(f"{where}: duplicate key {key!r}")
            continue
        by_key[key] = m
        e, definition = _ref_errors(m.get("ref"), f"{key}")
        errors += e
        if definition and definition.id not in roots_table:
            errors.append(f"{key}: {definition.id} has no lineage in version {lv}")
        role = m.get("role")
        if role not in ROLES:
            errors.append(f"{key}: role must be one of {ROLES}")
            continue
        if role == "score":
            if m.get("when_unavailable") not in SCORE_POLICIES:
                errors.append(f"{key}: a score member needs when_unavailable 'exclude' or 'neutral'")
            w = m.get("weight")
            if isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or not 0 <= w <= 1000:
                errors.append(f"{key}: weight must be a number from 0 to 1000")
            t = m.get("transform")
            if not isinstance(t, dict):
                errors.append(f"{key}: a score member needs a transform")
            else:
                errors += [f"{key}: {e}" for e in transforms.config_errors(t)]
                errors += _transform_field_errors(key, m)
                if definition:
                    if t.get("kind") == "events" and definition.output != EVENTS:
                        errors.append(f"{key}: events transform needs an events signal")
                    if t.get("kind") in ("bands", "clip") and definition.output != NUMERIC and not t.get("field"):
                        errors.append(f"{key}: {t['kind']} needs a numeric signal or a field path")
        else:
            for field in ("weight", "transform", "when_unavailable"):
                if field in m:
                    errors.append(f"{key}: role {role} has no {field} (its missing-data rule is fixed)")
    score = doc.get("score")
    has_score = score is not None
    if has_score:
        if not isinstance(score, dict) or score.get("method") != "weighted_mean":
            errors.append("score.method must be weighted_mean")
        elif not str(score.get("meaning") or "").strip():
            errors.append("score.meaning is required")
        mc = (score or {}).get("min_coverage") if isinstance(score, dict) else None
        if not isinstance(mc, dict) or not all(isinstance(mc.get(k), int) and not isinstance(mc.get(k), bool) for k in ("num", "den")) \
                or not 0 <= mc["num"] <= mc["den"] or mc["den"] == 0:
            errors.append("score.min_coverage must be {num, den} whole numbers with 0 ≤ num ≤ den, den > 0")
        if not any(m.get("role") == "score" and isinstance(m.get("weight"), (int, float)) and m["weight"] > 0
                   for m in by_key.values()):
            errors.append("a score needs at least one score member with weight above 0")
    score_range = None
    if has_score and isinstance(score, dict):
        rng = score.get("range") or [-1, 1]
        if isinstance(rng, list) and len(rng) == 2 and all(rules._num(v) is not None for v in rng):
            score_range = (rng[0], rng[1])
    conditions = doc.get("conditions") or []
    if not isinstance(conditions, list):
        return errors + ["conditions must be a list"]
    if len(conditions) > MAX_CONDITIONS:
        errors.append(f"at most {MAX_CONDITIONS} conditions")

    def roots_of_member(key):
        m = by_key.get(key) or {}
        rid = (m.get("ref") or {}).get("id")
        return roots_table.get(rid, frozenset())

    total, seen = 0, set()
    for i, c in enumerate(conditions):
        where = f"conditions[{i}]"
        if not isinstance(c, dict) or not isinstance(c.get("key"), str) or not KEY.match(c["key"]):
            errors.append(f"{where}: needs a key")
            continue
        if c["key"] in seen:
            errors.append(f"{where}: duplicate key {c['key']!r}")
        seen.add(c["key"])
        if c.get("kind") not in ("confirmation", "veto"):
            errors.append(f"{c['key']}: kind must be confirmation or veto")
        e, n = rules.check(c.get("rule"), by_key, has_score, roots_of_member, path=c["key"])
        errors += e
        total += n
        if not e:
            errors += field_errors(c.get("rule"), by_key, c["key"], score_range)
    if "outcomes" in doc:
        e, n, walk = outcomes.check(doc["outcomes"], by_key, has_score, roots_of_member)
        errors += e
        total += n
        if not e:
            for where, rule in walk:
                errors += field_errors(rule, by_key, where, score_range)
    if total > MAX_PREDICATES:
        errors.append(f"at most {MAX_PREDICATES} predicates in all")
    return errors


def validate_set(doc) -> list[str]:
    """A plain (settled) Set, as the engine runs it. A stored Set with settings uses validate_stored_set."""
    if not isinstance(doc, dict):
        return ["a Set must be a JSON object"]
    errors = []
    from .settings import SET_KEYS
    if any(k in doc for k in SET_KEYS):
        return ["this Set has chart or direction settings: settle it for one chart and direction first"]
    if doc.get("schema") != SET_SCHEMA:
        errors.append(f"schema must be {SET_SCHEMA}")
    if not str(doc.get("name") or "").strip():
        errors.append("name is required")
    if doc.get("score") is not None:
        errors.append("Set scores are not available yet (score must be null)")
    try:
        lineage.table(doc.get("lineage_version"))
    except (KeyError, TypeError, ValueError):
        errors.append(f"lineage_version {doc.get('lineage_version')!r} does not exist")
    if len(json.dumps(doc).encode()) > 4 * MAX_BYTES:
        errors.append("document larger than 256 KB")
    groups = doc.get("groups") or []
    if not isinstance(groups, list) or len(groups) > MAX_SET_GROUPS:
        errors.append(f"groups must be a list of at most {MAX_SET_GROUPS}")
        groups = []
    keys = set()
    for i, g in enumerate(groups):
        key = (g or {}).get("key")
        if not isinstance(key, str) or not KEY.match(key) or key in keys:
            errors.append(f"groups[{i}]: needs a unique key")
            continue
        keys.add(key)
        if "snapshot" not in g:
            errors.append(f"{key}: a Set embeds the Group snapshot itself")
            continue
        errors += subject_errors(g, key)
        errors += [f"{key}: {e}" for e in validate_group(g["snapshot"])]
    items = list(doc.get("standalone") or []) + list(doc.get("market_context") or [])
    if len(items) > MAX_SET_ITEMS:
        errors.append(f"at most {MAX_SET_ITEMS} standalone and market items")
    for section in ("standalone", "market_context"):
        for i, item in enumerate(doc.get(section) or []):
            key = (item or {}).get("key")
            if not isinstance(key, str) or not KEY.match(key) or key in keys:
                errors.append(f"{section}[{i}]: needs a unique key")
                continue
            keys.add(key)
            e, definition = _ref_errors(item.get("ref"), key, allow_market=(section == "market_context"))
            errors += e
            if section == "standalone":
                errors += subject_errors(item, key)
            elif "subject" in item and not str(item.get("subject") or "").startswith("market:"):
                errors.append(f"{key}: market_context subjects are markets, not fixed assets")
            allowed = STANDALONE_ROLES if section == "standalone" else ("context", "levels")
            if item.get("role") not in allowed:
                errors.append(f"{key}: role must be {' or '.join(allowed)}")
            if section == "market_context" and definition is not None:
                if not definition.scope.startswith("market:"):
                    errors.append(f"{key}: market_context takes market signals only")
                elif item.get("subject") not in [f"market:{o}" for o in definition.scope.split(":", 1)[1].split("|")]:
                    errors.append(f"{key}: subject must be {definition.scope}")
                if (item.get("ref") or {}).get("params", {}).get("point_in_time") is False and item.get("data_modes") != ["live"]:
                    errors.append(f"{key}: non-point-in-time flows are current context only (data_modes ['live'])")
    if "decision" in doc:
        snapshots = {g["key"]: g["snapshot"] for g in groups
                     if isinstance(g, dict) and isinstance(g.get("key"), str) and isinstance(g.get("snapshot"), dict)}
        members = {i["key"]: i for i in (doc.get("standalone") or []) if isinstance(i, dict) and isinstance(i.get("key"), str)}
        try:
            table = lineage.table(doc.get("lineage_version"))
        except (KeyError, TypeError, ValueError):
            table = {}

        def roots_of_member(key):
            return table.get(((members.get(key) or {}).get("ref") or {}).get("id"), frozenset())

        e, member_preds = decision.check(doc["decision"], snapshots, members, roots_of_member)
        errors += e
        if not e:
            for where, rule in member_preds:
                errors += field_errors(rule, members, where)
    return errors


# ----------------------------------------------------------------------------------------------- stored documents (settings model)

def _settings_shape(doc: dict, kind: str) -> list[str]:
    from . import settings as st
    errors = []
    ch = doc.get("charts")
    if ch is not None:
        if not isinstance(ch, dict) or ch.get("default") not in (ch.get("allowed") or []):
            errors.append("charts: the default chart must be one of the allowed charts")
    if kind == "set":
        mode = st.direction_mode(doc)
        if mode not in ("mirror", "explicit", "none", "fixed"):
            errors.append(f"direction: unknown mode {mode!r}")
        if mode == "explicit" and not isinstance((doc.get("direction") or {}).get("short"), dict):
            errors.append("direction: an explicit short rule is needed")
    else:
        errors += [f"mirrors: {e}" for e in st.check_mirrors(doc)]
        bd = doc.get("by_direction")
        if bd is not None:
            ids = [sorted([r["id"] for r in bd[d]["rules"]] + [bd[d]["otherwise"]["id"]]) for d in st.DIRECTIONS
                   if d in bd]
            if len(ids) != 2 or ids[0] != ids[1]:
                errors.append("by_direction: long and short must use the same label ids")
    return errors


def validate_stored_group(doc) -> list[str]:
    """A Group as saved: its settings, then the plain Group for every chart (and direction) it offers."""
    from . import settings as st
    if not isinstance(doc, dict) or not st.has_settings(doc, "group"):
        return validate_group(doc)
    errors = _settings_shape(doc, "group")
    _default, allowed = st.charts_of(doc)
    for chart in allowed or [None]:
        for d in (st.DIRECTIONS if "by_direction" in doc else (None,)):
            try:
                plain = st.settle_group(doc, chart, d)
            except st.SettleError as e:
                errors.append(str(e))
                continue
            errors += [e for e in validate_group(plain) if e not in errors]
    return errors


def validate_stored_set(doc) -> list[str]:
    """A Set as saved: its settings, then the plain Set for every chart and direction it offers. A short rule that
    can't be written is not an error here (Short is greyed with the reason); everything else is."""
    from . import settings as st
    if not isinstance(doc, dict) or not st.has_settings(doc, "set"):
        return validate_set(doc)
    errors = _settings_shape(doc, "set")
    _default, allowed = st.charts_of(doc)
    sides = ("long",) if st.direction_mode(doc) in ("none", "fixed") else st.DIRECTIONS
    bench = any((g.get("subject") or {}).get("benchmark") for g in doc.get("groups") or [])
    for chart in allowed or [None]:
        for d in sides:
            try:
                plain = st.settle_set(doc, chart, d, "equity" if bench else None)
            except st.SettleError as e:
                if d == "long":
                    errors.append(str(e))
                continue
            errors += [e for e in validate_set(plain) if e not in errors]
    return errors
