-- 🏅 Founding members (10 Dec 2026, Angus): a numbered badge, #01, #02…, shown beside the member's photo in Social,
-- the comments and their member card. The numbers live in app_settings "founders" ({"<user id>": 1, …}), which every
-- member can read (as "crew" is); only an admin can give or take one, in Admin › Members.
-- Safe to run more than once. Adds one function; changes nothing else.

create or replace function public.admin_set_founder(p_user uuid, p_number integer)
returns text
language plpgsql
security definer
set search_path = public, auth
as $$
declare
    ok text := public._member_target(p_user);
    cur jsonb;
begin
    if ok not in ('ok', 'self', 'admin') then          -- an admin may number anyone, themselves too
        return ok;
    end if;
    if p_number is not null and (p_number < 1 or p_number > 999) then
        return 'number';
    end if;
    select value into cur from public.app_settings where key = 'founders' for update;
    cur := coalesce(cur, '{}'::jsonb) - p_user::text;
    if p_number is not null then
        if exists (select 1 from jsonb_each_text(cur) e where e.value::integer = p_number) then
            return 'taken';
        end if;
        cur := cur || jsonb_build_object(p_user::text, p_number);
    end if;
    insert into public.app_settings (key, value, updated_at, updated_by)
    values ('founders', cur, now(), auth.uid())
    on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = auth.uid();
    return 'ok';
end;
$$;

revoke all on function public.admin_set_founder(uuid, integer) from public, anon;
grant execute on function public.admin_set_founder(uuid, integer) to authenticated;
