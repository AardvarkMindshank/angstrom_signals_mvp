-- The Journal counts trading days (1 Dec 2026). Safe to run more than once.
--
-- journal_days.traded: the member's own say on whether they traded that day.
--   null  (the default): worked out by the app: a day with a trade of their own opened or closed, or a course charted
--   true:  "I traded" (for example on a platform that isn't connected)
--   false: "I didn't trade" (the day then counts in none of the Journal's numbers)

alter table public.journal_days add column if not exists traded boolean;
