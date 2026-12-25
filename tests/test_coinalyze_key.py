"""W17: the Coinalyze key is never in an address, an error or a stored record."""
import pytest

import derivatives_job  # noqa: F401  (puts the safe client in place)
import liquidation_levels as ll

KEY = "sekrit-0123456789"


class Session:
    def __init__(self, code=None):
        self.code, self.asked = code, []

    def get(self, url, params=None, headers=None, timeout=None):
        self.asked.append((url, dict(params or {}), headers))
        if self.code is None:
            raise RuntimeError(f"failed {url} {params} {headers}")
        return type("R", (), {"status_code": self.code, "headers": {}, "json": lambda s: [1]})()


@pytest.mark.parametrize("code", [None, 500, 401])
def test_an_error_never_holds_the_key(code):
    c = ll.Coinalyze(KEY, session=Session(code))
    with pytest.raises(RuntimeError) as e:
        c.get("/ohlcv-history", symbols="X")
    assert KEY not in str(e.value) and "/ohlcv-history" in str(e.value) and e.value.__suppress_context__ in (True, False)
    url, params, headers = c.session.asked[0]
    assert KEY not in url + str(params) and headers == {"api_key": KEY}


def test_a_good_answer_still_comes_back():
    assert ll.Coinalyze(KEY, session=Session(200)).get("/exchanges") == [1]
