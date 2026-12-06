from datetime import date

import asset_insights as ai
import insider_history as ih


def test_name_key_matches_sec_and_yahoo_spellings():
    assert ih.name_key("Cook Timothy D") == ih.name_key("COOK TIMOTHY D.")


def test_quarters_stop_before_the_current_one():
    assert ih.quarters("2026q2", date(2026, 12, 6)) == ["2026q2", "2026q3"]


class _R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


def test_routine_marks_and_scoring():
    body = {"owners": {ih.name_key("Smith Jane"): ["2023-03", "2024-03", "2025-03"]}}
    ins = [{"kind": "buy", "date": "2026-03-10", "name": "SMITH JANE", "value": 500000},
           {"kind": "buy", "date": "2026-03-12", "name": "DOE JOHN", "value": 20000}]
    assert ai.routine_marks("XYZ", ins, get=lambda url: _R(200, body))
    assert ins[0]["routine"] is True and ins[1]["routine"] is False
    # one out-of-pattern buyer (30 + a little money) and one routine (5, no money)
    assert ai.insider_buying(ins, date(2026, 3, 20)) == ai._clamp(30 + 5 + 10 * __import__("math").log10(2))


def test_routine_marks_without_history_change_nothing():
    ins = [{"kind": "buy", "date": "2026-03-10", "name": "SMITH JANE", "value": 500000}]
    assert not ai.routine_marks("XYZ", ins, get=lambda url: _R(404))
    assert "routine" not in ins[0]
    assert ai.insider_buying(ins, date(2026, 3, 20)) > 30
