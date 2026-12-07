-- 💼 Portfolio value by day (7 Dec 2026): what each member's open positions were worth at each day's close and what
-- they paid for them, worked out by the background job (portfolio_daily.py) for the Journal's Daily log and Overview.
-- One small row per member per day (about 365 a year). Members read only their own rows. Safe to run more than once.
create table if not exists public.portfolio_daily (
    user_id uuid not null references auth.users (id) on delete cascade,
    day date not null,                                        -- the UTC date of the daily close
    value_usd numeric not null,
    paid_usd numeric not null,
    positions integer not null,
    unpriced integer not null default 0,                      -- positions valued at what was paid (no stored price)
    by_platform jsonb not null default '{}'::jsonb check (pg_column_size(by_platform) < 4000),
    by_asset jsonb not null default '{}'::jsonb check (pg_column_size(by_asset) < 60000),
    computed_at timestamptz not null default now(),
    primary key (user_id, day)
);

alter table public.portfolio_daily enable row level security;

drop policy if exists "own portfolio days" on public.portfolio_daily;
create policy "own portfolio days" on public.portfolio_daily
    for select
    to authenticated
    using (auth.uid() = user_id);

grant select on public.portfolio_daily to authenticated;
