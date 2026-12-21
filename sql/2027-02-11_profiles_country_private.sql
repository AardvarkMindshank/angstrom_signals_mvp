-- Profiles: the country can no longer be read from other members' rows (security review, 21 Dec 2026).
-- Before: every signed-in member could select every column of every profile, so the country showed even when its
-- owner had switched "Show my country" off (the switch was applied only inside member_card()). Now other members
-- can read only the public columns; a member reads their own full row through my_profile(). member_card() and the
-- other server functions are security definer and are unaffected. Safe to run again.

-- A column added to profiles later stays hidden from other members until it is added to this grant (and supabase_rls.sql).
revoke select on public.profiles from authenticated;
grant select (user_id, display_name, bio, avatar_url, updated_at, role, social_score) on public.profiles to authenticated;

create or replace function public.my_profile()
returns setof public.profiles
language sql
stable
security definer
set search_path = public
as $$
    select * from public.profiles where user_id = auth.uid()
$$;

revoke all on function public.my_profile() from public, anon;
grant execute on function public.my_profile() to authenticated;

-- Saving: an upsert that sets country needs select on it, so the country is saved through this function instead.
create or replace function public.save_my_country(p_country text)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
    if auth.uid() is null then raise exception 'not signed in'; end if;
    if p_country is not null and p_country !~ '^[A-Z]{2}$' then raise exception 'country must be a two-letter code'; end if;
    insert into public.profiles (user_id, country, updated_at) values (auth.uid(), p_country, now())
    on conflict (user_id) do update set country = excluded.country, updated_at = now();
end
$$;

revoke all on function public.save_my_country(text) from public, anon;
grant execute on function public.save_my_country(text) to authenticated;
