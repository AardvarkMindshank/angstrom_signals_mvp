-- 📢 Breaking-news bulletins (30 Nov 2026). Safe to run more than once.
--
-- The background worker checks the news every hour (breaking_news.py). A story counts as massive only when it is
-- widely reported, rated very important and new; then a draft bulletin is written and waits here for an admin to
-- publish or skip it (from Admin → Bulletins, or the link in the email). Published bulletins show in the app and in
-- the next Passage Plans. A few a month at most.
--
-- status: draft (waiting for an admin), published, skipped.

create table if not exists public.bulletins (
    id bigint generated always as identity primary key,
    created_at timestamptz not null default now(),
    story_key text not null,                 -- the story's key words, so the same story is never drafted twice
    market text not null default 'both',     -- crypto, stock or both
    title text not null,
    summary text not null,
    readings text not null default '',       -- what MarketNavi's readings show (described, never advice)
    sources jsonb not null default '[]'::jsonb,    -- [{title, source, link, published}]
    importance numeric,                      -- the AI's rating, 0..10
    move text not null default '',          -- the market move at the time, if any
    status text not null default 'draft' check (status in ('draft', 'published', 'skipped')),
    decided_at timestamptz,
    decided_by uuid
);

create index if not exists bulletins_status_time on public.bulletins (status, created_at desc);

alter table public.bulletins enable row level security;

-- Members see published bulletins; admins see all of them and decide (publish or skip, after tidying the words).
drop policy if exists bulletins_read on public.bulletins;
create policy bulletins_read on public.bulletins for select to authenticated
    using (status = 'published' or public.is_admin());
drop policy if exists bulletins_decide on public.bulletins;
create policy bulletins_decide on public.bulletins for update to authenticated
    using (public.is_admin()) with check (public.is_admin());

revoke insert, update, delete on public.bulletins from anon, authenticated;
grant select on public.bulletins to authenticated;
grant update (status, decided_at, decided_by, title, summary, readings) on public.bulletins to authenticated;
