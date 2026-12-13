-- 🔎 Asset insights (6 Dec 2026, the "New asset insights" mock-ups): the extra facts kept for each watched and funnel
-- asset (asset_insights.py, the background worker), the six new readings recorded every day so they can be tested
-- before they join the signal library (insight_readings), and the futures crowd's positioning recorded hourly by the
-- data service (crowding_hourly, service/crowding.py). Safe to run more than once. Adds three tables; changes
-- nothing else. Members read them; only the server writes.

create table if not exists public.asset_insights (
    asset_key text primary key,                  -- 'Stock|AAPL', 'Crypto|ethereum', or 'market:crypto'
    kind text not null default '',
    data jsonb not null default '{}'::jsonb,
    checked_at timestamptz not null default now()
);

alter table public.asset_insights enable row level security;
drop policy if exists "signed-in members read asset insights" on public.asset_insights;
create policy "signed-in members read asset insights" on public.asset_insights for select to authenticated using (true);
revoke all on public.asset_insights from public, anon;
grant select on public.asset_insights to authenticated;


create table if not exists public.insight_readings (
    asset_key text not null,
    day date not null,
    analyst_momentum int,
    target_room int,
    insider_buying int,
    squeeze int,
    earnings_drift int,
    dilution int,
    crowding int,
    primary key (asset_key, day)
);

alter table public.insight_readings enable row level security;
drop policy if exists "signed-in members read insight readings" on public.insight_readings;
create policy "signed-in members read insight readings" on public.insight_readings for select to authenticated using (true);
revoke all on public.insight_readings from public, anon;
grant select on public.insight_readings to authenticated;


create table if not exists public.crowding_hourly (
    symbol text not null,                        -- 'BTCUSDT'
    at timestamptz not null,
    all_long numeric,                            -- share of all accounts long (0..1)
    top_accounts_long numeric,                   -- share of the top 20% of accounts long
    top_position_long numeric,                   -- share of the top accounts' money long
    taker_buy numeric,                           -- aggressive buying in the hour (base asset)
    taker_sell numeric,
    funding numeric,
    crowding int,                                -- the Crowding reading, −100 (longs crowded) to +100 (the app shows it turned round since 13 Dec 2026)
    primary key (symbol, at)
);

alter table public.crowding_hourly enable row level security;
drop policy if exists "signed-in members read crowding" on public.crowding_hourly;
create policy "signed-in members read crowding" on public.crowding_hourly for select to authenticated using (true);
revoke all on public.crowding_hourly from public, anon;
grant select on public.crowding_hourly to authenticated;
