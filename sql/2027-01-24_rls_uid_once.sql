-- Database CPU (10 Dec 2026: Supabase warned the Disk IO budget is running low; memory and CPU near their limits).
-- Row rules written as `auth.uid() = user_id` work out the signed-in member again for EVERY row a query looks at.
-- Written as `(select auth.uid()) = user_id` they mean exactly the same thing, but Postgres works it out once per
-- query (Supabase's advice: "Call functions with select", its Performance Advisor check auth_rls_initplan).
-- This rewrites every public row rule that way, changing nothing about who may see or change what, and adds one
-- small index so the sentiment thumbs count reads only that asset's votes.
-- Safe to run more than once: rules already rewritten are left as they are. Paste into Supabase › SQL Editor › Run.

do $$
declare
    p record;
    q text;
    c text;
    stmt text;
    changed integer := 0;
begin
    for p in
        select schemaname, tablename, policyname, qual, with_check
        from pg_policies
        where schemaname = 'public'
          and (coalesce(qual, '') ~ 'auth\.(uid|jwt|role)\(\)' or coalesce(with_check, '') ~ 'auth\.(uid|jwt|role)\(\)')
    loop
        -- wrap each bare auth.uid() / auth.jwt() / auth.role(); one already inside "SELECT ..." is left alone
        q := regexp_replace(p.qual, '(?<!SELECT )auth\.(uid|jwt|role)\(\)', '(select auth.\1())', 'g');
        c := regexp_replace(p.with_check, '(?<!SELECT )auth\.(uid|jwt|role)\(\)', '(select auth.\1())', 'g');
        if q is distinct from p.qual or c is distinct from p.with_check then
            stmt := format('alter policy %I on %I.%I', p.policyname, p.schemaname, p.tablename);
            if q is distinct from p.qual then
                stmt := stmt || ' using (' || q || ')';
            end if;
            if c is distinct from p.with_check then
                stmt := stmt || ' with check (' || c || ')';
            end if;
            execute stmt;
            changed := changed + 1;
        end if;
    end loop;
    raise notice 'Row rules rewritten: %', changed;
end $$;

-- The thumbs count (sentiment_crowd) looks votes up by asset; the table's key starts with the member instead.
create index if not exists sentiment_votes_asset on public.sentiment_votes (asset_key, sentiment_at);

-- What changed: every public rule that still calls auth.uid() / auth.jwt() / auth.role() directly (should be none).
select tablename, policyname, qual, with_check
from pg_policies
where schemaname = 'public'
  and (coalesce(qual, '') ~ '(?<!SELECT )auth\.(uid|jwt|role)\(\)'
       or coalesce(with_check, '') ~ '(?<!SELECT )auth\.(uid|jwt|role)\(\)');
