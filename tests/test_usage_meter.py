import usage_meter as um


def test_requests_and_bytes_are_counted_per_table_and_rpc():
    um._seen.clear()
    um.record("https://x.supabase.co/rest/v1/asset_market?select=prices&asset_key=eq.Crypto%7Cbitcoin", 30000)
    um.record("https://x.supabase.co/rest/v1/asset_market?select=closes", 2000)
    um.record("https://x.supabase.co/rest/v1/rpc/price_health_rows", 500)
    line = um.summary()
    assert line.startswith("Database use this run: 3 requests")
    assert "asset_market 2× 31 KB" in line and "rpc price_health_rows 1×" in line
    assert "bitcoin" not in line                      # names of tables only, never what was asked for


def test_writes_are_counted_apart_from_reads():
    um._seen.clear()
    um.record("https://x.supabase.co/rest/v1/asset_market?on_conflict=asset_key", 0, "POST")
    um.record("https://x.supabase.co/rest/v1/asset_market?select=closes", 100, "GET")
    assert set(um._seen) == {"asset_market (write)", "asset_market"}


def test_stored_prices_waiting_to_be_read_come_in_one_request(monkeypatch):
    import shared_refresh as sr

    calls = []
    monkeypatch.setattr(sr, "load_shared_market", lambda db, keys: calls.append(list(keys)) or {k: {"k": k} for k in keys})
    monkeypatch.setattr(sr, "frame_from_row", lambda row: list(range(20)) if row else None)
    frames = sr.StoredFrames(None)
    for i in range(5):
        frames.later("Crypto", f"c{i}", f"Crypto|c{i}")
    assert frames.get(("Crypto", "c0")) is not None and frames.get(("Crypto", "c3")) is not None
    assert len(calls) == 1 and len(calls[0]) == 5


def test_prices_are_saved_a_few_per_request_and_never_mix_rows_without_readings(monkeypatch):
    import market_store as ms
    import stored_readings

    sent = []

    class T:
        def upsert(self, rows, **k):
            sent.append(rows if isinstance(rows, list) else [rows])
            return self

        def execute(self):
            return self

    class Db:
        def table(self, name):
            return T()

    monkeypatch.setattr(stored_readings, "remember_daily", lambda *a: None)
    rows = [{"asset_key": f"Crypto|c{i}", "prices": [], "readings": {"x": 1}} for i in range(14)]
    rows.append({"asset_key": "Crypto|bare", "prices": []})          # no readings worked out
    assert ms.save_price_payloads(Db(), rows) == 15
    assert len(sent) == 3                                            # 12 + 2 with readings, 1 without
    for part in sent:
        assert len({tuple(sorted(r)) for r in part}) == 1
