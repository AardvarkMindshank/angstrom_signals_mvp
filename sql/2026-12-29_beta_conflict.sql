-- 🧪 Beta requests: the competing-products question and how they heard of us (1 Dec 2026). Safe to run more than once.
--
-- The website form now asks whether the applicant works for, advises or owns part of a company making trading signals,
-- market analytics, charting, sentiment or trade-journaling products. "Yes" doesn't rule anyone out: it is flagged in
-- Admin → Beta requests for the admin to decide.

alter table public.beta_requests add column if not exists conflict text check (char_length(conflict) <= 200);
-- And how they heard about MarketNavi (optional on the form), to see which channels bring testers.
alter table public.beta_requests add column if not exists heard text check (char_length(heard) <= 60);
grant insert (conflict, heard) on public.beta_requests to anon;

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
                    'nda_signed_at', s.signed_at
                )
                order by r.created_at desc
            )
            from public.beta_requests as r
            left join auth.users as u on lower(u.email) = lower(btrim(r.email))
            left join public.profiles as p on p.user_id = u.id
            left join lateral (
                select id, nda_version, signed_at from public.nda_signatures
                 where user_id = u.id order by signed_at desc limit 1
            ) as s on true
        ),
        '[]'::jsonb
    );
end;
$$;
