-- Admin's Feedback marker counts only notes waiting for a decision (Submitted or Under review), not ones already
-- accepted, in development or in production (Angus, 20 Dec 2026). The same function as sql/2027-01-18_unread_marks.sql
-- with that one line changed. Safe to run more than once.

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
            'feedback', (select count(*) from public.feedback_notes f where f.status in ('submitted', 'under_review')),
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

