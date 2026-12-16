-- SEC earnings filings, read twice a weekday (approved by Angus, 16 Dec 2026; plan docs/research/
-- phase5_c2_sec_daily_plan_2026-12-16.md, cleared by the trader and quant reviewers). Keeps the earnings report history
-- current after the one-off file data/earnings_8k.csv.gz, so a company that has reported is never shown as "due any
-- day". One row per filing (the SEC's accession number), first sighting kept: when the SEC accepted it and when we
-- first read it. Share classes that file together (GOOG and GOOGL, FOX and FOXA, NWS and NWSA) get a row each. Each
-- successful read of a share is recorded in sec_reads, so a share whose read failed is never taken as up to date.
-- Only the background job writes these tables (service role); members never read them, so RLS is on with no policies.
-- Safe to run more than once.

create table if not exists public.sec_earnings_filings (
  accession text not null,            -- the SEC's filing number, e.g. '0000320193-27-000005'
  ticker text not null,               -- Yahoo style, e.g. 'BRK-B'
  form text not null,                 -- '8-K' or '8-K/A' (amendments kept for the record; the app reads 8-K only)
  accepted_at timestamptz not null,   -- the SEC's acceptance time: when the filing became public
  first_seen_at timestamptz not null default now(),  -- when our read first saw it
  primary key (accession, ticker)
);
create index if not exists sec_earnings_filings_ticker on public.sec_earnings_filings (ticker, accepted_at);
alter table public.sec_earnings_filings enable row level security;

create table if not exists public.sec_reads (
  ticker text not null,
  read_on date not null,              -- the New York day of the read
  read_at timestamptz not null,       -- the latest successful read that day (a later run updates it)
  primary key (ticker, read_on)
);
alter table public.sec_reads enable row level security;

-- The check (the SQL editor shows this table)
select 'sec_earnings_filings exists' as what, (to_regclass('public.sec_earnings_filings') is not null)::text as result
union all select 'sec_reads exists', (to_regclass('public.sec_reads') is not null)::text
union all select 'members can read neither (no policies)', (count(*) = 0)::text from pg_policies
  where schemaname = 'public' and tablename in ('sec_earnings_filings', 'sec_reads');
