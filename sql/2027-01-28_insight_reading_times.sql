-- 🕰️ When each insight reading became known (13 Dec 2026, signal fixes group 2, approved by Angus).
-- insight_readings holds one row per asset per day (the company readings for stocks, Crowding for coins). Until now a
-- row only had its day, so a look back in time could use a value written later that day, or rebuilt later from a
-- feed's history. Three new columns:
--   first_seen_at  when the row was first written (rows already there stay empty: their time isn't known)
--   updated_at     when its values were last written (kept by the trigger below on every insert and update)
--   rebuilt        true for days rebuilt from a feed's history rather than recorded on the day
-- The signals use a row only from when it was known: updated_at for a recorded row; the end of its day for a rebuilt
-- row or a row from before this update. Members still only read the table.
-- Recording began on 6 Dec 2026, so every earlier row was rebuilt: they are marked so. The stocks' earlier rebuilt
-- values used the old timing rules (insider buys by trade date, earnings before their move was known), so they are
-- cleared; the app rebuilds the last 180 days with the new rules on its next pass (rows left with no reading go).
-- Only rows from before this update are touched (first_seen_at empty), so running it again changes nothing new.
-- Run this BEFORE the app update. Safe to run more than once.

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

-- today's rows were certainly known by now (the trigger stamps the time on update)
update public.insight_readings set rebuilt = false where day >= current_date and updated_at is null;
update public.insight_readings set rebuilt = true where rebuilt is null and day < date '2026-12-06';
-- A stock first looked up after 6 Dec 2026 got its earlier days rebuilt then, with the old rules. Its recording starts
-- on the first day with a reading only recording makes (target room, squeeze or dilution); days before that, or all
-- its days when it has none of those, are marked rebuilt too (a rebuild then replaces them, so nothing is lost).
with starts as (
    select asset_key, min(day) filter (where target_room is not null or squeeze is not null or dilution is not null) as began
      from public.insight_readings where asset_key like 'Stock|%' group by asset_key
)
update public.insight_readings r set rebuilt = true
  from starts s
 where r.asset_key = s.asset_key and r.rebuilt is null and (s.began is null or r.day < s.began);
update public.insight_readings set analyst_momentum = null, insider_buying = null, earnings_drift = null
 where asset_key like 'Stock|%' and rebuilt is true and first_seen_at is null
   and (analyst_momentum is not null or insider_buying is not null or earnings_drift is not null);
delete from public.insight_readings
 where rebuilt is true and first_seen_at is null and analyst_momentum is null and target_room is null and insider_buying is null
   and squeeze is null and earnings_drift is null and dilution is null and crowding is null;

notify pgrst, 'reload schema';
