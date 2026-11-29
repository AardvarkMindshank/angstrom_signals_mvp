-- Price health check, faster (29 Nov 2026): the first version read every bar of every history in one go and hit the
-- database's time limit. This one reads only the last bars by position, a page of assets at a time. Safe to run more
-- than once.

drop function if exists public.price_health_rows(int);

create or replace function public.price_health_rows(p_bars int default 40, p_after text default '', p_limit int default 100)
returns table (asset_key text, kind text, asset_id text, prices_updated_at timestamptz, as_of text, days text[])
language sql
stable
security definer
set search_path = public
as $$
    select m.asset_key, m.kind, m.asset_id, m.prices_updated_at,
           m.readings #>> '{fields,signals,as_of}',
           case when jsonb_typeof(m.prices) = 'array' then
               array(select m.prices -> g ->> 't'
                       from generate_series(greatest(jsonb_array_length(m.prices) - greatest(p_bars, 1), 0),
                                            jsonb_array_length(m.prices) - 1) as g
                      order by g)
           else '{}'::text[] end
      from public.asset_market m
     where m.kind in ('Crypto', 'Stock') and m.asset_key > coalesce(p_after, '')
     order by m.asset_key
     limit least(greatest(p_limit, 1), 500);
$$;

revoke all on function public.price_health_rows(int, text, int) from public, anon, authenticated;
grant execute on function public.price_health_rows(int, text, int) to service_role;
