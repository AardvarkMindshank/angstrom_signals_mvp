-- 📣 Share my trades (Angus, 21 Dec 2026; approved mock-up "share-trades"; trader and compliance reviews).
--
-- A member who turns on Settings › Chat & communities › Share my trades has every open and close on their connected
-- real accounts posted by the trade sync (tradelog_share.py) into the Social stream, the asset's Community tab and
-- their member card: a % only, never amounts. Posts are rows of sentiment_comments with a `trade` (what happened),
-- so thumbs, replies, reports and the unread dots work as for any comment.
--   1. sentiment_comments.trade; members can't write, change or delete a trade post themselves (only the server
--      writes them; "Stop now and hide all my trade posts" removes them all at once, wins and losses alike);
--   2. the feed returns `trade`;
--   3. trade_share_state: when sharing started (set here from the member's own switch, never from the page),
--      whether it is finishing (closes of shared trades still post), how often it was paused, and open shared trades;
--   4. trade_share_log: which positions have been posted (server only), so nothing posts twice;
--   5. hide_my_trade_posts(): the "stop now and hide all" choice;
--   6. the member card shows their recent trades, without win rates or totals (compliance review).
--
-- Safe to run more than once.

-- 1. The trade a post is about
alter table public.sentiment_comments add column if not exists trade jsonb;

drop policy if exists "insert own sentiment comment" on public.sentiment_comments;
create policy "insert own sentiment comment" on public.sentiment_comments
    for insert to authenticated
    with check ((select auth.uid()) = user_id and trade is null);

drop policy if exists "update own sentiment comment" on public.sentiment_comments;
create policy "update own sentiment comment" on public.sentiment_comments
    for update to authenticated
    using ((select auth.uid()) = user_id and trade is null)
    with check ((select auth.uid()) = user_id and trade is null);

drop policy if exists "delete own sentiment comment" on public.sentiment_comments;
create policy "delete own sentiment comment" on public.sentiment_comments
    for delete to authenticated
    using ((select auth.uid()) = user_id and trade is null);

create index if not exists sentiment_comments_trades
    on public.sentiment_comments (user_id, created_at desc) where trade is not null;

-- 2. The feed, with the trade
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
    sentiment_at timestamptz,
    trade jsonb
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
        (select count(*)::integer from public.sentiment_comment_votes as votes
          where votes.comment_id = comments.id and votes.vote = 1),
        (select count(*)::integer from public.sentiment_comment_votes as votes
          where votes.comment_id = comments.id and votes.vote = -1),
        (select votes.vote from public.sentiment_comment_votes as votes
          where votes.comment_id = comments.id and votes.user_id = auth.uid()),
        comments.user_id,
        coalesce(profiles.social_score, 0),
        comments.sentiment_at,
        comments.trade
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

-- 2b. Shared trades in the last 12 hours, every asset (the Social stream shows them whatever your watchlist): trade
--     posts only, with their own limit (security review: not every comment, and not crowded out by them)
create or replace function public.shared_trades()
returns setof jsonb
language sql
stable
security definer
set search_path = public
as $$
    select jsonb_build_object(
        'asset_key', c.asset_key,
        'author_name', coalesce(nullif(btrim(pr.display_name), ''), nullif(split_part(u.email, '@', 1), ''), 'Member'),
        'avatar_url', pr.avatar_url, 'body', c.body, 'created_at', c.created_at, 'mine', c.user_id = (select auth.uid()),
        'id', c.id,
        'thumbs_up', (select count(*) from public.sentiment_comment_votes v where v.comment_id = c.id and v.vote = 1),
        'thumbs_down', (select count(*) from public.sentiment_comment_votes v where v.comment_id = c.id and v.vote = -1),
        'my_vote', (select v.vote from public.sentiment_comment_votes v where v.comment_id = c.id and v.user_id = (select auth.uid())),
        'author_id', c.user_id, 'social_score', coalesce(pr.social_score, 0), 'sentiment_at', c.sentiment_at, 'trade', c.trade)
    from public.sentiment_comments c
    left join public.profiles pr on pr.user_id = c.user_id
    left join auth.users u on u.id = c.user_id
    where c.trade is not null and c.created_at > now() - interval '12 hours'
    order by c.created_at desc
    limit 200;
$$;
revoke all on function public.shared_trades() from public, anon;
grant execute on function public.shared_trades() to authenticated;
create index if not exists sentiment_comments_recent_trades
    on public.sentiment_comments (created_at desc) where trade is not null;

-- 3. Each member's sharing, kept by the database from their own switch
create table if not exists public.trade_share_state (
    user_id uuid primary key references auth.users (id) on delete cascade,
    since timestamptz,                    -- when sharing was last turned on: nothing opened before is shared
    sharing boolean not null default false,
    finishing boolean not null default false,   -- turned off with "finish them": closes of shared trades still post
    paused integer not null default 0,    -- times turned off and on again (shown on the card)
    open_now integer not null default 0,  -- shared positions still open (the server keeps it)
    open_by jsonb not null default '{}'::jsonb,   -- the same, per connection
    updated_at timestamptz not null default now()
);
alter table public.trade_share_state add column if not exists open_by jsonb not null default '{}'::jsonb;
alter table public.trade_share_state enable row level security;
revoke all on public.trade_share_state from public, anon, authenticated;
grant select on public.trade_share_state to authenticated;
drop policy if exists "read own share state" on public.trade_share_state;
create policy "read own share state" on public.trade_share_state
    for select to authenticated using ((select auth.uid()) = user_id);
grant all on public.trade_share_state to service_role;

-- The switch lives in user_preferences.settings (share_trades, share_trades_finish), saved by the page like every
-- other setting; the start time and the pauses are worked out here, so a page can never back-date sharing.
create or replace function public.keep_trade_share_state()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
    -- compared as text, so a stray value can never break a member's settings saves (security review)
    was boolean := tg_op = 'UPDATE' and coalesce(old.settings ->> 'share_trades', '') = 'true';
    now_on boolean := coalesce(new.settings ->> 'share_trades', '') = 'true';
begin
    if now_on and not was then
        insert into public.trade_share_state as st (user_id, since, sharing, finishing, paused, updated_at)
        values (new.user_id, now(), true, false, 0, now())
        on conflict (user_id) do update
            set since = now(), sharing = true, finishing = false,
                paused = st.paused + case when st.since is not null then 1 else 0 end, updated_at = now();
    elsif was and not now_on then
        -- turned off: the closes of shared trades still open always post (security review: the page's choice can't
        -- skip a losing close); only "stop now and hide all" (hide_my_trade_posts) ends it at once
        update public.trade_share_state
           set sharing = false, finishing = open_now > 0, updated_at = now()
         where user_id = new.user_id;
    end if;
    return new;
end;
$$;
revoke all on function public.keep_trade_share_state() from public, anon, authenticated;

drop trigger if exists keep_trade_share_state on public.user_preferences;
create trigger keep_trade_share_state
    after insert or update of settings on public.user_preferences
    for each row execute function public.keep_trade_share_state();

-- A member who switched sharing on before this file ran starts now (the trigger wasn't there to see the switch)
insert into public.trade_share_state (user_id, since, sharing)
select user_id, now(), true from public.user_preferences
 where coalesce(settings ->> 'share_trades', '') = 'true'
on conflict (user_id) do nothing;

-- 4. What has been posted (server only)
create table if not exists public.trade_share_log (
    user_id uuid not null references auth.users (id) on delete cascade,
    connection_id uuid not null references public.trade_connections (id) on delete cascade,
    position_key text not null,           -- the platform's position (or holding), with its open time
    event text not null check (event in ('open', 'close')),
    comment_id bigint,
    asset_key text,
    direction text,
    opened_at timestamptz,
    position text,                        -- a close: the position it belongs to (asset, direction, open time)
    net numeric,                          -- a close: what was posted (so a later merged close isn't counted twice)
    invested numeric,
    units numeric,                        -- a spot holding: its size when shared (more coins post as "bought more")
    posted_at timestamptz not null default now(),
    primary key (connection_id, position_key, event)
);
alter table public.trade_share_log add column if not exists position text;
alter table public.trade_share_log add column if not exists net numeric;
alter table public.trade_share_log add column if not exists invested numeric;
alter table public.trade_share_log add column if not exists units numeric;
alter table public.trade_share_log enable row level security;
revoke all on public.trade_share_log from public, anon, authenticated;
grant all on public.trade_share_log to service_role;
create index if not exists trade_share_log_user on public.trade_share_log (user_id, posted_at desc);

-- 5. "Stop now and hide all my trade posts": every trade post goes, wins and losses alike
create or replace function public.hide_my_trade_posts()
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    me uuid := auth.uid();
    n integer;
begin
    if me is null then
        return 0;
    end if;
    -- the switch goes off too, so the page and the database agree (security review)
    update public.user_preferences
       set settings = coalesce(settings, '{}'::jsonb) || '{"share_trades": false, "share_trades_finish": false}'::jsonb
     where user_id = me;
    delete from public.sentiment_comments where user_id = me and trade is not null;
    get diagnostics n = row_count;
    update public.trade_share_state set sharing = false, finishing = false, open_now = 0, open_by = '{}'::jsonb,
           updated_at = now() where user_id = me;
    delete from public.trade_share_log where user_id = me;   -- a fresh start if they share again (trader review)
    return n;
end;
$$;
revoke all on function public.hide_my_trade_posts() from public, anon;
grant execute on function public.hide_my_trade_posts() to authenticated;

-- 5b. A trade post can't be deleted on its own by the older delete function either, and earns no social score
--     (security review: no hiding one loss; no farming points by trading)
create or replace function public.delete_own_signal_message(target_id bigint, target_kind text)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
    owner uuid;
begin
    if target_kind = 'reply' then
        select user_id into owner from public.sentiment_replies where id = target_id;
        if owner is null or owner <> auth.uid() then
            return;
        end if;
        delete from public.sentiment_replies where id = target_id;
        return;
    end if;
    select user_id into owner from public.sentiment_comments where id = target_id and trade is null;
    if owner is null or owner <> auth.uid() then
        return;
    end if;
    delete from public.sentiment_replies where comment_id = target_id;
    delete from public.sentiment_comments where id = target_id;
end;
$$;
revoke all on function public.delete_own_signal_message(bigint, text) from public;
revoke all on function public.delete_own_signal_message(bigint, text) from anon;
grant execute on function public.delete_own_signal_message(bigint, text) to authenticated;

create or replace function public.award_signal_post_points()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    if new.trade is null then
        perform public.award_social_points(new.user_id, 5);
    end if;
    return new;
end;
$$;

-- 6. The member card: their recent trades (no win rates or totals), and trade posts kept out of "posts" and "Recent"
create or replace function public.member_card(p_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
declare
    me uuid := auth.uid();
    s jsonb := public.chat_settings(p_id);
    p_name text; p_bio text; p_avatar text; p_country text; p_score integer;
    st public.trade_share_state;
begin
    if me is null or p_id is null then
        return null;
    end if;
    select display_name, bio, avatar_url, country, coalesce(social_score, 0)
      into p_name, p_bio, p_avatar, p_country, p_score from public.profiles where user_id = p_id;
    select * into st from public.trade_share_state where user_id = p_id;
    return jsonb_build_object(
        'id', p_id,
        'name', p_name,
        'bio', p_bio,
        'avatar_url', p_avatar,
        'social_score', coalesce(p_score, 0),
        'member_since', (select created_at from auth.users where id = p_id),
        'active_days', (select active_days from public.user_activity where user_id = p_id),
        'posts', (select count(*) from public.chat_messages where user_id = p_id and audience = 'public')
               + (select count(*) from public.sentiment_comments where user_id = p_id and trade is null)
               + (select count(*) from public.sentiment_replies where user_id = p_id),
        'likes', (select count(*) from public.chat_votes v join public.chat_messages m on m.id = v.message_id
                  where m.user_id = p_id and v.vote = 1 and v.user_id <> p_id)
               + (select count(*) from public.sentiment_comment_votes v join public.sentiment_comments c on c.id = v.comment_id
                  where c.user_id = p_id and v.vote = 1 and v.user_id <> p_id)
               + (select count(*) from public.sentiment_reply_votes v join public.sentiment_replies r on r.id = v.reply_id
                  where r.user_id = p_id and v.vote = 1 and v.user_id <> p_id),
        'favourited_by', (select count(*) from public.user_preferences
                          where user_id <> p_id and coalesce(settings -> 'favourites', '[]'::jsonb) ? p_id::text),
        'can_message', p_id <> me and public.chat_may_message(me, p_id),
        'country', case when coalesce((s ->> 'card_country')::boolean, true) then p_country end,
        'markets', case when coalesce((s ->> 'card_markets')::boolean, true) then
                       case when coalesce((s ->> 'trade_crypto')::boolean, true) and coalesce((s ->> 'trade_equities')::boolean, true) then 'both'
                            when coalesce((s ->> 'trade_crypto')::boolean, true) then 'crypto' else 'equity' end end,
        'recent', case when coalesce((s ->> 'card_recent')::boolean, true) then (
            select coalesce(jsonb_agg(x order by x.created_at desc), '[]'::jsonb) from (
                select body, created_at from (
                    select body, created_at from public.chat_messages where user_id = p_id and audience = 'public'
                    union all
                    select body, created_at from public.sentiment_comments where user_id = p_id and trade is null
                    union all
                    select body, created_at from public.sentiment_replies where user_id = p_id
                ) everything order by created_at desc limit 3
            ) x) else '[]'::jsonb end,
        'trades', case when st.user_id is not null and (st.sharing or st.finishing
                           or exists (select 1 from public.sentiment_comments where user_id = p_id and trade is not null)) then
            jsonb_build_object(
                'since', st.since,
                'sharing', st.sharing,
                'finishing', st.finishing,
                'paused', st.paused,
                'open', st.open_now,
                'closed', (select count(*) from public.sentiment_comments where user_id = p_id
                            and trade ->> 'action' in ('close', 'roundtrip')),
                'recent', (select coalesce(jsonb_agg(t.trade order by t.created_at desc), '[]'::jsonb) from (
                    select trade, created_at from public.sentiment_comments where user_id = p_id and trade is not null
                    order by created_at desc limit 3) t))
            end
    );
end;
$$;

revoke all on function public.member_card(uuid) from public, anon;
grant execute on function public.member_card(uuid) to authenticated;
