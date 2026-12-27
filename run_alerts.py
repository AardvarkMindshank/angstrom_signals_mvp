"""
Background alert worker for MarketNavi.

Run on a schedule with the Supabase service-role key. Do not use that key
in the Streamlit app.
"""

from __future__ import annotations

from log_safe import tag
import i18n
from i18n import t

import base64
from datetime import datetime, timezone
import html
import json
import os

import requests
from supabase import create_client

from alerts import READING_ALERTS, _email_open_crossings, evaluate_alerts, facts_by_symbol, logos_by_symbol, market_rows
from alerts import reading_alert_on
from alerts import SETTINGS_KEYS as READING_SETTINGS_KEYS
from beta_worker import send_admin_notices, send_barred_notes, send_invite_emails, send_beta_decision_emails, send_nda_copies, send_welcome_links, send_beta_followups
from digest import send_due_digest
from email_brand import alert_tone, asset_logo, render_email
import group_readings
import signals_v2
from scoring import calculate_indicators
from market_store import asset_market_key
from shared_refresh import (
    canonical_asset_id,
    refresh_due_sentiment,
    refresh_price_catalog,
    slice_history,
)

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


def jwt_role(key: str) -> str | None:
    try:
        payload = key.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("role")
    except Exception:
        return None


def describe_key(key: str) -> str:
    """Classify a Supabase key without revealing the key itself."""
    key = key.strip()
    if key.startswith("sb_secret_"):
        return "secret"
    if key.startswith("sb_publishable_"):
        return "publishable"
    role = jwt_role(key)
    if role in ("service_role", "anon"):
        return role
    return "unrecognized"


def load_credentials() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip()
    key = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_KEY") or "").strip()
    if not url or not key:
        try:
            import streamlit as st
            url = str(st.secrets["supabase"]["url"]).strip()
            key = str(
                st.secrets["supabase"].get("service_role_key")
                or st.secrets["supabase"].get("key")
                or ""
            ).strip()
        except Exception as exc:
            raise ValueError(
                "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY for the alert worker."
            ) from exc
    kind = describe_key(key)
    if kind not in ("secret", "service_role"):
        raise ValueError(
            "SUPABASE_SERVICE_ROLE_KEY is the wrong key. Use the Supabase secret key "
            "(it starts with sb_secret_) or the legacy service_role key. "
            f"The saved value looks like: {kind}."
        )
    return url, key


def user_email(supabase, user_id: str) -> str | None:
    try:
        response = supabase.auth.admin.get_user_by_id(user_id)
        user = getattr(response, "user", None)
        if user is None and isinstance(response, dict):
            user = response.get("user")
        if user is None:
            return None
        return getattr(user, "email", None) or (user.get("email") if isinstance(user, dict) else None)
    except Exception as exc:
        print(f"Could not look up the account email for {tag(user_id)}: {exc}")
        return None


