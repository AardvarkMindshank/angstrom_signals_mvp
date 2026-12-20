-- 🧪 Demo trades in the Journal (Angus, 21 Dec 2026). Trades on the eToro demo account are kept in their own tables,
-- shaped like the real ones (trade_round_trips, trade_open_positions), so they can never mix into real results,
-- stats, alerts or George: only the Journal and Trade Log read them, when the member picks "Demo". The data
-- service fills them from eToro's demo trade history with the member's demo key (service/demo_journal.py). A member
-- reads and deletes only their own ("Delete all demo trades"). Safe to run more than once.

create table if not exists public.demo_round_trips
    (like public.trade_round_trips including defaults including constraints including identity);
alter table public.demo_round_trips alter column connection_id drop not null;
create unique index if not exists demo_round_trips_user_position on public.demo_round_trips (user_id, position_id);
create index if not exists demo_round_trips_user_closed on public.demo_round_trips (user_id, closed_at desc);

create table if not exists public.demo_open_positions
    (like public.trade_open_positions including defaults including constraints including identity);
alter table public.demo_open_positions alter column connection_id drop not null;
create unique index if not exists demo_open_positions_user_position on public.demo_open_positions (user_id, position_id);

-- "like" copies columns, not keys: add the primary key and the tie to the member (their demo rows go with them)
do $$
begin
    if not exists (select 1 from pg_constraint where conrelid = 'public.demo_round_trips'::regclass and contype = 'p') then
        alter table public.demo_round_trips add primary key (id);
    end if;
    if not exists (select 1 from pg_constraint where conname = 'demo_round_trips_user_fk') then
        alter table public.demo_round_trips add constraint demo_round_trips_user_fk
            foreign key (user_id) references auth.users (id) on delete cascade;
    end if;
    if not exists (select 1 from pg_constraint where conrelid = 'public.demo_open_positions'::regclass and contype = 'p') then
        alter table public.demo_open_positions add primary key (id);
    end if;
    if not exists (select 1 from pg_constraint where conname = 'demo_open_positions_user_fk') then
        alter table public.demo_open_positions add constraint demo_open_positions_user_fk
            foreign key (user_id) references auth.users (id) on delete cascade;
    end if;
end $$;
-- Upkeep: a column added to trade_round_trips later must be added here too (the app reads both with one column list).

alter table public.demo_round_trips enable row level security;
alter table public.demo_open_positions enable row level security;

drop policy if exists "own demo round trips" on public.demo_round_trips;
create policy "own demo round trips" on public.demo_round_trips
    for select to authenticated using (auth.uid() = user_id);
drop policy if exists "delete own demo round trips" on public.demo_round_trips;
create policy "delete own demo round trips" on public.demo_round_trips
    for delete to authenticated using (auth.uid() = user_id);

drop policy if exists "own demo open positions" on public.demo_open_positions;
create policy "own demo open positions" on public.demo_open_positions
    for select to authenticated using (auth.uid() = user_id);
drop policy if exists "delete own demo open positions" on public.demo_open_positions;
create policy "delete own demo open positions" on public.demo_open_positions
    for delete to authenticated using (auth.uid() = user_id);

revoke all on public.demo_round_trips, public.demo_open_positions from public, anon;
grant select, delete on public.demo_round_trips, public.demo_open_positions to authenticated;
grant all on public.demo_round_trips, public.demo_open_positions to service_role;

-- when the demo account was last read into the Journal
alter table public.demo_trade_keys add column if not exists journal_synced_at timestamptz;
