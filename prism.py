"""
Prism, the market scanner (docs/design/lattice_prism.md §5.1): Run now.

Runs one Set that has a decision on a list of assets, now (live, confirmed candles) or at one past moment (display
reconstruction), and turns each Set result into one row: each decision line's reading, the answer, how sure, the
decisive reason, and how much data was available.

Display only. Nothing is saved, exported or turned into a statistic (point_in_time.md §6, §8). Scheduled scans,
alerts and history are later stages.
"""

from __future__ import annotations

import copy

import pandas as pd

import group_library
import signal_groups as sg

MAX_ASSETS = 40
LIVE_WORKERS = 8           # assets checked side by side by ▶ Run now
ANSWER_TEXT = {"yes": "Yes", "no": "No", "unknown": "Unknown"}
ANSWER_ICON = {"yes": "✅", "no": "⛔", "unknown": "❔"}
VALUE_ICON = {"true": "✓", "false": "✗", "unknown": "?", "not used here": "–"}


# ----------------------------------------------------------------------------------------------- demo Sets
# Admin demos for stage 2 (design §8): the starters have no outcome labels, so these copies add them. They are new
# documents built in code, not starters, and nothing else reads them.

LABELS = {
    "starter:trend": [("bullish", "Bullish", {"score": {"gte": 0.3}}), ("bearish", "Bearish", {"score": {"lte": -0.3}}),
                      ("neutral", "Neutral")],
    "starter:flow": [("bullish", "Buying", {"score": {"gte": 0.3}}), ("bearish", "Selling", {"score": {"lte": -0.3}}),
                     ("neutral", "Neutral")],
    "starter:stretch": [("stretched_up", "Stretched up", {"score": {"gte": 0.5}}),
                        ("stretched_down", "Stretched down", {"score": {"lte": -0.5}}), ("normal", "Normal")],
}


def labelled_starter(alias: str) -> dict:
    doc = copy.deepcopy(sg.starter(alias))
    *rules, (other_id, other_label) = LABELS[alias]
    doc["name"] = f"{doc['name']} (with labels)"
    doc["outcomes"] = {"version": 1, "rules": [{"id": i, "label": label, "when": when} for i, label, when in rules],
                       "otherwise": {"id": other_id, "label": other_label}}
    return doc


def _group(key: str, alias: str) -> dict:
    body = labelled_starter(alias)
    return {"key": key, "snapshot": body,
            "provenance": {"source_config": alias, "note": "demo: the starter with outcome labels, built in code",
                           "content_sha256": sg.content_sha256(body)}}


def demo_sets() -> dict[str, dict]:
    """MarketNavi's provided Sets (19 Dec 2026, settings model, approved): the 19 stored Sets of provided.py. They
    carry chart and direction settings: settle one (signal_groups.settle_set) before evaluating it."""
    import provided
    return provided.sets()


def legacy_sets() -> dict[str, dict]:
    """The 72 provided Sets before the settings model: archived (copyable, marked untested), and the keys their old
    "what followed" figures are filed under. Never offered as provided."""
    base = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": []}
    agree = {**base, "name": "Trend and Flow agree (demo)",
             "purpose": "Both the daily Trend and Flow readings are bullish.",
             "groups": [_group("trend", "starter:trend"), _group("flow", "starter:flow")], "standalone": [],
             "decision": {"version": 1, "rule": {"all": [{"group": "trend", "outcome": {"eq": "bullish"}},
                                                         {"group": "flow", "outcome": {"eq": "bullish"}}]}}}
    entry = {**base, "name": "Trend up, not overstretched (demo)",
             "purpose": "A bullish daily Trend that is not stretched up, while news sentiment is not clearly negative.",
             "groups": [_group("trend", "starter:trend"), _group("stretch", "starter:stretch")],
             "standalone": [{"key": "mood", "label": "Asset sentiment", "role": "condition",
                             "ref": {"id": "sentiment.asset", "version": 1, "timeframe": "1D", "params": {}}}],
             "decision": {"version": 1, "rule": {"all": [
                 {"group": "trend", "outcome": {"eq": "bullish"}},
                 {"not": {"group": "stretch", "outcome": {"eq": "stretched_up"}}},
                 {"member": "mood", "field": "score", "gte": -20}]}}}
    return {"demo:agree": agree, "demo:entry": entry, **against_trend_sets(), **library_sets()}


