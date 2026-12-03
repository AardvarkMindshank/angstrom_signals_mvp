-- 📣 Admin → Broadcast (3 Dec 2026): an alert from MarketNavi.ai to members. Safe to run more than once.
--
-- The admin picks who gets it (everyone, one plan, or one member found by name or email), types the message and
-- sends it. Each member gets it as an alert (user_notifications, alert_type 'broadcast'), shown with the logo in the
-- app's Alerts and pushed to their phone if they turned notifications on. Paused and barred accounts are skipped.
-- Every broadcast is kept in public.broadcasts, which only admins can read.

create table if not exists public.broadcasts (
    id bigint generated always as identity primary key,
    audience text not null,              -- 'all', 'free', 'plus', 'pro', 'elite' or 'member'
    member uuid,                         -- the one member, when audience is 'member'
    message text not null,
    recipients integer not null default 0,
    sent_by uuid,
    sent_at timestamptz not null default now()
);
alter table public.broadcasts enable row level security;
revoke all on public.broadcasts from public, anon, authenticated;
grant select on public.broadcasts to authenticated;
drop policy if exists broadcasts_admin_read on public.broadcasts;
create policy broadcasts_admin_read on public.broadcasts for select to authenticated using (public.is_admin());

-- The accounts a broadcast reaches: a plan's members (no plan row is the beta plan, Pro), not paused or barred.
create or replace function public._broadcast_targets(p_audience text, p_user uuid)
returns table (user_id uuid)
language sql
stable
security definer
set search_path = public, auth
as $$
    select u.id
    from auth.users u
    left join public.user_plans p on p.user_id = u.id
    where (case when p_audience = 'member' then u.id = p_user
                when p_audience = 'all' then true
                else coalesce(p.plan, 'pro') = p_audience end)
      and not exists (select 1 from public.member_pauses m where m.user_id = u.id)
      and not exists (select 1 from public.email_blacklist b where b.email = lower(coalesce(u.email, '')));
$$;
revoke all on function public._broadcast_targets(text, uuid) from public, anon, authenticated;

-- How many accounts a broadcast would reach (shown before sending).
create or replace function public.admin_broadcast_count(p_audience text, p_user uuid default null)
returns integer
language plpgsql
stable
security definer
set search_path = public
as $$
begin
    if not public.is_admin() then
        return null;
    end if;
    return (select count(*) from public._broadcast_targets(p_audience, p_user));
end;
$$;

-- Send it: 'sent:<how many>', or why not ('forbidden', 'audience', 'member', 'empty', 'long', 'nobody').
create or replace function public.admin_broadcast(p_audience text, p_message text, p_user uuid default null)
returns text
language plpgsql
security definer
set search_path = public
as $$
declare
    msg text := btrim(coalesce(p_message, ''));
    n integer;
begin
    if not public.is_admin() then
        return 'forbidden';
    end if;
    if p_audience not in ('all', 'free', 'plus', 'pro', 'elite', 'member') then
        return 'audience';
    end if;
    if p_audience = 'member' and (p_user is null or not exists (select 1 from auth.users where id = p_user)) then
        return 'member';
    end if;
    if msg = '' then
        return 'empty';
    end if;
    if length(msg) > 500 then
        return 'long';
    end if;
    insert into public.user_notifications (user_id, asset_symbol, asset_name, alert_type, message, is_read)
    select t.user_id, 'broadcast', 'MarketNavi.ai', 'broadcast', msg, false      -- asset_symbol can't be empty
    from public._broadcast_targets(p_audience, p_user) t;
    get diagnostics n = row_count;
    if n = 0 then
        return 'nobody';
    end if;
    insert into public.broadcasts (audience, member, message, recipients, sent_by)
    values (p_audience, case when p_audience = 'member' then p_user end, msg, n, auth.uid());
    return 'sent:' || n;
end;
$$;

revoke all on function public.admin_broadcast_count(text, uuid) from public, anon;
revoke all on function public.admin_broadcast(text, text, uuid) from public, anon;
grant execute on function public.admin_broadcast_count(text, uuid) to authenticated;
grant execute on function public.admin_broadcast(text, text, uuid) to authenticated;
