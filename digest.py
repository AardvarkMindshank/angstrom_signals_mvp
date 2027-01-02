"""Daily digest: one email a day that gathers the alert crossings, instead of one email each.

The background worker calls send_due_digest for each user on every run. It decides
whether that user's digest is due, builds it, sends it and marks what it covered.
Instant emails and the digest use separate markers (emailed_at and digested_at),
so neither can send or hide the other's alerts.
"""

from __future__ import annotations

from log_safe import tag
import i18n
from i18n import t

import html
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from alerts import BEARISH, BULLISH, DOWN_TYPES, HELD_TYPES, OPEN_TYPES, UP_TYPES, asset_facts, facts_by_symbol, is_market_symbol, latch_symbol, logos_by_symbol, price_text
from score_colours import reading_tone, score_tone, sentiment_text, sentiment_tone
from email_brand import asset_logo, list_row, render_email, section_title

# A crossing can be resolved (the score moved back) before the digest goes out.
# It still happened that day, so resolved rows are included.
CROSSING_TYPES = OPEN_TYPES + HELD_TYPES + [f"{kind}_resolved" for kind in OPEN_TYPES]
# Rows older than this are not worth reporting if a digest was missed for days.
LOOKBACK_HOURS = 48
DEFAULT_HOUR = 8
DEFAULT_ZONE = "UTC"
READINGS_SHOWN = 3

# A short list for the settings page. Any valid zone name in the database still works.
COMMON_ZONES = (
    "UTC", "Europe/London", "Europe/Paris", "Europe/Berlin", "Europe/Madrid", "Europe/Rome",
    "Europe/Athens", "Europe/Moscow", "Africa/Cairo", "Africa/Johannesburg", "Asia/Dubai",
    "Asia/Karachi", "Asia/Kolkata", "Asia/Dhaka", "Asia/Bangkok", "Asia/Jakarta",
    "Asia/Singapore", "Asia/Hong_Kong", "Asia/Shanghai", "Asia/Manila", "Asia/Tokyo",
    "Asia/Seoul", "Australia/Perth", "Australia/Sydney", "Pacific/Auckland",
    "America/St_Johns", "America/Halifax", "America/New_York", "America/Chicago",
    "America/Denver", "America/Phoenix", "America/Los_Angeles", "America/Anchorage",
    "Pacific/Honolulu", "America/Mexico_City", "America/Bogota", "America/Sao_Paulo",
    "America/Argentina/Buenos_Aires",
)


def safe_zone(name) -> ZoneInfo:
    """The named time zone, or UTC when the name is empty or unknown."""
    try:
        return ZoneInfo(str(name or DEFAULT_ZONE))
    except Exception:
        return ZoneInfo(DEFAULT_ZONE)


def digest_hour(config: dict) -> int:
    try:
        hour = int(config.get("digest_hour"))
    except (TypeError, ValueError):
        return DEFAULT_HOUR
    return hour if 0 <= hour <= 23 else DEFAULT_HOUR


def _as_datetime(value):
    if isinstance(value, datetime):
        moment = value
    elif value:
        try:
            moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def digest_due(config: dict, now_utc: datetime) -> str:
    """
    "off"   the digest is not switched on
    "start" switched on but never sent; the worker records now so the first one
            goes out at the next chosen hour
    "wait"  nothing due yet
    "send"  the chosen hour has passed today and no digest has gone out since
    """
    if not config or not config.get("digest_enabled"):
        return "off"
    last = _as_datetime(config.get("last_digest_at"))
    if last is None:
        return "start"
    zone = safe_zone(config.get("digest_tz"))
    local_now = now_utc.astimezone(zone)
    slot = local_now.replace(hour=digest_hour(config), minute=0, second=0, microsecond=0)
    if local_now >= slot and last.astimezone(zone) < slot:
        return "send"
    return "wait"


def split_crossings(notes: list[dict]) -> tuple[list[dict], list[dict]]:
    """(turned positive, turned negative), oldest first."""
    up, down = [], []
    for note in sorted(notes, key=lambda n: str(n.get("created_at") or "")):
        kind = str(note.get("alert_type") or "")
        if kind.startswith(UP_TYPES):
            up.append(note)
        elif kind.startswith(DOWN_TYPES):
            down.append(note)
    return up, down