AGAINST_LEVEL = 0.3     # the dashboard's level for a pullback or rally inside a trend (signals_v2 against_trend_level)


def against_trend_sets() -> dict[str, dict]:
    """Pullback in an uptrend / Rally in a downtrend: the Trend and the Stretch pointing opposite ways, each at least
    0.3 (30) from zero. The asset card's note reads these Sets (group_readings.score)."""
    base = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": [], "standalone": []}
    groups = [_group("trend", "starter:trend"), _group("stretch", "starter:stretch")]
    pullback = {**base, "name": "Pullback in an uptrend",
                "purpose": "The daily Trend is up (at least +30) while the Stretch has pulled back (−30 or lower).",
                "groups": groups, "decision": {"version": 1, "rule": {"all": [
                    {"group": "trend", "score": {"gte": AGAINST_LEVEL}},
                    {"group": "stretch", "score": {"lte": -AGAINST_LEVEL}}]}}}
    rally = {**base, "name": "Rally in a downtrend",
             "purpose": "The daily Trend is down (−30 or lower) while the Stretch has bounced (at least +30).",
             "groups": copy.deepcopy(groups), "decision": {"version": 1, "rule": {"all": [
                 {"group": "trend", "score": {"lte": -AGAINST_LEVEL}},
                 {"group": "stretch", "score": {"gte": AGAINST_LEVEL}}]}}}
    return {"demo:pullback": pullback, "demo:rally": rally}


# ----------------------------------------------------------------------------------------------- one row per asset

def _missing(result: dict) -> list[str]:
    """What was unavailable, in plain words (live results have no completeness block)."""
    out = []
    for g in result.get("groups") or []:
        r = g["result"]
        if r.get("status") in ("invalid", "unsupported"):
            out.append(f"{g['key']} (could not be evaluated)")
            continue
        for m in r.get("members") or []:
            if (m.get("signal") or {}).get("status") not in ("ok", "skipped") and m.get("role") != "context":
                out.append(f"{g['key']}: {m.get('label') or m['key']}")
    for s in result.get("standalone") or []:
        if (s.get("signal") or {}).get("status") not in ("ok", "skipped") and s.get("role") != "context":
            out.append(s.get("label") or s["key"])
    return out


def _availability(result: dict) -> tuple[str, str]:
    """(label, detail)."""
    completeness = result.get("completeness")
    if completeness:
        label = str(completeness.get("label") or "?")
        parts = [f"{m['item']}: {m['reason']}" for m in completeness.get("missing_items") or []]
        parts += [f"{k}: {v}" for k, v in (completeness.get("groups") or {}).items() if v and v != "complete"]
        parts += list(completeness.get("limitations") or [])
        return label.capitalize(), "; ".join(parts)
    missing = _missing(result)
    return ("Partial", "Missing: " + ", ".join(missing)) if missing else ("Complete", "All readings available")


def _line_text(line: dict) -> str:
    reading = line.get("reading")
    return line["text"] + (f" (reading: {reading})" if reading not in (None, "") else "")


def reason(decision: dict, missing: list[str]) -> tuple[str, str]:
    """(how sure, the decisive reason in plain words)."""
    answer = decision["answer"]
    decisive = [_line_text(d) for d in decision["decisive"]]
    if answer == "yes":
        return "Definite", "Every line holds."
    if answer == "no":
        text = "Fails on " + "; ".join(decisive) + "."
        if missing:
            text += " Missing " + ", ".join(missing) + " could not change this."
        return "Definite", text
    return "Undecided", "Depends on " + "; ".join(decisive) + ", which could not be decided."


def part_names(doc: dict) -> dict:
    """A Set's part keys -> their plain names, so a reason reads "Trend outcome is bullish", not "trend …" (QA)."""
    out = {g["key"]: (g.get("snapshot") or {}).get("name") for g in (doc or {}).get("groups") or []}
    out.update({i["key"]: i.get("label") for i in (doc or {}).get("standalone") or []})
    return {k: v for k, v in out.items() if v}


def _named(text: str, names: dict | None) -> str:
    for key, name in sorted((names or {}).items(), key=lambda kv: -len(kv[0])):
        if text.startswith(key + " ") or text.startswith(key + "."):
            return name + text[len(key):]
    return text


