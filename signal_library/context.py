"""
Data access for the Signal Library, kept apart from the calculations.

A DataContext loads each input once per evaluation pass and hands the same object to every
signal that needs it, so ten signals on 4h candles cause one candle fetch and one indicator pass.
Signals never fetch anything themselves; tests pass in their own loaders.

Data keys a definition can require:
    "candles"        closed and forming candles for the signal's timeframe, with the standard
                     indicator columns from scoring.calculate_indicators (same formulas as the charts)
    "derivatives"    hourly open interest, long/short ratio, funding and liquidations for a coin
                     (the stored Leverage & liquidations record; about 7 days, refreshed hourly)
    "capital_flows"  stored capital-flow observations (append-only, with first-seen times)
    "sentiment"      stored headline-sentiment observations (sentiment_history: score, recorded_at, model,
                     coverage, and first_seen_at once that column exists)
    "tides"          the daily Tides readings (tides_store.py: the saved history, then the daily record), each row
                     with recorded_at and first_seen_at, plus the scheduled major release days (Fed, CPI, jobs)
    "options"        stored options max-pain snapshots (options_pain: one row per expiry per snapshot, with
                     recorded_at, spot, max_pain, open interest and first_seen_at)
"""

from __future__ import annotations

from typing import Callable

import pandas as pd

import chart_data

# The longest range each timeframe can load (the chart's own limits).
RANGE_FOR = {"15m": "1M", "30m": "1M", "1h": "1Y", "4h": "1Y", "12h": "1Y", "1D": "1Y", "1W": "All"}


def default_candle_loader(kind: str, asset_id: str, timeframe: str) -> dict:
    """chart_data candles plus the standard indicators. Returns the chart_data dict with "frame"."""
    from scoring import calculate_indicators

    loaded = chart_data.load_candles(kind, asset_id, timeframe, RANGE_FOR[timeframe])
    if loaded.get("error"):
        return loaded
    candles = loaded["candles"]
    frame = calculate_indicators(candles[["open", "high", "low", "close", "volume"]])
    frame["forming"] = candles["forming"]
    loaded["frame"] = frame
    return loaded


