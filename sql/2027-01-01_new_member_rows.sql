-- Every account gets its settings rows (1 Dec 2026). Safe to run more than once.
--
-- The classic app made a member's user_preferences row (watchlists and settings) the first time they opened it; the
-- new app only changes that row, so an account made since then (a new beta member) had none: their settings and
-- watchlist changes saved nothing, and no Passage Plan was made for them. alert_preferences (time zone, daily
-- summary, alerts) was the same. Now each new account gets both rows the moment it is made, and every existing
-- account without them gets them now, with the classic app's starting watchlists and settings.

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
            '{"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA", "TSLA": "Tesla", "GOOGL": "GOOGL"}'::jsonb,
            '{"rsi": 1.0, "stochastic": 1.0, "sma": 1.0, "adx": 1.0, "macd": 1.0, "ichimoku": 1.0, "bb": 1.0,
              "volume": 1.0, "obv": 1.0, "performance": 1.0}'::jsonb,
            '{}'::jsonb,
            '{"days_history": 200, "show_reasons": true, "show_extra_metrics": true, "show_period_changes": true,
              "trade_crypto": true, "trade_equities": true}'::jsonb)
    on conflict (user_id) do nothing;
    insert into public.alert_preferences (user_id) values (p_user) on conflict (user_id) do nothing;
$$;

revoke all on function public.ensure_member_rows(uuid) from public, anon, authenticated;

create or replace function public.new_member_rows()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    begin
        perform public.ensure_member_rows(new.id);
    exception when others then
        null;                              -- never stop a sign-up; the app makes the rows on first save instead
    end;
    return new;
end;
$$;

drop trigger if exists new_member_rows on auth.users;
create trigger new_member_rows after insert on auth.users
    for each row execute function public.new_member_rows();

-- Everyone who has neither row yet.
select public.ensure_member_rows(u.id)
from auth.users u
where not exists (select 1 from public.user_preferences p where p.user_id = u.id)
   or not exists (select 1 from public.alert_preferences a where a.user_id = u.id);
