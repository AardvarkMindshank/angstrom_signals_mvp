-- 🌊 News signal (7 Dec 2026): for "sell the news", the AI tagging now also says whether each story was expected
-- (announced or scheduled beforehand) or a surprise, and the date of any scheduled event the headline names.
-- Safe to run more than once.
alter table public.news_stories add column if not exists expected text;     -- 'expected', 'surprise' or null
alter table public.news_stories add column if not exists event_on date;     -- a scheduled event's date, when named
create index if not exists news_stories_event_on on public.news_stories (event_on) where event_on is not null;