def row(asset_name: str, result: dict, path: str, names: dict | None = None) -> dict:
    """One results-table row from a Set result."""
    if result.get("status") != "ok" or "decision" not in result:
        problem = result.get("reason") or "; ".join(result.get("errors") or []) or result.get("status") or "error"
        return {"asset": asset_name, "answer": "unknown", "how_sure": "Undecided", "reason": f"Not evaluated: {problem}",
                "available": "—", "available_detail": "", "lines": {}, "path": path}
    decision = result["decision"]
    available, detail = _availability(result)
    if names:
        decision = {**decision, "decisive": [{**d, "text": _named(d.get("text", ""), names)} for d in decision["decisive"]]}
    how_sure, text = reason(decision, _missing(result))
    lines = {l["path"]: f"{VALUE_ICON.get(l['value'], '?')} {l['reading'] if l['reading'] is not None else 'missing'}"
             for l in decision["lines"]}
    out = {"asset": asset_name, "answer": decision["answer"], "how_sure": how_sure, "reason": text,
           "available": available, "available_detail": detail, "lines": lines, "path": path}
    armed = [q for q in decision.get("sequences") or [] if q["state"] == "armed"]
    if armed and decision["answer"] != "yes":     # A seen, B can still come in time: not a match, shown beside it
        out["armed"] = {"left": min(q["left"] for q in armed), "text": "; ".join(q["text"] for q in armed)}
    return out


def columns(doc: dict) -> list[tuple[str, str]]:
    """(line path, header) for each decision line, in the rule's order, worded as the decision words them."""
    return list(_walk(doc["decision"]["rule"], "decision.rule"))


def _walk(rule: dict, path: str):
    from signal_groups.decision import _choice_text, _num_text, rule_text

    if "sequence" in rule:
        yield path, rule_text(rule)
        return
    for combo in ("all", "any"):
        if combo in rule:
            for i, sub in enumerate(rule[combo]):
                yield from _walk(sub, f"{path}.{combo}[{i}]")
            return
    if "not" in rule:
        for p, text in _walk(rule["not"], f"{path}.not"):
            yield p, "NOT " + text
        return
    if "group" in rule:
        g = rule["group"]
        if "outcome" in rule:
            yield path, f"{g} outcome {_choice_text(rule['outcome'])}"
        elif "score" in rule:
            yield path, f"{g} score {_num_text(rule['score'])}"
        elif "condition" in rule:
            yield path, f"{g} condition {rule['condition']} {_choice_text(rule['state'])}"
        else:
            yield path, f"{g} status {_choice_text(rule['status'])}"
    else:
        field = f".{rule['field']}" if rule.get("field") else ""
        yield path, f"{rule['member']}{field} " + ("has a matching event" if "events" in rule else _num_text(rule))


# ----------------------------------------------------------------------------------------------- running

def steps_needed(doc: dict) -> int:
    """Replay time steps one run of `doc` may need: 1, or for a sequence its earlier closes too (coins and shares
    close at different times, so up to two sets of them)."""
    from signal_groups import sequence

    n = sequence.longest(doc.get("decision") if isinstance(doc, dict) else None)
    short = ((doc or {}).get("direction") or {}).get("short") if isinstance(doc, dict) else None
    if short:                                   # an explicit short rule may look back further (code review)
        n = max(n or 0, sequence.longest({"version": 1, "rule": short}) or 0) or n
    return 1 + 2 * (n + 1) if n else 1


def _cutoff(run, kind: str, asset_id: str, day) -> pd.Timestamp:
    """When the daily candle of `asset_id` starting `day` closed, from the run's own candles."""
    history = run.history(kind, asset_id, "1D")
    pos = history.raw.index.get_indexer([pd.Timestamp(day).tz_convert("UTC") if pd.Timestamp(day).tzinfo
                                         else pd.Timestamp(day).tz_localize("UTC")])[0]
    if pos < 0:
        raise ValueError(f"No daily candle starting {day} in this data.")
    return pd.Timestamp(int(history.ends[pos]), tz="UTC")


def earlier_from(run, kind: str, asset_id: str):
    """earlier(day) for evaluate_set: the asset (and its pinned lines) reconstructed at an earlier daily close."""
    def earlier(day):
        t = _cutoff(run, kind, asset_id, day)
        return run.context(kind, asset_id, t), (lambda k, i: run.context(k, i, t))
    return earlier


def asset_market(kind: str, asset_id: str) -> str:
    """crypto, equity, commodity or forex for an asset, as the signals name them."""
    from types import SimpleNamespace
    from signal_library.signals_trend import _market
    return _market(SimpleNamespace(kind=kind, asset_id=asset_id))


