-- 🌍 A saved funnel's market can change (12 Dec 2026, funnel market fit). The funnel editor lets you switch the
-- pool's market (Crypto, Stocks, Commodities, Forex); stages that can't work for the new market are marked with a
-- fix, and the app won't save until they are fixed. Until now funnel_save set the market only when a funnel was
-- created, so a change on a saved funnel was lost. Now an update also saves the market, and a new market counts as a
-- change of pool: every asset starts again from the pool (stages_version goes up), as when the pool changes.
-- Otherwise exactly as sql/2027-01-21_cf_markets.sql. Same nine arguments, so nothing else changes.
-- Run this BEFORE the app update that lets saved funnels change market (it is safe to run first: the live app
-- already sends each funnel's own market). Safe to run more than once.

create or replace function public.funnel_save(p_id uuid, p_name text, p_direction text, p_stages jsonb,
                                              p_flicker boolean, p_alerts jsonb, p_paused boolean, p_market text,
                                              p_pool jsonb)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
    me uuid := auth.uid();
    fid uuid;
    old_stages jsonb;
    old_pool jsonb;
    old_market text;
    stage jsonb;
    fast boolean := false;
    v_pool jsonb := coalesce(p_pool, '{}'::jsonb);
begin
    if me is null then raise exception 'not_signed_in'; end if;
    if not (p_direction in ('long', 'short')) then raise exception 'bad_direction'; end if;
    if not (coalesce(p_market, 'crypto') in ('crypto', 'equity', 'commodity', 'forex')) then raise exception 'bad_market'; end if;
    if p_stages is null or jsonb_typeof(p_stages) <> 'array' or jsonb_array_length(p_stages) not between 3 and 5 then
        raise exception 'bad_stages';
    end if;
    for stage in select * from jsonb_array_elements(p_stages) loop
        if not (stage->>'timeframe' in ('15m', '30m', '1h', '4h', '12h', '1D', '1W'))
           or stage->'set_body'->>'schema' <> 'angstrom.set/1' or not (stage->'set_body' ? 'decision') then
            raise exception 'bad_stages';
        end if;
    end loop;
    if jsonb_typeof(v_pool) <> 'object'
       or (v_pool ? 'top' and not (v_pool->>'top' in ('50', '100', '200', '500')))
       or (v_pool ? 'min_volume' and ((v_pool->>'min_volume')::numeric < 0 or (v_pool->>'min_volume')::numeric > 1e10))
       or (v_pool ? 'watchlist_only' and jsonb_typeof(v_pool->'watchlist_only') <> 'boolean') then
        raise exception 'bad_pool';
    end if;
    if pg_column_size(p_stages) > 524288 then raise exception 'too_large'; end if;
    -- 15-minute funnels (the fast funnels): at most 4 running per member, so the 15-minute checks can't creep up
    fast := exists (select 1 from jsonb_array_elements(p_stages) s where s->>'timeframe' = '15m');
    if fast and not coalesce(p_paused, false) and (
        select count(*) from public.funnels f
         where f.owner_id = me and f.id is distinct from p_id and not f.paused
           and exists (select 1 from jsonb_array_elements(f.stages) s where s->>'timeframe' = '15m')) >= 4 then
        raise exception 'too_many_fast_funnels';
    end if;

    if p_id is null then
        if (select count(*) from public.funnels where owner_id = me) >= 12 then raise exception 'too_many_funnels'; end if;
        insert into public.funnels (owner_id, name, direction, stages, flicker, alerts, paused, market, pool)
        values (me, btrim(p_name), p_direction, p_stages, coalesce(p_flicker, true),
                coalesce(p_alerts, '{"in_app": true, "email": false}'::jsonb), coalesce(p_paused, false),
                coalesce(p_market, 'crypto'), v_pool)
        returning id into fid;
        return fid;
    end if;

    select f.stages, f.pool, f.market into old_stages, old_pool, old_market from public.funnels f where f.id = p_id and f.owner_id = me;
    if not found then raise exception 'not_owner'; end if;
    update public.funnels
       set name = btrim(p_name), direction = p_direction, stages = p_stages, flicker = coalesce(p_flicker, flicker),
           alerts = coalesce(p_alerts, alerts), paused = coalesce(p_paused, paused), pool = v_pool, market = coalesce(p_market, old_market),
           stages_version = stages_version + (case when old_stages = p_stages and old_pool = v_pool and old_market = coalesce(p_market, old_market) then 0 else 1 end),
           updated_at = now()
     where id = p_id and owner_id = me;
    return p_id;
end;
$$;

revoke all on function public.funnel_save(uuid, text, text, jsonb, boolean, jsonb, boolean, text, jsonb) from public, anon;
grant execute on function public.funnel_save(uuid, text, text, jsonb, boolean, jsonb, boolean, text, jsonb) to authenticated;

notify pgrst, 'reload schema';
