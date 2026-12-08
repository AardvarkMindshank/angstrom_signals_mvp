-- 🔴 Unread marks (8 Dec 2026). Safe to run more than once. Adds one table and three functions; changes nothing else.
--
-- user_seen keeps, for each member, when they last looked at each place: 'chat:public', 'chat:group',
-- 'chat:direct', 'comments', 'asset:<asset key>', 'snapshot', 'journal', 'admin'. A place never looked at counts
-- from three days ago, so a new member doesn't start with a flood.
--
-- unread_marks(asset_keys) gives every count the app shows in one call (the Social lamp and its tab counts, the
-- Snapshot, Journal, Settings and Admin markers): the app asks once a minute and when something new arrives.
-- unread_asset(key) gives the count for one asset's Community tab. mark_seen(place) records a look.
-- Your own posts never count; nor do people you've blocked, nor the crew when you've hidden the crew.

create table if not exists public.user_seen (
    user_id uuid not null references auth.users (id) on delete cascade,
    place text not null check (char_length(place) between 1 and 160),
    seen_at timestamptz not null default now(),
    primary key (user_id, place)
);
alter table public.user_seen enable row level security;
drop policy if exists user_seen_own on public.user_seen;
create policy user_seen_own on public.user_seen for select using (user_id = auth.uid());

create index if not exists chat_messages_created_idx on public.chat_messages (created_at desc);
create index if not exists sentiment_replies_created_idx on public.sentiment_replies (created_at desc);
create index if not exists trade_round_trips_user_imported on public.trade_round_trips (user_id, imported_at desc);

create or replace function public.mark_seen(p_place text)
returns void
language sql
security definer
set search_path = public
as $$
    insert into public.user_seen (user_id, place, seen_at)
    select auth.uid(), left(btrim(p_place), 160), now()
    where auth.uid() is not null and char_length(btrim(coalesce(p_place, ''))) > 0
    on conflict (user_id, place) do update set seen_at = excluded.seen_at;
$$;
revoke all on function public.mark_seen(text) from public, anon;
grant execute on function public.mark_seen(text) to authenticated;

-- When this member last looked at a place (three days ago if never).
create or replace function public.seen_at(who uuid, p_place text)
returns timestamptz
language sql
stable
security definer
set search_path = public
as $$
    select coalesce((select seen_at from public.user_seen where user_id = who and place = p_place),
                    now() - interval '3 days');
$$;
revoke all on function public.seen_at(uuid, text) from public, anon, authenticated;

-- People whose posts don't count for this member: blocked people, and the crew when hidden.
create or replace function public.unread_muted(who uuid)
returns uuid[]
language sql
stable
security definer
set search_path = public
as $$
    select coalesce(array_agg(distinct id), '{}')
    from (
        select (jsonb_array_elements_text(coalesce(public.chat_settings(who) -> 'blocked', '[]'::jsonb)))::uuid as id
        union all
        select (crew.value ->> 'id')::uuid
        from public.app_settings s, jsonb_each(s.value) as crew
        where s.key = 'crew'
          and coalesce((select (p.settings ->> 'hide_crew')::boolean from public.user_preferences p
                        where p.user_id = who limit 1), false)
          and crew.value ? 'id'
    ) muted;
$$;
revoke all on function public.unread_muted(uuid) from public, anon, authenticated;

create or replace function public.unread_marks(asset_keys text[] default '{}')
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
declare
    me uuid := auth.uid();
    muted uuid[];
    out jsonb;
    admin jsonb := null;
begin
    if me is null then
        return '{}'::jsonb;
    end if;
    muted := public.unread_muted(me);

    with pub as (
        select count(*) as n from public.chat_messages m
        where m.audience = 'public' and m.created_at > public.seen_at(me, 'chat:public')
          and m.user_id <> me and not (m.user_id = any (muted))
    ), grp as (
        select count(*) as n from public.chat_messages m
        where m.audience = 'group' and m.created_at > public.seen_at(me, 'chat:group')
          and m.user_id <> me and not (m.user_id = any (muted)) and public.chat_in_group(m.group_id, me)
    ), dm as (
        select count(*) as n, count(distinct m.user_id) as people from public.chat_messages m
        where m.audience = 'direct' and m.recipient_id = me and m.created_at > public.seen_at(me, 'chat:direct')
          and not (m.user_id = any (muted))
    ), com as (
        select (select count(*) from public.sentiment_comments c
                where c.asset_key = any (asset_keys) and c.created_at > public.seen_at(me, 'comments')
                  and c.user_id <> me and not (c.user_id = any (muted)))
             + (select count(*) from public.sentiment_replies r join public.sentiment_comments c on c.id = r.comment_id
                where c.asset_key = any (asset_keys) and r.created_at > public.seen_at(me, 'comments')
                  and r.user_id <> me and not (r.user_id = any (muted))) as n
    ), snap as (
        select count(*) as n from public.user_notifications n
        where n.user_id = me and n.alert_type in ('TREND_UP', 'TREND_DOWN')
          and n.created_at > public.seen_at(me, 'snapshot')
    ), jtrades as (
        select count(*) as n from public.trade_round_trips t
        where t.user_id = me and t.imported_at > public.seen_at(me, 'journal')
          and not coalesce(t.reward, false) and not coalesce(t.copied, false)
    ), jreview as (
        select count(*) as n from public.trade_reviews v
        where v.user_id = me and v.created_at > public.seen_at(me, 'journal')
    ), broken as (
        select count(*) as n from public.trade_connections c where c.user_id = me and c.status = 'failing'
    )
    select jsonb_build_object(
        'public', pub.n, 'group', grp.n, 'direct', dm.n, 'direct_people', dm.people, 'comments', com.n,
        'snapshot', snap.n, 'journal_trades', jtrades.n, 'journal_review', jreview.n, 'broken_connections', broken.n)
    into out
    from pub, grp, dm, com, snap, jtrades, jreview, broken;

    if public.is_admin() then
        select jsonb_build_object(
            'reports', (select count(*) from public.comment_reports r where r.status not in ('rejected', 'upheld')),
            'feedback', (select count(*) from public.feedback_notes f where f.status <> 'closed'),
            'beta', (select count(*) from public.beta_requests b where b.status = 'pending'),
            'crew', (select count(*) from public.crew_posts p where p.status = 'pending'),
            'bulletins', (select count(*) from public.bulletins b where b.status = 'published'
                          and b.decided_at > public.seen_at(me, 'admin')))
        into admin;
        out := out || jsonb_build_object('admin', admin);
    end if;
    return out;
end;
$$;
revoke all on function public.unread_marks(text[]) from public, anon;
grant execute on function public.unread_marks(text[]) to authenticated;

create or replace function public.unread_asset(p_key text)
returns integer
language sql
stable
security definer
set search_path = public
as $$
    with muted as (select public.unread_muted(auth.uid()) as ids),
    since as (select public.seen_at(auth.uid(), 'asset:' || p_key) as t)
    select ((select count(*) from public.sentiment_comments c, muted, since
             where c.asset_key = p_key and c.created_at > since.t and c.user_id <> auth.uid()
               and not (c.user_id = any (muted.ids)))
          + (select count(*) from public.sentiment_replies r join public.sentiment_comments c on c.id = r.comment_id, muted, since
             where c.asset_key = p_key and r.created_at > since.t and r.user_id <> auth.uid()
               and not (r.user_id = any (muted.ids))))::integer
    where auth.uid() is not null;
$$;
revoke all on function public.unread_asset(text) from public, anon;
grant execute on function public.unread_asset(text) to authenticated;
