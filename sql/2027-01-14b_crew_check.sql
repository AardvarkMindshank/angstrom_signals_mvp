-- ⚓ Read-only check (8 Dec 2026): why Supabase refuses to make the crew's accounts ("Database error creating new
-- user"). Lists every trigger that runs when an account is made, with the code it runs. Changes nothing.
select t.tgname as trigger_name,
       p.proname as runs_function,
       left(pg_get_functiondef(p.oid), 1500) as function_code
from pg_trigger t
join pg_proc p on p.oid = t.tgfoid
where t.tgrelid = 'auth.users'::regclass
  and not t.tgisinternal
order by 1;