DIRECTION_WORDS = ("long", "short", "both")


def combine(doc: dict, long_row: dict, short_row: dict) -> dict:
    """One Radar cell for direction Both (19 Dec 2026, approved): ▲ Yes / ▼ Yes / No / ? / ▲▼. "Tight range" when a
    Set says so for both at once (B6); a filter's answer per direction; each side's row kept for the tap-through."""
    a, b = long_row["answer"], short_row["answer"]
    display = doc.get("display") or {}
    if a == "not_offered" and b == "not_offered":         # never a silent No (code review, 19 Dec 2026)
        return {**long_row, "long": long_row, "short": short_row}
    if display.get("filter"):
        answer = "per_direction"
    elif a == "yes" and b == "yes":
        answer = display.get("both_yes", "both")
    elif a == "yes":
        answer = "long"
    elif b == "yes":
        answer = "short"
    elif "unknown" in (a, b):
        answer = "unknown"
    else:
        answer = "no"
    base = {k: v for k, v in long_row.items() if k in ("asset", "kind", "id", "path")}
    return {**base, "answer": answer, "long": long_row, "short": short_row,
            "reason": f"▲ {long_row['reason']} ▼ {short_row['reason']}",
            "how_sure": long_row["how_sure"] if long_row["how_sure"] == short_row["how_sure"] else "Undecided",
            "available": long_row.get("available"), "available_detail": long_row.get("available_detail"),
            "lines": {}}


