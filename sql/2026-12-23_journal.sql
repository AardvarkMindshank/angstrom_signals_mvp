-- The Journal's daily log (29 Nov 2026). Safe to run more than once.
--
-- journal_days: one row per member per day (the member's own local day). What they planned that morning, and the
-- evening check-in: how the day felt (1 rough to 5 great), whether each plan point was kept, a few tags, and a note.
-- Only the member can read or change their own days. Trades are not copied here: the page reads them from the Trade
-- Log (trade_round_trips, trade_open_positions) by date.
--
-- plan: up to 8 points, each {"t": "Buy SOL near its 50-day", "s": "k" | "p" | "n" | null}
--       (kept, partly, not kept, not answered yet).

create table if not exists public.journal_days (
    user_id uuid not null references auth.users (id) on delete cascade,
    day date not null,
    mood smallint check (mood between 1 and 5),
    plan jsonb not null default '[]'::jsonb
        check (jsonb_typeof(plan) = 'array' and jsonb_array_length(plan) <= 8 and octet_length(plan::text) <= 4000),
    tags text[] not null default '{}' check (cardinality(tags) <= 12),
    note text not null default '' check (char_length(note) <= 4000),
    checked_in_at timestamptz,               -- when the evening check-in was first saved (null: only a plan so far)
    updated_at timestamptz not null default now(),
    primary key (user_id, day)
);

alter table public.journal_days enable row level security;

drop policy if exists "own journal days" on public.journal_days;
create policy "own journal days" on public.journal_days
    for all
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

revoke all on public.journal_days from public, anon;
grant select, insert, update, delete on public.journal_days to authenticated;
grant all on public.journal_days to service_role;

-- The page reads a month (or a week) of one member's days at a time.
create index if not exists journal_days_user_day on public.journal_days (user_id, day desc);

-- Trades by the day they were opened (the Journal's calendar and each day's trades).
create index if not exists trade_round_trips_user_opened on public.trade_round_trips (user_id, opened_at desc);
