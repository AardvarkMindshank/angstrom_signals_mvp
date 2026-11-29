-- Daily price health check (29 Nov 2026; price_health.py, Admin › System). Safe to run more than once.
--
-- 1. price_health_rows(p_bars): for every crypto and stock price history, only the dates of its last p_bars daily
--    bars, the readings' date and the save time, so the check reads a few kilobytes instead of every full history.
-- 2. price_health_runs: one row per daily check (how many checked, fetched again, and what still has problems).
--    Market data only, no member data; admins can read it in Admin › System.

create or replace function public.price_health_rows(p_bars int default 40)
returns table (asset_key text, kind text, asset_id text, prices_updated_at timestamptz, as_of text, days text[])
language sql
stable
security definer
set search_path = public
as $$
    select m.asset_key, m.kind, m.asset_id, m.prices_updated_at,
           m.readings #>> '{fields,signals,as_of}',
           array(select e ->> 't'
                   from jsonb_array_elements(coalesce(m.prices, '[]'::jsonb)) with ordinality as x(e, i)
                  where i > jsonb_array_length(coalesce(m.prices, '[]'::jsonb)) - greatest(p_bars, 1)
                  order by i)
      from public.asset_market m
     where m.kind in ('Crypto', 'Stock');
$$;

revoke all on function public.price_health_rows(int) from public, anon, authenticated;
grant execute on function public.price_health_rows(int) to service_role;

create table if not exists public.price_health_runs (
    id bigserial primary key,
    at timestamptz not null default now(),
    checked int not null default 0,
    mended int not null default 0,
    problems jsonb not null default '[]'::jsonb
);

alter table public.price_health_runs enable row level security;

drop policy if exists "admins read price health" on public.price_health_runs;
create policy "admins read price health" on public.price_health_runs
    for select to authenticated using (public.is_admin());

grant select on public.price_health_runs to authenticated;
grant all on public.price_health_runs to service_role;
grant usage, select on sequence public.price_health_runs_id_seq to service_role;
