-- 25 Dec 2026: the two private price stores (storage buckets "prices" and "research") can't be read, listed or written by
-- members or visitors, whatever other storage rules exist: a restrictive rule only ever narrows. The jobs and the data
-- service use the service key, which these rules don't apply to. Safe to run again.
drop policy if exists "price stores are for our jobs only" on storage.objects;
create policy "price stores are for our jobs only" on storage.objects
    as restrictive for all to anon, authenticated
    using (bucket_id not in ('prices', 'research'))
    with check (bucket_id not in ('prices', 'research'));
