"""
Lattice Set editor: the logic behind the Set screen (docs/design/lattice_prism.md §4.2, §7; build stage 4, part 2).

A Set holds saved Group versions (embedded exactly, as the storage requires) and single signals, and a decision
that answers Yes, No or Unknown. The browser component draws and sends back a simple model; everything that decides
anything is here and in the engine's validator.

Set model:
    {"name", "purpose",
     "groups": [{"key", "source"}],                 # source: "saved:<config id>:<version>"
     "standalone": [{"key", "id", "version", "timeframe", "role"}],   # role: condition or context
     "lines": [ line | {"any": [line, ...]} | {"none": [line, ...]} | {"seq": {"first": [line, ...], "then": [line, ...], "within": N,
                                                       "cancel": [line, ...]}} ]}
    # all lines must hold (ALL); an ANY box holds if any line holds; a THEN box (docs/design/sequences.md): its
    # First lines all held on an earlier close, then its Then lines all hold, within N closes; Cancel is optional
line:
    {"target": "outcome", "group", "op": "is" | "is_not", "value": outcome id}
    {"target": "score",   "group", "op": "gte" | "lte", "value": "+30"}          # shown −100..+100
    {"target": "status",  "group", "op": "is" | "is_not", "value": status}
    {"target": "member",  "member", "field", "op": "gte" | "lte" | "yes" | "no" | "is" | "is_not", "value"}
"""

from __future__ import annotations

from i18n import t

import canvas_tiles
import copy
import json
import re

import lattice_editor as le
import market_fit
import perspectives
import signal_groups as sg
import signal_library as sl
from signal_groups import decision, lineage, sequence
from signal_groups.units import score_from_display
from signal_library import fields

LINEAGE = 3
STATUSES = {"ok": "OK", "vetoed": "vetoed", "veto_unknown": "veto unknown", "insufficient": "not enough data"}
MAX_GROUPS, MAX_ITEMS, MAX_LINES = 10, 20, 20
SEQ_PARTS = ("first", "then", "cancel")


# ----------------------------------------------------------------------------------------------- what can go in

def group_choices(saved: list[dict], user_id: str) -> dict:
    """source -> {name, body, provenance, owner, labels, has_score} for every readable saved Group version."""
    out = {}
    for c in saved:
        if c.get("kind") != "group":
            continue
        owner = "starter" if c.get("starter_alias") else ("yours" if c.get("owner_id") == user_id else "shared")
        for v in c["versions"]:
            body = v["body"]
            spec = body.get("outcomes") or {}
            labels = [(r["id"], r["label"]) for r in spec.get("rules") or []]
            if spec:
                labels.append((spec["otherwise"]["id"], spec["otherwise"]["label"]))
            out[f"saved:{c['id']}:{v['version']}"] = {
                # Provided Groups carry no version in their name: their versions are Angstrom's own updates and mean
                # nothing to a user. Your own keep theirs, since you save them as v1, v2 and may pick either.
                "name": c["name"] if owner == "starter" else f"{c['name']} v{v['version']}", "owner": owner, "body": body,
                "provenance": {"source_config": c.get("starter_alias") or c["id"], "source_version": v["version"]},
                "labels": labels, "has_score": body.get("score") is not None,
                "members": [m.get("label") or m["ref"]["id"] for m in body.get("members") or []]}
    return out


def clean_subject(raw):
    """E4: {"kind": crypto | equity, "id"} or None. Share tickers are upper case. {"benchmark": true} reads the
    market's own benchmark (settings model, 19 Dec 2026)."""
    if isinstance(raw, dict) and raw.get("benchmark") is True:
        return {"benchmark": True}
    if not isinstance(raw, dict) or raw.get("kind") not in ("crypto", "equity"):
        return None
    sid = str(raw.get("id") or "").strip()
    sid = sid.upper() if raw["kind"] == "equity" else sid.lower()
    return {"kind": raw["kind"], "id": sid} if re.match(r"^[A-Za-z0-9][A-Za-z0-9.\-_^=]{0,24}$", sid) else None


def subject_text(subject) -> str:
    if not subject:
        return ""
    if subject.get("benchmark"):
        return " on the market's benchmark"
    return f" on {subject['id']}"


def empty_model() -> dict:
    return {"name": "My Set", "purpose": "", "groups": [], "standalone": [], "lines": []}


