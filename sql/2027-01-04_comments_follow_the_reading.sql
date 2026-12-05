-- 💬 Comments belong to the sentiment reading they were made on (5 Dec 2026, Angus).
--
-- Thumbs up and down already count only for the current reading (sentiment_crowd / market_mood_crowd compare
-- sentiment_at with the reading's time), so a new reading starts them again from nothing. Comments didn't: they
-- simply expired 12 hours after they were posted, so a comment about the last reading stayed beside the new one.
--
-- Now, whenever an asset's or a market's reading is replaced, by its 12-hour turn or early because a big story broke
-- (early_reread.py), the comments made before the new reading are deleted, with their replies and likes (both
-- cascade). A comment posted after the new reading came in is kept. Tides comments are untouched (they follow the
-- Tide: tides_reset). The 12-hour expiry stays as a backstop.
--
-- Safe to run more than once.

create or replace function public.clear_comments_for_new_reading()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    key text;
begin
    if new.sentiment_updated_at is null then
        return new;
    end if;
    if tg_op = 'UPDATE' then
        if new.sentiment_updated_at is not distinct from old.sentiment_updated_at then
            return new;                          -- the same reading saved again: its comments stay
        end if;
    end if;
    -- each table names its own key column (one expression naming both fails on the table without the other)
    if tg_table_name = 'market_mood' then
        key := 'Mood|' || new.market_key;
    else
        key := new.asset_key;
    end if;
    delete from public.sentiment_comments
    where asset_key = key
      and created_at < new.sentiment_updated_at;
    return new;
end;
$$;

revoke all on function public.clear_comments_for_new_reading() from public;
revoke all on function public.clear_comments_for_new_reading() from anon;
revoke all on function public.clear_comments_for_new_reading() from authenticated;

drop trigger if exists clear_comments_for_new_reading on public.asset_market;
create trigger clear_comments_for_new_reading
    after insert or update of sentiment_updated_at on public.asset_market
    for each row execute function public.clear_comments_for_new_reading();

drop trigger if exists clear_comments_for_new_reading on public.market_mood;
create trigger clear_comments_for_new_reading
    after insert or update of sentiment_updated_at on public.market_mood
    for each row execute function public.clear_comments_for_new_reading();

-- Comments already left over from earlier readings go now.
delete from public.sentiment_comments as c
using public.asset_market as m
where c.asset_key = m.asset_key
  and m.sentiment_updated_at is not null
  and c.created_at < m.sentiment_updated_at;

delete from public.sentiment_comments as c
using public.market_mood as m
where c.asset_key = 'Mood|' || m.market_key
  and m.sentiment_updated_at is not null
  and c.created_at < m.sentiment_updated_at;