def send_alert_email(to_email: str, asset_name: str, message: str, logo_url: str = "", facts: str = "") -> bool:
    api_key = (os.getenv("RESEND_API_KEY") or "").strip()
    if not api_key:
        print(f"Email skipped for {asset_name}: RESEND_API_KEY is not set.")
        return False
    if not to_email:
        print(f"Email skipped for {asset_name}: this account has no email address.")
        return False

    sender = (os.getenv("RESEND_FROM") or "").strip() or "MarketNavi <onboarding@resend.dev>"
    if "onboarding@resend.dev" in sender and not getattr(send_alert_email, "_warned_test_sender", False):
        print(
            "Sending from onboarding@resend.dev. Resend only delivers that test "
            "address to the inbox that owns the Resend account."
        )
        send_alert_email._warned_test_sender = True
    safe_name = html.escape(str(asset_name))
    safe_message = html.escape(str(message))
    subject = "MarketNavi alert: " + " ".join(str(asset_name).split())
    app_url = (os.getenv("APP_URL") or "https://app.marketnavi.ai").strip()
    page, plain = render_email(
        f"{asset_logo(logo_url, size=26)}{safe_name} crossed an alert boundary",
        [
            t("This email is sent once for that crossing. "
            "It is sent again only after the score moves 20 points back from your line (on the -100 to +100 scale) "
            "and then crosses it again. Readings describe the market; they are not forecasts."),
        ],
        callout=safe_message + (
            f'<br><span style="font-weight:400;font-size:15px;">Now: {html.escape(facts)}</span>' if facts else ""
        ),
        tone=alert_tone(message),
        button=(t("Open the dashboard"), app_url),
        preheader=" ".join(str(message).split())[:120],
    )
    try:
        response = requests.post(
            "https://api.resend.com/emails",
            json={
                "from": sender,
                "to": [to_email],
                "subject": subject,
                "html": page,
                "text": plain,
            },
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=15,
        )
    except Exception as exc:
        print(f"Email failed for {asset_name}: {exc}")
        return False
    if response.status_code in (200, 201):
        print(f"Email sent for {asset_name}")
        return True
    detail = " ".join((response.text or "").split())[:300]
    print(f"Email failed for {asset_name}: HTTP {response.status_code} {detail}")
    return False


def send_digest_email(to_email: str, subject: str, page: str, plain: str, attachments: list | None = None) -> bool:
    api_key = (os.getenv("RESEND_API_KEY") or "").strip()
    if not api_key or not to_email:
        print("Digest skipped: RESEND_API_KEY or the account email is missing.")
        return False
    sender = (os.getenv("RESEND_FROM") or "").strip() or "MarketNavi <onboarding@resend.dev>"
    try:
        response = requests.post(
            "https://api.resend.com/emails",
            # attachments: [{"filename", "content" (base64)}], for a sample sent to an admin (24 Nov 2026)
            json={"from": sender, "to": [to_email], "subject": subject, "html": page, "text": plain,
                  **({"attachments": attachments} if attachments else {})},
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            timeout=15,
        )
    except Exception as exc:
        print(f"Digest email failed: {exc}")
        return False
    if response.status_code in (200, 201):
        print("Digest email sent")
        return True
    detail = " ".join((response.text or "").split())[:300]
    print(f"Digest email failed: HTTP {response.status_code} {detail}")
    return False


# 📈 The funds the Snapshot's index cards open (S&P 500, Nasdaq 100, Dow; web Snapshot.jsx OPENS): always priced, watched
# or not, so those cards always open a filled asset page (Angus, 20 Dec 2026: DIA added; SPY and QQQ had relied on a
# member happening to watch them).
INDEX_FUNDS = {"SPY": "SPDR S&P 500 ETF", "QQQ": "Invesco QQQ Trust", "DIA": "SPDR Dow Jones Industrial Average ETF"}

# An asset sentiment score older than this is left out of emails.
ASSET_SENTIMENT_MAX_AGE_HOURS = 72


def load_asset_details(supabase, catalog) -> tuple[dict[str, str], dict[str, float]]:
    """(logo address, recent sentiment score) per shared asset key. Empty on failure: emails go without them."""
    from datetime import datetime, timedelta, timezone

    keys = [asset_market_key(kind, asset_id) for kind, asset_id in catalog]
    logos, sentiment = {}, {}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=ASSET_SENTIMENT_MAX_AGE_HOURS)
    for start in range(0, len(keys), 100):
        try:
            rows = (
                supabase.table("asset_market")
                .select("asset_key, logo_url, sentiment_score, sentiment_updated_at")
                .in_("asset_key", keys[start:start + 100])
                .execute()
                .data
                or []
            )
        except Exception as exc:
            print(f"Logos and sentiment skipped for emails: {str(exc)[:160]}")
            return logos, sentiment
        for row in rows:
            key = str(row.get("asset_key"))
            url = str(row.get("logo_url") or "").strip()
            if url:
                logos[key] = url
            try:
                score = float(row.get("sentiment_score"))
                stamp = datetime.fromisoformat(str(row.get("sentiment_updated_at")).replace("Z", "+00:00"))
            except (TypeError, ValueError):
                continue
            if score == score and stamp >= cutoff:
                sentiment[key] = score
    return logos, sentiment


