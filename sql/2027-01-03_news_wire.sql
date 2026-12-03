-- 📰 The news wire (news_wire.py, 3 Dec 2026): the market news every 10 minutes, grouped into stories and kept for
-- 30 days. Step 1 of News Flow: collected only, nothing on screen yet. Safe to run more than once.
--
-- One row per story (one event, however many outlets carry it): its first headline, the outlets that carried it with
-- their own headlines and links, and the words used to match later headlines to it. assets, topics, sentiment,
-- thread and summary stay empty until the AI tagging step is switched on. News is the same for every member, so any
-- signed-in member may read it; only the background worker (service key) writes.

create table if not exists public.news_stories (
    id bigint generated always as identity primary key,
    story_key text not null unique,
    title text not null,
    link text,
    source text,
    published_at timestamptz,
    first_seen timestamptz not null default now(),
    last_seen timestamptz not null default now(),
    rail text,                                   -- crypto, stocks or macro
    outlets integer not null default 1,
    sources jsonb not null default '[]'::jsonb,  -- [{source, title, link, published}]
    words text[] not null default '{}',
    assets text[] not null default '{}',
    topics text[] not null default '{}',
    sentiment numeric,
    thread text,
    summary text,
    tagged_at timestamptz
);
create index if not exists news_stories_first_seen on public.news_stories (first_seen desc);
create index if not exists news_stories_published on public.news_stories (published_at desc);
create index if not exists news_stories_last_seen on public.news_stories (last_seen);

alter table public.news_stories enable row level security;
revoke all on public.news_stories from public, anon, authenticated;
grant select on public.news_stories to authenticated;
drop policy if exists news_stories_read on public.news_stories;
create policy news_stories_read on public.news_stories for select to authenticated using (true);