def run_now(doc: dict, assets: list[tuple[str, str, str]], *, live_context, market_context=None,
            replay=None, progress=None, earlier_run=None, chart: str | None = None, direction: str = "long") -> list[dict]:
    """Evaluate `doc` on each (kind, id, name). Live when `replay` is None; otherwise `replay` is
    (ReplayRun, as_of) and each asset is reconstructed at that moment (one replay step for all assets).
    Sequences read earlier closes as reconstructions: from the replay's run, or in live mode from `earlier_run`
    (without one, a live sequence is undecided).

    A stored Set with settings (docs/design/settings_model.md) is settled per asset for `chart` and `direction`
    (long, short or both); a choice it doesn't offer for an asset's market gives that asset a "not offered" row with
    the reason. Both runs each side and combines them per asset."""
    if not sg.scannable(doc):
        raise ValueError("This Set has no decision, so Radar cannot scan it. Add a decision first.")
    if direction not in DIRECTION_WORDS:
        raise ValueError(f"Unknown direction {direction!r}.")
    if len(assets) > MAX_ASSETS:
        raise ValueError(f"At most {MAX_ASSETS} assets per run.")
    from signal_groups import settings as st
    if not st.has_settings(doc, "set"):
        if direction != "long" and st.direction_mode(doc) == "fixed":
            raise ValueError("This Set has one rule only, so it runs as written (choose Long).")
        errors = sg.validate_set(doc)
        if errors:
            raise ValueError("This Set is not valid: " + "; ".join(errors[:3]))
    else:
        errors = sg.validate_stored_set(doc)
        if errors:
            raise ValueError("This Set is not valid: " + "; ".join(errors[:3]))
        if direction == "both" and st.direction_mode(doc) == "none":
            direction = "long"                      # a filter reads the same both ways: one answer
        if direction == "both":
            if live_context is not None:          # one context per asset for both sides (code review, 19 Dec 2026)
                made, inner = {}, live_context

                def live_context(kind, asset_id, _made=made, _inner=inner):
                    if (kind, asset_id) not in _made:
                        _made[(kind, asset_id)] = _inner(kind, asset_id)
                    return _made[(kind, asset_id)]
            kw = dict(live_context=live_context, market_context=market_context, replay=replay, progress=None,
                      earlier_run=earlier_run, chart=chart)
            longs = run_now(doc, assets, direction="long", **kw)
            shorts = run_now(doc, assets, direction="short", **kw)
            rows = [combine(doc, a, b) for a, b in zip(longs, shorts)]
            if progress:
                progress(len(assets), len(assets))
            return rows
        plain, refused = {}, {}
        for kind, asset_id, _name in assets:
            market = asset_market(kind, asset_id)
            if market in plain or market in refused:
                continue
            import market_fit
            why = market_fit.misfit(doc, market)       # a Set that can't read this market: Not offered, with why (QA)
            if why:
                refused[market] = why
                continue
            try:
                plain[market] = st.settle_set(doc, chart, direction, market)
            except st.SettleError as e:
                refused[market] = e.words()
        out = [None] * len(assets)
        groups: dict = {}
        for i, (kind, asset_id, name) in enumerate(assets):
            market = asset_market(kind, asset_id)
            if market in refused:
                out[i] = {"asset": name, "answer": "not_offered", "how_sure": "—", "reason": refused[market],
                          "available": "—", "available_detail": "", "lines": {}, "path": "Not offered",
                          "kind": kind, "id": asset_id}
            else:
                groups.setdefault(market, []).append(i)
        for market, idx in groups.items():
            rows = run_now(plain[market], [assets[i] for i in idx], live_context=live_context,
                           market_context=market_context, replay=replay, earlier_run=earlier_run)
            for i, r in zip(idx, rows):
                out[i] = r
        if progress:
            progress(len(assets), len(assets))
        return out
    if replay is None and len(assets) > 1:
        # Live: each asset fetches its own candles and readings, so they are checked side by side (10 Dec 2026: one
        # after another, ▶ on 40 assets took over four minutes). Answers come back in the assets' order.
        from concurrent.futures import ThreadPoolExecutor

        done = [0]

        def one(item):
            kind, asset_id, name = item
            try:
                result = sg.evaluate_set(doc, live_context(kind, asset_id), market_context=market_context,
                                         subject_context=live_context,
                                         earlier=earlier_from(earlier_run, kind, asset_id) if earlier_run else None)
            except Exception as exc:   # one asset's failure is reported for that asset only
                result = {"status": "unsupported", "reason": str(exc)[:200]}
            done[0] += 1
            if progress:
                progress(done[0], len(assets))
            return {**row(name, result, "Live", part_names(doc)), "kind": kind, "id": asset_id}

        with ThreadPoolExecutor(max_workers=LIVE_WORKERS) as pool:
            return list(pool.map(one, assets))
    rows = []
    for n, (kind, asset_id, name) in enumerate(assets):
        if replay is None:
            result = sg.evaluate_set(doc, live_context(kind, asset_id), market_context=market_context,
                                     subject_context=live_context,        # E4: a fixed asset, read live too
                                     earlier=earlier_from(earlier_run, kind, asset_id) if earlier_run else None)
            path = "Live"
        else:
            run, as_of = replay
            try:
                ctx = run.context(kind, asset_id, as_of)
                result = sg.evaluate_set(doc, ctx, data_mode="point_in_time",
                                         market_context=lambda scope: run.context("market", scope.split(":", 1)[1], as_of),
                                         subject_context=lambda k, i: run.context(k, i, as_of),   # same moment T
                                         earlier=earlier_from(run, kind, asset_id))
            except Exception as exc:   # a refused reconstruction is reported for that asset only
                result = {"status": "unsupported", "reason": str(exc)[:200]}
            path = f"Reconstruction as of {pd.Timestamp(as_of).strftime('%d %b %Y %H:%M')} UTC"
        rows.append({**row(name, result, path, part_names(doc)), "kind": kind, "id": asset_id})
        if progress:
            progress(n + 1, len(assets))
    return rows


def table(doc: dict, rows: list[dict]) -> pd.DataFrame:
    heads = columns(doc)
    records = []
    for r in rows:
        rec = {"Asset": r["asset"]}
        for path, head in heads:
            rec[head] = r["lines"].get(path, "—")
        rec["Answer"] = f"{ANSWER_ICON[r['answer']]} {ANSWER_TEXT[r['answer']]}"
        rec["How sure"] = r["how_sure"]
        rec["Why"] = r["reason"]
        rec["Data available"] = r["available"] + (f" ({r['available_detail']})"
                                                  if r["available"] not in ("Complete", "—") and r["available_detail"] else "")
        records.append(rec)
    return pd.DataFrame(records)


# ----------------------------------------------------------------------------------------------- the provided library
# Stage A of the agreed plan (docs/design/provided_library.md): Sets built only from existing signals and Groups.
# Descriptions, not forecasts: none has been tested for what follows a Yes.

def _item(key: str, label: str, signal: str, timeframe: str = "1D", **params) -> dict:
    return {"key": key, "label": label, "role": "condition",
            "ref": {"id": signal, "version": 1, "timeframe": timeframe, "params": params}}


