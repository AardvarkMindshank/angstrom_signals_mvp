-- Open positions: the take profit set on each real position (Angus, 23 Dec 2026: the Trade page showed real positions'
-- safety exits but not their take profits). Filled by the portfolio sync (tradelog.py); eToro's far default is left
-- empty. The demo journal's copy of the table gets it too (it doesn't follow trade_open_positions by itself).
-- Same row rules as the rest of the table (each member reads only their own). Safe to run again.
alter table public.trade_open_positions add column if not exists take_profit numeric;
alter table public.demo_open_positions add column if not exists take_profit numeric;
