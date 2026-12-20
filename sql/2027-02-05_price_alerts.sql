-- 🔔 Price alerts (Angus, 19 and 20 Dec 2026; trader-checked). A member sets them from the bell on a table row or the
-- asset page; the alert worker (price_alerts.py) checks them on each price pass and writes a notification
-- (user_notifications, alert_type 'price'), which then goes to the app, the member's devices and the digest like any
-- other alert. Members read and change only their own; the worker's fields (state, last fired) are kept from them by
-- the update trigger. At most 100 per member. Safe to run more than once.

create table if not exists public.price_alerts (
    id bigint generated always as identity primary key,
    user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
    asset_key text not null check (asset_key ~ '^(Crypto|Stock)\|[A-Za-z0-9.=^_-]{1,40}$'),
    symbol text not null default '' check (char_length(symbol) <= 60),
    kind text not null check (kind in ('level', 'move')),
    level numeric check (level is null or level > 0),
    direction text check (direction is null or direction in ('up', 'down')),
    move_pct numeric check (move_pct is null or (move_pct > 0 and move_pct <= 100)),
    repeat boolean not null default false,
    note text not null default '' check (char_length(note) <= 140),
    set_price numeric check (set_price is null or set_price > 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    -- the worker's own fields
    active boolean not null default true,
    armed boolean not null default true,
    bar_day text,
    bar_high numeric,
    bar_low numeric,
    fired_count integer not null default 0,
    last_fired_at timestamptz,
    last_fired_price numeric,
    fired_day text,                  -- the candle a big-move alert last went off on (once per candle)
    checked_at timestamptz,
    check ((kind = 'level' and level is not null and direction is not null) or (kind = 'move' and move_pct is not null))
);

create index if not exists price_alerts_user on public.price_alerts (user_id);
create index if not exists price_alerts_active on public.price_alerts (asset_key) where active;

alter table public.price_alerts enable row level security;

drop policy if exists "own price alerts: read" on public.price_alerts;
create policy "own price alerts: read" on public.price_alerts for select to authenticated using (auth.uid() = user_id);
drop policy if exists "own price alerts: add" on public.price_alerts;
create policy "own price alerts: add" on public.price_alerts for insert to authenticated with check (auth.uid() = user_id);
drop policy if exists "own price alerts: change" on public.price_alerts;
create policy "own price alerts: change" on public.price_alerts for update to authenticated
    using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists "own price alerts: delete" on public.price_alerts;
create policy "own price alerts: delete" on public.price_alerts for delete to authenticated using (auth.uid() = user_id);

revoke all on public.price_alerts from public, anon;
grant select, insert, update, delete on public.price_alerts to authenticated;

-- A member's own change resets the worker's state, so a moved level is checked afresh; the worker's fields can't be
-- set by a member. The service role (the worker) is left alone.
-- Note: a change made straight in SQL (the SQL editor) has no member's login, so it is treated as a member's: an
-- update there resets the worker's state, and an insert there fails. Make alerts in the app.
create or replace function public.price_alerts_guard()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    if auth.role() = 'service_role' then
        return new;
    end if;
    if tg_op = 'INSERT' then
        perform pg_advisory_xact_lock(hashtext(auth.uid()::text));   -- two inserts at once can't both pass the cap
        if (select count(*) from public.price_alerts where user_id = auth.uid()) >= 100 then
            raise exception 'You can keep up to 100 price alerts. Delete some first.';
        end if;
        new.user_id := auth.uid();
        new.created_at := now();
        new.fired_count := 0;
        new.last_fired_at := null;
        new.last_fired_price := null;
    else
        new.user_id := old.user_id;
        new.created_at := old.created_at;
        new.fired_count := old.fired_count;
        new.last_fired_at := old.last_fired_at;
        new.last_fired_price := old.last_fired_price;
    end if;
    new.active := true;
    new.armed := true;
    new.bar_day := null;
    new.bar_high := null;
    new.bar_low := null;
    new.fired_day := null;
    new.checked_at := null;
    new.updated_at := now();
    return new;
end;
$$;

drop trigger if exists price_alerts_guard on public.price_alerts;
create trigger price_alerts_guard before insert or update on public.price_alerts
    for each row execute function public.price_alerts_guard();
