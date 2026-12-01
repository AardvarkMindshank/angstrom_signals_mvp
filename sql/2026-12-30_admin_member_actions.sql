-- 👥 Admin → Members: actions on each account (1 Dec 2026). Safe to run more than once.
--
-- - Plan: set an account's plan (Free, Plus, Pro, Elite); kept as set by an admin.
-- - Pause / Resume: the account can't sign in until resumed; its data, plan and settings are kept, and no email goes.
-- - Ban: the existing blacklist (add_blacklist_email): can't sign in or sign up again, and the address is emailed.
-- - Delete: the account and everything that belongs to it, for good. The admin types the account's email to confirm.
-- - Beta: each account's beta status (approved, pending, declined), to approve or take back from the same row.
-- None of these can be done to yourself or to another admin.

create table if not exists public.member_pauses (
    user_id uuid primary key references auth.users (id) on delete cascade,
    paused_at timestamptz not null default now(),
    paused_by uuid
);
alter table public.member_pauses enable row level security;
revoke all on public.member_pauses from public, anon, authenticated;

-- A paused account is signed out by the app as a barred one is (it calls account_barred() at sign-in).
create or replace function public.account_barred()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
    select exists (select 1 from public.email_blacklist where email = lower(coalesce(auth.jwt() ->> 'email', '')))
        or exists (select 1 from public.member_pauses where user_id = auth.uid());
$$;

-- The account an action may touch: 'ok', or why not.
create or replace function public._member_target(p_user uuid)
returns text
language plpgsql
stable
security definer
set search_path = public, auth
as $$
begin
    if not public.is_admin() then
        return 'forbidden';
    end if;
    if p_user is null or not exists (select 1 from auth.users where id = p_user) then
        return 'missing';
    end if;
    if p_user = auth.uid() then
        return 'self';
    end if;
    if exists (select 1 from public.profiles where user_id = p_user and role = 'admin') then
        return 'admin';
    end if;
    return 'ok';
end;
$$;

create or replace function public.admin_set_plan(p_user uuid, p_plan text)
returns text
language plpgsql
security definer
set search_path = public
as $$
declare
    ok text := public._member_target(p_user);
begin
    if ok not in ('ok', 'self', 'admin') then          -- an admin may set any plan, their own too
        return ok;
    end if;
    if p_plan not in ('free', 'plus', 'pro', 'elite') then
        return 'plan';
    end if;
    insert into public.user_plans (user_id, plan, source, updated_at)
    values (p_user, p_plan, 'admin', now())
    on conflict (user_id) do update set plan = excluded.plan, source = 'admin', updated_at = now();
    return 'ok';
end;
$$;

create or replace function public.admin_pause_member(p_user uuid, p_pause boolean)
returns text
language plpgsql
security definer
set search_path = public, auth
as $$
declare
    ok text := public._member_target(p_user);
    addr text;
begin
    if ok <> 'ok' then
        return ok;
    end if;
    select lower(coalesce(email, '')) into addr from auth.users where id = p_user;
    if p_pause then
        insert into public.member_pauses (user_id, paused_by) values (p_user, auth.uid())
        on conflict (user_id) do nothing;
        perform public._bar_auth_email(addr);          -- blocks sign-in and closes open sessions; no email
    else
        delete from public.member_pauses where user_id = p_user;
        if not exists (select 1 from public.email_blacklist where email = addr) then
            perform public._clear_auth_bar(addr);
        end if;
    end if;
    return 'ok';
end;
$$;

create or replace function public.admin_delete_member(p_user uuid, p_confirm text)
returns text
language plpgsql
security definer
set search_path = public, auth
as $$
declare
    ok text := public._member_target(p_user);
    addr text;
begin
    if ok <> 'ok' then
        return ok;
    end if;
    select lower(coalesce(email, '')) into addr from auth.users where id = p_user;
    if lower(btrim(coalesce(p_confirm, ''))) <> addr then
        return 'confirm';
    end if;
    begin
        delete from auth.users where id = p_user;
    exception when foreign_key_violation then
        return 'linked';                                 -- something still points at the account
    end;
    return 'ok';
end;
$$;

revoke all on function public._member_target(uuid) from public, anon, authenticated;
revoke all on function public.admin_set_plan(uuid, text) from public, anon;
revoke all on function public.admin_pause_member(uuid, boolean) from public, anon;
revoke all on function public.admin_delete_member(uuid, text) from public, anon;
grant execute on function public.admin_set_plan(uuid, text) to authenticated;
grant execute on function public.admin_pause_member(uuid, boolean) to authenticated;
grant execute on function public.admin_delete_member(uuid, text) to authenticated;
revoke all on function public.account_barred() from public;
grant execute on function public.account_barred() to authenticated;