def load_logos(supabase, catalog) -> dict[str, str]:
    """Logo address per shared asset key."""
    return load_asset_details(supabase, catalog)[0]


def day_change(frame):
    """Change from the previous daily close to the latest, as a fraction, or None."""
    try:
        closes = frame["close"].dropna()
        last, before = float(closes.iloc[-1]), float(closes.iloc[-2])
    except Exception:
        return None
    if not (last == last and before == before) or before <= 0:
        return None
    return last / before - 1


def last_price(frame):
    """The latest close in a stored price frame, or None."""
    try:
        column = next(c for c in ("close", "Close", "price") if c in frame.columns)
        value = float(frame[column].dropna().iloc[-1])
    except Exception:
        return None
    return value if value == value and value > 0 else None


# A market score older than this is not used for alerts: the 12-hour refresh has stalled.
MARKET_SCORE_MAX_AGE_HOURS = 36


def load_market_scores(supabase) -> dict[str, float]:
    """Current crypto and stock market sentiment scores. Missing or stale ones are left out."""
    from datetime import datetime, timedelta, timezone

    try:
        rows = (
            supabase.table("market_mood")
            .select("market_key, sentiment_score, sentiment_updated_at")
            .execute()
            .data
            or []
        )
    except Exception as exc:
        print(f"Market sentiment alerts skipped: {str(exc)[:160]}")
        return {}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MARKET_SCORE_MAX_AGE_HOURS)
    scores = {}
    for row in rows:
        try:
            score = float(row.get("sentiment_score"))
            stamp = datetime.fromisoformat(str(row.get("sentiment_updated_at")).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            continue
        if score == score and stamp >= cutoff:
            scores[str(row.get("market_key"))] = score
    return scores


def followed_markets(user_pref: dict) -> list[str]:
    """The markets this account has switched on in its settings."""
    settings = user_pref.get("settings") or {}
    if not isinstance(settings, dict):
        settings = {}
    markets = []
    if settings.get("trade_crypto", True) is not False:
        markets.append("crypto")
    if settings.get("trade_equities", True) is not False:
        markets.append("stock")
    return markets


def _score_asset(df, kind):
    """Trend, Stretch and Flow for one asset (-100..100), from the starter Groups, or None."""
    if df is None or df.empty or len(df) < 15:
        return None
    result = group_readings.score(calculate_indicators(df), kind)
    if result.get("status") != "ok":
        return None
    return group_readings.flat_fields(result)


def _watchlist(user_pref: dict) -> tuple[dict, dict, int]:
    """Crypto, stocks, and history length for one account. A hidden market is left out."""
    settings = user_pref.get("settings") or {}
    if not isinstance(settings, dict):
        settings = {}
    crypto = user_pref.get("crypto_watchlist") or {}
    stock = user_pref.get("stock_watchlist") or {}
    if not isinstance(crypto, dict):
        crypto = {}
    if not isinstance(stock, dict):
        stock = {}
    if settings.get("trade_crypto", True) is False:
        crypto = {}
    if settings.get("trade_equities", True) is False:
        stock = {}
    try:
        days = int(settings.get("days_history", 200) or 200)
    except (TypeError, ValueError):
        days = 200
    return crypto, stock, min(730, max(90, days))


def refresh_extras(supabase, catalog, price_catalog) -> None:
    """The slower collections (backend audit, 2 Dec 2026): the Tides, earnings and logos, watchlist names, options,
    capital flows, liquidation levels, the market overview and evidence. Each runs only when due and never fails the
    pass; they run after the alerts and digests, so a slow one never delays an alert."""
    try:
        # Tides: the daily macro record (12 currents, Tide, Sea state), every 6 hours. Never holds up the alert pass.
        import tides

        tides.refresh_due(supabase)
    except Exception as exc:
        print(f"Tides skipped: {str(exc)[:160]}")
    try:
        # Tides daily readings for Sets and funnels: one row per finished US business day. Tried twice an hour.
        if datetime.now(timezone.utc).minute % 30 < 5:
            import tides_history

            tides_history.refresh_daily(supabase)
    except Exception as exc:
        print(f"Tides daily skipped: {str(exc)[:160]}")
    try:
        # Earnings dates, market caps and logos for watched and funnel assets (market_extras.py): once looked up by the
        # classic app's server while members browsed. Capped per run; never holds up the alert pass.
        import market_extras

        market_extras.refresh_due(supabase, price_catalog)
    except Exception as exc:
        print(f"Market extras skipped: {str(exc)[:160]}")
    try:
        # 🔎 Asset insights (asset_insights.py): analysts, director dealings, splits, earnings reactions, links, supply,
        # crypto sectors; each asset once a day, a few per run, and the six new readings recorded daily.
        import asset_insights

        print(f"Asset insights: {asset_insights.refresh_due(supabase, price_catalog)}")
    except Exception as exc:
        print(f"Asset insights skipped: {str(exc)[:160]}")
    try:
        # Crypto watchlist names in the one stored form, "Name (TICKER)" (watchlist_names.py), hourly.
        from datetime import datetime as _dt, timezone as _tz

        if _dt.now(_tz.utc).minute < 5:
            import watchlist_names

            watchlist_names.tidy(supabase)
    except Exception as exc:
        print(f"Watchlist names skipped: {str(exc)[:160]}")
    try:
        # Options max-pain snapshots (Bitcoin, Ethereum, watched and funnel equities): the history behind the max pain
        # signal. Collected only; never holds up the alert pass.
        from options_snapshots import refresh_due as refresh_options

        refresh_options(supabase, price_catalog)
    except Exception as exc:
        print(f"Options snapshots skipped: {str(exc)[:160]}")
    try:
        # Observed capital flows: collected only, a few times a day. Never holds up the alert pass.
        from capital_flows import refresh_due_flows

        refresh_due_flows(supabase)
    except Exception as exc:
        print(f"Capital flows skipped: {str(exc)[:160]}")
    # Liquidation levels moved to their own hourly job on 7 Dec 2026 (derivatives_job.py, started above in alerts.yml).
    try:
        from market_overview import refresh_due as refresh_market_overview

        refresh_market_overview(supabase)
    except Exception as exc:
        # The market overview strip is an extra. It must never hold up the alert pass.
        print(f"Market overview skipped: {str(exc)[:160]}")
    try:
        from evidence import refresh_due_evidence

        refresh_due_evidence(supabase, catalog)
    except Exception as exc:
        # Evidence is a nice-to-have. It must never hold up the alert pass.
        print(f"Evidence pass skipped: {str(exc)[:160]}")


def run_background_checks() -> None:
    print("Starting background alert check...")
    url, key = load_credentials()
    supabase = create_client(url, key)
    import usage_meter

    usage_meter.install(supabase)          # one line at the end: requests and data per table (no member data)
    try:
        import tides_store

        tides_store.configure(supabase)
        import market_gauges
        market_gauges.configure(supabase)
    except Exception:
        pass

    try:
        send_beta_decision_emails(supabase)
    except Exception as exc:
        print(f"Beta decision emails failed: {exc}")

    try:
        send_nda_copies(supabase)
    except Exception as exc:
        print(f"NDA copies failed: {exc}")

    for step in (send_welcome_links, send_barred_notes, send_admin_notices, send_invite_emails, send_beta_followups):
        try:
            step(supabase)
        except Exception as exc:
            print(f"{step.__name__} failed: {str(exc)[:160]}")

    prefs_res = (
        supabase.table("user_preferences")
        .select("user_id, crypto_watchlist, stock_watchlist, settings")
        .execute()
    )
    all_user_prefs = prefs_res.data or []

    catalog = {}
    max_days = signals_v2.SCORING_BARS
    for user_pref in all_user_prefs:
        crypto_list, stock_list, days_history = _watchlist(user_pref)
        max_days = max(max_days, days_history)
        for coin_id, name in crypto_list.items():
            catalog[("Crypto", str(coin_id))] = str(name)
        for ticker, name in stock_list.items():
            catalog[("Stock", str(ticker).upper())] = str(name)

    price_catalog = dict(catalog)
    price_catalog.update({("Stock", t): n for t, n in INDEX_FUNDS.items() if ("Stock", t) not in price_catalog})
    price_catalog.setdefault(("Crypto", "bitcoin"), "Bitcoin")      # relative strength's benchmark for coins (22 Dec 2026)
    import price_alerts      # 🔔 every asset with an active price alert is priced on every pass (20 Dec 2026)
    active_price_alerts = price_alerts.load_active(supabase)
    price_catalog.update({k: v for k, v in price_alerts.catalog_of(active_price_alerts).items() if k not in price_catalog})
    try:
        import funnel_view

        price_catalog.update({k: v for k, v in funnel_view.watched_by_funnels(supabase).items() if k not in catalog})
    except Exception as exc:          # funnel tables not installed, or unreadable: watchlists only, as before
        print(f"Funnel assets skipped for prices: {str(exc)[:160]}")
    try:      # 🛢️💱 the 32 Commodities and Forex assets are always priced, watched or not (9 Dec 2026), so their tabs
        import cf_markets   # and asset pages are never empty. Watched ones every pass like any asset; the rest on the
        from datetime import datetime as _dt, timezone as _tz   # first pass of each hour, to keep the writes small.
        if _dt.now(_tz.utc).minute < 6:
            price_catalog.update({("Stock", t): a["name"] for t, a in cf_markets.assets().items()
                                  if not a.get("retired") and ("Stock", t) not in price_catalog})
    except Exception as exc:
        print(f"Commodities and Forex skipped for prices: {str(exc)[:160]}")
    try:      # shares still on the prices from before 27 Dec 2026: each downloaded once more, watched or not
        import price_basis

        price_catalog.update({k: v for k, v in price_basis.still_old(supabase).items() if k not in price_catalog})
    except Exception as exc:
        print(f"Shares on the old prices not looked up: {type(exc).__name__}: {str(exc)[:160]}")
    frames = refresh_price_catalog(supabase, price_catalog, max_days)
    import price_join          # data review step 5 (24 Dec 2026): watches only, comparing the new way with this one

    price_join.watch(frames)
    try:
        price_alerts.run(supabase, active_price_alerts, frames)
    except Exception as exc:  # noqa: BLE001  (the worker's other jobs never wait on price alerts)
        print(f"Price alerts failed: {str(exc)[:160]}")
    try:      # 🌐 the AI text is also written in each language an account has chosen (sentiment.set_languages)
        import i18n
        import sentiment as _sentiment

        _sentiment.set_languages({i18n.account_language(p.get("settings") if isinstance(p.get("settings"), dict) else {})
                                  for p in all_user_prefs})
        print(f"Sentiment languages besides English: {', '.join(_sentiment.languages()) or 'none'}")
    except Exception as exc:
        print(f"Sentiment languages not read: {exc}")
    refresh_due_sentiment(supabase, catalog)
    logos, asset_sentiment = load_asset_details(supabase, catalog)
    market_scores = load_market_scores(supabase)
    try:      # each market's latest change of held colour (market sentiment alerts by borders, 2 Dec 2026)
        from alerts import load_market_events
        market_events = load_market_events(supabase)
    except Exception as exc:
        print(f"Market sentiment changes not read: {str(exc)[:120]}")
        market_events = {}

    if not all_user_prefs:
        print("No user preferences found.")
        refresh_extras(supabase, catalog, price_catalog)
        print("Background alert check finished.")
        return

    alerts_res = supabase.table("alert_preferences").select("*").execute()
    alerts_map = {row["user_id"]: row for row in (alerts_res.data or [])}

    # Trend, Stretch and Flow alerts are built-in Prism scans (builtin_alerts.py), run at each daily close on the
    # stored bars. Until sql/2026-11-10_prism_builtin_alerts.sql is run, the old check below still does it.
    import builtin_alerts
    from digest import digest_due

    builtin_store = builtin_alerts.Store(supabase)
    try:
        builtins_by_owner = builtin_store.builtin_scans()
    except Exception as exc:
        builtins_by_owner = None
        print(f"Built-in alert scans not installed yet (run sql/2026-11-10_prism_builtin_alerts.sql): {str(exc)[:120]}")

    def stored_frame(kind, asset_id):
        stored_kind = "Crypto" if kind == "crypto" else "Stock"
        return slice_history(frames.get((stored_kind, canonical_asset_id(stored_kind, asset_id))),
                             signals_v2.SCORING_BARS)

    shared_readings = builtin_alerts.Readings(stored_frame)
    now_utc = datetime.now(timezone.utc)

    for user_pref in all_user_prefs:
        user_id = user_pref["user_id"]
        # An account with no saved alert settings gets the new-account defaults:
        # asset and market alerts, in a daily digest only.
        alert_config = alerts_map.get(user_id, {
            "enabled": True,
            "min_score_alert": 70,
            "max_score_alert": 30,
            "market_alerts_enabled": True,
            "instant_email": False,
            "digest_enabled": True,
            "digest_watchlist": True,
            "digest_hour": 8,
        })
        settings = user_pref.get("settings") if isinstance(user_pref.get("settings"), dict) else {}
        i18n.set_language(i18n.account_language(settings))      # this account's alerts and emails in its language
        alert_config = {**alert_config, **{key: settings.get(key) for key in READING_SETTINGS_KEYS}}
        crypto_list, stock_list, _days_history = _watchlist(user_pref)
        builtin_out = {"notes": []}
        if builtins_by_owner is not None:
            try:
                mine = builtin_store.sync(user_id, builtins_by_owner.setdefault(user_id, {}), alert_config, stock_list)
                builtin_out = builtin_alerts.run_account(builtin_store, user_id, list(mine.values()),
                                                         (crypto_list, stock_list), shared_readings, now=now_utc)
                if builtin_out.get("ran"):
                    print(f"Built-in alerts for {tag(user_id)}: {builtin_out['ran']} runs, {len(builtin_out['notes'])} alerts")
            except Exception as exc:
                print(f"Built-in alerts failed for user {tag(user_id)}: {str(exc)[:200]}")
            # The old every-pass check of the three readings is off: market sentiment alerts only.
            alert_config = {**alert_config, "enabled": False, "stretch_alert_on": False, "flow_alert_on": False}
        summary_only = alert_config.get("digest_enabled") and alert_config.get("digest_watchlist") is not False
        if not builtin_out["notes"] and (
            not any(reading_alert_on(alert_config, reading) for reading in READING_ALERTS)
            and not alert_config.get("market_alerts_enabled")
            and not summary_only
        ):
            continue
        markets = market_rows(market_scores, followed_markets(user_pref), market_events)
        # The readings are only worked out when something here needs them: the daily digest's watchlist summary,
        # or the old alert check before the built-in scans are installed.
        need_readings = builtins_by_owner is None or digest_due(alert_config, now_utc) == "send"
        # The asset rows (price, sentiment, readings) are only built when an email or the digest will use them, so
        # a quiet pass reads no stored price histories at all.
        need_rows = need_readings or bool(builtin_out["notes"])
        results = []
        print(f"Checking assets for {tag(user_id)}")

        for kind, assets, name_for in ((
            ("Crypto", crypto_list, lambda asset_id, name: name),
            ("Stock", stock_list, lambda asset_id, name: f"{name} ({asset_id})"),
        ) if need_rows else ()):
            for asset_id, name in assets.items():
                frame = frames.get((kind, canonical_asset_id(kind, asset_id)))
                scored = slice_history(frame, signals_v2.SCORING_BARS)
                readings = {}
                if need_readings:
                    try:
                        readings = _score_asset(scored, kind)
                    except Exception as exc:
                        print(f"Scoring failed for {asset_id}: {exc}")
                        continue
                    if readings is None:
                        continue
                market = "crypto" if kind == "Crypto" else "stock"
                results.append({
                    "key": asset_id,
                    "symbol": name_for(asset_id, name),
                    **readings,
                    "logo": logos.get(asset_market_key(kind, asset_id), ""),
                    "price": last_price(frame),
                    "change": day_change(frame),
                    "sentiment": asset_sentiment.get(asset_market_key(kind, asset_id)),
                    "market": market,
                    "market_score": market_scores.get(market),
                })

        try:
            opened = evaluate_alerts(
                supabase,
                user_id,
                results,
                alert_config,
                notify_email=user_email(supabase, user_id),
                send_email=send_alert_email,
                markets=markets,
            )
        except Exception as exc:
            print(f"Alerts failed for user {tag(user_id)}: {exc}")
            continue
        for alert in opened:
            print(f"Opened {alert['alert_type']} for {alert['asset_name']}")
        if builtin_out["notes"] and (alert_config.get("instant_email") is not False or builtin_out.get("instant")):
            try:      # the built-in alerts' instant emails, with price, sentiment and the market's mood as before
                _email_open_crossings(supabase, user_id, user_email(supabase, user_id), send_alert_email,
                                      logos_by_symbol(results), facts_by_symbol(results))
            except Exception as exc:
                print(f"Built-in alert emails failed for user {tag(user_id)}: {str(exc)[:160]}")

        digest_state = send_due_digest(
            supabase,
            user_id,
            alert_config,
            results,
            user_email(supabase, user_id) if alert_config.get("digest_enabled") else None,
            send_digest_email,
            (os.getenv("APP_URL") or "https://app.marketnavi.ai").strip(),
            markets=markets,
        )
        if digest_state in ("sent", "error", "start"):
            print(f"Daily digest for user {tag(user_id)}: {digest_state}")

    i18n.set_language(None)
    # Prism scheduled scans (docs/design/lattice_prism.md §5.2): after all existing work, in the time left.
    try:
        import prism_scans

        prism_summary = prism_scans.run_from_worker(
            supabase, all_user_prefs, alerts_map, send_email=send_alert_email,
            email_of=lambda uid: user_email(supabase, uid))
        print(f"Radar scans: {prism_summary}")
    except Exception as exc:
        print(f"Radar scans skipped: {str(exc)[:200]}")

    # Table columns that read 4-hour, hourly or weekly candles (column_answers.py): only the answers are saved.
    try:
        import column_answers

        print(f"Table columns: {column_answers.run_from_worker(supabase, all_user_prefs)}")
    except Exception as exc:
        print(f"Table columns skipped: {str(exc)[:200]}")

    # Trade Log (tradelog_sync.py): new connections, Refresh requests and the daily sync, then missing snapshots.
    try:
        import tradelog_sync

        print(f"Trade Log: {tradelog_sync.run_from_worker(supabase)}")
    except Exception as exc:
        print(f"Trade Log skipped: {str(exc)[:200]}")

    # Open positions onto the watchlist, for members who turned it on (tradelog_autowatch.py): counts only.
    try:
        import tradelog_autowatch

        print(f"Watchlist from positions: {tradelog_autowatch.run(supabase)}")
    except Exception as exc:
        print(f"Watchlist from positions skipped: {str(exc)[:200]}")

    # Weekly reviews asked for in the new app (it holds no AI keys): written here, counts only in the log.
    try:
        import tradelog_reviews

        print(f"Trade Log reviews: {tradelog_reviews.run_pending(supabase)}")
    except Exception as exc:
        print(f"Trade Log reviews skipped: {str(exc)[:200]}")

    # The Journal's weekly and monthly reviews (journal_review.py): due ones asked for hourly, waiting ones written.
    try:
        import journal_review

        print(f"Journal reviews: {journal_review.run(supabase, datetime.now(timezone.utc).minute)}")
    except Exception as exc:
        print(f"Journal reviews skipped: {str(exc)[:200]}")

    # 📰 The news wire (news_wire.py): every 10 minutes the market news, grouped into stories and kept (News Flow).
    try:
        import news_wire

        print(f"News wire: {news_wire.run(supabase, datetime.now(timezone.utc).minute)}")
    except Exception as exc:
        print(f"News wire skipped: {type(exc).__name__}: {str(exc)[:160]}")

    # 📢 Breaking news (breaking_news.py): right after the wire, from Ripples' stories: a draft bulletin for an admin
    # when a massive story is spreading.
    try:
        import breaking_news

        print(f"Breaking news: {breaking_news.run(supabase, datetime.now(timezone.utc).minute)}")
    except Exception as exc:
        print(f"Breaking news skipped: {str(exc)[:200]}")
    # 🚦 The freshness watch (freshness.watch): every 15 minutes, each kind of shared data against how old it may be.
    try:
        import freshness

        kept = [asset_market_key(k, a) for k, a in price_catalog]      # only what this worker prices
        print(f"Freshness: {freshness.watch(supabase, datetime.now(timezone.utc).minute, kept=kept)}")
    except Exception as exc:
        print(f"Freshness watch skipped: {type(exc).__name__}")

    # ⚓ The crew in Social (crew_posts.py): a few posts a day from the app's own readings, and any approved ones out.
    try:
        import crew_posts

        print(f"Crew: {crew_posts.run(supabase)}")
    except Exception as exc:
        print(f"Crew skipped: {type(exc).__name__}: {str(exc)[:160]}")

    # 🌊 News alerts (news_alerts.py): right after the wire, each member's assets against the news (counts only).
    try:
        import news_alerts

        print(f"News alerts: {news_alerts.run(supabase, datetime.now(timezone.utc).minute)}")
    except Exception as exc:
        print(f"News alerts skipped: {type(exc).__name__}: {str(exc)[:160]}")

    # 💵 Ex-dividend alerts (dividend_alerts.py, off unless a member switches them on): once an hour.
    if datetime.now(timezone.utc).minute < 10:
        try:
            import dividend_alerts

            print(f"Ex-dividend alerts: {dividend_alerts.run(supabase)}")
        except Exception as exc:
            print(f"Ex-dividend alerts skipped: {type(exc).__name__}: {str(exc)[:160]}")

    # 🔔 Analyst changes, insider cluster buys, crowded futures and share splits (insight_alerts.py): once an hour.
    if 10 <= datetime.now(timezone.utc).minute < 20:
        try:
            import insight_alerts

            print(f"Insight alerts: {insight_alerts.run(supabase)}")
        except Exception as exc:
            print(f"Insight alerts skipped: {type(exc).__name__}: {str(exc)[:160]}")

    # 🌊 Early re-reads (early_reread.py): when Ripples sees something big break about a watched asset or a market,
    # its balanced sentiment reading is made again now instead of waiting for its 12-hour turn.
    try:
        import early_reread

        print(f"Early re-reads: {early_reread.run(supabase, catalog, datetime.now(timezone.utc).minute)}")
    except Exception as exc:
        print(f"Early re-reads skipped: {type(exc).__name__}: {str(exc)[:160]}")

    refresh_extras(supabase, catalog, price_catalog)
    print("Background alert check finished.")


if __name__ == "__main__":
    import db_meter

    db_meter.install()
    try:
        run_background_checks()
    finally:
        db_meter.report("alerts run")
