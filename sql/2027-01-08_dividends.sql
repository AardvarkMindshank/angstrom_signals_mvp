-- 💵 Dividends (6 Dec 2026, Angus): each stock's next ex-dividend and payment dates, the last dividend per share and
-- the last 12 months' total, kept by the background worker (market_extras.py, from Yahoo Finance) beside the next
-- earnings date. Safe to run more than once. Adds two columns to asset_market (members already read it); changes
-- nothing else.

alter table public.asset_market add column if not exists dividend jsonb;
alter table public.asset_market add column if not exists dividend_checked_at timestamptz;