def strongest_and_weakest(results: list[dict], count: int = READINGS_SHOWN):
    """The highest and lowest current Trend readings (signals v2). Missing ones are ignored."""
    scored = []
    for row in results or []:
        try:
            value = float(row.get("trend"))
        except (TypeError, ValueError):
            continue
        if value != value:
            continue
        scored.append((value, str(row.get("symbol") or row.get("key") or "")))
    scored.sort(key=lambda item: item[0])
    weakest = scored[:count]
    strongest = list(reversed(scored[-count:])) if scored else []
    # With few assets the two lists would repeat each other.
    weakest = [item for item in weakest if item not in strongest]
    return strongest, weakest


def _local_time(note: dict, zone: ZoneInfo) -> str:
    moment = _as_datetime(note.get("created_at"))
    return moment.astimezone(zone).strftime("%H:%M") if moment else ""


WATCHLIST_SHOWN = 10   # assets in the watchlist summary, split across the markets present

_GREEN, _GREEN_SOFT, _GREEN_BG = "#0f9d46", "#7cd39b", "#dcfce7"
_RED, _RED_SOFT, _RED_BG = "#c0392b", "#f0a29a", "#fde2e0"
_AMBER = "#f2a33a"   # neutral middle scores
_GREY, _GREY_BG, _TRACK = "#64748b", "#eef1f6", "#e3e8f0"
_INK, _MUTED, _PAPER, _RULE = "#0c1b3a", "#4a5876", "#f7f9fc", "#d5dce8"
_FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def watchlist_on(config: dict) -> bool:
    """The watchlist summary is on unless switched off (a missing column counts as on)."""
    return (config or {}).get("digest_watchlist") is not False


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def score_colour(score, high=None, low=None) -> str:
    """Bar and stripe colour on the site's five-step scale (see score_colours)."""
    return score_tone(score)[3]


def _mood_colour(value) -> tuple[str, str]:
    """(text, background) for a stored 0..100 sentiment badge, on the site's -100..+100 bands."""
    fg, bg, _arrow, _bar = sentiment_tone(value)
    return fg, bg


def market_mood_colour(value, high=None, low=None) -> tuple[str, str]:
    """Market mood badges use the same five steps as everything else."""
    return _mood_colour(value)


def _pill(text: str, colour: str, background: str) -> str:
    return (
        f'<span style="display:inline-block;padding:2px 9px;border-radius:999px;background:{background};'
        f'color:{colour};font:700 13px/1.5 {_FONT};white-space:nowrap;">{text}</span>'
    )


def change_pill(change) -> str:
    if change is None:
        return ""
    if change >= 0.0005:
        return _pill(f"&#9650; {change * 100:.1f}%", _GREEN, _GREEN_BG)
    if change <= -0.0005:
        return _pill(f"&#9660; {abs(change) * 100:.1f}%", _RED, _RED_BG)
    return _pill("0.0%", _GREY, _GREY_BG)


def score_bar(score, high=70.0, low=30.0) -> str:
    """A small 0-100 bar, drawn with a table so it shows in Outlook as well."""
    if score is None:
        return ""
    filled = max(2, min(100, int(round(score))))
    colour = score_colour(score, high, low)
    rest = (
        f'<td width="{100 - filled}" style="width:{100 - filled}px;background:{_TRACK};font-size:0;line-height:0;">&nbsp;</td>'
        if filled < 100 else ""
    )
    return (
        '<table role="presentation" cellspacing="0" cellpadding="0" '
        'style="display:inline-table;vertical-align:middle;border-collapse:collapse;border-radius:4px;overflow:hidden;">'
        f'<tr style="height:8px;"><td width="{filled}" style="width:{filled}px;background:{colour};font-size:0;line-height:0;">&nbsp;</td>'
        f'{rest}</tr></table>'
    )


def trend_bar(value) -> str:
    """A small -100..100 bar centred on zero, drawn with a table so it shows in Outlook as well."""
    if value is None:
        return ""
    half = 50
    size = max(1, min(half, int(round(abs(value) / 2))))
    colour = reading_tone(value)[3]
    cell = lambda w, bg: f'<td width="{w}" style="width:{w}px;background:{bg};font-size:0;line-height:0;">&nbsp;</td>'
    if value >= 0:
        cells = cell(half, _TRACK) + cell(size, colour) + (cell(half - size, _TRACK) if size < half else "")
    else:
        cells = (cell(half - size, _TRACK) if size < half else "") + cell(size, colour) + cell(half, _TRACK)
    return (
        '<table role="presentation" cellspacing="0" cellpadding="0" '
        'style="display:inline-table;vertical-align:middle;border-collapse:collapse;border-radius:4px;overflow:hidden;">'
        f'<tr style="height:8px;">{cells}</tr></table>'
    )


