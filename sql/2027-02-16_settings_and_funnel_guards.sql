-- 🔒 Saves that can't undo newer work (1 Jan 2027, docs/design/reading_and_saving.md). Two small functions; no table, column or row changes.
-- Safe to run more than once, and safe before the app update (nothing calls them until then).

-- settings_put: changes some of a member's settings in one step, only if those settings are still as the caller read them (p_was). Gives the
-- settings back, or null when one of them has changed since: the caller reads again and reapplies its change. Other settings are never touched.
-- p_user is for the background jobs (service key) only; a member always changes their own row.
create or replace function public.settings_put(p_was jsonb, p_set jsonb, p_user uuid default null)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    me uuid := case when coalesce(auth.role(), '') = 'service_role' then p_user else auth.uid() end;
    cur jsonb;
    k text;
begin
    if me is null then raise exception 'not_signed_in'; end if;
    if p_user is not null and p_user <> me then raise exception 'not_owner'; end if;
    if jsonb_typeof(p_set) is distinct from 'object' or jsonb_typeof(coalesce(p_was, '{}'::jsonb)) <> 'object' then raise exception 'bad_settings'; end if;
    if pg_column_size(p_set) > 524288 then raise exception 'too_large'; end if;
    insert into public.user_preferences (user_id, settings) values (me, '{}'::jsonb) on conflict (user_id) do nothing;
    select coalesce(settings, '{}'::jsonb) into cur from public.user_preferences where user_id = me for update;
    for k in select jsonb_object_keys(p_set) loop
        if coalesce(nullif(cur -> k, 'null'::jsonb), 'null'::jsonb) is distinct from coalesce(nullif(p_was -> k, 'null'::jsonb), 'null'::jsonb) then return null; end if;
    end loop;
    update public.user_preferences set settings = cur || p_set where user_id = me returning settings into cur;
    return cur;
end;
$$;
revoke all on function public.settings_put(jsonb, jsonb, uuid) from public, anon;
grant execute on function public.settings_put(jsonb, jsonb, uuid) to authenticated, service_role;

-- funnel_save_opened: funnel_save, refused when the funnel was saved somewhere else after p_opened (the version the working copy started from).
create or replace function public.funnel_save_opened(p_opened timestamptz, p_id uuid, p_name text, p_direction text, p_stages jsonb,
                                                     p_flicker boolean, p_alerts jsonb, p_paused boolean, p_market text, p_pool jsonb)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
    at timestamptz;
begin
    select f.updated_at into at from public.funnels f where f.id = p_id and f.owner_id = auth.uid() for update;
    if not found then raise exception 'not_owner'; end if;
    if at is distinct from p_opened then raise exception 'changed_elsewhere'; end if;
    return public.funnel_save(p_id, p_name, p_direction, p_stages, p_flicker, p_alerts, p_paused, p_market, p_pool);
end;
$$;
revoke all on function public.funnel_save_opened(timestamptz, uuid, text, text, jsonb, boolean, jsonb, boolean, text, jsonb) from public, anon;
grant execute on function public.funnel_save_opened(timestamptz, uuid, text, text, jsonb, boolean, jsonb, boolean, text, jsonb) to authenticated;

notify pgrst, 'reload schema';
