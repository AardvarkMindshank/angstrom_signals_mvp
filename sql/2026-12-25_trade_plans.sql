-- A trade's purpose and plan, for the Journal (29 Nov 2026). Safe to run more than once.
--
-- trade_plans: what the member says a trade is for, and their plan for it: the kind (follow a trend, buy a dip, a
-- short swing, a long-term hold, a hedge, a punt), a take-profit and a stop (prices), how long they mean to hold it
-- ("out by", in days; empty means no limit), how sure they are (1 to 5) and why, in their words.
-- One row per trade, keyed like the Trade log's own trades (the platform connection and the platform's position id),
-- so the plan set while a trade is open stays with it once it is closed. Only the member can read or change theirs.

create table if not exists public.trade_plans (
    user_id uuid not null references auth.users (id) on delete cascade,
    connection_id uuid not null references public.trade_connections (id) on delete cascade,
    position_id text not null check (char_length(position_id) <= 40),
    kind text not null check (kind in ('trend', 'dip', 'swing', 'hold', 'hedge', 'punt')),
    take_profit numeric check (take_profit is null or take_profit > 0),
    stop numeric check (stop is null or stop > 0),
    out_days integer check (out_days is null or out_days between 1 and 3650),
    sure smallint check (sure is null or sure between 1 and 5),
    why text not null default '' check (char_length(why) <= 1000),
    set_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    primary key (user_id, connection_id, position_id)
);

alter table public.trade_plans enable row level security;

drop policy if exists "own trade plans" on public.trade_plans;
create policy "own trade plans" on public.trade_plans
    for all
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

revoke all on public.trade_plans from public, anon;
grant select, insert, update, delete on public.trade_plans to authenticated;
grant all on public.trade_plans to service_role;
