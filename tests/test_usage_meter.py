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