def _weekly(alias: str) -> dict:
    """A labelled starter read on weekly candles."""
    doc = labelled_starter(alias)
    doc["name"] = doc["name"].replace("(with labels)", "(weekly, with labels)")
    if alias == "starter:trend":
        import group_library
        doc["question"] = group_library.candle_question("weekly")
    for m in doc["members"]:
        m["ref"]["timeframe"] = "1W"
        m["key"] = m["key"] + "_w"
    return doc


def _pinned(key: str, alias: str, kind: str, asset_id: str) -> dict:
    g = _group(key, alias)
    g["subject"] = {"kind": kind, "id": asset_id}
    return g


def _breakout_group() -> dict:
    """Recent structure breaks: +1 when the only breaks in the last 3 daily candles were upward, -1 downward.
    Set rules can't say "within N candles" yet, so the recency lives in this Group's confirmation."""
    return {
        "schema": "angstrom.group/1", "name": "Recent structure break", "lineage_version": 3,
        "question": "Did price close through recent structure in the last 3 daily candles, and which way?",
        "score": {"method": "weighted_mean", "range": [-1, 1], "min_coverage": {"num": 1, "den": 1},
                  "meaning": "+1: only upward breaks recently; -1: only downward; 0: none or both."},
        "members": [{"key": "breaks", "label": "Daily structure breaks", "role": "score", "category": "structure",
                     "ref": {"id": "structure.breaks", "version": 1, "timeframe": "1D", "params": {}},
                     "weight": 1, "when_unavailable": "exclude",
                     "transform": {"kind": "events", "version": 1, "up_kinds": ["BOS", "CHoCH", "break"],
                                   "down_kinds": ["BOS", "CHoCH", "break"], "within_candles": 3}}],
        "conditions": [{"key": "recent_up", "label": "An upward break in the last 3 daily candles",
                        "kind": "confirmation",
                        "rule": {"member": "breaks", "events": {"direction": "bullish", "within_candles": 3}}}],
        "outcomes": group_library.breakout_labels("breaks", 3),     # 18 Dec 2026: clearer labels
    }


def provided_groups() -> dict[str, tuple[str, dict]]:
    """Every Group a provided Set uses, as a provided Group in the database (starter alias -> (name shown, body)),
    so each provided Set is built only from parts a user can find, look at and copy (sql/2026-11-15_provided_groups.sql,
    written by provided_groups_sql.py). The bodies are exactly what the provided Sets embed."""
    # 19 Dec 2026 (settings model, approved): the 18 Groups with chart settings and label mirrors (provided.py)
    import provided
    return provided.groups()


def legacy_groups() -> dict[str, tuple[str, dict]]:
    """The 24 provided Groups before the settings model (kept for the Sets they built until those retire)."""
    return {
        "starter:trend": ("Trend", labelled_starter("starter:trend")),
        "starter:stretch": ("Stretch", labelled_starter("starter:stretch")),
        "starter:flow": ("Flow", labelled_starter("starter:flow")),
        "starter:trend-weekly": ("Trend (weekly)", _weekly("starter:trend")),
        "starter:breakout": ("Recent structure break", _breakout_group()),
        **_fast_groups(),
        **group_library.new_groups(),     # 18 Dec 2026 (provided Groups v4, approved by Angus)
    }


def _fast_groups() -> dict[str, tuple[str, dict]]:
    """The recency Groups inside the fast funnels' Sets (funnel_templates, 7 Dec 2026): a structure break in the last
    2 four-hour candles, an RSI divergence in the last 3 hourly candles, each way."""
    import funnel_templates as ft

    out = {}
    for signal_id, label, tf, within in (("structure.breaks", "Structure break", "4h", 2),
                                         ("ta.divergence", "RSI divergence", "1h", 3)):
        for direction in ("bullish", "bearish"):
            body = ft._recent_events_group(signal_id, label, tf, direction, within)["snapshot"]
            short = {"ta.divergence": "rsi"}.get(signal_id, signal_id.split('.')[-1])   # aliases kept stable
            alias = f"starter:recent-{short}-{tf}-{direction}"
            out[alias] = (body["name"], body)
    # 18 Dec 2026: the six WaveTrend divergence Groups (13 Dec, group 4) merged into two, labelled 2+ / 1 / None
    for direction in ("long", "short"):
        body = ft.wavetrend_group(direction)["snapshot"]
        word = "bullish" if direction == "long" else "bearish"
        out[f"starter:wavetrend-{word}"] = (body["name"], body)
    return out


