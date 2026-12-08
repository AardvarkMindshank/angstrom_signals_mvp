-- 🧪 Beta follow-ups (8 Dec 2026). Safe to run more than once.
--
-- 1. Two dates on each approved address: when the day-3 nudge went (to someone who never signed in) and when the
--    day-7 check-in went (to someone who has been using the app for a week). Each is sent once.
-- 2. beta_followups_due(): who is due a nudge or a check-in now. The alert worker asks it every run; nobody else can.
-- 3. Admin -> Beta requests gains when each tester was welcomed, first and last seen, active days, and who invited
--    them, so quiet testers stand out and friends of testers can be decided first.

alter table public.beta_access add column if not exists nudged_at timestamptz;
alter table public.beta_access add column if not exists checkin_at timestamptz;

create or replace function public.beta_followups_due()
returns table (email text, kind text, name text)
language sql
stable
security definer
set search_path = public
as $$
    -- Day 3: welcomed three days ago or more and never seen in the app.
    select b.email, 'nudge', coalesce(r.name, '')
      from public.beta_access as b
      left join public.beta_requests as r on r.id = b.request_id
      left join auth.users as u on lower(u.email) = b.email
      left join public.user_activity as a on a.user_id = u.id
     where b.welcomed_at is not null and b.welcomed_at < now() - interval '3 days'
       and b.welcomed_at > now() - interval '30 days'
       and b.nudged_at is null and a.user_id is null
    union all
    -- Day 7: first seen a week ago (within the last three weeks, so long-standing testers aren't asked out of the blue).
    select b.email, 'checkin', coalesce(r.name, '')
      from public.beta_access as b
      left join public.beta_requests as r on r.id = b.request_id
      join auth.users as u on lower(u.email) = b.email
      join public.user_activity as a on a.user_id = u.id
      left join public.profiles as p on p.user_id = u.id
     where b.checkin_at is null
       and a.first_seen_at < now() - interval '7 days' and a.first_seen_at > now() - interval '21 days'
       and coalesce(p.role, '') <> 'admin'
     limit 50;
$$;
revoke all on function public.beta_followups_due() from public, anon, authenticated;
grant execute on function public.beta_followups_due() to service_role;

create or replace function public.admin_beta_requests()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
begin
    if not public.is_admin() then
        raise exception 'not allowed';
    end if;
    return coalesce(
        (
            select jsonb_agg(
                jsonb_build_object(
                    'id', r.id,
                    'created_at', r.created_at,
                    'name', r.name,
                    'email', r.email,
                    'phone', r.phone,
                    'country', r.country,
                    'markets', r.markets,
                    'years_trading', r.years_trading,
                    'activity', r.activity,
                    'tools', r.tools,
                    'why', r.why,
                    'conflict', r.conflict,
                    'heard', r.heard,
                    'status', r.status,
                    'has_account', u.id is not null,
                    'account_admin', coalesce(p.role = 'admin', false),
                    'nda_id', s.id,
                    'nda_version', s.nda_version,
                    'nda_signed_at', s.signed_at,
                    'welcomed_at', b.welcomed_at,
                    'first_seen_at', a.first_seen_at,
                    'last_seen_at', a.last_seen_at,
                    'active_days', a.active_days,
                    'invited_by', inv.name
                )
                order by r.created_at desc
            )
            from public.beta_requests as r
            left join auth.users as u on lower(u.email) = lower(btrim(r.email))
            left join public.profiles as p on p.user_id = u.id
            left join public.beta_access as b on b.email = lower(btrim(r.email))
            left join public.user_activity as a on a.user_id = u.id
            left join lateral (
                select coalesce(nullif(btrim(pp.display_name), ''), split_part(iu.email, '@', 1)) as name
                  from public.invites as i
                  join auth.users as iu on iu.id = i.inviter_id
                  left join public.profiles as pp on pp.user_id = i.inviter_id
                 where lower(i.email) = lower(btrim(r.email))
                 order by i.created_at limit 1
            ) as inv on true
            left join lateral (
                select id, nda_version, signed_at from public.nda_signatures
                 where user_id = u.id order by signed_at desc limit 1
            ) as s on true
        ),
        '[]'::jsonb
    );
end;
$$;
revoke all on function public.admin_beta_requests() from public, anon;
grant execute on function public.admin_beta_requests() to authenticated;