-- The Members list, now with each account's paused, banned and beta state.
create or replace function public.admin_members()
returns jsonb
language plpgsql
stable
security definer
set search_path = public, auth
as $$
begin
    if not public.is_admin() then
        raise exception 'not allowed';
    end if;
    return coalesce((
        select jsonb_agg(to_jsonb(m) order by m.last_seen_at desc nulls last, m.created_at desc)
        from (
            select
                u.id,
                u.email,
                coalesce(nullif(btrim(p.display_name), ''), nullif(btrim(u.raw_user_meta_data ->> 'full_name'), ''),
                         split_part(u.email, '@', 1)) as name,
                coalesce(nullif(btrim(p.avatar_url), ''), u.raw_user_meta_data ->> 'avatar_url',
                         u.raw_user_meta_data ->> 'picture') as avatar,
                coalesce(p.role, '') as role,
                coalesce(p.social_score, 0) as social_points,
                coalesce(up.plan, 'pro') as plan,
                coalesce(up.source, case when up.plan is null then 'beta' end) as plan_source,
                coalesce(u.raw_app_meta_data ->> 'provider', 'email') as sign_in,
                exists (select 1 from public.member_pauses mp where mp.user_id = u.id) as paused,
                exists (select 1 from public.email_blacklist b where b.email = lower(coalesce(u.email, ''))) as banned,
                case when exists (select 1 from public.beta_access ba where ba.email = lower(coalesce(u.email, ''))) then 'approved'
                     else (select br.status from public.beta_requests br where lower(btrim(br.email)) = lower(coalesce(u.email, ''))
                           order by br.created_at desc limit 1) end as beta,
                (select br.id from public.beta_requests br where lower(btrim(br.email)) = lower(coalesce(u.email, ''))
                  order by br.created_at desc limit 1) as beta_request,
                u.created_at,
                u.last_sign_in_at,
                a.last_seen_at,
                coalesce(a.visits, 0) as visits,
                coalesce(a.active_days, 0) as active_days,
                coalesce(a.seconds, 0) as seconds,
                (select count(*) from public.analysis_configs c where c.owner_id = u.id and c.kind = 'set') as sets,
                (select count(*) from public.prism_scans s where s.owner_id = u.id) as scans,
                (select count(*) from public.funnels f where f.owner_id = u.id) as funnels,
                (select count(*) from public.chat_messages c where c.user_id = u.id) as chat_messages,
                (select count(*) from public.sentiment_comments c where c.user_id = u.id) as comments,
                (select count(*) from public.feedback_notes n where n.user_id = u.id) as feedback,
                (select coalesce(jsonb_agg(jsonb_build_object(
                     'model', g.model, 'calls', g.calls, 'calls_30d', g.calls_30d, 'input', g.input_tokens,
                     'output', g.output_tokens, 'cache_read', g.cache_read, 'cache_write', g.cache_write,
                     'input_30d', g.input_30d, 'output_30d', g.output_30d, 'cache_read_30d', g.cache_read_30d,
                     'cache_write_30d', g.cache_write_30d, 'last_day', g.last_day)), '[]'::jsonb)
                 from (select z.model, sum(z.calls) as calls, sum(z.input_tokens) as input_tokens,
                              sum(z.output_tokens) as output_tokens, sum(z.cache_read_tokens) as cache_read,
                              sum(z.cache_write_tokens) as cache_write, max(z.day) as last_day,
                              sum(z.calls) filter (where z.day > current_date - 30) as calls_30d,
                              sum(z.input_tokens) filter (where z.day > current_date - 30) as input_30d,
                              sum(z.output_tokens) filter (where z.day > current_date - 30) as output_30d,
                              sum(z.cache_read_tokens) filter (where z.day > current_date - 30) as cache_read_30d,
                              sum(z.cache_write_tokens) filter (where z.day > current_date - 30) as cache_write_30d
                       from public.ai_usage z where z.user_id = u.id group by z.model) g) as ai
            from auth.users u
            left join public.profiles p on p.user_id = u.id
            left join public.user_plans up on up.user_id = u.id
            left join public.user_activity a on a.user_id = u.id
        ) m
    ), '[]'::jsonb);
end;
$$;

revoke all on function public.admin_members() from public, anon;
grant execute on function public.admin_members() to authenticated;