def sonar_confluence_sets() -> dict[str, dict]:
    """A beta tester's way of reading the 4-hour chart, written as Sets to test on history (14 Nov 2026): the two Stoch RSI
    curves turn up from oversold (or down from overbought), WaveTrend turned (the big Sonar dot) in the last few candles, the wave points
    the same way, and (long) no yellow-cross warning in the last few candles."""
    base = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": [], "groups": []}
    items = [_item("srsi", "Stoch RSI", "osc.stoch_rsi", "4h"), _item("marks", "Sonar markers", "sonar.markers", "4h"),
             _item("wave", "WaveTrend", "osc.wavetrend", "4h")]
    short_items = [i for i in items if i["key"] != "marks"]      # the short checklist reads no Sonar marker
    return {
        "demo:sonar_long": {
            **base, "name": "Sonar confluence ▲",
            "purpose": "On the 4-hour chart: Stoch RSI turned up from oversold (both curves 20 or under) in the last 2 "
                       "candles, WaveTrend turned up from oversold (the big green Sonar dot) in the last 3, the wave is rising, and no yellow "
                       "cross in the last 3. A 4-hour checklist, to test on history before trusting it.",
            "standalone": items,
            "decision": {"version": 1, "rule": {"all": [
                {"member": "srsi", "field": "turned_up_from_oversold_ago", "lte": 1},
                {"member": "wave", "field": "turned_up_from_oversold_ago", "lte": 2},
                {"member": "wave", "field": "direction", "eq": "rising"},
                {"member": "marks", "field": "yellow_cross_ago", "gte": 3}]}}},
        "demo:sonar_short": {
            **base, "name": "Sonar confluence ▼",
            "purpose": "On the 4-hour chart: Stoch RSI turned down from overbought (both curves 80 or over) in the last "
                       "2 candles, WaveTrend turned down from overbought (the big red Sonar dot) in the last 3, and the wave is falling. The mirror "
                       "of Sonar confluence ▲.",
            "standalone": short_items,
            "decision": {"version": 1, "rule": {"all": [
                {"member": "srsi", "field": "turned_down_from_overbought_ago", "lte": 1},
                {"member": "wave", "field": "turned_down_from_overbought_ago", "lte": 2},
                {"member": "wave", "field": "direction", "eq": "falling"}]}}},
    }


def driver_sets() -> dict[str, dict]:
    """Commodities and Forex phase 2 (10 Dec 2026): the daily Trend with the driver that matters most for each market
    beside it. The driver signals read nothing for other assets, so these Sets answer only for commodities and pairs."""
    base = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": []}
    trend = lambda: [_group("trend", "starter:trend")]
    up = {"group": "trend", "outcome": {"eq": "bullish"}}
    return {
        "demo:gold_not_crowded": {
            **base, "name": "Gold trend, not crowded",
            "purpose": "The daily Trend is Bullish and speculators are not already crowded long (positioning "
                       "+59 or under). Made for gold; it works on any commodity or currency with positioning data.",
            "groups": trend(), "standalone": [_item("pos", "Speculator positioning", "drivers.positioning")],
            "decision": {"version": 1, "rule": {"all": [up, {"member": "pos", "field": "score", "lte": 59}]}}},
        "demo:oil_tight_supply": {
            **base, "name": "Oil trend with tightening supply",
            "purpose": "The daily Trend is Bullish and US stocks are below their 5-year normal for the week (a "
                       "reading of +20 or more). Crude oil, Brent, gasoline and natural gas only.",
            "groups": trend(), "standalone": [_item("stocks", "Stocks against normal", "drivers.stocks")],
            "decision": {"version": 1, "rule": {"all": [up, {"member": "stocks", "field": "score", "gte": 20}]}}},
        "demo:fx_rates_behind": {
            **base, "name": "Forex trend with the rates behind it",
            "purpose": "The daily Trend is Bullish and the interest-rate gap has moved in the pair's favour over 3 "
                       "months (+20 or more). Currency pairs only.",
            "groups": trend(), "standalone": [_item("gap", "Rate gap trend", "drivers.rate_gap")],
            "decision": {"version": 1, "rule": {"all": [up, {"member": "gap", "field": "score", "gte": 20}]}}},
    }


