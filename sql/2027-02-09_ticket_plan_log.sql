-- 🎫 The trade ticket's plans on every platform, and their own log (Angus, 21 Dec 2026). Safe to run more than once.
--
-- 1. events: what happened to the plan, with times (fills, cancels, safety-exit moves, take profit 1, reminders,
--    closes), written by the data service's watcher, so a trade's page can set the plan against what happened.
-- 2. A real account can't send from the ticket yet, so its plan is saved "prepared" (connection_id: which of the
--    member's platform connections it is for). The Trade log's sync links it to the new position when it appears
--    (same asset and side) and fills the Journal's purpose; one nobody opened turns "expired" after 14 days.
-- 3. trade_purpose_nudges: the one reminder per position opened with no purpose (tradelog_purpose.py).

alter table public.trade_ticket_plans add column if not exists events jsonb not null default '[]'::jsonb;
alter table public.trade_ticket_plans add column if not exists connection_id uuid references public.trade_connections (id) on delete cascade;
alter table public.trade_ticket_plans drop constraint if exists trade_ticket_plans_status_check;
alter table public.trade_ticket_plans add constraint trade_ticket_plans_status_check
    check (status in ('prepared', 'open', 'done', 'expired'));
create index if not exists trade_ticket_plans_prepared on public.trade_ticket_plans (connection_id, status) where status = 'prepared';

create table if not exists public.trade_purpose_nudges (
    user_id uuid not null references auth.users (id) on delete cascade,
    connection_id uuid not null references public.trade_connections (id) on delete cascade,
    position_id text not null check (char_length(position_id) <= 40),
    sent_at timestamptz not null default now(),
    primary key (connection_id, position_id)
);
alter table public.trade_purpose_nudges enable row level security;
revoke all on public.trade_purpose_nudges from public, anon, authenticated;
grant all on public.trade_purpose_nudges to service_role;
