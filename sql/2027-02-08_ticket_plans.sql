-- 🎫 The trade ticket's own plan record (Angus, 21 Dec 2026). Written once, by the data service, when the ticket sends
-- a plan's orders (service/trade_ticket.py send_demo): the orders as sent (prices, amounts, safety exits, take profit
-- 1, request IDs), the style, the risk, and what the ticket showed at the time (readings, events). The plan itself can
-- never change afterwards (a trigger refuses it), so the Journal can always compare plan with outcome honestly. The
-- service adds what happens next: the eToro order and position IDs as they fill (links), when take profit 1 was
-- reached, the last safety exit it suggested (trail), and the cleanup reminder's state (nudged_at, snooze_until).
-- A member reads only their own; they change nothing directly (a snooze goes through the data service).
-- Safe to run more than once.

create table if not exists public.trade_ticket_plans (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users (id) on delete cascade,
    account text not null default 'demo' check (account in ('demo', 'real')),
    platform text not null default 'etoro' check (char_length(platform) <= 20),
    asset_key text not null check (char_length(asset_key) <= 90),
    symbol text not null default '' check (char_length(symbol) <= 40),
    instrument_id bigint,
    side text not null check (side in ('long', 'short')),
    style text not null check (style in ('swing', 'long')),
    created_at timestamptz not null default now(),
    plan jsonb not null,                                   -- written once: never changes
    links jsonb not null default '{}'::jsonb,              -- {"orders": [...], "positions": [...]} from eToro
    tp1_at timestamptz,                                    -- when take profit 1 was reached
    trail jsonb not null default '{}'::jsonb,              -- the last safety exit suggested, by position
    nudged_at timestamptz,                                 -- the last cleanup reminder for waiting orders
    snooze_until timestamptz,                              -- no cleanup reminder before this
    status text not null default 'open' check (status in ('open', 'done'))
);
create index if not exists trade_ticket_plans_user_open on public.trade_ticket_plans (user_id, status, created_at desc);

create or replace function public.trade_ticket_plans_keep()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    if new.plan is distinct from old.plan or new.user_id <> old.user_id or new.asset_key <> old.asset_key
       or new.side <> old.side or new.style <> old.style or new.created_at <> old.created_at
       or new.account <> old.account or new.platform is distinct from old.platform or new.symbol is distinct from old.symbol
       or new.instrument_id is distinct from old.instrument_id then
        raise exception 'a ticket plan is written once and never changed';
    end if;
    return new;
end;
$$;
drop trigger if exists trade_ticket_plans_keep on public.trade_ticket_plans;
create trigger trade_ticket_plans_keep before update on public.trade_ticket_plans
    for each row execute function public.trade_ticket_plans_keep();

alter table public.trade_ticket_plans enable row level security;
drop policy if exists "own ticket plans" on public.trade_ticket_plans;
create policy "own ticket plans" on public.trade_ticket_plans for select to authenticated using (auth.uid() = user_id);
revoke all on public.trade_ticket_plans from public, anon, authenticated;
grant select on public.trade_ticket_plans to authenticated;
grant all on public.trade_ticket_plans to service_role;
