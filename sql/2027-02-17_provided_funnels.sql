-- MarketNavi's own swing and long-term funnels run in the same tables as members' funnels (Angus, 1 Jan 2027). Safe to run more than once.
-- Each has no owner and a provided_key ("crypto-breakout:long"). funnel_runner.sync_provided writes them from provided.FUNNELS with the service role.
-- No read rule is added here: members' rules stay "your own funnels only", so these rows are invisible until the pages are ready.

alter table public.funnels alter column owner_id drop not null;
alter table public.funnels add column if not exists provided_key text;
-- {definition, logic: fingerprints of what it is and what it checks; closes: the newest closes it has finished}
alter table public.funnels add column if not exists provided jsonb;
create unique index if not exists funnels_provided_key on public.funnels (provided_key);

-- exactly one of the two: a member's funnel has an owner, MarketNavi's has a key
alter table public.funnels drop constraint if exists funnels_owner_or_provided;
alter table public.funnels add constraint funnels_owner_or_provided
    check ((owner_id is null) <> (provided_key is null));
