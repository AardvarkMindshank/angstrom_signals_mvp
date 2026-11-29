-- Social score: 10 points for every thumbs up a member's comment, reply or post receives (29 Nov 2026). Safe to run
-- more than once.
--
-- A thumbs up from someone else adds 10 to the author's score; taking it back (or changing it to a thumbs down) takes
-- the 10 away again, so pressing and un-pressing never builds points. Your own thumbs on your own words count for
-- nothing. The score never goes below 0. Covers the community chat (posts and replies, chat_votes) and the asset
-- comments and their replies (sentiment_comment_votes, sentiment_reply_votes).
-- The thumbs already given before today are counted once, the first time this file runs.

create or replace function public.award_like_points(target uuid, voter uuid, delta integer)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    if target is null or delta is null or delta = 0 or target = voter then
        return;
    end if;
    perform set_config('angstrom.credit_social', 'on', true);
    insert into public.profiles (user_id, social_score)
    values (target, greatest(0, delta))
    on conflict (user_id) do update
    set social_score = greatest(0, public.profiles.social_score + delta),
        updated_at = now();
end;
$$;

revoke all on function public.award_like_points(uuid, uuid, integer) from public, anon, authenticated;

-- One trigger function for the three vote tables: it finds the author of what was voted on, then adds or takes 10.
create or replace function public.like_points()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    was_up boolean := tg_op in ('UPDATE', 'DELETE') and old.vote = 1;
    now_up boolean := tg_op in ('INSERT', 'UPDATE') and new.vote = 1;
    voter uuid := coalesce(new.user_id, old.user_id);
    author uuid;
begin
    if was_up = now_up then
        return coalesce(new, old);
    end if;
    if tg_table_name = 'chat_votes' then
        select user_id into author from public.chat_messages where id = coalesce(new.message_id, old.message_id);
    elsif tg_table_name = 'sentiment_comment_votes' then
        select user_id into author from public.sentiment_comments where id = coalesce(new.comment_id, old.comment_id);
    elsif tg_table_name = 'sentiment_reply_votes' then
        select user_id into author from public.sentiment_replies where id = coalesce(new.reply_id, old.reply_id);
    end if;
    perform public.award_like_points(author, voter, case when now_up then 10 else -10 end);
    return coalesce(new, old);
end;
$$;

drop trigger if exists chat_votes_like_points on public.chat_votes;
create trigger chat_votes_like_points after insert or update or delete on public.chat_votes
    for each row execute function public.like_points();
drop trigger if exists sentiment_comment_votes_like_points on public.sentiment_comment_votes;
create trigger sentiment_comment_votes_like_points after insert or update or delete on public.sentiment_comment_votes
    for each row execute function public.like_points();
drop trigger if exists sentiment_reply_votes_like_points on public.sentiment_reply_votes;
create trigger sentiment_reply_votes_like_points after insert or update or delete on public.sentiment_reply_votes
    for each row execute function public.like_points();

-- The thumbs up already given, counted once.
create table if not exists public.social_backfills (
    name text primary key,
    done_at timestamptz not null default now()
);
alter table public.social_backfills enable row level security;
revoke all on public.social_backfills from public, anon, authenticated;

do $$
begin
    if exists (select 1 from public.social_backfills where name = 'likes_10_points') then
        return;
    end if;
    perform set_config('angstrom.credit_social', 'on', true);
    with ups as (
        select m.user_id as author, count(*) as n from public.chat_votes v join public.chat_messages m on m.id = v.message_id
            where v.vote = 1 and v.user_id <> m.user_id group by m.user_id
        union all
        select c.user_id, count(*) from public.sentiment_comment_votes v join public.sentiment_comments c on c.id = v.comment_id
            where v.vote = 1 and v.user_id <> c.user_id group by c.user_id
        union all
        select r.user_id, count(*) from public.sentiment_reply_votes v join public.sentiment_replies r on r.id = v.reply_id
            where v.vote = 1 and v.user_id <> r.user_id group by r.user_id
    ), total as (select author, sum(n) * 10 as pts from ups group by author)
    insert into public.profiles (user_id, social_score)
    select author, pts from total
    on conflict (user_id) do update set social_score = public.profiles.social_score + excluded.social_score, updated_at = now();
    insert into public.social_backfills (name) values ('likes_10_points');
end $$;
