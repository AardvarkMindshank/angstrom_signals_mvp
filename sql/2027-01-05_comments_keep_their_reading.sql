-- 💬 Comments are kept, each with the reading it was about (5 Dec 2026, Angus: "keep them but show them as expired").
--
-- Replaces 2027-01-04_comments_follow_the_reading.sql, which deleted comments when a new reading came in:
--   1. that deleting trigger goes, and so does the 12-hour expiry of asset and market comments (Tides comments still
--      follow tides_reset);
--   2. a member keeps one comment per reading (it was one per asset, overwritten by the next), so the page can show
--      the current reading's comments on top and earlier ones below, each with the reading and price at the time;
--   3. thumbs and own scores still count only for the current reading, but a member's take on an earlier reading is
--      no longer lost when they vote on the next one: it is copied to sentiment_vote_history (server only), for a
--      later "who was closer" scorecard.
--
-- Safe to run more than once.

-- 1. Nothing deletes comments when a reading changes, or after 12 hours.
drop trigger if exists clear_comments_for_new_reading on public.asset_market;
drop trigger if exists clear_comments_for_new_reading on public.market_mood;
drop function if exists public.clear_comments_for_new_reading();

create or replace function public.drop_expired_sentiment_comments()
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    -- kept on purpose (5 Dec 2026): comments now stay with the reading they were about
    null;
end;
$$;

revoke all on function public.drop_expired_sentiment_comments() from public;
revoke all on function public.drop_expired_sentiment_comments() from anon;
grant execute on function public.drop_expired_sentiment_comments() to authenticated;

-- 2. One comment per member per reading.
do $$
begin
    if exists (select 1 from pg_constraint where conname = 'sentiment_comments_pkey'
               and conrelid = 'public.sentiment_comments'::regclass
               and pg_get_constraintdef(oid) <> 'PRIMARY KEY (id)') then
        alter table public.sentiment_comments drop constraint sentiment_comments_pkey;
    end if;
    if not exists (select 1 from pg_constraint where conname = 'sentiment_comments_pkey'
                   and conrelid = 'public.sentiment_comments'::regclass) then
        alter table public.sentiment_comments add constraint sentiment_comments_pkey primary key (id);
    end if;
end;
$$;

create unique index if not exists sentiment_comments_one_per_reading
    on public.sentiment_comments (user_id, asset_key, sentiment_at);

create index if not exists sentiment_comments_by_key
    on public.sentiment_comments (asset_key, created_at desc);

-- The comments of the given assets (all of them, newest first, with the reading each was about), or with no keys the
-- last 12 hours of every asset's (the Social feed).
drop function if exists public.sentiment_comments(text[]);
create function public.sentiment_comments(asset_keys text[])
returns table (
    asset_key text,
    author_name text,
    avatar_url text,
    body text,
    created_at timestamptz,
    mine boolean,
    responded_score numeric,
    responded_summary text,
    id bigint,
    thumbs_up integer,
    thumbs_down integer,
    my_vote smallint,
    author_id uuid,
    social_score integer,
    sentiment_at timestamptz
)
language sql
stable
security definer
set search_path = public
as $$
    select
        comments.asset_key,
        coalesce(
            nullif(btrim(profiles.display_name), ''),
            nullif(split_part(users.email, '@', 1), ''),
            'Member'
        ),
        profiles.avatar_url,
        comments.body,
        comments.created_at,
        comments.user_id = auth.uid(),
        comments.responded_score,
        comments.responded_summary,
        comments.id,
        (
            select count(*)::integer
            from public.sentiment_comment_votes as votes
            where votes.comment_id = comments.id
              and votes.vote = 1
        ),
        (
            select count(*)::integer
            from public.sentiment_comment_votes as votes
            where votes.comment_id = comments.id
              and votes.vote = -1
        ),
        (
            select votes.vote
            from public.sentiment_comment_votes as votes
            where votes.comment_id = comments.id
              and votes.user_id = auth.uid()
        ),
        comments.user_id,
        coalesce(profiles.social_score, 0),
        comments.sentiment_at
    from public.sentiment_comments as comments
    left join public.profiles as profiles
      on profiles.user_id = comments.user_id
    left join auth.users as users
      on users.id = comments.user_id
    where (
        (cardinality(asset_keys) = 0
         and (comments.created_at > now() - interval '12 hours' or comments.asset_key = 'Tides|macro'))
        or comments.asset_key = any(asset_keys)
      )
    order by comments.created_at desc
    limit 500;
$$;

revoke all on function public.sentiment_comments(text[]) from public;
revoke all on function public.sentiment_comments(text[]) from anon;
grant execute on function public.sentiment_comments(text[]) to authenticated;

-- 3. A member's take on an earlier reading is kept when they vote on the next one.
create table if not exists public.sentiment_vote_history (
    user_id uuid not null references auth.users (id) on delete cascade,
    reading_key text not null,          -- an asset key (Crypto|bitcoin, Stock|URI) or Mood|crypto, Mood|stock
    sentiment_at timestamptz not null,  -- the reading it was about
    vote smallint not null,
    alt_score smallint,                 -- their own score (0..100, as stored everywhere), when they disagreed
    kept_at timestamptz not null default now(),
    primary key (user_id, reading_key, sentiment_at)
);

alter table public.sentiment_vote_history enable row level security;
revoke all on public.sentiment_vote_history from anon;
revoke all on public.sentiment_vote_history from authenticated;

create or replace function public.keep_vote_history()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    key text;
begin
    if old.sentiment_at is null or old.sentiment_at is not distinct from new.sentiment_at then
        return new;                              -- the same reading: the take is only being changed
    end if;
    if tg_table_name = 'market_mood_votes' then
        key := 'Mood|' || old.market_key;
    else
        key := old.asset_key;
    end if;
    insert into public.sentiment_vote_history (user_id, reading_key, sentiment_at, vote, alt_score)
    values (old.user_id, key, old.sentiment_at, old.vote, old.alt_score)
    on conflict (user_id, reading_key, sentiment_at) do nothing;
    return new;
end;
$$;

revoke all on function public.keep_vote_history() from public;
revoke all on function public.keep_vote_history() from anon;
revoke all on function public.keep_vote_history() from authenticated;

drop trigger if exists keep_vote_history on public.sentiment_votes;
create trigger keep_vote_history
    before update on public.sentiment_votes
    for each row execute function public.keep_vote_history();

drop trigger if exists keep_vote_history on public.market_mood_votes;
create trigger keep_vote_history
    before update on public.market_mood_votes
    for each row execute function public.keep_vote_history();
