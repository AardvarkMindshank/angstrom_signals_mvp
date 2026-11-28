-- Open positions onto the watchlist, and watchlist changes one entry at a time (29 Nov 2026). Safe to run more than once.
--
-- 1. tradelog_autowatch: each member's choice in Trade Log › Manage ("Add my open positions to my watchlist", and
--    whether copied trades count), which assets it has added, and which of those the member later removed (never added
--    again). The background job (tradelog_autowatch.py) reads and updates it.
-- 2. watchlist_set(kind, id, name): add (name given) or remove (name null) ONE watchlist entry, in place, so a change
--    made in the app and one made by the background job never overwrite each other. Removing an asset the job added
--    records it as removed; adding it back by hand clears that.
-- 3. tradelog_autowatch_add: the background job's own add (service role only). What is already on the watchlist wins.

create table if not exists public.tradelog_autowatch (
    user_id uuid primary key references auth.users (id) on delete cascade,
    enabled boolean not null default false,
    include_copied boolean not null default false,
    added text[] not null default '{}',       -- asset keys it added ("Crypto|solana", "Stock|NVDA")
    skipped text[] not null default '{}',     -- added, then removed by the member: left alone from then on
    last_report jsonb,                        -- {at, added: [names], added_at, uncovered: [names], full: n}
    updated_at timestamptz not null default now()
);

alter table public.tradelog_autowatch enable row level security;

drop policy if exists "own autowatch read" on public.tradelog_autowatch;
create policy "own autowatch read" on public.tradelog_autowatch
    for select to authenticated using (user_id = auth.uid());
drop policy if exists "own autowatch insert" on public.tradelog_autowatch;
create policy "own autowatch insert" on public.tradelog_autowatch
    for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "own autowatch update" on public.tradelog_autowatch;
create policy "own autowatch update" on public.tradelog_autowatch
    for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

grant select, insert, update on public.tradelog_autowatch to authenticated;
grant all on public.tradelog_autowatch to service_role;

create or replace function public.watchlist_set(p_kind text, p_id text, p_name text)
returns void
language plpgsql
security invoker
set search_path = public
as $$
declare
    k text := case when p_kind = 'crypto' then 'Crypto|' || p_id else 'Stock|' || p_id end;
begin
    if p_id is null or length(p_id) = 0 or length(p_id) > 80 or p_kind not in ('crypto', 'equity') then
        raise exception 'bad watchlist entry';
    end if;
    if p_name is null then
        if p_kind = 'crypto' then
            update public.user_preferences set crypto_watchlist = coalesce(crypto_watchlist, '{}'::jsonb) - p_id
             where user_id = auth.uid();
        else
            update public.user_preferences set stock_watchlist = coalesce(stock_watchlist, '{}'::jsonb) - p_id
             where user_id = auth.uid();
        end if;
        update public.tradelog_autowatch
           set skipped = array_append(array_remove(skipped, k), k)
         where user_id = auth.uid() and k = any(added);
    else
        if p_kind = 'crypto' then
            update public.user_preferences
               set crypto_watchlist = coalesce(crypto_watchlist, '{}'::jsonb) || jsonb_build_object(p_id, left(p_name, 120))
             where user_id = auth.uid();
        else
            update public.user_preferences
               set stock_watchlist = coalesce(stock_watchlist, '{}'::jsonb) || jsonb_build_object(p_id, left(p_name, 120))
             where user_id = auth.uid();
        end if;
        update public.tradelog_autowatch set skipped = array_remove(skipped, k)
         where user_id = auth.uid() and k = any(skipped);
    end if;
end;
$$;

revoke all on function public.watchlist_set(text, text, text) from public, anon;
grant execute on function public.watchlist_set(text, text, text) to authenticated;

create or replace function public.tradelog_autowatch_add(p_user uuid, p_crypto jsonb, p_stock jsonb, p_keys text[])
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    update public.user_preferences
       set crypto_watchlist = coalesce(p_crypto, '{}'::jsonb) || coalesce(crypto_watchlist, '{}'::jsonb),
           stock_watchlist = coalesce(p_stock, '{}'::jsonb) || coalesce(stock_watchlist, '{}'::jsonb)
     where user_id = p_user;
    update public.tradelog_autowatch
       set added = (select array_agg(distinct x) from unnest(added || coalesce(p_keys, '{}')) as x)
     where user_id = p_user;
end;
$$;

revoke all on function public.tradelog_autowatch_add(uuid, jsonb, jsonb, text[]) from public, anon, authenticated;
grant execute on function public.tradelog_autowatch_add(uuid, jsonb, jsonb, text[]) to service_role;