def library_sets() -> dict[str, dict]:
    base = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": []}
    weekly = _weekly("starter:trend")
    out = {
        "demo:alignment": {
            **base, "name": "Trend alignment",
            "purpose": "The daily and the weekly Trend are both Bullish: the shorter and the longer view agree.",
            "groups": [_group("trend", "starter:trend"),
                       {"key": "trend_w", "snapshot": weekly,
                        "provenance": {"source_config": "starter:trend", "note": "the Trend starter on weekly candles",
                                       "content_sha256": sg.content_sha256(weekly)}}],
            "standalone": [],
            "decision": {"version": 1, "rule": {"all": [{"group": "trend", "outcome": {"eq": "bullish"}},
                                                        {"group": "trend_w", "outcome": {"eq": "bullish"}}]}}},
        "demo:breakout": {
            **base, "name": "Breakout with volume",
            "purpose": "Price closed through recent structure upwards in the last 3 daily candles, and the latest "
                       "candle traded at least 1.5 times its usual volume.",
            "groups": [{"key": "breakout", "snapshot": _breakout_group(),
                        "provenance": {"source_config": "provided", "note": "a recent upward structure break",
                                       "content_sha256": sg.content_sha256(_breakout_group())}}],
            "standalone": [_item("volume", "Relative volume", "volume.relative")],
            "decision": {"version": 1, "rule": {"all": [
                {"group": "breakout", "condition": "recent_up", "state": {"eq": "met"}},
                {"member": "volume", "gte": 1.5}]}}},
        "demo:squeeze": {
            **base, "name": "Volatility squeeze",
            "purpose": "The Bollinger bands are narrower than on 80% of the last 252 daily candles: unusually "
                       "quiet trading. It says nothing about which way a later move would go.",
            "groups": [],
            "standalone": [_item("bands", "Bollinger Bands", "bollinger.position")],
            "decision": {"version": 1, "rule": {"member": "bands", "field": "bands", "eq": "compressed"}}},
        "demo:range_low": {
            **base, "name": "Oversold in a range",
            "purpose": "The market is ranging (no clear trend), and RSI is 30 or lower or Stochastic %K is 20 or "
                       "lower: price is near the bottom of its recent swings.",
            "groups": [],
            "standalone": [_item("regime", "Regime (ADX)", "regime.state"),
                           _item("rsi", "RSI (14)", "rsi.level"), _item("stoch", "Stochastic %K", "stochastic.level")],
            "decision": {"version": 1, "rule": {"all": [
                {"member": "regime", "field": "state", "eq": "ranging"},
                {"any": [{"member": "rsi", "field": "rsi", "lte": 30},
                         {"member": "stoch", "field": "k", "lte": 20}]}]}}},
        "demo:near_support": {
            **base, "name": "Near support in a range",
            "purpose": "The market is ranging, and the nearest support zone is within half a typical daily range "
                       "of price.",
            "groups": [],
            "standalone": [_item("regime", "Regime (ADX)", "regime.state"),
                           _item("zones", "Support and resistance", "levels.zones")],
            "decision": {"version": 1, "rule": {"all": [
                {"member": "regime", "field": "state", "eq": "ranging"},
                {"member": "zones", "field": "support.0.touches", "exists": True},   # no support zone below: No
                {"member": "zones", "field": "support.0.distance_atr", "lte": 0.5}]}}},
        "demo:btc_filter": {
            **base, "name": "Bitcoin trend filter",
            "purpose": "Bitcoin's own daily Trend is Bullish, whatever asset is scanned. Copy it into your own Sets "
                       "as a market filter.",
            "groups": [_pinned("btc_trend", "starter:trend", "crypto", "bitcoin")], "standalone": [],
            "decision": {"version": 1, "rule": {"group": "btc_trend", "outcome": {"eq": "bullish"}}}},
        "demo:overextended": {
            **base, "name": "Overextended",
            "purpose": "The Stretch is +50 or more: price has run far up within its recent range. A caution "
                       "against chasing, not a signal to sell.",
            "groups": [_group("stretch", "starter:stretch")], "standalone": [],
            "decision": {"version": 1, "rule": {"group": "stretch", "outcome": {"eq": "stretched_up"}}}},
    }
    out.update(driver_sets())
    out.update(sonar_confluence_sets())
    import funnel_templates                     # the ready-made funnels' stage Sets (EMA trends, 1-hour entry)

    out.update(funnel_templates.library())
    return out
