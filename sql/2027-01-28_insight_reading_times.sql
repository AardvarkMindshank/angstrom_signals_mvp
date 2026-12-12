-- 🕰️ When each insight reading became known (13 Dec 2026, signal fixes group 2, approved by Angus).
-- insight_readings holds one row per asset per day (the company readings for stocks, Crowding for coins). Until now a
-- row only had its day, so a look back in time could use a value written later that day, or rebuilt later from a
-- feed's history. Three new columns:
--   first_seen_at  when the row was first written (rows already there stay empty: their time isn't known)
--   updated_at     when its values were last written (kept by the trigger below on every insert and update)
--   rebuilt        true for days rebuilt from a feed's history rather than recorded on the day
-- The signals use a row only from when it was known: updated_at for a recorded row; the end of its day for a rebuilt
-- row or a row from before this update. Nothing else changes; members still only read the table.
-- Safe to run more than once.

alter table public.insight_readings add column if not exists first_seen_at timestamptz;
alter table public.insight_readings add column if not exists updated_at timestamptz;
alter table public.insight_readings add column if not exists rebuilt boolean;
alter table public.insight_readings alter column first_seen_at set default now();
alter table public.insight_readings alter column rebuilt set default false;

create or replace function public.insight_readings_touch()
returns trigger
language plpgsql
set search_path = public
as $$
begin
    new.updated_at := now();
    if tg_op = 'UPDATE' then
        new.first_seen_at := old.first_seen_at;          -- the first time stays the first time
    end if;
    return new;
end;
$$;

drop trigger if exists insight_readings_touch on public.insight_readings;
create trigger insight_readings_touch before insert or update on public.insight_readings
    for each row execute function public.insight_readings_touch();

notify pgrst, 'reload schema';