def _key(base: str, taken: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", base.lower()).strip("_")[:30] or "item"
    base = base if base[0].isalpha() else f"g_{base}"[:30]
    key, n = base, 2
    while key in taken:
        key, n = f"{base}_{n}", n + 1
    return key


# ----------------------------------------------------------------------------------------------- cleaning

def _clean_line(raw, groups: set, members: set):
    if not isinstance(raw, dict):
        return None
    target = raw.get("target")
    op, value = str(raw.get("op") or ""), str(raw.get("value") if raw.get("value") is not None else "")[:40]
    if target == "outcome" and op == "is_one_of" and raw.get("group") in groups and isinstance(raw.get("value"), list):
        ids = [str(v)[:40] for v in raw["value"][:12] if re.match(r"^[a-z0-9_]{1,40}$", str(v))]
        if len(ids) >= 2:
            return {"target": "outcome", "group": raw["group"], "op": "is_one_of", "value": ids}
        if ids:
            return {"target": "outcome", "group": raw["group"], "op": "is", "value": ids[0]}
        return None
    if target in ("outcome", "status", "score") and raw.get("group") in groups:
        ops = ("gte", "lte") if target == "score" else ("is", "is_not")
        return {"target": target, "group": raw["group"], "op": op if op in ops else ops[0], "value": value}
    if target == "condition" and raw.get("group") in groups and re.match(r"^[a-z0-9_]{1,40}$", str(raw.get("condition") or "")):
        return {"target": "condition", "group": raw["group"], "condition": raw["condition"],
                "op": op if op in ("is", "is_not") else "is", "value": value}
    if target == "member" and raw.get("member") in members:
        return {"target": "member", "member": raw["member"], "field": str(raw.get("field") or "")[:60],
                "op": op if op in le.OPS else "gte", "value": value}
    return None


def _clean_params(raw) -> dict:
    """A signal's settings as sent back by the browser: a few plain values only."""
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in list(raw.items())[:10]:
        if str(k) in le.STUDY_ONLY:              # research-only settings never come from the editors
            continue
        if re.match(r"^[a-z_][a-z0-9_]{0,30}$", str(k)) and (isinstance(v, (int, float, str, bool)) and
                                                            len(str(v)) <= 40):
            out[str(k)] = v
    return out


SET_SETTINGS = ("charts", "direction", "job", "display", "question", "short_name", "holds")


def _clean_settings(raw) -> dict:
    """Chart and direction settings of a Set (docs/design/settings_model.md), as the browser sends them back."""
    if not isinstance(raw, dict):
        return {}
    out = {}
    ch = le._clean_settings({"charts": raw.get("charts")}).get("charts")
    if ch:
        out["charts"] = ch
    d = raw.get("direction")
    if isinstance(d, dict) and d.get("mode") in ("mirror", "none"):
        out["direction"] = {"mode": d["mode"]}
    elif isinstance(d, dict) and d.get("mode") == "explicit" and isinstance(d.get("short"), dict) \
            and len(json.dumps(d["short"])) < 4000 and isinstance(d.get("for"), str):
        out["direction"] = {"mode": "explicit", "short": d["short"], "for": d["for"][:64]}
    for k in ("job", "question", "short_name"):
        if isinstance(raw.get(k), str):
            out[k] = raw[k][:200]
    h = (raw.get("holds") or {}).get("closes") if isinstance(raw.get("holds"), dict) else None
    if isinstance(h, int) and not isinstance(h, bool) and 1 <= h <= 20:
        out["holds"] = {"closes": h}
    if isinstance(raw.get("display"), dict):
        out["display"] = {k: v for k, v in raw["display"].items() if (k, v) in (("filter", True),
                                                                                 ("both_yes", "tight_range"))}
    return out


def clean_model(raw, choices: dict) -> dict:
    """The model sent by the browser, reduced to known Groups, signals, roles and limits."""
    raw = raw if isinstance(raw, dict) else {}
    cat = {s["id"]: s for s in le.catalogue()}
    model = {"name": str(raw.get("name") or "")[:80], "purpose": str(raw.get("purpose") or "")[:200],
             "groups": [], "standalone": [], "lines": []}
    settings = _clean_settings(raw.get("settings"))
    if settings:
        model["settings"] = settings
    taken: set = set()
    for g in (raw.get("groups") or [])[:MAX_GROUPS]:
        if isinstance(g, dict) and g.get("source") in choices:
            key = str(g.get("key") or "")
            if not re.match(r"^[a-z0-9_]{1,40}$", key) or key in taken:
                key = _key(choices[g["source"]]["name"].split(" v")[0], taken)
            taken.add(key)
            entry = {"key": key, "source": g["source"]}
            subject = clean_subject(g.get("subject"))
            if subject:
                entry["subject"] = subject
            if g.get("chart") == "set":
                entry["chart"] = "set"
            model["groups"].append(entry)
    for m in (raw.get("standalone") or [])[:MAX_ITEMS]:
        if not isinstance(m, dict) or m.get("id") not in cat:
            continue
        s = cat[m["id"]]
        tf = m.get("timeframe") if m.get("timeframe") in s["timeframes"] else ("1D" if "1D" in s["timeframes"]
                                                                              else s["timeframes"][0])
        key = str(m.get("key") or "")
        if not re.match(r"^[a-z0-9_]{1,40}$", key) or key in taken:
            key = _key(f"{m['id'].split('.')[-1]}_{tf}", taken)
        taken.add(key)
        role = m.get("role") if m.get("role") in ("condition", "context") else "condition"
        entry = {"key": key, "id": s["id"], "version": s["version"], "timeframe": tf, "role": role}
        params = _clean_params(m.get("params"))
        if params:                              # the dropdown sends "60"; give it the choice's own type (60)
            params = le._choice_types(sl.REGISTRY.get(s["id"], s["version"]), params)
            entry["params"] = params            # a signal's own settings (such as a 252-day window); checked on save
        subject = clean_subject(m.get("subject"))
        if subject:
            entry["subject"] = subject
        model["standalone"].append(entry)
    gkeys = {g["key"] for g in model["groups"]}
    mkeys = {m["key"] for m in model["standalone"]}
    seqs = 0
    for line in (raw.get("lines") or [])[:MAX_LINES]:
        if isinstance(line, dict) and isinstance(line.get("seq"), dict) and seqs < sequence.MAX_SEQUENCES:
            q = line["seq"]
            parts = {p: [x for x in (_clean_line(l, gkeys, mkeys) for l in (q.get(p) or [])[:MAX_LINES]
                                     if isinstance(q.get(p), list)) if x] for p in SEQ_PARTS}
            try:
                within = min(max(int(q.get("within")), 1), sequence.MAX_WITHIN)
            except (TypeError, ValueError):
                within = 5
            if parts["first"] or parts["then"]:
                model["lines"].append({"seq": {"first": parts["first"], "then": parts["then"], "within": within,
                                               "cancel": parts["cancel"]}})
                seqs += 1
        elif isinstance(line, dict) and isinstance(line.get("any"), list):
            inner = [x for x in (_clean_line(l, gkeys, mkeys) for l in line["any"][:MAX_LINES]) if x]
            if inner:
                model["lines"].append({"any": inner})
        elif isinstance(line, dict) and isinstance(line.get("none"), list):
            # the NONE box (10 Dec 2026): "…but NONE of these"; one line holding is enough to make the answer No
            inner = [x for x in (_clean_line(l, gkeys, mkeys) for l in line["none"][:MAX_LINES]) if x]
            if inner and not any("none" in x for x in model["lines"]):
                model["lines"].append({"none": inner})
        else:
            x = _clean_line(line, gkeys, mkeys)
            if x:
                model["lines"].append(x)
    return model


# ----------------------------------------------------------------------------------------------- model -> document

def _predicate(line: dict) -> dict:
    t, op, value = line["target"], line["op"], line.get("value")
    if t == "outcome" and op == "is_one_of":
        return {"group": line["group"], "outcome": {"in": list(value)}}
    if t == "outcome":
        pred = {"group": line["group"], "outcome": {"eq": value}}
        return {"not": pred} if op == "is_not" else pred
    if t == "status":
        pred = {"group": line["group"], "status": {"eq": value}}
        return {"not": pred} if op == "is_not" else pred
    if t == "condition":
        pred = {"group": line["group"], "condition": line["condition"], "state": {"eq": value}}
        return {"not": pred} if op == "is_not" else pred
    if t == "score":
        try:
            v = score_from_display(value)
        except ValueError:
            n = le._number(value)
            v = n / 100 if n is not None else value
        return {"group": line["group"], "score": {op: v}}
    clause = {"operand": f"{line['member']}:{line.get('field') or ''}", "op": op, "value": value}
    return le._predicate(clause)


def to_document(model: dict, choices: dict) -> dict:
    groups = []
    for g in model.get("groups") or []:
        c = choices.get(g["source"])
        if c is None:
            continue
        entry = {"key": g["key"], "snapshot": copy.deepcopy(c["body"]), "provenance": dict(c["provenance"])}
        if g.get("subject"):
            entry["subject"] = dict(g["subject"])
        if g.get("chart") == "set":
            entry["chart"] = "set"
        groups.append(entry)
    standalone = []
    for m in model.get("standalone") or []:
        entry = {"key": m["key"], "label": le.display_name(m), "role": m["role"],
                 "ref": {"id": m["id"], "version": m["version"], "timeframe": m["timeframe"],
                         "params": dict(m.get("params") or {})}}
        if m.get("subject"):
            entry["subject"] = dict(m["subject"])
        standalone.append(entry)
    doc = {"schema": "angstrom.set/1", "name": (model.get("name") or "").strip() or "Untitled Set",
           "purpose": (model.get("purpose") or "").strip(), "lineage_version": LINEAGE, "score": None,
           "groups": groups, "standalone": standalone, "market_context": [],
           "notes": "Built in the Canvas editor."}
    lines = []

    def joined(part):
        preds = [_predicate(l) for l in part]
        return preds[0] if len(preds) == 1 else {"all": preds}

    for line in model.get("lines") or []:
        if "seq" in line:
            q = line["seq"]
            if not q.get("first") or not q.get("then"):
                continue                       # an unfinished THEN box is reported by checks, never saved half-made
            spec = {"first": joined(q["first"]), "then": joined(q["then"]), "within": q["within"]}
            if q.get("cancel"):
                spec["cancel"] = joined(q["cancel"])
            lines.append({"sequence": spec})
        elif "any" in line:
            preds = [_predicate(l) for l in line["any"]]
            lines.append(preds[0] if len(preds) == 1 else {"any": preds})
        elif "none" in line:
            # always NOT(ANY(...)), even for one line, so it reads back as a NONE box and never as an "is not" line;
            # a NONE line that can't be read makes the answer Unknown, never Yes (rules.evaluate)
            lines.append({"not": {"any": [_predicate(l) for l in line["none"]]}})
        else:
            lines.append(_predicate(line))
    if lines:
        doc["decision"] = {"version": 1, "rule": lines[0] if len(lines) == 1 else {"all": lines}}
    doc.update(_settings_out(model.get("settings") or {}, doc))
    return doc


def _settings_out(settings: dict, doc: dict) -> dict:
    """The Set's chart and direction settings, as saved. An explicit short rule is kept only while the long rule is
    the one it was written for; once the long rule changes, the short is written from the mirrors instead (or Short
    is greyed when it can't be)."""
    out = {k: copy.deepcopy(settings[k]) for k in ("charts", "job", "display", "question", "short_name", "holds")
           if k in settings}
    d = settings.get("direction")
    if d:
        long_rule = (doc.get("decision") or {}).get("rule")
        if d.get("mode") == "explicit" and d.get("for") != sg.content_sha256(long_rule or {}):
            d = {"mode": "mirror"}
        out["direction"] = {k: v for k, v in d.items() if k != "for"}
    return out


# ----------------------------------------------------------------------------------------------- what lines can test

def targets(model: dict, choices: dict) -> list[dict]:
    """Everything a decision line can test, for the screen."""
    out = []
    for g in model.get("groups") or []:
        c = choices.get(g["source"])
        if c is None:
            continue
        name = c["name"] + subject_text(g.get("subject"))
        if c["labels"]:
            out.append({"key": f"outcome:{g['key']}", "target": "outcome", "group": g["key"], "type": "label",
                        "label": f"{name} · label", "scale": "", "values": c["labels"] + [("vetoed", "Vetoed")]})
        if c["has_score"]:
            out.append({"key": f"score:{g['key']}", "target": "score", "group": g["key"], "type": "number",
                        "label": f"{name} · score", "scale": "−100 to +100", "values": []})
        for cond in c["body"].get("conditions") or []:
            states = [("met", "met"), ("not_met", "not met")] if cond["kind"] == "confirmation" else \
                [("active", "active"), ("clear", "clear")]
            kind = "confirmation" if cond["kind"] == "confirmation" else "veto"
            out.append({"key": f"condition:{g['key']}:{cond['key']}", "target": "condition", "group": g["key"],
                        "condition": cond["key"], "type": "label",
                        "label": f"{name} · {kind}: {cond.get('label') or cond['key']}", "scale": "", "values": states})
        out.append({"key": f"status:{g['key']}", "target": "status", "group": g["key"], "type": "label",
                    "label": f"{name} · status", "scale": "", "values": list(STATUSES.items())})
    cat = {(s["id"], s["version"]): s for s in le.catalogue()}
    for m in model.get("standalone") or []:
        if m["role"] != "condition":
            continue
        s = cat.get((m["id"], m["version"]))
        for o in (s or {}).get("operands") or []:
            kind = "standard score" if o["field"] == "standard_score" else o["label"]
            out.append({"key": f"member:{m['key']}:{o['field']}", "target": "member", "member": m["key"],
                        "field": o["field"], "type": o["type"],
                        "label": f"{le.display_name(m)} ({m['timeframe']}){subject_text(m.get('subject'))} · {kind}",
                        "scale": o["scale"], "values": [(l, l) for l in o["labels"]],
                        **({"max": le.recency_limit(m)} if o["type"] == le.RECENCY else {})})
    return out


# ----------------------------------------------------------------------------------------------- checks and words

def checks(model: dict, choices: dict) -> dict:
    blocks, warns = [], []
    if len(model.get("groups") or []) + len(model.get("standalone") or []) == 0:
        blocks.append(t("Add at least one Group or signal."))
    for g in model.get("groups") or []:
        if g["source"] not in choices:
            blocks.append(t("A Group in this Set can no longer be read."))
    known = {t["key"] for t in targets(model, choices)}
    for i, line in enumerate(model.get("lines") or []):
        if "seq" in line:
            if not line["seq"].get("first"):
                blocks.append(t('Line {i_1}: the THEN box needs at least one First line.', i_1=i + 1))
            if not line["seq"].get("then"):
                blocks.append(t('Line {i_1}: the THEN box needs at least one Then line.', i_1=i + 1))
        for l in _flat(line):
            key = (f"member:{l['member']}:{l.get('field') or ''}" if l["target"] == "member" else
                   f"condition:{l['group']}:{l['condition']}" if l["target"] == "condition" else f"{l['target']}:{l['group']}")
            if key not in known:
                blocks.append(t('Line {i_1} tests something this Set no longer has (or a Context item, which rules cannot use).', i_1=i + 1))
            if l["target"] == "score" or (l["target"] == "member" and l["op"] in ("gte", "lte")):
                if le._number(l.get("value")) is None:
                    blocks.append(t('Line {i_1}: {l_get_value!r} is not a number.', i_1=i + 1, l_get_value=l.get('value')))
            if l["target"] == "member" and l["op"] in ("within", "not_within") and not le._candles(l.get("value")):
                blocks.append(t('Line {i_1}: say how many candles, 1 or more.', i_1=i + 1))
            if l["target"] == "member" and l["op"] in ("within", "not_within"):
                problem = le.recency_problem(next((m for m in model.get("standalone") or [] if m["key"] == l["member"]),
                                                  None), l.get("value"))
                if problem:
                    blocks.append(f"Line {i + 1}: {problem}")
    if not blocks:
        doc = to_document(model, choices)
        names = {g["key"]: choices[g["source"]]["name"] for g in model.get("groups") or [] if g["source"] in choices}
        names.update({m["key"]: f"{le.display_name(m)} ({m['timeframe']})" for m in model.get("standalone") or []})
        for e in sg.validate_stored_set(doc):
            text = e.replace("decision.rule: ", "").replace("decision: ", "")
            text = text.replace("outside the Group score range -1 to 1 (stored scale; +30 on screen is 0.30)",
                                "outside the Group score scale, −100 to +100")
            blocks.append(le._plain(text, names))
        if not model.get("lines"):
            warns.append(t("This Set has no decision yet, so Radar cannot scan it. Add at least one line."))
        warns += _shared(model, choices)
        d = (model.get("settings") or {}).get("direction") or {}
        if d.get("mode") == "explicit" and d.get("for") != sg.content_sha256((doc.get("decision") or {}).get("rule") or {}):
            from signal_groups import settings as st_
            try:
                st_.settle_set(doc, None, "short", "crypto")
                warns.append(t("You changed the long rule, so the short rule written for the original no longer "
                               "applies: Short now mirrors your rule."))
            except st_.SettleError:
                warns.append(t("You changed the long rule, so the short rule written for the original no longer "
                               "applies, and this rule can't be mirrored: your copy will run long only."))
    fixed = [x for x in (model.get("groups") or []) + (model.get("standalone") or []) if x.get("subject")]
    if fixed:
        warns.append(t("Fixed assets are read at the same moment as the scanned asset: at each close, the value known "
                     "then (a share reads Friday's close over a weekend)."))
    if any("seq" in line for line in model.get("lines") or []):
        warns.append(t("A THEN box counts closed daily candles of the scanned asset: every day for coins, trading days "
                     "for shares. Each earlier close is read as it was known then, so scans take a little longer."))
    used = {l.get("member") for line in model.get("lines") or [] for l in _flat(line)}
    for m in model.get("standalone") or []:
        name = le._name_of(m["id"])
        if m["role"] == "condition" and m["key"] not in used:
            warns.append(f"{name} is a Condition, but no line uses it, so it changes nothing.")
        if "sentiment" in sl.REGISTRY.get(m["id"]).requires:
            warns.append(f"{name}: sentiment history starts in November 2026, so earlier dates will show it as missing.")
    return {"blocks": list(dict.fromkeys(blocks)), "warnings": list(dict.fromkeys(warns))}


def _flat(line: dict) -> list[dict]:
    """The plain lines inside a line, an ANY box or a THEN box."""
    if "seq" in line:
        return [l for p in SEQ_PARTS for l in line["seq"].get(p) or []]
    return line.get("any") or line.get("none") or [line]


def _shared(model: dict, choices: dict) -> list[str]:
    """Groups and signals that rest on the same readings: agreement between them is partly the same evidence."""
    uses: dict = {}
    for g in model.get("groups") or []:
        if g["source"] not in choices:
            continue
        for m in choices[g["source"]]["body"].get("members") or []:
            r = m["ref"]
            uses.setdefault((r["id"], r["timeframe"], str(g.get("subject"))), set()).add(choices[g["source"]]["name"])
    for m in model.get("standalone") or []:
        uses.setdefault((m["id"], m["timeframe"], str(m.get("subject"))), set()).add(f"{le._name_of(m['id'])} ({m['timeframe']})")
    out = []
    for (sid, tf, _subject), where in sorted(uses.items()):
        if len(where) > 1:
            out.append(f"{' and '.join(sorted(where))} both read {le._name_of(sid)} ({tf}). Agreement between them is "
                       "partly the same reading counted twice.")
    return out


def _line_text(l: dict, model: dict, choices: dict) -> str:
    groups = {g["key"]: {**choices[g["source"]], "name": choices[g["source"]]["name"] + subject_text(g.get("subject"))}
              for g in model.get("groups") or [] if g["source"] in choices}
    if l["target"] == "condition":
        c = groups.get(l["group"])
        cond = next((x for x in (c or {}).get("body", {}).get("conditions") or [] if x["key"] == l["condition"]), {})
        state = {"met": "met", "not_met": "not met", "active": "active", "clear": "clear"}.get(l["value"], l["value"])
        return f"{(c or {}).get('name', l['group'])} {cond.get('kind', 'check')} “{cond.get('label') or l['condition']}” {le.OPS[l['op']]} {state}"
    if l["target"] in ("outcome", "status", "score"):
        c = groups.get(l["group"])
        name = c["name"] if c else l["group"]
        if l["target"] == "score":
            return f"{name} score {le.OPS[l['op']]} {l['value']}"
        values = dict((c or {}).get("labels") or []) if l["target"] == "outcome" else STATUSES
        values = {**values, "vetoed": "Vetoed"}
        shown = (" or ".join(values.get(v, v) for v in l["value"]) if isinstance(l["value"], list)
                 else values.get(l["value"], l["value"]))
        return f"{name} {'label' if l['target'] == 'outcome' else 'status'} {le.OPS[l['op']]} {shown}"
    m = next((x for x in model.get("standalone") or [] if x["key"] == l["member"]), None)
    clause = {"operand": f"{l['member']}:{l.get('field') or ''}", "op": l["op"], "value": l.get("value")}
    text = le._clause_text(clause, {l["member"]: m} if m else {})
    if m and m.get("subject"):
        text = text.replace(f"({m['timeframe']})", f"({m['timeframe']}){subject_text(m['subject'])}", 1)
    return text


def describe(model: dict, choices: dict) -> str:
    name = (model.get("name") or "").strip() or "This Set"
    lines = model.get("lines") or []
    if not lines:
        return f"{name} has no decision yet."
    parts = []
    for line in lines:
        if "seq" in line:
            q = line["seq"]
            words = lambda part: " and ".join(_line_text(l, model, choices) for l in q.get(part) or []) or "(nothing yet)"
            text = (f"{words('first')} held on an earlier close, then {words('then')} holds, within "
                    f"{q['within']} closed daily candle{'s' if q['within'] != 1 else ''}")
            if q.get("cancel"):
                text += t(' (unless {words_cancel} happened in between)', words_cancel=words('cancel'))
            parts.append(text)
        elif "any" in line:
            parts.append("any of (" + "; ".join(_line_text(l, model, choices) for l in line["any"]) + ")")
        elif "none" in line:
            parts.append("none of (" + "; ".join(_line_text(l, model, choices) for l in line["none"]) + ")")
        else:
            parts.append(_line_text(line, model, choices))
    return (f"{name} says Yes when " + ", and ".join(parts) + ". If any line fails it says No, even with missing "
            "data; if nothing fails but something needed is missing, it says Unknown and names it.")


def _newest_starters(choices: dict) -> set:
    """The newest version of each provided starter Group. Older versions stay readable (a saved Set may embed one)
    but are not offered: a starter updated by MarketNavi showed up twice, as v1 and v2."""
    newest: dict = {}
    for k in choices:
        if choices[k]["owner"] != "starter":
            continue
        _, config, version = k.split(":")
        if int(version) > newest.get(config, (0, ""))[0]:
            newest[config] = (int(version), k)
    return {k for _, k in newest.values()}


def state_for_screen(model: dict, choices: dict) -> dict:
    found = checks(model, choices)
    # each line's picture: the Group's signals' tiles, or the signal's own tile (canvas_tiles.py)
    gtiles = {g["key"]: canvas_tiles.tiles_of_doc(choices[g["source"]]["body"]) for g in model.get("groups") or []
              if g["source"] in choices}
    mtiles = {m["key"]: [canvas_tiles.tile_of(m["id"])] for m in model.get("standalone") or [] if canvas_tiles.tile_of(m["id"])}
    tgts = [{**x, "tiles": gtiles.get(x.get("group")) or mtiles.get(x.get("member")) or []} for x in targets(model, choices)]
    return {"model": copy.deepcopy(model), "targets": tgts, "checks": found,
            "description": describe(model, choices), "can_save": not found["blocks"],
            "scannable": bool(model.get("lines")) and not found["blocks"],
            "groups": [{"source": k, "name": v["name"], "owner": v["owner"], "labels": [l for _, l in v["labels"]],
                        "has_score": v["has_score"], "members": v["members"][:6],
                        "icons": perspectives.chips(v["body"]), "tiles": canvas_tiles.tiles_of_doc(v["body"]),
                        "fit": [(t(w) if w else None) for w in market_fit.group_fit(v["body"])]}
                       for k, v in choices.items()
                       if v["owner"] != "starter" or k in _newest_starters(choices)],
            "member_tags": {m["key"]: le.member_tag(m) for m in model.get("standalone") or []}}


# ----------------------------------------------------------------------------------------------- document -> model

def _line(pred: dict):
    negate = "not" in pred
    p = pred["not"] if negate else pred
    if "group" in p and "condition" in p and set(p.get("state") or {}) == {"eq"}:
        return {"target": "condition", "group": p["group"], "condition": p["condition"],
                "op": "is_not" if negate else "is", "value": p["state"]["eq"]}
    if "group" in p:
        for target in ("outcome", "status"):
            if target in p and set(p[target]) == {"eq"}:
                return {"target": target, "group": p["group"], "op": "is_not" if negate else "is", "value": p[target]["eq"]}
        if "outcome" in p and set(p["outcome"]) == {"in"} and not negate:       # "is one of" (19 Dec 2026)
            return {"target": "outcome", "group": p["group"], "op": "is_one_of", "value": list(p["outcome"]["in"])}
        if "score" in p and not negate and len(p["score"]) == 1:
            (op, v), = p["score"].items()
            if op in ("gte", "lte"):
                return {"target": "score", "group": p["group"], "op": op, "value": le.score_to_display(v)}
        return None
    clause = le._clause(pred)
    if not clause:
        return None
    member, _, field = clause["operand"].partition(":")
    return {"target": "member", "member": member, "field": field, "op": clause["op"], "value": clause["value"]}


def from_document(doc: dict, choices: dict) -> tuple[dict | None, str | None]:
    model = {"name": doc.get("name") or "", "purpose": doc.get("purpose") or "", "groups": [], "standalone": [],
             "lines": []}
    settings = {k: copy.deepcopy(doc[k]) for k in SET_SETTINGS if k in doc}
    if (settings.get("direction") or {}).get("mode") == "explicit":
        settings["direction"]["for"] = sg.content_sha256((doc.get("decision") or {}).get("rule") or {})
    if settings:
        model["settings"] = settings
    by_prov = {(str(c["provenance"]["source_config"]), int(c["provenance"]["source_version"])): k
               for k, c in choices.items()}
    # A Group embedded without a version (the provided Sets) is matched by its content: the same document as one of
    # the Groups you can pick, preferring one from the same source.
    by_content: dict = {}
    for k, c in choices.items():
        by_content.setdefault(sg.content_sha256(c["body"]), []).append(k)
    for g in doc.get("groups") or []:
        prov = g.get("provenance") or {}
        source = by_prov.get((str(prov.get("source_config")), int(prov.get("source_version") or 0)))
        if source is None:
            same = sorted(by_content.get(sg.content_sha256(g.get("snapshot") or {}), []),     # the newest version
                          key=lambda k: -int(choices[k]["provenance"]["source_version"] or 0))     # first (UI review)
            source = next((k for k in same if str(choices[k]["provenance"]["source_config"])
                           == str(prov.get("source_config"))), same[0] if same else None)
        if source is None:
            return None, t('Group {g_key!r} comes from a version you cannot read here.', g_key=g['key'])
        model["groups"].append({"key": g["key"], "source": source, **({"subject": g["subject"]} if g.get("subject") else {}),
                                **({"chart": "set"} if g.get("chart") == "set" else {})})
    if doc.get("market_context"):
        return None, t("This Set has market context items, which the editor cannot show yet.")
    for m in doc.get("standalone") or []:
        ref = m["ref"]
        if not fields.described(f"{ref['id']}@{ref['version']}") or m["role"] not in ("condition", "context"):
            return None, f"{m['key']} cannot be shown in the editor yet."
        model["standalone"].append({"key": m["key"], "id": ref["id"], "version": ref["version"],
                                    "timeframe": ref["timeframe"], "role": m["role"],
                                    **({"params": dict(ref["params"])} if ref.get("params") else {}),
                                    **({"subject": m["subject"]} if m.get("subject") else {})})
    rule = (doc.get("decision") or {}).get("rule")
    if rule:
        items = rule["all"] if "all" in rule else [rule]
        for item in items:
            if "sequence" in item:
                q = item["sequence"]
                parts = {}
                for part in SEQ_PARTS:
                    sub = q.get(part)
                    preds = [] if sub is None else sub["all"] if "all" in sub else [sub]
                    parts[part] = [_line(p) for p in preds]
                    if None in parts[part]:
                        return None, t("The decision is more complex than the editor can show yet.")
                model["lines"].append({"seq": {**parts, "within": q["within"]}})
            elif "any" in item:
                inner = [_line(p) for p in item["any"]]
                if None in inner:
                    return None, t("The decision is more complex than the editor can show yet.")
                model["lines"].append({"any": inner})
            elif "not" in item and isinstance(item["not"], dict) and "any" in item["not"]:
                inner = [_line(p) for p in item["not"]["any"]]
                if None in inner:
                    return None, t("The decision is more complex than the editor can show yet.")
                model["lines"].append({"none": inner})
            else:
                line = _line(item)
                if line is None:
                    return None, t("The decision is more complex than the editor can show yet.")
                model["lines"].append(line)
    return model, None


def decision_words(rule, doc: dict) -> str:
    """A Set's rule in plain words, from the Set document itself (About this Set, 19 Dec 2026): Group names and
    their label names, single signals as the editor says them."""
    groups = {g["key"]: g.get("snapshot") or {} for g in doc.get("groups") or []}
    members = {m["key"]: {"id": m["ref"]["id"], "version": m["ref"].get("version", 1),
                          "timeframe": m["ref"].get("timeframe"), "label": m.get("label")}
               for m in doc.get("standalone") or []}

    def label_of(g, x):
        spec = groups.get(g, {}).get("outcomes") or {}
        names = {r["id"]: r["label"] for r in spec.get("rules") or []}
        if spec.get("otherwise"):
            names[spec["otherwise"]["id"]] = spec["otherwise"]["label"]
        return names.get(x, x)

    def gname(g):
        return re.sub(r"\s*\(with labels\)", "", groups.get(g, {}).get("name") or g)

    def w(r):
        if "sequence" in r:
            q = r["sequence"]
            return (t("{a}, then within {n} daily closes {b}", a=w(q["first"]), n=q["within"], b=w(q["then"]))
                    + (t(" (unless {c})", c=w(q["cancel"])) if q.get("cancel") else ""))
        if "all" in r:
            return t(" and ").join(w(x) for x in r["all"])
        if "any" in r:
            parts = [w(x) for x in r["any"]]
            return parts[0] if len(parts) == 1 else t("any of: {list}", list="; ".join(parts))
        if "not" in r:
            inner = r["not"]
            if "any" in inner and len(inner["any"]) == 1:
                inner = inner["any"][0]
            if "group" in inner and "outcome" in inner and "eq" in inner["outcome"]:
                return t("{g} is not {v}", g=gname(inner["group"]), v=label_of(inner["group"], inner["outcome"]["eq"]))
            clause = le._clause({"not": inner}) if "member" in inner else None
            if clause:
                return le._clause_text(clause, members)
            return t("not ({x})", x=w(inner))
        if "group" in r and "outcome" in r:
            o = r["outcome"]
            if "in" in o:
                return t("{g} is {v}", g=gname(r["group"]), v=t(" or ").join(label_of(r["group"], x) for x in o["in"]))
            return t("{g} is {v}", g=gname(r["group"]), v=label_of(r["group"], o.get("eq")))
        if "group" in r:
            return decision.rule_text(r)
        clause = le._clause(r)
        return le._clause_text(clause, members) if clause else decision.rule_text(r)
    return w(rule) if rule else ""
