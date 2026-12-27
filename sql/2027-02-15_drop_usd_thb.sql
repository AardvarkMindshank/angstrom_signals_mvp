-- USD/THB leaves the app (27 Dec 2026, Angus): there is no source for Thailand's interest rate, so its forex funnels
-- could never answer. Every member was given it on 9 Dec (cf_starter_list), so it is taken out of every watchlist and out
-- of the list new accounts start with. Any price alert on it is switched off (kept, not removed). Safe to run again.

create or replace function public.cf_starter_list()
returns jsonb
language sql
immutable
as $$
    select '{"GC=F": "Gold", "SI=F": "Silver", "PL=F": "Platinum", "PA=F": "Palladium", "HG=F": "Copper", "CL=F": "WTI crude oil", "BZ=F": "Brent crude oil", "NG=F": "Natural gas", "RB=F": "Gasoline", "ZW=F": "Wheat", "ZC=F": "Corn", "ZS=F": "Soybeans", "KC=F": "Coffee", "SB=F": "Sugar", "CC=F": "Cocoa", "CT=F": "Cotton", "EURUSD=X": "EUR/USD", "USDJPY=X": "USD/JPY", "GBPUSD=X": "GBP/USD", "AUDUSD=X": "AUD/USD", "USDCHF=X": "USD/CHF", "USDCAD=X": "USD/CAD", "NZDUSD=X": "NZD/USD", "EURGBP=X": "EUR/GBP", "EURJPY=X": "EUR/JPY", "GBPJPY=X": "GBP/JPY", "AUDJPY=X": "AUD/JPY", "USDCNY=X": "USD/CNY", "USDMXN=X": "USD/MXN", "USDINR=X": "USD/INR", "DX-Y.NYB": "US dollar index"}'::jsonb
$$;

update public.user_preferences
   set stock_watchlist = stock_watchlist - 'USDTHB=X'
 where stock_watchlist ? 'USDTHB=X';

update public.price_alerts
   set active = false
 where active and asset_key = 'Stock|USDTHB=X';