class DataContext:
    """Inputs for one subject. kind is "crypto" or "equity" (or "market" for market-level subjects)."""

    def __init__(self, kind: str, asset_id: str, *, candle_loader: Callable | None = None,
                 derivatives_loader: Callable | None = None, flows_loader: Callable | None = None, now=None,
                 sentiment_loader: Callable | None = None, options_loader: Callable | None = None,
                 tides_loader: Callable | None = None, news_loader: Callable | None = None,
                 drivers_loader: Callable | None = None):
        self.kind = kind
        self.asset_id = asset_id
        self.now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC")
        if self.now.tzinfo is None:
            self.now = self.now.tz_localize("UTC")
        self._candle_loader = candle_loader or default_candle_loader
        self._derivatives_loader = derivatives_loader
        self._flows_loader = flows_loader
        self._sentiment_loader = sentiment_loader
        self._options_loader = options_loader
        self._tides_loader = tides_loader
        self._news_loader = news_loader
        self._drivers_loader = drivers_loader      # None: the live drivers file (signals_drivers.LOADER)
        self._memo: dict = {}

    @property
    def subject(self) -> str:
        return f"{self.kind}:{self.asset_id}"

    def candles(self, timeframe: str) -> dict:
        key = ("candles", timeframe)
        if key not in self._memo:
            try:
                self._memo[key] = self._candle_loader(self.kind, self.asset_id, timeframe)
            except Exception as exc:  # one failed input never breaks the other signals
                self._memo[key] = {"error": f"Could not load {timeframe} candles ({exc})"}
        return self._memo[key]

    def candles_of(self, asset_id: str, timeframe: str) -> dict:
        """Another asset's candles of the same kind, e.g. a benchmark (phase 5: relative strength)."""
        if asset_id == self.asset_id:
            return self.candles(timeframe)
        key = ("candles_of", asset_id, timeframe)
        if key not in self._memo:
            try:
                self._memo[key] = self._candle_loader(self.kind, asset_id, timeframe)
            except Exception as exc:
                self._memo[key] = {"error": f"Could not load {asset_id} {timeframe} candles ({exc})"}
        return self._memo[key]

    def derivatives(self) -> dict:
        if "derivatives" not in self._memo:
            if self._derivatives_loader is None:
                self._memo["derivatives"] = {"error": "No derivatives data source configured"}
            else:
                try:
                    self._memo["derivatives"] = self._derivatives_loader(self.kind, self.asset_id)
                except Exception as exc:
                    self._memo["derivatives"] = {"error": f"Could not load derivatives ({exc})"}
        return self._memo["derivatives"]

    def capital_flows(self, source: str, series: str, subject: str) -> dict:
        key = ("flows", source, series, subject)
        if key not in self._memo:
            if self._flows_loader is None:
                self._memo[key] = {"error": "No capital-flow data source configured"}
            else:
                try:
                    self._memo[key] = self._flows_loader(source, series, subject)
                except Exception as exc:
                    self._memo[key] = {"error": f"Could not load capital flows ({exc})"}
        return self._memo[key]

    def sentiment(self, subject_key: str) -> dict:
        key = ("sentiment", subject_key)
        if key not in self._memo:
            if self._sentiment_loader is None:
                self._memo[key] = {"error": "No sentiment data source configured"}
            else:
                try:
                    self._memo[key] = self._sentiment_loader(subject_key)
                except Exception as exc:
                    self._memo[key] = {"error": f"Could not load sentiment ({exc})"}
        return self._memo[key]

    def options(self, subject_key: str) -> dict:
        key = ("options", subject_key)
        if key not in self._memo:
            if self._options_loader is None:
                self._memo[key] = {"error": "No options data source configured"}
            else:
                try:
                    self._memo[key] = self._options_loader(subject_key)
                except Exception as exc:
                    self._memo[key] = {"error": f"Could not load options snapshots ({exc})"}
        return self._memo[key]

    def tides(self) -> dict:
        if "tides" not in self._memo:
            try:
                if self._tides_loader is None:
                    import tides_store

                    self._memo["tides"] = tides_store.load()
                else:
                    self._memo["tides"] = self._tides_loader()
            except Exception as exc:
                self._memo["tides"] = {"error": f"Could not load Tides readings ({exc})"}
        return self._memo["tides"]

    def drivers(self) -> dict:
        """The commodity and forex drivers: the newest file and its history, each value with when it was first seen
        (cf_drivers.py). The signals count a value only from that time (24 Dec 2026: one way in for every context,
        so a funnel replay reads the same data the live page does, cut at its time)."""
        if "drivers" not in self._memo:
            try:
                if self._drivers_loader is None:
                    from signal_library import signals_drivers

                    self._memo["drivers"] = signals_drivers.LOADER()
                else:
                    self._memo["drivers"] = self._drivers_loader()
            except Exception as exc:
                self._memo["drivers"] = {"error": f"Could not load the drivers ({exc})"}
        return self._memo["drivers"]

    def news(self) -> dict:
        """The asset's stories from Ripples' news wire, and the widely carried market stories (signals_news.py)."""
        if "news" not in self._memo:
            if self._news_loader is None:
                self._memo["news"] = {"error": "No news source configured."}
            else:
                try:
                    self._memo["news"] = self._news_loader(self.kind, self.asset_id)
                except Exception as exc:
                    self._memo["news"] = {"error": f"Could not load news ({exc})"}
        return self._memo["news"]

    def fingerprint(self, requires: tuple, timeframe: str) -> str:
        """Changes when the data a signal depends on changes, so cached results expire correctly."""
        parts = []
        if "candles" in requires:
            loaded = self.candles(timeframe)
            frame = loaded.get("frame")
            if frame is not None and len(frame):
                parts.append(f"{timeframe}:{len(frame)}:{frame.index[-1]}:{float(frame['close'].iloc[-1])}")
            else:
                parts.append(f"{timeframe}:none")
        if "derivatives" in requires:
            parts.append(str((self.derivatives() or {}).get("updated_at")))
        if "options" in requires:
            from .signals_options import subject_key

            key = subject_key(self)
            rows = (self.options(key).get("rows") or []) if key else []
            parts.append(f"options:{key}:{len(rows)}:{max((str(r.get('recorded_at')) for r in rows), default='')}"
                         f":{self.now.value}")
        if "clock" in requires:              # readings that count from today (18 Dec 2026): a new answer each day
            from .signals_tides import day_zone

            now = self.now if self.now.tzinfo else self.now.tz_localize("UTC")
            parts.append(f"clock:{now.tz_convert(day_zone(self.kind, self.asset_id)).date()}")
        if "tides" in requires:
            rows = self.tides().get("rows") or []
            parts.append(f"tides:{len(rows)}:{rows[-1].get('first_seen_at') if rows else ''}:{self.now.value}")
        return "|".join(parts)


def confirmed_frame(loaded: dict) -> pd.DataFrame | None:
    """Closed candles only."""
    frame = loaded.get("frame") if loaded else None
    if frame is None or frame.empty:
        return None
    if "forming" in frame.columns:
        frame = frame[~frame["forming"].astype(bool)]
    return frame
