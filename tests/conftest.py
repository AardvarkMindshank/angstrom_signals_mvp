"""Shared test settings.

Most signal tests run on fixed synthetic candles that end years ago, read with today's clock. The old-prices rule
(signal_library.engine, 13 Dec 2026) would rightly call those prices out of date, so it is switched off for tests
unless a test is marked `age_check` (tests/test_signal_fixes_group1.py checks the rule itself).
"""

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "age_check: keep the old-prices rule on for this test")


@pytest.fixture(autouse=True)
def _old_prices_rule(request, monkeypatch):
    from signal_library import engine

    monkeypatch.setattr(engine, "CHECK_AGE", request.node.get_closest_marker("age_check") is not None)