# The watchlist's markets in the order they are shown (2 Jan 2027, Angus: "Those aren't stocks"). Commodities and
# forex are priced like equities and arrive as market "stock", so each row's ticker says which one it is.
WATCHLIST_MARKETS = ("crypto", "equity", "commodity", "forex")
WATCHLIST_TITLES = {"crypto": "&#129689;", "equity": "&#128200;", "commodity": "&#128293;", "forex": "&#128177;"}


def watchlist_market(row: dict) -> str:
    """crypto, equity, commodity or forex for a watchlist row (market_fit.MARKETS), named as the signals name them
    (the signals' own market check): Yahoo's "=X" and "=F" first, then the Commodities and Forex list."""
    market = row.get("market") or "crypto"
    if market != "stock":
        return market
    ticker = str(row.get("key") or "").upper()
    if ticker.endswith("=X"):
        return "forex"
    if ticker.endswith("=F"):
        return "commodity"
    try:
        import cf_markets
        return cf_markets.market_of(ticker)
    except Exception as exc:               # noqa: BLE001  (a label must never stop the email, but never quietly)
        print(f"Digest: market of {ticker} unknown, shown under Equities: {str(exc)[:120]}")
        return "equity"


def pick_watchlist(results, limit: int = WATCHLIST_SHOWN) -> list[tuple[str, list[dict], int]]:
    """[(market, rows to show strongest first, how many that market has)] for crypto, equities, commodities, forex.

    The limit is shared between the markets present. A market with more assets than its share shows
    its strongest and weakest, with the strongest getting the extra one."""
    groups = {}
    for row in results or []:
        if _number(row.get("trend")) is None:
            continue
        groups.setdefault(watchlist_market(row), []).append(row)
    present = [m for m in WATCHLIST_MARKETS if m in groups] + [m for m in groups if m not in WATCHLIST_MARKETS]
    if not present:
        return []
    shares = {m: max(2, limit // len(present)) for m in present}
    spare = max(0, limit - sum(min(len(groups[m]), shares[m]) for m in present))
    while spare:                           # rows a small market can't use go to the markets with more to show
        wanting = sorted((m for m in present if len(groups[m]) > shares[m]),
                         key=lambda m: len(groups[m]) - shares[m], reverse=True)
        if not wanting:
            break
        for m in wanting[:spare]:
            shares[m] += 1
            spare -= 1
    picked = []
    for market in present:
        share = shares[market]
        rows = sorted(groups[market], key=lambda r: _number(r.get("trend")), reverse=True)
        if len(rows) > share:
            top = (share + 1) // 2
            rows = rows[:top] + rows[-(share - top):]
        picked.append((market, rows, len(groups[market])))
    return picked


# What the % beside each price covers (23 Nov 2026): never "today" for an equity before New York opens. Since 2 Jan 2027
# forex and commodities have their own sections, and neither closes in New York, so "other markets".
DAY_NOTE = i18n.mark("% beside a price: the change since the previous daily close. Crypto: since 00:00 UTC. Other markets: "
            "since their last daily close, so before a market opens it is the last trading session's move.")


def _watchlist_row(row: dict) -> tuple[str, str]:
    name = " ".join(str(row.get("symbol") or row.get("key") or "").split())
    trend = _number(row.get("trend"))
    stretch, flow = _number(row.get("stretch")), _number(row.get("flow"))
    price = price_text(row.get("price"))
    change = _number(row.get("change"))
    sentiment = _number(row.get("sentiment"))
    mood_text, mood_bg = _mood_colour(sentiment)
    sentiment_html = (
        f'<span style="font:400 13px/1.5 {_FONT};color:{_MUTED};">{t("Sentiment")}</span> '
        + _pill(sentiment_text(sentiment), mood_text, mood_bg)
        if sentiment is not None else ""
    )
    html_row = (
        f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        f'style="margin:0 0 6px;background:{_PAPER};border-radius:6px;border-left:4px solid {reading_tone(trend)[3]};">'
        f'<tr><td style="padding:8px 12px 2px;font:700 15px/1.4 {_FONT};color:{_INK};">'
        f'{asset_logo(row.get("logo") or "")}{html.escape(name)}</td>'
        f'<td align="right" style="padding:8px 12px 2px;font:600 15px/1.4 {_FONT};color:{_INK};white-space:nowrap;">'
        f'{html.escape(price)} {change_pill(change)}</td></tr>'
        f'<tr><td colspan="2" style="padding:2px 12px 9px;font:400 13px/1.5 {_FONT};color:{_MUTED};">'
        f'Trend {trend_bar(trend)} <strong style="color:{_INK};">{trend:+.0f}</strong>'
        + (f' &nbsp;&middot;&nbsp; Stretch <strong style="color:{_INK};">{stretch:+.0f}</strong>' if stretch is not None else "")
        + (f' &nbsp;&middot;&nbsp; Flow <strong style="color:{_INK};">{flow:+.0f}</strong>' if flow is not None else "")
        + (f' &nbsp;&middot;&nbsp; {sentiment_html}' if sentiment_html else "")
        + '</td></tr></table>'
    )
    parts = [f"trend {trend:+.0f}"] + ([f"stretch {stretch:+.0f}"] if stretch is not None else []) + (
        [f"flow {flow:+.0f}"] if flow is not None else [])
    if price:
        parts.insert(0, price + (f" ({change * 100:+.1f}%)" if change is not None else ""))
    if sentiment is not None:
        parts.append(f"sentiment {sentiment_text(sentiment)}")
    return html_row, f"- {name}: " + " · ".join(parts)


def _watchlist_section(results, config) -> tuple[str, str]:
    html_parts, plain = [], []
    for market, rows, total in pick_watchlist(results):
        from market_fit import MARKET_WORDS
        label = t(MARKET_WORDS.get(market, market.title()))
        title = f"{WATCHLIST_TITLES.get(market, '')} {html.escape(label)}".strip()
        # The market sentiment we have is crypto's and equities' only: never shown over commodities or forex.
        mood = _number(rows[0].get("market_score")) if rows and market in ("crypto", "equity") else None
        mood_html = ""
        if mood is not None:
            text, bg = market_mood_colour(
                mood, _number(config.get("market_high_alert")) or 65.0, _number(config.get("market_low_alert")) or 35.0,
            )
            mood_html = (
                f'<span style="font:400 13px/1.5 {_FONT};color:{_MUTED};">{t("Market sentiment")}</span> '
                + _pill(sentiment_text(mood), text, bg)
            )
        html_parts.append(
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:14px 0 6px;"><tr>'
            f'<td style="font:800 16px/1.4 {_FONT};color:{_INK};">{title}</td>'
            f'<td align="right">{mood_html}</td></tr></table>'
        )
        plain.append(label + (f" (market sentiment {sentiment_text(mood)})" if mood is not None else ""))
        for row in rows:
            row_html, row_plain = _watchlist_row(row)
            html_parts.append(row_html)
            plain.append(row_plain)
        if total > len(rows):
            top = (len(rows) + 1) // 2
            note = (t('Your {top} strongest and {len_rows_top} weakest Trend readings of {total}. The rest are on the dashboard.', top=top, len_rows_top=len(rows) - top, total=total))
            html_parts.append(f'<p style="margin:2px 0 4px;font:400 12px/1.5 {_FONT};color:{_MUTED};">{note}</p>')
            plain.append(note)
        plain.append("")
    return "".join(html_parts), "\n".join(plain)


PRISM_TYPE = "prism"   # prism_scans.ALERT_TYPE: a scheduled Prism scan said Yes


def _funnel_section(funnels: list[dict]) -> tuple[list[str], list[str]]:
    """Your funnels today: each funnel's Candidates now (largest first) and how many are Flagged."""
    parts, plain = [section_title(t("Your funnels today"))], [t("Your funnels today")]
    for f in funnels:
        if f["count"]:
            who = ", ".join(f["candidates"]) + (f" and {f['more']} more" if f["more"] else "")
            detail = f"{f['count']} Candidate{'s' if f['count'] != 1 else ''}: {who}"
        else:
            detail = t("No Candidates right now")
        detail += f" · {f['flagged']} Flagged · {f['line']}"
        parts.append(list_row("🔻 " + html.escape(f["name"]), html.escape(detail), "up" if f["count"] else "info"))
        plain.append(f"- {f['name']}: {detail}")
    parts.append(t('<p style="margin:6px 0 0;font:400 13px/1.5 {_FONT};color:{_MUTED};">Candidate means an asset matches your selected conditions. It is not a recommendation to trade.</p>', _FONT=_FONT, _MUTED=_MUTED))
    plain += [t("Candidate means an asset matches your selected conditions. It is not a recommendation to trade."), ""]
    return parts, plain


def render_digest(notes, results, config, app_url: str, markets=None, prism=None,
                  funnels=None, listen=None) -> tuple[str, str, str]:
    """(subject, html, plain text). The alerts that crossed come first; then, if switched on,
    a colour-coded summary of the watchlist. markets: current market sentiment rows."""
    zone = safe_zone(config.get("digest_tz"))
    market_notes = [note for note in notes if is_market_symbol(note.get("asset_symbol"))]
    asset_notes = [note for note in notes if not is_market_symbol(note.get("asset_symbol"))]
    up, down = split_crossings(asset_notes)
    market_up, market_down = split_crossings(market_notes)
    total = len(up) + len(down) + len(market_up) + len(market_down)
    plural = "" if total == 1 else "s"
    with_watchlist = watchlist_on(config) and bool(results)
    if total:
        subject = t('MarketNavi daily summary: {total} alert{plural}', total=total, plural=plural)
    else:
        subject = t("MarketNavi daily summary: no new alerts")

    html_parts: list[str] = []
    plain: list[str] = []
    # Logos come with the current scores; alert rows only carry the asset.
    logo_for_symbol = logos_by_symbol(results)
    facts_for_symbol = facts_by_symbol(results)
    facts_for_name = {
        str(row.get("symbol") or row.get("key") or ""): asset_facts(row) for row in results or []
    }
    logo_for_name = {
        str(row.get("symbol") or row.get("key") or ""): str(row.get("logo") or "")
        for row in results or []
        if row.get("logo")
    }

    def crossing_rows(title: str, rows: list[dict], tone: str) -> None:
        if not rows:
            return
        html_parts.append(section_title(f"{html.escape(title)} ({len(rows)})"))
        plain.append(f"{title} ({len(rows)})")
        for note in rows:
            name = " ".join(str(note.get("asset_name") or "Asset").split())
            message = " ".join(str(note.get("message") or "").split())
            when = _local_time(note, zone)
            symbol = latch_symbol(note.get("asset_symbol"))
            facts = facts_for_symbol.get(symbol) or facts_for_name.get(name, "")
            detail = html.escape(message) + (f" · {html.escape(when)}" if when else "")
            if facts:
                detail += "<br>" + html.escape(t("Now: {facts}", facts=facts))
            logo = logo_for_symbol.get(symbol) or logo_for_name.get(name, "")
            html_parts.append(list_row(asset_logo(logo) + html.escape(name), detail, tone))
            plain.append(f"- {name}: {message}" + (f" ({when})" if when else "") + (f". Now: {facts}" if facts else ""))
        plain.append("")

    readings = list(markets or []) if config.get("market_alerts_enabled") else []
    if market_notes or readings:
        html_parts.append(section_title(t("Market sentiment")))
        plain.append(t("Market sentiment"))
        for note in market_up + market_down:
            name = " ".join(str(note.get("asset_name") or "Market").split())
            message = " ".join(str(note.get("message") or "").split())
            when = _local_time(note, zone)
            tone = "up" if note in market_up else "down"
            detail = html.escape(message) + (f" · {html.escape(when)}" if when else "")
            html_parts.append(list_row(html.escape(name), detail, tone))
            plain.append(f"- {name}: {message}" + (f" ({when})" if when else ""))
        crossed = {latch_symbol(note.get("asset_symbol")) for note in market_notes}
        for row in readings:
            if latch_symbol(row.get("key")) in crossed:
                continue
            name = str(row.get("symbol") or "")
            score = float(row.get("score"))
            html_parts.append(list_row(html.escape(name), t('Now {sentiment_text_score}, no alert', sentiment_text_score=sentiment_text(score)), "info"))
            plain.append(t('- {name}: now {sentiment_text_score}, no alert', name=name, sentiment_text_score=sentiment_text(score)))
        plain.append("")

    crossing_rows(t("Turned up"), up, "up")
    crossing_rows(t("Turned down"), down, "down")
    if not asset_notes and config.get("enabled", True) is not False:
        html_parts.append(
            t('<p style="margin:8px 0 0;font:400 15px/1.5 {_FONT};color:{_MUTED};">No reading crossed your alert lines since the last summary.</p>', _FONT=_FONT, _MUTED=_MUTED)
        )
        plain += [t("No reading crossed your alert lines since the last summary."), ""]

    if prism:
        # Prism scans that said Yes since the last summary (only when there are some: otherwise nothing changes).
        html_parts.append(section_title(t("Radar scans ({n})", n=len(prism))))
        plain.append(t("Radar scans ({n})", n=len(prism)))
        for note in sorted(prism, key=lambda n: str(n.get("created_at") or "")):
            name = " ".join(str(note.get("asset_name") or "Asset").split())
            text = " ".join(str(note.get("message") or "").split())
            when = _local_time(note, zone)
            detail = html.escape(text) + (f" · {html.escape(when)}" if when else "")
            logo = logo_for_symbol.get(latch_symbol(note.get("asset_symbol"))) or logo_for_name.get(name, "")
            html_parts.append(list_row(asset_logo(logo) + html.escape(name), detail, "up"))
            plain.append(f"- {name}: {text}" + (f" ({when})" if when else ""))
        plain.append("")
        if not total:
            subject = t('MarketNavi daily summary: {len_prism} Radar match{if_len_prism_1_else_es}', len_prism=len(prism), if_len_prism_1_else_es='' if len(prism) == 1 else 'es')

    if funnels:
        f_html, f_plain = _funnel_section(funnels)
        html_parts += f_html
        plain += f_plain
        if not total and not prism:
            n = sum(f["count"] for f in funnels)
            subject = t('MarketNavi daily summary: {n} funnel Candidate{if_n_1_else_s}', n=n, if_n_1_else_s='' if n == 1 else 's')

    if listen:
        # 🎧 The spoken briefings (briefing.listen_links): the newest Morning Outlook, and your Passage Plan.
        links = "".join(
            f'<a href="{html.escape(url, quote=True)}" style="display:inline-block;margin:4px 8px 4px 0;'
            f'padding:8px 14px;border-radius:999px;background:#eef2ff;color:#3730a3;font-weight:600;'
            f'text-decoration:none;">▶️ {html.escape(words)}</a>' for words, url in listen)
        html_parts.append(section_title(t("🎧 Listen")) + f"<div>{links}</div>")
        plain += [t("🎧 Listen")] + [f"{words}: {url}" for words, url in listen] + [""]

    if with_watchlist:
        section_html, section_plain = _watchlist_section(results, config)
        if section_html:
            html_parts.append(f'<hr style="border:none;border-top:2px solid {_RULE};margin:22px 0 4px;">')
            html_parts.append(section_title(t("Your watchlist today")))
            html_parts.append(f'<p style="margin:0 0 8px;font:400 12px/1.5 {_FONT};color:{_MUTED};">'
                              f'{html.escape(t(DAY_NOTE))}</p>')
            html_parts.append(section_html)
            plain += ["----------------------------------------", t("Your watchlist today"), section_plain]

    hour = digest_hour(config)
    zone_name = str(config.get("digest_tz") or DEFAULT_ZONE)
    when_sent = (
        t('Sent every day at {hour:02d}:00 ({html_escape_zone_name}).', hour=hour, html_escape_zone_name=html.escape(zone_name))
        if watchlist_on(config) else
        t('Sent once a day at {hour:02d}:00 ({html_escape_zone_name}), and only on days with at least one alert.', hour=hour, html_escape_zone_name=html.escape(zone_name))
    )
    page, text = render_email(
        t('Your daily summary: {total} alert{plural}', total=total, plural=plural) if total else t("Your daily summary"),
        [
            (t("What crossed your alert lines since your last summary, then how your watchlist looks today.")
             if with_watchlist else t("What crossed your alert lines since your last summary."))
            + " " + t("Scores describe current conditions and are not forecasts."),
        ],
        button=(t("Open the dashboard"), app_url),
        footnote=when_sent + " Change this under Configure Alert Rules.",
        preheader=(
            f"{len(up)} turned positive, {len(down)} turned negative"
            + (f", {len(market_notes)} market sentiment" if market_notes else "")
        ),
        extra_html="".join(html_parts),
        extra_plain="\n".join(plain),
    )
    return subject, page, text


def _settings_of(supabase, user_id: str) -> dict:
    try:
        rows = supabase.table("user_preferences").select("settings").eq("user_id", user_id).execute().data or []
    except Exception:
        return {}
    got = rows[0].get("settings") if rows else None
    return got if isinstance(got, dict) else {}


def _stamp(supabase, user_id: str, moment: datetime) -> None:
    (
        supabase.table("alert_preferences")
        .update({"last_digest_at": moment.isoformat()})
        .eq("user_id", user_id)
        .execute()
    )


def send_due_digest(
    supabase, user_id, config, results, notify_email, send_email, app_url, now=None, markets=None
) -> str:
    """
    Send this user's digest if it is due. send_email(to, subject, html, plain) -> bool.
    Returns "off", "wait", "start", "quiet" (due, nothing to report), "sent" or "error".
    """
    now = now or datetime.now(timezone.utc)
    state = digest_due(config, now)
    if state in ("off", "wait"):
        return state
    try:
        if state == "start":
            _stamp(supabase, user_id, now)
            return "start"
        if not notify_email:
            return "error"
        since = (now - timedelta(hours=LOOKBACK_HOURS)).isoformat()
        notes = (
            supabase.table("user_notifications")
            .select("id, asset_symbol, asset_name, message, alert_type, created_at")
            .eq("user_id", user_id)
            .in_("alert_type", CROSSING_TYPES)
            .is_("digested_at", "null")
            .gte("created_at", since)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        print(
            "Could not prepare the daily digest. Run the latest supabase_rls.sql "
            f"in the Supabase SQL editor. {exc}"
        )
        return "error"

    prism = []
    try:
        prism = (
            supabase.table("user_notifications")
            .select("id, asset_symbol, asset_name, message, alert_type, created_at")
            .eq("user_id", user_id)
            .eq("alert_type", PRISM_TYPE)
            .is_("digested_at", "null")
            .gte("created_at", since)
            .execute()
            .data
            or []
        )
    except Exception as exc:
        print(f"Radar notes skipped in the digest for {tag(user_id)}: {str(exc)[:120]}")

    funnels, funnel_notes = [], []
    try:
        prefs = (supabase.table("user_preferences").select("settings").eq("user_id", user_id).execute().data or [])
        if ((prefs[0].get("settings") if prefs else None) or {}).get("digest_funnels", True):
            import funnel_view

            funnels = funnel_view.digest_lines(supabase, user_id)
            funnel_notes = (supabase.table("user_notifications").select("id").eq("user_id", user_id)
                            .eq("alert_type", "funnel").is_("digested_at", "null").gte("created_at", since)
                            .execute().data or [])
    except Exception as exc:
        print(f"Funnels skipped in the digest for {tag(user_id)}: {str(exc)[:120]}")
    if not any(f["count"] for f in funnels):
        funnels = funnels if funnel_notes else []

    listen = []
    try:
        import os

        import briefing

        stored = _settings_of(supabase, user_id)
        base = os.getenv("SUPABASE_URL") or getattr(supabase, "supabase_url", "") or ""
        listen = briefing.listen_links(supabase, str(base), stored, briefing.plan_of(supabase, user_id), now)
    except Exception as exc:
        print(f"Listen links skipped in the digest: {str(exc)[:120]}")

    if not notes and not prism and not funnels and not (watchlist_on(config) and results):
        # A quiet day. Record it so a crossing at 3pm waits for tomorrow's digest.
        try:
            _stamp(supabase, user_id, now)
        except Exception as exc:
            print(f"Digest day could not be recorded for {tag(user_id)}: {exc}")
        return "quiet"

    subject, page, plain = render_digest(notes, results, config, app_url, markets=markets, prism=prism,
                                         funnels=funnels, listen=listen)
    try:
        sent = bool(send_email(notify_email, subject, page, plain))
    except Exception as exc:
        print(f"Digest email failed for {tag(user_id)}: {exc}")
        return "error"
    if not sent:
        return "error"
    try:
        if notes or prism or funnel_notes:
            (
                supabase.table("user_notifications")
                .update({"digested_at": now.isoformat()})
                .in_("id", [note["id"] for note in notes + prism + funnel_notes])
                .execute()
            )
        _stamp(supabase, user_id, now)
    except Exception as exc:
        print(f"Digest was sent to {tag(user_id)} but could not be marked. {exc}")
    return "sent"
