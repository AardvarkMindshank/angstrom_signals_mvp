"""HTML pieces for the Trend, Stretch and Flow readings in the app: table cells, the asset card, the breakdown and the explainer.

Pure functions (no Streamlit), so they can be tested anywhere. Colours come from score_colours.reading_tone,
the same five colours the site already uses. Every number shown is on -100..+100: positive means up
(above the longer averages, stretched up, volume backing rises). These are descriptions, not forecasts.
"""

from __future__ import annotations

from i18n import mark, t

import html

import group_readings as gr
import signals_v2 as v2
from score_colours import reading_tone

from ta_core import keep

BADGES = {
    "unvalidated": ("Not validated", "#6b7280", "#f3f4f6",
                    "Describes the market. Not shown to predict price moves."),
    "validated_size": ("Tested: size only", "#1e40af", "#dbeafe",
                       "Tested once on held-back data: a guide to how big moves may be, never their direction."),
}


def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def signed(value) -> str:
    """A reading as +62 / -5. Accepts floats too (a table column with a missing value turns ints into floats)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if number != number:
        return "—"
    return f"{int(round(number)):+d}"


def change_since(frame, days: int):
    """% change from the last close on or before `days` calendar days before the latest bar, to the latest close.
    None without dates or enough history."""
    try:
        close = frame["close"].dropna()
        idx = close.index
        if not hasattr(idx[-1], "date"):
            return None
        cut = idx[-1] - __import__("pandas").Timedelta(days=days)
        before = close[idx <= cut]
        if before.empty:
            return None
        a, b = float(before.iloc[-1]), float(close.iloc[-1])
        return (b / a - 1) * 100 if a else None
    except Exception:
        return None


def closes_since(frame, days: int) -> list[float]:
    """The closes of the last `days` calendar days (oldest first), for a price line that covers what its title says."""
    try:
        close = frame["close"].dropna()
        idx = close.index
        if not hasattr(idx[-1], "date"):
            return [float(x) for x in close.tolist()[-days:]]
        return [float(x) for x in close[idx >= idx[-1] - __import__("pandas").Timedelta(days=days)].tolist()]
    except Exception:
        return []


def row_fields(frame, kind: str, now=None) -> dict:
    """Everything a watchlist row needs: the v2 readings (last finished bar) and the live display figures
    (price, today's move, RSI and so on from the latest row, as before)."""
    result = gr.score(frame, kind, now)
    out = dict(gr.flat_fields(result))
    out["signals"] = result
    out["label"] = "" if result.get("status") == "ok" else "No data"
    out["reasons"] = [] if result.get("status") == "ok" else [result.get("message") or t("Not enough data yet")]
    trend = (result.get("clusters") or {}).get("trend") or {}
    out["trend_parts"] = {v2.COMPONENT_NAMES[k]: info.get("percent")
                          for k, info in (trend.get("components") or {}).items() if info.get("percent") is not None}
    if frame is None or len(frame) == 0:
        return out
    last = frame.iloc[-1]

    def num(name, digits):
        value = v2._num(last.get(name)) if name else None
        return None if value is None else round(value, digits)

    close = v2._num(last.get("close"))      # unrounded: a coin worth a fraction of a cent keeps its figures (H4)
    if close is not None:
        out["latest_price"] = (round(close, 4) if close >= 0.01 else keep(close, 6)) if close < 1 else round(close, 2)
    for name in ("change_1d", "change_7d", "change_30d", "rsi"):
        out[name] = num(name, 1)
    # Crypto's day is the last 24 hours to the latest price (11 Dec 2026; binance_data.day_tickers): "p24" is the price
    # 24 hours before. The certified scoring keeps its own daily change; only the shown figure differs.
    p24 = num("p24", 10)
    if close is not None and p24:
        out["change_1d"] = round((close / p24 - 1) * 100, 1)
        out["change_1d_span"] = "24h"
    # The week and month shown are calendar ones (23 Nov 2026): the readings' own 7- and 30-bar changes count trading
    # days for shares (about 9 and 42 calendar days), so the table works these out by date instead.
    for name, days in (("change_7d", 7), ("change_30d", 30)):
        got = change_since(frame, days)
        if got is not None:
            out[name] = round(got, 1)
    out["adx"] = num("adx", 1)
    out["volume_ratio"] = num("volume_ratio", 2)
    atr = num("atr", 10)
    out["atr_pct"] = round(atr / close * 100, 2) if atr and close else None
    upper, lower = v2._col(frame, "BBU_"), v2._col(frame, "BBL_")
    up, low = num(upper, 10), num(lower, 10)
    out["bb_position"] = round((close - low) / (up - low), 2) if None not in (up, low, close) and up > low else None
    return out


def mini_bar(value, width: int = 64) -> str:
    """A small bar centred on zero: fills right for positive, left for negative."""
    if value is None:
        return (f"<span style='display:inline-block;width:{width}px;height:8px;border-radius:4px;"
                "background:var(--ang-track, #e5e7eb);vertical-align:middle;'></span>")
    half = width // 2
    size = max(1, min(half, round(abs(value) / 100 * half)))
    colour = reading_tone(value)[3]
    left = half if value >= 0 else half - size
    return (
        f"<span style='position:relative;display:inline-block;width:{width}px;height:8px;border-radius:4px;"
        "background:var(--ang-track, #e5e7eb);vertical-align:middle;overflow:hidden;'>"
        f"<span style='position:absolute;left:{left}px;width:{size}px;top:0;bottom:0;background:{colour};'></span>"
        f"<span style='position:absolute;left:{half - 1}px;width:2px;top:0;bottom:0;background:var(--ang-muted, #9ca3af);"
        "opacity:0.5;'></span></span>"
    )


def number_badge(value) -> str:
    fg, bg, _arrow, _bar = reading_tone(value)
    return (f"<span style='display:inline-block;min-width:40px;text-align:center;background:{bg};color:{fg};"
            f"border-radius:4px;padding:2px 6px;font-weight:600;line-height:1;'>{signed(value)}</span>")


STRETCH_NOTE = (" Stretch means extended versus its recent range: stretched up is not a reason to sell, and stretched down "
                "is not a reason to buy; strong trends can stay stretched for a long time.")


def cluster_hint(key: str, cluster: dict | None) -> str:
    spec = v2.CLUSTERS[key]
    if not cluster or cluster.get("value") is None:
        return f"{spec['name']}: not enough data. {spec['question']}"
    have, total = cluster.get("coverage") or (0, 0)
    part = t(' Uses {have} of {total} parts.', have=have, total=total) if have < total else ""
    extra = STRETCH_NOTE if key == "stretch" else ""
    return (t('{spec_name} ({spec_horizon}): {cluster_get_label}. {spec_question}{part}{extra} A description, not a forecast.', spec_name=spec['name'], spec_horizon=spec['horizon'], cluster_get_label=cluster.get('label'), spec_question=spec['question'], part=part, extra=extra))


def table_cell(key: str, row: dict, pick: str | None = None, section: str = "") -> str:
    """One sortable table cell for a cluster: bar plus signed number, with a hover explanation."""
    value = row.get(key)
    cluster = ((row.get("signals") or {}).get("clusters") or {}).get(key)
    sort = "" if value is None else f"{float(value):.4f}"
    inner = f"<span style='display:inline-flex;align-items:center;gap:6px;'>{mini_bar(value)}{number_badge(value)}</span>"
    if pick:
        inner = (f"<button type='button' data-pick='{_esc(pick)}|breakdown|starter:{key}' title='{_esc(cluster_hint(key, cluster))}' "
                 "style='display:block;margin:0;padding:0;border:none;background:transparent;text-align:left;"
                 f"cursor:pointer;font:inherit;color:inherit;'>{inner}</button>")
    else:
        inner = f"<span title='{_esc(cluster_hint(key, cluster))}'>{inner}</span>"
    sec = f" data-sec='{section}'" if section else ""
    return f"<td data-sort='{sort}'{sec} style='padding:10px;white-space:nowrap;'>{inner}</td>"


def header_hint(key: str) -> str:
    spec = v2.CLUSTERS[key]
    return f"{spec['icon']} {spec['name']}: {spec['question']} -100 to +100; positive means up. A description, not a forecast."


def badge(status: str) -> str:
    text, fg, bg, hint = BADGES.get(status, BADGES["unvalidated"])
    return (f"<span title='{_esc(hint)}' style='display:inline-block;padding:1px 7px;border-radius:999px;"
            f"background:{bg};color:{fg};font-size:0.72rem;font-weight:700;white-space:nowrap;'>{_esc(text)}</span>")


def cluster_rows(result: dict) -> str:
    """The three cluster rows for the asset card: icon, name, bar, number, words, evidence badge."""
    rows = []
    for key, spec in v2.CLUSTERS.items():
        c = (result.get("clusters") or {}).get(key) or {}
        rows.append(
            f"<div title='{_esc(cluster_hint(key, c))}' style='display:flex;align-items:center;gap:10px;"
            "padding:6px 0;border-top:1px solid var(--ang-border, #e5e7eb);flex-wrap:wrap;'>"
            f"<span style='width:96px;font-weight:600;'>{spec['icon']} {spec['name']}</span>"
            f"{mini_bar(c.get('percent'), 120)}{number_badge(c.get('percent'))}"
            f"<span style='flex:1 1 140px;'>{_esc(c.get('label') or 'Not enough data')}"
            f"<span class='ang-kicker' style='margin-left:6px;'>{_esc(spec['horizon'])}</span></span>"
            f"{group_tag(c)}{badge(v2.VALIDATION[key]['status'])}</div>"
        )
    return "".join(rows)


def group_tag(cluster: dict) -> str:
    """Which Group produced the reading and how complete its data was, as a small icon with a hover note."""
    group = cluster.get("group") or {}
    if not group:
        return ""
    have, total = (cluster.get("coverage") or [0, 0])[:2]
    icon = "🧩" if group.get("completeness") == "Complete" else "🧩◐"
    hint = (t('Worked out by the starter {group_get_name} Group, which you can copy and change in Canvas. Data: {group_get_completeness_l}, {have} of {total} parts available.', group_get_name=group.get('name'), group_get_completeness_l=group.get('completeness', '').lower(), have=have, total=total))
    return f"<span title='{_esc(hint)}' style='cursor:help;font-size:0.85rem;'>{icon}</span>"


def against_note(result: dict) -> str:
    kind = result.get("against_trend")
    if not kind:
        return ""
    return (f"<div style='margin:8px 0 0;padding:6px 10px;border-radius:6px;background:#fef3c7;color:#92400e;'>"
            f"↩️ {_esc(v2.AGAINST_TREND_TEXT[kind])}</div>")


def context_chips(result: dict) -> str:
    """Non-directional context: never colours anything up or down."""
    ctx = result.get("context") or {}
    chips = []
    vol = ctx.get("volatility") or {}
    if vol.get("atr_pct") is not None:
        pct = vol.get("percentile")
        where = t(", {label} for this asset", label=t(vol.get("label", "")).lower()) if pct is not None else ""
        status = v2.VALIDATION[vol.get("validation", "volatility_crypto")]
        chips.append(_chip("🌊", t("Range {pct:.2f}%", pct=vol["atr_pct"]) + where,
                           t("Typical daily range (ATR%).") + " " + status["note"], status["status"]))
    strength = ctx.get("trend_strength") or {}
    if strength.get("adx") is not None:
        chips.append(_chip("💪", t('Trend strength {strength_label_lower} (ADX {strength_adx:.0f})', strength_label_lower=t(strength['label']).lower(), strength_adx=strength['adx']),
                           t("ADX measures how strongly price is trending, whichever way. It has no direction.")))
    regime = ctx.get("regime") or {}
    if regime.get("state"):
        words = {"trending": t("Trending"), "ranging": t("Ranging"), "transitional": t("Between trend and range")}
        chips.append(_chip("🧭", words.get(regime["state"], str(regime["state"]).title()),
                           t("Regime from ADX and the 50/200-day averages. Context only.")))
    ratio = (ctx.get("participation") or {}).get("volume_ratio")
    if ratio is not None:
        chips.append(_chip("🔈", t("Volume {ratio:.1f}x usual", ratio=ratio), t("Today's volume against its 20-day average. "
                                                              "How active, not which way.")))
    for warning in ctx.get("warnings") or []:
        chips.append(_chip("⚠️", warning.split(":")[0].split(",")[0], warning))
    return "<div style='display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;'>" + "".join(chips) + "</div>"


def _chip(icon: str, text: str, hint: str, status: str | None = None) -> str:
    extra = f" {badge(status)}" if status and status != "unvalidated" else ""
    return (f"<span title='{_esc(hint)}' style='display:inline-flex;align-items:center;gap:4px;padding:3px 9px;"
            "border-radius:999px;border:1px solid var(--ang-border, #e5e7eb);font-size:0.82rem;'>"
            f"{icon} {_esc(text)}{extra}</span>")


def asset_card(result: dict) -> str:
    """The asset's signals at a glance (replaces the 0-100 score card)."""
    if result.get("status") != "ok":
        return f"<div class='ang-card'>{_esc(result.get('message') or 'Not enough data yet')}</div>"
    when = result.get("as_of")
    note = t("Daily close of {when}", when=_esc(when)) + (t(" (today's bar is still forming)") if result.get("unfinished_bar_skipped") else "")
    return (
        "<div class='ang-card' style='margin-bottom:8px;'>"
        f"<div class='ang-kicker'>Technical signals · {note}</div>"
        f"{cluster_rows(result)}{against_note(result)}{context_chips(result)}</div>"
    )


def breakdown(result: dict) -> str:
    """Every component with its plain reading, grouped by cluster, then the version (v2_smoke.py; the app uses why_panel)."""
    if result.get("status") != "ok":
        return ""
    readings = result.get("readings") or {}
    parts = []
    for key, spec in v2.CLUSTERS.items():
        c = (result.get("clusters") or {}).get(key) or {}
        parts.append(
            f"<div style='margin-top:12px;'><span style='font-weight:700;'>{spec['icon']} {spec['name']}</span> "
            f"{number_badge(c.get('percent'))} <span class='ang-kicker'>{_esc(spec['question'])}</span></div>"
        )
        for comp, info in (c.get("components") or {}).items():
            pct = info.get("percent")
            reading = v2.component_reading(comp, readings) if pct is not None else t("No data from this source")
            parts.append(
                "<div style='display:flex;align-items:center;gap:10px;padding:4px 0 4px 18px;flex-wrap:wrap;'>"
                f"<span style='width:210px;'>{_esc(v2.COMPONENT_NAMES[comp])}</span>{mini_bar(pct, 90)}"
                f"<span style='width:44px;text-align:right;font-weight:600;'>{signed(pct)}</span>"
                f"<span class='ang-kicker'>{_esc(reading)}</span></div>"
            )
    parts.append(
        t("<div class='ang-kicker' style='margin-top:12px;' title='Identifies the exact indicator definitions behind these readings'>Definitions ref {result_get_fingerprint} · as of the {esc_result_get_as_of} close</div>", result_get_fingerprint=result.get('fingerprint'), esc_result_get_as_of=_esc(result.get('as_of')))
    )
    return "".join(parts)


EXPLAINER = mark("""
**How the technical signals work**

The ten classic indicators are read as **three separate descriptions**, never added into one score:

- 📈 **Trend** (weeks to months): price against its 50- and 200-day averages, the Ichimoku cloud and the MACD
  line, measured in the asset's own typical daily ranges.
- 🎯 **Stretch** (1 to 4 weeks): RSI, Stochastic, Bollinger position, the price change over 7 candles and the MACD histogram.
  How far price has run up or down within its recent range: **extended versus recent range**. Stretched up is
  not a reason to sell, and stretched down is not a reason to buy; strong trends can stay stretched for weeks.
- 🔊 **Flow** (days to weeks): on-balance volume and volume-backed candles. Is volume backing rises or falls?

Each runs from **-100 to +100; positive means up** (above the averages, stretched up, volume backing rises).
Readings change smoothly, so one price tick never flips a reading. Missing data (for example a coin with no
volume) shows as missing, never as neutral. Readings use the last **finished** daily bar.

🧩 Each reading is worked out by a **starter Group** of the same name (Trend, Stretch, Flow). Open
**Canvas → Signal Groups** to see how it is built, or copy it and make your own; a half-filled 🧩◐ means
some parts had no data.

**Context, never directional:** 🌊 typical daily range (ATR%) and how it compares with the asset's own past
year, 💪 trend strength (ADX), 🧭 regime, 🔈 volume against usual.

When the Trend and the Stretch point opposite ways, the app calls it a pullback (or rally) inside the trend.

**What is and isn't shown by evidence:** none of the directional readings has been shown to predict price moves.
For large US stocks, a higher-than-usual ATR% has been followed by bigger moves, up or down (tested once on
held-back data).
""")
