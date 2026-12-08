-- ⚓ The crew in Social (8 Dec 2026): the Captain, First Mate, Navigator, Deckhand, Admiral, Cook, Cat and Rat post
-- now and then in Comments and Chat, written by AI from the app's own readings (crew_posts.py). Safe to run more
-- than once.
--
-- Each crew member is an account of its own (made by crew_posts.py, never signed in to), listed in app_settings
-- "crew" as {key: {"id": <user id>, "name": ...}}, which the app reads to show the crew badge.
-- public.crew_posts keeps every post the crew writes: waiting for a look (when Admin → Crew is set to check first),
-- published, or removed. Only admins can read it; only the worker writes it.

create table if not exists public.crew_posts (
    id bigint generated always as identity primary key,
    crew text not null,                      -- cap, mate, nav, deck, admiral, cook, cat, rat
    kind text not null check (kind in ('comment', 'chat', 'reply')),
    asset_key text,                          -- comments: Mood|crypto, Tides|macro, Crypto|bitcoin, Stock|NVDA …
    reply_to bigint references public.crew_posts (id) on delete set null,
    body text not null check (char_length(body) between 1 and 400),
    why text,                                -- the fact it came from, for the admin
    status text not null default 'pending' check (status in ('pending', 'published', 'removed')),
    target_id bigint,                        -- the comment, reply or chat message it became
    created_at timestamptz not null default now(),
    published_at timestamptz
);
create index if not exists crew_posts_time on public.crew_posts (created_at desc);
alter table public.crew_posts enable row level security;
revoke all on public.crew_posts from public, anon, authenticated;
grant select, update (status) on public.crew_posts to authenticated;
drop policy if exists crew_posts_admin_read on public.crew_posts;
create policy crew_posts_admin_read on public.crew_posts for select to authenticated using (public.is_admin());
drop policy if exists crew_posts_admin_update on public.crew_posts;
create policy crew_posts_admin_update on public.crew_posts for update to authenticated
    using (public.is_admin()) with check (public.is_admin());

-- Broadcasts and breaking-news alerts skip the crew's accounts.
create or replace function public._broadcast_targets(p_audience text, p_user uuid)
returns table (user_id uuid)
language sql
stable
security definer
set search_path = public, auth
as $$
    select u.id
    from auth.users u
    left join public.user_plans p on p.user_id = u.id
    where (case when p_audience = 'member' then u.id = p_user
                when p_audience = 'all' then true
                else coalesce(p.plan, 'pro') = p_audience end)
      and not exists (select 1 from public.member_pauses m where m.user_id = u.id)
      and not exists (select 1 from public.email_blacklist b where b.email = lower(coalesce(u.email, '')))
      and not exists (select 1 from public.app_settings s, jsonb_each(coalesce(s.value, '{}'::jsonb)) e
                      where s.key = 'crew' and e.value ->> 'id' = u.id::text);
$$;
revoke all on function public._broadcast_targets(text, uuid) from public, anon, authenticated;
