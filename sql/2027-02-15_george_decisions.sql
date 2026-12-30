-- 🧭 What the member decided on George's page (docs/design/whole_trade.md G; 30 Dec 2026): an idea or a change to a position they
-- dismissed (and why), snoozed, or went ahead with. Written only by the data service, once; afterwards only undone_at and done_at can
-- be set, once each. A member reads only their own. The Journal shows them as trades taken and not taken.
-- Safe to run more than once.

create table if not exists public.george_decisions (
    id bigint generated always as identity primary key,
    request_id uuid not null unique,                                         -- a double tap writes once
    user_id uuid not null references auth.users (id) on delete cascade,
    connection_id uuid references public.trade_connections (id) on delete cascade,
    plan_id bigint references public.trade_ticket_plans (id) on delete cascade,
    subject text not null check (subject in ('idea', 'position')),
    what text not null check (what in ('dismissed', 'snoozed', 'acted')),
    action text check (action in ('buy', 'short', 'close', 'part', 'raise')),
    asset_key text not null check (char_length(asset_key) <= 90),
    symbol text not null default '' check (char_length(symbol) <= 60),
    side text not null check (side in ('long', 'short')),
    style text check (style in ('swing', 'long', 'hold')),
    position_ids text[] not null default '{}',
    reason text not null default '' check (char_length(reason) <= 60),
    words text not null default '' check (char_length(words) <= 1000),
    agree text check (agree in ('yes', 'partly', 'no')),
    score smallint,
    answers jsonb,
    advice jsonb not null default '{}'::jsonb check (pg_column_size(advice) < 12000),   -- the advice and the figures as they stood
    price numeric,
    units_before numeric,
    breakout_at timestamptz,                                                 -- the close an idea was about
    snooze_until timestamptz,
    created_at timestamptz not null default now(),
    undone_at timestamptz,
    done_at timestamptz,                                                     -- when the platform showed it
    check (subject = 'idea' or connection_id is not null),
    check (what <> 'snoozed' or snooze_until is not null),
    check (undone_at is null or done_at is null)
);
create index if not exists george_decisions_user on public.george_decisions (user_id, created_at desc);
create index if not exists george_decisions_open on public.george_decisions (user_id, asset_key, side) where undone_at is null;
create index if not exists george_decisions_connection on public.george_decisions (connection_id);
create index if not exists george_decisions_plan on public.george_decisions (plan_id);

create or replace function public.george_decisions_keep()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    if (to_jsonb(new) - 'undone_at' - 'done_at') is distinct from (to_jsonb(old) - 'undone_at' - 'done_at')
       or (old.undone_at is not null and new.undone_at is distinct from old.undone_at)
       or (old.done_at is not null and new.done_at is distinct from old.done_at) then
        raise exception 'a decision is written once and never changed';
    end if;
    return new;
end;
$$;
drop trigger if exists george_decisions_keep on public.george_decisions;
create trigger george_decisions_keep before update on public.george_decisions
    for each row execute function public.george_decisions_keep();

alter table public.george_decisions enable row level security;
drop policy if exists "own george decisions" on public.george_decisions;
create policy "own george decisions" on public.george_decisions for select to authenticated using (auth.uid() = user_id);
revoke all on public.george_decisions from public, anon, authenticated;
grant select on public.george_decisions to authenticated;
grant all on public.george_decisions to service_role;
