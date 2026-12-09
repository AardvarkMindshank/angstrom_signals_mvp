-- 🛢️💱 Commodities and Forex start full (9 Dec 2026, Angus): every member's watchlist gets all 32 assets of the two
-- new markets (16 each), so their tabs are never empty; members remove the ones they don't want. Done once per account:
-- settings.cf_seeded marks it, so an asset someone removes is never put back. New accounts get them from the start
-- (ensure_member_rows, otherwise exactly as sql/2027-01-01_new_member_rows.sql). Names a member already has are kept.
-- Safe to run more than once.

create or replace function public.cf_starter_list()
returns jsonb
language sql
immutable
as $$
    select '{"GC=F": "Gold", "SI=F": "Silver", "PL=F": "Platinum", "PA=F": "Palladium", "HG=F": "Copper", "CL=F": "WTI crude oil", "BZ=F": "Brent crude oil", "NG=F": "Natural gas", "RB=F": "Gasoline", "ZW=F": "Wheat", "ZC=F": "Corn", "ZS=F": "Soybeans", "KC=F": "Coffee", "SB=F": "Sugar", "CC=F": "Cocoa", "CT=F": "Cotton", "EURUSD=X": "EUR/USD", "USDJPY=X": "USD/JPY", "GBPUSD=X": "GBP/USD", "AUDUSD=X": "AUD/USD", "USDCHF=X": "USD/CHF", "USDCAD=X": "USD/CAD", "NZDUSD=X": "NZD/USD", "EURGBP=X": "EUR/GBP", "EURJPY=X": "EUR/JPY", "GBPJPY=X": "GBP/JPY", "AUDJPY=X": "AUD/JPY", "USDCNY=X": "USD/CNY", "USDMXN=X": "USD/MXN", "USDINR=X": "USD/INR", "USDTHB=X": "USD/THB", "DX-Y.NYB": "US dollar index"}'::jsonb
$$;

create or replace function public.ensure_member_rows(p_user uuid)
returns void
language sql
security definer
set search_path = public
as $$
    insert into public.user_preferences (user_id, crypto_watchlist, stock_watchlist, scoring_weights, weight_profiles, settings)
    values (p_user,
            '{"bitcoin": "Bitcoin (BTC)", "ethereum": "Ethereum (ETH)", "solana": "Solana (SOL)", "cardano": "Cardano (ADA)",
              "ripple": "XRP", "polkadot": "Polkadot (DOT)", "sui": "Sui (SUI)"}'::jsonb,
            '{"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA", "TSLA": "Tesla", "GOOGL": "GOOGL"}'::jsonb
              || public.cf_starter_list(),
            '{"rsi": 1.0, "stochastic": 1.0, "sma": 1.0, "adx": 1.0, "macd": 1.0, "ichimoku": 1.0, "bb": 1.0,
              "volume": 1.0, "obv": 1.0, "performance": 1.0}'::jsonb,
            '{}'::jsonb,
            '{"days_history": 200, "show_reasons": true, "show_extra_metrics": true, "show_period_changes": true,
              "trade_crypto": true, "trade_equities": true, "cf_seeded": true}'::jsonb)
    on conflict (user_id) do nothing;
    insert into public.alert_preferences (user_id) values (p_user) on conflict (user_id) do nothing;
$$;


-- Everyone not yet given the list.
update public.user_preferences
   set stock_watchlist = public.cf_starter_list() || coalesce(stock_watchlist, '{}'::jsonb),
       settings = coalesce(settings, '{}'::jsonb) || '{"cf_seeded": true}'::jsonb
 where not coalesce(settings, '{}'::jsonb) ? 'cf_seeded';
