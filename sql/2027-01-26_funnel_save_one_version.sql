-- 🔻 One funnel_save (12 Dec 2026, funnel audit). Older versions of funnel_save (7 and 8 arguments, from
-- sql/2026-11-17_funnels.sql and sql/2026-11-18_equity_funnels.sql) were never removed. A save that sent fewer than
-- nine arguments reached one of them: it rejected commodities and forex ('bad_market') and skipped the funnel limits.
-- The app now always sends all nine; this removes the old versions so nothing can reach them.
-- Run sql/2027-01-21_cf_markets.sql first if it hasn't been run (it is safe to run again). Run this only after the
-- app update that sends all nine arguments is live.
-- Safe to run more than once.

drop function if exists public.funnel_save(uuid, text, text, jsonb, boolean, jsonb, boolean);
drop function if exists public.funnel_save(uuid, text, text, jsonb, boolean, jsonb, boolean, text);

notify pgrst, 'reload schema';
