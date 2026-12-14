-- Phase 5 recorders (approved by Angus, 14 Dec 2026). History that can't be rebuilt later, so it starts now. Only the
-- background jobs write these tables (service role); members never read them, so RLS is on with no policies. Safe to
-- run more than once.
--
-- 1. futures_contracts: every active futures contract of each commodity in the next 13 months, one row per contract
--    per exchange day: close, volume, when we first and last saw it. Yahoo drops a contract once it expires, so a day
--    not recorded is lost. About 17 commodities x 4-13 contracts: roughly 150 small rows a day. A close Yahoo corrects
--    later replaces the old one (no versions kept; fine for settlement prices).
-- 2. futures_open_interest: open interest of the 3 nearest contracts of each commodity, as read on the evening run,
--    one row per reading (about 51 a weekday). Exchanges publish it the morning after, so Yahoo's figure usually
--    describes an earlier session: it is kept with the time it was read and the newest settled day we had, and a
--    study decides which session it belongs to. Nothing is overwritten.
-- 3. earnings_dates_seen: for every S&P 500 share checked that day (in the app's share list or not), its next report
--    as Yahoo showed it (date, before the open or after the close, estimated or confirmed), the raw Yahoo fields it
--    came from, and why a row has no date. One row per share per day checked (about 500 small rows a weekday), so a
--    study can see exactly what was known on any day. A share with no prices on Yahoo, or whose lookup failed, has no
--    row that day.

create table if not exists public.futures_contracts (
  root text not null,                 -- the app's continuous ticker, e.g. 'CL=F'
  contract text not null,             -- Yahoo's contract ticker, e.g. 'CLF27.NYM'
  contract_month date not null,       -- first day of the delivery month
  trade_date date not null,           -- the exchange day of the close (New York date)
  close numeric,                      -- Yahoo's daily close; updated if Yahoo corrects it
  volume numeric,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  primary key (contract, trade_date)
);
create index if not exists futures_contracts_root_day on public.futures_contracts (root, trade_date);
alter table public.futures_contracts enable row level security;

create table if not exists public.futures_open_interest (
  root text not null,
  contract text not null,
  read_at timestamptz not null,       -- when it was read (UTC)
  read_on date not null,              -- the New York day of the reading
  open_interest numeric not null,     -- Yahoo's figure; usually the session before (published the next morning)
  newest_trade_date date,             -- the newest settled day we had for this contract at that moment
  primary key (contract, read_at)
);
create index if not exists futures_open_interest_root_day on public.futures_open_interest (root, read_on);
alter table public.futures_open_interest enable row level security;

create table if not exists public.earnings_dates_seen (
  ticker text not null,
  seen_on date not null,              -- the New York day of the check: one row per share per day it was checked
  report_date date,                   -- the next report day, New York time; empty when Yahoo showed none
  report_time text,                   -- 'before_open', 'during_session', 'after_close' or 'unknown'
  state text,                         -- 'confirmed' or 'estimated' (Yahoo's own flag), 'unknown' without one
  reason text,                        -- 'shown' (a next date), 'calendar' (date only, from Yahoo's calendar),
                                      -- 'past_only' (only the report just made), 'none_shown', 'no_quote' (Yahoo's quote
                                      -- came back without its usual fields: treat as not checked, not as "no date"),
                                      -- 'calendar_no_quote' (both at once)
  in_universe boolean,                -- in the app's share list that day (false: an S&P 500 share left out by its rules)
  yahoo_start bigint,                 -- the raw Yahoo fields the row was read from, so a reading can be redone:
  yahoo_end bigint,                   --   earningsTimestampStart (or earningsTimestamp), earningsTimestampEnd (seconds)
  yahoo_estimate boolean,             --   and isEarningsDateEstimate (on 'calendar' rows these are the quote's own
                                      --   past stamp, not where the date came from)
  source text not null default 'yahoo',
  seen_at timestamptz not null default now(),   -- the latest check that day (a rerun updates it)
  primary key (ticker, seen_on, source)
);
alter table public.earnings_dates_seen enable row level security;

-- The check (the SQL editor shows this table)
select 'futures_contracts exists' as what, (to_regclass('public.futures_contracts') is not null)::text as result
union all select 'futures_open_interest exists', (to_regclass('public.futures_open_interest') is not null)::text
union all select 'earnings_dates_seen exists', (to_regclass('public.earnings_dates_seen') is not null)::text
union all select 'keys as the jobs expect', (count(*) = 3)::text from (
  select c.conrelid::regclass::text as t, string_agg(a.attname, ',' order by k.n) as cols
  from pg_constraint c cross join unnest(c.conkey) with ordinality as k(attnum, n)
  join pg_attribute a on a.attrelid = c.conrelid and a.attnum = k.attnum
  where c.contype = 'p' and c.conrelid::regclass::text in ('futures_contracts', 'futures_open_interest', 'earnings_dates_seen')
  group by 1) pk
  where (t, cols) in (('futures_contracts', 'contract,trade_date'), ('futures_open_interest', 'contract,read_at'),
                      ('earnings_dates_seen', 'ticker,seen_on,source'))
union all select 'members can read none of them (no policies)', (count(*) = 0)::text from pg_policies
  where schemaname = 'public' and tablename in ('futures_contracts', 'futures_open_interest', 'earnings_dates_seen');
